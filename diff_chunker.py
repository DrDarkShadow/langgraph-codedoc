# codedoc/diff_chunker.py
"""
Advanced Git Diff Chunking System with Tree-Sitter AST Integration

This module provides intelligent chunking of git diffs by:
1. Parsing file structure using tree-sitter AST
2. Mapping diff hunks to semantic code units (functions/classes)
3. Enriching chunks with metadata for context preservation
4. Validating chunk boundaries for semantic integrity
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple, Set
from pathlib import Path
import re
from log import logger
from code_analysis.parser_agent import CodeParserAgent


@dataclass
class DiffHunk:
    """Represents a single diff hunk from git"""
    file_path: str
    start_line: int
    end_line: int
    added_lines: List[Tuple[int, str]]  # (line_number, content)
    removed_lines: List[Tuple[int, str]]  # (line_number, content)
    context_lines: List[Tuple[int, str]]  # (line_number, content)
    hunk_header: str  # e.g., "@@ -43,7 +43,9 @@"


@dataclass
class DiffChunk:
    """
    Enriched diff chunk representing a logical change unit.
    
    This is the core data structure that maps git diffs to semantic code units.
    Each chunk represents changes to a specific function, class, or module.
    """
    # File identification
    file_path: str
    relative_path: str
    
    # Semantic context from AST
    chunk_type: str  # 'function', 'class', 'method', 'module', 'unknown'
    parent_name: Optional[str]  # Class name if this is a method
    object_name: str  # Function/class/method name
    
    # Location metadata
    start_line: int
    end_line: int
    total_lines: int
    
    # Change details
    hunks: List[DiffHunk] = field(default_factory=list)
    added_line_count: int = 0
    removed_line_count: int = 0
    
    # Code content
    old_code: Optional[str] = None
    new_code: Optional[str] = None
    
    # AST metadata
    ast_metadata: Dict = field(default_factory=dict)
    
    # Relationships
    depends_on: List[str] = field(default_factory=list)  # Functions/classes this depends on
    referenced_by: List[str] = field(default_factory=list)  # Functions/classes that reference this
    
    def get_full_qualified_name(self) -> str:
        """Returns the fully qualified name of this chunk"""
        if self.parent_name:
            return f"{self.file_path}::{self.parent_name}.{self.object_name}"
        return f"{self.file_path}::{self.object_name}"
    
    def get_change_summary(self) -> str:
        """Returns a human-readable summary of changes"""
        return f"+{self.added_line_count}/-{self.removed_line_count} lines in {self.chunk_type} '{self.object_name}'"


@dataclass
class FileChunkGroup:
    """
    Groups all chunks from a single file for efficient processing.
    This ensures one LLM call per file regardless of how many functions changed.
    """
    file_path: str
    chunks: List[DiffChunk] = field(default_factory=list)
    total_added_lines: int = 0
    total_removed_lines: int = 0
    language: str = "unknown"
    
    def get_summary(self) -> str:
        """Returns summary of all changes in this file"""
        return (
            f"File: {self.file_path}\n"
            f"Language: {self.language}\n"
            f"Changed functions/classes: {len(self.chunks)}\n"
            f"Total changes: +{self.total_added_lines}/-{self.total_removed_lines} lines"
        )


class DiffChunker:
    """
    Advanced diff chunking engine that maps git diffs to semantic code units.
    
    This class is the heart of the diff processing pipeline. It:
    1. Parses git diffs to extract hunks
    2. Uses tree-sitter AST to map hunks to functions/classes
    3. Creates enriched DiffChunks with full context
    4. Groups chunks by file for efficient processing
    5. Validates semantic integrity of chunk boundaries
    """
    
    def __init__(self, repo_path: str):
        self.repo_path = Path(repo_path)
        self.parser_agent = CodeParserAgent()
        logger.info(f"DiffChunker initialized for repo: {repo_path}")
    
    def parse_diff_hunks(self, diff_text: str, file_path: str) -> List[DiffHunk]:
        """
        Parse raw git diff text into structured DiffHunk objects.
        
        Args:
            diff_text: Raw diff output from git
            file_path: Path to the file being diffed
            
        Returns:
            List of DiffHunk objects representing the changes
        """
        hunks = []
        current_hunk = None
        
        # Regex to match hunk headers: @@ -start,count +start,count @@
        hunk_header_pattern = re.compile(r'^@@ -(\d+),?(\d*) \+(\d+),?(\d*) @@')
        
        for line in diff_text.split('\n'):
            # Check for hunk header
            match = hunk_header_pattern.match(line)
            if match:
                # Save previous hunk if exists
                if current_hunk:
                    hunks.append(current_hunk)
                
                # Parse hunk header
                old_start = int(match.group(1))
                old_count = int(match.group(2)) if match.group(2) else 1
                new_start = int(match.group(3))
                new_count = int(match.group(4)) if match.group(4) else 1
                
                current_hunk = DiffHunk(
                    file_path=file_path,
                    start_line=new_start,
                    end_line=new_start + new_count - 1,
                    added_lines=[],
                    removed_lines=[],
                    context_lines=[],
                    hunk_header=line
                )
                continue
            
            if not current_hunk:
                continue
            
            # Parse diff lines
            if line.startswith('+') and not line.startswith('+++'):
                # Added line
                line_content = line[1:]  # Remove '+'
                line_num = current_hunk.start_line + len(current_hunk.added_lines)
                current_hunk.added_lines.append((line_num, line_content))
                
            elif line.startswith('-') and not line.startswith('---'):
                # Removed line
                line_content = line[1:]  # Remove '-'
                line_num = current_hunk.start_line + len(current_hunk.removed_lines)
                current_hunk.removed_lines.append((line_num, line_content))
                
            elif line.startswith(' '):
                # Context line (unchanged)
                line_content = line[1:]  # Remove ' '
                line_num = current_hunk.start_line + len(current_hunk.context_lines)
                current_hunk.context_lines.append((line_num, line_content))
        
        # Don't forget the last hunk
        if current_hunk:
            hunks.append(current_hunk)
        
        logger.debug(f"Parsed {len(hunks)} hunks from diff for {file_path}")
        return hunks
    
    def map_hunks_to_ast_nodes(
        self, 
        hunks: List[DiffHunk], 
        file_path: str
    ) -> List[DiffChunk]:
        """
        Map diff hunks to semantic code units using tree-sitter AST.
        
        This is the core algorithm that creates the semantic connection between
        raw git diffs and the actual code structure.
        
        Args:
            hunks: List of parsed diff hunks
            file_path: Path to the file
            
        Returns:
            List of enriched DiffChunks mapped to functions/classes
        """
        chunks = []
        
        try:
            # Parse the file to get AST structure
            full_path = self.repo_path / file_path
            if not full_path.exists():
                logger.warning(f"File not found: {full_path}")
                return self._create_fallback_chunks(hunks, file_path)
            
            parsed_code = self.parser_agent.parse_file(str(full_path))
            
            # Build a mapping of line numbers to AST nodes
            line_to_node_map = self._build_line_to_node_map(parsed_code)
            
            # Process each hunk
            for hunk in hunks:
                # Find which AST node(s) this hunk belongs to
                affected_nodes = self._find_affected_nodes(
                    hunk, 
                    line_to_node_map,
                    parsed_code
                )
                
                if not affected_nodes:
                    # Hunk doesn't belong to any specific function/class
                    # Create a module-level chunk
                    chunk = self._create_module_level_chunk(hunk, file_path, parsed_code)
                    chunks.append(chunk)
                else:
                    # Create a chunk for each affected node
                    for node_info in affected_nodes:
                        chunk = self._create_chunk_from_node(
                            hunk, 
                            node_info, 
                            file_path,
                            parsed_code
                        )
                        chunks.append(chunk)
            
            # Merge chunks that belong to the same function/class
            merged_chunks = self._merge_duplicate_chunks(chunks)
            
            # Validate chunk boundaries
            validated_chunks = self._validate_chunk_boundaries(merged_chunks, parsed_code)
            
            logger.info(f"Created {len(validated_chunks)} semantic chunks for {file_path}")
            return validated_chunks
            
        except Exception as e:
            logger.error(f"Error mapping hunks to AST for {file_path}: {e}", exc_info=True)
            return self._create_fallback_chunks(hunks, file_path)
    
    def _build_line_to_node_map(self, parsed_code) -> Dict[int, List[Dict]]:
        """
        Build a mapping from line numbers to AST nodes (functions/classes).
        
        This allows O(1) lookup of which function/class a line belongs to.
        """
        line_map = {}
        
        # Map functions
        for func in parsed_code.functions:
            for line in range(func.start_line, func.end_line + 1):
                if line not in line_map:
                    line_map[line] = []
                line_map[line].append({
                    'type': 'function',
                    'name': func.name,
                    'parent': None,
                    'start_line': func.start_line,
                    'end_line': func.end_line,
                    'node': func
                })
        
        # Map classes and their methods
        for cls in parsed_code.classes:
            for line in range(cls.start_line, cls.end_line + 1):
                if line not in line_map:
                    line_map[line] = []
                line_map[line].append({
                    'type': 'class',
                    'name': cls.name,
                    'parent': None,
                    'start_line': cls.start_line,
                    'end_line': cls.end_line,
                    'node': cls
                })
            
            # Map methods within the class
            for method in cls.methods:
                for line in range(method.start_line, method.end_line + 1):
                    if line not in line_map:
                        line_map[line] = []
                    line_map[line].append({
                        'type': 'method',
                        'name': method.name,
                        'parent': cls.name,
                        'start_line': method.start_line,
                        'end_line': method.end_line,
                        'node': method
                    })
        
        return line_map
    
    def _find_affected_nodes(
        self, 
        hunk: DiffHunk, 
        line_map: Dict[int, List[Dict]],
        parsed_code
    ) -> List[Dict]:
        """
        Find which AST nodes (functions/classes) are affected by a hunk.
        
        Uses the line-to-node mapping to determine which semantic units
        contain the changed lines.
        """
        affected = set()
        
        # Check all changed lines (both added and removed)
        all_changed_lines = [ln for ln, _ in hunk.added_lines] + \
                           [ln for ln, _ in hunk.removed_lines]
        
        for line_num in all_changed_lines:
            if line_num in line_map:
                for node_info in line_map[line_num]:
                    # Use tuple for hashability (can't hash dict)
                    node_key = (
                        node_info['type'],
                        node_info['name'],
                        node_info['parent'],
                        node_info['start_line'],
                        node_info['end_line']
                    )
                    affected.add(node_key)
        
        # Convert back to list of dicts
        result = []
        for node_key in affected:
            node_type, name, parent, start, end = node_key
            # Find the actual node object
            node_obj = None
            for line_num in range(start, end + 1):
                if line_num in line_map:
                    for info in line_map[line_num]:
                        if (info['type'] == node_type and 
                            info['name'] == name and 
                            info['parent'] == parent):
                            node_obj = info['node']
                            break
                if node_obj:
                    break
            
            result.append({
                'type': node_type,
                'name': name,
                'parent': parent,
                'start_line': start,
                'end_line': end,
                'node': node_obj
            })
        
        # Sort by specificity (methods before classes)
        result.sort(key=lambda x: (x['start_line'], -(x['end_line'] - x['start_line'])))
        
        return result
    
    def _create_chunk_from_node(
        self, 
        hunk: DiffHunk, 
        node_info: Dict,
        file_path: str,
        parsed_code
    ) -> DiffChunk:
        """Create an enriched DiffChunk from a hunk and AST node."""
        node = node_info['node']
        
        # Extract old and new code
        old_code = getattr(node, 'body_text', None) or ""
        new_code = old_code  # Will be updated by applying diff
        
        # Calculate change statistics
        added_count = len(hunk.added_lines)
        removed_count = len(hunk.removed_lines)
        
        # Build AST metadata
        ast_metadata = {
            'parameters': getattr(node, 'parameters', []),
            'return_type': getattr(node, 'return_type', None),
            'decorators': getattr(node, 'decorators', []),
            'modifiers': getattr(node, 'modifiers', []),
            'docstring': getattr(node, 'docstring', None),
        }
        
        # Extract dependencies
        depends_on = getattr(node, 'calls_made', []) + \
                    getattr(node, 'variables_used', [])
        
        chunk = DiffChunk(
            file_path=file_path,
            relative_path=file_path,
            chunk_type=node_info['type'],
            parent_name=node_info['parent'],
            object_name=node_info['name'],
            start_line=node_info['start_line'],
            end_line=node_info['end_line'],
            total_lines=node_info['end_line'] - node_info['start_line'] + 1,
            hunks=[hunk],
            added_line_count=added_count,
            removed_line_count=removed_count,
            old_code=old_code,
            new_code=new_code,
            ast_metadata=ast_metadata,
            depends_on=depends_on,
        )
        
        logger.debug(f"Created chunk: {chunk.get_full_qualified_name()} ({chunk.get_change_summary()})")
        return chunk
    
    def _create_module_level_chunk(
        self, 
        hunk: DiffHunk, 
        file_path: str,
        parsed_code
    ) -> DiffChunk:
        """Create a module-level chunk for changes outside functions/classes."""
        return DiffChunk(
            file_path=file_path,
            relative_path=file_path,
            chunk_type='module',
            parent_name=None,
            object_name=Path(file_path).stem,
            start_line=hunk.start_line,
            end_line=hunk.end_line,
            total_lines=hunk.end_line - hunk.start_line + 1,
            hunks=[hunk],
            added_line_count=len(hunk.added_lines),
            removed_line_count=len(hunk.removed_lines),
            ast_metadata={'type': 'module_level'}
        )
    
    def _create_fallback_chunks(
        self, 
        hunks: List[DiffHunk], 
        file_path: str
    ) -> List[DiffChunk]:
        """Create basic chunks when AST parsing fails."""
        logger.warning(f"Creating fallback chunks for {file_path}")
        return [
            DiffChunk(
                file_path=file_path,
                relative_path=file_path,
                chunk_type='unknown',
                parent_name=None,
                object_name=f"hunk_{i}",
                start_line=hunk.start_line,
                end_line=hunk.end_line,
                total_lines=hunk.end_line - hunk.start_line + 1,
                hunks=[hunk],
                added_line_count=len(hunk.added_lines),
                removed_line_count=len(hunk.removed_lines)
            )
            for i, hunk in enumerate(hunks)
        ]
    
    def _merge_duplicate_chunks(self, chunks: List[DiffChunk]) -> List[DiffChunk]:
        """
        Merge chunks that belong to the same function/class.
        
        Sometimes multiple hunks affect the same function, so we need to
        merge them into a single logical unit.
        """
        merged = {}
        
        for chunk in chunks:
            key = chunk.get_full_qualified_name()
            
            if key in merged:
                # Merge with existing chunk
                existing = merged[key]
                existing.hunks.extend(chunk.hunks)
                existing.added_line_count += chunk.added_line_count
                existing.removed_line_count += chunk.removed_line_count
                existing.start_line = min(existing.start_line, chunk.start_line)
                existing.end_line = max(existing.end_line, chunk.end_line)
                existing.total_lines = existing.end_line - existing.start_line + 1
            else:
                merged[key] = chunk
        
        return list(merged.values())
    
    def _validate_chunk_boundaries(
        self, 
        chunks: List[DiffChunk],
        parsed_code
    ) -> List[DiffChunk]:
        """
        Validate that chunk boundaries preserve semantic integrity.
        
        Ensures no function or class is split incorrectly.
        """
        validated = []
        
        for chunk in chunks:
            # Check if chunk boundaries align with AST node boundaries
            if chunk.chunk_type in ['function', 'method', 'class']:
                # Find the corresponding AST node
                matching_node = None
                
                if chunk.chunk_type in ['function', 'method']:
                    for func in parsed_code.functions:
                        if func.name == chunk.object_name:
                            matching_node = func
                            break
                    
                    # Check class methods
                    if not matching_node:
                        for cls in parsed_code.classes:
                            for method in cls.methods:
                                if method.name == chunk.object_name:
                                    matching_node = method
                                    break
                
                elif chunk.chunk_type == 'class':
                    for cls in parsed_code.classes:
                        if cls.name == chunk.object_name:
                            matching_node = cls
                            break
                
                if matching_node:
                    # Validate boundaries match
                    if (chunk.start_line != matching_node.start_line or 
                        chunk.end_line != matching_node.end_line):
                        logger.warning(
                            f"Chunk boundary mismatch for {chunk.object_name}: "
                            f"chunk({chunk.start_line}-{chunk.end_line}) != "
                            f"ast({matching_node.start_line}-{matching_node.end_line})"
                        )
                        # Adjust to match AST boundaries
                        chunk.start_line = matching_node.start_line
                        chunk.end_line = matching_node.end_line
                        chunk.total_lines = chunk.end_line - chunk.start_line + 1
            
            validated.append(chunk)
        
        return validated
    
    def create_file_groups(self, chunks: List[DiffChunk]) -> List[FileChunkGroup]:
        """
        Group chunks by file for efficient batch processing.
        
        This ensures one LLM call per file, regardless of how many
        functions changed within that file.
        """
        groups = {}
        
        for chunk in chunks:
            if chunk.file_path not in groups:
                # Detect language
                language = self.parser_agent.detect_language(
                    code="",  # We don't need actual code for detection
                    filename=chunk.file_path
                ) or "unknown"
                
                groups[chunk.file_path] = FileChunkGroup(
                    file_path=chunk.file_path,
                    language=language
                )
            
            group = groups[chunk.file_path]
            group.chunks.append(chunk)
            group.total_added_lines += chunk.added_line_count
            group.total_removed_lines += chunk.removed_line_count
        
        logger.info(f"Created {len(groups)} file groups from {len(chunks)} chunks")
        return list(groups.values())
    
    def chunk_diff(self, diff_text: str, file_path: str) -> List[DiffChunk]:
        """
        Main entry point: Convert raw git diff to enriched semantic chunks.
        
        Args:
            diff_text: Raw git diff output
            file_path: Path to the changed file
            
        Returns:
            List of enriched DiffChunk objects
        """
        logger.info(f"Chunking diff for file: {file_path}")
        
        # Step 1: Parse raw diff into hunks
        hunks = self.parse_diff_hunks(diff_text, file_path)
        
        if not hunks:
            logger.warning(f"No hunks found in diff for {file_path}")
            return []
        
        # Step 2: Map hunks to AST nodes and create semantic chunks
        chunks = self.map_hunks_to_ast_nodes(hunks, file_path)
        
        return chunks