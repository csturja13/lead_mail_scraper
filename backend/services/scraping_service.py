"""Run scraping jobs and save their results.

Jobs run through FastAPI BackgroundTasks, which has limits:
  * Tasks live in memory. If the server restarts, unfinished jobs are lost
    (they are marked as failed the next time the server starts).
  * Only one job runs at a time here; others wait their turn as 'pending'.
  * There is no retry, queue persistence or cancel button.
A real job queue (Celery, RQ, ...) fixes these, but is overkill for now.
"""
import logging
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

from psycopg import Connection

from config import settings
from database import get_connection
from repositories import companies, jobs
from scraper.crawler import Fetcher
from scraper.data_cleaner import normalize_domain, normalize_url
from scraper.site_crawler import CrawlResult, crawl_site

logger = logging.getLogger(__name__)

MAX_DESCRIPTION = 2000
MAX_ERROR_LENGTH = 500
_job_lock = threading.Lock()  # one job at a time


def save_result(conn: Connection, result: CrawlResult) -> int | None:
    """Insert or update one company. Returns its id, or None if no data.

    Companies are matched by domain, so scraping a site again updates it.
    The caller commits, so each company is saved completely or not at all.
    """
    info = result.company
    if info is None:
        return None

    description = info.description
    company_id = companies.upsert_company(conn, {
        "name": info.name,
        "website_url": info.website_url,
        "domain": info.domain,
        "contact_page_url": result.contact_page_url,
        "about_page_url": result.about_page_url,
        "address": info.address,
        "industry": info.industry,
        "description": description[:MAX_DESCRIPTION] if description else None,
        "source_url": info.source_url,
    })
    for email, source in result.emails.items():
        companies.add_email(conn, company_id, email, source)
    for phone, source in result.phones.items():
        companies.add_phone(conn, company_id, phone, source)
    for url, (platform, source) in result.social_links.items():
        companies.add_social_link(conn, company_id, platform, url, source)
    return company_id


def run_job(job_id: int) -> None:
    """Entry point for the background task. It never raises."""
    try:
        with _job_lock:
            _run_job(job_id)
    except Exception:
        logger.exception("Job %s crashed", job_id)
        _finish(job_id, "failed", "Unexpected error. See the server log.")


def _finish(job_id: int, status: str, message: str | None = None) -> None:
    try:
        with get_connection() as conn:
            jobs.finish_job(conn, job_id, status, message)
    except Exception:
        logger.exception("Could not update job %s", job_id)


def _crawl(seeds: list[str]) -> CrawlResult:
    """Crawl one website. A new Fetcher per thread keeps threads separate."""
    try:
        with Fetcher() as fetcher:
            return crawl_site(seeds, fetcher)
    except Exception as error:  # one broken site must not stop the job
        logger.exception("Crawl failed for %s", seeds)
        return CrawlResult(
            seed_urls=seeds, errors=[f"Unexpected error: {type(error).__name__}"]
        )


def _group_sources(sources: list[dict]) -> tuple[dict[str, list[dict]], list[dict]]:
    """Group a job's sources by website. Also returns the invalid ones."""
    groups: dict[str, list[dict]] = {}
    invalid = []
    for source in sources:
        url = normalize_url(source["url"])
        domain = normalize_domain(url) if url else None
        if domain:
            groups.setdefault(domain, []).append({**source, "url": url})
        else:
            invalid.append(source)
    return groups, invalid


def _store(result: CrawlResult, group: list[dict]) -> bool:
    """Save one website's result and update its sources."""
    try:
        with get_connection() as conn:  # one transaction per website
            company_id = save_result(conn, result)
            if company_id:
                for source in group:
                    jobs.update_source(conn, source["id"], "success", company_id)
                return True
            message = "; ".join(result.errors)[:MAX_ERROR_LENGTH] or "No data found"
            for source in group:
                jobs.update_source(
                    conn, source["id"], "failed", error_message=message
                )
            return False
    except Exception:
        logger.exception("Could not save %s", result.seed_urls)
        with get_connection() as conn:
            for source in group:
                jobs.update_source(
                    conn, source["id"], "failed", error_message="Could not save"
                )
        return False


def _run_job(job_id: int) -> None:
    with get_connection() as conn:
        job = jobs.get_job(conn, job_id)
        if job is None or job["status"] != "pending":
            return
        jobs.start_job(conn, job_id)

    groups, invalid = _group_sources(job["sources"])
    if invalid:
        with get_connection() as conn:
            for source in invalid:
                jobs.update_source(
                    conn, source["id"], "failed", error_message="Invalid URL"
                )

    succeeded = 0
    workers = max(1, min(settings.concurrency, 8))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {
            pool.submit(_crawl, [s["url"] for s in group]): group
            for group in groups.values()
        }
        # Crawling happens in threads; saving stays in this one thread.
        for future in as_completed(futures):
            if _store(future.result(), futures[future]):
                succeeded += 1

    if succeeded:
        _finish(job_id, "completed")
    else:
        _finish(job_id, "failed", "No company data could be collected")
