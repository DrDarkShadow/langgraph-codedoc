; Tree-sitter queries for extracting C code structures
; File: src/code_analysis/queries/c.scm
; Version: 2.0 - Enhanced and Comprehensive

; ============== PREPROCESSOR DIRECTIVES ==============
(preproc_include
  path: (_) @include.path
) @include.directive

(preproc_def
  name: (identifier) @macro.name
  value: (_)? @macro.value
) @macro.definition

(preproc_function_def
  name: (identifier) @macro_function.name
  parameters: (preproc_params) @macro_function.parameters
  value: (_)? @macro_function.body
) @macro_function.definition

(preproc_if
  condition: (_) @if.condition
  (comment)? @comment
) @if.directive

(preproc_ifdef
  name: (identifier) @ifdef.condition
  (comment)? @comment
) @ifdef.directive


; ============== FUNCTIONS ==============
(function_definition
  type: (_) @function.return_type
  declarator: (function_declarator
    declarator: (identifier) @function.name
    parameters: (parameter_list) @function.parameters
  )
  body: (compound_statement) @function.body
) @function.definition

(declaration
  type: (_) @prototype.return_type
  declarator: (function_declarator
    declarator: (identifier) @prototype.name
    parameters: (parameter_list) @prototype.parameters
  )
) @prototype.definition

(function_definition
  (storage_class_specifier) @static_function.specifier
  type: (_) @static_function.return_type
  declarator: (function_declarator
    declarator: (identifier) @static_function.name
    parameters: (parameter_list) @static_function.parameters
  )
  body: (compound_statement) @static_function.body
  (#eq? @static_function.specifier "static")
) @static_function.definition

(function_definition
  (storage_class_specifier) @inline_function.specifier
  type: (_) @inline_function.return_type
  declarator: (function_declarator
    declarator: (identifier) @inline_function.name
    parameters: (parameter_list) @inline_function.parameters
  )
  body: (compound_statement) @inline_function.body
  (#eq? @inline_function.specifier "inline")
) @inline_function.definition


; ============== DATA STRUCTURES ==============
(struct_specifier
  name: (type_identifier) @struct.name
  body: (field_declaration_list) @struct.body
) @struct.definition

(union_specifier
  name: (type_identifier) @union.name
  body: (field_declaration_list) @union.body
) @union.definition

(enum_specifier
  name: (type_identifier)? @enum.name
  body: (enumerator_list) @enum.body
) @enum.definition

(field_declaration
  type: (_) @field.type
  declarator: (field_identifier) @field.name
) @field.definition


; ============== TYPE DEFINITIONS ==============
(type_definition
  type: (_) @typedef.type
  declarator: (type_identifier) @typedef.name
) @typedef.definition


; ============== VARIABLES & CONSTANTS ==============
(declaration
  type: (_) @variable.type
  declarator: (init_declarator
    declarator: (identifier) @variable.name
    value: (_)? @variable.initializer
  )
) @variable.declaration

(translation_unit
  (declaration
    type: (_) @global_variable.type
    declarator: (init_declarator
      declarator: (identifier) @global_variable.name
      value: (_)? @global_variable.initializer
    )
  ) @global_variable.declaration
)

(declaration
  (storage_class_specifier) @static_variable.specifier
  type: (_) @static_variable.type
  declarator: (init_declarator
    declarator: (identifier) @static_variable.name
    value: (_)? @static_variable.initializer
  )
  (#eq? @static_variable.specifier "static")
) @static_variable.declaration

(declaration
  (storage_class_specifier) @extern_variable.specifier
  type: (_) @extern_variable.type
  declarator: (init_declarator
    declarator: (identifier) @extern_variable.name
  )
  (#eq? @extern_variable.specifier "extern")
) @extern_variable.declaration

(declaration
  (type_qualifier) @constant.qualifier
  type: (_) @constant.type
  declarator: (init_declarator
    declarator: (identifier) @constant.name
    value: (_) @constant.value
  )
  (#eq? @constant.qualifier "const")
) @constant.declaration


; ============== POINTERS & ARRAYS ==============
(declaration
  type: (_) @pointer.type
  declarator: (init_declarator
    declarator: (pointer_declarator
      declarator: (identifier) @pointer.name
    )
    value: (_)? @pointer.initializer
  )
) @pointer.declaration

(declaration
  type: (_) @array.type
  declarator: (init_declarator
    declarator: (array_declarator
      declarator: (identifier) @array.name
      size: (_)? @array.size
    )
    value: (_)? @array.initializer
  )
) @array.declaration

(declaration
  type: (_) @func_pointer.return_type
  declarator: (init_declarator
    declarator: (function_declarator
      declarator: (parenthesized_declarator
        (pointer_declarator
          declarator: (identifier) @func_pointer.name
        )
      )
      parameters: (parameter_list) @func_pointer.parameters
    )
  )
) @func_pointer.declaration


; ============== CONTROL FLOW ==============
(if_statement
  condition: (_) @if.condition
  consequence: (_) @if.body
  alternative: (_)? @if.else
) @if.statement

(for_statement
  initializer: (_)? @for.init
  condition: (_)? @for.condition
  update: (_)? @for.update
  body: (_) @for.body
) @for.statement

(while_statement
  condition: (_) @while.condition
  body: (_) @while.body
) @while.statement

(do_statement
  body: (_) @do.body
  condition: (_) @do.condition
) @do.statement

(switch_statement
  condition: (_) @switch.condition
  body: (compound_statement) @switch.body
) @switch.statement

(case_statement
  value: (_)? @case.value
) @case.statement

(break_statement) @control.break
(continue_statement) @control.continue
(goto_statement
  label: (statement_identifier) @goto.label
) @goto.statement

(labeled_statement
  label: (statement_identifier) @label.name
) @label.definition

(return_statement
  value: (_)? @return.value
) @return.statement


; ============== LITERALS & COMMENTS ==============
(comment) @comment
(string_literal) @string.literal
(char_literal) @char.literal
(number_literal) @number.literal


; ============== BODY ANALYSIS CAPTURES ==============
; These are context-free and can be run on function body nodes
(call_expression
  function: (_) @call.function
  arguments: (argument_list) @call.arguments
) @call.expression

(assignment_expression
  left: (_) @assignment.left
  right: (_) @assignment.right
) @assignment.expression

(update_expression) @update.expression
(identifier) @identifier.usage
