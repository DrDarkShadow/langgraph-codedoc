# code/agents/markdown_refresher_agent.py
from typing import TypedDict, Dict, List, Optional
from pathlib import Path
import shutil
import time
from tqdm import tqdm
from log import logger
from settings import SettingsManager
from doc_meta_info import MetaInfo, DocItem
from utils import documentation_writer

class State(TypedDict):
    meta_info: MetaInfo
    in_generation_process: bool
    document_version: str
    task_manager: Optional[Dict]
    changes: Dict
    unstaged_files: List[str]

class MarkdownRefresherAgent:
    def __init__(self, meta_info: MetaInfo):
        self.setting = SettingsManager.get_setting()
        self.meta_info = meta_info

    def to_markdown(self, item: DocItem, now_level: int) -> str:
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

    def refresh_markdown(self, state: State) -> State:
        logger.info("MarkdownRefresherAgent: Refreshing markdown.")
        if not self.setting.project.target_repo:
            logger.error("Target repository path is not set.")
            return state
            
        meta_info = state['meta_info']
        # Construct the path to the docs_repo directory
        docs_repo_path = Path(self.setting.project.target_repo).parent / "docs_repo"
        markdown_folder = docs_repo_path

        # Ensure the markdown directory exists
        markdown_folder.mkdir(parents=True, exist_ok=True)

        # Get all file items from the meta info
        all_files = meta_info.get_all_files()
        if not all_files:
            logger.info("No files found in meta info to refresh.")
            return state

        logger.info(f"Refreshing markdown for {len(all_files)} files.")

        for file_item in tqdm(all_files):
            if not file_item:
                logger.warning(f"Encountered an empty file item, skipping.")
                continue
            # Check document content
            def recursive_check(doc_item) -> bool:
                if doc_item.md_content:
                    return True
                for child in doc_item.children.values():
                    if recursive_check(child):
                        return True
                return False

            if not recursive_check(file_item):
                logger.debug(
                    f"No documentation content for: {file_item.get_full_name()}, skipping."
                )
                continue

            # Generate markdown content
            markdown = ""
            for child in file_item.children.values():
                markdown += self.to_markdown(child, 2)

            if not markdown:
                logger.warning(
                    f"No markdown content generated for: {file_item.get_full_name()}"
                )
                continue

            # Determine and create file paths based on the new structure
            relative_path = Path(file_item.get_full_name())
            
            # Path for the .docx file in the root of the docs_repo
            abs_docx_path = (markdown_folder / relative_path.name).with_suffix(".docx")
            
            # Path for the .md file in the 'markdown' subdirectory
            md_specific_folder = markdown_folder / "markdown"
            md_specific_folder.mkdir(parents=True, exist_ok=True)
            abs_md_path = (md_specific_folder / relative_path).with_suffix(".md")

            logger.debug(f"Writing DOCX to: {abs_docx_path}")
            logger.debug(f"Writing Markdown to: {abs_md_path}")

            # Ensure directories exist
            abs_docx_path.parent.mkdir(parents=True, exist_ok=True)
            abs_md_path.parent.mkdir(parents=True, exist_ok=True)

            # Write both files
            for attempt in range(3):  # Retry up to 3 times
                try:
                    # Write the markdown file
                    with open(abs_md_path, "w", encoding="utf-8") as file:
                        file.write(markdown)
                    logger.debug(f"Successfully wrote to {abs_md_path}")
                    
                    # Write the docx file
                    documentation_writer.write_word_document(abs_docx_path, markdown)
                    
                    break
                except IOError as e:
                    logger.error(
                        f"Failed to write files for {relative_path} on attempt {attempt + 1}: {e}"
                    )
                    time.sleep(1)  # Delay retry

        logger.info(
            f"Markdown documents have been refreshed at {self.setting.project.markdown_docs_name}"
        )
        return state
