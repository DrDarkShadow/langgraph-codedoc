# code/agents/git_manager_agent.py
from typing import Dict, Optional, TypedDict, Any
import time
import git
import tempfile
import shutil
from pathlib import Path
from change_detector import ChangeDetector
from doc_meta_info import MetaInfo
from log import logger
from settings import SettingsManager
from utils.meta_info_utils import delete_fake_files

class State(TypedDict):
    meta_info: MetaInfo
    in_generation_process: bool
    document_version: str
    task_manager: Optional[Dict]
    changes: dict
    unstaged_files: list

class GitManagerAgent:
    def __init__(self, change_detector: Optional[ChangeDetector] = None):
        self.change_detector = change_detector

    def clone_repo(self, repo_url: str, target_dir: Optional[str] = None) -> Path:
        if target_dir:
            clone_dir = Path(target_dir)
        else:
            clone_dir = Path(tempfile.mkdtemp())

        if (clone_dir / ".git").exists():
            logger.info(f"Repository already exists in {clone_dir}. Pulling latest changes.")
            repo = git.Repo(clone_dir)
            repo.remotes.origin.pull()
        else:
            logger.info(f"Cloning repository from {repo_url} to {clone_dir}.")
            git.Repo.clone_from(repo_url, str(clone_dir))
            
        return clone_dir

    def push_docs(self, docs_url: str, docs_path: Path, commit_message: str = "Update documentation"):
        setting = SettingsManager.get_setting()
        github_pat = setting.project.github_pat.get_secret_value() if setting.project.github_pat else None

        if github_pat:
            repo_url = docs_url.replace("https://", f"https://{github_pat}@")
        else:
            repo_url = docs_url

        # Use a parallel directory for the docs repo clone
        docs_repo_path = docs_path.parent.parent / "docs_repo"

        # If the directory exists but is not a git repo, remove it to start fresh.
        if docs_repo_path.exists() and not (docs_repo_path / ".git").exists():
            logger.info(f"Directory {docs_repo_path} exists but is not a git repository. Removing it.")
            shutil.rmtree(docs_repo_path)

        # Clone or pull the docs repo
        if docs_repo_path.exists() and (docs_repo_path / ".git").exists():
            logger.info(f"Docs repository already exists in {docs_repo_path}. Pulling latest changes.")
            repo = git.Repo(docs_repo_path)
            try:
                repo.remotes.origin.pull()
            except git.GitCommandError as e:
                if "fatal: refusing to merge unrelated histories" in str(e):
                    logger.warning("Unrelated histories detected. Fetching and resetting to remote state.")
                    repo.remotes.origin.fetch()
                    repo.git.reset("--hard", "origin/main") # or the name of your default branch
                else:
                    raise
        else:
            logger.info(f"Cloning docs repo from {docs_url} to {docs_repo_path}")
            repo = git.Repo.clone_from(repo_url, str(docs_repo_path))

        # The documentation is already in the correct location, so we just need to commit and push
        repo.git.add(A=True)
        if repo.is_dirty(untracked_files=True):
            logger.info("Committing changes...")
            repo.index.commit(commit_message)
            logger.info("Pushing changes to remote...")
            repo.remotes.origin.push()
            logger.success("Successfully pushed documentation to the repository.")
        else:
            logger.info("No changes to push.")
        return repo

    def manage_git(self, state: State) -> dict:
        logger.info("GitManagerAgent: Managing git operations.")
        delete_fake_files()
        time.sleep(1)
        if self.change_detector:
            git_add_result = self.change_detector.add_unstaged_files()
            if len(git_add_result) > 0:
                logger.info(
                    f"Added {[file for file in git_add_result]} to the staging area."
                )
            return {"unstaged_files": git_add_result}
        return {"unstaged_files": []}
