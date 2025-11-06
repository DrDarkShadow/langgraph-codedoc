# html_parser.py
import tree_sitter
from .models import ParsedCode

def get_node_text(node, code):
    """Get text content of a node"""
    return code[node.start_byte:node.end_byte] if node else ""

def parse_html(tree: tree_sitter.Tree, code: str) -> ParsedCode:
    """Basic HTML parser"""
    root_node = tree.root_node
    
    comments = []
    
    def find_nodes(node):
        if node.type == 'comment':
            comments.append({
                'text': get_node_text(node, code),
                'start_line': node.start_point[0] + 1,
                'end_line': node.end_point[0] + 1,
                'type': 'comment'
            })
        
        for child in node.children:
            find_nodes(child)

    find_nodes(root_node)

    return ParsedCode(
        language='html',
        functions=[],
        classes=[],
        imports=[],
        variables=[],
        exports=[],
        comments=comments
    )
