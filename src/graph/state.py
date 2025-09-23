from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Union
from pathlib import Path

# --- Rich Data Structures (Aapke parser ke output ko perfectly hold karne ke liye) ---

@dataclass
class FunctionInfo:
    """Represents the detailed structure and semantics of a single function."""
    doc_id: str  # Unique ID for surgical updates (e.g., path/to/file.py::function_name)
    file_path: str
    name: str
    parameters: List[Dict[str, Any]]
    return_type: Optional[str]
    docstring: Optional[str]
    start_line: int
    end_line: int
    decorators: List[str]
    body_text: Optional[str] = None
    # Aapke parser se aane wali semantic info
    calls_made: List[str] = field(default_factory=list)
    exceptions_raised: List[str] = field(default_factory=list)

    # --- YEH BADLAAV HAI ---
    change_type: str = "UNKNOWN"  # Can be "ADDED", "MODIFIED", "DELETED"
    
    def to_dict(self):
        """Converts the dataclass to a dictionary for prompts."""
        return {
            "name": self.name,
            "parameters": self.parameters,
            "return_type": self.return_type,
            "docstring": self.docstring
        }

@dataclass
class ClassInfo:
    """Represents the detailed structure and semantics of a single class."""
    doc_id: str # Unique ID for the class documentation
    file_path: str
    name: str
    base_classes: List[str]
    docstring: Optional[str]
    methods: List[FunctionInfo] # Nested functions (methods)
    properties: List[Dict[str, Any]]
    start_line: int
    end_line: int

     # --- YEH BADLAAV HAI ---
    change_type: str = "UNKNOWN"  # Can be "ADDED", "MODIFIED", "DELETED"

    def to_dict(self):
        """Converts the dataclass to a dictionary for prompts."""
        return {
            "name": self.name,
            "base_classes": self.base_classes,
            "docstring": self.docstring,
            "methods": [m.to_dict() for m in self.methods]
        }

# --- The Main State for LangGraph ---

@dataclass
class DocumentationState:
    """
    The final, production-grade state for our LangGraph workflow.
    It uses rich dataclasses to hold all necessary information.
    """
    # --- Input Fields ---
    source_repo_url: str
    docs_repo_url: str

    # --- Control Flow Fields ---
    is_incremental_update: bool = False
    error_message: Optional[str] = None

    # --- Data for Incremental Updates ---
    commit_hash: Optional[str] = None
    git_diff_content: Optional[str] = None
    
    # --- Processed Data Fields ---
    # Initial run ke liye: {file_path: content}
    files_to_document: Dict[Path, str] = field(default_factory=dict)
    
    # Incremental run ke liye, parser se nikli detailed info
    parsed_code_changes: List[Union[FunctionInfo, ClassInfo]] = field(default_factory=list)

    # --- Final Output ---
    # Key: doc_id (for incremental) or file_path (for initial)
    # Value: Nayi markdown documentation
    documentation_snippets: Dict[Union[str, Path], str] = field(default_factory=dict)

    # --- Utility Fields ---
    temp_source_clone_dir: Optional[Path] = None
    temp_docs_clone_dir: Optional[Path] = None