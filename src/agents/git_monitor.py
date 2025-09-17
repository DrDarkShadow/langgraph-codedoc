from src.utils.logger import logger
from typing import Dict, Optional
from pathlib import Path
import json

from src.graph.state import DocumentationState
from src.tools import git_operations


def get_last_processed_commit(state_file: Path) -> Optional[str]:
    """Manages the last processed commit hash."""
    if not state_file.exists():
        return None
    return json.loads(state_file.read_text())["last_commit_hash"]

def save_last_processed_commit(state_file: Path, commit_hash: str):
    state_file.write_text(json.dumps({"last_commit_hash": commit_hash}))

def git_monitor(state: DocumentationState) -> Dict:
    """
    LangGraph node for incremental updates.
    1. Fetches the last processed commit.
    2. Gets the latest commit hash.
    3. Calculates the git diff between them.
    """
    logger.info("--- 👁️ Starting Git Monitor Node (Incremental Update) ---")
    repo_path = state.temp_source_clone_dir

    if not repo_path:
        return {"error_message": "Repository path not found in state."}
    
    # State file to remember the last commit
    # Store it in the project root to persist between runs
    state_file = Path("./polling_state.json")
    
    # 1. Purana commit hash nikalein
    old_commit = get_last_processed_commit(state_file)
    
    # 2. Naya (latest) commit hash nikalein
    latest_commit = git_operations.get_latest_commit(repo_path)
    
    if not latest_commit:
        return {"error_message": "Could not determine the latest commit hash."}
        
    if old_commit == latest_commit:
        logger.info("  [INFO] No new commits found. Nothing to update.")
        # We can end the graph here if there are no changes
        return {"git_diff_content": None} # No diff
        
    # Agar old_commit nahi hai (pehli incremental run), toh hum bas pichle commit se compare karenge
    if not old_commit:
        old_commit = "HEAD~1"
        
    logger.info(f"  [DIFF] Comparing commits from {old_commit} to {latest_commit}")

    # 3. Dono ke beech ka diff nikalein
    diff_content = git_operations.get_git_diff(repo_path, old_commit, latest_commit)
    
    if diff_content is None:
        return {"error_message": "Failed to get git diff."}
    
    # 4. Naye commit ko state file mein save karein taaki agli baar use ho
    save_last_processed_commit(state_file, latest_commit)
    
    return {
        "commit_hash": latest_commit,
        "git_diff_content": diff_content
    }
