"""
JARVIS Configuration Module
Loads environment variables from .env and settings from config.yaml.
Provides a validated Config singleton for the entire application.
"""

import os
import sys
import yaml
from dataclasses import dataclass, field
from typing import List
from dotenv import load_dotenv


@dataclass
class Config:
    """Central configuration for JARVIS agent."""

    # --- Secrets (from .env) ---
    bot_token: str = ""
    chat_id: int = 0
    google_creds_path: str = "./auth/credentials.json"

    # --- Settings (from config.yaml) ---
    wake_word: str = "jarvis"
    sleep_word: str = "sleep"
    download_path: str = "./downloads"
    screenshot_path: str = "./screenshots"
    log_path: str = "./logs"
    ollama_model: str = "llama3"
    ollama_host: str = "http://localhost:11434"
    max_history: int = 50
    command_timeout: int = 30
    dangerous_commands: List[str] = field(default_factory=lambda: [
        "format", "rm -rf", "del /f /s /q", "shutdown",
        "restart", "rmdir /s", "diskpart", "reg delete",
    ])

    # --- Runtime ---
    base_dir: str = ""

    def __post_init__(self):
        """Create required directories after init."""
        for path in [self.download_path, self.screenshot_path, self.log_path]:
            os.makedirs(path, exist_ok=True)


def load_config() -> Config:
    """
    Load configuration from .env and config.yaml.
    Validates required values and exits with a clear error if missing.
    """
    # Determine base directory (where main.py lives)
    base_dir = os.path.dirname(os.path.abspath(__file__))

    # Load .env
    env_path = os.path.join(base_dir, ".env")
    load_dotenv(env_path)

    bot_token = os.getenv("BOT_TOKEN", "")
    chat_id_str = os.getenv("CHAT_ID", "0")
    google_creds = os.getenv("GOOGLE_CREDS_PATH", "./auth/credentials.json")

    # Validate required env vars
    errors = []
    if not bot_token or bot_token == "your_bot_token_here":
        errors.append("BOT_TOKEN is not set in .env")
    try:
        chat_id = int(chat_id_str)
        if chat_id == 0:
            errors.append("CHAT_ID is not set in .env")
    except ValueError:
        errors.append(f"CHAT_ID must be an integer, got: {chat_id_str}")
        chat_id = 0

    if errors:
        print("\n❌ Configuration Error:")
        for err in errors:
            print(f"   • {err}")
        print(f"\n   Please configure your .env file at: {env_path}")
        print("   Copy .env.example to .env and fill in your values.\n")
        sys.exit(1)

    # Load config.yaml
    yaml_path = os.path.join(base_dir, "config.yaml")
    yaml_config = {}
    if os.path.exists(yaml_path):
        with open(yaml_path, "r", encoding="utf-8") as f:
            yaml_config = yaml.safe_load(f) or {}

    # Build config object
    config = Config(
        bot_token=bot_token,
        chat_id=chat_id,
        google_creds_path=google_creds,
        wake_word=yaml_config.get("wake_word", "jarvis"),
        sleep_word=yaml_config.get("sleep_word", "sleep"),
        download_path=yaml_config.get("download_path", "./downloads"),
        screenshot_path=yaml_config.get("screenshot_path", "./screenshots"),
        log_path=yaml_config.get("log_path", "./logs"),
        ollama_model=yaml_config.get("ollama_model", "llama3"),
        ollama_host=yaml_config.get("ollama_host", "http://localhost:11434"),
        max_history=yaml_config.get("max_history", 50),
        command_timeout=yaml_config.get("command_timeout", 30),
        dangerous_commands=yaml_config.get("dangerous_commands", [
            "format", "rm -rf", "del /f /s /q", "shutdown",
            "restart", "rmdir /s", "diskpart", "reg delete",
        ]),
        base_dir=base_dir,
    )

    return config


# Singleton — import this from anywhere
_config: Config | None = None


def get_config() -> Config:
    """Get or create the global config singleton."""
    global _config
    if _config is None:
        _config = load_config()
    return _config
