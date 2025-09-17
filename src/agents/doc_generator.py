from src.utils.logger import logger
from typing import Dict
from pathlib import Path

from src.graph.state import DocumentationState
from src.tools import llm_client
from src.tools.code_parser.parser_agent import CodeParserAgent as ParserAgent


def document_generator(state: DocumentationState) -> Dict:
    """
    Generates one full documentation page for each code file.
    """
    logger.info("--- 🧠 Starting Documentation Generator Node (File-by-File) ---")
    files_to_document = state.files_to_document
    
    if not files_to_document:
        return {}

    parser = ParserAgent()
    all_docs = {}

    for relative_path, content in files_to_document.items():
        logger.info(f"Processing file for full documentation: {relative_path}")
        try:
            # 1. Poori file ko parse karein
            parsed_data = parser.parse(content, filename=str(relative_path))
            
            # 2. LLM ke liye ek structured dictionary taiyaar karein
            file_structure = {
                "full_code": content,
                "classes": [cls.to_dict() for cls in parsed_data.classes],
                "functions": [func.to_dict() for func in parsed_data.functions],
            }
            
            # 3. Naya prompt banayein aur LLM ko call karein (sirf ek baar per file)
            prompt = llm_client.generate_full_file_documentation_prompt(
                file_path=str(relative_path),
                file_structure=file_structure
            )
            generated_doc = llm_client.get_llm_response(prompt)
            
            # 4. Result ko save karein (key ab file path hai)
            md_path = relative_path.with_suffix('.md')
            all_docs[md_path] = generated_doc
            logger.info(f"  > Generated full documentation for: {relative_path}")

        except Exception as e:
            logger.error(f"Failed to process file {relative_path}. Error: {e}", exc_info=True)
            continue

    return {"documentation_snippets": all_docs}
