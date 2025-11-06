# codedoc/runner.py (UPDATED WITH CHUNKING SUPPORT)
"""
Updated Runner with integrated diff chunking support.

Key changes:
1. State now includes diff_chunks and file_groups
2. Workflow optimized for grouped chunk processing
3. Backward compatible with existing functionality
"""

from __future__ import annotations
import time
from pathlib import Path
from dotenv import load_dotenv
from settings import SettingsManager
import json
import os
import shutil
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from colorama import Fore, Style
from typing import TYPE_CHECKING, TypedDict, Any, List

if TYPE_CHECKING:
    pass
from langgraph.graph import StateGraph, END

# Import the enhanced agents
from agents.change_detector_agent import EnhancedChangeDetectorAgent
from agents.doc_generator_agent import OptimizedDocGeneratorAgent
from agents.markdown_refresher_agent import MarkdownRefresherAgent
from agents.git_manager_agent import GitManagerAgent
from agents.excel_generator_agent import ExcelGeneratorAgent

from change_detector import ChangeDetector
from chat_engine import ChatEngine
from doc_meta_info import DocItem, MetaInfo, need_to_generate
from file_handler import FileHandler
from log import logger
from project_manager import ProjectManager
from utils.meta_info_utils import make_fake_files
from diff_chunker import DiffChunk, FileChunkGroup


class State(TypedDict):
    """Enhanced state with diff chunking support"""
    meta_info: Any  # MetaInfo
    in_generation_process: bool
    document_version: str
    task_manager: Any
    changes: dict
    unstaged_files: list
    # NEW: Chunking-related fields
    diff_chunks: List[DiffChunk]
    file_groups: List[FileChunkGroup]
    use_chunking: bool  # Flag to enable/disable chunking


class Runner:
    def __init__(self):
        setting = SettingsManager.get_setting()
        self.setting = setting
        self.git_manager_agent = GitManagerAgent(None)

        if setting.project.source_url:
            # Create a repository-specific directory
            repo_name = Path(setting.project.source_url).stem
            repo_dir = Path("run_results") / repo_name
            repo_dir.mkdir(parents=True, exist_ok=True)

            # Clone the repo into the specific directory
            self.setting.project.target_repo = self.git_manager_agent.clone_repo(
                setting.project.source_url, target_dir=str(repo_dir)
            )

        if not self.setting.project.target_repo:
            raise ValueError("Target repository path is not configured.")

        # Ensure target_repo is a Path object
        self.setting.project.target_repo = Path(self.setting.project.target_repo)

        self.absolute_project_hierarchy_path = (
            self.setting.project.target_repo / setting.project.hierarchy_name
        )
        self.project_manager = ProjectManager(
            repo_path=self.setting.project.target_repo
        )
        self.change_detector = ChangeDetector(
            repo_path=self.setting.project.target_repo
        )
        self.chat_engine = ChatEngine(project_manager=self.project_manager)
        
        # Initialize meta_info
        if not self.absolute_project_hierarchy_path.exists():
            file_path_reflections, jump_files = make_fake_files()
            self.meta_info = MetaInfo.init_meta_info(file_path_reflections, jump_files)
            self.meta_info.checkpoint(
                target_dir_path=self.absolute_project_hierarchy_path
            )
        else:
            self.meta_info = MetaInfo.from_checkpoint_path(
                self.absolute_project_hierarchy_path
            )
        self.meta_info.checkpoint(
            target_dir_path=self.absolute_project_hierarchy_path
        )
        self.runner_lock = threading.Lock()
        
        # Initialize agents with enhanced versions
        self.change_detector_agent = EnhancedChangeDetectorAgent(self.change_detector)
        self.doc_generator_agent = OptimizedDocGeneratorAgent(self.chat_engine, self.meta_info)
        self.markdown_refresher_agent = MarkdownRefresherAgent(self.meta_info)
        self.excel_generator_agent = ExcelGeneratorAgent()
        self.git_manager_agent.change_detector = self.change_detector

    def build_graph(self):
        """Build the LangGraph workflow with enhanced chunking support"""
        
        def init_node(state: State) -> State:
            """Initialize the workflow with chunking support"""
            logger.info("Starting to generate documentation")
            
            check_task_available_func = partial(
                need_to_generate, ignore_list=self.setting.project.ignore_list
            )
            
            # Determine if this is a fresh start or update
            if state["meta_info"].document_version == "":
                # Fresh start - full generation
                state["in_generation_process"] = True
                state["use_chunking"] = False  # Use task-based approach for full generation
                logger.info("Init a new task-list (full generation mode)")
                state["task_manager"] = state["meta_info"].get_topology(check_task_available_func)
                state["changes"] = {}
                state["diff_chunks"] = []
                state["file_groups"] = []
            else:
                # Update mode - use chunking
                state["use_chunking"] = True
                logger.info("Starting incremental update with diff chunking")
                
                file_path_reflections, jump_files = make_fake_files()
                new_meta_info = MetaInfo.init_meta_info(file_path_reflections, jump_files)
                new_meta_info.load_doc_from_older_meta(state["meta_info"])
                state["meta_info"] = new_meta_info
                state["in_generation_process"] = True
                
                # Detect changes with chunking
                change_result = self.change_detector_agent.detect_changes(state)
                state["changes"] = change_result["changes"]
                state["diff_chunks"] = change_result["diff_chunks"]
                state["file_groups"] = change_result["file_groups"]
                
                # Create task manager for non-chunked items if needed
                state["task_manager"] = state["meta_info"].get_task_manager(
                    state["meta_info"].target_repo_hierarchical_tree,
                    task_available_func=check_task_available_func,
                )
                
                # Log deleted items
                for item_name, item_type in state["meta_info"].deleted_items_from_older_meta:
                    print(
                        f"{Fore.LIGHTMAGENTA_EX}[Dir/File/Obj Delete Detected]: {Style.RESET_ALL} {item_type} {item_name}"
                    )
                
                # Log change summary
                if state["diff_chunks"]:
                    summary = self.change_detector_agent.get_chunk_summary(state["diff_chunks"])
                    logger.info(f"\n{summary}")
            
            task_dict = state["task_manager"].task_dict
            logger.info(f"Tasks to be processed: {len(task_dict)}")
            
            if state["task_manager"].all_success and not state.get("file_groups"):
                logger.info(
                    "No tasks in the queue, all documents are completed and up to date."
                )
            
            return state

        def process_tasks_node(state: State) -> State:
            """Process documentation generation with chunking support"""
            logger.info("Processing documentation tasks")
            
            if state.get("use_chunking") and state.get("file_groups"):
                # Use new chunked approach
                logger.info(f"Using chunked approach for {len(state['file_groups'])} file groups")
                result = self.doc_generator_agent._generate_docs_from_groups(state)
            else:
                # Use traditional task-based approach
                logger.info("Using traditional task-based approach")
                result = self.doc_generator_agent._generate_docs_from_tasks(state)
            
            state["meta_info"] = result["meta_info"]
            return state

        def refresh_node(state: State) -> State:
            """Refresh markdown documents"""
            self.markdown_refresher_agent.refresh_markdown(state)
            return state

        def generate_excel_node(state: State) -> State:
            """Generate Excel files from markdown"""
            logger.info("Generating Excel files from markdown")
            if self.setting.project.target_repo:
                markdown_docs_path = self.setting.project.target_repo / self.setting.project.markdown_docs_name
                if markdown_docs_path.exists():
                    for md_file in markdown_docs_path.rglob("*.md"):
                        with open(md_file, "r", encoding="utf-8") as f:
                            content = f.read()
                        
                        output_excel_path = md_file.with_suffix(".xlsx")
                        self.excel_generator_agent.generate_excel(content, str(output_excel_path))
            return state

        def checkpoint_node(state: State) -> State:
            """Checkpoint the meta_info"""
            state["meta_info"].in_generation_process = False
            state["meta_info"].document_version = (
                self.change_detector.repo.head.commit.hexsha
            )
            state["meta_info"].checkpoint(
                target_dir_path=self.absolute_project_hierarchy_path,
                flash_reference_relation=True,
            )
            logger.info(f"Doc has been forwarded to the latest version")
            return state

        def git_node(state: State) -> State:
            """Manage git operations"""
            self.git_manager_agent.manage_git(state)
            return state

        def decide_continue(state: State) -> str:
            """Decide whether to continue or end"""
            # Check if there are tasks or file groups to process
            has_tasks = not state["task_manager"].all_success
            has_chunks = len(state.get("file_groups", [])) > 0
            
            if has_tasks or has_chunks:
                return "continue"
            return "end"

        # Build the graph
        graph = StateGraph(State)
        
        # Add nodes
        graph.add_node("init", init_node)
        graph.add_node("process_tasks", process_tasks_node)
        graph.add_node("refresh", refresh_node)
        graph.add_node("generate_excel", generate_excel_node)
        graph.add_node("checkpoint", checkpoint_node)
        graph.add_node("git", git_node)
        
        # Define edges
        graph.set_entry_point("init")
        graph.add_conditional_edges(
            "init", 
            decide_continue, 
            {"end": END, "continue": "process_tasks"}
        )
        graph.add_edge("process_tasks", "refresh")
        graph.add_edge("refresh", "generate_excel")
        graph.add_edge("generate_excel", "checkpoint")
        graph.add_edge("checkpoint", "git")
        graph.add_edge("git", END)
        
        return graph.compile()
    
    def run(self):
        """Run the documentation generation workflow"""
        app = self.build_graph()
        
        initial_state = {
            "meta_info": self.meta_info,
            "in_generation_process": self.meta_info.in_generation_process,
            "document_version": self.meta_info.document_version,
            "task_manager": None,
            "changes": {},
            "unstaged_files": [],
            # Initialize chunking fields
            "diff_chunks": [],
            "file_groups": [],
            "use_chunking": False
        }
        
        try:
            logger.info("=" * 70)
            logger.info("STARTING DOCUMENTATION GENERATION WORKFLOW")
            logger.info("=" * 70)
            
            result = app.invoke(initial_state)
            self.meta_info = result["meta_info"]
            
            logger.info("=" * 70)
            logger.info("WORKFLOW COMPLETED SUCCESSFULLY")
            logger.info("=" * 70)
            
            # Push to docs repo if configured
            if self.setting.project.docs_url and self.setting.project.target_repo:
                docs_path = self.setting.project.target_repo / self.setting.project.markdown_docs_name
                docs_repo_path = docs_path.parent.parent / "docs_repo"
                if not (docs_repo_path / ".git").exists():
                    self.git_manager_agent.push_docs(self.setting.project.docs_url, docs_path)
                else:
                    repo = self.git_manager_agent.push_docs(self.setting.project.docs_url, docs_path)
                    repo.remotes.origin.pull()
                    repo.git.add(A=True)
                    if repo.is_dirty(untracked_files=True):
                        logger.info("Committing changes...")
                        repo.index.commit("Update documentation")
                        logger.info("Pushing changes to remote...")
                        repo.remotes.origin.push()
                        logger.success("Successfully pushed documentation to the repository.")
                    else:
                        logger.info("No changes to push.")

        except Exception as e:
            logger.error(f"Error in workflow: {e}", exc_info=True)
            raise
        finally:
            # Cleanup temporary repo if cloned
            # if self.setting.project.source_url and self.setting.project.target_repo:
            #     time.sleep(1)  # Allow file handles to close
            #     try:
            #         shutil.rmtree(self.setting.project.target_repo)
            #         logger.info(f"Cleaned up temporary repository: {self.setting.project.target_repo}")
            #     except PermissionError as e:
            #         logger.warning(
            #             f"Could not delete temporary repo: {e}. "
            #             f"You may need to delete it manually: {self.setting.project.target_repo}"
            #         )
            pass

    # Keep legacy methods for backward compatibility
    def get_all_pys(self, directory):
        python_files = []
        for root, _, files in os.walk(directory):
            for file in files:
                if file.endswith(".py"):
                    python_files.append(os.path.join(root, file))
        return python_files

    def to_markdown(self, item, now_level: int) -> str:
        markdown_content = (
            "#" * now_level + f" {item.item_type.to_str()} {item.obj_name}"
        )
        if "params" in item.content.keys() and item.content["params"]:
            markdown_content += f"({', '.join(item.content['params'])})"
        markdown_content += "\n"
        if item.md_content:
            markdown_content += f"{item.md_content[-1]}\n"
        else:
            markdown_content += "Doc is waiting to be generated...\n"
        for child in item.children.values():
            markdown_content += self.to_markdown(child, now_level + 1)
            markdown_content += "***\n"
        return markdown_content


if __name__ == "__main__":
    load_dotenv()
    runner = Runner()
    runner.run()
