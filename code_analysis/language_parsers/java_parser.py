# java_parser.py
import tree_sitter
from .models import (
    FunctionInfo, ClassInfo, ImportInfo, VariableInfo, ParsedCode
)

def get_node_text(node, code):
    """Get text content of a node"""
    return code[node.start_byte:node.end_byte] if node else ""

def extract_parameters(params_node, code):
    """Extract Java method parameters"""
    params = []
    if params_node and params_node.type == 'formal_parameters':
        for child in params_node.children:
            if child.type == 'formal_parameter':
                param_info = {'name': '', 'type': None, 'default': None}
                
                for param_child in child.children:
                    if param_child.type in ['type_identifier', 'generic_type', 'array_type', 'integral_type', 'boolean_type']:
                        param_info['type'] = get_node_text(param_child, code)
                    elif param_child.type == 'identifier':
                        param_info['name'] = get_node_text(param_child, code)
                
                if param_info['name']:
                    params.append(param_info)
    return params

def extract_function_calls(node, code):
    """Extract all method calls from a node."""
    calls = []
    
    def get_call_name(call_node):
        """Construct the full name of a called method."""
        # For simple calls: identifier(...)
        name_node = call_node.child_by_field_name('name')
        if name_node:
            return get_node_text(name_node, code)
        
        # For chained calls: object.method(...)
        object_node = call_node.child_by_field_name('object')
        if object_node:
            object_text = get_node_text(object_node, code)
            return f"{object_text}.{get_node_text(name_node, code)}" if name_node else object_text

        return ""

    def find_calls(n):
        if n.type == 'method_invocation':
            full_call_name = get_call_name(n)
            if full_call_name and full_call_name not in calls:
                calls.append(full_call_name)
        
        for child in n.children:
            find_calls(child)
    
    find_calls(node)
    return calls

def extract_variable_usage(node, code):
    """Extract variables used and modified."""
    used = set()
    modified = set()
    
    def find_variables(n, is_assignment_target=False):
        if n.type == 'identifier':
            var_name = get_node_text(n, code)
            parent = n.parent
            
            if parent:
                if parent.type in ['method_invocation', 'field_access', 'type_identifier']:
                    return
            
            if var_name in ['this', 'super', 'true', 'false', 'null', 'return']:
                return

            if is_assignment_target:
                modified.add(var_name)
            else:
                used.add(var_name)

        elif n.type == 'assignment_expression':
            if n.children:
                find_variables(n.children[0], is_assignment_target=True)
                for child in n.children[2:]: # Skip the '='
                    find_variables(child, is_assignment_target=False)
            return

        elif n.type == 'update_expression': # e.g., i++, --count
             if n.children:
                find_variables(n.children[0], is_assignment_target=True)
                find_variables(n.children[0], is_assignment_target=False)
             return

        for child in n.children:
            find_variables(child, is_assignment_target)

    find_variables(node)
    return list(used - modified), list(modified)

def extract_decorators(node, code):
    """Extract annotations (decorators) from a method or class"""
    decorators = []
    if node.children:
        modifiers_node = next((c for c in node.children if c.type == 'modifiers'), None)
        if modifiers_node:
            for child in modifiers_node.children:
                if child.type == 'marker_annotation':
                    decorator_text = get_node_text(child, code).strip('@').strip()
                    decorators.append(decorator_text)
    return decorators

def parse_java(tree: tree_sitter.Tree, code: str) -> ParsedCode:
    """Enhanced Java parser with proper semantic analysis"""
    root_node = tree.root_node
    
    functions = []
    classes = []
    imports = []
    variables = []
    comments = []

    def traverse(node, parent_class=None):
        """Enhanced traversal with semantic analysis"""
        nonlocal functions, classes, imports, variables, comments

        # Handle method declarations
        if node.type in ['method_declaration', 'constructor_declaration']:
            is_constructor = node.type == 'constructor_declaration'
            
            modifiers = []
            modifiers_node = next((c for c in node.children if c.type == 'modifiers'), None)
            if modifiers_node:
                modifiers = [get_node_text(m, code) for m in modifiers_node.children if m.type != 'marker_annotation']

            func_info = FunctionInfo(
                name='',
                parameters=[],
                return_type=None,
                docstring=None,
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
                modifiers=modifiers,
                decorators=extract_decorators(node, code)
            )
            
            # Extract details
            for child in node.children:
                if child.type == 'identifier':
                    func_info.name = get_node_text(child, code)
                elif child.type == 'formal_parameters':
                    func_info.parameters = extract_parameters(child, code)
                elif child.type in ['type_identifier', 'void_type', 'generic_type', 'array_type', 'integral_type', 'boolean_type']:
                    func_info.return_type = get_node_text(child, code)
                elif child.type in ['block', 'constructor_body']:
                    func_info.calls_made = extract_function_calls(child, code)
                    func_info.variables_used, func_info.variables_modified = extract_variable_usage(child, code)
                    
                    body_text = get_node_text(child, code)
                    if body_text.startswith('{') and body_text.endswith('}'):
                        body_text = body_text[1:-1].strip()
                    func_info.body_text = body_text

            if is_constructor:
                func_info.return_type = parent_class.name if parent_class else None
            
            if parent_class:
                parent_class.methods.append(func_info)
            else:
                functions.append(func_info)

        # Handle class definitions
        elif node.type == 'class_declaration':
            class_info = ClassInfo(
                name='',
                base_classes=[],
                docstring=None,
                methods=[],
                properties=[],
                decorators=extract_decorators(node, code),
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1
            )
            
            for child in node.children:
                if child.type == 'identifier':
                    class_info.name = get_node_text(child, code)
                elif child.type == 'superclass':
                    base_class = get_node_text(child.children[1], code) # children are 'extends' and type_identifier
                    class_info.base_classes.append(base_class)
                elif child.type == 'class_body':
                    class_info.body_text = get_node_text(child, code)
                    for class_child in child.children:
                        if class_child.type == 'field_declaration':
                            field_type = get_node_text(class_child.child_by_field_name('type'), code)
                            declarator = class_child.child_by_field_name('declarator')
                            if declarator:
                                class_info.properties.append({
                                    'name': get_node_text(declarator.child_by_field_name('name'), code),
                                    'value': get_node_text(declarator.child_by_field_name('value'), code),
                                    'type': field_type,
                                    'start_line': class_child.start_point[0] + 1
                                })
                        else:
                            traverse(class_child, class_info)
            
            classes.append(class_info)
            return

        # Handle imports
        elif node.type == 'import_declaration':
            module_name = ''
            is_wildcard = False
            for child in node.children:
                if child.type in ['identifier', 'scoped_identifier']:
                    module_name = get_node_text(child, code)
                elif child.type == '*':
                    is_wildcard = True
            
            imports.append(ImportInfo(
                module=module_name,
                names=['*'] if is_wildcard else [module_name.split('.')[-1]],
                alias=None,
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
                is_default=False
            ))

        # Handle variable assignments (module/file level)
        elif node.type == 'field_declaration' and not parent_class:
            var_type = get_node_text(node.child_by_field_name('type'), code)
            declarator = node.child_by_field_name('declarator')
            if declarator:
                var_info = VariableInfo(
                    name=get_node_text(declarator.child_by_field_name('name'), code),
                    type_hint=var_type,
                    value=get_node_text(declarator.child_by_field_name('value'), code),
                    is_constant='final' in [get_node_text(m, code) for m in node.child_by_field_name('modifiers').children],
                    scope='global',
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1
                )
                variables.append(var_info)

        # Handle comments
        elif node.type in ['line_comment', 'block_comment']:
            comments.append({
                'text': get_node_text(node, code),
                'start_line': node.start_point[0] + 1,
                'end_line': node.end_point[0] + 1,
                'type': 'line' if node.type == 'line_comment' else 'block'
            })

        # Recursively traverse children
        if node.type not in ['class_declaration']:
            for child in node.children:
                traverse(child, parent_class)

    # Start traversal
    traverse(root_node)
    
    return ParsedCode(
        language='java',
        functions=functions,
        classes=classes,
        imports=imports,
        variables=variables,
        exports=[],
        comments=comments
    )
