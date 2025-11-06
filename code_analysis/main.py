import json
import sys
from pathlib import Path
from .parser_agent import CodeParserAgent

def main():
    """Main function to demonstrate the parser agent."""
    directory_path = "run_results/result_execution_31"

    # Initialize the parser
    parser = CodeParserAgent(
        grammars_dir="code_analysis/grammars",
        queries_dir="code_analysis/queries",
    )

    try:
        # Parse the directory
        print("=" * 50)
        print(f"Parsing directory: {directory_path}")
        print("=" * 50)
        parsed_results = parser.parse_directory(directory_path)
        
        for file_path, parsed_code in parsed_results.items():
            print(f"\n--- Results for {file_path} ---")
            # Print summary
            summary = parser.extract_summary(parsed_code)
            print(json.dumps(summary, indent=2))
            
    except Exception as e:
        print(f"Error during parsing: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
