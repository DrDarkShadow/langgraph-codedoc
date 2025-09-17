; Tree-sitter queries for extracting Go code structures
; File: src/code_analysis/queries/go.scm
; Version: 2.0 - Enhanced and Comprehensive

; ============== PACKAGE & IMPORTS ==============
(package_clause
  (package_identifier) @package.name
) @package.declaration

(import_declaration
  (import_spec
    path: (interpreted_string_literal) @import.path
    name: (package_identifier)? @import.alias
  )
) @import.declaration


; ============== FUNCTIONS & METHODS ==============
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

(func_literal
  parameters: (parameter_list) @closure.parameters
  result: (_)? @closure.return_type
  body: (block) @closure.body
) @closure.definition


; ============== SPECIAL FUNCTIONS ==============
(function_declaration
  name: (identifier) @init_function.name
  (#eq? @init_function.name "init")
) @init_function.definition

(function_declaration
  name: (identifier) @main_function.name
  (#eq? @main_function.name "main")
) @main_function.definition


; ============== TYPES & INTERFACES ==============
(type_declaration
  (type_spec
    name: (type_identifier) @type.name
    type: (_) @type.definition
  )
) @type.declaration

(type_declaration
  (type_spec
    name: (type_identifier) @interface.name
    type: (interface_type) @interface.body
  )
) @interface.definition

(field_declaration
  name: (field_identifier)? @field.name
  type: (_) @field.type
  tag: (raw_string_literal)? @field.tag
) @field.definition


; ============== VARIABLES & CONSTANTS ==============
(var_declaration
  (var_spec
    name: (identifier) @variable.name
    type: (_)? @variable.type
    value: (_)? @variable.value
  )
) @variable.definition

(short_var_declaration
  left: (expression_list) @variable.names
  right: (expression_list) @variable.values
) @short_var.definition

(const_declaration
  (const_spec
    name: (identifier) @constant.name
    type: (_)? @constant.type
    value: (_)? @constant.value
  )
) @constant.definition


; ============== CONCURRENCY ==============
(go_statement
  (call_expression) @goroutine.call
) @goroutine.statement

(send_statement
  channel: (_) @channel.send_target
  value: (_) @channel.send_value
) @channel.send

(receive_statement
  left: (_)? @channel.receive_variable
  right: (_) @channel.receive_source
) @channel.receive

(select_statement
  (communication_case
    communication: (_) @select.case_operation
    body: (block) @select.case_body
  )+
) @select.statement


; ============== CONTROL FLOW ==============
(if_statement
  initializer: (_)? @if.init
  condition: (_) @if.condition
  consequence: (block) @if.body
  alternative: (_)? @if.else
) @if.statement

(for_statement
  initializer: (_)? @for.init
  condition: (_)? @for.condition
  update: (_)? @for.update
  body: (block) @for.body
) @for.loop

(for_statement
  (range_clause
    left: (_)? @range.variables
    right: (_) @range.iterable
  )
  body: (block) @range.body
) @range.loop

(expression_switch_statement
  initializer: (_)? @switch.init
  value: (_)? @switch.value
  (expression_case
    expressions: (expression_list) @switch.case_values
    body: (statement_list) @switch.case_body
  )+
) @switch.statement

(type_switch_statement
  initializer: (_)? @type_switch.init
  alias: (expression_list)? @type_switch.alias
  value: (_) @type_switch.value
  (type_case
    types: (type_list) @type_switch.case_types
    body: (statement_list) @type_switch.case_body
  )+
) @type_switch.statement

(defer_statement
  (call_expression) @defer.call
) @defer.statement


; ============== GENERICS (Go 1.18+) ==============
(function_declaration
  type_parameters: (type_parameter_list) @generic_function.type_params
  name: (identifier) @generic_function.name
) @generic_function.definition

(type_declaration
  (type_spec
    name: (type_identifier) @generic_type.name
    type_parameters: (type_parameter_list) @generic_type.type_params
  )
) @generic_type.declaration


; ============== COMMENTS & METADATA ==============
(comment) @comment
(#match? @comment "^// \\+build") @build_tag


; ============== BODY ANALYSIS CAPTURES ==============
(call_expression
  function: (_) @call.function
  arguments: (argument_list) @call.arguments
) @call.expression

(identifier) @identifier.usage
