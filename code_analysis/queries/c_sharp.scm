; Tree-sitter queries for C#

(class_declaration
  name: (identifier) @class.name
) @class.definition

(method_declaration
  name: (identifier) @method.name
) @method.definition

(using_directive
  (qualified_name) @using.name
) @using.directive

(comment) @comment
