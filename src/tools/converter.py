import pypandoc
from pathlib import Path
from openpyxl import load_workbook
from docx import Document
from src.utils.logger import logger

def convert_docx_to_md(docx_path: Path) -> str:
    """Converts a .docx file to a markdown string."""
    logger.info(f"Converting DOCX to Markdown: {docx_path}")
    try:
        # Convert docx to markdown using pypandoc
        markdown_string = pypandoc.convert_file(str(docx_path), 'markdown')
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
