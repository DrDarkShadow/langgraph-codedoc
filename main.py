# main.py
from __future__ import annotations
from importlib import metadata
from pathlib import Path
import click
from pydantic import ValidationError
from dotenv import load_dotenv
import subprocess
import time
import atexit
import threading
from typing import TYPE_CHECKING, Optional, Any
if TYPE_CHECKING:
    pass
import os
from doc_meta_info import DocItem, MetaInfo
from log import logger, setup_logger
from settings import SettingsManager, LogLevel
from utils.meta_info_utils import delete_fake_files, make_fake_files
from project_manager import ProjectManager
from monitoring_service import MonitoringService
from webhook_manager import WebhookManager

try:
    version_number = metadata.version("repoagent")
except metadata.PackageNotFoundError:
    version_number = "0.0.0"


@click.group()
@click.version_option(version_number)
def cli():
    """An LLM-Powered Framework for Repository-level Code Documentation Generation."""
    load_dotenv()


def handle_setting_error(e: ValidationError):
    """Handle configuration errors for settings."""
    # Output more detailed field missing information, distinguish with colors
    for error in e.errors():
        field = error["loc"][-1]
        if error["type"] == "missing":
            message = click.style(
                f"Missing required field `{field}`. Please set the `{field}` environment variable.",
                fg="yellow",
            )
        else:
            message = click.style(error["msg"], fg="yellow")
        click.echo(message, err=True, color=True)

    # Use ClickException to exit the program gracefully
    raise click.ClickException(
        click.style(
            "Program terminated due to configuration errors.", fg="red", bold=True
        )
    )


@cli.command()
@click.option(
    "--model",
    "-m",
    default="gemini-2.0-flash-exp",
    show_default=True,
    help="Specifies the model to use for completion.",
    type=str,
)
@click.option(
    "--temperature",
    "-t",
    default=0.2,
    show_default=True,
    help="Sets the generation temperature for the model. Lower values make the model more deterministic.",
    type=float,
)
@click.option(
    "--request-timeout",
    "-r",
    default=60,
    show_default=True,
    help="Defines the timeout in seconds for the API request.",
    type=int,
)
@click.option(
    "--base-url",
    "-b",
    default="https://api.openai.com/v1",
    show_default=True,
    help="The base URL for the API calls.",
    type=str,
)
@click.option(
    "--hierarchy-path",
    "-hp",
    default=".project_doc_record",
    show_default=True,
    help="The name or path for the project hierarchy file, used to organize documentation structure.",
    type=str,
)
@click.option(
    "--markdown-docs-path",
    "-mdp",
    default="markdown_docs",
    show_default=True,
    help="The folder path where Markdown documentation will be stored or generated.",
    type=str,
)
@click.option(
    "--ignore-list",
    "-i",
    default="",
    help="A comma-separated list of files or directories to ignore during documentation generation.",
)
@click.option(
    "--language",
    "-l",
    default="English",
    show_default=True,
    help="The ISO 639 code or language name for the documentation. ",
    type=str,
)
@click.option(
    "--max-thread-count",
    "-mtc",
    default=4,
    show_default=True,
)
@click.option(
    "--log-level",
    "-ll",
    default="INFO",
    show_default=True,
    help="Sets the logging level (e.g., DEBUG, INFO, WARNING, ERROR, CRITICAL) for the application. Default is INFO.",
    type=click.Choice([level.value for level in LogLevel], case_sensitive=False),
)
@click.option(
    "--github-pat",
    envvar="GITHUB_PAT",
    help="GitHub Personal Access Token for pushing documentation. Can also be set via GITHUB_PAT environment variable.",
    type=str,
)
@click.option(
    "--print-hierarchy",
    "-pr",
    is_flag=True,
    show_default=True,
    default=False,
    help="If set, prints the hierarchy of the target repository when finished running the main task.",
)
@click.option(
    "--repo-path",
    "-rp",
    default=".",
    show_default=True,
    help="The path to the repository to be documented.",
    type=click.Path(exists=True, file_okay=False, dir_okay=True, readable=True, resolve_path=True),
)
def run(
    model,
    temperature,
    request_timeout,
    base_url,
    hierarchy_path,
    markdown_docs_path,
    ignore_list,
    language,
    max_thread_count,
    log_level,
    github_pat,
    print_hierarchy,
    repo_path,
):
    """Run the program with the specified parameters."""
    try:
        # Fetch and validate the settings using the SettingsManager
        setting = SettingsManager.get_setting()
        if not setting or not setting.project or not setting.project.source_url or not setting.project.docs_url:
            raise click.ClickException(
                click.style(
                    "Missing SOURCE_URL or DOCS_URL. Please set them in your .env file.",
                    fg="red",
                    bold=True,
                )
            )
        SettingsManager.initialize_with_params(
            target_repo=Path(repo_path),
            source_url=str(setting.project.source_url),
            docs_url=str(setting.project.docs_url),
            github_pat=github_pat,
            hierarchy_name=hierarchy_path,
            markdown_docs_name=markdown_docs_path,
            ignore_list=[item.strip() for item in ignore_list.split(",") if item],
            language=language,
            log_level=log_level,
            model=model,
            temperature=temperature,
            max_thread_count=max_thread_count,
            key_path="ztr1-463311-d428636e7969.json",
            project_id="ztr1-463311",
            region="us-central1",
            webhook_url="https://mygithubhook.loca.lt",
            reference_docx_path=Path("templates/reference.docx"),
            webhook_secret=os.getenv("WEBHOOK_SECRET"),
        )
        setup_logger(log_level=log_level)
    except ValidationError as e:
        handle_setting_error(e)
        return

    # If settings are successful, run the task
    from runner import Runner
    runner = Runner()
    runner.run()
    logger.success("Documentation task completed.")
    if print_hierarchy:
        runner.meta_info.target_repo_hierarchical_tree.print_recursive()
        logger.success("Hierarchy printed.")


@cli.command()
def clean():
    delete_fake_files()
    logger.success("Fake files have been cleaned up.")


@cli.command()
def diff():
    """Check for changes and print which documents will be updated or generated."""
    try:
        # Fetch and validate the settings using the SettingsManager
        setting = SettingsManager.get_setting()
    except ValidationError as e:
        handle_setting_error(e)
        return
    from runner import Runner
    runner = Runner()
    if runner.meta_info.in_generation_process:  # If not in the generation process, start detecting changes
        click.echo("This command only supports pre-check")
        raise click.Abort()

    file_path_reflections, jump_files = make_fake_files()
    new_meta_info = MetaInfo.init_meta_info(file_path_reflections, jump_files)
    new_meta_info.load_doc_from_older_meta(runner.meta_info)
    delete_fake_files()

    DocItem.check_has_task(
        new_meta_info.target_repo_hierarchical_tree,
        ignore_list=setting.project.ignore_list,
    )
    if new_meta_info.target_repo_hierarchical_tree.has_task:
        click.echo("The following docs will be generated/updated:")
        new_meta_info.target_repo_hierarchical_tree.print_recursive(
            diff_status=True, ignore_list=setting.project.ignore_list
        )
    else:
        click.echo("No docs will be generated/updated, check your source-code update,")


@cli.command()
def monitor():
    """Monitors the repository for changes and updates documentation."""
    # --- Your existing setup logic ---
    project_manager = ProjectManager(repo_path=".")

    setting = SettingsManager.get_setting()
    # --------------------------------

    # --- New Webhook and Monitoring Logic ---
    try:
        # Extract owner and repo from source_url
        source_url = setting.project.source_url
        if not source_url:
            raise ValueError("source_url is not configured in settings.")
            
        parts = source_url.rstrip('.git').split('/')
        owner, repo = parts[-2], parts[-1]
        
        # Ensure the webhook is set up
        webhook_manager = WebhookManager()
        webhook_manager.ensure_webhook_exists(owner, repo)

        # Start the monitoring service in a background thread
        logger.info("Starting the monitoring service...")
        monitor_service = MonitoringService()
        
        # Running the service in a separate thread so the main app can continue
        monitor_thread = threading.Thread(target=monitor_service.start, daemon=True)
        monitor_thread.start()
        
        logger.success("✅ Monitoring service is running in the background.")

    except Exception as e:
        logger.error(f"❌ Failed to set up webhook or start monitoring: {e}")
        # Decide if you want to exit or continue without monitoring
        return

    # The rest of your application can run here.
    # For this example, we'll just wait for user input to keep it alive.
    try:
        while True:
            print("\nApplication is running. Press Ctrl+C to exit.")
            time.sleep(3600)
    except KeyboardInterrupt:
        logger.info("Shutting down the application.")


if __name__ == "__main__":
    cli()
