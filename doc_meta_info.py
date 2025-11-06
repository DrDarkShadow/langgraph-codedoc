# doc_meta_info.py
from __future__ import annotations

from enum import Enum, auto, unique
import json
import os
from pathlib import Path
import threading
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable, Dict, List, Optional

if TYPE_CHECKING:
    pass
from colorama import Fore, Style
from prettytable import PrettyTable
from tqdm import tqdm

from file_handler import FileHandler
from log import logger
from multi_task_dispatch import Task, TaskManager
from settings import SettingsManager
from utils.meta_info_utils import latest_verison_substring
from code_analysis.parser_agent import CodeParserAgent as ParserAgent


@unique
class EdgeType(Enum):
    reference_edge = auto()  # One obj references another obj
    subfile_edge = auto()  # A file/folder belongs to a folder
    file_item_edge = auto()  # An obj belongs to a file


@unique
class DocItemType(Enum):
    _repo = auto()  # Root node, need to generate readme
    _dir = auto()
    _file = auto()
    _class = auto()
    _class_function = auto()
    _function = auto()  # Regular function in file
    _sub_function = auto()  # Subfunction defined in function
    _global_var = auto()

    def to_str(self):
        if self == DocItemType._class:
            return "ClassDef"
        elif self == DocItemType._function:
            return "FunctionDef"
        elif self == DocItemType._class_function:
            return "FunctionDef"
        elif self == DocItemType._sub_function:
            return "FunctionDef"
        # assert False, f"{self.name}"
        return self.name

    def print_self(self):
        color = Fore.WHITE
        if self == DocItemType._dir:
            color = Fore.GREEN
        elif self == DocItemType._file:
            color = Fore.YELLOW
        elif self == DocItemType._class:
            color = Fore.RED
        elif self in [
            DocItemType._function,
            DocItemType._sub_function,
            DocItemType._class_function,
        ]:
            color = Fore.BLUE
        return color + self.name + Style.RESET_ALL

    def get_edge_type(self, from_item_type: DocItemType, to_item_type: DocItemType):
        pass


@unique
class DocItemStatus(Enum):
    doc_up_to_date = auto()  # No need to generate document
    doc_has_not_been_generated = auto()  # Document not generated yet, need to generate
    code_changed = auto()  # Source code modified, need to modify document
    add_new_referencer = auto()  # Added new referencer
    referencer_not_exist = auto()  # Previously referenced obj deleted, or no longer references it


def need_to_generate(doc_item: DocItem, ignore_list: List[str] = []) -> bool:
    """Only generate for items, skip files and higher granularity. Also skip if it belongs to a blacklist file"""
    if doc_item.item_status == DocItemStatus.doc_up_to_date:
        return False
    rel_file_path = doc_item.get_full_name()
    if doc_item.item_type in [
        DocItemType._file,
        DocItemType._dir,
        DocItemType._repo,
    ]:  # Temporarily do not generate doc for file and above
        return False
    
    current_item = doc_item.father
    while current_item:
        if current_item.item_type == DocItemType._file:
            # If the current file is in the ignore list, or under a path in the ignore list, skip
            if any(
                rel_file_path.startswith(ignore_item) for ignore_item in ignore_list
            ):
                return False
            else:
                return True
        current_item = current_item.father
    return False


@dataclass
class DocItem:
    obj_name: str = ""  # Object name
    item_type: DocItemType = DocItemType._class_function
    item_status: DocItemStatus = DocItemStatus.doc_has_not_been_generated

    code_start_line: int = -1
    code_end_line: int = -1
    md_content: List[str] = field(default_factory=list)  # Store different versions of doc
    content: Dict[Any, Any] = field(default_factory=dict)  # Original stored information

    children: Dict[str, "DocItem"] = field(default_factory=dict)  # Child objects
    father: Optional["DocItem"] = None

    depth: int = 0
    tree_path: List["DocItem"] = field(default_factory=list)  # Entire chain, starting from root
    max_reference_ansce: Optional["DocItem"] = None

    reference_who: List["DocItem"] = field(default_factory=list)  # Who it references
    who_reference_me: List["DocItem"] = field(default_factory=list)  # Who references it
    special_reference_type: List[bool] = field(default_factory=list)

    reference_who_name_list: List[str] = field(
        default_factory=list
    )  # Who it references, this may be old version
    who_reference_me_name_list: List[str] = field(
        default_factory=list
    )  # Who references it, this may be old version

    has_task: bool = False

    multithread_task_id: int = -1  # Task_id in multithreading

    @staticmethod
    def has_ans_relation(now_a: DocItem, now_b: DocItem):
        if now_b in now_a.tree_path:
            return now_b
        if now_a in now_b.tree_path:
            return now_a
        return None

    def get_travel_list(self):
        now_list = [self]
        for _, child in self.children.items():
            now_list = now_list + child.get_travel_list()
        return now_list

    def check_depth(self):
        if len(self.children) == 0:
            self.depth = 0
            return self.depth
        max_child_depth = 0
        for _, child in self.children.items():
            child_depth = child.check_depth()
            max_child_depth = max(child_depth, max_child_depth)
        self.depth = max_child_depth + 1
        return self.depth

    def parse_tree_path(self, now_path):
        self.tree_path = now_path + [self]
        for key, child in self.children.items():
            child.parse_tree_path(self.tree_path)

    def get_file_name(self):
        now = self
        while now is not None and now.item_type != DocItemType._file:
            now = now.father
        if now is not None:
            return now.get_full_name()
        return self.get_full_name()

    def get_full_name(self, strict=False):
        if self.father == None:
            return self.obj_name
        name_list = []
        now = self
        while now != None:
            self_name = now.obj_name
            if strict:
                for name, item in self.father.children.items():
                    if item == now:
                        self_name = name
                        break
                if self_name != now.obj_name:
                    self_name = self_name + "(name_duplicate_version)"
            name_list = [self_name] + name_list
            now = now.father

        name_list = name_list[1:]
        return "/".join(name_list)

    def find(self, recursive_file_path: list) -> Optional[DocItem]:
        assert self.item_type == DocItemType._repo
        pos = 0
        now = self
        while pos < len(recursive_file_path):
            if not recursive_file_path[pos] in now.children.keys():
                return None
            now = now.children[recursive_file_path[pos]]
            pos += 1
        return now

    @staticmethod
    def check_has_task(now_item: DocItem, ignore_list: List[str] = []):
        if need_to_generate(now_item, ignore_list=ignore_list):
            now_item.has_task = True
        for _, child in now_item.children.items():
            DocItem.check_has_task(child, ignore_list)
            now_item.has_task = child.has_task or now_item.has_task

    def print_recursive(
        self,
        indent=0,
        print_content=False,
        diff_status=False,
        ignore_list: List[str] = [],
    ):
        """Recursively print repo object"""

        def print_indent(indent=0):
            if indent == 0:
                return ""
            return "  " * indent + "|-"

        print_obj_name = self.obj_name

        setting: Any = SettingsManager.get_setting()

        if self.item_type == DocItemType._repo:
            print_obj_name = setting.project.target_repo
        if diff_status and need_to_generate(self, ignore_list=ignore_list):
            print(
                print_indent(indent)
                + f"{self.item_type.print_self()}: {print_obj_name} : {self.item_status.name}",
            )
        else:
            print(
                print_indent(indent)
                + f"{self.item_type.print_self()}: {print_obj_name}",
            )
        for child_name, child in self.children.items():
            if diff_status and child.has_task == False:
                continue
            child.print_recursive(
                indent=indent + 1,
                print_content=print_content,
                diff_status=diff_status,
                ignore_list=ignore_list,
            )




@dataclass
class MetaInfo:
    repo_path: Optional[Path] = None
    document_version: str = (
        ""  # Changes over time, "" means not completed, otherwise corresponds to a commit hash of the target repository
    )
    target_repo_hierarchical_tree: "DocItem" = field(
        default_factory=lambda: DocItem()
    )  # The file structure of the entire repo
    white_list: Any[List] = None

    fake_file_reflection: Dict[str, str] = field(default_factory=dict)
    jump_files: List[str] = field(default_factory=list)
    deleted_items_from_older_meta: List[List] = field(default_factory=list)

    in_generation_process: bool = False

    checkpoint_lock: threading.Lock = threading.Lock()

    @staticmethod
    def init_meta_info(file_path_reflections, jump_files) -> "MetaInfo":
        """Initialize metainfo from a repository path"""

        setting: Any = SettingsManager.get_setting()

        project_abs_path = setting.project.target_repo
        print(
            f"{Fore.LIGHTRED_EX}Initializing MetaInfo: {Style.RESET_ALL}from {project_abs_path}"
        )
        file_handler = FileHandler(project_abs_path, None)
        repo_structure = file_handler.generate_overall_structure(
            file_path_reflections, jump_files
        )
        metainfo = MetaInfo.from_project_hierarchy_json(repo_structure)
        metainfo.repo_path = project_abs_path
        metainfo.fake_file_reflection = file_path_reflections
        metainfo.jump_files = jump_files
        return metainfo

    @staticmethod
    def from_checkpoint_path(checkpoint_dir_path: Path) -> "MetaInfo":
        setting: Any = SettingsManager.get_setting()

        project_hierarchy_json_path = checkpoint_dir_path / "project_hierarchy.json"

        with open(project_hierarchy_json_path, "r", encoding="utf-8") as reader:
            project_hierarchy_json = json.load(reader)
        metainfo = MetaInfo.from_project_hierarchy_json(project_hierarchy_json)

        with open(
            checkpoint_dir_path / "meta-info.json", "r", encoding="utf-8"
        ) as reader:
            meta_data = json.load(reader)
            metainfo.repo_path = setting.project.target_repo

            metainfo.document_version = meta_data["doc_version"]
            metainfo.fake_file_reflection = meta_data["fake_file_reflection"]
            metainfo.jump_files = meta_data["jump_files"]
            metainfo.in_generation_process = meta_data["in_generation_process"]
            metainfo.deleted_items_from_older_meta = meta_data[
                "deleted_items_from_older_meta"
            ]

        print(f"{Fore.CYAN}Loading MetaInfo:{Style.RESET_ALL} {checkpoint_dir_path}")
        return metainfo

    def checkpoint(self, target_dir_path: str | Path, flash_reference_relation=False):
        """
        Save the MetaInfo object to the specified directory.

        Args:
            target_dir_path (str | Path): The path to the target directory where the MetaInfo will be saved.
            flash_reference_relation (bool, optional): Whether to include flash reference relation in the saved MetaInfo. Defaults to False.
        """
        with self.checkpoint_lock:
            # Convert target_dir_path to Path object
            target_dir = Path(target_dir_path)
            logger.debug(f"Checkpointing MetaInfo to directory: {target_dir}")

            # Print save success information
            print(f"{Fore.GREEN}MetaInfo is Refreshed and Saved{Style.RESET_ALL}")

            # Create directory (if not exists)
            if not target_dir.exists():
                target_dir.mkdir(parents=True, exist_ok=True)
                logger.debug(f"Created directory: {target_dir}")

            # Save project_hierarchy.json file
            now_hierarchy_json = self.to_hierarchy_json(
                flash_reference_relation=flash_reference_relation
            )
            hierarchy_file = target_dir / "project_hierarchy.json"
            try:
                with hierarchy_file.open("w", encoding="utf-8") as writer:
                    json.dump(now_hierarchy_json, writer, indent=2, ensure_ascii=False)
                logger.debug(f"Saved hierarchy JSON to {hierarchy_file}")
            except IOError as e:
                logger.error(f"Failed to save hierarchy JSON to {hierarchy_file}: {e}")

            # Save meta-info.json file
            meta_info_file = target_dir / "meta-info.json"
            meta = {
                "doc_version": self.document_version,
                "in_generation_process": self.in_generation_process,
                "fake_file_reflection": self.fake_file_reflection,
                "jump_files": self.jump_files,
                "deleted_items_from_older_meta": self.deleted_items_from_older_meta,
            }
            try:
                with meta_info_file.open("w", encoding="utf-8") as writer:
                    json.dump(meta, writer, indent=2, ensure_ascii=False)
                logger.debug(f"Saved meta-info JSON to {meta_info_file}")
            except IOError as e:
                logger.error(f"Failed to save meta-info JSON to {meta_info_file}: {e}")

    def print_task_list(self, task_dict: Dict[int, Task]):
        """Print"""
        task_table = PrettyTable(
            ["task_id", "Doc Generation Reason", "Path", "dependency"]
        )
        for task_id, task_info in task_dict.items():
            remain_str = "None"
            if task_info.dependencies != []:
                remain_str = ",".join(
                    [str(d_task.task_id) for d_task in task_info.dependencies]
                )
                if len(remain_str) > 20:
                    remain_str = remain_str[:8] + "..." + remain_str[-8:]
            task_table.add_row(
                [
                    task_id,
                    task_info.extra_info.item_status.name,
                    task_info.extra_info.get_full_name(strict=True),
                    remain_str,
                ]
            )
        print(task_table)

    def get_all_files(self) -> List[DocItem]:
        files = []

        def walk_tree(now_node):
            if now_node.item_type == DocItemType._file:
                files.append(now_node)
            for _, child in now_node.children.items():
                walk_tree(child)

        walk_tree(self.target_repo_hierarchical_tree)
        return files

    def get_file_item(self, file_path: str) -> Optional[DocItem]:
        """
        Find the DocItem for a given file path.
        """
        path_parts = file_path.split('/')
        current_item = self.target_repo_hierarchical_tree
        for part in path_parts:
            if part in current_item.children:
                current_item = current_item.children[part]
            else:
                return None
        
        if current_item.item_type == DocItemType._file:
            return current_item
        return None

    def find_obj_with_lineno(self, file_node: DocItem, start_line_num) -> DocItem:
        now_node = file_node
        # if
        assert now_node != None
        while len(now_node.children) > 0:
            find_qualify_child = False
            for _, child in now_node.children.items():
                assert child.content != None
                if (
                    child.content["code_start_line"] <= start_line_num
                    and child.content["code_end_line"] >= start_line_num
                ):
                    now_node = child
                    find_qualify_child = True
                    break
            if not find_qualify_child:
                return now_node
        return now_node

    def parse_reference(self):
        if not self.repo_path:
            logger.error("repo_path is not set. Skipping reference parsing.")
            return

        parser_agent = ParserAgent()
        
        # Create a mapping from definition name to DocItem
        def_to_docitem = {}
        
        def map_definitions_to_docitems(now_obj: DocItem):
            if now_obj.item_type not in [DocItemType._repo, DocItemType._dir, DocItemType._file]:
                full_name = now_obj.get_full_name(strict=True)
                def_to_docitem[full_name] = now_obj
            for child in now_obj.children.values():
                map_definitions_to_docitems(child)
        
        map_definitions_to_docitems(self.target_repo_hierarchical_tree)

        all_files = self.get_all_files()
        for file_item in tqdm(all_files, desc="Parsing files for references"):
            file_path = os.path.join(self.repo_path, file_item.get_full_name())
            try:
                parsed_code = parser_agent.parse_file(file_path)
                
                # Process imports
                for imp in parsed_code.imports:
                    referencer_node = self.find_obj_with_lineno(file_item, imp.start_line)
                    # This is a simplification. A real implementation would need to resolve the imported module to a specific file and definition.
                    # For now, we'll just log the import dependency.
                    # logger.debug(f"Reference from {referencer_node.get_full_name()} to module {imp.module}")

                # Process function calls
                for func in parsed_code.functions:
                    referencer_node = self.find_obj_with_lineno(file_item, func.start_line)
                    for call in func.calls_made:
                        definition_node = def_to_docitem.get(call)
                        if referencer_node and definition_node:
                            if DocItem.has_ans_relation(definition_node, referencer_node) is None:
                                if definition_node not in referencer_node.reference_who:
                                    referencer_node.reference_who.append(definition_node)
                                    definition_node.who_reference_me.append(referencer_node)
                
                for cls in parsed_code.classes:
                    for method in cls.methods:
                        referencer_node = self.find_obj_with_lineno(file_item, method.start_line)
                        for call in method.calls_made:
                            definition_node = def_to_docitem.get(call)
                            if referencer_node and definition_node:
                                if DocItem.has_ans_relation(definition_node, referencer_node) is None:
                                    if definition_node not in referencer_node.reference_who:
                                        referencer_node.reference_who.append(definition_node)
                                        definition_node.who_reference_me.append(referencer_node)

            except Exception as e:
                logger.error(f"Failed to parse {file_path}: {e}")

    def get_task_manager(self, now_node: DocItem, task_available_func) -> TaskManager:
        doc_items = now_node.get_travel_list()
        if self.white_list != None:

            def in_white_list(item: DocItem):
                for cont in self.white_list:
                    if (
                        item.get_file_name() == cont["file_path"]
                        and item.obj_name == cont["id_text"]
                    ):
                        return True
                return False

            doc_items = list(filter(in_white_list, doc_items))
        doc_items = list(filter(task_available_func, doc_items))
        doc_items = sorted(doc_items, key=lambda x: x.depth)  # Leaf nodes first
        deal_items = []
        task_manager = TaskManager()
        bar = tqdm(total=len(doc_items), desc="parsing topology task-list")
        while doc_items:
            min_break_level = 1e7
            target_item = None
            for item in doc_items:
                best_break_level = 0
                second_best_break_level = 0
                for _, child in item.children.items():  # Father depends on child relationship must be followed
                    if task_available_func(child) and (child not in deal_items):
                        best_break_level += 1
                for referenced, special in zip(
                    item.reference_who, item.special_reference_type
                ):
                    if task_available_func(referenced) and (
                        referenced not in deal_items
                    ):
                        best_break_level += 1
                    if (
                        task_available_func(referenced)
                        and (not special)
                        and (referenced not in deal_items)
                    ):
                        second_best_break_level += 1
                if best_break_level == 0:
                    min_break_level = -1
                    target_item = item
                    break
                if second_best_break_level < min_break_level:
                    target_item = item
                    min_break_level = second_best_break_level

            if target_item is None:
                # This should not happen if doc_items is not empty, but as a safeguard:
                logger.error("Could not find a suitable item to process, breaking loop.")
                break

            if min_break_level > 0:
                print(
                    f"circle-reference(second-best still failed), level={min_break_level}: {target_item.get_full_name()}"
                )

            item_denp_task_ids = []
            for _, child in target_item.children.items():
                if child.multithread_task_id != -1:
                    assert child.multithread_task_id in task_manager.task_dict.keys()
                    item_denp_task_ids.append(child.multithread_task_id)
            for referenced_item in target_item.reference_who:
                if referenced_item.multithread_task_id in task_manager.task_dict.keys():
                    item_denp_task_ids.append(referenced_item.multithread_task_id)
            item_denp_task_ids = list(set(item_denp_task_ids))  # Deduplicate
            if task_available_func == None or task_available_func(target_item):
                task_id = task_manager.add_task(
                    dependency_task_id=item_denp_task_ids, extra=target_item
                )
                target_item.multithread_task_id = task_id
            deal_items.append(target_item)
            doc_items.remove(target_item)
            bar.update(1)

        return task_manager

    def get_topology(self, task_available_func) -> TaskManager:
        """Calculate the topological order of all objects in the repo"""
        self.parse_reference()
        task_manager = self.get_task_manager(
            self.target_repo_hierarchical_tree, task_available_func=task_available_func
        )
        return task_manager

    def to_hierarchy_json(self, flash_reference_relation=False):
        hierachy_json = {}
        file_item_list = self.get_all_files()
        for file_item in file_item_list:
            file_hierarchy_content = []

            def walk_file(now_obj: DocItem):
                nonlocal file_hierarchy_content, flash_reference_relation
                temp_json_obj = now_obj.content
                temp_json_obj["name"] = now_obj.obj_name
                temp_json_obj["type"] = now_obj.item_type.to_str()
                temp_json_obj["md_content"] = now_obj.md_content
                temp_json_obj["item_status"] = now_obj.item_status.name
                if now_obj.father and now_obj.father.item_type != DocItemType._file:
                    temp_json_obj["parent"] = now_obj.father.obj_name
                else:
                    temp_json_obj["parent"] = None

                if flash_reference_relation:
                    temp_json_obj["who_reference_me"] = [
                        cont.get_full_name(strict=True)
                        for cont in now_obj.who_reference_me
                    ]
                    temp_json_obj["reference_who"] = [
                        cont.get_full_name(strict=True)
                        for cont in now_obj.reference_who
                    ]
                    temp_json_obj["special_reference_type"] = (
                        now_obj.special_reference_type
                    )
                else:
                    temp_json_obj["who_reference_me"] = (
                        now_obj.who_reference_me_name_list
                    )
                    temp_json_obj["reference_who"] = now_obj.reference_who_name_list
                    # temp_json_obj["special_reference_type"] =
                file_hierarchy_content.append(temp_json_obj)

                for _, child in now_obj.children.items():
                    walk_file(child)

            for _, child in file_item.children.items():
                walk_file(child)
            hierachy_json[file_item.get_full_name()] = file_hierarchy_content
        return hierachy_json

    def _map(self, deal_func: Callable):
        """Perform the same operation on all nodes"""

        def travel(now_item: DocItem):
            deal_func(now_item)
            for _, child in now_item.children.items():
                travel(child)

        travel(self.target_repo_hierarchical_tree)

    def load_doc_from_older_meta(self, older_meta: MetaInfo):
        """older_meta is the old version of meta info that has already generated doc"""
        logger.info("merge doc from an older version of metainfo")
        root_item = self.target_repo_hierarchical_tree  # Root node of the new version
        deleted_items = []

        def find_item(now_item: DocItem) -> Optional[DocItem]:
            """
            Find an item in the new version of meta based on its original item.

            Args:
                now_item (DocItem): The original item to be found in the new version of meta.

            Returns:
                Optional[DocItem]: The corresponding item in the new version of meta if found, otherwise None.
            """
            nonlocal root_item
            if now_item.father is None:  # The root node can always be found
                return root_item
            father_find_result = find_item(now_item.father)
            if not father_find_result:
                return None
            # Note: Here need to consider that now_item.obj_name may have duplicates, not necessarily equal
            real_name = None
            if now_item.father:
                for child_real_name, temp_item in now_item.father.children.items():
                    if temp_item == now_item:
                        real_name = child_real_name
                        break
            if real_name is None:
                return None
            # if real_name != now_item.obj_name:
            #     import pdb; pdb.set_trace()
            if real_name in father_find_result.children.keys():
                result_item = father_find_result.children[real_name]
                return result_item
            return None

        def travel(now_older_item: DocItem):  # Only find if the source code has been modified
            # if now_older_item.get_full_name() == "autogen/_pydantic.py/type2schema":
            #     import pdb; pdb.set_trace()
            result_item = find_item(now_older_item)
            if not result_item:  # Cannot find the original item in the new version file, rollback
                deleted_items.append(
                    [now_older_item.get_full_name(), now_older_item.item_type.name]
                )
                return
            result_item.md_content = now_older_item.md_content
            result_item.item_status = now_older_item.item_status
            # if result_item.obj_name == "run":
            #     import pdb; pdb.set_trace()
            if "code_content" in now_older_item.content.keys():
                assert "code_content" in result_item.content.keys()
                if (
                    now_older_item.content["code_content"]
                    != result_item.content["code_content"]
                ):  # Source code modified
                    result_item.item_status = DocItemStatus.code_changed

            for _, child in now_older_item.children.items():
                travel(child)

        travel(older_meta.target_repo_hierarchical_tree)
        self.parse_reference()
        def travel2(now_older_item: DocItem):
            result_item = find_item(now_older_item)
            if not result_item:  # Cannot find the original item in the new version file, rollback
                return
            """Whether the people referenced by result_item have changed"""
            new_reference_names = [
                name.get_full_name(strict=True) for name in result_item.who_reference_me
            ]
            old_reference_names = now_older_item.who_reference_me_name_list
            # if now_older_item.get_full_name() == "autogen/_pydantic.py/type2schema":
            #     import pdb; pdb.set_trace()
            if not (set(new_reference_names) == set(old_reference_names)) and (
                result_item.item_status == DocItemStatus.doc_up_to_date
            ):
                if set(new_reference_names) <= set(
                    old_reference_names
                ):  # Old referencer includes new referencer
                    result_item.item_status = DocItemStatus.referencer_not_exist
                else:
                    result_item.item_status = DocItemStatus.add_new_referencer
            for _, child in now_older_item.children.items():
                travel2(child)

        travel2(older_meta.target_repo_hierarchical_tree)

        self.deleted_items_from_older_meta = deleted_items

    @staticmethod
    def from_project_hierarchy_path(repo_path: str) -> MetaInfo:
        project_hierarchy_json_path = os.path.join(repo_path, "project_hierarchy.json")
        logger.info(f"parsing from {project_hierarchy_json_path}")
        if not os.path.exists(project_hierarchy_json_path):
            raise NotImplementedError("Invalid operation detected")

        with open(project_hierarchy_json_path, "r", encoding="utf-8") as reader:
            project_hierarchy_json = json.load(reader)
        return MetaInfo.from_project_hierarchy_json(project_hierarchy_json)

    @staticmethod
    def from_project_hierarchy_json(project_hierarchy_json) -> "MetaInfo":
        setting: Any = SettingsManager.get_setting()

        target_meta_info = MetaInfo(
            # repo_path=repo_path,
            target_repo_hierarchical_tree=DocItem(  # Root node
                item_type=DocItemType._repo,
                obj_name="full_repo",
            )
        )

        for file_name, file_content in tqdm(
            project_hierarchy_json.items(), desc="parsing parent relationship"
        ):
            # First parse file archi
            if not os.path.exists(os.path.join(str(setting.project.target_repo), file_name)):
                logger.info(f"deleted content: {file_name}")
                continue
            elif (
                os.path.getsize(os.path.join(str(setting.project.target_repo), file_name))
                == 0
            ):
                logger.info(f"blank content: {file_name}")
                continue

            recursive_file_path = file_name.split("/")
            pos = 0
            now_structure = target_meta_info.target_repo_hierarchical_tree
            while pos < len(recursive_file_path) - 1:
                if recursive_file_path[pos] not in now_structure.children.keys():
                    now_structure.children[recursive_file_path[pos]] = DocItem(
                        item_type=DocItemType._dir,
                        md_content=[],
                        obj_name=recursive_file_path[pos],
                    )
                    now_structure.children[
                        recursive_file_path[pos]
                    ].father = now_structure
                now_structure = now_structure.children[recursive_file_path[pos]]
                pos += 1
            if recursive_file_path[-1] not in now_structure.children.keys():
                now_structure.children[recursive_file_path[pos]] = DocItem(
                    item_type=DocItemType._file,
                    obj_name=recursive_file_path[-1],
                )
                now_structure.children[recursive_file_path[pos]].father = now_structure

            # Then parse file content
            assert type(file_content) == list
            file_item = target_meta_info.target_repo_hierarchical_tree.find(
                recursive_file_path
            )
            if not file_item or file_item.item_type != DocItemType._file:
                continue
            """Use class segment tree method:
            1. First parse all nodes, then find parent-child relationships
            2. The parent of a node is the smallest node among all nodes that contain its code range
            Complexity is O(n^2)
            3. Finally handle the type of nodes
            """

            obj_item_list: List[DocItem] = []
            for value in file_content:
                obj_doc_item = DocItem(
                    obj_name=value["name"],
                    content=value,
                    md_content=value["md_content"],
                    code_start_line=value["code_start_line"],
                    code_end_line=value["code_end_line"],
                )
                if "item_status" in value.keys():
                    obj_doc_item.item_status = DocItemStatus[value["item_status"]]
                if "reference_who" in value.keys():
                    obj_doc_item.reference_who_name_list = value["reference_who"]
                if "special_reference_type" in value.keys():
                    obj_doc_item.special_reference_type = value[
                        "special_reference_type"
                    ]
                if "who_reference_me" in value.keys():
                    obj_doc_item.who_reference_me_name_list = value["who_reference_me"]
                obj_item_list.append(obj_doc_item)

            # Next find possible parents
            for item in obj_item_list:
                potential_father = None
                for other_item in obj_item_list:

                    def code_contain(item, other_item) -> bool:
                        if (
                            other_item.code_end_line == item.code_end_line
                            and other_item.code_start_line == item.code_start_line
                        ):
                            return False
                        if (
                            other_item.code_end_line < item.code_end_line
                            or other_item.code_start_line > item.code_start_line
                        ):
                            return False
                        return True

                    if code_contain(item, other_item):
                        if potential_father == None or (
                            (other_item.code_end_line - other_item.code_start_line)
                            < (
                                potential_father.code_end_line
                                - potential_father.code_start_line
                            )
                        ):
                            potential_father = other_item

                if potential_father == None:
                    potential_father = file_item
                item.father = potential_father
                child_name = item.obj_name
                if child_name in potential_father.children.keys():
                    # If there is a duplicate name at the same level, rename to xxx_i form
                    now_name_id = 0
                    while (
                        child_name + f"_{now_name_id}"
                    ) in potential_father.children.keys():
                        now_name_id += 1
                    child_name = child_name + f"_{now_name_id}"
                    logger.warning(
                        f"Name duplicate in {file_item.get_full_name()}: rename to {item.obj_name}->{child_name}"
                    )
                potential_father.children[child_name] = item
                # print(f"{potential_father.get_full_name()} -> {item.get_full_name()}")

            def change_items(now_item: DocItem):
                if now_item.item_type != DocItemType._file:
                    if now_item.content["type"] == "ClassDef":
                        now_item.item_type = DocItemType._class
                    elif now_item.content["type"] == "FunctionDef":
                        now_item.item_type = DocItemType._function
                        if now_item.father and now_item.father.item_type == DocItemType._class:
                            now_item.item_type = DocItemType._class_function
                        elif now_item.father and now_item.father.item_type in [
                            DocItemType._function,
                            DocItemType._sub_function,
                        ]:
                            now_item.item_type = DocItemType._sub_function
                for _, child in now_item.children.items():
                    change_items(child)

            change_items(file_item)

        target_meta_info.target_repo_hierarchical_tree.parse_tree_path(now_path=[])
        target_meta_info.target_repo_hierarchical_tree.check_depth()
        return target_meta_info


if __name__ == "__main__":
    # This is an example of how to use the MetaInfo class.
    # You would need to provide a valid path to a project_hierarchy.json file.
    # For example:
    # repo_path = "path/to/your/project_hierarchy.json"
    # with open(repo_path, "r", encoding="utf-8") as reader:
    #     project_hierarchy_json = json.load(reader)
    # meta = MetaInfo.from_project_hierarchy_json(project_hierarchy_json)
    # meta.target_repo_hierarchical_tree.print_recursive()
    # topology_list = meta.get_topology(lambda x: True)
    pass
