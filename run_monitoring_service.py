# run_monitoring_service.py
"""
Startup script for the CodeDoc Updater Monitoring Service.
This script initializes and runs the integrated webhook and polling system.
"""
from __future__ import annotations
import os
import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass

# Ensure the project root is in the path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def check_environment():
    """Validate required environment variables and dependencies."""
    print("Checking environment configuration...")
    
    required_vars = ['GITHUB_PAT']
    missing_vars = []
    
    for var in required_vars:
        if not os.getenv(var):
            missing_vars.append(var)
    
    if missing_vars:
        print(f"\n❌ Missing required environment variables: {', '.join(missing_vars)}")
        print("\nPlease ensure your .env file contains:")
        for var in missing_vars:
            print(f"  {var}=your_value_here")
        return False
    
    print("✓ Environment configuration OK")
    return True

def check_dependencies():
    """Check if required Python packages are installed."""
    print("Checking dependencies...")
    
    required_packages = [
        'flask',
        'git',
        'langchain',
        'langgraph',
        'pydantic',
        'colorama',
        'loguru',
        'tqdm',
        'prettytable'
    ]
    
    missing_packages = []
    
    for package in required_packages:
        try:
            __import__(package.replace('-', '_'))
        except ImportError:
            missing_packages.append(package)
    
    if missing_packages:
        print(f"\n❌ Missing required packages: {', '.join(missing_packages)}")
        print("\nInstall them with:")
        print(f"  pip install {' '.join(missing_packages)}")
        return False
    
    print("✓ All dependencies installed")
    return True

def create_directories():
    """Create necessary directories for logging and data storage."""
    directories = [
        'logs/polling_logs',
        'logs/parsed_logs',
        'data',
        '.repo_cache'
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
    
    print("✓ Required directories created")

def display_banner():
    """Display startup banner with configuration info."""
    from settings import SettingsManager
    
    try:
        setting = SettingsManager.get_setting()
        if not setting:
            print("\n⚠️  Warning: Could not load settings.")
            print("Continuing with defaults...\n")
            return
        
        print("\n" + "=" * 70)
        print("  CodeDoc Updater - Monitoring Service")
        print("=" * 70)
        print("\nConfiguration:")
        print(f"  Source Repository: {setting.project.source_url or 'Not configured'}")
        print(f"  Docs Repository:   {setting.project.docs_url or 'Not configured'}")
        print(f"  Model:             {setting.vertex_ai.model}")
        print(f"  Log Level:         {setting.project.log_level.value}")
        print("\nServices:")
        print("  • Webhook Handler  (Port 5000)")
        print("  • Polling Fallback (Every 60s)")
        print("  • Worker Process   (Documentation Generator)")
        print("=" * 70)
        print("\nTo configure webhook on GitHub:")
        print("  1. Go to: Repository → Settings → Webhooks")
        print("  2. Payload URL: http://your-server:5000/webhook")
        print("  3. Content type: application/json")
        print("  4. Secret: Your GITHUB_PAT from .env")
        print("  5. Events: Just the push event")
        print("\nFor local testing with ngrok:")
        print("  ngrok http 5000")
        print("  Then use the ngrok URL in GitHub webhook settings")
        print("=" * 70 + "\n")
        
    except Exception as e:
        print(f"\n⚠️  Warning: Could not load settings: {e}")
        print("Continuing with defaults...\n")

def main():
    """Main entry point."""
    print("\nInitializing CodeDoc Updater Monitoring Service...\n")
    
    # Pre-flight checks
    if not check_environment():
        sys.exit(1)
    
    if not check_dependencies():
        sys.exit(1)
    
    create_directories()
    display_banner()
    
    # Import and start the service
    try:
        from monitoring_service import MonitoringService
        
        service = MonitoringService()
        service.start()
        
    except KeyboardInterrupt:
        print("\n\nShutdown requested by user")
    except Exception as e:
        print(f"\n❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == '__main__':
    main()
