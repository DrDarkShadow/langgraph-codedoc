; Tree-sitter queries for extracting Java code structures
; File: src/code_analysis/queries/java.scm
; Version: 2.0 - Enhanced and Comprehensive

; ============== FILE-LEVEL STRUCTURES ==============
(package_declaration
  (scoped_identifier) @package.name
) @package.declaration

(import_declaration
  (scoped_identifier) @import.name
) @import.declaration


; ============== TYPE DECLARATIONS ==============
(class_declaration
  modifiers: (modifiers)? @class.modifiers
  name: (identifier) @class.name
  type_parameters: (type_parameters)? @class.type_parameters
  superclass: (superclass)? @class.superclass
  interfaces: (super_interfaces)? @class.interfaces
  body: (class_body) @class.body
) @class.definition

(interface_declaration
  modifiers: (modifiers)? @interface.modifiers
  name: (identifier) @interface.name
  type_parameters: (type_parameters)? @interface.type_parameters
  interfaces: (extends_interfaces)? @interface.extends
  body: (interface_body) @interface.body
) @interface.definition

(enum_declaration
  modifiers: (modifiers)? @enum.modifiers
  name: (identifier) @enum.name
  interfaces: (super_interfaces)? @enum.interfaces
  body: (enum_body) @enum.body
) @enum.definition

(annotation_type_declaration
  modifiers: (modifiers)? @annotation.modifiers
  name: (identifier) @annotation.name
  body: (annotation_type_body) @annotation.body
) @annotation.definition

(record_declaration
  modifiers: (modifiers)? @record.modifiers
  name: (identifier) @record.name
  parameters: (formal_parameters) @record.parameters
  interfaces: (super_interfaces)? @record.interfaces
  body: (class_body) @record.body
) @record.definition


; ============== MEMBERS ==============
(method_declaration
  modifiers: (modifiers)? @method.modifiers
  type: (_)? @method.return_type
  name: (identifier) @method.name
  parameters: (formal_parameters) @method.parameters
  throws: (throws)? @method.throws
  body: (block)? @method.body
) @method.definition

(constructor_declaration
  modifiers: (modifiers)? @constructor.modifiers
  name: (identifier) @constructor.name
  parameters: (formal_parameters) @constructor.parameters
  body: (block) @constructor.body
) @constructor.definition

(field_declaration
  modifiers: (modifiers)? @field.modifiers
  type: (_) @field.type
  declarator: (variable_declarator
    name: (identifier) @field.name
    value: (_)? @field.initializer
  )
) @field.definition

(static_initializer
  body: (block) @static_initializer.body
) @static_initializer.definition

(instance_initializer
  body: (block) @instance_initializer.body
) @instance_initializer.definition


; ============== GENERICS & ANNOTATIONS ==============
(class_declaration
  type_parameters: (type_parameters) @generic_class.type_params
) @generic_class.definition

(method_declaration
  type_parameters: (type_parameters) @generic_method.type_params
) @generic_method.definition

(annotation
  name: (identifier) @annotation_usage.name
  arguments: (annotation_argument_list)? @annotation_usage.arguments
) @annotation_usage


; ============== CONTROL FLOW & EXCEPTION HANDLING ==============
(try_statement
  body: (block) @try.body
  (catch_clause
    parameter: (catch_formal_parameter) @catch.parameter
    body: (block) @catch.body
  )*
  (finally_clause
    body: (block) @finally.body
  )?
) @try_catch.definition

(if_statement
  condition: (_) @if.condition
  consequence: (_) @if.body
  alternative: (_)? @if.else
) @if.statement

(switch_expression
  condition: (_) @switch.condition
  (switch_block
    (switch_rule
      label: (_) @switch.case
      body: (_) @switch.body
    )+
  )
) @switch.expression

(for_statement
  init: (_)? @for.init
  condition: (_)? @for.condition
  update: (_)? @for.update
  body: (_) @for.body
) @for.loop

(enhanced_for_statement
  type: (_) @for_each.type
  declarator: (variable_declarator
    name: (identifier) @for_each.variable
  )
  value: (_) @for_each.iterable
  body: (_) @for_each.body
) @for_each.loop


; ============== LAMBDAS & SYNCHRONIZED ==============
(lambda_expression
  parameters: (_) @lambda.parameters
  body: (_) @lambda.body
) @lambda.expression

(synchronized_statement
  value: (_) @synchronized.lock
  body: (block) @synchronized.body
) @synchronized.statement


; ============== COMMENTS ==============
(line_comment) @comment
(block_comment) @comment
(#match? @comment "^/\\*\\*") @javadoc


; ============== BODY ANALYSIS CAPTURES ==============
(method_invocation
  name: (_) @call.name
  arguments: (argument_list) @call.arguments
) @call.expression

(object_creation_expression
  type: (_) @new.type
  arguments: (argument_list) @new.arguments
) @new.expression

(identifier) @identifier.usage
