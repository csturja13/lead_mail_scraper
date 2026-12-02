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
    user_agent: str
    request_timeout: float  # seconds
    request_delay: float    # minimum seconds between requests to one host
    max_page_bytes: int
    max_pages_per_site: int
    max_crawl_depth: int    # 0 = only the given URLs
    concurrency: int        # websites crawled at the same time
    cors_origins: tuple[str, ...]  # websites allowed to call the API


def load_settings() -> Settings:
    return Settings(
        db_host=os.getenv("DB_HOST", "127.0.0.1"),
        db_port=int(os.getenv("DB_PORT", "5432")),
        db_name=os.getenv("DB_NAME", "lead_generation_db"),
        db_user=os.getenv("DB_USER", "postgres"),
        # No default: a password must never be written in the code.
        db_password=os.getenv("DB_PASSWORD", ""),
        user_agent=os.getenv("SCRAPER_USER_AGENT", "LeadGenTool/0.1"),
        request_timeout=float(os.getenv("SCRAPER_TIMEOUT", "10")),
        request_delay=float(os.getenv("SCRAPER_DELAY", "2")),
        max_page_bytes=int(os.getenv("SCRAPER_MAX_BYTES", "2000000")),
        max_pages_per_site=int(os.getenv("SCRAPER_MAX_PAGES", "5")),
        max_crawl_depth=int(os.getenv("SCRAPER_MAX_DEPTH", "1")),
        concurrency=int(os.getenv("SCRAPER_CONCURRENCY", "3")),
        cors_origins=tuple(
            origin.strip() for origin in os.getenv(
                "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
            ).split(",") if origin.strip()
        ),
    )


settings = load_settings()
