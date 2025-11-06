# project_manager.py
import os
from code_analysis.parser_agent import CodeParserAgent

class ProjectManager:
    def __init__(self, repo_path):
        self.repo_path = repo_path
        self.parser_agent = CodeParserAgent()

    def _find_identifier_at_position(self, file_path, line_number, column_number):
        """Finds the identifier text at a given line and column in a file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                code = f.read()
            
            language = self.parser_agent.detect_language(code, file_path)
            if not language:
                return None

            parser = self.parser_agent.parsers[language]
            tree = parser.parse(bytes(code, "utf8"))
            
            # Tree-sitter uses 0-based indexing for lines and bytes for columns
            point = (line_number - 1, column_number)
            node = tree.root_node.descendant_for_point_range(point, point)
            
            if node and node.type == 'identifier':
                return node.text.decode('utf8')
            return None
        except Exception as e:
            print(f"Could not find identifier at {file_path}:{line_number}:{column_number}: {e}")
            return None
        
    def find_all_references(self, file_path, line_number, column_number):
        """
        Finds all references to the identifier at the given location across the project.
        """
        references = []
        target_identifier = self._find_identifier_at_position(file_path, line_number, column_number)

        if not target_identifier:
            return []

        for root, _, files in os.walk(self.repo_path):
            for file in files:
                # We can add more extensions here as needed
                if file.endswith((".py", ".js", ".java")):
                    full_path = os.path.join(root, file)
                    try:
                        with open(full_path, 'r', encoding='utf-8') as f:
                            code_lines = f.readlines()
                        
                        for i, line_text in enumerate(code_lines):
                            # This is a simple string search; can be improved with more parsing
                            if target_identifier in line_text:
                                references.append({
                                    "file_path": full_path,
                                    "line": i + 1,
                                    "column": line_text.find(target_identifier) + 1,
                                    "code": line_text.strip(),
                                })
                    except Exception as e:
                        print(f"Error searching in file {full_path}: {e}")

        return references

    def get_project_structure(self, doc_item=None):
        """
        Returns the structure of the project by recursively walking through the directory tree.
        If doc_item is provided, marks it with ✳️ in the structure.

        Args:
            doc_item: Optional DocItem to mark in the structure

        Returns:
            str: The project structure as a string.
        """
        structure = []
        target_path = None
        
        if doc_item:
            # Get the full path of the doc_item to mark it
            target_path = doc_item.get_full_name() if hasattr(doc_item, 'get_full_name') else None
        
        def walk_dir(root, prefix=""):
            basename = os.path.basename(root)
            
            # Mark the current doc_item if it matches
            if target_path and target_path == root:
                structure.append(prefix + "✳️" + basename)
            else:
                structure.append(prefix + basename)
            
            new_prefix = prefix + "  "
            for name in sorted(os.listdir(root)):
                if name.startswith("."):  # Ignore hidden files and directories
                    continue
                path = os.path.join(root, name)
                
                if os.path.isdir(path):
                    walk_dir(path, new_prefix)
                elif os.path.isfile(path):
                    # We can extend this to support more languages
                    if name.endswith((".py", ".js", ".java")):
                        # Mark the file if it matches the doc_item
                        if target_path and target_path.endswith(name):
                            structure.append(new_prefix + "✳️" + name)
                        else:
                            structure.append(new_prefix + name)

        walk_dir(self.repo_path)
        return "\n".join(structure)


    def build_path_tree(self, who_reference_me, reference_who, doc_item_path):
        from collections import defaultdict

        def tree():
            return defaultdict(tree)

        path_tree = tree()

        # Build the tree for who_reference_me and reference_who
        for path_list in [who_reference_me, reference_who]:
            for path in path_list:
                parts = path.split(os.sep)
                node = path_tree
                for part in parts:
                    node = node[part]

        # Process doc_item_path
        parts = doc_item_path.split(os.sep)
        parts[-1] = "✳️" + parts[-1]  # Add asterisk before the last object
        node = path_tree
        for part in parts:
            node = node[part]

        def tree_to_string(tree, indent=0):
            s = ""
            for key, value in sorted(tree.items()):
                s += "    " * indent + key + "\n"
                if isinstance(value, dict):
                    s += tree_to_string(value, indent + 1)
            return s

        return tree_to_string(path_tree)

if __name__ == "__main__":
    # Setup a test project
    if not os.path.exists("test_project"):
        os.makedirs("test_project")
    
    with open("test_project/main.py", "w") as f:
        f.write("from utils import say_hello\n\ndef main():\n    say_hello('World')\n")

    if not os.path.exists("test_project/utils"):
        os.makedirs("test_project/utils")

    with open("test_project/utils/greeter.py", "w") as f:
        f.write("def say_hello(name):\n    print(f'Hello, {name}!')\n")

    # Initialize the project manager
    # We use "." to refer to the current directory (codedoc)
    project_manager = ProjectManager(repo_path=".") 
    
    # Find all references to 'say_hello' starting from main.py
    file_to_search_in = os.path.join("test_project", "main.py")
    references = project_manager.find_all_references(file_to_search_in, line_number=4, column_number=5)
    
    print("Found References:")
    for ref in references:
        print(ref)