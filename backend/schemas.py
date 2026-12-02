"""Pydantic models: what the API accepts and what it returns."""
from datetime import datetime
from typing import Annotated

from fastapi import Path
from pydantic import BaseModel, Field, field_validator

from scraper.data_cleaner import normalize_url, url_key

MAX_URLS_PER_JOB = 20
BIGINT_MAX = 9_223_372_036_854_775_807

# A path parameter such as /companies/{company_id}
RecordId = Annotated[int, Path(ge=1, le=BIGINT_MAX)]


class ScrapeRequest(BaseModel):
    urls: list[Annotated[str, Field(max_length=2000)]] = Field(
        min_length=1, max_length=MAX_URLS_PER_JOB
    )
    # Saved with the job for your own reference. They are NOT used to search.
    keyword: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=200)

    @field_validator("urls")
    @classmethod
    def clean_urls(cls, urls: list[str]) -> list[str]:
        cleaned, seen, invalid = [], set(), []
        for raw in urls:
            url = normalize_url(raw)
            if url is None:
                invalid.append(raw[:80])
            elif url_key(url) not in seen:
                seen.add(url_key(url))
                cleaned.append(url)
        if invalid:
            raise ValueError("Invalid URL(s): " + ", ".join(invalid))
        return cleaned

    @field_validator("keyword", "location")
    @classmethod
    def empty_to_none(cls, value: str | None) -> str | None:
        return (value or "").strip() or None


class ScrapeStartResponse(BaseModel):
    job_id: int
    status: str


class SourceOut(BaseModel):
    id: int
    url: str
    status: str
    error_message: str | None = None
    company_id: int | None = None


class JobStatusOut(BaseModel):
    id: int
    keyword: str | None = None
    location: str | None = None
    status: str  # pending, running, completed or failed
    error_message: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    total_sources: int
    finished_sources: int
    successful_sources: int
    failed_sources: int
    sources: list[SourceOut]


class EmailOut(BaseModel):
    email: str
    source_url: str


class PhoneOut(BaseModel):
    phone: str
    source_url: str


class SocialLinkOut(BaseModel):
    platform: str
    url: str
    source_url: str


class CompanySummary(BaseModel):
    id: int
    name: str | None = None
    website_url: str | None = None
    domain: str | None = None
    contact_page_url: str | None = None
    about_page_url: str | None = None
    address: str | None = None
    location: str | None = None
    industry: str | None = None
    description: str | None = None
    source_url: str
    created_at: datetime
    updated_at: datetime
    email_count: int = 0
    phone_count: int = 0


class CompanyDetail(CompanySummary):
    emails: list[EmailOut] = []
    phones: list[PhoneOut] = []
    social_links: list[SocialLinkOut] = []


class CompanyList(BaseModel):
    items: list[CompanySummary]
    total: int
    page: int
    page_size: int


class StatsOut(BaseModel):
    total_companies: int
    total_emails: int
