# models.py
from dataclasses import dataclass, asdict, field
from typing import Dict, List, Any, Optional, Tuple

@dataclass
class FunctionInfo:
    """Enhanced function information with semantic context"""
    name: str
    parameters: List[Dict[str, Any]]
    return_type: Optional[str]
    docstring: Optional[str]
    start_line: int
    end_line: int
    modifiers: List[str]
    decorators: List[str]
    body_text: Optional[str] = None
    
    # Enhanced semantic information
    calls_made: List[str] = field(default_factory=list)  # Functions/methods called within this function
    variables_used: List[str] = field(default_factory=list)  # Variables accessed
    variables_modified: List[str] = field(default_factory=list)  # Variables assigned/modified
    exceptions_raised: List[str] = field(default_factory=list)  # Exceptions that can be raised
    
    # Dependency information
    external_dependencies: List[str] = field(default_factory=list)  # External libraries used
    internal_dependencies: List[str] = field(default_factory=list)  # Other functions/classes in same codebase

    def to_dict(self):
        return {f.name: getattr(self, f.name) for f in self.__dataclass_fields__.values()}

@dataclass
class ClassInfo:
    """Enhanced class information with relationship mapping"""
    name: str
    base_classes: List[str]
    docstring: Optional[str]
    methods: List[FunctionInfo]
    properties: List[Dict[str, Any]]
    decorators: List[str]
    start_line: int
    end_line: int
    body_text: Optional[str] = None
    
    # Enhanced semantic information
    interfaces_implemented: List[str] = field(default_factory=list)
    abstract_methods: List[str] = field(default_factory=list)
    static_methods: List[str] = field(default_factory=list)
    class_methods: List[str] = field(default_factory=list)
    
    # Coupling metrics
    afferent_coupling: int = 0  # Classes that depend on this class
    efferent_coupling: int = 0  # Classes this class depends on

    def to_dict(self):
        return {f.name: getattr(self, f.name) for f in self.__dataclass_fields__.values()}

@dataclass
class CodeStructure:
    """High-level code structure and relationships"""

    # API information
    public_api: List[Dict[str, str]] = field(default_factory=list)  # Public functions/classes
    internal_api: List[Dict[str, str]] = field(default_factory=list)

@dataclass
class ImportInfo:
    """Data class for import information"""
    module: str
    names: List[str]
    alias: Optional[str]
    start_line: int
    end_line: int
    is_default: bool = False

@dataclass
class VariableInfo:
    """Data class for variable information"""
    name: str
    type_hint: Optional[str]
    value: Optional[str]
    is_constant: bool
    scope: str
    start_line: int
    end_line: int

@dataclass
class ParsedCode:
    """Enhanced container with rich semantic information"""
    language: str
    functions: List[FunctionInfo]
    classes: List[ClassInfo]
    imports: List[ImportInfo]
    variables: List[VariableInfo]
    exports: List[Dict[str, Any]]
    comments: List[Dict[str, Any]]
    
    # NEW: Rich semantic information
    code_structure: CodeStructure = field(default_factory=CodeStructure)
    call_graph: Dict[str, List[str]] = field(default_factory=dict)  # Function -> [functions it calls]
    dependency_graph: Dict[str, List[str]] = field(default_factory=dict)  # Module -> [modules it depends on]
    inheritance_tree: Dict[str, List[str]] = field(default_factory=dict)  # Class -> [its subclasses]
    
    # Code metrics
    lines_of_code: int = 0
        
    # Business logic extraction
    business_rules: List[Dict[str, Any]] = field(default_factory=list)  # Detected business logic
    data_flow: List[Dict[str, Any]] = field(default_factory=list)  # How data moves through the system
    
    # Documentation insights
    documentation_coverage: float = 0.0
    api_endpoints: List[Dict[str, Any]] = field(default_factory=list)  # For web frameworks
    
    def to_dict(self):
        """Convert to dictionary format"""
        return {
            "language": self.language,
            "functions": [asdict(f) for f in self.functions],
            "classes": [asdict(c) for c in self.classes],
            "imports": [asdict(i) for i in self.imports],
            "variables": [asdict(v) for v in self.variables],
            "exports": self.exports,
            "comments": self.comments
        }
