import subprocess
from src.utils.logger import logger
from pathlib import Path
from typing import Optional

"""Utilities for interacting with Git."""

def clone_repo(repo_url: str, local_path: Path) -> bool:
    """
    Clones a Git repository to a specified local path.
    
    Args:
        repo_url: The URL of the repository to clone.
        local_path: The local directory to clone into.
        
    Returns:
        True if cloning was successful, False otherwise.
    """
    if local_path.exists():
        logger.warning(f"Directory {local_path} already exists. Skipping clone.")
        return True
    try:
        logger.info(f"Cloning repository from {repo_url} to {local_path}...")
        subprocess.run(
            ['git', 'clone', repo_url, str(local_path)],
            check=True,
            capture_output=True,
            text=True
        )
        logger.info(f"Successfully cloned {repo_url}.")
        return True
    except subprocess.CalledProcessError as e:
        logger.error(f"Failed to clone repository: {repo_url}")
        logger.error(f"Git Error: {e.stderr}")
        return False

def get_git_diff(repo_path: Path, old_commit: str, new_commit: str) -> Optional[str]:
    """
    Gets the git diff between two commits.
    
    Args:
        repo_path: Path to the local repository.
        old_commit: The starting commit hash.
        new_commit: The ending commit hash.
        
    Returns:
        The git diff as a string, or None if an error occurs.
    """
    try:
        logger.info(f"Getting git diff between {old_commit} and {new_commit} in {repo_path}...")
        result = subprocess.run(
            ['git', '-C', str(repo_path), 'diff', old_commit, new_commit],
            check=True,
            capture_output=True,
            text=True
        )
        logger.info("Successfully retrieved git diff.")
        return result.stdout
    except subprocess.CalledProcessError as e:
        logger.error(f"Failed to get git diff: {e.stderr}")
        return None

def get_latest_commit(repo_path: Path) -> Optional[str]:
    """Gets the hash of the latest commit (HEAD)."""
    try:
        result = subprocess.run(
            ['git', '-C', str(repo_path), 'rev-parse', 'HEAD'],
            check=True, capture_output=True, text=True
        )
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        logger.error(f"Failed to get latest commit hash: {e.stderr}")
        return None
    

def get_file_content_from_commit(repo_path: Path, commit_hash: str, file_path: str) -> Optional[str]:
    """Gets the content of a specific file from a specific commit."""
    try:
        result = subprocess.run(
            ['git', '-C', str(repo_path), 'show', f'{commit_hash}:{file_path}'],
            check=True, capture_output=True, text=True, encoding='utf-8'
        )
        return result.stdout
    except (subprocess.CalledProcessError, UnicodeDecodeError) as e:
        logger.warning(f"Could not get content of '{file_path}' from commit '{commit_hash}'. Error: {e}")
        return None

def commit_and_push_changes(repo_path: Path, commit_message: str):
    """
    Adds all changes, commits them, and pushes to the remote repository.
    
    Args:
        repo_path: Path to the local repository.
        commit_message: The message for the commit.
    """
    try:
        logger.info(f"Committing changes in {repo_path}...")
        # Add all changes (including new, modified, and deleted files)
        subprocess.run(['git', '-C', str(repo_path), 'add', '-A'], check=True)
        
        # Commit with the given message
        subprocess.run(['git', '-C', str(repo_path), 'commit', '-m', commit_message], check=True)
        
        # Push to the origin
        subprocess.run(['git', '-C', str(repo_path), 'push'], check=True)
        logger.info("Successfully committed and pushed changes.")
        
    except subprocess.CalledProcessError as e:
        logger.error(f"Git commit and push failed: {e.stderr}")
        # Handle cases where there's nothing to commit
        if "nothing to commit" in e.stderr:
            logger.warning("No changes to commit.")
        else:
            raise e
