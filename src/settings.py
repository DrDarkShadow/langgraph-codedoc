import os
from typing import Optional
from pathlib import Path
from dotenv import load_dotenv

# .env file se environment variables load karna
load_dotenv()

class Settings:
    """
    Centralized settings for the CodeDoc Updater Agent.
    """
    # --- API Keys & Tracing ---
    LANGCHAIN_TRACING_V2: str = os.getenv("LANGCHAIN_TRACING_V2", "true")
    LANGCHAIN_API_KEY: Optional[str] = os.getenv("LANGCHAIN_API_KEY")
    LANGCHAIN_PROJECT: str = os.getenv("LANGCHAIN_PROJECT", "CodeDoc Updater")
    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY")

    # --- Polling Configuration ---
    POLLING_INTERVAL_SECONDS: int = 200  # Har 5 minute mein check karega

    # --- File Filtering ---
    # RepoAgent ki tarah, hum ignore patterns bhi daal sakte hain
    CODE_EXTENSIONS: set = {
        '.py', '.js', '.java', '.go', '.cpp', '.c', '.h', '.hpp', 
        '.ts', '.tsx', '.rb', '.php', '.cs', '.swift', '.kt', '.rs'
    }
    IGNORE_PATTERNS: list = [
        '*.lock', '*.log', '.git/', 'node_modules/', 'dist/', 'build/'
    ]

    # --- LLM Configuration ---
    LLM_MODEL_NAME: str = "gemini-2.5-pro"
    LLM_TEMPERATURE: float = 0.7
    LLM_MAX_OUTPUT_TOKENS: int = 4096

    # --- Paths ---
    # Temporary directory ke liye base path
    TEMP_DIR_BASE: Path = Path("./temp_runs")

# Settings ka ek instance banayein taaki poore project mein use ho sake
settings = Settings()

# Check for essential keys
if not settings.LANGCHAIN_API_KEY:
    print("Warning: LANGCHAIN_API_KEY is not set. Tracing will be disabled.")
if not settings.GEMINI_API_KEY:
    raise ValueError("Error: GEMINI_API_KEY is not set in the .env file. The application cannot start.")
