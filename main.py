import os
import sys
import time
import shutil
import stat
import subprocess
import gc
import re
from pathlib import Path

from src.config import FAISS_INDEX_PATH, MAPPING_PATH #, CHUNK_MAP_PATH

# Import blueprint creation function
from src.scripts.create_index import create_initial_index_and_mapping 
from src.tools import git_operations

from src.utils.logger import logger
from src.graph.builder import build_graph
from src.graph.state import DocumentationState

# Polling interval (in seconds)
POLLING_INTERVAL_SECONDS = 300  # 5 minutes

def validate_git_url(url):
    """
    Validate if the provided URL is a valid Git repository URL.
    """
    # Common Git URL patterns
    patterns = [
        r'^https://github\.com/[\w\-\.]+/[\w\-\.]+(?:\.git)?/?$',
        r'^git@github\.com:[\w\-\.]+/[\w\-\.]+(?:\.git)?$',
        r'^https://gitlab\.com/[\w\-\.]+/[\w\-\.]+(?:\.git)?/?$',
        r'^git@gitlab\.com:[\w\-\.]+/[\w\-\.]+(?:\.git)?$',
        r'^https://bitbucket\.org/[\w\-\.]+/[\w\-\.]+(?:\.git)?/?$',
        r'^git@bitbucket\.org:[\w\-\.]+/[\w\-\.]+(?:\.git)?$',
        # Generic Git URL pattern
        r'^(https?|git)://[\w\-\.]+(:\d+)?/[\w\-\./]+(?:\.git)?/?$',
        r'^[\w\-\.]+@[\w\-\.]+(:\d+)?:[\w\-\./]+(?:\.git)?$'
    ]
    
    return any(re.match(pattern, url.strip()) for pattern in patterns)

def get_repo_urls():
    """
    User se repository URLs ke baare mein poochta hai aur validate karta hai.
    """
    print("--- 🚀 CodeDoc Updater AI Agent mein aapka swagat hai ---")
    print("📝 Kripya apne Git repository URLs provide karein:")
    
    while True:
        source_url = input("➡️  Source Code repository ka Git URL daalein: ").strip()
        if not source_url:
            logger.error("❌ Source repository URL khali nahi ho sakta.")
            continue
        
        if not validate_git_url(source_url):
            logger.error("❌ Invalid Git URL format. Kripya valid Git repository URL daalein.")
            logger.info("   Example: https://github.com/username/repo.git")
            continue
        break
    
    while True:
        docs_url = input("➡️  Documentation repository ka Git URL daalein: ").strip()
        if not docs_url:
            logger.error("❌ Documentation repository URL khali nahi ho sakta.")
            continue
            
        if not validate_git_url(docs_url):
            logger.error("❌ Invalid Git URL format. Kripya valid Git repository URL daalein.")
            logger.info("   Example: https://github.com/username/docs.git")
            continue
        break
        
    return source_url, docs_url

def force_remove_readonly(func, path, exc_info):
    """
    Force remove readonly files/directories.
    """
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
        func(path)
    except Exception as e:
        logger.warning(f"Could not remove {path}: {e}")

def kill_git_processes():
    """
    Kill any running Git processes that might be holding locks.
    """
    try:
        if os.name == 'nt':
            subprocess.run(['taskkill', '/f', '/im', 'git.exe'], capture_output=True, check=False)
        else:
            subprocess.run(['pkill', '-f', 'git'], capture_output=True, check=False)
    except Exception:
        pass

def robust_rmtree(path, max_retries=10, retry_delay=2):
    """
    Robust directory removal with multiple strategies and comprehensive error handling.
    """
    if not os.path.exists(path):
        logger.info(f"Path {path} pehle se hi maujood nahi hai, cleanup skip kiya jaa raha hai.")
        return True
    
    logger.info(f"Directory hatane ki koshish: {path}")
    kill_git_processes()
    time.sleep(1)
    
    for attempt in range(max_retries):
        try:
            gc.collect()
            
            # Kill any git processes that might be holding locks
            if attempt > 0:
                kill_git_processes()
                time.sleep(1)
            
            # Method 1: Try with onerror callback first
            if attempt < 3:
                shutil.rmtree(path, onerror=force_remove_readonly)
                logger.info(f"Directory safaltapoorvak hatayi gayi: {path}")
                return True
            
            # Method 2: Manually change permissions then delete
            elif attempt < 6:
                logger.info(f"Attempt {attempt + 1}: Manually fixing permissions...")
                
                # Recursively make all files and directories writable
                for root, dirs, files in os.walk(path, topdown=False):
                    # Handle files
                    for name in files:
                        file_path = os.path.join(root, name)
                        try:
                            # Remove read-only attribute
                            os.chmod(file_path, stat.S_IWRITE | stat.S_IREAD)
                            # Try to remove hidden/system attributes on Windows
                            if os.name == 'nt':
                                subprocess.run(['attrib', '-H', '-S', '-R', file_path], 
                                             capture_output=True, check=False)
                        except Exception:
                            pass
                    
                    # Handle directories
                    for name in dirs:
                        dir_path = os.path.join(root, name)
                        try:
                            os.chmod(dir_path, stat.S_IWRITE | stat.S_IREAD | stat.S_IEXEC)
                            if os.name == 'nt':
                                subprocess.run(['attrib', '-H', '-S', '-R', dir_path], 
                                             capture_output=True, check=False)
                        except Exception:
                            pass
                
                # Now try to remove
                shutil.rmtree(path, ignore_errors=False)
                logger.info(f"Directory safaltapoorvak hatayi gayi: {path}")
                return True
                
            # Method 3: Use system commands as last resort
            else:
                logger.warning(f"Attempt {attempt + 1}: Using system commands...")
                try:
                    if os.name == 'nt':  # Windows
                        # Use rmdir with force flag
                        result = subprocess.run(['rmdir', '/s', '/q', str(path)], 
                                              capture_output=True, text=True, check=False)
                        if result.returncode == 0:
                            logger.info(f"Successfully removed directory using rmdir: {path}")
                            return True
                        else:
                            # Try rd command as alternative
                            result = subprocess.run(['rd', '/s', '/q', str(path)], 
                                                  capture_output=True, text=True, check=False)
                            if result.returncode == 0:
                                logger.info(f"Successfully removed directory using rd: {path}")
                                return True
                    else:  # Unix-like
                        result = subprocess.run(['rm', '-rf', str(path)], 
                                              capture_output=True, text=True, check=False)
                        if result.returncode == 0:
                            logger.info(f"Successfully removed directory using rm: {path}")
                            return True
                except Exception as e:
                    logger.warning(f"System command failed: {e}")
                
        except PermissionError as e:
            logger.warning(f"Cleanup attempt {attempt + 1}/{max_retries} failed with PermissionError: {e}")
        except OSError as e:
            logger.warning(f"Cleanup attempt {attempt + 1}/{max_retries} failed with OSError: {e}")
        except Exception as e:
            logger.warning(f"Cleanup attempt {attempt + 1}/{max_retries} failed with unexpected error: {e}")
        
        # Wait before retrying, with exponential backoff
        if attempt < max_retries - 1:
            wait_time = retry_delay * (2 ** min(attempt, 3))  # Cap at 16 seconds max
            logger.info(f"Retry se pehle {wait_time} seconds intezaar kiya jaa raha hai...")
            time.sleep(wait_time)
    
    # If we get here, all attempts failed
    logger.error(f"{max_retries} koshishon ke baad directory {path} delete nahi ho saki.")
    logger.error("You may need to manually delete this directory later.")
    return False

# def cleanup_temp_directories(final_state: DocumentationState):
    """
    Clean up temporary directories with comprehensive error handling.
    """
    cleanup_success = True
    
    # Clean up source temp directory
    temp_source_dir = final_state.temp_source_clone_dir
    if temp_source_dir and temp_source_dir.exists():
        logger.info("--- 🧹 Cleaning up temporary source directory ---")
        if not robust_rmtree(temp_source_dir):
            cleanup_success = False
    
    # Clean up docs temp directory
    temp_docs_dir = final_state.temp_docs_clone_dir
    if temp_docs_dir and temp_docs_dir.exists():
        logger.info("--- 🧹 Cleaning up temporary docs directory ---")
        if not robust_rmtree(temp_docs_dir):
            cleanup_success = False
    
    # Clean up parent directory if it exists and is empty
    if temp_source_dir and temp_source_dir.parent.exists():
        try:
            # Check if parent directory is empty
            if not any(temp_source_dir.parent.iterdir()):
                temp_source_dir.parent.rmdir()
                logger.info(f"Removed empty parent directory: {temp_source_dir.parent}")
        except Exception as e:
            logger.warning(f"Could not remove parent directory: {e}")
    
    if cleanup_success:
        logger.info("✅ All temporary directories cleaned up successfully.")
    else:
        logger.warning("⚠️  Some temporary directories could not be cleaned up automatically.")
    
    return cleanup_success

def run_pipeline(app, initial_state: DocumentationState) -> DocumentationState:
    """
    Runs one iteration of the graph and handles comprehensive cleanup.
    """
    logger.info("--- 🚀 Invoking LangGraph Workflow ---")
    
    final_state_obj = None
    try:
        # LangGraph can return a dictionary, so we reconstruct our state object
        final_state_dict = app.invoke(initial_state)
        final_state_obj = DocumentationState(**final_state_dict)
        
        if final_state_obj.error_message:
            logger.error(f"  [ERROR] Workflow failed: {final_state_obj.error_message}")
        else:
            logger.info("  [SUCCESS] Workflow iteration completed successfully.")
            
    except Exception as e:
        logger.error(f"  [CRITICAL ERROR] Workflow crashed: {e}")
        # If invoke fails, we use the initial state and set the error
        final_state_obj = initial_state
        final_state_obj.error_message = str(e)
    
    # # Always attempt cleanup, regardless of workflow success/failure
    # if final_state_obj:
    #     cleanup_temp_directories(final_state_obj)
    
    return final_state_obj

def main():
    """
    Main function with comprehensive error handling and URL-based input.
    """
    try:
        # Ensure polling_state.json exists
        state_file = Path("./polling_state.json")
        if not state_file.exists():
            state_file.write_text('{"last_commit_hash": null}')

        # User se repository URLs lein
        source_repo_url, docs_repo_url = get_repo_urls()
        
        # --- YAHAN BADLAAV HAI ---
        # Ab hum config se paths check karenge
        should_initialize = not (FAISS_INDEX_PATH.exists() and MAPPING_PATH.exists())

        if should_initialize:
            print("-" * 50)
            logger.info("Blueprint nahi mila. One-time setup shuru kiya jaa raha hai...")
            
            # Initialization ke liye temporary directories
            temp_init_dir = Path(f"./temp_init_{os.getpid()}")
            temp_source_path = temp_init_dir / "source"
            temp_docs_path = temp_init_dir / "docs"
            
            try:
                # Initialization ke liye repositories clone karein
                logger.info("One-time setup ke liye repositories clone ki jaa rahi hain...")
                if not git_operations.clone_repo(source_repo_url, temp_source_path):
                    raise Exception("Initialization ke liye source repo clone nahi ho saki.")
                if not git_operations.clone_repo(docs_repo_url, temp_docs_path):
                    raise Exception("Initialization ke liye docs repo clone nahi ho saki.")

                # Local paths ke saath function call karein
                create_initial_index_and_mapping(str(temp_source_path), str(temp_docs_path))
                
                logger.info("Initialization poora hua.")
                print("-" * 50)
            
            finally:
                # Temporary directories ko clean up karein
                logger.info("Initialization se temporary directories ko clean up kiya jaa raha hai...")
                if temp_init_dir.exists():
                    robust_rmtree(temp_init_dir)
        else:
            logger.info("Blueprint mil gaya. Agent seedhe shuru kiya jaa raha hai.")
        # --- BADLAAV KHATM ---
        
        # Build graph only once
        logger.info("--- 🔧 Building LangGraph workflow ---")
        app = build_graph()
        logger.info("--- ✅ Graph built successfully ---")

        # --- Initial Run ---
        logger.info("--- 🚀 Starting Initial Documentation Run ---")
        initial_state = DocumentationState(
            source_repo_url=source_repo_url,
            docs_repo_url=docs_repo_url
        )
        
        final_state = run_pipeline(app, initial_state)
        logger.info("--- ✅ Initial Documentation Generation Complete ---")
        
        # --- Continuous Polling Loop (Currently Disabled) ---
        # Uncomment below section to enable continuous polling mode
        """
        logger.info(f"--- 🔄 Starting Continuous Polling Mode (Interval: {POLLING_INTERVAL_SECONDS} seconds) ---")
        
        consecutive_errors = 0
        max_consecutive_errors = 5
        
        while True:
            try:
                # Create incremental update state
                incremental_state = DocumentationState(
                    source_repo_url=source_repo_url,
                    docs_repo_url=docs_repo_url,
                    is_incremental_update=True,
                    files_to_document={},
                    documentation_snippets={},
                    error_message=None,
                    commit_hash=None,
                    git_diff_content=None,
                    parsed_code_changes=[],
                    temp_source_clone_dir=None,
                    temp_docs_clone_dir=None
                )
                
                # Run incremental update pipeline
                result_state = run_pipeline(app, incremental_state)
                
                # Reset error counter on successful run
                if result_state and not result_state.error_message:
                    consecutive_errors = 0
                else:
                    consecutive_errors += 1
                    
                # If too many consecutive errors, increase polling interval
                if consecutive_errors >= max_consecutive_errors:
                    extended_interval = POLLING_INTERVAL_SECONDS * 3
                    logger.warning(f"Too many consecutive errors. Extending polling interval to {extended_interval} seconds.")
                    time.sleep(extended_interval)
                    consecutive_errors = 0  # Reset counter
                else:
                    logger.info(f"--- 😴 Sleeping for {POLLING_INTERVAL_SECONDS} seconds... Press Ctrl+C to stop. ---")
                    time.sleep(POLLING_INTERVAL_SECONDS)
                    
            except KeyboardInterrupt:
                logger.info("\n--- 🛑 User interrupted. Shutting down the agent. ---")
                break
            except Exception as e:
                consecutive_errors += 1
                logger.error(f"Unexpected error in polling loop: {e}")
                if consecutive_errors >= max_consecutive_errors:
                    logger.error("Too many consecutive errors. Shutting down.")
                    break
                time.sleep(POLLING_INTERVAL_SECONDS)
        """
        
    except KeyboardInterrupt:
        logger.info("\n--- 🛑 User interrupted during setup. Shutting down. ---")
    except Exception as e:
        logger.error(f"Critical error in main function: {e}")
        sys.exit(1)
    finally:
        logger.info("--- 👋 Agent shutdown complete. Goodbye! ---")

if __name__ == "__main__":
    main()
