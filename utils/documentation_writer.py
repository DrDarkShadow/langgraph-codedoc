import re
import shutil
from pathlib import Path
from typing import Dict, Optional
from log import logger
import pypandoc
from settings import SettingsManager

_PANDOC_CHECKED = False

def ensure_pandoc_installed():
    """Check if Pandoc is installed and available in the system's PATH."""
    global _PANDOC_CHECKED
    if _PANDOC_CHECKED:
        return
    
    if shutil.which("pandoc") is None:
        logger.error("Pandoc is not installed or not in your system's PATH.")
        logger.error("Please install it from https://pandoc.org/installing.html")
        raise FileNotFoundError("Pandoc executable not found.")
    _PANDOC_CHECKED = True


def markdown_to_word(markdown_content: str, output_path: str, reference_doc_path: Optional[Path] = None):
    """
    Converts Markdown to a .docx file using Pandoc, with a reference document for styling.
    
    Args:
        markdown_content (str): The markdown content to convert
        output_path (str): Output path for the .docx file
        reference_doc_path (Path, optional): Custom reference document path
    """
    ensure_pandoc_installed()
    
    # Use provided reference path or default from config
    setting = SettingsManager.get_setting()
    ref_path_str = reference_doc_path or (setting.project.reference_docx_path if setting else None)
    
    extra_args = []
    
    # Check if the reference file exists and add it to pandoc arguments
    if ref_path_str:
        ref_path = Path(ref_path_str)
        if not ref_path.is_absolute():
            # Assuming the path is relative to the application's root directory
            app_root = Path(__file__).parent.parent 
            ref_path = app_root / ref_path

        if ref_path.exists():
            absolute_path = str(ref_path.resolve())
            extra_args.append(f'--reference-doc={absolute_path}')
            logger.info(f"  [DOCX] Using reference style: {absolute_path}")
            
            # Validate the reference document
            try:
                from docx import Document
                doc = Document(str(ref_path))
                logger.info(f"  [DOCX] Reference document validated successfully")
            except Exception as e:
                logger.warning(f"  [DOCX] Reference document validation failed: {e}. Continuing with conversion...")
        else:
            logger.warning(f"  [DOCX] Reference file not found at: {ref_path}. Using default pandoc styles.")
    else:
        logger.warning(f"  [DOCX] No reference document path configured. Using default pandoc styles.")

    # Additional pandoc arguments for better styling and formatting
    extra_args.extend([
        '--wrap=auto',                # Automatic text wrapping
        '--syntax-highlighting=tango', # Code syntax highlighting
        '--table-of-contents',        # Generate table of contents if headers are present
        '--toc-depth=3',              # TOC depth
        '--number-sections',          # Number sections
    ])
    
    try:
        # Ensure output directory exists
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        pypandoc.convert_text(
            markdown_content,
            'docx',
            format='md',
            outputfile=output_path,
            extra_args=extra_args
        )
        logger.info(f"  [SUCCESS] Created DOCX file: {output_path}")
        
    except Exception as e:
        logger.error(f"  [FAILED] Could not create DOCX file: {output_path}. Is Pandoc installed? Error: {e}", exc_info=True)
        # Create empty file as fallback
        Path(output_path).touch()

def _create_doc_block(doc_id: str, content: str) -> str:
    """
    Creates a standard documentation block with ID comments.
    """
    # We replace '::' with '----' to avoid issues in HTML/XML comments
    safe_doc_id = doc_id.replace("::", "----")
    return f"\n\n<!-- DOC_ID: {safe_doc_id} -->\n{content}\n<!-- END_DOC_ID: {safe_doc_id} -->\n\n"

def write_full_documentation(doc_file_path: Path, content: str):
    """Writes the entire content to a documentation file (Markdown)."""
    try:
        doc_file_path.parent.mkdir(parents=True, exist_ok=True)
        doc_file_path.write_text(content, encoding='utf-8')
        logger.info(f"  [SUCCESS] Wrote MD file to: {doc_file_path}")
    except Exception as e:
        logger.error(f"  [FAILED] Could not write MD file {doc_file_path}. Error: {e}", exc_info=True)

def write_word_document(docx_file_path: Path, markdown_content: str, reference_doc_path: Optional[Path] = None):
    """
    Creates a Word document (.docx) from Markdown content using a reference document for styling.
    
    Args:
        docx_file_path (Path): Output path for the .docx file
        markdown_content (str): The markdown content to convert
        reference_doc_path (Path, optional): Custom reference document path
    """
    try:
        docx_file_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_to_word(markdown_content, str(docx_file_path), reference_doc_path)
        logger.info(f"  [SUCCESS] Wrote DOCX file to: {docx_file_path}")
    except Exception as e:
        logger.error(f"  [FAILED] Could not write DOCX file {docx_file_path}. Error: {e}", exc_info=True)

def perform_surgical_update(target_file: Path, snippets: Dict[str, str]):
    """
    Updates/replaces specific blocks in an existing Markdown file based on their DOC_ID.
    """
    logger.info(f"Performing surgical update on {target_file}...")
    
    if not target_file.exists():
        logger.warning(f"  [WARN] File {target_file} does not exist. Creating a new file.")
        full_content = ""
        for doc_id, content in snippets.items():
            full_content += _create_doc_block(doc_id, content)
        write_full_documentation(target_file, full_content)
        return

    try:
        content = target_file.read_text(encoding='utf-8')
        
        for doc_id, new_snippet in snippets.items():
            safe_doc_id = doc_id.replace("::", "----")
            pattern = re.compile(
                rf"<!-- DOC_ID: {safe_doc_id} -->.*?<!-- END_DOC_ID: {safe_doc_id} -->",
                re.DOTALL
            )
            
            new_block = _create_doc_block(doc_id, new_snippet)
            
            if pattern.search(content):
                logger.info(f"  [UPDATE] Replacing block: {doc_id}")
                content = pattern.sub(new_block, content)
            else:
                logger.warning(f"  [APPEND] Block not found: {doc_id}. Appending to the end of the file.")
                content += new_block
        
        target_file.write_text(content, encoding='utf-8')
        logger.info(f"  [SUCCESS] Surgically updated: {target_file}")

    except Exception as e:
        logger.error(f"  [FAILED] Could not perform surgical update on: {target_file}. Error: {e}", exc_info=True)

def append_new_block(target_file: Path, doc_id: str, new_content: str):
    """
    Appends a new documentation block to the end of the file.
    """
    logger.info(f"  [APPEND] Adding new block: {doc_id} to {target_file}")
    new_block = _create_doc_block(doc_id, new_content)
    try:
        target_file.parent.mkdir(parents=True, exist_ok=True)
        with open(target_file, "a", encoding="utf-8") as f:
            f.write(new_block)
        logger.info(f"  [SUCCESS] Successfully appended block.")
    except Exception as e:
        logger.error(f"  [FAILED] Could not append block: {doc_id}. Error: {e}", exc_info=True)

def insert_block_after_id(target_file: Path, anchor_doc_id: str, new_doc_id: str, new_content: str):
    """
    Inserts a new documentation block immediately after an existing block.
    """
    logger.info(f"  [INSERT] Inserting new block ({new_doc_id}) after '{anchor_doc_id}' in {target_file}")
    
    if not target_file.exists():
        append_new_block(target_file, new_doc_id, new_content)
        return

    try:
        content = target_file.read_text(encoding='utf-8')
        safe_anchor_id = anchor_doc_id.replace("::", "----")
        
        anchor_pattern = re.compile(
            rf"(<!-- END_DOC_ID: {safe_anchor_id} -->)",
            re.DOTALL
        )
        
        new_block = _create_doc_block(new_doc_id, new_content)
        new_content_str, num_replacements = anchor_pattern.subn(r"\1" + new_block, content, count=1)
        
        if num_replacements > 0:
            target_file.write_text(new_content_str, encoding='utf-8')
            logger.info(f"  [SUCCESS] Successfully inserted block.")
        else:
            logger.warning(f"  [WARN] Anchor ID '{anchor_doc_id}' not found. Appending to the end of the file.")
            append_new_block(target_file, new_doc_id, new_content)
            
    except Exception as e:
        logger.error(f"  [FAILED] Could not insert block: {new_doc_id}. Error: {e}", exc_info=True)
        append_new_block(target_file, new_doc_id, new_content)

# --- NEW UTILITY FUNCTIONS ---

def create_styled_document_from_template(markdown_content: str, output_path: Path, 
                                       template_path: Optional[Path] = None, 
                                       include_toc: bool = True,
                                       number_sections: bool = True) -> bool:
    """
    Creates a styled Word document with advanced formatting options.
    
    Args:
        markdown_content (str): The markdown content to convert
        output_path (Path): Output path for the .docx file
        template_path (Path, optional): Custom template document path
        include_toc (bool): Whether to include table of contents
        number_sections (bool): Whether to number sections
        
    Returns:
        bool: True if successful, False otherwise
    """
    ref_path = template_path or SettingsManager.get_setting().project.reference_docx_path
    
    extra_args = []
    
    # Add reference document
    if ref_path and ref_path.exists():
        absolute_path = str(ref_path.resolve())
        extra_args.append(f'--reference-doc={absolute_path}')
        logger.info(f"  [STYLED] Using template: {absolute_path}")
    
    # Advanced formatting options
    if include_toc:
        extra_args.extend(['--table-of-contents', '--toc-depth=4'])
    
    if number_sections:
        extra_args.append('--number-sections')
    
    # Additional styling options
    extra_args.extend([
        '--wrap=auto',
        '--highlight-style=tango',
        '--standalone',
        '--self-contained'
    ])
    
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        pypandoc.convert_text(
            markdown_content,
            'docx',
            format='md',
            outputfile=str(output_path),
            extra_args=extra_args
        )
        
        logger.info(f"  [SUCCESS] Created styled document: {output_path}")
        return True
        
    except Exception as e:
        logger.error(f"  [FAILED] Could not create styled document: {e}", exc_info=True)
        output_path.touch()
        return False

def validate_and_prepare_reference_doc(reference_path: Path) -> bool:
    """
    Validates the reference document and ensures it's properly formatted.
    
    Args:
        reference_path (Path): Path to the reference document
        
    Returns:
        bool: True if valid and ready to use
    """
    if not reference_path.exists():
        logger.error(f"  [VALIDATION] Reference document not found: {reference_path}")
        return False
    
    if reference_path.suffix.lower() != '.docx':
        logger.error(f"  [VALIDATION] Reference must be a .docx file: {reference_path}")
        return False
    
    try:
        from docx import Document
        doc = Document(str(reference_path))
        
        # Log some basic info about the reference document
        logger.info(f"  [VALIDATION] Reference document loaded successfully")
        logger.info(f"  [VALIDATION] Document contains {len(doc.paragraphs)} paragraphs")
        logger.info(f"  [VALIDATION] Available styles: {len(doc.styles)} styles")
        
        return True
        
    except Exception as e:
        logger.error(f"  [VALIDATION] Reference document is invalid: {e}")
        return False
