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
from .language_parsers import python_parser
from .language_parsers import java_parser
from .language_parsers import javascript_parser


class CodeParserAgent:
    """Main parser agent using tree-sitter"""
    
    def __init__(self, grammars_dir: Optional[str] = None, queries_dir: Optional[str] = None):
        """Initialize the parser with grammar and query directories"""
        base_dir = Path(__file__).parent
        self.grammars_dir = Path(grammars_dir) if grammars_dir else base_dir / "grammars"
        self.queries_dir = Path(queries_dir) if queries_dir else base_dir / "queries"
        
        self.parsers = {}
        self.languages = {}
        self.queries = {}
        
        self._load_languages()
        self._load_queries()
    
    def _load_languages(self):
        """Load language grammars from DLL files"""
        dll_extension = ".dll" if os.name == 'nt' else ".so"
        
        for grammar_file in self.grammars_dir.glob(f"*{dll_extension}"):
            lang_name = grammar_file.stem
            try:
                # Load the language library
                language = tree_sitter.Language(str(grammar_file), lang_name)
                parser = tree_sitter.Parser()
                parser.set_language(language)
                
                self.languages[lang_name] = language
                self.parsers[lang_name] = parser
                print(f"Loaded {lang_name} grammar")
            except Exception as e:
                print(f"Failed to load {lang_name}: {e}")
    
    def _load_queries(self):
        """Load tree-sitter queries from SCM files"""
        for query_file in self.queries_dir.glob("*.scm"):
            lang_name = query_file.stem
            try:
                with open(query_file, 'r', encoding='utf-8') as f:
                    query_text = f.read()
                    if lang_name in self.languages:
                        self.queries[lang_name] = self.languages[lang_name].query(query_text)
                        print(f"Loaded queries for {lang_name}")
            except Exception as e:
                print(f"Failed to load queries for {lang_name}: {e}")
    
    def _find_child_node_by_type(self, node: tree_sitter.Node, type_name: str) -> Optional[tree_sitter.Node]:
        """Finds a direct child node with a specific type."""
        for child in node.children:
            if child.type == type_name:
                return child
        return None
    
    def detect_language(self, code: str, filename: Optional[str] = None) -> Optional[str]:
        """Detect programming language from code or filename"""
        if filename:
            ext = Path(filename).suffix.lower()
            ext_map = {
                '.py': 'python',
                '.js': 'javascript',
                '.mjs': 'javascript',
                '.jsx': 'javascript',
                '.ts': 'javascript',  # TypeScript can use JS parser
                '.tsx': 'javascript',
                '.java': 'java',
            }
            if ext in ext_map:
                return ext_map[ext]
        
        # Simple heuristics for language detection
        if 'def ' in code or 'import ' in code or 'from ' in code:
            return 'python'
        elif 'function ' in code or 'const ' in code or 'let ' in code or 'var ' in code:
            return 'javascript'
        elif 'public class' in code or 'import java.' in code:
            return 'java'
        
        return None
    
    def parse(self, code: str, language: Optional[str] = None, filename: Optional[str] = None) -> ParsedCode:
        """Parse code and extract structured information"""
        # Detect language if not provided
        if not language:
            language = self.detect_language(code, filename)
        
        if not language or language not in self.parsers:
            raise ValueError(f"Unsupported or undetected language: {language}")
        
        # Parse the code
        parser = self.parsers[language]
        tree = parser.parse(bytes(code, "utf8"))
        
        # Extract structured data based on language
        if language == 'python':
            return python_parser.parse_python(tree, code)
        elif language == 'javascript':
            return javascript_parser.parse_javascript(tree, code)
        elif language == 'java':
            return java_parser.parse_java(tree, code)
        else:
            raise ValueError(f"Parser not implemented for {language}")
    
    
    def parse_file(self, filepath: str) -> ParsedCode:
        """Parse a code file and return structured data"""
        path_obj = Path(filepath)
        
        if not path_obj.exists():
            raise FileNotFoundError(f"File not found: {path_obj}")
        
        with open(path_obj, 'r', encoding='utf-8') as f:
            code = f.read()
        
        return self.parse(code, filename=str(path_obj))
    
    def parse_directory(self, directory: str, extensions: Optional[List[str]] = None) -> Dict[str, ParsedCode]:
        """Parse all code files in a directory"""
        dir_obj = Path(directory)
        
        if not dir_obj.exists():
            raise FileNotFoundError(f"Directory not found: {dir_obj}")
        
        if extensions is None:
            extensions = ['.py', '.js', '.mjs', '.jsx', '.java']
        
        results = {}
        
        for filepath in dir_obj.rglob('*'):
            if filepath.is_file() and filepath.suffix in extensions:
                try:
                    parsed = self.parse_file(str(filepath))
                    results[str(filepath)] = parsed
                    print(f"Successfully parsed: {filepath}")
                except Exception as e:
                    print(f"Failed to parse {filepath}: {e}")
        
        return results
    
    def to_json(self, parsed_code: ParsedCode, indent: int = 2) -> str:
        """Convert parsed code to JSON string"""
        return json.dumps(parsed_code.to_dict(), indent=indent)
    
    def extract_summary(self, parsed_code: ParsedCode) -> Dict[str, Any]:
        """Extract a summary of the parsed code"""
        summary = {
            "language": parsed_code.language,
            "statistics": {
                "total_functions": len(parsed_code.functions),
                "total_classes": len(parsed_code.classes),
                "total_methods": sum(len(cls.methods) for cls in parsed_code.classes),
                "total_imports": len(parsed_code.imports),
                "total_variables": len(parsed_code.variables),
                "total_comments": len(parsed_code.comments)
            },
            "functions": [
                {
                    "name": f.name,
                    "parameters_count": len(f.parameters),
                    "has_docstring": f.docstring is not None,
                    "lines": f.end_line - f.start_line + 1
                }
                for f in parsed_code.functions
            ],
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
