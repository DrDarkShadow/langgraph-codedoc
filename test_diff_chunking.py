# codedoc/test_diff_chunking.py
"""
Test script for the diff chunking system.

This script allows you to test the chunking functionality with real git diffs
without running the full documentation pipeline.

Usage:
    python test_diff_chunking.py [options]
"""

import argparse
from pathlib import Path
import sys
from colorama import Fore, Style, init as colorama_init
from diff_chunker import DiffChunker
from change_detector import ChangeDetector
from log import logger
import json

colorama_init(autoreset=True)


def escape_for_colorama(text: str) -> str:
    """
    Escape text to prevent colorama from interpreting it as a tag.
    
    Replaces < and > with safe alternatives to avoid colorama tag interpretation.
    """
    if not text:
        return text
    return text.replace('<', '⟨').replace('>', '⟩')


def print_banner():
    """Print a nice banner"""
    print("\n" + "=" * 70)
    print(f"{Fore.CYAN}Diff Chunking Test Suite{Style.RESET_ALL}")
    print("=" * 70 + "\n")


def print_chunk_details(chunk, index):
    """Pretty print a single chunk"""
    print(f"\n{Fore.GREEN}Chunk {index + 1}:{Style.RESET_ALL}")
    print(f"  {Fore.YELLOW}Type:{Style.RESET_ALL} {chunk.chunk_type}")
    print(f"  {Fore.YELLOW}Name:{Style.RESET_ALL} {escape_for_colorama(chunk.object_name)}")
    if chunk.parent_name:
        print(f"  {Fore.YELLOW}Parent:{Style.RESET_ALL} {escape_for_colorama(chunk.parent_name)}")
    print(f"  {Fore.YELLOW}Location:{Style.RESET_ALL} Lines {chunk.start_line}-{chunk.end_line} ({chunk.total_lines} lines)")
    print(f"  {Fore.YELLOW}Changes:{Style.RESET_ALL} {escape_for_colorama(chunk.get_change_summary())}")
    print(f"  {Fore.YELLOW}Qualified Name:{Style.RESET_ALL} {escape_for_colorama(chunk.get_full_qualified_name())}")
    
    if chunk.depends_on:
        print(f"  {Fore.YELLOW}Dependencies:{Style.RESET_ALL} {', '.join(chunk.depends_on[:5])}" + 
              (f" (+{len(chunk.depends_on) - 5} more)" if len(chunk.depends_on) > 5 else ""))
    
    if chunk.ast_metadata:
        print(f"  {Fore.YELLOW}AST Metadata:{Style.RESET_ALL}")
        for key, value in chunk.ast_metadata.items():
            if value and key != 'docstring':
                print(f"    - {key}: {value}")


def print_file_group_summary(group):
    """Pretty print a file group summary"""
    print(f"\n{Fore.CYAN}File Group:{Style.RESET_ALL} {group.file_path}")
    print(f"  {Fore.YELLOW}Language:{Style.RESET_ALL} {group.language}")
    print(f"  {Fore.YELLOW}Chunks:{Style.RESET_ALL} {len(group.chunks)}")
    print(f"  {Fore.YELLOW}Total Changes:{Style.RESET_ALL} +{group.total_added_lines}/-{group.total_removed_lines} lines")


def test_staged_files(repo_path: str, verbose: bool = False):
    """Test chunking on currently staged files"""
    print(f"{Fore.CYAN}Testing with staged files in:{Style.RESET_ALL} {repo_path}\n")
    
    # Initialize components
    change_detector = ChangeDetector(repo_path)
    diff_chunker = DiffChunker(repo_path)
    
    # Get staged files
    staged_files = change_detector.get_staged_files()
    
    if not staged_files:
        print(f"{Fore.RED}No staged files found!{Style.RESET_ALL}")
        print("Stage some files with: git add <files>")
        return False
    
    print(f"{Fore.GREEN}Found {len(staged_files)} staged file(s):{Style.RESET_ALL}")
    for file_path, is_new in staged_files.items():
        status = "NEW" if is_new else "MODIFIED"
        print(f"  - {file_path} [{status}]")
    
    # Process each file
    all_chunks = []
    for file_path, is_new in staged_files.items():
        print(f"\n{Fore.CYAN}{'=' * 70}{Style.RESET_ALL}")
        print(f"{Fore.CYAN}Processing:{Style.RESET_ALL} {file_path}")
        print(f"{Fore.CYAN}{'=' * 70}{Style.RESET_ALL}")
        
        try:
            # Get the diff
            diff_lines = change_detector.get_file_diff(file_path, is_new)
            diff_text = '\n'.join(diff_lines) if isinstance(diff_lines, list) else diff_lines
            
            if not diff_text:
                print(f"{Fore.YELLOW}No diff content found{Style.RESET_ALL}")
                continue
            
            # Create chunks
            chunks = diff_chunker.chunk_diff(diff_text, file_path)
            
            if not chunks:
                print(f"{Fore.YELLOW}No chunks created{Style.RESET_ALL}")
                continue
            
            print(f"\n{Fore.GREEN}✓ Created {len(chunks)} semantic chunk(s){Style.RESET_ALL}")
            
            # Display chunks
            for i, chunk in enumerate(chunks):
                print_chunk_details(chunk, i)
                
                if verbose and chunk.new_code:
                    print(f"\n  {Fore.YELLOW}New Code Preview:{Style.RESET_ALL}")
                    code_preview = chunk.new_code[:300]
                    print("  " + "\n  ".join(code_preview.split('\n')))
                    if len(chunk.new_code) > 300:
                        print(f"  {Fore.CYAN}... ({len(chunk.new_code) - 300} more characters){Style.RESET_ALL}")
            
            all_chunks.extend(chunks)
            
        except Exception as e:
            print(f"{Fore.RED}Error processing {file_path}:{Style.RESET_ALL} {e}")
            if verbose:
                import traceback
                traceback.print_exc()
    
    # Create file groups
    if all_chunks:
        print(f"\n{Fore.CYAN}{'=' * 70}{Style.RESET_ALL}")
        print(f"{Fore.CYAN}File Group Summary{Style.RESET_ALL}")
        print(f"{Fore.CYAN}{'=' * 70}{Style.RESET_ALL}")
        
        file_groups = diff_chunker.create_file_groups(all_chunks)
        
        for group in file_groups:
            print_file_group_summary(group)
            if verbose:
                print(f"\n  {Fore.YELLOW}Chunks in this group:{Style.RESET_ALL}")
                for chunk in group.chunks:
                    print(f"    - {chunk.chunk_type} {escape_for_colorama(chunk.object_name)} ({escape_for_colorama(chunk.get_change_summary())})")
        
        # Statistics
        print(f"\n{Fore.GREEN}{'=' * 70}{Style.RESET_ALL}")
        print(f"{Fore.GREEN}Overall Statistics{Style.RESET_ALL}")
        print(f"{Fore.GREEN}{'=' * 70}{Style.RESET_ALL}")
        print(f"Total Chunks: {len(all_chunks)}")
        print(f"Total File Groups: {len(file_groups)}")
        print(f"Total Added Lines: {sum(g.total_added_lines for g in file_groups)}")
        print(f"Total Removed Lines: {sum(g.total_removed_lines for g in file_groups)}")
        print(f"Average Chunks per File: {len(all_chunks) / len(file_groups):.1f}")
    
    return True


def test_specific_file(repo_path: str, file_path: str, verbose: bool = False):
    """Test chunking on a specific file"""
    print(f"{Fore.CYAN}Testing specific file:{Style.RESET_ALL} {file_path}\n")
    
    diff_chunker = DiffChunker(repo_path)
    change_detector = ChangeDetector(repo_path)
    
    # Check if file is staged
    staged_files = change_detector.get_staged_files()
    if file_path not in staged_files:
        print(f"{Fore.RED}File is not staged!{Style.RESET_ALL}")
        print(f"Stage it with: git add {file_path}")
        return False
    
    is_new = staged_files[file_path]
    
    # Get diff
    diff_lines = change_detector.get_file_diff(file_path, is_new)
    diff_text = '\n'.join(diff_lines) if isinstance(diff_lines, list) else diff_lines
    
    if not diff_text:
        print(f"{Fore.YELLOW}No diff content found{Style.RESET_ALL}")
        return False
    
    if verbose:
        print(f"\n{Fore.CYAN}Raw Diff:{Style.RESET_ALL}")
        print("-" * 70)
        print(diff_text[:500] + ("..." if len(diff_text) > 500 else ""))
        print("-" * 70)
    
    # Create chunks
    chunks = diff_chunker.chunk_diff(diff_text, file_path)
    
    if not chunks:
        print(f"{Fore.YELLOW}No chunks created{Style.RESET_ALL}")
        return False
    
    print(f"\n{Fore.GREEN}✓ Created {len(chunks)} semantic chunk(s){Style.RESET_ALL}")
    
    for i, chunk in enumerate(chunks):
        print_chunk_details(chunk, i)
        
        if verbose:
            # Show hunks
            print(f"\n  {Fore.YELLOW}Hunks:{Style.RESET_ALL}")
            for j, hunk in enumerate(chunk.hunks):
                print(f"    Hunk {j + 1}: {hunk.hunk_header}")
                print(f"      Added: {len(hunk.added_lines)} lines")
                print(f"      Removed: {len(hunk.removed_lines)} lines")
    
    return True


def export_chunks_json(repo_path: str, output_file: str):
    """Export chunks to JSON for inspection"""
    print(f"{Fore.CYAN}Exporting chunks to:{Style.RESET_ALL} {output_file}\n")
    
    change_detector = ChangeDetector(repo_path)
    diff_chunker = DiffChunker(repo_path)
    
    staged_files = change_detector.get_staged_files()
    
    if not staged_files:
        print(f"{Fore.RED}No staged files found!{Style.RESET_ALL}")
        return False
    
    all_chunks = []
    for file_path, is_new in staged_files.items():
        diff_lines = change_detector.get_file_diff(file_path, is_new)
        diff_text = '\n'.join(diff_lines) if isinstance(diff_lines, list) else diff_lines
        
        if diff_text:
            chunks = diff_chunker.chunk_diff(diff_text, file_path)
            all_chunks.extend(chunks)
    
    # Convert to JSON-serializable format
    chunks_data = []
    for chunk in all_chunks:
        chunk_data = {
            'file_path': chunk.file_path,
            'chunk_type': chunk.chunk_type,
            'object_name': chunk.object_name,
            'parent_name': chunk.parent_name,
            'qualified_name': chunk.get_full_qualified_name(),
            'start_line': chunk.start_line,
            'end_line': chunk.end_line,
            'total_lines': chunk.total_lines,
            'added_lines': chunk.added_line_count,
            'removed_lines': chunk.removed_line_count,
            'change_summary': chunk.get_change_summary(),
            'dependencies': chunk.depends_on,
            'ast_metadata': chunk.ast_metadata
        }
        chunks_data.append(chunk_data)
    
    # Write to file
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(chunks_data, f, indent=2, ensure_ascii=False)
    
    print(f"{Fore.GREEN}✓ Exported {len(chunks_data)} chunks to {output_file}{Style.RESET_ALL}")
    return True


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='Test the diff chunking system',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Test all staged files
  python test_diff_chunking.py

  # Test with verbose output
  python test_diff_chunking.py -v

  # Test a specific file
  python test_diff_chunking.py -f agents/ai_analyzer.py

  # Export chunks to JSON
  python test_diff_chunking.py --export chunks.json

  # Specify custom repo path
  python test_diff_chunking.py -r /path/to/repo
        """
    )
    
    parser.add_argument(
        '-r', '--repo',
        default='.',
        help='Path to the git repository (default: current directory)'
    )
    parser.add_argument(
        '-f', '--file',
        help='Test a specific file instead of all staged files'
    )
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Show verbose output including code previews'
    )
    parser.add_argument(
        '--export',
        metavar='FILE',
        help='Export chunks to JSON file'
    )
    
    args = parser.parse_args()
    
    print_banner()
    
    try:
        repo_path = Path(args.repo).resolve()
        
        if not (repo_path / '.git').exists():
            print(f"{Fore.RED}Error: Not a git repository:{Style.RESET_ALL} {repo_path}")
            return 1
        
        # Export mode
        if args.export:
            success = export_chunks_json(str(repo_path), args.export)
            return 0 if success else 1
        
        # Test specific file
        if args.file:
            success = test_specific_file(str(repo_path), args.file, args.verbose)
        else:
            # Test all staged files
            success = test_staged_files(str(repo_path), args.verbose)
        
        print("\n" + "=" * 70)
        if success:
            print(f"{Fore.GREEN}✓ Test completed successfully{Style.RESET_ALL}")
            return 0
        else:
            print(f"{Fore.YELLOW}⚠ Test completed with warnings{Style.RESET_ALL}")
            return 0
        
    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}Interrupted by user{Style.RESET_ALL}")
        return 130
    except Exception as e:
        print(f"\n{Fore.RED}Error:{Style.RESET_ALL} {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        return 1


if __name__ == '__main__':
    sys.exit(main())
