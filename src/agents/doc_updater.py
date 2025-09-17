from src.utils.logger import logger
from typing import Dict
from pathlib import Path
from collections import defaultdict
from src.utils import documentation_writer # Naya import

from src.graph.state import DocumentationState
from src.tools import git_operations


def doc_updater(state: DocumentationState) -> Dict:
    """
    Writes or updates documentation based on the workflow type (initial or incremental).
    """
    logger.info("--- ✍️ Starting Universal Documentation Updater Node ---")
    
    is_incremental = state.is_incremental_update
    snippets = state.documentation_snippets
    docs_repo_path = state.temp_docs_clone_dir
    source_commit_hash = state.commit_hash # Incremental update ke liye


    if not docs_repo_path:
        logger.error("Temporary documentation clone directory not set. Cannot update docs.")
        return {"error_message": "Documentation directory path is missing."}
    
    if not snippets:
        logger.warning("No documentation snippets/content to update. Skipping.")
        return {}

    if is_incremental:
        logger.info("  [MODE] Running in Incremental Update mode (Surgical Update).")
        docs_by_file = defaultdict(dict)
        for doc_id, content in snippets.items():
            file_path_str = str(doc_id).split('::')[0]
            md_file_path = Path(file_path_str).with_suffix('.md')
            docs_by_file[md_file_path][doc_id] = content
        
        for md_relative_path, file_snippets in docs_by_file.items():
            md_target_file = docs_repo_path / md_relative_path
            
            # Step 1: MD file ko surgically update karein
            documentation_writer.perform_surgical_update(md_target_file, file_snippets)
            
            # --- NEW: DOCX RE-GENERATION LOGIC ---
            try:
                # Step 2: Update ki hui MD file ka poora content padhein
                updated_md_content = md_target_file.read_text(encoding='utf-8')
                
                # Step 3: Nayi DOCX file ka path banayein
                docx_relative_path = md_relative_path.with_suffix('.docx')
                docx_target_file = docs_repo_path / docx_relative_path
                
                # Step 4: Naye content se DOCX file ko dobara generate karein
                documentation_writer.write_word_document(docx_target_file, updated_md_content)
            except Exception as e:
                logger.error(f"  [FAILED] Could not re-generate DOCX for {md_relative_path}. Error: {e}", exc_info=True)


    else:
        logger.info("  [MODE] Running in Initial Run mode (Full File Write).")
        for md_relative_path_str, full_content in snippets.items():
            md_relative_path = Path(md_relative_path_str)
            
            # Create path for the .docx file in the parent directory
            docx_relative_path = md_relative_path.with_suffix('.docx')
            docx_target_file = docs_repo_path / docx_relative_path
            
            # Create a new path for the .md file inside a 'markdown' subdirectory
            md_target_folder = docs_repo_path / md_relative_path.parent / "markdown"
            md_target_file = md_target_folder / md_relative_path.name

            # Write both the markdown and word documents
            documentation_writer.write_full_documentation(md_target_file, full_content)
            documentation_writer.write_word_document(docx_target_file, full_content)
            
    logger.info("--- Documentation Update Node Finished ---")
      # ******** NEW: AUTOMATIC COMMIT AND PUSH *********
    logger.info("--- 💾 Committing and Pushing Documentation Changes ---")
    try:
        if is_incremental and source_commit_hash:
            commit_message = f"docs: Automated update for commit {source_commit_hash[:7]}"
        else:
            commit_message = "docs: Initial documentation generation"
            
        git_operations.commit_and_push_changes(docs_repo_path, commit_message)
        logger.info(f"  [SUCCESS] Pushed changes to docs repository with message: '{commit_message}'")
    except Exception as e:
        logger.error(f"  [FAILED] Could not commit and push changes to docs repo. Error: {e}", exc_info=True)
        return {"error_message": "Failed to push documentation changes to the remote repository."}


    logger.info("--- Documentation Update Node Finished ---")
    
    # TODO: Final step would be to commit and push changes
    # from src.tools import git_operations
    # git_operations.commit_and_push_changes(docs_repo_path, "docs: Automated documentation update")
    
    return {}
