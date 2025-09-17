import logging
import logging.handlers
import sys
import os
import platform
from pathlib import Path
from typing import Optional, Union
import threading
import time
from datetime import datetime

class UnicodeStreamHandler(logging.StreamHandler):
    """Custom stream handler that properly handles Unicode characters including emojis."""
    
    def __init__(self, stream=None):
        super().__init__(stream)
        self._setup_stream()
    
    def _setup_stream(self):
        """Setup stream with proper Unicode support."""
        if self.stream is None:
            self.stream = sys.stdout
        
        # For Windows, ensure we're using UTF-8
        if platform.system() == "Windows":
            try:
                # Try to reconfigure stdout to use UTF-8
                if hasattr(self.stream, 'reconfigure'):
                    self.stream.reconfigure(encoding='utf-8')
                elif hasattr(self.stream, 'buffer'):
                    import io
                    self.stream = io.TextIOWrapper(
                        self.stream.buffer,
                        encoding='utf-8',
                        errors='replace',
                        newline=None,
                        line_buffering=True
                    )
            except (AttributeError, OSError):
                # Fallback - stream will handle as best as possible
                pass
    
    def emit(self, record):
        """Emit a record with proper Unicode handling."""
        try:
            msg = self.format(record)
            # Ensure the message can be encoded/decoded properly
            if isinstance(msg, bytes):
                msg = msg.decode('utf-8', errors='replace')
            
            stream = self.stream
            stream.write(msg + self.terminator)
            self.flush()
        except UnicodeEncodeError:
            # Fallback: replace problematic characters
            try:
                msg = self.format(record)
                if isinstance(msg, str):
                    msg = msg.encode('utf-8', errors='replace').decode('utf-8')
                stream = self.stream
                stream.write(msg + self.terminator)
                self.flush()
            except Exception:
                self.handleError(record)
        except Exception:
            self.handleError(record)

class ColoredFormatter(logging.Formatter):
    """Colored formatter for console output with emoji support."""
    
    # ANSI color codes
    COLORS = {
        'DEBUG': '\033[36m',      # Cyan
        'INFO': '\033[32m',       # Green
        'WARNING': '\033[33m',    # Yellow
        'ERROR': '\033[31m',      # Red
        'CRITICAL': '\033[35m',   # Magenta
    }
    RESET = '\033[0m'
    BOLD = '\033[1m'
    
    # Emoji mapping for different log levels
    EMOJIS = {
        'DEBUG': '🐛',
        'INFO': '✨',
        'WARNING': '⚠️',
        'ERROR': '❌',
        'CRITICAL': '💥',
    }
    
    def __init__(self, use_colors=True, use_emojis=True, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.use_colors = use_colors and self._supports_color()
        self.use_emojis = use_emojis
    
    def _supports_color(self):
        """Check if the terminal supports colors."""
        if platform.system() == "Windows":
            # Enable ANSI colors on Windows 10+
            try:
                import colorama
                colorama.init()
                return True
            except ImportError:
                # Try to enable ANSI support manually
                try:
                    import ctypes
                    kernel32 = ctypes.windll.kernel32
                    kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
                    return True
                except:
                    return False
        
        # Unix-like systems
        return hasattr(sys.stdout, 'isatty') and sys.stdout.isatty()
    
    def format(self, record):
        # Create a copy of the record to avoid modifying the original
        record_copy = logging.makeLogRecord(record.__dict__)
        
        # Get base formatted message
        formatted = super().format(record_copy)
        
        level_name = record.levelname
        
        # Add emoji if enabled
        if self.use_emojis and level_name in self.EMOJIS:
            emoji = self.EMOJIS[level_name]
            formatted = f"{emoji} {formatted}"
        
        # Add colors if enabled
        if self.use_colors and level_name in self.COLORS:
            color = self.COLORS[level_name]
            formatted = f"{color}{self.BOLD}{formatted}{self.RESET}"
        
        return formatted

class RobustLogger:
    """A robust logger class with modern features."""
    
    def __init__(self, name: str = "app", log_dir: Union[str, Path] = "logs"):
        self.name = name
        self.log_dir = Path(log_dir)
        self.logger = None
        self._lock = threading.Lock()
        
    def setup(self, 
              level: Union[str, int] = logging.INFO,
              console_level: Union[str, int] = logging.INFO,
              file_level: Union[str, int] = logging.DEBUG,
              max_file_size: int = 10 * 1024 * 1024,  # 10MB
              backup_count: int = 5,
              use_colors: bool = True,
              use_emojis: bool = True) -> logging.Logger:
        """
        Setup the logger with modern robust configuration.
        
        Args:
            level: Base logging level
            console_level: Console output level
            file_level: File output level
            max_file_size: Maximum file size before rotation (bytes)
            backup_count: Number of backup files to keep
            use_colors: Enable colored console output
            use_emojis: Enable emoji icons in console output
        """
        with self._lock:
            if self.logger is not None:
                return self.logger
            
            # Create log directory
            self.log_dir.mkdir(parents=True, exist_ok=True)
            
            # Setup main logger
            self.logger = logging.getLogger(self.name)
            self.logger.setLevel(level)
            
            # Clear existing handlers
            if self.logger.hasHandlers():
                self.logger.handlers.clear()
            
            # Setup console handler with Unicode support
            console_handler = UnicodeStreamHandler(sys.stdout)
            console_handler.setLevel(console_level)
            
            # Console formatter with colors and emojis
            console_formatter = ColoredFormatter(
                fmt='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S',
                use_colors=use_colors,
                use_emojis=use_emojis
            )
            console_handler.setFormatter(console_formatter)
            self.logger.addHandler(console_handler)
            
            # Setup rotating file handler
            log_file = self.log_dir / f"{self.name}.log"
            file_handler = logging.handlers.RotatingFileHandler(
                log_file,
                mode='a',
                maxBytes=max_file_size,
                backupCount=backup_count,
                encoding='utf-8',
                delay=False
            )
            file_handler.setLevel(file_level)
            
            # File formatter (no colors/emojis for files)
            file_formatter = logging.Formatter(
                fmt='%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            file_handler.setFormatter(file_formatter)
            self.logger.addHandler(file_handler)
            
            # Setup error file handler for errors and above
            error_log_file = self.log_dir / f"{self.name}_errors.log"
            error_handler = logging.handlers.RotatingFileHandler(
                error_log_file,
                mode='a',
                maxBytes=max_file_size,
                backupCount=backup_count,
                encoding='utf-8',
                delay=False
            )
            error_handler.setLevel(logging.ERROR)
            error_handler.setFormatter(file_formatter)
            self.logger.addHandler(error_handler)
            
            # Log the setup completion
            self.logger.info(f"🚀 Logger '{self.name}' initialized successfully!")
            self.logger.info(f"📁 Log directory: {self.log_dir.absolute()}")
            self.logger.info(f"🔧 Console level: {logging.getLevelName(console_level)}")
            self.logger.info(f"📄 File level: {logging.getLevelName(file_level)}")
            
            return self.logger
    
    def get_logger(self) -> Optional[logging.Logger]:
        """Get the configured logger instance."""
        return self.logger
    
    def test_unicode(self):
        """Test Unicode and emoji support."""
        if self.logger:
            self.logger.debug("🐛 Debug message with emoji")
            self.logger.info("✨ Info message with emoji and Unicode: 你好 こんにちは 🌍")
            self.logger.warning("⚠️ Warning message with special chars: àáâãäå")
            self.logger.error("❌ Error message with symbols: ©®™")
            self.logger.critical("💥 Critical message with mixed: ASCII + 中文 + 🎉")

def setup_logger(name: str = "app", **kwargs) -> logging.Logger:
    """
    Convenience function to setup a robust logger.
    
    Args:
        name: Logger name
        **kwargs: Additional arguments passed to RobustLogger.setup()
    
    Returns:
        Configured logger instance
    """
    robust_logger = RobustLogger(name)
    return robust_logger.setup(**kwargs)

# Default logger instance
logger = setup_logger()

if __name__ == "__main__":
    # Example usage and testing
    print("🧪 Testing Robust Logger...")
    
    # Create a test logger
    test_logger = setup_logger("test_app", use_emojis=True, use_colors=True)
    
    # Test various log levels with Unicode characters
    test_logger.debug("🐛 Debug: Starting application initialization")
    test_logger.info("✨ Info: Application started successfully! 🎉")
    test_logger.warning("⚠️ Warning: Configuration file not found, using defaults")
    test_logger.error("❌ Error: Database connection failed - retrying...")
    test_logger.critical("💥 Critical: System is running out of memory!")
    
    # Test Unicode characters from different languages
    test_logger.info("🌍 Unicode test: English, Español, 中文, 日本語, العربية, Русский")
    
    # Test emoji combinations
    test_logger.info("🎯 Target achieved! 📊 Stats: 95% success rate 🚀")
    
    print("\n✅ Logger test completed! Check the 'logs' directory for output files.")