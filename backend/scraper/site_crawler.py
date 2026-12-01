"""Crawl a few relevant pages of each website and merge what they say."""
import logging
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from urllib.parse import urljoin

from config import settings
from scraper.company_extractor import CompanyInfo, extract_company
from scraper.contact_finder import COMMON_PATHS, classify, find_pages
from scraper.crawler import Fetcher
from scraper.data_cleaner import (
    dedupe_phones, normalize_domain, normalize_url, url_key,
)
from scraper.errors import FetchError
from scraper.extractor import parse_html

logger = logging.getLogger(__name__)

# Social networks restrict automated collection, and their pages are not
# company websites. We keep links to them but never crawl them.
NEVER_CRAWL = (
    "facebook.com", "instagram.com", "linkedin.com", "x.com",
    "twitter.com", "youtube.com", "tiktok.com",
)
STOP_STATUSES = (429, 503)  # the site is asking us to slow down or stop


@dataclass
class CrawlResult:
    seed_urls: list[str]                  # the URLs as the user typed them
    company: CompanyInfo | None = None    # None if nothing could be read
    contact_page_url: str | None = None
    about_page_url: str | None = None
    # Each value mapped to the page where it was found.
    emails: dict[str, str] = field(default_factory=dict)
    phones: dict[str, str] = field(default_factory=dict)
    social_links: dict[str, tuple[str, str]] = field(default_factory=dict)
    pages_visited: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def _is_social(domain: str) -> bool:
    return any(domain == s or domain.endswith("." + s) for s in NEVER_CRAWL)


def _merge(result: CrawlResult, info: CompanyInfo) -> None:
    """Add one page's findings. Earlier pages win; gaps are filled later."""
    if result.company is None:
        result.company = info
    else:
        for name in ("name", "description", "industry", "address"):
            if getattr(result.company, name) is None:
                setattr(result.company, name, getattr(info, name))

    for email in info.emails:
        result.emails.setdefault(email, info.source_url)
    for phone in info.phones:
        result.phones.setdefault(phone, info.source_url)
    for link in info.social_links:
        result.social_links.setdefault(
            link["url"], (link["platform"], info.source_url)
        )


def crawl_site(
    seed_urls: list[str], fetcher: Fetcher,
    max_pages: int | None = None, max_depth: int | None = None,
) -> CrawlResult:
    """Crawl one website. All seed URLs must belong to the same domain.

    Every attempted page counts towards max_pages (robots.txt does not).
    """
    max_pages = settings.max_pages_per_site if max_pages is None else max_pages
    max_depth = settings.max_crawl_depth if max_depth is None else max_depth
    result = CrawlResult(seed_urls=list(seed_urls))

    # Queue entries: (url, depth, kind that was guessed or None)
    queue = deque()
    for seed in seed_urls:
        url = normalize_url(seed)
        if url:
            queue.append((url, 0, None))
        else:
            result.errors.append(f"Invalid URL: {seed}")

    visited: set[str] = set()
    attempts = 0
    domain = None  # fixed by the first page that loads

    while queue and attempts < max_pages:
        url, depth, guessed = queue.popleft()
        if guessed and getattr(result, f"{guessed}_page_url"):
            continue  # already found this kind of page
        if url_key(url) in visited:
            continue
        visited.add(url_key(url))
        if _is_social(normalize_domain(url)):
            result.errors.append(f"Social network pages are not crawled: {url}")
            continue

        attempts += 1
        try:
            page = fetcher.fetch(url)
        except FetchError as error:
            result.errors.append(str(error))
            if error.status_code in STOP_STATUSES:
                break
            continue

        # Redirects can land on a page we have read, or on another website.
        final_key = url_key(page.url)
        if final_key != url_key(url) and final_key in visited:
            continue
        visited.add(final_key)
        final_domain = normalize_domain(page.url)
        if _is_social(final_domain) or (domain and final_domain != domain):
            result.errors.append(f"Redirected to another website: {url}")
            continue

        parsed = parse_html(page.content, page.url, page.encoding)
        first_page = domain is None
        domain = final_domain
        _merge(result, extract_company(parsed, page.url))
        result.pages_visited.append(page.url)

        kind = classify(page.url)
        if kind and not getattr(result, f"{kind}_page_url"):
            setattr(result, f"{kind}_page_url", page.url)

        if depth >= max_depth:
            continue
        links = find_pages(parsed.links, domain)
        for wanted in ("contact", "about"):
            if wanted in links:
                queue.append((links[wanted], depth + 1, None))
        if first_page:
            for wanted, paths in COMMON_PATHS.items():
                if wanted not in links:
                    for path in paths:
                        queue.append((urljoin(page.url, path), depth + 1, wanted))

    result.phones = dedupe_phones(result.phones)
    return result


def group_by_domain(urls: list[str]) -> list[list[str]]:
    """One group per website, so it is crawled once, by one thread."""
    groups: dict[str, dict[str, str]] = {}
    for url in urls:
        clean = normalize_url(url)
        domain = normalize_domain(clean) if clean else f"invalid:{url}"
        key = url_key(clean) if clean else url
        groups.setdefault(domain, {}).setdefault(key, url)
    return [list(group.values()) for group in groups.values()]


def _crawl_one(seeds: list[str]) -> CrawlResult:
    try:
        # Each thread gets its own Fetcher (and requests session).
        with Fetcher() as fetcher:
            return crawl_site(seeds, fetcher)
    except Exception as error:  # one broken site must not stop the others
        logger.exception("Crawl failed for %s", seeds)
        return CrawlResult(
            seed_urls=seeds, errors=[f"Unexpected error: {type(error).__name__}"]
        )


def crawl_many(urls: list[str]) -> list[CrawlResult]:
    """Crawl several websites, a few at a time."""
    workers = max(1, min(settings.concurrency, 8))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(_crawl_one, group_by_domain(urls)))
