; Tree-sitter queries for Java
(package_declaration) @package.declaration

(import_declaration) @import.declaration

(class_declaration
  name: (identifier) @class.name
) @class.definition

(interface_declaration
  name: (identifier) @interface.name
) @interface.definition

(method_declaration
  name: (identifier) @method.name
) @method.definition

(constructor_declaration
  name: (identifier) @constructor.name
) @constructor.definition

(field_declaration) @field.definition

(enum_declaration
  name: (identifier) @enum.name
) @enum.definition

(record_declaration
  name: (identifier) @record.name
) @record.definition

(annotation) @annotation

(local_variable_declaration) @variable.declaration

(if_statement) @conditional

(for_statement) @loop

(while_statement) @loop

(do_statement) @loop

(switch_expression) @conditional

(try_statement) @exception.handling

(throw_statement) @exception.throw

(synchronized_statement) @concurrent.construct

(line_comment) @comment

(block_comment) @comment

(method_invocation) @call.expression
