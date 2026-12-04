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


def load_config(env_file: str = ".env") -> Settings:
    load_dotenv(REPOSITORY_ROOT / ".env.local")
    load_dotenv(REPOSITORY_ROOT / env_file)
    return Settings(
        discord_token=os.getenv("DISCORD_BOT_TOKEN") or os.getenv("DISCORD_TOKEN"),
        database_path=os.getenv("DATABASE_PATH", "data/job_history.db"),
    )
