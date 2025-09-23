import pypandoc
from pathlib import Path
from openpyxl import load_workbook
from docx import Document
from typing import Optional
from src.utils.documentation_writer import create_styled_document_from_template
from src.utils.logger import logger
from src.config import REFERENCE_DOCX_PATH

def convert_docx_to_md(docx_path: Path) -> str:
    """Converts a .docx file to a markdown string."""
    logger.info(f"Converting DOCX to Markdown: {docx_path}")
    try:
        # Convert docx to markdown using pypandoc
        markdown_string = pypandoc.convert_file(str(docx_path), 'markdown', format='docx')
        logger.info(f"Successfully converted {docx_path} to Markdown.")
        return markdown_string
    except Exception as e:
        logger.error(f"Error converting {docx_path}: {e}")
        return f"Error converting {docx_path}: {e}"

def convert_xlsx_to_md(xlsx_path: Path) -> str:
    """Converts a .xlsx file to a markdown table."""
    logger.info(f"Converting XLSX to Markdown: {xlsx_path}")
    try:
        workbook = load_workbook(xlsx_path)
        markdown_string = ""
        for sheet_name in workbook.sheetnames:
            sheet = workbook[sheet_name]
            markdown_string += f"### {sheet_name}\n\n"
            
            # Get header
            header = [cell.value for cell in sheet[1]]
            markdown_string += "| " + " | ".join(map(str, header)) + " |\n"
            markdown_string += "| " + " | ".join(["---"] * len(header)) + " |\n"
            
            # Get rows
            for row in sheet.iter_rows(min_row=2):
                row_values = [cell.value for cell in row]
                markdown_string += "| " + " | ".join(map(str, row_values)) + " |\n"
            markdown_string += "\n"
            
        logger.info(f"Successfully converted {xlsx_path} to Markdown.")
        return markdown_string
    except Exception as e:
        logger.error(f"Error converting {xlsx_path}: {e}")
        return f"Error converting {xlsx_path}: {e}"

def convert_md_to_docx_with_reference(markdown_content: str, output_path: Path, reference_docx_path: Optional[Path] = None) -> bool:
    """
    Converts Markdown content to a .docx file using a reference document for styling.
    
    Args:
        markdown_content (str): The markdown content to convert
        output_path (Path): Path where the output .docx file will be saved
        reference_docx_path (Path, optional): Path to reference .docx file for styling
        
    Returns:
        bool: True if conversion successful, False otherwise
    """
    logger.info(f"Converting Markdown to DOCX with advanced styling: {output_path}")
    
    # Use the styled document creation function from documentation_writer
    success = create_styled_document_from_template(
        markdown_content=markdown_content,
        output_path=output_path,
        template_path=reference_docx_path,
        include_toc=True,
        number_sections=True
    )
    
    if success:
        logger.info(f"Successfully converted Markdown to styled DOCX: {output_path}")
    else:
        logger.error(f"Failed to convert Markdown to styled DOCX: {output_path}")
        
    return success

def convert_md_file_to_docx_with_reference(md_file_path: Path, output_path: Path, reference_docx_path: Optional[Path] = None) -> bool:
    """
    Converts a Markdown file to a .docx file using a reference document for styling.
    
    Args:
        md_file_path (Path): Path to the input .md file
        output_path (Path): Path where the output .docx file will be saved
        reference_docx_path (Path, optional): Path to reference .docx file for styling
        
    Returns:
        bool: True if conversion successful, False otherwise
    """
    logger.info(f"Converting Markdown file to DOCX with advanced styling: {md_file_path} -> {output_path}")
    
    try:
        # Ensure input file exists
        if not md_file_path.exists():
            logger.error(f"Input Markdown file does not exist: {md_file_path}")
            return False
            
        # Read markdown content from the file
        markdown_content = md_file_path.read_text(encoding='utf-8')
        
        # Use the styled document creation function
        success = create_styled_document_from_template(
            markdown_content=markdown_content,
            output_path=output_path,
            template_path=reference_docx_path,
            include_toc=True,
            number_sections=True
        )
        
        if success:
            logger.info(f"Successfully converted Markdown file to styled DOCX: {output_path}")
        else:
            logger.error(f"Failed to convert Markdown file to styled DOCX: {output_path}")
            
        return success

    except Exception as e:
        logger.error(f"Error reading Markdown file {md_file_path}: {e}")
        return False

def validate_reference_document(reference_docx_path: Path) -> bool:
    """
    Validates if the reference document is a proper .docx file.
    
    Args:
        reference_docx_path (Path): Path to the reference document
        
    Returns:
        bool: True if valid, False otherwise
    """
    if not reference_docx_path.exists():
        logger.warning(f"Reference document does not exist: {reference_docx_path}")
        return False
    
    if reference_docx_path.suffix.lower() != '.docx':
        logger.warning(f"Reference document is not a .docx file: {reference_docx_path}")
        return False
    
    try:
        # Try to open the document to validate it
        doc = Document(str(reference_docx_path))
        logger.info(f"Reference document validation successful: {reference_docx_path}")
        return True
    except Exception as e:
        logger.error(f"Reference document is corrupted or invalid: {e}")
        return False

# Utility function for batch conversion
def batch_convert_md_to_docx(input_dir: Path, output_dir: Path, reference_docx_path: Optional[Path] = None) -> dict:
    """
    Batch converts all .md files in a directory to .docx files using a reference document.
    
    Args:
        input_dir (Path): Directory containing .md files
        output_dir (Path): Directory where .docx files will be saved
        reference_docx_path (Path, optional): Path to reference .docx file for styling
        
    Returns:
        dict: Results of conversion with success/failure status for each file
    """
    results = {}
    
    if not input_dir.exists():
        logger.error(f"Input directory does not exist: {input_dir}")
        return results
    
    # Find all .md files
    md_files = list(input_dir.glob("*.md"))
    
    if not md_files:
        logger.warning(f"No .md files found in: {input_dir}")
        return results
    
    logger.info(f"Found {len(md_files)} Markdown files for conversion")
    
    for md_file in md_files:
        output_file = output_dir / f"{md_file.stem}.docx"
        success = convert_md_file_to_docx_with_reference(md_file, output_file, reference_docx_path)
        results[str(md_file)] = {
            'output': str(output_file),
            'success': success
        }
    
    successful = sum(1 for result in results.values() if result['success'])
    logger.info(f"Batch conversion completed: {successful}/{len(md_files)} files converted successfully")
    
    return results
