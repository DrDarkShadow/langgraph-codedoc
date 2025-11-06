# codedoc/agents/change_detector_agent.py (ENHANCED VERSION)
"""
Enhanced Change Detector Agent with Diff Chunking Support

This version integrates the DiffChunker to provide rich, semantic change information
instead of just file paths and line numbers.
"""

import os
from typing import Dict, Optional, TypedDict, Any, List

from change_detector import ChangeDetector
from doc_meta_info import MetaInfo
from log import logger
from diff_chunker import DiffChunker, DiffChunk, FileChunkGroup


class State(TypedDict):
    meta_info: MetaInfo
    in_generation_process: bool
    document_version: str
    task_manager: Optional[Dict]
    changes: dict
    unstaged_files: list
    # New fields for chunked diffs
    diff_chunks: List[DiffChunk]
    file_groups: List[FileChunkGroup]


class EnhancedChangeDetectorAgent:
    """
    Enhanced version that provides semantic diff chunks instead of raw git data.
    
    Key improvements:
    1. Uses DiffChunker to create semantic change units
    2. Maps changes to specific functions/classes
    3. Provides full context for each change
    4. Groups changes by file for efficient processing
    """
    
    def __init__(self, change_detector: ChangeDetector):
        self.change_detector = change_detector
        self.diff_chunker = DiffChunker(repo_path=change_detector.repo_path)
        logger.info("Enhanced ChangeDetectorAgent initialized with diff chunking")
    
    def detect_changes(self, state: State) -> dict:
        """
        Detect changes and create semantic diff chunks.
        
        Returns enriched state with:
        - changes: Original file-level changes (backward compatibility)
        - diff_chunks: List of semantic DiffChunk objects
        - file_groups: FileChunkGroup objects for batch processing
        """
        logger.info("ChangeDetectorAgent: Detecting changes with semantic chunking")
        
        # Get staged files (existing functionality)
        staged_files = self.change_detector.get_staged_files()
        
        if not staged_files:
            logger.info("No staged files detected")
            return {
                "changes": {},
                "diff_chunks": [],
                "file_groups": []
            }
        
        # Process each staged file
        all_chunks = []
        parsed_changes = {}
        
        for file_path, is_new in staged_files.items():
            try:
                logger.info(f"Processing changes in: {file_path}")
                
                # Get the raw diff
                full_path = os.path.join(self.change_detector.repo_path, file_path)
                diff_text = self.change_detector.get_file_diff(file_path, is_new)
                
                if not diff_text:
                    logger.warning(f"No diff text for {file_path}")
                    continue
                
                # Convert diff lines to text
                if isinstance(diff_text, list):
                    diff_text = '\n'.join(diff_text)
                
                # Create semantic chunks from the diff
                chunks = self.diff_chunker.chunk_diff(diff_text, file_path)
                
                if chunks:
                    all_chunks.extend(chunks)
                    
                    # Store for backward compatibility
                    parsed_changes[file_path] = {
                        "is_new": is_new,
                        "chunks": chunks,
                        "chunk_count": len(chunks),
                        "total_changes": sum(c.added_line_count + c.removed_line_count for c in chunks)
                    }
                    
                    logger.info(
                        f"Created {len(chunks)} semantic chunks for {file_path} "
                        f"(+{sum(c.added_line_count for c in chunks)}/"
                        f"-{sum(c.removed_line_count for c in chunks)} lines)"
                    )
                else:
                    logger.warning(f"No chunks created for {file_path}")
                
            except Exception as e:
                logger.error(f"Failed to process {file_path}: {e}", exc_info=True)
                # Continue processing other files
                continue
        
        # Group chunks by file for efficient processing
        file_groups = self.diff_chunker.create_file_groups(all_chunks)
        
        # Log summary
        total_added = sum(g.total_added_lines for g in file_groups)
        total_removed = sum(g.total_removed_lines for g in file_groups)
        
        logger.info(
            f"Change detection complete: "
            f"{len(file_groups)} files, "
            f"{len(all_chunks)} semantic chunks, "
            f"+{total_added}/-{total_removed} total lines"
        )
        
        return {
            "changes": parsed_changes,
            "diff_chunks": all_chunks,
            "file_groups": file_groups
        }
    
    def get_chunk_summary(self, chunks: List[DiffChunk]) -> str:
        """Generate a human-readable summary of changes."""
        if not chunks:
            return "No changes detected"
        
        summary_lines = ["=== Change Summary ==="]
        
        # Group by file
        files = {}
        for chunk in chunks:
            if chunk.file_path not in files:
                files[chunk.file_path] = []
            files[chunk.file_path].append(chunk)
        
        for file_path, file_chunks in files.items():
            summary_lines.append(f"\nFile: {file_path}")
            for chunk in file_chunks:
                summary_lines.append(f"  - {chunk.get_change_summary()}")
        
        return "\n".join(summary_lines)


# Backward compatibility: Keep the old class name as an alias
ChangeDetectorAgent = EnhancedChangeDetectorAgent