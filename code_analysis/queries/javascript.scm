; Tree-sitter queries for JavaScript/TypeScript
(import_statement
  source: (string) @import.source
) @import.statement

(export_statement) @export.statement

(function_declaration
  name: (identifier) @function.name
  parameters: (formal_parameters) @function.parameters
  body: (statement_block) @function.body
) @function.definition

(arrow_function
  parameters: (_)? @arrow_function.parameters
  body: (_) @arrow_function.body
) @arrow_function.definition

(class_declaration
  name: (identifier) @class.name
  body: (class_body) @class.body
) @class.definition

(method_definition
  name: (property_identifier) @method.name
  parameters: (formal_parameters) @method.parameters
  body: (statement_block) @method.body
) @method.definition

(variable_declaration
  (variable_declarator
    name: (identifier) @variable.name
    value: (_)? @variable.value
  )
) @variable.declaration

(assignment_expression
  left: (_) @assignment.left
  right: (_) @assignment.right
) @assignment.expression

(if_statement
  condition: (_) @if.condition
  consequence: (_) @if.body
) @if.statement

(for_in_statement
  left: (_) @for_in.variable
  right: (_) @for_in.iterable
  body: (_) @for_in.body
) @for_in.loop

(try_statement
  body: (statement_block) @try.body
) @try.statement

(comment) @comment

(call_expression
  function: (_) @call.function
  arguments: (arguments) @call.arguments
) @call.expression