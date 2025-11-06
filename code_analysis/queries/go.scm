; Tree-sitter queries for Go
(package_clause
  (package_identifier) @package.name
) @package.declaration

(import_declaration
  (import_spec
    path: (interpreted_string_literal) @import.path
    name: (package_identifier)? @import.alias
  )
) @import.declaration

(function_declaration
  name: (identifier) @function.name
  parameters: (parameter_list) @function.parameters
  result: (_)? @function.return_type
  body: (block) @function.body
) @function.definition

(method_declaration
  receiver: (parameter_list) @method.receiver
  name: (field_identifier) @method.name
  parameters: (parameter_list) @method.parameters
  result: (_)? @method.return_type
  body: (block) @method.body
) @method.definition

(type_declaration
  (type_spec
    name: (type_identifier) @type.name
    type: (_) @type.definition
  )
) @type.declaration

(var_declaration
  (var_spec
    name: (identifier) @variable.name
    type: (_)? @variable.type
    value: (_)? @variable.value
  )
) @variable.definition

(const_declaration
  (const_spec
    name: (identifier) @constant.name
    type: (_)? @constant.type
    value: (_)? @constant.value
  )
) @constant.definition

(go_statement
  (call_expression) @goroutine.call
) @goroutine.statement

(comment) @comment

(call_expression
  function: (_) @call.function
  arguments: (argument_list) @call.arguments
) @call.expression