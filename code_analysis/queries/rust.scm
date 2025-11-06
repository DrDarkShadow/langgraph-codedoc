; Tree-sitter queries for Rust

(function_item
  name: (identifier) @function.name
) @function.definition

(struct_item
  name: (type_identifier) @struct.name
) @struct.definition

(enum_item
  name: (type_identifier) @enum.name
) @enum.definition

(impl_item) @implementation

(trait_item
  name: (type_identifier) @trait.name
) @trait.definition

(macro_definition
  name: (identifier) @macro.name
) @macro.definition

(use_declaration) @import.declaration

(line_comment) @comment

(block_comment) @comment

(call_expression) @call.expression
