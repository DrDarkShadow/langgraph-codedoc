# c_parser.py
import tree_sitter
from .models import (
    FunctionInfo, ImportInfo, ParsedCode
)

def get_node_text(node, code):
    """Get text content of a node"""
    return code[node.start_byte:node.end_byte] if node else ""

def parse_c(tree: tree_sitter.Tree, code: str) -> ParsedCode:
    """Basic C parser"""
    root_node = tree.root_node
    
    functions = []
    imports = []
    comments = []

    def traverse(node):
        nonlocal functions, imports, comments

        if node.type == 'function_definition':
            declarator_node = node.child_by_field_name('declarator')
            func_info = FunctionInfo(
                name=get_node_text(declarator_node.child_by_field_name('declarator'), code),
                parameters=[], # Parameter extraction can be added here
                return_type=get_node_text(node.child_by_field_name('type'), code),
                docstring=None,
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
                modifiers=[],
                decorators=[]
            )
            functions.append(func_info)

        elif node.type == 'preproc_include':
            path_node = node.child_by_field_name('path')
            imports.append(ImportInfo(
                module=get_node_text(path_node, code),
                names=[],
                alias=None,
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
                is_default=False
            ))

        elif node.type == 'comment':
            comments.append({
                'text': get_node_text(node, code),
                'start_line': node.start_point[0] + 1,
                'end_line': node.end_point[0] + 1,
                'type': 'line'
            })

        for child in node.children:
            traverse(child)

    traverse(root_node)

    return ParsedCode(
        language='c',
        functions=functions,
        classes=[],
        imports=imports,
        variables=[],
        exports=[],
        comments=comments
    )
