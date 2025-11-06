# parser_agent.py
import os
import json
import re
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict, field
import tree_sitter
from .language_parsers.models import (
    FunctionInfo, ClassInfo, CodeStructure, ImportInfo, VariableInfo, ParsedCode
)


class CodeParserAgent:
    """Main parser agent using tree-sitter (Singleton)"""
    
    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super(CodeParserAgent, cls).__new__(cls)
        return cls._instance

    def __init__(self, grammars_dir: Optional[str] = None, queries_dir: Optional[str] = None):
        """Initialize the parser with grammar and query directories"""
        if hasattr(self, '_initialized') and self._initialized:
            return
            
        base_dir = Path(__file__).parent
        self.grammars_dir = Path(grammars_dir) if grammars_dir else base_dir / "grammars"
        self.queries_dir = Path(queries_dir) if queries_dir else base_dir / "queries"
        
        self.parsers = {}
        self.languages = {}
        self.queries = {}
        
        self._load_all()
        self._initialized = True

    def _load_all(self):
        """Load all language grammars and queries."""
        print("Loading Tree-sitter grammars and queries...")
        dll_extension = ".dll" if os.name == 'nt' else ".so"
        
        for grammar_file in self.grammars_dir.glob(f"*{dll_extension}"):
            lang_name = grammar_file.stem
            try:
                language = tree_sitter.Language(str(grammar_file), lang_name)
                parser = tree_sitter.Parser()
                parser.set_language(language)
                
                self.languages[lang_name] = language
                self.parsers[lang_name] = parser
            except Exception as e:
                print(f"  - Failed to load {lang_name} grammar: {e}")

        for query_file in self.queries_dir.glob("*.scm"):
            lang_name = query_file.stem
            try:
                with open(query_file, 'r', encoding='utf-8') as f:
                    query_text = f.read()
                    if lang_name in self.languages:
                        self.queries[lang_name] = self.languages[lang_name].query(query_text)
            except Exception as e:
                print(f"  - Failed to load queries for {lang_name}: {e}")
        
        print("All queries and grammars are loaded.")
    
    def _find_child_node_by_type(self, node: tree_sitter.Node, type_name: str) -> Optional[tree_sitter.Node]:
        """Finds a direct child node with a specific type."""
        for child in node.children:
            if child.type == type_name:
                return child
        return None
    
    def detect_language(self, code: str, filename: Optional[str] = None) -> Optional[str]:
        """Detect programming language from filename extension by matching with loaded grammars."""
        if not filename:
            return None

        ext = Path(filename).suffix.lower()
        
        # Mapping from file extensions to language names
        ext_map = {
            '.py': 'python',
            '.js': 'javascript',
            '.mjs': 'javascript',
            '.jsx': 'javascript',
            '.ts': 'typescript',
            '.tsx': 'typescript',
            '.java': 'java',
            '.c': 'c',
            '.h': 'c',
            '.cpp': 'cpp',
            '.hpp': 'cpp',
            '.cs': 'c_sharp',
            '.go': 'go',
            '.rs': 'rust',
            '.rb': 'ruby',
            '.sql': 'sql',
            '.html': 'html',
            '.htm': 'html',
            '.css': 'css',
        }
        
        # Attempt to find a direct match from the extension map
        lang_name = ext_map.get(ext)
        if lang_name and lang_name in self.languages:
            return lang_name
        
        # Fallback: iterate through all loaded languages and check if the extension matches the language name
        ext_without_dot = ext[1:]
        if ext_without_dot in self.languages:
            return ext_without_dot

        return None
    
    def _extract_data_from_captures(self, captures: List[Tuple[tree_sitter.Node, str]], code: str, query: tree_sitter.Query, language: str) -> ParsedCode:
        """Helper to extract structured data from tree-sitter query captures based on language."""
        functions = []
        classes = []
        imports = []
        
        node_to_class = {}

        # First pass for classes and imports
        for node, name in captures:
            if name in ["class.definition", "interface.definition"]:
                name_node = self._find_child_node_by_type(node, "identifier") or self._find_child_node_by_type(node, "type_identifier")
                if name_node:
                    class_info = ClassInfo(
                        name=name_node.text.decode() if name_node.text else "", base_classes=[], docstring=None, methods=[], properties=[], decorators=[],
                        start_line=node.start_point[0] + 1, end_line=node.end_point[0] + 1
                    )
                    classes.append(class_info)
                    for child in node.children:
                        node_to_class[child.id] = class_info
            
            elif name in ["import.statement", "include.directive", "import.declaration"]:
                module_node = self._find_child_node_by_type(node, "dotted_name") or \
                              self._find_child_node_by_type(node, "string_literal") or \
                              node.child_by_field_name("path")
                if module_node:
                    imports.append(ImportInfo(
                        module=module_node.text.decode().strip('"\'<>') if module_node.text else "", names=[], alias=None,
                        start_line=node.start_point[0] + 1, end_line=node.end_point[0] + 1, is_default=False
                    ))

        # Second pass for functions and methods
        for node, name in captures:
            if name in ["function.definition", "method.definition"]:
                # Language-specific extraction logic
                if language == 'c':
                    type_node = node.child_by_field_name("type")
                    declarator_node = node.child_by_field_name("declarator")
                    if not declarator_node: continue
                    name_node = declarator_node.child_by_field_name("declarator")
                    parameters_node = declarator_node.child_by_field_name("parameters")
                    return_type = type_node.text.decode() if type_node and type_node.text else None
                    
                    params = []
                    if parameters_node:
                        for param in parameters_node.children:
                            if param.type == "parameter_declaration":
                                param_type_node = param.child_by_field_name("type")
                                param_name_node = param.child_by_field_name("declarator")
                                if param_type_node and param_name_node:
                                    params.append({"name": param_name_node.text.decode() if param_name_node.text else "", "type": param_type_node.text.decode() if param_type_node.text else ""})

                elif language == 'java':
                    name_node = self._find_child_node_by_type(node, "identifier")
                    parameters_node = self._find_child_node_by_type(node, "formal_parameters")
                    return_type_node = self._find_child_node_by_type(node, "type_identifier") or self._find_child_node_by_type(node, "void_type")
                    return_type = return_type_node.text.decode() if return_type_node and return_type_node.text else None
                    
                    params = []
                    if parameters_node:
                        for param in parameters_node.children:
                            if param.type == "formal_parameter":
                                param_type_node = self._find_child_node_by_type(param, "type_identifier")
                                param_name_node = self._find_child_node_by_type(param, "identifier")
                                if param_name_node:
                                    params.append({
                                        "name": param_name_node.text.decode() if param_name_node.text else "",
                                        "type": param_type_node.text.decode() if param_type_node and param_type_node.text else None
                                    })
                else: # Generic logic for Python, JS
                    name_node = self._find_child_node_by_type(node, "identifier")
                    parameters_node = self._find_child_node_by_type(node, "parameters")
                    return_type_node = self._find_child_node_by_type(node, "type")
                    return_type = return_type_node.text.decode() if return_type_node and return_type_node.text else None
                    
                    params = []
                    if parameters_node:
                        for param in parameters_node.children:
                            if param.type == "identifier":
                                params.append({"name": param.text.decode() if param.text else "", "type": None})


                if not name_node: continue
                
                func_info = FunctionInfo(
                    name=name_node.text.decode() if name_node.text else "", parameters=params, return_type=return_type, docstring=None,
                    start_line=node.start_point[0] + 1, end_line=node.end_point[0] + 1,
                    modifiers=[], decorators=[]
                )

                parent_class = node_to_class.get(node.parent.id) if node.parent else None
                if parent_class:
                    parent_class.methods.append(func_info)
                else:
                    functions.append(func_info)

        return ParsedCode(language="", functions=functions, classes=classes, imports=imports, variables=[], exports=[], comments=[])

    def parse(self, code: str, language: Optional[str] = None, filename: Optional[str] = None) -> ParsedCode:
        """Parse code and extract structured information"""
        if not language:
            language = self.detect_language(code, filename)
        
        if not language or language not in self.parsers:
            raise ValueError(f"Unsupported or undetected language: {language}")
        
        parser = self.parsers[language]
        tree = parser.parse(bytes(code, "utf8"))
        
        query = self.queries.get(language)
        if not query:
            return ParsedCode(language=language, functions=[], classes=[], imports=[], variables=[], exports=[], comments=[])

        captures = query.captures(tree.root_node)
        parsed_data = self._extract_data_from_captures(captures, code, query, language)
        parsed_data.language = language
        
        return parsed_data
    
    
    def parse_file(self, filepath: str) -> ParsedCode:
        """Parse a code file and return structured data"""
        path_obj = Path(filepath)
        
        if not path_obj.exists():
            raise FileNotFoundError(f"File not found: {path_obj}")
        
        with open(path_obj, 'r', encoding='utf-8') as f:
            code = f.read()
        
        return self.parse(code, filename=str(path_obj))
    
    def parse_directory(self, directory: str) -> Dict[str, ParsedCode]:
        """Parse all supported code files in a directory."""
        dir_obj = Path(directory)
        
        if not dir_obj.exists():
            raise FileNotFoundError(f"Directory not found: {dir_obj}")
        
        results = {}
        
        for filepath in dir_obj.rglob('*'):
            if filepath.is_file():
                # Attempt to parse any file, language detection will determine if it's supported
                try:
                    # We need to read the file to detect language if it's not based on extension
                    with open(filepath, 'r', encoding='utf-8') as f:
                        code = f.read()
                    
                    language = self.detect_language(code, str(filepath))
                    if language:
                        parsed = self.parse(code, language=language, filename=str(filepath))
                        results[str(filepath)] = parsed
                        print(f"Successfully parsed: {filepath}")
                except Exception as e:
                    # This will catch parsing errors, unsupported file types, etc.
                    # print(f"Skipping {filepath}: {e}")
                    pass
        
        return results
    
    def to_json(self, parsed_code: ParsedCode, indent: int = 2) -> str:
        """Convert parsed code to JSON string"""
        return json.dumps(parsed_code.to_dict(), indent=indent)
    
    def extract_summary(self, parsed_code: ParsedCode) -> Dict[str, Any]:
        """Extract a summary of the parsed code"""
        
        all_functions = []
        # Add top-level functions
        all_functions.extend([
            {
                "name": f.name,
                "parameters_count": len(f.parameters),
                "has_docstring": f.docstring is not None,
                "lines": f.end_line - f.start_line + 1
            }
            for f in parsed_code.functions
        ])
        
        # Add methods from classes
        total_methods = 0
        for c in parsed_code.classes:
            total_methods += len(c.methods)
            all_functions.extend([
                {
                    "name": m.name,
                    "parameters_count": len(m.parameters),
                    "has_docstring": m.docstring is not None,
                    "lines": m.end_line - m.start_line + 1
                }
                for m in c.methods
            ])

        summary = {
            "language": parsed_code.language,
            "statistics": {
                "total_functions": len(parsed_code.functions) + total_methods,
                "total_classes": len(parsed_code.classes),
                "total_methods": total_methods,
                "total_imports": len(parsed_code.imports),
                "total_variables": len(parsed_code.variables),
                "total_comments": len(parsed_code.comments)
            },
            "functions": all_functions,
            "classes": [
                {
                    "name": c.name,
                    "methods_count": len(c.methods),
                    "properties_count": len(c.properties),
                    "base_classes": c.base_classes,
                    "has_docstring": c.docstring is not None,
                    "lines": c.end_line - c.start_line + 1
                }
                for c in parsed_code.classes
            ],
            "imports": [
                {
                    "module": i.module,
                    "names": i.names,
                    "is_default": i.is_default
                }
                for i in parsed_code.imports
            ]
        }
        
        return summary
    
    def find_function(self, parsed_code: ParsedCode, function_name: str) -> Optional[FunctionInfo]:
        """Find a specific function by name"""
        # Check top-level functions
        for func in parsed_code.functions:
            if func.name == function_name:
                return func
        
        # Check class methods
        for cls in parsed_code.classes:
            for method in cls.methods:
                if method.name == function_name:
                    return method
        
        return None
    
    def find_class(self, parsed_code: ParsedCode, class_name: str) -> Optional[ClassInfo]:
        """Find a specific class by name"""
        for cls in parsed_code.classes:
            if cls.name == class_name:
                return cls
        
        return None
    
    def get_dependencies(self, parsed_code: ParsedCode) -> List[str]:
        """Extract all external dependencies from imports"""
        dependencies = []
        
        for imp in parsed_code.imports:
            if imp.module:
                # Extract package name (first part of module path)
                package_name = imp.module.split('/')[0].split('.')[0]
                if package_name and not imp.module.startswith('.'):
                    if package_name not in dependencies:
                        dependencies.append(package_name)
        
        return dependencies


class EnhancedCodeParserAgent(CodeParserAgent):
    """Enhanced parser with semantic analysis"""
    
    def _analyze_function_semantics(self, node, code: str, func_info: FunctionInfo):
        """Analyze semantic information about a function"""
        
        # Extract function calls
        func_info.calls_made = self._extract_function_calls(node, code)
        
        # Extract variable usage
        func_info.variables_used, func_info.variables_modified = self._extract_variable_usage(node, code)
        
    def _extract_function_calls(self, node, code: str) -> List[str]:
        """Extract all function calls made within a function"""
        calls = []
        
        def traverse_for_calls(n):
            if n.type == 'call':
                func_name = self._get_function_name_from_call(n, code)
                if func_name and func_name not in calls:
                    calls.append(func_name)
            
            for child in n.children:
                traverse_for_calls(child)
        
        traverse_for_calls(node)
        return calls

    def _get_function_name_from_call(self, n, code: str) -> str:
        """Placeholder for getting function name from a call node"""
        # A real implementation would inspect the node's children
        # to construct the full function name (e.g., `object.method`)
        func_node = n.child_by_field_name('function')
        if func_node:
            return code[func_node.start_byte:func_node.end_byte]
        return ""
    
    def _extract_variable_usage(self, node, code: str) -> Tuple[List[str], List[str]]:
        """Extract variables used and modified"""
        used = []
        modified = []
        
        def traverse_for_variables(n):
            if n.type == 'identifier':
                var_name = code[n.start_byte:n.end_byte]
                if n.parent and n.parent.type == 'assignment':
                    # Check if this identifier is on left side of assignment
                    if n == n.parent.children[0]:
                        if var_name not in modified:
                            modified.append(var_name)
                    else:
                        if var_name not in used:
                            used.append(var_name)
                else:
                    if var_name not in used:
                        used.append(var_name)
            
            for child in n.children:
                traverse_for_variables(child)
        
        traverse_for_variables(node)
        return used, modified
    
    def _build_call_graph(self, parsed_code: ParsedCode) -> Dict[str, List[str]]:
        """Build a call graph showing function dependencies"""
        call_graph = {}
        
        # Process top-level functions
        for func in parsed_code.functions:
            call_graph[func.name] = func.calls_made
        
        # Process class methods
        for cls in parsed_code.classes:
            for method in cls.methods:
                full_name = f"{cls.name}.{method.name}"
                call_graph[full_name] = method.calls_made
        
        return call_graph
    
    def _analyze_business_logic(self, parsed_code: ParsedCode) -> List[Dict[str, Any]]:
        """Extract business logic patterns and rules"""
        business_rules = []
        
        # Look for validation patterns
        for func in parsed_code.functions:
            if any(keyword in func.name.lower() for keyword in ['validate', 'check', 'verify']):
                business_rules.append({
                    'type': 'validation',
                    'name': func.name,
                    'description': func.docstring or f"Validation logic in {func.name}",
                    'parameters': [p['name'] for p in func.parameters]
                })
        
        # Look for calculation patterns
        for func in parsed_code.functions:
            if any(keyword in func.name.lower() for keyword in ['calculate', 'compute', 'process']):
                business_rules.append({
                    'type': 'calculation',
                    'name': func.name,
                    'description': func.docstring or f"Calculation logic in {func.name}",
                    'parameters': [p['name'] for p in func.parameters]
                })
        
        return business_rules
    
    
    def generate_semantic_summary(self, parsed_code: ParsedCode) -> Dict[str, Any]:
        """Generate a comprehensive semantic summary for LLM consumption"""
        return {
            "code_overview": {
                "language": parsed_code.language,
                "documentation_coverage": parsed_code.documentation_coverage
            },
            "functional_structure": {
                "entry_points": [f.name for f in parsed_code.functions if f.name in ['main', '__init__', 'init']],
                "public_api": [f.name for f in parsed_code.functions if not f.name.startswith('_')],
                "utility_functions": [f.name for f in parsed_code.functions if len(f.calls_made) == 0]
            },
            "data_structures": {
                "domain_models": [c.name for c in parsed_code.classes if len(c.methods) > 0],
                "inheritance_hierarchy": parsed_code.inheritance_tree
            },
            "dependencies": {
                "external_libraries": list(set([imp.module for imp in parsed_code.imports if not imp.module.startswith('.')])),
                "internal_modules": parsed_code.dependency_graph,
                "cross_references": parsed_code.call_graph
            },
            "business_context": {
                "business_rules": parsed_code.business_rules,
                "validation_logic": [rule for rule in parsed_code.business_rules if rule['type'] == 'validation'],
                "calculation_logic": [rule for rule in parsed_code.business_rules if rule['type'] == 'calculation'],
                "data_transformations": parsed_code.data_flow
            },
            "quality_insights": {
                "coupling_concerns": [c.name for c in parsed_code.classes if c.efferent_coupling > 5],            }
        }
