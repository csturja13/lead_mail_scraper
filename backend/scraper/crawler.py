"""Polite, safe page fetching. (Following links is added in Phase 5.)"""
import time
from dataclasses import dataclass
from email.message import Message
from urllib.parse import urljoin, urlsplit

import requests
from protego import Protego

from config import settings
from scraper.errors import BlockedURLError, FetchError, RobotsDisallowedError
from scraper.robots import rules_for_response
from scraper.url_safety import SafeAdapter, validate_url

MAX_REDIRECTS = 5
MAX_CRAWL_DELAY = 30      # skip sites that ask us to wait longer than this
MAX_ROBOTS_BYTES = 500_000
MAX_DOWNLOAD_SECONDS = 30
HTML_TYPES = ("text/html", "application/xhtml+xml")
REDIRECT_CODES = (301, 302, 303, 307, 308)


@dataclass
class Page:
    url: str               # final URL, after redirects
    status_code: int
    content: bytes
    encoding: str | None   # charset declared by the server, if any


class Fetcher:
    """Use one Fetcher per scraping job: it remembers robots.txt and delays."""

    def __init__(self, delay: float | None = None):
        self.delay = settings.request_delay if delay is None else delay
        self.session = requests.Session()
        # Ignore system proxy settings: a proxy would bypass the IP checks.
        self.session.trust_env = False
        self.session.headers.update({
            "User-Agent": settings.user_agent,
            "Accept": "text/html,application/xhtml+xml",
        })
        adapter = SafeAdapter()
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        self._robots: dict[str, Protego] = {}
        self._last_request: dict[str, float] = {}

    def close(self) -> None:
        self.session.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()

    def _get(self, url: str, delay: float) -> requests.Response:
        """One request, with no automatic redirects."""
        host = urlsplit(url).hostname
        if host in self._last_request:
            wait = self._last_request[host] + delay - time.monotonic()
            if wait > 0:
                time.sleep(wait)
        try:
            return self.session.get(
                url,
                timeout=settings.request_timeout,
                allow_redirects=False,  # each target must be checked first
                stream=True,            # lets us limit the download size
            )
        except requests.Timeout as error:
            raise FetchError(f"Timed out: {url}") from error
        except requests.RequestException as error:
            raise FetchError(f"Request failed: {url} ({type(error).__name__})") from error
        finally:
            self._last_request[host] = time.monotonic()

    def _read(self, response: requests.Response, limit: int) -> tuple[bytes, bool]:
        """Read at most `limit` bytes. Returns (data, was_it_too_big)."""
        data = bytearray()
        started = time.monotonic()
        try:
            for chunk in response.iter_content(chunk_size=16_384):
                data.extend(chunk)
                if len(data) > limit:
                    return bytes(data[:limit]), True
                if time.monotonic() - started > MAX_DOWNLOAD_SECONDS:
                    raise FetchError("Download took too long")
        except requests.RequestException as error:
            raise FetchError(f"Download failed ({type(error).__name__})") from error
        return bytes(data), False

    def _redirect_target(self, url: str, response: requests.Response) -> str:
        location = response.headers.get("Location")
        if not location:
            raise FetchError(f"Redirect without a target: {url}")
        try:
            return urljoin(url, location)
        except ValueError as error:
            raise FetchError(f"Invalid redirect from: {url}") from error

    def _robots_for(self, url: str) -> Protego:
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}".lower()
        if origin not in self._robots:
            self._robots[origin] = self._load_robots(origin + "/robots.txt")
        return self._robots[origin]

    def _load_robots(self, url: str) -> Protego:
        for _ in range(MAX_REDIRECTS + 1):
            validate_url(url)
            with self._get(url, self.delay) as response:
                if response.status_code in REDIRECT_CODES:
                    url = self._redirect_target(url, response)
                    continue
                data, _too_big = self._read(response, MAX_ROBOTS_BYTES)
                return rules_for_response(
                    response.status_code, data.decode("utf-8", errors="replace")
                )
        raise FetchError("Too many redirects while reading robots.txt")

    def fetch(self, url: str) -> Page:
        """Download one HTML page, or raise a FetchError explaining why not."""
        for _ in range(MAX_REDIRECTS + 1):
            url = validate_url(url)

            rules = self._robots_for(url)
            if not rules.can_fetch(url, settings.user_agent):
                raise RobotsDisallowedError(f"robots.txt disallows: {url}")
            crawl_delay = rules.crawl_delay(settings.user_agent) or 0
            if crawl_delay > MAX_CRAWL_DELAY:
                raise RobotsDisallowedError(
                    f"Site asks for a {crawl_delay:.0f}s delay; skipping: {url}"
                )

            with self._get(url, max(self.delay, crawl_delay)) as response:
                status = response.status_code
                if status in REDIRECT_CODES:
                    url = self._redirect_target(url, response)
                    continue
                if status != 200:
                    # No retries and no workarounds for 401, 403, 429, etc.
                    raise FetchError(f"HTTP {status}: {url}", status)

                header = Message()
                header["content-type"] = response.headers.get("Content-Type", "")
                if header.get_content_type() not in HTML_TYPES:
                    raise FetchError(f"Not an HTML page: {url}")

                content, too_big = self._read(response, settings.max_page_bytes)
                if too_big:
                    raise FetchError(f"Page is too large: {url}")
                return Page(url, status, content, header.get_content_charset())

        raise BlockedURLError(f"Too many redirects: {url}")
