"""Loads application settings from environment files."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]  # src/core/config.py -> repo root, so we can grab env file

@dataclass
class Settings:
    discord_token: str | None
    database_path: str = "data/job_history.db"
    ai_key: str | None = None
    ai_model: str = "gemma-4-26b-a4b-it"
    use_local_model: bool = False                # off unless the user turns it on
    local_ai_url: str = "http://localhost:11434"
    local_model: str = "qwen3.5:4b"


def env_flag(name: str, default: bool = False) -> bool:
    # Environment variables are always text, so "true" has to be converted to a real True
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"true", "1", "yes"}


def load_config(env_file: str = ".env") -> Settings:
    load_dotenv(REPOSITORY_ROOT / ".env.local")
    load_dotenv(REPOSITORY_ROOT / env_file)
    return Settings(
        discord_token=os.getenv("DISCORD_BOT_TOKEN") or os.getenv("DISCORD_TOKEN"),
        database_path=os.getenv("DATABASE_PATH", "data/job_history.db"),
        ai_key=os.getenv("GEMINI_API_KEY"),
        ai_model=os.getenv("AI_MODEL", "gemma-4-26b-a4b-it"),
        use_local_model=env_flag("USE_LOCAL_MODEL"),
        local_ai_url=os.getenv("LOCAL_AI_URL", "http://localhost:11434"),
        local_model=os.getenv("LOCAL_MODEL", "qwen3.5:4b"),
    )
