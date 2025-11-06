import pandas as pd
import re
import os
from log import logger
from typing import List, Dict
from openpyxl.styles import Font, PatternFill, Alignment

class ExcelGeneratorAgent:
    def __init__(self):
        pass

    def parse_markdown_functions(self, markdown_content: str) -> List[Dict]:
        """
        Parse markdown content and extract function and class details into structured data.
        
        Args:
            markdown_content (str): The markdown content containing documentation.
            
        Returns:
            List[Dict]: A list of dictionaries, each containing item details.
        """
        items = []
        
        # Split by either FunctionDef or ClassDef pattern, keeping the delimiter
        blocks = re.split(r'(## (?:FunctionDef|ClassDef)\s+)', markdown_content)
        
        # The split results in ['initial_text', '## FunctionDef ...', 'block_content', '## ClassDef ...', 'block_content', ...]
        # We need to group the delimiter with its content
        
        item_blocks = []
        for i in range(1, len(blocks), 2):
            if i + 1 < len(blocks):
                item_blocks.append(blocks[i] + blocks[i+1])

        for i, block in enumerate(item_blocks, 1):
            try:
                item_type_match = re.search(r'## (FunctionDef|ClassDef)', block)
                item_type = item_type_match.group(1) if item_type_match else "Unknown"

                item_data = {
                    "Item No": i,
                    "Type": item_type,
                    "Name": "",
                    "Overview": "",
                    "Parameters": "",
                    "Description": "",
                    "Usage Notes": ""
                }
                
                # Extract item name
                name_match = re.search(r'## (?:FunctionDef|ClassDef)\s+([^\n]+)', block)
                if name_match:
                    item_data["Name"] = name_match.group(1).strip()
                
                # Extract Overview
                overview_match = re.search(r'## Overview\s*\n\n(.*?)(?=\n## |\n\n##)', block, re.DOTALL)
                if overview_match:
                    overview_text = overview_match.group(1).strip()
                    item_data["Overview"] = self._clean_text(overview_text)
                
                # Extract Parameters
                parameters_match = re.search(r'## parameters\s*\n\n(.*?)(?=\n## |\n\n##)', block, re.DOTALL)
                if parameters_match:
                    params_text = parameters_match.group(1).strip()
                    item_data["Parameters"] = self._clean_text(params_text)
                
                # Extract Description
                description_match = re.search(r'## Description\s*\n\n(.*?)(?=\n## |\n\n##)', block, re.DOTALL)
                if description_match:
                    desc_text = description_match.group(1).strip()
                    item_data["Description"] = self._clean_text(desc_text)
                
                # Extract Usage Notes
                usage_match = re.search(r'## Usage Notes\s*\n\n(.*?)(?=\n##|\n\nExample|$)', block, re.DOTALL)
                if usage_match:
                    usage_text = usage_match.group(1).strip()
                    item_data["Usage Notes"] = self._clean_text(usage_text)
                
                items.append(item_data)
                
            except Exception as e:
                logger.error(f"Error parsing block {i}: {e}")
                continue
        
        return items

    def _clean_text(self, text: str) -> str:
        """
        Clean and format extracted text.
        Removes markdown table syntax and code blocks.
        """
        # Remove markdown code blocks
        text = re.sub(r'```.*?```', '', text, flags=re.DOTALL)
        
        # Remove markdown table syntax but keep content
        text = re.sub(r'\|.*?\|.*?\|', '', text)
        text = re.sub(r'^\s*[-|\s]+$', '', text, flags=re.MULTILINE)
        
        # Remove extra whitespace
        text = ' '.join(text.split())
        
        # Limit to 500 chars for readability in Excel
        if len(text) > 500:
            text = text[:497] + "..."
        
        return text.strip()

    def _apply_header_formatting(self, worksheet):
        """
        Apply formatting to the header row:
        - Bold and Italic text
        - Green background color (#C6EFCE)
        - White text color
        - Centered alignment
        - Wrap text
        """
        header_font = Font(bold=True, italic=True, color="FFFFFF", size=11)
        header_fill = PatternFill(start_color="70AD47", end_color="70AD47", fill_type="solid")  # Green
        header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        
        for cell in worksheet[1]:  # First row (header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment

    def _apply_data_formatting(self, worksheet):
        """
        Apply formatting to data rows:
        - Light blue background for alternating rows
        - Center alignment for Item No
        - Wrap text for all cells
        """
        light_blue_fill = PatternFill(start_color="D9E8F5", end_color="D9E8F5", fill_type="solid")
        light_gray_fill = PatternFill(start_color="F2F2F2", end_color="F2F2F2", fill_type="solid")
        center_alignment = Alignment(horizontal="center", vertical="top", wrap_text=True)
        left_alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
        
        for row_idx, row in enumerate(worksheet.iter_rows(min_row=2, max_row=worksheet.max_row), start=2):
            # Alternate row colors
            fill = light_blue_fill if row_idx % 2 == 0 else light_gray_fill
            
            for col_idx, cell in enumerate(row, start=1):
                cell.fill = fill
                
                # Center align Item No column, left align others
                if col_idx == 1:  # Item No column
                    cell.alignment = center_alignment
                else:
                    cell.alignment = left_alignment
                
                # Set minimum row height for readability
                worksheet.row_dimensions[row_idx].height = 60

    def generate_excel(self, markdown_content: str, output_path: str):
        """
        Generates an Excel file from markdown content.
        This is a wrapper for generate_excel_from_markdown.
        
        Args:
            markdown_content (str): The markdown content to process.
            output_path (str): The path to save the Excel file to.
        """
        self.generate_excel_from_markdown(markdown_content, output_path)

    def generate_excel_from_markdown(self, markdown_content: str, output_path: str):
        """
        Generates an Excel file from markdown content with one row per function.
        Includes professional formatting with colors, bold, italic headers.
        
        Args:
            markdown_content (str): The markdown content to process.
            output_path (str): The path to save the Excel file to.
        """
        try:
            # Parse functions and classes from markdown
            items_data = self.parse_markdown_functions(markdown_content)
            
            if not items_data:
                logger.info("No functions or classes found in the markdown content.")
                return
            
            # Create DataFrame
            df = pd.DataFrame(items_data)
            
            # Ensure the output directory exists
            output_dir = os.path.dirname(output_path)
            if output_dir and not os.path.exists(output_dir):
                os.makedirs(output_dir)
            
            # Write to Excel with formatting
            with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='Code Documentation', index=False)
                
                worksheet = writer.sheets['Code Documentation']
                
                # Apply header formatting (bold, italic, green background)
                self._apply_header_formatting(worksheet)
                
                # Apply data row formatting (alternating colors, alignment)
                self._apply_data_formatting(worksheet)
                
                # Auto-adjust column widths
                for column in worksheet.columns:
                    max_length = 0
                    column_letter = column[0].column_letter
                    
                    for cell in column:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(str(cell.value))
                        except:
                            pass
                    
                    # Adjust width (cap at 50 for readability)
                    adjusted_width = min(max_length + 2, 50)
                    worksheet.column_dimensions[column_letter].width = adjusted_width
                
                # Freeze header row
                worksheet.freeze_panes = "A2"
            
            logger.info(f"Successfully generated Excel file at {output_path}")
            logger.info(f"Total items processed: {len(items_data)}")
        
        except Exception as e:
            logger.error(f"Failed to generate Excel file: {e}", exc_info=True)


# Usage Example
if __name__ == "__main__":
    agent = ExcelGeneratorAgent()
    
    # Read your markdown file
    with open("documentation.md", "r", encoding="utf-8") as f:
        md_content = f.read()
    
    # Generate Excel - one file per markdown file
    agent.generate_excel_from_markdown(md_content, "output/functions_documentation.xlsx")
