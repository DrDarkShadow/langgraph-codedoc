# cpp_parser.py
import tree_sitter
from .models import (
    FunctionInfo, ClassInfo, ImportInfo, ParsedCode
)

def get_node_text(node, code):
    """Get text content of a node"""
    return code[node.start_byte:node.end_byte] if node else ""

def parse_cpp(tree: tree_sitter.Tree, code: str) -> ParsedCode:
    """Basic C++ parser"""
    root_node = tree.root_node
    
    functions = []
    classes = []
    imports = []
    comments = []

    def traverse(node, parent_class=None):
        nonlocal functions, classes, imports, comments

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
            if parent_class:
                parent_class.methods.append(func_info)
            else:
                functions.append(func_info)

        elif node.type == 'class_specifier':
            class_info = ClassInfo(
                name=get_node_text(node.child_by_field_name('name'), code),
                base_classes=[], # Superclass extraction can be added here
                docstring=None,
                methods=[],
                properties=[],
                decorators=[],
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1
            )
            
            body_node = node.child_by_field_name('body')
            if body_node:
                for child in body_node.children:
                    traverse(child, class_info)
            
            classes.append(class_info)
            return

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
            traverse(child, parent_class)

    traverse(root_node)

    return ParsedCode(
        language='cpp',
        functions=functions,
        classes=classes,
        imports=imports,
        variables=[],
        exports=[],
        comments=comments
    )
