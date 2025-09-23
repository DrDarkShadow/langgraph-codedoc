from pathlib import Path
# 👈 CHANGE: Import the more advanced function from documentation_writer.py
from src.utils.documentation_writer import create_styled_document_from_template

# Paths
readme_path = Path("READMET.md")
reference_docx = Path("reference.docx")
output_docx = Path("README_converted.docx")

# Read the markdown content from the file first
try:
    markdown_content = readme_path.read_text(encoding='utf-8')
except FileNotFoundError:
    print(f"❌ Error: Input file not found at {readme_path}")
    exit()

# 👈 CHANGE: Call the function designed for creating a styled document
success = create_styled_document_from_template(
    markdown_content=markdown_content,
    output_path=output_docx,
    template_path=reference_docx, # This function uses 'template_path' as the argument name
    include_toc=True,             # Explicitly include Table of Contents
    number_sections=True          # Explicitly number the sections
)

if success:
    print(f"✅ Conversion successful! Check the styled file: {output_docx}")
else:
    print("❌ Conversion failed. Check logs for details.")