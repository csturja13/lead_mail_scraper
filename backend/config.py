"""Application settings, loaded from environment variables / the .env file."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Look for .env next to this file, so it works from any working directory.
load_dotenv(Path(__file__).resolve().parent / ".env")


@dataclass(frozen=True)
class Settings:
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: str


def load_settings() -> Settings:
    return Settings(
        db_host=os.getenv("DB_HOST", "127.0.0.1"),
        db_port=int(os.getenv("DB_PORT", "5432")),
        db_name=os.getenv("DB_NAME", "lead_generation_db"),
        db_user=os.getenv("DB_USER", "postgres"),
        # No default: a password must never be written in the code.
        db_password=os.getenv("DB_PASSWORD", ""),
    )


settings = load_settings()
