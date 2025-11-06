; Tree-sitter queries for CSS

(rule_set) @css.rule

(import_statement
  (string_value) @css.import
) @css.import_statement

(at_rule) @css.at_rule

(comment) @comment
