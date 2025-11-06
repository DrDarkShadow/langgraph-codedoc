# settings.py
from __future__ import annotations
from enum import Enum
from typing import Optional

# from iso639 import Language, LanguageNotFoundError
from pydantic import (
    DirectoryPath,
    Field,
    HttpUrl,
    PositiveFloat,
    PositiveInt,
    SecretStr,
    field_validator,
)
from pydantic_settings import BaseSettings
from pathlib import Path


class LogLevel(str, Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class ProjectSettings(BaseSettings):
    target_repo: Optional[DirectoryPath] = None  # type: ignore
    source_url: Optional[str] = None
    docs_url: Optional[str] = None
    github_pat: Optional[SecretStr] = None
    webhook_secret: Optional[SecretStr] = None
    webhook_url: Optional[HttpUrl] = None
    hierarchy_name: str = ".project_doc_record"
    markdown_docs_name: str = "docs_repo"
    ignore_list: list[str] = []
    language: str = "English"
    max_thread_count: PositiveInt = 4
    log_level: LogLevel = LogLevel.INFO

    # --- NEW AND RENAMED SETTINGS ---
    # Time in seconds for the poller to check if the webhook is online.
    health_check_interval: PositiveInt = 60  # Check health every 1 minute

    # Time in seconds for the poller to check for new commits (only when webhook is down).
    commit_poll_interval: PositiveInt = 300 # Check for commits every 5 minutes
    
    failure_threshold: PositiveInt = 3
    health_check_url: str = "https://mygithubhook.loca.lt/health"
    reference_docx_path: Optional[Path] = None
    # ---------------------------------
    
    @field_validator("language")
    @classmethod
    def validate_language_code(cls, v: str) -> str:
        return v

    @field_validator("log_level", mode="before")
    @classmethod
    def set_log_level(cls, v: str) -> LogLevel:
        if isinstance(v, str):
            v = v.upper()  # Convert input to uppercase
        if (
            v in LogLevel._value2member_map_
        ):  # Check if the converted value is in enum members
            return LogLevel(v)
        raise ValueError(f"Invalid log level: {v}")


class VertexAISettings(BaseSettings):
    key_path: str = "ztr1-463311-d428636e7969.json"
    project_id: str = "ztr1-463311"
    region: str = "us-central1"
    model: str = "gemini-2.5-pro"
    temperature: PositiveFloat = 0.2

class Setting(BaseSettings):
    project: ProjectSettings = {}  # type: ignore
    vertex_ai: VertexAISettings = {}  # type: ignore


class SettingsManager:
    _setting_instance: Optional[Setting] = (
        None  # Private class attribute, initially None
    )

    @classmethod
    def get_setting(cls) -> Setting:
        if cls._setting_instance is None:
            cls._setting_instance = Setting()
        return cls._setting_instance

    @classmethod
    def initialize_with_params(
        cls,
        target_repo: Path,
        source_url: str,
        docs_url: str,
        github_pat: Optional[str],
        webhook_url: Optional[str],
        markdown_docs_name: str,
        hierarchy_name: str,
        ignore_list: list[str],
        language: str,
        max_thread_count: int,
        log_level: str,
        model: str,
        temperature: float,
        key_path: str,
        project_id: str,
        region: str,
        reference_docx_path: Optional[Path] = None,
        webhook_secret: Optional[str] = None,
    ):
        project_settings = ProjectSettings(
            target_repo=target_repo,
            source_url=source_url,
            docs_url=docs_url,
            github_pat=SecretStr(github_pat) if github_pat else None,
            webhook_secret=SecretStr(webhook_secret) if webhook_secret else None,
            webhook_url=HttpUrl(webhook_url) if webhook_url else None,
            hierarchy_name=hierarchy_name,
            markdown_docs_name=markdown_docs_name,
            ignore_list=ignore_list,
            language=language,
            max_thread_count=max_thread_count,
            log_level=LogLevel(log_level),
            reference_docx_path=reference_docx_path,
        )

        vertex_ai_settings = VertexAISettings(
            model=model,
            temperature=temperature,
            key_path=key_path,
            project_id=project_id,
            region=region,
        )

        cls._setting_instance = Setting(
            project=project_settings,
            vertex_ai=vertex_ai_settings,
        )


if __name__ == "__main__":
    setting = SettingsManager.get_setting()
    print(setting.model_dump())
