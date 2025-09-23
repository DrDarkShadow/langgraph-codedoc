# src/agents/snippet_generator.py

import re
import json # <--- YEH NAYA IMPORT HAI
from collections import defaultdict # <--- YEH BHI NAYA IMPORT HAI
from src.utils.logger import logger
from typing import Dict

from src.graph.state import DocumentationState
from src.tools import llm_client, git_operations
from src.tools.code_parser.parser_agent import CodeParserAgent as ParserAgent


def _clean_llm_output(text: str) -> str:
    """
    LLM ke output se markdown code block (```) ko hatata hai.
    """
    match = re.search(r"```(markdown\n)?(.*)```", text, re.DOTALL)
    if match:
        return match.group(2).strip()
    return text.strip()


def snippet_generator(state: DocumentationState) -> Dict:
    """
    Badle hue code blocks ke liye documentation banata hai, lekin poori file ke context ke saath.
    """
    logger.info("--- ✨ Starting Context-Aware Snippet Generator Node ---")
    changed_blocks = state.parsed_code_changes
    repo_path = state.temp_source_clone_dir
    commit_hash = state.commit_hash

    if not changed_blocks:
        logger.warning("Document karne ke liye koi badlaav nahi mila. Skipping.")
        return {}

    if not repo_path or not commit_hash:
        logger.error("Repo path ya commit hash nahi mila. Snippet generation skip kiya ja raha hai.")
        return {"documentation_snippets": {}}

    # Har file ke liye badlav ko group karein taaki file ko baar-baar na padhna pade
    blocks_by_file = defaultdict(list)
    for block in changed_blocks:
        blocks_by_file[block.file_path].append(block)

    parser = ParserAgent()
    all_snippets = {}

    # Ab har file ke liye ek-ek karke process karein
    for file_path_str, blocks in blocks_by_file.items():
        logger.info(f"  > '{file_path_str}' mein {len(blocks)} badlav process kiye ja rahe hain...")
        try:
            # Step 1: Git se file ka poora naya content nikaalein
            full_content = git_operations.get_file_content_from_commit(repo_path, commit_hash, file_path_str)
            if not full_content:
                logger.warning(f"    [WARN] '{file_path_str}' ka content nahi mil saka. Skipping.")
                continue

            # Step 2: Poori file ko parse karke uska structure (classes/functions) nikaalein
            parsed_data = parser.parse(full_content, filename=file_path_str)
            file_structure = {
                "classes": [cls.to_dict() for cls in parsed_data.classes],
                "functions": [func.to_dict() for func in parsed_data.functions],
            }

            # Step 3: Ab is file ke har badle hue block ke liye documentation generate karein
            for block in blocks:
                code_to_doc = getattr(block, 'body_text', '')
                
                # LLM ko prompt bhejte waqt poora context (full_content aur file_structure) dein
                prompt = llm_client.generate_documentation_prompt(
                    file_path=block.file_path,
                    code_snippet=code_to_doc,
                    existing_docstring=block.docstring,
                    full_file_code=full_content,
                    file_structure=file_structure
                )
                
                generated_doc = llm_client.get_llm_response(prompt)
                cleaned_doc = _clean_llm_output(generated_doc)
                
                all_snippets[block.doc_id] = cleaned_doc
                logger.info(f"    [SUCCESS] Snippet for '{block.doc_id}' generate ho gaya.")

        except Exception as e:
            logger.error(f"  [ERROR] '{file_path_str}' ke liye snippets generate karne mein error: {e}", exc_info=True)
            continue

    return {"documentation_snippets": all_snippets}
