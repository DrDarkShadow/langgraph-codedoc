; Tree-sitter queries for TypeScript

(function_declaration
  name: (identifier) @function.name
) @function.definition

(class_declaration
  name: (type_identifier) @class.name
) @class.definition

(method_definition
  name: (property_identifier) @method.name
) @method.definition

(interface_declaration
  name: (type_identifier) @interface.name
) @interface.definition

(enum_declaration
  name: (identifier) @enum.name
) @enum.definition

(import_statement
  source: (string) @import.source
) @import.statement

(comment) @comment
