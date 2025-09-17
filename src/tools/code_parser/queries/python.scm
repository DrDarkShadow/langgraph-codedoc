; Tree-sitter queries for extracting Python code structures
; File: src/code_analysis/queries/python.scm
; Version: 2.0 - Enhanced and Comprehensive

; ============== IMPORTS ==============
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


; ============== CLASSES ==============
(class_definition
  name: (identifier) @class.name
  superclasses: (argument_list)? @class.bases
  body: (block
    (expression_statement (string))? @class.docstring
  )
) @class.definition


; ============== FUNCTIONS & METHODS ==============
; Generic function definition
(function_definition
  name: (identifier) @function.name
  parameters: (parameters) @function.parameters
  return_type: (type)? @function.return_type
  body: (block
    (expression_statement (string))? @function.docstring
  )
) @function.definition

; Async function definition
(function_definition
  "async"
  name: (identifier) @async_function.name
  parameters: (parameters) @async_function.parameters
  return_type: (type)? @async_function.return_type
  body: (block
    (expression_statement (string))? @async_function.docstring
  )
) @async_function.definition

; Methods are functions inside a class
(class_definition
  body: (block . (function_definition
    name: (identifier) @method.name
    parameters: (parameters) @method.parameters
    return_type: (type)? @method.return_type
    body: (block
      (expression_statement (string))? @method.docstring
    )
  ) @method.definition)
)

; Async methods
(class_definition
  body: (block . (function_definition
    "async"
    name: (identifier) @async_method.name
    parameters: (parameters) @async_method.parameters
    return_type: (type)? @async_method.return_type
    body: (block
      (expression_statement (string))? @async_method.docstring
    )
  ) @async_method.definition)
)


; ============== DECORATORS ==============
(decorated_definition
  (decorator)+ @decorator
  definition: [
    (function_definition) @decorated.function
    (class_definition) @decorated.class
  ]
) @decorated.definition


; ============== VARIABLES & ASSIGNMENTS ==============
; Module-level assignments (typed and untyped)
(assignment
  left: [
    (identifier) @variable.name
    (typed_identifier
      name: (identifier) @variable.name
      type: (type) @variable.type
    )
  ]
  right: (_) @variable.value
) @variable.assignment

; Augmented assignment (e.g., +=, -=)
(augmented_assignment
  left: (identifier) @variable.name
  right: (_) @variable.value
) @variable.augmented_assignment

; Assignment expression (walrus operator, Python 3.8+)
(assignment_expression
  left: (identifier) @variable.name
  right: (_) @variable.value
) @variable.assignment_expression


; ============== CONTROL FLOW ==============
(if_statement
  condition: (_) @if.condition
  consequence: (block) @if.body
  alternative: [
    (elif_clause) @if.elif
    (else_clause) @if.else
  ]*
) @if.statement

(for_statement
  left: (_) @for.variables
  right: (_) @for.iterable
  body: (block) @for.body
  alternative: (else_clause)? @for.else
) @for.statement

(while_statement
  condition: (_) @while.condition
  body: (block) @while.body
  alternative: (else_clause)? @while.else
) @while.statement

(break_statement) @control.break
(continue_statement) @control.continue
(pass_statement) @control.pass


; ============== EXCEPTION HANDLING ==============
(try_statement
  body: (block) @try.body
  (except_clause
    (expression
      (identifier) @except.type)?
    (identifier)? @except.alias
  )* @try.except
  (else_clause)? @try.else
  (finally_clause)? @try.finally
) @try.statement

(raise_statement
  (call)? @raise.exception
) @raise.statement


; ============== CONTEXT MANAGERS ==============
(with_statement
  (with_clause
    (with_item
      value: (_) @with.context_manager
      alias: (identifier)? @with.alias
    )+
  )
  body: (block) @with.body
) @with.statement


; ============== DATA STRUCTURES & COMPREHENSIONS ==============
(list_comprehension
  body: (expression) @list_comprehension.expression
  (for_in_clause) @list_comprehension.for
  (if_clause)* @list_comprehension.if
) @list_comprehension

(dictionary_comprehension
  body: (pair
    key: (_) @dict_comprehension.key
    value: (_) @dict_comprehension.value
  )
  (for_in_clause) @dict_comprehension.for
  (if_clause)* @dict_comprehension.if
) @dict_comprehension

(set_comprehension
  body: (expression) @set_comprehension.expression
  (for_in_clause) @set_comprehension.for
  (if_clause)* @set_comprehension.if
) @set_comprehension

(generator_expression
  body: (expression) @generator_expression.expression
  (for_in_clause) @generator_expression.for
  (if_clause)* @generator_expression.if
) @generator_expression


; ============== LAMBDAS & GENERATORS ==============
(lambda
  parameters: (lambda_parameters)? @lambda.parameters
  body: (_) @lambda.body
) @lambda.definition

(yield) @yield.statement


; ============== STATEMENTS & EXPRESSIONS ==============
(assert_statement
  condition: (_) @assert.condition
  message: (_)? @assert.message
) @assert.statement

(delete_statement) @delete.statement

(global_statement
  (identifier) @global.variable
) @global.statement

(nonlocal_statement
  (identifier) @nonlocal.variable
) @nonlocal.statement

(await
  (call) @await.call
) @await.expression


; ============== LITERALS & COMMENTS ==============
(string) @string.literal
(comment) @comment


; ============== BODY ANALYSIS CAPTURES ==============
; These are context-free and can be run on function/method body nodes
(call
  function: (_) @call.function
  arguments: (argument_list) @call.arguments
) @call.expression

(identifier) @identifier.usage
