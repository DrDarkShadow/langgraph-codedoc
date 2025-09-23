import json
import os
from pathlib import Path
from collections import defaultdict
from typing import Dict

from src.graph.state import DocumentationState
from src.utils.logger import logger
from src.utils import documentation_writer
from src.tools import git_operations

from src.utils.vector_store_manager import VectorStoreManager
from src.config import MAPPING_PATH, CHUNK_MAP_PATH, FAISS_INDEX_PATH

class DocUpdater:
    """
    Handles the logic for adding or modifying documentation.
    """
    def __init__(self, docs_repo_path: Path):
        self.docs_repo_path = docs_repo_path
        self.vector_store = VectorStoreManager(str(FAISS_INDEX_PATH))
        self._load_all_mappings()

    def _regenerate_docx(self, md_file: Path):
        """Regenerates the corresponding DOCX file from a Markdown file."""
        if not md_file.exists():
            return
        try:
            logger.info(f"  [DOCX] Regenerating DOCX for {md_file.name}...")
            updated_md_content = md_file.read_text(encoding='utf-8')
            relative_path = md_file.relative_to(self.docs_repo_path / "markdown")
            docx_target_file = (self.docs_repo_path / relative_path).with_suffix('.docx')
            
            documentation_writer.write_word_document(docx_target_file, updated_md_content)
        except Exception as e:
            logger.error(f"  [FAILED] Could not regenerate DOCX from {md_file}. Error: {e}")

    def _load_all_mappings(self):
        """Loads all blueprint files."""
        try:
            with open(MAPPING_PATH, "r") as f:
                self.mapping = json.load(f)
            with open(CHUNK_MAP_PATH, "r") as f:
                self.chunk_map = json.load(f)
        except FileNotFoundError:
            self.mapping = {}
            self.chunk_map = []
            logger.error("Blueprint files (mapping.json/chunk_map.json) not found!")

    def _update_mappings(self, new_element_id: str, doc_path: Path, new_doc_content: str):
        """Updates the blueprint after a new function is added."""
        try:
            relative_doc_path = doc_path.relative_to(self.docs_repo_path)
        except ValueError:
            relative_doc_path = doc_path 
        
        self.mapping[new_element_id] = {"doc_path": str(relative_doc_path)}
        with open(MAPPING_PATH, "w") as f:
            json.dump(self.mapping, f, indent=4)

        self.chunk_map.append(new_element_id)
        with open(CHUNK_MAP_PATH, "w") as f:
            json.dump(self.chunk_map, f, indent=4)
        
        self.vector_store.add_documents([new_doc_content])
        logger.info(f"  [BLUEPRINT] Updated blueprint for {new_element_id}.")

    def handle_modified_element(self, doc_id: str, content: str) -> Path:
        """Handles an existing element and returns the modified file path."""
        logger.info(f"  [MODE] MODIFIED mode: Surgical update for {doc_id}.")
        
        if doc_id not in self.mapping:
            logger.error(f"  [ERROR] '{doc_id}' not found in mapping! Handling as 'ADDED'.")
            return self.handle_added_element(doc_id, content)

        relative_path_str = self.mapping[doc_id]['doc_path']
        md_file_path = Path(relative_path_str).with_suffix('.md')
        
        md_target_file = self.docs_repo_path / md_file_path

        documentation_writer.perform_surgical_update(md_target_file, {doc_id: content})
        return md_target_file

    def handle_added_element(self, doc_id: str, content: str) -> Path:
        """Handles a new element, adds it to the correct location, and returns the file path."""
        logger.info(f"  [MODE] ADDED mode: New entry for {doc_id}.")
        
        file_path_str = doc_id.split('::')[0]
        target_md_path = Path(file_path_str).with_suffix('.md')

        md_target_file = self.docs_repo_path / "markdown" / target_md_path
        
        relevant_doc_ids = [chunk_id for chunk_id in self.chunk_map if chunk_id.startswith(file_path_str)]
        
        if relevant_doc_ids:
            indices = self.vector_store.search_similar(content)
            
            if indices:
                most_similar_chunk_index = indices[0]['index']
                if most_similar_chunk_index < len(self.chunk_map):
                    similar_doc_id = self.chunk_map[most_similar_chunk_index]
                    logger.info(f"  [PLACEMENT] Based on similarity search, adding new doc near '{similar_doc_id}'.")
                    documentation_writer.insert_block_after_id(md_target_file, similar_doc_id, doc_id, content)
                else:
                    documentation_writer.append_new_block(md_target_file, doc_id, content)
            else:
                documentation_writer.append_new_block(md_target_file, doc_id, content)
        else:
            documentation_writer.append_new_block(md_target_file, doc_id, content)

        self._update_mappings(doc_id, md_target_file, content)
        return md_target_file


def doc_updater(state: DocumentationState) -> Dict:
    logger.info("--- ✍️ Starting Universal Documentation Updater Node ---")
    
    is_incremental = state.is_incremental_update
    snippets = state.documentation_snippets
    docs_repo_path = state.temp_docs_clone_dir

    if not docs_repo_path or not snippets:
        logger.warning("Docs repo path or snippets are missing. Skipping.")
        return {}

    updater = DocUpdater(docs_repo_path)
    
    if is_incremental:
        changed_code_blocks = state.parsed_code_changes
        updated_md_files = set()

        for block in changed_code_blocks:
            if block.doc_id in snippets:
                snippet_content = snippets[block.doc_id]
                
                if block.change_type == "MODIFIED":
                    updated_file = updater.handle_modified_element(block.doc_id, snippet_content)
                    if updated_file:
                        updated_md_files.add(updated_file)
                elif block.change_type == "ADDED":
                    updated_file = updater.handle_added_element(block.doc_id, snippet_content)
                    if updated_file:
                        updated_md_files.add(updated_file)

        logger.info("--- 🔄 Regenerating DOCX files from updated Markdown ---")
        for md_file in updated_md_files:
            updater._regenerate_docx(md_file)

    else:
        logger.info("  [MODE] Running in Initial Run mode (Full File Write).")
        for path, content in snippets.items():
            md_relative_path = Path(path)
            md_target_file = docs_repo_path / "markdown" / md_relative_path
            
            docx_target_file = (docs_repo_path / md_relative_path).with_suffix('.docx')

            documentation_writer.write_full_documentation(md_target_file, content)
            documentation_writer.write_word_document(docx_target_file, content)
    
    logger.info("--- 💾 Committing and Pushing Documentation Changes ---")
    try:
        commit_message = f"docs: Automated update for commit {state.commit_hash[:7]}" if is_incremental and state.commit_hash else "docs: Initial documentation generation"
        git_operations.commit_and_push_changes(docs_repo_path, commit_message)
        logger.info(f"  [SUCCESS] Pushed changes with message: '{commit_message}'")
    except Exception as e:
        logger.error(f"  [FAILED] Could not commit and push changes. Error: {e}", exc_info=True)
        return {"error_message": "Failed to push documentation changes."}

    logger.info("--- Documentation Update Node Finished ---")
    return {}
