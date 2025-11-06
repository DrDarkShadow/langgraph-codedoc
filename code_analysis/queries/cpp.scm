; Tree-sitter queries for C++

(function_definition
  declarator: (function_declarator
    declarator: (identifier) @function.name
  )
) @function.definition

(class_specifier
  name: (type_identifier) @class.name
) @class.definition

(struct_specifier
  name: (type_identifier) @struct.name
) @struct.definition

(enum_specifier
  name: (type_identifier) @enum.name
) @enum.definition

(preproc_include
  path: (_) @include.path
) @include.directive

(comment) @comment
