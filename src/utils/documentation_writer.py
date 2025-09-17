import re
from pathlib import Path
from typing import Dict
from src.utils.logger import logger
import pypandoc

def write_full_documentation(doc_file_path: Path, content: str):
    """Writes the entire content to a documentation file (Markdown)."""
    try:
        doc_file_path.parent.mkdir(parents=True, exist_ok=True)
        doc_file_path.write_text(content, encoding='utf-8')
        logger.info(f"  [SUCCESS] Wrote MD file to: {doc_file_path}")
    except Exception as e:
        logger.error(f"  [FAILED] Could not write MD file {doc_file_path}. Error: {e}", exc_info=True)

def perform_surgical_update(doc_file_path: Path, snippets: Dict[str, str]):
    """
    Updates a documentation file with new snippets using DOC_ID markers.
    """
    logger.info(f"Performing surgical update on {doc_file_path}...")
    
    doc_file_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        content = doc_file_path.read_text(encoding='utf-8')
    except FileNotFoundError:
        content = ""

    for doc_id, new_snippet in snippets.items():
        # --- FIX: ALWAYS WRAP THE NEW SNIPPET IN MARKERS ---
        marked_snippet = f"\n{new_snippet}\n"
        
        pattern = re.compile(f".*?", re.DOTALL)
        
        if pattern.search(content):
            logger.info(f"    [UPDATE] Updating block for {doc_id}")
            content = pattern.sub(marked_snippet, content)
        else:
            logger.info(f"    [APPEND] Appending new block for {doc_id}")
            content += "\n\n" + marked_snippet
            
    doc_file_path.write_text(content, encoding='utf-8')
    logger.info(f"  [SUCCESS] Surgically updated: {doc_file_path}")

# --- NEW: DOCX WRITER FUNCTION ---
def write_word_document(docx_file_path: Path, markdown_content: str):
    """Converts markdown content and writes it to a .docx file."""
    try:
        docx_file_path.parent.mkdir(parents=True, exist_ok=True)
        # Pandoc ka use karke Markdown se docx banayein
        pypandoc.convert_text(
            markdown_content,
            'docx',
            format='md',
            outputfile=str(docx_file_path)
        )
        logger.info(f"  [SUCCESS] Wrote DOCX file to: {docx_file_path}")
    except Exception as e:
        logger.error(f"  [FAILED] Could not write DOCX file {docx_file_path}. Pandoc installed hai? Error: {e}", exc_info=True)