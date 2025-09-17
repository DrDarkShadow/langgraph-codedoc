# javascript_parser.py
import tree_sitter
from .models import (
    FunctionInfo, ClassInfo, ImportInfo, VariableInfo, ParsedCode
)

def get_node_text(node, code):
    """Get text content of a node"""
    return code[node.start_byte:node.end_byte] if node else ""

def extract_parameters(params_node, code):
    """Extract JavaScript function parameters"""
    params = []
    if params_node:
        for child in params_node.children:
            if child.type in ['identifier', 'rest_pattern', 'object_pattern', 'array_pattern']:
                param_info = {
                    'name': get_node_text(child, code),
                    'type': None,
                    'default': None
                }
                params.append(param_info)
            elif child.type == 'assignment_pattern':
                param_info = {'name': '', 'type': None, 'default': None}
                for subchild in child.children:
                    if subchild.type == 'identifier':
                        param_info['name'] = get_node_text(subchild, code)
                    elif subchild.type != '=':
                        param_info['default'] = get_node_text(subchild, code)
                if param_info['name']:
                    params.append(param_info)
    return params

def extract_function_calls(node, code):
    """Extract all function and method calls from a node."""
    calls = []
    
    def get_call_name(call_node):
        """Construct the full name of a called function/method."""
        callee_node = call_node.child_by_field_name('function')
        if callee_node:
            return get_node_text(callee_node, code)
        return ""

    def find_calls(n):
        if n.type == 'call_expression':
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
                if parent.type in ['call_expression', 'member_expression', 'property_identifier']:
                    return
            
            if var_name in ['this', 'super', 'true', 'false', 'null', 'undefined', 'return', 'yield', 'await']:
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

        elif n.type == 'update_expression':
             if n.children:
                find_variables(n.children[0], is_assignment_target=True)
                find_variables(n.children[0], is_assignment_target=False)
             return

        for child in n.children:
            find_variables(child, is_assignment_target)

    find_variables(node)
    return list(used - modified), list(modified)

def parse_javascript(tree: tree_sitter.Tree, code: str) -> ParsedCode:
    """Parse JavaScript code and extract structured data"""
    root_node = tree.root_node
    
    functions = []
    classes = []
    imports = []
    variables = []
    exports = []
    comments = []

    def traverse(node, parent_class=None):
        """Traverse the JavaScript syntax tree"""
        nonlocal functions, classes, imports, variables, exports, comments
        
        # Function Declarations, Arrow Functions, Function Expressions
        if node.type in ['function_declaration', 'arrow_function', 'function']:
            func_info = FunctionInfo(
                name='<anonymous>',
                parameters=[],
                return_type=None,
                docstring=None,
                modifiers=[],
                decorators=[],
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
            )

            # Determine name
            if node.type == 'function_declaration':
                func_info.name = get_node_text(node.child_by_field_name('name'), code)
            elif node.parent.type == 'variable_declarator':
                func_info.name = get_node_text(node.parent.child_by_field_name('name'), code)

            # Extract modifiers like async
            if node.parent.type == 'function_declaration' and node.parent.children[0].type == 'async':
                func_info.modifiers.append('async')
            
            # Parameters and Body
            for child in node.children:
                if child.type == 'formal_parameters':
                    func_info.parameters = extract_parameters(child, code)
                elif child.type == 'statement_block':
                    func_info.body_text = get_node_text(child, code)
                    func_info.calls_made = extract_function_calls(child, code)
                    func_info.variables_used, func_info.variables_modified = extract_variable_usage(child, code)

            if parent_class:
                parent_class.methods.append(func_info)
            else:
                functions.append(func_info)

        # Class Declarations
        elif node.type == 'class_declaration':
            class_info = ClassInfo(
                name=get_node_text(node.child_by_field_name('name'), code),
                base_classes=[],
                docstring=None,
                methods=[],
                properties=[],
                decorators=[],
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1
            )
            
            heritage = node.child_by_field_name('heritage')
            if heritage:
                class_info.base_classes.append(get_node_text(heritage, code))

            body = node.child_by_field_name('body')
            if body:
                class_info.body_text = get_node_text(body, code)
                for child in body.children:
                    if child.type == 'method_definition':
                        method_name = get_node_text(child.child_by_field_name('name'), code)
                        method_body = child.child_by_field_name('body')
                        
                        method_info = FunctionInfo(
                            name=method_name,
                            parameters=extract_parameters(child.child_by_field_name('parameters'), code),
                            return_type=None,
                            docstring=None,
                            modifiers=[mod.text for mod in child.children if mod.type in ['static', 'get', 'set']],
                            decorators=[],
                            start_line=child.start_point[0] + 1,
                            end_line=child.end_point[0] + 1,
                            body_text=get_node_text(method_body, code),
                            calls_made=extract_function_calls(method_body, code),
                            variables_used=extract_variable_usage(method_body, code)[0],
                            variables_modified=extract_variable_usage(method_body, code)[1]
                        )
                        class_info.methods.append(method_info)
                    elif child.type == 'field_definition':
                        class_info.properties.append({
                            'name': get_node_text(child.child_by_field_name('name'), code),
                            'value': get_node_text(child.child_by_field_name('value'), code),
                            'start_line': child.start_point[0] + 1
                        })

            classes.append(class_info)
            return

        # Imports
        elif node.type == 'import_statement':
            import_info = ImportInfo(
                module=get_node_text(node.child_by_field_name('source'), code).strip('"\''),
                names=[],
                alias=None,
                is_default=False,
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1
            )
            
            clause = node.child_by_field_name('clause')
            if clause:
                for child in clause.children:
                    if child.type == 'identifier': # Default import
                        import_info.names.append(get_node_text(child, code))
                        import_info.is_default = True
                    elif child.type == 'named_imports':
                        for spec in child.children:
                            if spec.type == 'import_specifier':
                                import_info.names.append(get_node_text(spec.child_by_field_name('name'), code))
                    elif child.type == 'namespace_import':
                        import_info.alias = get_node_text(child.children[1], code) # after '*'
                        import_info.names = ['*']

            imports.append(import_info)

        # Variable Declarations
        elif node.type == 'variable_declaration' and not parent_class:
            is_const = node.children[0].type == 'const'
            for decl in node.children:
                if decl.type == 'variable_declarator':
                    var_info = VariableInfo(
                        name=get_node_text(decl.child_by_field_name('name'), code),
                        type_hint=None,
                        value=get_node_text(decl.child_by_field_name('value'), code),
                        is_constant=is_const,
                        scope='global',
                        start_line=decl.start_point[0] + 1,
                        end_line=decl.end_point[0] + 1
                    )
                    variables.append(var_info)

        # Exports
        elif node.type == 'export_statement':
            export_info = {
                'type': 'named',
                'names': [],
                'source': get_node_text(node.child_by_field_name('source'), code),
                'start_line': node.start_point[0] + 1,
                'end_line': node.end_point[0] + 1
            }
            
            if node.child_by_field_name('declaration'):
                export_info['type'] = 'declaration'
                traverse(node.child_by_field_name('declaration'), parent_class)
            
            exports.append(export_info)

        # Comments
        elif node.type == 'comment':
            comments.append({
                'text': get_node_text(node, code),
                'start_line': node.start_point[0] + 1,
                'end_line': node.end_point[0] + 1,
                'type': 'line' if get_node_text(node, code).startswith('//') else 'block'
            })
        
        # Recursive Traversal
        if node.type not in ['class_declaration']:
            for child in node.children:
                traverse(child, parent_class)
    
    traverse(root_node)
    
    return ParsedCode(
        language='javascript',
        functions=functions,
        classes=classes,
        imports=imports,
        variables=variables,
        exports=exports,
        comments=comments
    )
