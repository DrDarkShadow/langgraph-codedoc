; Tree-sitter queries for extracting C# code structures
; File: src/code_analysis/queries/c_sharp.scm
; Version: 2.0 - Enhanced and Comprehensive

; ============== FILE-LEVEL STRUCTURES ==============
(namespace_declaration
  name: (qualified_name) @namespace.name
  body: (declaration_list) @namespace.body
) @namespace.definition

(using_directive
  (qualified_name) @using.name
) @using.directive


; ============== TYPE DECLARATIONS ==============
(class_declaration
  modifiers: (modifier_list)? @class.modifiers
  name: (identifier) @class.name
  type_parameters: (type_parameter_list)? @class.type_parameters
  base_list: (base_list)? @class.base_list
  body: (declaration_list) @class.body
) @class.definition

(interface_declaration
  modifiers: (modifier_list)? @interface.modifiers
  name: (identifier) @interface.name
  type_parameters: (type_parameter_list)? @interface.type_parameters
  base_list: (base_list)? @interface.base_list
  body: (declaration_list) @interface.body
) @interface.definition

(struct_declaration
  modifiers: (modifier_list)? @struct.modifiers
  name: (identifier) @struct.name
  type_parameters: (type_parameter_list)? @struct.type_parameters
  base_list: (base_list)? @struct.base_list
  body: (declaration_list) @struct.body
) @struct.definition

(enum_declaration
  modifiers: (modifier_list)? @enum.modifiers
  name: (identifier) @enum.name
  base_list: (base_list)? @enum.base_type
  body: (enum_member_declaration_list) @enum.body
) @enum.definition

(record_declaration
  modifiers: (modifier_list)? @record.modifiers
  name: (identifier) @record.name
  type_parameters: (type_parameter_list)? @record.type_parameters
  parameter_list: (parameter_list)? @record.parameters
  base_list: (base_list)? @record.base_list
  body: (declaration_list)? @record.body
) @record.definition

(delegate_declaration
  modifiers: (modifier_list)? @delegate.modifiers
  return_type: (_) @delegate.return_type
  name: (identifier) @delegate.name
  type_parameters: (type_parameter_list)? @delegate.type_parameters
  parameters: (parameter_list) @delegate.parameters
) @delegate.definition


; ============== MEMBERS ==============
(method_declaration
  modifiers: (modifier_list)? @method.modifiers
  type: (_) @method.return_type
  name: (identifier) @method.name
  type_parameters: (type_parameter_list)? @method.type_parameters
  parameters: (parameter_list) @method.parameters
  body: (_)? @method.body
) @method.definition

(constructor_declaration
  modifiers: (modifier_list)? @constructor.modifiers
  name: (identifier) @constructor.name
  parameters: (parameter_list) @constructor.parameters
  initializer: (constructor_initializer)? @constructor.initializer
  body: (block) @constructor.body
) @constructor.definition

(destructor_declaration
  modifiers: (modifier_list)? @destructor.modifiers
  name: (identifier) @destructor.name
  parameters: (parameter_list) @destructor.parameters
  body: (block) @destructor.body
) @destructor.definition

(property_declaration
  modifiers: (modifier_list)? @property.modifiers
  type: (_) @property.type
  name: (identifier) @property.name
  accessors: (accessor_list) @property.accessors
) @property.definition

(indexer_declaration
  modifiers: (modifier_list)? @indexer.modifiers
  type: (_) @indexer.type
  parameters: (bracketed_parameter_list) @indexer.parameters
  accessors: (accessor_list) @indexer.accessors
) @indexer.definition

(event_declaration
  modifiers: (modifier_list)? @event.modifiers
  type: (_) @event.type
  name: (identifier) @event.name
  accessors: (accessor_list)? @event.accessors
) @event.definition

(field_declaration
  modifiers: (modifier_list)? @field.modifiers
  type: (_) @field.type
  (variable_declarator
    name: (identifier) @field.name
    initializer: (_)? @field.initializer
  )
) @field.definition

(constant_declaration
  modifiers: (modifier_list)? @constant.modifiers
  type: (_) @constant.type
  (constant_declarator
    name: (identifier) @constant.name
    value: (_) @constant.value
  )
) @constant.definition


; ============== METHOD-LIKE STRUCTURES ==============
(local_function_statement
  modifiers: (modifier_list)? @local_function.modifiers
  return_type: (_) @local_function.return_type
  name: (identifier) @local_function.name
  type_parameters: (type_parameter_list)? @local_function.type_parameters
  parameters: (parameter_list) @local_function.parameters
  body: (_) @local_function.body
) @local_function.definition

(lambda_expression
  parameters: (_)? @lambda.parameters
  body: (_) @lambda.body
) @lambda.definition

(anonymous_method_expression
  parameters: (parameter_list)? @anonymous_method.parameters
  body: (block) @anonymous_method.body
) @anonymous_method.definition


; ============== MODIFIERS & ATTRIBUTES ==============
(method_declaration
  modifiers: (modifier_list) @async_method.modifiers
  (#match? @async_method.modifiers "async")
) @async_method.definition

(method_declaration
  modifiers: (modifier_list) @static_method.modifiers
  (#match? @static_method.modifiers "static")
) @static_method.definition

(attribute_list
  (attribute
    name: (identifier) @attribute.name
    arguments: (attribute_argument_list)? @attribute.arguments
  )
) @attribute.usage


; ============== CONTROL FLOW & EXCEPTION HANDLING ==============
(try_statement
  body: (block) @try.body
  (catch_clause
    declaration: (catch_declaration)? @catch.declaration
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
  governing_expression: (_) @switch.expression
  (switch_expression_arm
    pattern: (_) @switch.pattern
    expression: (_) @switch.result
  )+
) @switch.expression

(for_each_statement
  type: (_)? @foreach.type
  variable: (identifier) @foreach.variable
  collection: (_) @foreach.collection
  body: (_) @foreach.body
) @foreach.statement


; ============== MISCELLANEOUS ==============
(query_expression
  from_clause: (from_clause) @linq.from
  body: (query_body) @linq.body
) @linq.query

(yield_statement
  value: (_)? @yield.value
) @yield.statement

(comment) @comment
(#match? @comment "^///") @xml_doc

(interpolation
  (expression) @string.interpolation
) @string.interpolated_part
