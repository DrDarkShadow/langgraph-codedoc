import os
import shutil
from pathlib import Path
from typing import Dict
from src.utils.logger import logger # Puraane logging import ko isse badlein


from src.graph.state import DocumentationState
from src.tools import git_operations, file_handler, converter

# ... (CODE_EXTENSIONS list waisi hi rahegi) ...
CODE_EXTENSIONS = {'.py', '.js', '.java', '.go', '.cpp', '.c', '.h', '.hpp', '.ts', '.tsx', '.rb', '.php', '.cs', '.swift', '.kt', '.rs'}
DOCX_EXTENSION = '.docx'
XLSX_EXTENSION = '.xlsx'

def initial_clone_and_read(state: DocumentationState) -> Dict:
    """
    Clones repos and determines if this is an initial run or an incremental update.
    """
    logger.info("--- 🕵️ Starting Initial Cloner & State Checker Node ---")
    source_url = state.source_repo_url
    docs_url = state.docs_repo_url

    # 1. Temporary directories banayein
    temp_base_dir = Path(f"./temp_run_{os.getpid()}")
    source_clone_path = temp_base_dir / "source_repo"
    docs_clone_path = temp_base_dir / "docs_repo"
    
    if temp_base_dir.exists():
        shutil.rmtree(temp_base_dir)
    temp_base_dir.mkdir(parents=True)

    # 2. Dono repositories ko clone karein
    if not git_operations.clone_repo(source_url, source_clone_path) or \
       not git_operations.clone_repo(docs_url, docs_clone_path):
        return {"error_message": "Failed to clone one or both repositories."}

    # --- ALWAYS CONVERT DOCX/XLSX ---
    # This now runs on every execution, not just the initial one.
    for root, dirs, files in os.walk(docs_clone_path):
        if '.git' in dirs:
            dirs.remove('.git')
        
        for filename in files:
            file_path = Path(root) / filename
            relative_path = file_path.relative_to(docs_clone_path)
            markdown_dir = docs_clone_path / relative_path.parent / "markdown"
            
            if file_path.suffix == DOCX_EXTENSION:
                readme_path = markdown_dir / f"{file_path.stem}.md"
                if not readme_path.exists():
                    markdown_dir.mkdir(parents=True, exist_ok=True)
                    content = converter.convert_docx_to_md(file_path)
                    readme_path.write_text(content, encoding='utf-8')
                    
            elif file_path.suffix == XLSX_EXTENSION:
                readme_path = markdown_dir / f"{file_path.stem}.md"
                if not readme_path.exists():
                    markdown_dir.mkdir(parents=True, exist_ok=True)
                    content = converter.convert_xlsx_to_md(file_path)
                    readme_path.write_text(content, encoding='utf-8')

    # 3. ******** NEW: INCREMENTAL UPDATE CHECK *********
    # Check karein ki docs repo mein .md files hain ya nahi
    is_incremental_update = any(file.suffix == '.md' for file in docs_clone_path.rglob('*'))
    
    if is_incremental_update:
        logger.info("  [STATE] Documentation repo is not empty. Triggering INCREMENTAL UPDATE workflow.")
        # Incremental update ke liye, humein abhi kuch nahi karna hai,
        # agla node git_monitor hoga.
        return {
            "is_incremental_update": True,
            "temp_source_clone_dir": source_clone_path,
            "temp_docs_clone_dir": docs_clone_path,
        }
    else:
        logger.info("  [STATE] Documentation repo is empty. Triggering INITIAL RUN workflow.")
        # Initial run ke liye, hum code files ko read karenge
        files_to_document = {}
        for root, dirs, files in os.walk(source_clone_path):
            if '.git' in dirs: dirs.remove('.git')
            for filename in files:
                file_path = Path(root) / filename
                if file_path.suffix in CODE_EXTENSIONS:
                    content = file_handler.read_text_file(file_path)
                    if content:
                        relative_path = file_path.relative_to(source_clone_path)
                        files_to_document[relative_path] = content
        
        logger.info(f"Found {len(files_to_document)} code files for initial documentation.")

        return {
            "is_incremental_update": False,
            "files_to_document": files_to_document,
            "temp_source_clone_dir": source_clone_path,
            "temp_docs_clone_dir": docs_clone_path,
        }
