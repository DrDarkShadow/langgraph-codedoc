; Tree-sitter queries for extracting C++ code structures
; File: src/code_analysis/queries/cpp.scm
; Version: 2.0 - Enhanced and Comprehensive

; ============== PREPROCESSOR DIRECTIVES ==============
(preproc_include
  path: (_) @include.path
) @include.directive

(preproc_def
  name: (identifier) @macro.name
  value: (_)? @macro.value
) @macro.definition


; ============== NAMESPACES ==============
(namespace_definition
  name: (identifier)? @namespace.name
  body: (declaration_list) @namespace.body
) @namespace.definition

(using_declaration
  (qualified_identifier) @using.name
) @using.declaration


; ============== CLASSES & STRUCTS ==============
(class_specifier
  name: (type_identifier) @class.name
  base_class_clause: (base_class_clause)? @class.bases
  body: (field_declaration_list) @class.body
) @class.definition

(struct_specifier
  name: (type_identifier) @struct.name
  base_class_clause: (base_class_clause)? @struct.bases
  body: (field_declaration_list) @struct.body
) @struct.definition

(union_specifier
  name: (type_identifier) @union.name
  body: (field_declaration_list) @union.body
) @union.definition


; ============== FUNCTIONS & METHODS ==============
(function_definition
  type: (_)? @function.return_type
  declarator: (function_declarator
    declarator: (identifier) @function.name
    parameters: (parameter_list) @function.parameters
  )
  body: (compound_statement) @function.body
) @function.definition

; Method (member function)
(function_definition
  declarator: (function_declarator
    declarator: (qualified_identifier
      scope: (type_identifier) @method.class_name
      name: (identifier) @method.name
    )
    parameters: (parameter_list) @method.parameters
  )
  body: (compound_statement) @method.body
) @method.definition

; Constructor
(function_definition
  declarator: (function_declarator
    declarator: (identifier) @constructor.name
    parameters: (parameter_list) @constructor.parameters
  )
  body: (compound_statement) @constructor.body
  (#match? @constructor.name "^[A-Z]")
)

; Destructor
(function_definition
  declarator: (function_declarator
    declarator: (qualified_identifier
      name: (destructor_name) @destructor.name
    )
    parameters: (parameter_list) @destructor.parameters
  )
  body: (compound_statement) @destructor.body
) @destructor.definition


; ============== CLASS FEATURES ==============
(friend_declaration) @friend.declaration

(function_definition
  (virtual_specifier) @virtual.specifier
) @virtual.function

(function_definition
  (override_specifier) @override.specifier
) @override.function


; ============== TEMPLATES ==============
(template_declaration
  parameters: (template_parameter_list) @template.parameters
  declaration: [
    (class_specifier) @template.class
    (function_definition) @template.function
  ]
) @template.definition


; ============== ENUMS ==============
(enum_specifier
  name: (type_identifier)? @enum.name
  body: (enumerator_list) @enum.body
) @enum.definition


; ============== VARIABLES & FIELDS ==============
(declaration
  type: (_) @variable.type
  declarator: (init_declarator
    declarator: (identifier) @variable.name
    value: (_)? @variable.initializer
  )
) @variable.declaration

(field_declaration
  type: (_) @field.type
  declarator: (identifier) @field.name
) @field.definition


; ============== LAMBDAS & OPERATORS ==============
(lambda_expression
  captures: (lambda_capture_specifier)? @lambda.captures
  parameters: (parameter_list)? @lambda.parameters
  body: (compound_statement) @lambda.body
) @lambda.expression

(function_definition
  declarator: (function_declarator
    declarator: (operator_name) @operator.name
    parameters: (parameter_list) @operator.parameters
  )
  body: (compound_statement) @operator.body
) @operator.overload


; ============== CONTROL FLOW ==============
(if_statement
  condition: (_) @if.condition
  consequence: (_) @if.body
  alternative: (_)? @if.else
) @if.statement

(for_range_loop
  declarator: (_) @for.variable
  right: (_) @for.range
  body: (_) @for.body
) @for_range.loop

(try_statement
  body: (compound_statement) @try.body
  (catch_clause
    declarator: (_) @catch.declaration
    body: (compound_statement) @catch.body
  )*
) @try_catch.statement


; ============== TYPE ALIASES ==============
(alias_declaration
  name: (type_identifier) @alias.name
  type: (_) @alias.type
) @alias.definition

(type_definition
  type: (_) @typedef.type
  declarator: (type_identifier) @typedef.name
) @typedef.definition


; ============== LITERALS & COMMENTS ==============
(comment) @comment
(string_literal) @string.literal
(char_literal) @char.literal
(number_literal) @number.literal


; ============== BODY ANALYSIS CAPTURES ==============
(call_expression
  function: (_) @call.function
  arguments: (argument_list) @call.arguments
) @call.expression

(new_expression
  type: (_) @new.type
  arguments: (argument_list)? @new.arguments
) @new.expression

(delete_expression
  (identifier) @delete.pointer
) @delete.expression

(identifier) @identifier.usage
