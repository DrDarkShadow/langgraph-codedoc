# codedoc/agents/doc_generator_agent.py (OPTIMIZED VERSION)
"""
Optimized Document Generator Agent with Grouped Chunk Processing

This version processes file groups efficiently, making only one LLM call per file
regardless of how many functions changed within that file.
"""

from __future__ import annotations
import threading
from typing import TYPE_CHECKING, Dict, Optional, TypedDict, Any, List
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from functools import partial

if TYPE_CHECKING:
    from doc_meta_info import MetaInfo

from colorama import Fore, Style
from chat_engine import ChatEngine
from doc_meta_info import DocItemStatus, MetaInfo, DocItem, need_to_generate, DocItemType
from log import logger
from multi_task_dispatch import worker
from settings import SettingsManager
from diff_chunker import DiffChunk, FileChunkGroup
from agents.excel_generator_agent import ExcelGeneratorAgent


class State(TypedDict):
    meta_info: MetaInfo
    in_generation_process: bool
    document_version: str
    task_manager: Optional[Dict]
    changes: dict
    unstaged_files: list
    diff_chunks: List[DiffChunk]
    file_groups: List[FileChunkGroup]


class OptimizedDocGeneratorAgent:
    """
    Optimized agent that processes file groups instead of individual items.
    
    Key optimizations:
    1. Groups all changes within a file into a single LLM call
    2. Provides full file context to the LLM
    3. Uses ThreadPoolExecutor for concurrent file processing
    4. Respects max_thread_count for rate limiting
    5. Maintains backward compatibility with existing workflow
    """
    
    def __init__(self, chat_engine: ChatEngine, meta_info: MetaInfo):
        self.chat_engine = chat_engine
        self.meta_info = meta_info
        self.excel_generator = ExcelGeneratorAgent()
        self.stats = {
            'files_processed': 0,
            'chunks_processed': 0,
            'llm_calls_made': 0,
            'errors': 0
        }
    
    def generate_docs(self, state: State) -> dict:
        """
        Generate documentation for changed code.
        
        This method now supports TWO modes:
        1. NEW: Process file_groups (one LLM call per file)
        2. OLD: Process task_manager (backward compatibility)
        """
        logger.info("DocGeneratorAgent: Starting documentation generation")
        
        # Check if we have the new chunk-based data
        if 'file_groups' in state and state['file_groups']:
            return self._generate_docs_from_groups(state)
        
        # Fall back to old task-based approach
        return self._generate_docs_from_tasks(state)
    
    def _generate_docs_from_groups(self, state: State) -> dict:
        """
        NEW APPROACH: Process file groups efficiently.
        
        Each file group contains all changed functions/classes for one file.
        We make ONE LLM call per file, providing full context.
        """
        file_groups = state['file_groups']
        
        meta_info = state['meta_info']
        if not file_groups:
            logger.info("No file groups to process")
            return {"meta_info": meta_info}
        
        logger.info(f"Processing {len(file_groups)} file groups")
        
        # Get max thread count from settings
        max_workers = SettingsManager.get_setting().project.max_thread_count
        
        # Process file groups concurrently
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all file groups for processing
            future_to_group = {
                executor.submit(self._process_file_group, group, meta_info): group
                for group in file_groups
            }
            
            # Process results as they complete
            for future in as_completed(future_to_group):
                group = future_to_group[future]
                try:
                    result = future.result()
                    if result:
                        logger.info(f"✅ Successfully processed {group.file_path}")
                        self.stats['files_processed'] += 1
                        self.stats['chunks_processed'] += len(group.chunks)
                    else:
                        logger.warning(f"⚠️ No result for {group.file_path}")
                        
                except Exception as e:
                    logger.error(
                        f"❌ Error processing {group.file_path}: {e}", 
                        exc_info=True
                    )
                    self.stats['errors'] += 1
        
        # Log final statistics
        self._log_statistics()
        
        # Checkpoint the meta_info
        project_settings = SettingsManager.get_setting().project
        if not project_settings.target_repo:
            raise ValueError("Target repository path is not configured.")
        
        meta_info.checkpoint(
            target_dir_path=Path(project_settings.target_repo) / project_settings.hierarchy_name,
            flash_reference_relation=True
        )
        
        return {"meta_info": meta_info}
    
    def _process_file_group(self, group: FileChunkGroup, meta_info: MetaInfo) -> bool:
        """
        Process a single file group (all changes in one file).
        
        This makes ONE LLM call with full context of all changes in the file.
        """
        try:
            logger.info(f"Processing file group: {group.file_path}")
            logger.debug(f"  {len(group.chunks)} chunks to document")
            
            # Build a comprehensive context for the LLM
            context = self._build_file_context(group)
            
            # Generate documentation for all chunks in one call
            self.stats['llm_calls_made'] += 1
            documentation = self._generate_file_documentation(group, context)
            
            if not documentation:
                logger.warning(f"No documentation generated for {group.file_path}")
                return False
            
            # Update doc_items with the generated documentation
            self._update_doc_items(group, documentation, meta_info)
            
            return True
            
        except Exception as e:
            logger.error(f"Error processing file group {group.file_path}: {e}", exc_info=True)
            return False
    
    def _build_file_context(self, group: FileChunkGroup) -> Dict[str, Any]:
        """
        Build comprehensive context for a file group.
        
        This includes:
        - All changed functions/classes
        - Their dependencies
        - The overall file structure
        - Change statistics
        """
        context = {
            'file_path': group.file_path,
            'language': group.language,
            'total_changes': f"+{group.total_added_lines}/-{group.total_removed_lines}",
            'changed_items': [],
            'file_summary': group.get_summary()
        }
        
        for chunk in group.chunks:
            item_context = {
                'type': chunk.chunk_type,
                'name': chunk.object_name,
                'parent': chunk.parent_name,
                'qualified_name': chunk.get_full_qualified_name(),
                'changes': chunk.get_change_summary(),
                'old_code': chunk.old_code,
                'new_code': chunk.new_code,
                'ast_metadata': chunk.ast_metadata,
                'dependencies': chunk.depends_on,
                'start_line': chunk.start_line,
                'end_line': chunk.end_line
            }
            context['changed_items'].append(item_context)
        
        return context
    
    def _generate_file_documentation(
        self, 
        group: FileChunkGroup, 
        context: Dict[str, Any]
    ) -> Dict[str, str]:
        """
        Generate documentation for all changed items in a file.
        
        Makes a SINGLE LLM call with context about all changes.
        Returns a mapping from item name to documentation.
        """
        try:
            # Build a comprehensive prompt
            prompt = self._build_comprehensive_prompt(group, context)
            
            # Call LLM once for the entire file
            logger.debug(f"Making LLM call for {group.file_path}")
            response = self.chat_engine.llm.invoke(prompt)
            
            # Convert response.content to string if it's not already
            response_text = response.content
            if isinstance(response_text, list):
                # If it's a list, join the elements
                response_text = " ".join(str(item) for item in response_text)
            elif not isinstance(response_text, str):
                # If it's something else, convert to string
                response_text = str(response_text)
            
            # Parse the response into individual documentation sections
            documentation = self._parse_llm_response(response_text, context)
            
            return documentation
            
        except Exception as e:
            logger.error(f"LLM call failed for {group.file_path}: {e}", exc_info=True)
            return {}
    
    def _build_comprehensive_prompt(
        self, 
        group: FileChunkGroup, 
        context: Dict[str, Any]
    ) -> str:
        """
        Build a comprehensive prompt for documenting all changes in a file.
        
        The prompt includes:
        1. File overview
        2. List of all changed functions/classes
        3. Code snippets showing old vs new
        4. Instructions to document each change
        """
        prompt_parts = [
            "# Documentation Task: Code Changes in Multiple Functions",
            "",
            f"## File: {group.file_path}",
            f"Language: {group.language}",
            f"Total Changes: {context['total_changes']} lines",
            "",
            "## Changed Items:",
            ""
        ]
        
        # Add details for each changed item
        for i, item in enumerate(context['changed_items'], 1):
            prompt_parts.extend([
                f"### {i}. {item['type'].title()}: {item['name']}",
                f"   - Qualified Name: {item['qualified_name']}",
                f"   - Changes: {item['changes']}",
                f"   - Location: Lines {item['start_line']}-{item['end_line']}",
                ""
            ])
            
            # Add code context if available
            if item.get('new_code'):
                prompt_parts.extend([
                    "   **New Code:**",
                    "   ```" + group.language,
                    "   " + item['new_code'][:500] + ("..." if len(item['new_code']) > 500 else ""),
                    "   ```",
                    ""
                ])
        
        prompt_parts.extend([
            "",
            "## Task:",
            "For EACH changed item listed above, generate clear, concise documentation that:",
            "1. Explains what the function/class does",
            "2. Documents all parameters and return values",
            "3. Describes the changes made (what was added/modified)",
            "4. Notes any important implications of the changes",
            "",
            "Format your response as follows:",
            "```",
            "ITEM: <function_or_class_name>",
            "DOCUMENTATION:",
            "<your documentation here>",
            "---",
            "```",
            "",
            "Generate documentation for all items now:"
        ])
        
        return "\n".join(prompt_parts)
    
    def _parse_llm_response(
        self, 
        response: str, 
        context: Dict[str, Any]
    ) -> Dict[str, str]:
        """
        Parse LLM response into individual documentation sections.
        
        Expects format:
        ITEM: function_name
        DOCUMENTATION:
        <doc text>
        ---
        """
        documentation = {}
        
        # Split response into sections
        sections = response.split('---')
        
        for section in sections:
            section = section.strip()
            if not section:
                continue
            
            # Extract item name
            if 'ITEM:' in section:
                lines = section.split('\n')
                item_name = None
                doc_lines = []
                in_doc = False
                
                for line in lines:
                    if line.startswith('ITEM:'):
                        item_name = line.replace('ITEM:', '').strip()
                    elif line.startswith('DOCUMENTATION:'):
                        in_doc = True
                    elif in_doc:
                        doc_lines.append(line)
                
                if item_name and doc_lines:
                    documentation[item_name] = '\n'.join(doc_lines).strip()
        
        # Fallback: if parsing failed, try to match by item names
        if not documentation:
            for item in context['changed_items']:
                # Simple heuristic: if item name appears in response, extract surrounding text
                if item['name'] in response:
                    # Extract a reasonable chunk around the name
                    idx = response.find(item['name'])
                    start = max(0, idx - 100)
                    end = min(len(response), idx + 500)
                    documentation[item['name']] = response[start:end]
        
        return documentation
    
    def _update_doc_items(
        self, 
        group: FileChunkGroup, 
        documentation: Dict[str, str],
        meta_info: MetaInfo
    ):
        """
        Update the meta_info DocItems with generated documentation.
        """
        for chunk in group.chunks:
            # Find the corresponding DocItem
            doc_item = self._find_doc_item(chunk, meta_info)
            
            if not doc_item:
                logger.warning(f"Could not find DocItem for {chunk.get_full_qualified_name()}")
                continue
            
            # Get documentation for this chunk
            doc = documentation.get(chunk.object_name)
            
            if doc:
                # Update the doc_item
                doc_item.md_content.append(doc)
                doc_item.item_status = DocItemStatus.doc_up_to_date

                # Generate Excel file from markdown
                file_item = doc_item
                while file_item.item_type != DocItemType._file and file_item.father:
                    file_item = file_item.father
                
                if file_item.item_type == DocItemType._file:
                    # Construct the full path for the markdown file
                    project_settings = SettingsManager.get_setting().project
                    if project_settings.target_repo:
                        md_file_path = project_settings.target_repo / project_settings.hierarchy_name / f"{file_item.get_full_name()}.md"
                        output_path = md_file_path.with_suffix('.xlsx')
                        self.excel_generator.generate_excel(doc, str(output_path))

                logger.debug(f"✅ Updated documentation for {chunk.object_name}")
            else:
                logger.warning(f"⚠️ No documentation generated for {chunk.object_name}")
                doc_item.item_status = DocItemStatus.doc_has_not_been_generated
        
        # Checkpoint after each file
        project_settings = SettingsManager.get_setting().project
        if project_settings.target_repo:
            meta_info.checkpoint(
                target_dir_path=Path(project_settings.target_repo) / project_settings.hierarchy_name
            )
    
    def _find_doc_item(self, chunk: DiffChunk, meta_info: MetaInfo) -> Optional[DocItem]:
        """
        Find the DocItem corresponding to a DiffChunk.
        
        Searches through the meta_info hierarchy to find the matching item.
        """
        # Navigate to the file
        file_parts = chunk.file_path.split('/')
        current_item = meta_info.target_repo_hierarchical_tree
        
        # Traverse to the file
        for part in file_parts:
            if part in current_item.children:
                current_item = current_item.children[part]
            else:
                return None
        
        # Search for the object within the file
        if chunk.chunk_type == 'method' and chunk.parent_name:
            # For methods, first find the class
            if chunk.parent_name in current_item.children:
                class_item = current_item.children[chunk.parent_name]
                # Then find the method
                if chunk.object_name in class_item.children:
                    return class_item.children[chunk.object_name]
        else:
            # For functions and classes, search directly
            if chunk.object_name in current_item.children:
                return current_item.children[chunk.object_name]
        
        return None
    
    def _generate_docs_from_tasks(self, state: State) -> dict:
        """
        OLD APPROACH: Process tasks from task_manager (backward compatibility).
        
        This maintains the original behavior for non-chunked workflows.
        """
        logger.info("Using legacy task-based documentation generation")
        
        task_manager = state["task_manager"]
        meta_info = state['meta_info']
        
        # Use functools.partial to create a handler with the meta_info object
        handler = partial(self.generate_doc_for_a_single_item, meta_info=meta_info)
        
        threads = [
            threading.Thread(
                target=worker,
                args=(task_manager, process_id, handler),
            )
            for process_id in range(SettingsManager.get_setting().project.max_thread_count)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        
        project_settings = SettingsManager.get_setting().project
        if not project_settings.target_repo:
            raise ValueError("Target repository path is not configured.")

        meta_info.checkpoint(
            target_dir_path=Path(project_settings.target_repo) / project_settings.hierarchy_name,
            flash_reference_relation=True,
        )
        return {"meta_info": meta_info}
    
    def generate_doc_for_a_single_item(self, doc_item: DocItem, meta_info: MetaInfo):
        """Legacy method for backward compatibility"""
        try:
            # Validate that we have actual code content
            if 'code_content' not in doc_item.content:
                logger.error(f"No code content for {doc_item.get_full_name()}")
                return
            
            code_content = doc_item.content['code_content']
            if not code_content or len(code_content.strip()) == 0:
                logger.error(f"Empty code content for {doc_item.get_full_name()}")
                return
            
            logger.info(f"Documenting {doc_item.obj_name}: {len(code_content)} characters of code")
            
            response_message = self.chat_engine.generate_doc(doc_item=doc_item)
            
            doc_item.md_content.append(response_message)
            doc_item.item_status = DocItemStatus.doc_up_to_date
            
            project_settings = SettingsManager.get_setting().project
            if not project_settings.target_repo:
                raise ValueError("Target repository path is not configured.")

            meta_info.checkpoint(
                target_dir_path=Path(project_settings.target_repo) / project_settings.hierarchy_name
            )
        except Exception:
            logger.exception(
                f"Document generation failed: {doc_item.get_full_name()}"
            )
            doc_item.item_status = DocItemStatus.doc_has_not_been_generated
    
    def _log_statistics(self):
        """Log final processing statistics"""
        logger.info("=" * 60)
        logger.info("DOCUMENTATION GENERATION STATISTICS")
        logger.info("=" * 60)
        logger.info(f"Files Processed: {self.stats['files_processed']}")
        logger.info(f"Chunks Processed: {self.stats['chunks_processed']}")
        logger.info(f"LLM Calls Made: {self.stats['llm_calls_made']}")
        logger.info(f"Errors: {self.stats['errors']}")
        
        if self.stats['files_processed'] > 0:
            avg_chunks = self.stats['chunks_processed'] / self.stats['files_processed']
            logger.info(f"Average Chunks per File: {avg_chunks:.1f}")
        
        logger.info("=" * 60)


# Backward compatibility
DocGeneratorAgent = OptimizedDocGeneratorAgent
