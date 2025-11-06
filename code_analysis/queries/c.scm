; Tree-sitter queries for C
(function_definition
  type: (_) @function.return_type
  declarator: (function_declarator
    declarator: (identifier) @function.name
    parameters: (parameter_list) @function.parameters
  )
  body: (compound_statement) @function.body
) @function.definition

(struct_specifier
  name: (type_identifier) @struct.name
  body: (field_declaration_list) @struct.body
) @struct.definition

(enum_specifier
  name: (type_identifier)? @enum.name
  body: (enumerator_list) @enum.body
) @enum.definition

(declaration
  type: (_) @variable.type
  declarator: (init_declarator
    declarator: (identifier) @variable.name
    value: (_)? @variable.initializer
  )
) @variable.declaration

(preproc_include
  path: (_) @include.path
) @include.directive

(preproc_def
  name: (identifier) @macro.name
  value: (_)? @macro.value
) @macro.definition

(comment) @comment

(call_expression
  function: (_) @call.function
  arguments: (argument_list) @call.arguments
) @call.expression
