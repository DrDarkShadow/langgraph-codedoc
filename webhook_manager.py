# webhook_manager.py
import os
import requests
from typing import Optional, List, Dict, Any
from log import logger
from settings import SettingsManager
import secrets


class WebhookManager:
    """Manages GitHub webhooks for the CodeDoc Updater."""

    def __init__(self):
        self.setting = SettingsManager.get_setting()
        self.github_pat = self.setting.project.github_pat.get_secret_value() if self.setting.project.github_pat else None
        self.webhook_url = self.setting.project.webhook_url
        self.webhook_secret = self.setting.project.webhook_secret.get_secret_value() if self.setting.project.webhook_secret else None

        if not self.webhook_secret:
            # Generate a secure random secret if not configured
            self.webhook_secret = secrets.token_hex(32)
            logger.warning(f"⚠️  No webhook secret configured. Generated temporary secret: {self.webhook_secret[:16]}...")
            logger.warning("   Add this to your GitHub webhook settings!")
        self.base_api_url = "https://api.github.com"
        
        if not self.github_pat:
            raise ValueError("GITHUB_PAT is not configured in settings.")

    def _get_headers(self) -> Dict[str, str]:
        """Returns the authorization headers for GitHub API requests."""
        return {
            "Authorization": f"token {self.github_pat}",
            "Accept": "application/vnd.github.v3+json",
        }

    def get_existing_webhooks(self, owner: str, repo: str) -> List[Dict[str, Any]]:
        """Fetches all existing webhooks for a repository."""
        url = f"{self.base_api_url}/repos/{owner}/{repo}/hooks"
        try:
            response = requests.get(url, headers=self._get_headers(), timeout=10)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            logger.error(f"Failed to fetch webhooks for {owner}/{repo}: {e}")
            return []

    def ensure_webhook_exists(self, owner: str, repo: str):
        """Checks if the webhook exists and creates it if not."""
        logger.info(f"Checking for existing webhooks in {owner}/{repo}...")
        existing_hooks = self.get_existing_webhooks(owner, repo)
        
        target_url = f"{self.webhook_url}/webhook"
        
        for hook in existing_hooks:
            if hook.get("config", {}).get("url") == target_url:
                logger.info(f"✅ Webhook already exists with URL: {target_url}")
                return

        logger.warning(f"Webhook not found. Creating a new one for {target_url}")
        self.create_webhook(owner, repo, target_url)

    def create_webhook(self, owner: str, repo: str, webhook_url: str):
        """Creates a new webhook for the repository."""
        url = f"{self.base_api_url}/repos/{owner}/{repo}/hooks"
        payload = {
            "name": "web",
            "active": True,
            "events": ["push"],
            "config": {
                "url": webhook_url,
                "content_type": "json",
                "secret": self.webhook_secret,
                "insecure_ssl": "0" 
            },
        }
        
        try:
            response = requests.post(url, headers=self._get_headers(), json=payload, timeout=10)
            response.raise_for_status()
            logger.success(f"🚀 Successfully created webhook for {owner}/{repo}")
        except requests.RequestException as e:
            logger.error(f"❌ Failed to create webhook: {e.response.text if e.response else e}")
