; Tree-sitter queries for Python
(import_statement
  name: [
    (dotted_name) @import.module
    (aliased_import
      name: (dotted_name) @import.module
      alias: (identifier) @import.alias)
  ]
) @import.statement

(import_from_statement
  module_name: (dotted_name) @import_from.module
  name: [
    (dotted_name) @import_from.name
    (aliased_import
      name: (dotted_name) @import_from.name
      alias: (identifier) @import_from.alias)
    (wildcard_import) @import_from.wildcard
  ]
) @import_from.statement

(class_definition
  name: (identifier) @class.name
  superclasses: (argument_list)? @class.bases
  body: (block) @class.body
) @class.definition

(function_definition
  name: (identifier) @function.name
  parameters: (parameters) @function.parameters
  return_type: (type)? @function.return_type
  body: (block) @function.body
) @function.definition

(assignment
  left: (identifier) @variable.name
  right: (_) @variable.value
) @variable.assignment

(decorator) @decorator

(if_statement
  condition: (_) @if.condition
  consequence: (block) @if.body
) @if.statement

(for_statement
  left: (_) @for.variables
  right: (_) @for.iterable
  body: (block) @for.body
) @for.statement

(while_statement
  condition: (_) @while.condition
  body: (block) @while.body
) @while.statement

(try_statement
  body: (block) @try.body
) @try.statement

(comment) @comment

(call
  function: (_) @call.function
  arguments: (argument_list) @call.arguments
) @call.expression