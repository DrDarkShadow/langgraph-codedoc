# file_handler.py
# FileHandler class, implements read and write operations on files, here files include markdown files and python files
# repo_agent/file_handler.py
import json
import os
from pathlib import Path

import git
from colorama import Fore, Style
from tqdm import tqdm

from log import logger
from utils.gitignore_checker import GitignoreChecker
from utils.meta_info_utils import latest_verison_substring
from code_analysis.parser_agent import CodeParserAgent


class FileHandler:

    def __init__(self, repo_path, file_path):
        self.file_path = file_path  # Here file_path is the path relative to the repository root directory
        self.repo_path = repo_path
        self.parser_agent = CodeParserAgent(
            grammars_dir="code_analysis/grammars",
            queries_dir="code_analysis/queries",
        )

        from settings import SettingsManager
        setting = SettingsManager.get_setting()

        if setting.project.target_repo:
            self.project_hierarchy = (
                setting.project.target_repo / setting.project.hierarchy_name
            )
        else:
            self.project_hierarchy = (
                Path(self.repo_path) / setting.project.hierarchy_name
            )

    def read_file(self):

        abs_file_path = os.path.join(self.repo_path, self.file_path)

        with open(abs_file_path, "r", encoding="utf-8") as file:
            content = file.read()
        return content

    def get_obj_code_info(
        self, code_type, code_name, start_line, end_line, params, file_path=None
    ):
        code_info = {}
        code_info["type"] = code_type
        code_info["name"] = code_name
        code_info["md_content"] = []
        code_info["code_start_line"] = start_line
        code_info["code_end_line"] = end_line
        code_info["params"] = params

        # Determine which file path to use
        path_to_read = file_path if file_path is not None else self.file_path

        with open(
            os.path.join(self.repo_path, path_to_read),
            "r",
            encoding="utf-8",
        ) as code_file:
            lines = code_file.readlines()
            code_content = "".join(lines[start_line - 1 : end_line])
            # Get the position of the object name in the first line of code
            name_column = lines[start_line - 1].find(code_name)
            # Determine if there is 'return' in the code
            if "return" in code_content:
                have_return = True
            else:
                have_return = False

            code_info["have_return"] = have_return
            code_info["code_content"] = code_content
            code_info["name_column"] = name_column

        return code_info

    def write_file(self, file_path, content):
        if file_path.startswith("/"):
            # Remove the leading '/'
            file_path = file_path[1:]

        abs_file_path = os.path.join(self.repo_path, file_path)
        os.makedirs(os.path.dirname(abs_file_path), exist_ok=True)
        with open(abs_file_path, "w", encoding="utf-8") as file:
            file.write(content)

    def get_modified_file_versions(self):
        repo = git.Repo(self.repo_path)

        # Read the file in the current working directory (current version)
        current_version_path = os.path.join(self.repo_path, self.file_path)
        with open(current_version_path, "r", encoding="utf-8") as file:
            current_version = file.read()

        # Get the file version from the last commit (previous version)
        commits = list(repo.iter_commits(paths=self.file_path, max_count=1))
        previous_version = None
        if commits:
            commit = commits[0]
            try:
                previous_version = (
                    (commit.tree / self.file_path).data_stream.read().decode("utf-8")
                )
            except KeyError:
                previous_version = None  # The file may be newly added and not present in previous commits

        return current_version, previous_version

    def get_functions_and_classes(self, code_content, file_path=None):
        functions_and_classes = []
        try:
            # Use the file_path to help with language detection if available
            parsed_code = self.parser_agent.parse(code_content, filename=file_path)

            # Process functions
            for func in parsed_code.functions:
                params = [p['name'] for p in func.parameters]
                functions_and_classes.append(
                    ("FunctionDef", func.name, func.start_line, func.end_line, params)
                )

            # Process classes and their methods
            for cls in parsed_code.classes:
                functions_and_classes.append(
                    ("ClassDef", cls.name, cls.start_line, cls.end_line, [])
                )
                for method in cls.methods:
                    params = [p['name'] for p in method.parameters]
                    functions_and_classes.append(
                        ("FunctionDef", method.name, method.start_line, method.end_line, params)
                    )
        except Exception as e:
            # Log the error but don't crash if a file can't be parsed
            logger.error(f"Could not parse content with tree-sitter: {e}")

        return functions_and_classes

    def generate_file_structure(self, file_path):

        with open(os.path.join(self.repo_path, file_path), "r", encoding="utf-8") as f:
            content = f.read()
            structures = self.get_functions_and_classes(content, file_path)
            file_objects = []  # Stored as a list
            for struct in structures:
                structure_type, name, start_line, end_line, params = struct
                code_info = self.get_obj_code_info(
                    structure_type, name, start_line, end_line, params, file_path
                )
                file_objects.append(code_info)

        return file_objects

    def generate_overall_structure(self, file_path_reflections, jump_files) -> dict:

        repo_structure = {}
        gitignore_checker = GitignoreChecker(
            directory=self.repo_path,
            gitignore_path=os.path.join(self.repo_path, ".gitignore"),
        )

        bar = tqdm(gitignore_checker.check_files_and_folders())
        for not_ignored_files in bar:
            normal_file_names = not_ignored_files
            if not_ignored_files in jump_files:
                print(
                    f"{Fore.LIGHTYELLOW_EX}[File-Handler] Unstaged AddFile, ignore this file: {Style.RESET_ALL}{normal_file_names}"
                )
                continue
            elif not_ignored_files.endswith(latest_verison_substring):
                print(
                    f"{Fore.LIGHTYELLOW_EX}[File-Handler] Skip Latest Version, Using Git-Status Version]: {Style.RESET_ALL}{normal_file_names}"
                )
                continue
           
            try:
                repo_structure[normal_file_names] = self.generate_file_structure(
                    not_ignored_files
                )
            except Exception as e:
                logger.error(
                    f"Alert: An error occurred while generating file structure for {not_ignored_files}: {e}"
                )
                continue
            bar.set_description(f"generating repo structure: {not_ignored_files}")
        return repo_structure

    def convert_to_markdown_file(self, file_path=None):
        with open(self.project_hierarchy, "r", encoding="utf-8") as f:
            json_data = json.load(f)

        if file_path is None:
            file_path = self.file_path

        # Find the file object in json_data that matches file_path

        file_dict = json_data.get(file_path)

        if file_dict is None:
            raise ValueError(
                f"No file object found for {self.file_path} in project_hierarchy.json"
            )

        markdown = ""
        parent_dict = {}
        
        # Use a dictionary for faster lookups
        file_dict_by_name = {obj["name"]: obj for obj in file_dict}

        objects = sorted(file_dict, key=lambda obj: obj["code_start_line"])
        for obj in objects:
            if obj.get("parent") is not None:
                parent_dict[obj["name"]] = obj["parent"]

        current_parent = None
        for obj in objects:
            level = 1
            parent = obj.get("parent")
            while parent is not None:
                level += 1
                parent = parent_dict.get(parent)

            if level == 1 and current_parent is not None:
                markdown += "***\n"
            
            current_parent = obj["name"]
            params_str = ""
            if obj["type"] in ["FunctionDef", "AsyncFunctionDef"]:
                params_str = "()"
                if obj["params"]:
                    params_str = f"({', '.join(obj['params'])})"
            
            markdown += f"{'#' * level} {obj['type']} {obj['name']}{params_str}:\n"
            
            # Join all markdown content, not just the last item
            if obj.get("md_content"):
                markdown += "\n".join(obj["md_content"]) + "\n"
            else:
                markdown += "\n"

        markdown += "***\n"

        return markdown
