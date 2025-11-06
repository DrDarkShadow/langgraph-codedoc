# css_parser.py
import tree_sitter
from .models import ParsedCode

def get_node_text(node, code):
    """Get text content of a node"""
    return code[node.start_byte:node.end_byte] if node else ""

def parse_css(tree: tree_sitter.Tree, code: str) -> ParsedCode:
    """Basic CSS parser"""
    root_node = tree.root_node
    
    comments = []
    imports = []
    
    for node in root_node.children:
        if node.type == 'comment':
            comments.append({
                'text': get_node_text(node, code),
                'start_line': node.start_point[0] + 1,
                'end_line': node.end_point[0] + 1,
                'type': 'line'
            })
        elif node.type == 'import_statement':
            import_path_node = node.child_by_field_name('path')
            if import_path_node:
                imports.append({
                    'module': get_node_text(import_path_node, code),
                    'start_line': node.start_point[0] + 1,
                    'end_line': node.end_point[0] + 1,
                })

    return ParsedCode(
        language='css',
        functions=[],
        classes=[],
        imports=imports,
        variables=[],
        exports=[],
        comments=comments
    )
