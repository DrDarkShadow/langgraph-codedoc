; Tree-sitter queries for extracting JavaScript/TypeScript code structures
; File: src/code_analysis/queries/javascript.scm
; Version: 2.0 - Enhanced and Comprehensive

; ============== MODULES (IMPORTS & EXPORTS) ==============
(import_statement
  source: (string) @import.source
  (import_clause
    [
      (namespace_import (identifier) @import.namespace)
      (named_imports (import_specifier name: (identifier) @import.named))
      (identifier) @import.default
    ]
  )
) @import.statement

(export_statement
  declaration: [
    (function_declaration) @export.function
    (class_declaration) @export.class
    (variable_declaration) @export.variable
  ]
) @export.statement


; ============== FUNCTIONS & ARROW FUNCTIONS ==============
(function_declaration
  "async"? @function.async
  name: (identifier) @function.name
  parameters: (formal_parameters) @function.parameters
  body: (statement_block) @function.body
) @function.definition

(arrow_function
  "async"? @arrow_function.async
  parameters: (_)? @arrow_function.parameters
  body: (_) @arrow_function.body
) @arrow_function.definition

(generator_function_declaration
  name: (identifier) @generator.name
  parameters: (formal_parameters) @generator.parameters
  body: (statement_block) @generator.body
) @generator.definition


; ============== CLASSES & METHODS ==============
(class_declaration
  name: (identifier) @class.name
  (class_heritage)? @class.superclass
  body: (class_body) @class.body
) @class.definition

(method_definition
  "static"? @method.static
  "get"? @method.get
  "set"? @method.set
  "async"? @method.async
  name: (property_identifier) @method.name
  parameters: (formal_parameters) @method.parameters
  body: (statement_block) @method.body
) @method.definition

(method_definition
  name: (property_identifier) @constructor.name
  parameters: (formal_parameters) @constructor.parameters
  body: (statement_block) @constructor.body
  (#eq? @constructor.name "constructor")
)


; ============== VARIABLES & ASSIGNMENTS ==============
(variable_declaration
  kind: (_) @variable.kind ; let, const, var
  (variable_declarator
    name: [
      (identifier) @variable.name
      (object_pattern) @variable.destructured_object
      (array_pattern) @variable.destructured_array
    ]
    value: (_)? @variable.value
  )
) @variable.declaration

(assignment_expression
  left: (_) @assignment.left
  right: (_) @assignment.right
) @assignment.expression


; ============== CONTROL FLOW & LOOPS ==============
(if_statement
  condition: (_) @if.condition
  consequence: (_) @if.body
  alternative: (_)? @if.else
) @if.statement

(for_in_statement
  left: (_) @for_in.variable
  right: (_) @for_in.iterable
  body: (_) @for_in.body
) @for_in.loop

(for_of_statement
  left: (_) @for_of.variable
  right: (_) @for_of.iterable
  body: (_) @for_of.body
) @for_of.loop

(try_statement
  body: (statement_block) @try.body
  (catch_clause
    parameter: (_)? @catch.parameter
    body: (statement_block) @catch.body
  )? @try.catch
  (finally_clause
    body: (statement_block) @finally.body
  )? @try.finally
) @try.statement


; ============== ASYNC OPERATIONS ==============
(await_expression
  (call_expression) @await.call
) @await.expression

(yield_expression) @yield.expression


; ============== TYPESCRIPT-SPECIFIC ==============
(interface_declaration
  name: (type_identifier) @interface.name
  body: (object_type) @interface.body
) @interface.definition

(type_alias_declaration
  name: (type_identifier) @type_alias.name
  type: (_) @type_alias.type
) @type_alias.definition

(enum_declaration
  name: (identifier) @enum.name
  body: (enum_body) @enum.body
) @enum.definition

(public_field_definition
  name: (property_identifier) @ts.public_field
  (type_annotation)? @ts.type
) @ts.field

(parameter
  pattern: (identifier) @ts.parameter_name
  (type_annotation) @ts.parameter_type
) @ts.parameter


; ============== COMMENTS & LITERALS ==============
(comment) @comment
(#match? @comment "^/\\*\\*") @jsdoc

(template_string) @string.template
(string) @string.literal
(regex) @regex.literal


; ============== BODY ANALYSIS CAPTURES ==============
(call_expression
  function: (_) @call.function
  arguments: (arguments) @call.arguments
) @call.expression

(new_expression
  constructor: (_) @new.constructor
  arguments: (arguments) @new.arguments
) @new.expression

(identifier) @identifier.usage
