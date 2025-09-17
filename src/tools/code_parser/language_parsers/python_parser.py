# python_parser.py
import tree_sitter
from .models import (
    FunctionInfo, ClassInfo, ImportInfo, VariableInfo, ParsedCode
)

def get_node_text(node, code):
    """Get text content of a node"""
    return code[node.start_byte:node.end_byte] if node else ""

def extract_parameters(params_node, code):
    """Extract function parameters with proper typing"""
    params = []
    if params_node and params_node.type == 'parameters':
        for child in params_node.children:
            if child.type in ['identifier', 'typed_parameter', 'default_parameter']:
                param_info = {'name': '', 'type': None, 'default': None}
                
                if child.type == 'identifier':
                    param_name = get_node_text(child, code)
                    if param_name not in ['self', 'cls', '(', ')', ',']:
                        param_info['name'] = param_name
                
                elif child.type == 'typed_parameter':
                    for subchild in child.children:
                        if subchild.type == 'identifier':
                            param_info['name'] = get_node_text(subchild, code)
                        elif subchild.type == 'type':
                            param_info['type'] = get_node_text(subchild, code)
                
                elif child.type == 'default_parameter':
                    for subchild in child.children:
                        if subchild.type == 'identifier':
                            param_info['name'] = get_node_text(subchild, code)
                        elif subchild.type == 'type':
                            param_info['type'] = get_node_text(subchild, code)
                        elif subchild.type not in ['=', ':']:
                            param_info['default'] = get_node_text(subchild, code)
                
                if param_info['name']:
                    params.append(param_info)
    return params

def extract_function_calls(node, code):
    """Extract all function and method calls from a node."""
    calls = []
    
    def get_call_name(call_node):
        """Construct the full name of a called function/method."""
        func_name_node = call_node.child_by_field_name('function')
        if func_name_node:
            return get_node_text(func_name_node, code)
        return ""

    def find_calls(n):
        if n.type == 'call':
            full_call_name = get_call_name(n)
            if full_call_name and full_call_name not in calls:
                calls.append(full_call_name)
        
        for child in n.children:
            find_calls(child)
    
    find_calls(node)
    return calls

def extract_exceptions_raised(node, code):
    """Extract all exceptions raised from a node."""
    exceptions = []
    
    def find_exceptions(n):
        if n.type == 'raise_statement':
            # The exception is usually the first child after 'raise'
            if len(n.children) > 1:
                exc_node = n.children[1]
                # If it's a call (e.g., ValueError()), get the function name
                if exc_node.type == 'call':
                    func_node = exc_node.child_by_field_name('function')
                    if func_node:
                        exceptions.append(get_node_text(func_node, code))
                else:
                    exceptions.append(get_node_text(exc_node, code))

        for child in n.children:
            find_exceptions(child)
            
    find_exceptions(node)
    return exceptions

def extract_variable_usage(node, code):
    """Extract variables used and modified, excluding function/method names in calls."""
    used = set()
    modified = set()
    
    def find_variables(n, is_assignment_target=False):
        if n.type == 'identifier':
            var_name = get_node_text(n, code)
            parent = n.parent
            
            # Exclude identifiers that are part of a function call or attribute access
            if parent:
                if parent.type == 'call' and n == parent.child_by_field_name('function'):
                    return
                if parent.type == 'attribute' and n == parent.child_by_field_name('attribute'):
                    return
            
            if var_name in ['self', 'cls', 'True', 'False', 'None', 'return', 'yield', 'await']:
                return

            if is_assignment_target:
                modified.add(var_name)
            else:
                used.add(var_name)

        elif n.type == 'assignment':
            if n.children:
                find_variables(n.children[0], is_assignment_target=True)
                for child in n.children[2:]: # Skip the '='
                    find_variables(child, is_assignment_target=False)
            return

        elif n.type == 'augmented_assignment':
            if n.children:
                # Target is both used and modified
                find_variables(n.children[0], is_assignment_target=False)
                find_variables(n.children[0], is_assignment_target=True)
                for child in n.children[2:]: # Skip the operator
                    find_variables(child, is_assignment_target=False)
            return

        for child in n.children:
            find_variables(child, is_assignment_target)

    find_variables(node)
    return list(used - modified), list(modified)


def classify_dependencies(calls_made, defined_functions, imports):
    internal = []
    external = []

    # Create a mapping of imported names to their modules
    imported_names = {}
    for imp in imports:
        if imp.alias:
            # Handle aliased module imports, e.g., `import numpy as np`
            imported_names[imp.alias] = imp.module
        else:
            # Handle `import module` and `from module import name`
            for name in imp.names:
                imported_names[name] = imp.module

    for call in calls_made:
        # Check if the call is an internal function
        if call in defined_functions:
            internal.append(call)
            continue

        # Check if the call is from an imported module
        # e.g., `np.array()` -> `np` is in `imported_names`
        # e.g., `array()` -> `array` is in `imported_names`
        call_base = call.split('.')[0]
        if call_base in imported_names:
            external.append(call)
        # This is a fallback for built-ins or other cases.
        # Consider adding a check for built-in functions if needed.
        
    return internal, external


def extract_decorators(node, code):
    """Extract decorators from a function or class"""
    decorators = []
    # Look for preceding decorator nodes
    current = node.prev_sibling
    while current:
        if current.type == 'decorator':
            decorator_text = get_node_text(current, code).strip('@').strip()
            decorators.insert(0, decorator_text)  # Insert at beginning to maintain order
        elif current.type not in ['comment', '\n']:
            break  # Stop if we hit non-decorator content
        current = current.prev_sibling
    
    return decorators

def parse_python(tree: tree_sitter.Tree, code: str) -> ParsedCode:
    """Enhanced Python parser with proper semantic analysis"""
    root_node = tree.root_node
    lines = code.split('\n')
    
    functions = []
    classes = []
    imports = []
    variables = []
    comments = []

    def traverse(node, parent_class=None):
        """Enhanced traversal with semantic analysis"""
        nonlocal functions, classes, imports, variables, comments

        # Handle function definitions
        if node.type == 'function_definition':
            func_info = FunctionInfo(
                name='',
                parameters=[],
                return_type=None,
                docstring=None,
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
                modifiers=[],
                decorators=[]
            )
            
            # Extract function details
            for child in node.children:
                if child.type == 'identifier':
                    func_info.name = get_node_text(child, code)
                elif child.type == 'parameters':
                    func_info.parameters = extract_parameters(child, code)
                elif child.type == 'type':
                    func_info.return_type = get_node_text(child, code)
                elif child.type == 'block':
                    # Extract semantic information from function body
                    func_info.calls_made = extract_function_calls(child, code)
                    func_info.variables_used, func_info.variables_modified = extract_variable_usage(child, code)
                    func_info.exceptions_raised = extract_exceptions_raised(child, code)
                    
                    body_text = get_node_text(child, code)
                    if body_text.startswith(':'):
                        body_text = body_text[1:].strip()
                    func_info.body_text = body_text
                    
                    # Check for docstring
                    if child.children and child.children[0].type == 'expression_statement':
                        first_stmt = child.children[0]
                        if first_stmt.children and first_stmt.children[0].type == 'string':
                            docstring_raw = get_node_text(first_stmt.children[0], code)
                            func_info.docstring = docstring_raw.strip('"""\'\'\'').strip()
            
            # Extract decorators
            func_info.decorators = extract_decorators(node, code)
            
            if parent_class:
                parent_class.methods.append(func_info)
            else:
                functions.append(func_info)

        # Handle async function definitions
        elif node.type == 'async_function_definition':
            func_info = FunctionInfo(
                name='',
                parameters=[],
                return_type=None,
                docstring=None,
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
                modifiers=['async'],
                decorators=[]
            )
            
            for child in node.children:
                if child.type == 'identifier':
                    func_info.name = get_node_text(child, code)
                elif child.type == 'parameters':
                    func_info.parameters = extract_parameters(child, code)
                elif child.type == 'type':
                    func_info.return_type = get_node_text(child, code)
                elif child.type == 'block':
                    func_info.calls_made = extract_function_calls(child, code)
                    func_info.variables_used, func_info.variables_modified = extract_variable_usage(child, code)
                    func_info.exceptions_raised = extract_exceptions_raised(child, code)
                    
                    body_text = get_node_text(child, code)
                    if body_text.startswith(':'):
                        body_text = body_text[1:].strip()
                    func_info.body_text = body_text
                    
                    # Extract docstring
                    if child.children and child.children[0].type == 'expression_statement':
                        first_stmt = child.children[0]
                        if first_stmt.children and first_stmt.children[0].type == 'string':
                            docstring_raw = get_node_text(first_stmt.children[0], code)
                            func_info.docstring = docstring_raw.strip('"""\'\'\'').strip()
            
            func_info.decorators = extract_decorators(node, code)
            
            if parent_class:
                parent_class.methods.append(func_info)
            else:
                functions.append(func_info)

        # Handle lambda functions
        elif node.type == 'lambda':
            func_info = FunctionInfo(
                name='<lambda>',
                parameters=[],
                return_type=None,
                docstring=None,
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
                modifiers=[],
                decorators=[]
            )
            
            # Extract lambda parameters and body
            for child in node.children:
                if child.type == 'lambda_parameters':
                    func_info.parameters = extract_parameters(child, code)
                elif child.type not in ['lambda', ':']:
                    # This is the lambda body
                    func_info.body_text = get_node_text(child, code)
                    func_info.calls_made = extract_function_calls(child, code)
                    func_info.variables_used, func_info.variables_modified = extract_variable_usage(child, code)
            
            functions.append(func_info)

        # Handle class definitions
        elif node.type == 'class_definition':
            class_info = ClassInfo(
                name='',
                base_classes=[],
                docstring=None,
                methods=[],
                properties=[],
                decorators=[],
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1
            )
            
            for child in node.children:
                if child.type == 'identifier':
                    class_info.name = get_node_text(child, code)
                elif child.type == 'argument_list':
                    # Extract base classes
                    for arg in child.children:
                        if arg.type in ['identifier', 'attribute']:
                            base_class = get_node_text(arg, code)
                            if base_class not in ['(', ')', ',']:
                                class_info.base_classes.append(base_class)
                elif child.type == 'block':
                    # Extract class docstring
                    if child.children and child.children[0].type == 'expression_statement':
                        first_stmt = child.children[0]
                        if first_stmt.children and first_stmt.children[0].type == 'string':
                            docstring_raw = get_node_text(first_stmt.children[0], code)
                            class_info.docstring = docstring_raw.strip('"""\'\'\'').strip()
                    
                    class_info.body_text = get_node_text(child, code)
                    
                    # Process class body
                    for class_child in child.children:
                        if class_child.type == 'assignment':
                            # Class-level variable assignments
                            var_name = ''
                            var_value = ''
                            for assign_child in class_child.children:
                                if assign_child.type == 'identifier' and not var_name:
                                    var_name = get_node_text(assign_child, code)
                                elif assign_child.type != '=':
                                    var_value = get_node_text(assign_child, code)
                            
                            if var_name:
                                class_info.properties.append({
                                    'name': var_name,
                                    'value': var_value,
                                    'type': None,
                                    'start_line': class_child.start_point[0] + 1
                                })
                        else:
                            traverse(class_child, class_info)
            
            class_info.decorators = extract_decorators(node, code)
            classes.append(class_info)
            return  # Don't traverse children again

        # Handle imports
        elif node.type == 'import_statement':
            for child in node.children:
                if child.type == 'dotted_name':
                    module_name = get_node_text(child, code)
                    imports.append(ImportInfo(
                        module=module_name,
                        names=[module_name],
                        alias=None,
                        start_line=node.start_point[0] + 1,
                        end_line=node.end_point[0] + 1,
                        is_default=False
                    ))
                elif child.type == 'aliased_import':
                    module_name = ''
                    alias = ''
                    for alias_child in child.children:
                        if alias_child.type == 'dotted_name':
                            module_name = get_node_text(alias_child, code)
                        elif alias_child.type == 'identifier':
                            alias = get_node_text(alias_child, code)
                    
                    if module_name:
                        imports.append(ImportInfo(
                            module=module_name,
                            names=[module_name],
                            alias=alias,
                            start_line=node.start_point[0] + 1,
                            end_line=node.end_point[0] + 1,
                            is_default=False
                        ))

        elif node.type == 'import_from_statement':
            module_name = ''
            names = []
            
            # Find module name
            module_node = next((c for c in node.children if c.type in ['dotted_name', 'relative_import']), None)
            if module_node:
                module_name = get_node_text(module_node, code)

            # Find imported names
            import_list_node = next((c for c in node.children if c.type == 'import_list'), None)
            if import_list_node:
                for child in import_list_node.children:
                    if child.type == 'dotted_name':
                        names.append({'name': get_node_text(child, code), 'alias': None})
                    elif child.type == 'aliased_import':
                        name_node = child.child_by_field_name('name')
                        alias_node = child.child_by_field_name('alias')
                        if name_node and alias_node:
                            names.append({
                                'name': get_node_text(name_node, code),
                                'alias': get_node_text(alias_node, code)
                            })

            # Handle wildcard import
            wildcard_node = next((c for c in node.children if c.type == 'wildcard_import'), None)
            if wildcard_node:
                names.append({'name': '*', 'alias': None})

            # Create a single ImportInfo for the statement, consolidating all names
            if module_name and names:
                import_info = ImportInfo(
                    module=module_name,
                    names=[],
                    alias=None,  # Aliases are handled per name, not here
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    is_default=False
                )
                for item in names:
                    # For aliased imports, we can store them in a structured way if needed
                    # For now, just append the name, as our dependency logic handles it
                    import_info.names.append(item['name'])
                imports.append(import_info)

        # Handle variable assignments (module level)
        elif node.type == 'assignment' and not parent_class:
            var_info = VariableInfo(
                name='',
                type_hint=None,
                value=None,
                is_constant=False,
                scope='global',
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1
            )
            
            for child in node.children:
                if child.type == 'identifier' and not var_info.name:
                    var_info.name = get_node_text(child, code)
                    var_info.is_constant = var_info.name.isupper()
                elif child.type == 'type':
                    var_info.type_hint = get_node_text(child, code)
                elif child.type != '=':
                    var_info.value = get_node_text(child, code)
            
            if var_info.name:
                variables.append(var_info)

        # Handle comments
        elif node.type == 'comment':
            comments.append({
                'text': get_node_text(node, code),
                'start_line': node.start_point[0] + 1,
                'end_line': node.end_point[0] + 1,
                'type': 'line'
            })

        # Recursively traverse children (except for classes which handle their own)
        if node.type not in ['class_definition']:
            for child in node.children:
                traverse(child, parent_class)

    # Start traversal
    traverse(root_node)

    # Post-process to classify dependencies
    defined_function_names = [f.name for f in functions]
    
    for func in functions:
        func.internal_dependencies, func.external_dependencies = classify_dependencies(
            func.calls_made, defined_function_names, imports
        )

    for cls in classes:
        for method in cls.methods:
            # Also consider other methods in the same class as internal dependencies
            class_method_names = [m.name for m in cls.methods]
            all_internal_defs = defined_function_names + class_method_names
            
            method.internal_dependencies, method.external_dependencies = classify_dependencies(
                method.calls_made, all_internal_defs, imports
            )
    
    return ParsedCode(
        language='python',
        functions=functions,
        classes=classes,
        imports=imports,
        variables=variables,
        exports=[],
        comments=comments
    )
