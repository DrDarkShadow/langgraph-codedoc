from src.utils.logger import logger
from typing import Dict

from src.graph.state import DocumentationState
from src.tools import llm_client


def snippet_generator(state: DocumentationState) -> Dict:
    """
    Generates documentation snippets ONLY for the changed code blocks.
    """
    logger.info("--- ✨ Starting Snippet Generator Node ---")
    changed_blocks = state.parsed_code_changes
    
    if not changed_blocks:
        logger.warning("No changed blocks to document. Skipping.")
        return {}

    all_snippets = {}
    for block in changed_blocks:
        try:
            code_to_doc = getattr(block, 'body_text', getattr(block, 'code_snippet', ''))
            
            prompt = llm_client.generate_documentation_prompt(
                file_path=block.file_path,
                code_snippet=code_to_doc,
                existing_docstring=block.docstring
            )
            generated_doc = llm_client.get_llm_response(prompt)
            
            all_snippets[block.doc_id] = generated_doc
            logger.info(f"  > Generated snippet for changed block: {block.doc_id}")
        except Exception as e:
            logger.error(f"Failed to generate snippet for {block.doc_id}. Error: {e}", exc_info=True)
            continue

    return {"documentation_snippets": all_snippets}
