from src.utils.logger import logger
from typing import Dict, List, Union, Optional
import re
import json
from src.graph.state import DocumentationState
from src.graph.state import FunctionInfo as StateFunctionInfo, ClassInfo as StateClassInfo
from src.tools.code_parser.parser_agent import CodeParserAgent as ParserAgent
from src.tools.code_parser.language_parsers.models import FunctionInfo as ParserFunctionInfo, ClassInfo as ParserClassInfo
from src.tools.git_operations import get_file_content_from_commit
from src.config import MAPPING_PATH # --- BADLAAV 1: Config se mapping path import karein ---


# --- Helper functions for data transformation ---

def convert_parser_func_to_state_func(parser_func: ParserFunctionInfo, file_path: str, class_name: Optional[str] = None) -> StateFunctionInfo:
    """Converts a parser's FunctionInfo to the state's FunctionInfo."""
    doc_id = f"{file_path}::{class_name}::{parser_func.name}" if class_name else f"{file_path}::{parser_func.name}"
    return StateFunctionInfo(
        doc_id=doc_id,
        file_path=file_path,
        name=parser_func.name,
        parameters=parser_func.parameters,
        return_type=parser_func.return_type,
        docstring=parser_func.docstring,
        start_line=parser_func.start_line,
        end_line=parser_func.end_line,
        decorators=parser_func.decorators,
        body_text=parser_func.body_text,
        calls_made=parser_func.calls_made,
        exceptions_raised=parser_func.exceptions_raised,
    )

def convert_parser_class_to_state_class(parser_class: ParserClassInfo, file_path: str) -> StateClassInfo:
    """Converts a parser's ClassInfo to the state's ClassInfo."""
    doc_id = f"{file_path}::{parser_class.name}"
    
    # Convert all methods within the class
    state_methods = [
        convert_parser_func_to_state_func(method, file_path, class_name=parser_class.name)
        for method in parser_class.methods
    ]
    
    return StateClassInfo(
        doc_id=doc_id,
        file_path=file_path,
        name=parser_class.name,
        base_classes=parser_class.base_classes,
        docstring=parser_class.docstring,
        methods=state_methods,
        properties=parser_class.properties,
        start_line=parser_class.start_line,
        end_line=parser_class.end_line,
    )


def parse_hunk_header(header: str) -> int:
    """'@@ -3,7 +3,7 @@' jaise header se starting line number nikalta hai."""
    match = re.search(r'\+([0-9]+)', header)
    if match:
        return int(match.group(1))
    return 0

def diff_parser(state: DocumentationState) -> Dict:
    """
    Parses git diff content precisely to find exactly which functions/classes were changed.
    Inspired by RepoAgent's change_detector.
    """
    logger.info("--- 📄 Starting Advanced Git Diff Parser Node ---")
    diff_content = state.git_diff_content
    repo_path = state.temp_source_clone_dir
    commit_hash = state.commit_hash
    
    if not diff_content:
        logger.info("  [INFO] No diff content to parse. Skipping.")
        return {"parsed_code_changes": []}

    # --- BADLAAV 2: Mapping file ko load karein ---
    try:
        with open(MAPPING_PATH, "r") as f:
            mapping = json.load(f)
    except FileNotFoundError:
        mapping = {}
        logger.warning("  [WARN] Mapping file nahi mili. Saare changes 'ADDED' maane jayenge.")
    # -----------------------------------------

    parser = ParserAgent()
    changed_blocks: List[Union[StateFunctionInfo, StateClassInfo]] = []
    
    # Diff ko file-by-file parse karein
    # 'diff --git a/file.py b/file.py' se file ka naam nikalein
    file_diffs = diff_content.split('diff --git ')
    
    for file_diff in file_diffs:
        if not file_diff:
            continue
            
        try:
            # File ka path nikalein
            first_line = file_diff.split('\n')[0]
            file_path = first_line.split(' b/')[-1].strip()

            # Changed line numbers ko dhoondhein
            changed_lines = set()
            current_line_num = 0
            for line in file_diff.split('\n'):
                if line.startswith('@@'):
                    current_line_num = parse_hunk_header(line)
                elif line.startswith('+') and not line.startswith('+++'):
                    changed_lines.add(current_line_num)
                    current_line_num += 1
                elif not line.startswith('-'):
                    current_line_num += 1
            
            if not changed_lines:
                continue

            logger.info(f"  [DIFF] Found {len(changed_lines)} changed lines in: {file_path}")

            # File ka naya content nikalein aur use parse karein
            if not repo_path or not commit_hash:
                logger.warning(f"  [WARN] Skipping file {file_path} due to missing repo_path or commit_hash.")
                continue

            full_content = get_file_content_from_commit(repo_path, commit_hash, file_path)
            if not full_content:
                continue
            
            parsed_data = parser.parse(code=full_content, filename=file_path)
            
            # Combine top-level functions and classes from the parser
            all_parser_blocks: List[Union[ParserFunctionInfo, ParserClassInfo]] = []
            all_parser_blocks.extend(parsed_data.functions)
            all_parser_blocks.extend(parsed_data.classes)

            # Check for overlap and convert to state models
            for block in all_parser_blocks:
                block_lines = set(range(block.start_line, block.end_line + 1))
                
                if not changed_lines.isdisjoint(block_lines):
                    state_block = None
                    if isinstance(block, ParserClassInfo):
                        state_block = convert_parser_class_to_state_class(block, file_path)
                    elif isinstance(block, ParserFunctionInfo):
                        state_block = convert_parser_func_to_state_func(block, file_path)
                    
                    if state_block:
                        # --- BADLAAV 3: Change Type set karein ---
                        if state_block.doc_id in mapping:
                            state_block.change_type = "MODIFIED"
                        else:
                            state_block.change_type = "ADDED"
                        # -----------------------------------------
                        
                        changed_blocks.append(state_block)
                        logger.info(f"  [MATCH] Detected change in {type(block).__name__}: {state_block.doc_id} ({state_block.change_type})")

        except Exception as e:
            logger.error(f"  [ERROR] Failed to parse diff for a file. Error: {e}", exc_info=True)
            continue

    return {"parsed_code_changes": changed_blocks}
