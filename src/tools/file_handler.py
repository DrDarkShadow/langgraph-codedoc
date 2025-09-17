import re
from src.utils.logger import logger
from pathlib import Path
from typing import Dict, Optional
import os


def create_mirrored_directory_structure(source_root: Path, output_root: Path):
    """
    Walks the source directory and creates a parallel directory structure 
    in the output directory.
    """
    logger.info(f"Creating mirrored directory structure from {source_root} to {output_root}...")
    for dirpath, _, _ in os.walk(source_root):
        # We need to skip the .git directory
        if '.git' in dirpath.split(os.sep):
            continue
        
        relative_path = Path(dirpath).relative_to(source_root)
        target_dir = output_root / relative_path
        target_dir.mkdir(parents=True, exist_ok=True)
    logger.info("Mirrored structure created.")


def read_text_file(file_path: Path) -> Optional[str]:
    """
    Reads a file as text, handling potential decoding errors for binary files.
    """
    try:
        return file_path.read_text(encoding='utf-8')
    except (UnicodeDecodeError, IOError) as e:
        logger.warning(f"Could not read file {file_path} as text. Skipping. Error: {e}")
        return None

def perform_surgical_update(doc_file_path: Path, snippets: Dict[str, str]):
    """
    Updates a documentation file with new snippets using DOC_ID markers.
    If the file doesn't exist, it creates it with the snippets.
    
    Args:
        doc_file_path: The path to the markdown documentation file.
        snippets: A dictionary where key is the doc_id and value is the new markdown content.
    """
    logger.info(f"Performing surgical update on {doc_file_path}...")
    
    # Ensure the parent directory exists
    doc_file_path.parent.mkdir(parents=True, exist_ok=True)

    # Read existing content if the file exists
    try:
        content = doc_file_path.read_text(encoding='utf-8')
    except FileNotFoundError:
        content = ""

    for doc_id, new_snippet in snippets.items():
        # Add the ID markers to the new snippet for future updates
        marked_snippet = f"\n{new_snippet}\n"
        
        # Create a regex to find the block for this doc_id
        # re.DOTALL makes '.' match newlines, which is crucial
        pattern = re.compile(f".*?", re.DOTALL)
        
        # If the block is found, replace it. Otherwise, append the new block.
        if pattern.search(content):
            logger.info(f"Updating existing block for {doc_id} in {doc_file_path}.")
            content = pattern.sub(marked_snippet, content)
        else:
            logger.info(f"Appending new block for {doc_id} to {doc_file_path}.")
            content += "\n\n" + marked_snippet
            
    # Write the updated content back to the file
    doc_file_path.write_text(content, encoding='utf-8')
    logger.info(f"Successfully updated {doc_file_path}.")