; Tree-sitter queries for Ruby

(class
  name: (constant) @class.name
  body: (body_statement) @class.body
) @class.definition

(module
  name: (constant) @module.name
  body: (body_statement) @module.body
) @module.definition

(method
  name: (identifier) @method.name
  parameters: (method_parameters)? @method.parameters
  body: (body_statement) @method.body
) @method.definition

(singleton_method
  object: (_) @singleton_method.object
  name: (identifier) @singleton_method.name
  parameters: (method_parameters)? @singleton_method.parameters
  body: (body_statement) @singleton_method.body
) @singleton_method.definition

(comment) @comment

(call
  method: (identifier) @call.method
  arguments: (argument_list)? @call.arguments
) @call.expression
