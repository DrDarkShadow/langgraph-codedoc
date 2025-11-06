# webhook_handler.py - Enhanced with Polling Integration
import hashlib
import hmac
import json
import requests
import threading
from pathlib import Path
from typing import Optional
import multiprocessing
import time
from flask import Flask, request, jsonify
from log import logger
from settings import SettingsManager

# Task definition
RUN_DOCS_TASK = "RUN_DOCUMENTATION_PIPELINE"

class WebhookHandler:
    """
    Production-grade webhook handler with health check support for polling fallback.
    """
    def __init__(self, task_queue: multiprocessing.Queue):
        self.app = Flask(__name__)
        self.task_queue = task_queue
        
        # Load settings
        setting = SettingsManager.get_setting()
        self.webhook_secret = setting.project.webhook_secret.get_secret_value() if setting.project.webhook_secret else None
        self.port = 5000
        self.host = '0.0.0.0'
        
        self._server_thread = None
        self._is_healthy = True  # Health status flag

        # Register routes
        self.app.route('/webhook', methods=['POST'])(self.handle_webhook)
        self.app.route('/health', methods=['GET'])(self.health_check)

    def verify_signature(self, data, signature):
        """Verify GitHub webhook signature."""
        if not self.webhook_secret:  # Changed from self.secret
            logger.warning("Webhook secret not configured. Skipping signature verification.")
            return True
        
        if not signature or not signature.startswith('sha256='):
            logger.error("Invalid or missing signature header")
            return False
            
        expected_signature = 'sha256=' + hmac.new(
            self.webhook_secret.encode('utf-8'),  # Changed from self.secret
            data,
            hashlib.sha256
        ).hexdigest()
        
        is_valid = hmac.compare_digest(expected_signature, signature)
        
        if not is_valid:
            logger.warning(f"Signature mismatch! Expected signature does not match received signature.")
        
        return is_valid

    def handle_webhook(self):
        """Handle incoming webhook requests from GitHub."""
        signature = request.headers.get('X-Hub-Signature-256')
        
        if not self.verify_signature(request.data, signature):
            logger.warning("Invalid signature on webhook request")
            return jsonify({'error': 'Invalid signature'}), 403

        event_type = request.headers.get('X-GitHub-Event')
        
        if event_type == 'push':
            logger.info("Valid push event received. Queuing documentation task.")
            try:
                payload = request.get_json()
                # Extract commit info for logging
                commits = payload.get('commits', [])
                repo_name = payload.get('repository', {}).get('full_name', 'unknown')
                
                logger.info(f"Push event for {repo_name} with {len(commits)} commits")
                
                self.task_queue.put({
                    'type': RUN_DOCS_TASK,
                    'source': 'webhook',
                    'payload': payload
                })
                
                return jsonify({'status': 'accepted'}), 202
                
            except Exception as e:
                logger.error(f"Failed to process webhook: {e}", exc_info=True)
                return jsonify({'error': 'Internal server error'}), 500
            
        elif event_type == 'ping':
            logger.info("Ping event received from GitHub")
            return jsonify({'status': 'pong'}), 200
        
        else:
            logger.info(f"Ignoring event type: {event_type}")
            return jsonify({'status': 'ignored'}), 200

    def health_check(self):
        """Health check endpoint for polling fallback system."""
        if self._is_healthy:
            return jsonify({'status': 'healthy', 'service': 'webhook_handler'}), 200
        else:
            return jsonify({'status': 'unhealthy'}), 503

    def start(self):
        """Start Flask server in a daemon thread."""
        logger.info(f"Starting webhook server on {self.host}:{self.port}")
        
        self._server_thread = threading.Thread(
            target=lambda: self.app.run(host=self.host, port=self.port, threaded=True)
        )
        self._server_thread.daemon = True
        self._server_thread.start()
        
        logger.info("Webhook handler started successfully")

    def stop(self):
        """Stop the webhook server."""
        logger.info("Webhook server will terminate with main process")
        self._is_healthy = False


class PollerService:
    """
    Polling fallback service that monitors webhook health and takes over if needed.
    """
    def __init__(self, task_queue: multiprocessing.Queue):
        self.task_queue = task_queue
        self.setting = SettingsManager.get_setting()
        
        # --- UPDATE THESE LINES ---
        # Configuration
        self.health_check_interval = self.setting.project.health_check_interval
        self.commit_poll_interval = self.setting.project.commit_poll_interval
        self.health_check_url = self.setting.project.health_check_url
        self.failure_threshold = self.setting.project.failure_threshold
        self.github_pat = self.setting.project.github_pat.get_secret_value() if self.setting.project.github_pat else None
        # ---------------------------
        self.monitored_repos = self._parse_monitored_repos()
        
        # State
        self.last_commit_hashes = {}  # <-- Add this line to track commits
        self.webhook_healthy = True
        self.failure_count = 0
        self._running = False
        self._thread = None

    def _parse_monitored_repos(self):
        """Parse monitored repositories from settings."""
        repos = []
        source_url = self.setting.project.source_url
        
        if source_url:
            # Extract owner/repo from URL
            parts = source_url.rstrip('.git').split('/')
            if len(parts) >= 2:
                repos.append({
                    'owner': parts[-2],
                    'repo': parts[-1],
                    'url': source_url
                })
        
        return repos

    def check_webhook_health(self) -> bool:
        """Check if webhook server is responding."""
        try:
            import requests
            response = requests.get(self.health_check_url, timeout=5)
            return response.status_code == 200 and response.json().get('status') == 'healthy'
        except Exception as e:
            logger.warning(f"Webhook health check failed: {e}")
            return False

    def get_latest_commit(self, owner: str, repo: str) -> Optional[str]:
        """Fetch the latest commit SHA for a given repository."""
        api_url = f"https://api.github.com/repos/{owner}/{repo}/commits"
        headers = {
            "Accept": "application/vnd.github.v3+json",
        }
        if self.github_pat:
            headers["Authorization"] = f"token {self.github_pat}"

        try:
            response = requests.get(api_url, headers=headers, params={'per_page': 1}, timeout=10)
            response.raise_for_status()
            commits = response.json()
            if commits:
                return commits[0]['sha']
        except requests.RequestException as e:
            logger.error(f"Failed to fetch latest commit for {owner}/{repo}: {e}")
        return None
    
    def poll_for_changes(self):
        """Check monitored repositories for new commits."""
        logger.info("Polling repositories for changes...")
        
        for repo_info in self.monitored_repos:
            owner, repo = repo_info['owner'], repo_info['repo']
            repo_full_name = f"{owner}/{repo}"
            
            try:
                logger.debug(f"Checking {repo_full_name} for new commits.")
                latest_commit_sha = self.get_latest_commit(owner, repo)

                if latest_commit_sha:
                    last_seen_sha = self.last_commit_hashes.get(repo_full_name)

                    if not last_seen_sha:
                        # First time checking, just store the commit hash
                        self.last_commit_hashes[repo_full_name] = latest_commit_sha
                        logger.info(f"Initialized latest commit for {repo_full_name} to {latest_commit_sha[:7]}")
                    elif latest_commit_sha != last_seen_sha:
                        logger.info(f"New commit detected for {repo_full_name}: {latest_commit_sha[:7]}. Queuing task.")
                        self.last_commit_hashes[repo_full_name] = latest_commit_sha
                        
                        # Queue a documentation task
                        self.task_queue.put({
                            'type': RUN_DOCS_TASK,
                            'source': 'poller',
                            'repo_info': repo_info,
                            'commit_sha': latest_commit_sha
                        })
                    else:
                        logger.debug(f"No new commits for {repo_full_name}. Current SHA: {latest_commit_sha[:7]}")

            except Exception as e:
                logger.error(f"Error polling {repo_info}: {e}")


    def run(self):
        """Main polling loop with webhook health monitoring."""
        self._running = True
        logger.info("Poller service started")
        
        while self._running:
            try:
                sleep_duration = self.health_check_interval # Default to ping time

                if self.webhook_healthy:
                    # STANDBY MODE: Just monitor webhook health
                    if not self.check_webhook_health():
                        self.failure_count += 1
                        logger.warning(f"Webhook health check failed ({self.failure_count}/{self.failure_threshold})")
                        if self.failure_count >= self.failure_threshold:
                            logger.error("Webhook failure threshold reached! Activating polling mode.")
                            self.webhook_healthy = False
                    else:
                        self.failure_count = 0
                        logger.debug("Webhook healthy, staying in standby mode")
                
                else: # Webhook is down
                    # ACTIVE MODE: Poll for changes
                    sleep_duration = self.commit_poll_interval # Switch to poll time
                    logger.info("Active polling mode - checking for changes")
                    self.poll_for_changes()
                    
                    # Check if webhook recovered
                    if self.check_webhook_health():
                        logger.info("Webhook recovered! Returning to standby mode.")
                        self.webhook_healthy = True
                        self.failure_count = 0
                
                time.sleep(sleep_duration)
                
            except Exception as e:
                logger.error(f"Error in polling loop: {e}", exc_info=True)
                time.sleep(self.health_check_interval) # Default to shorter interval on error

    def start(self):
        """Start poller in background thread."""
        if not self._thread or not self._thread.is_alive():
            self._thread = threading.Thread(target=self.run, daemon=True)
            self._thread.start()
            logger.info("Poller service thread started")

    def stop(self):
        """Stop the poller."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        logger.info("Poller service stopped")
