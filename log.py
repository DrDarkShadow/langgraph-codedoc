# repo_agent/log.py
import inspect
import logging
import sys
from pathlib import Path
from loguru import logger

# --- Default Logger Configuration ---
# Initialize logger with colors enabled.
logger = logger.opt(colors=True)

class InterceptHandler(logging.Handler):
    """
    Custom logging handler to intercept standard logging messages and redirect them to Loguru.
    This allows libraries that use the standard `logging` module to have their output
    captured and formatted by Loguru.
    """
    def emit(self, record: logging.LogRecord) -> None:
        # Get corresponding Loguru level if it exists
        try:
            level = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        # Find the caller frame to get accurate file/line number
        frame, depth = inspect.currentframe(), 0
        while frame and (depth == 0 or frame.f_code.co_filename == logging.__file__):
            frame = frame.f_back
            depth += 1

        # Log the message using Loguru, preserving exception info
        logger.opt(depth=depth, exception=record.exc_info).log(
            level, record.getMessage()
        )

def setup_logger(log_level: str = "INFO", log_dir: Path = Path("logs")):
    """
    Configures the Loguru logger with console and file outputs, and integrates it
    with the standard Python logging module.

    Args:
        log_level (str): The minimum log level for the console output (e.g., "DEBUG", "INFO").
        log_dir (Path): The directory where log files will be stored.
    """
    # Ensure the log directory exists
    log_dir.mkdir(parents=True, exist_ok=True)

    # Define log formats
    console_format = (
        "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
        "<level>{level: <8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>"
    )
    file_format = (
        "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}"
    )

    # Remove default handler and configure new ones
    logger.remove()

    # Console handler
    logger.add(
        sys.stderr,
        level=log_level.upper(),
        format=console_format,
        colorize=True,
        enqueue=True,  # Make logging thread-safe
        backtrace=False,
        diagnose=False,
    )

    # General file handler (rotating)
    logger.add(
        log_dir / "app.log",
        level="DEBUG",  # Log all debug messages and above to the file
        format=file_format,
        rotation="10 MB",  # Rotate file when it reaches 10 MB
        retention="7 days",  # Keep logs for 7 days
        compression="zip",
        enqueue=True,
        encoding="utf-8",
    )

    # Error-specific file handler
    logger.add(
        log_dir / "error.log",
        level="ERROR",  # Only log errors and critical messages
        format=file_format,
        rotation="10 MB",
        retention="30 days",
        compression="zip",
        enqueue=True,
        encoding="utf-8",
    )

    # Intercept standard logging to redirect to Loguru
    logging.basicConfig(handlers=[InterceptHandler()], level=0, force=True)

    logger.info(f"Logger initialized. Console level: {log_level.upper()}, Log directory: '{log_dir}'")

# --- Legacy function for compatibility ---
def set_logger_level_from_config(log_level):
    """
    A wrapper around setup_logger for backward compatibility.
    It is recommended to use setup_logger directly in new code.
    """
    setup_logger(log_level=log_level)

# Initialize logger with default settings when the module is imported
setup_logger()
