import json
import sys
from pathlib import Path
from .parser_agent import CodeParserAgent

def main():
    """Main function to demonstrate the parser agent."""
    file_path = "tests/sample_code/sample.py"

    # Initialize the parser
    parser = CodeParserAgent(
        grammars_dir="src/code_analysis/grammars",
        queries_dir="src/code_analysis/queries"
    )

    try:
        # Parse the file
        print("=" * 50)
        print(f"Parsing file: {file_path}")
        print("=" * 50)
        parsed_code = parser.parse_file(file_path)
        
        # Print summary
        summary = parser.extract_summary(parsed_code)
        print(json.dumps(summary, indent=2))
        
        # Print full parsed data
        print("\nFull parsed data:")
        print(parser.to_json(parsed_code))
        
        # Get dependencies
        print("\n" + "=" * 50)
        print("Dependencies")
        print("=" * 50)
        
        dependencies = parser.get_dependencies(parsed_code)
        print(f"Dependencies: {dependencies}")
        
    except Exception as e:
        print(f"Error during parsing: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
