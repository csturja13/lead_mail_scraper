"""Phase 5 checks. Uses a fake website; the last part needs PostgreSQL."""
from database import get_connection
from repositories import companies
from scraper.contact_finder import classify
from scraper.crawler import Page
from scraper.data_cleaner import (
    dedupe_phones, normalize_domain, normalize_phone, normalize_url, url_key,
)
from scraper.errors import FetchError
from scraper.site_crawler import crawl_site, group_by_domain
from services.scraping_service import save_result

BASE = "https://phase5-check.test"


class FakeFetcher:
    """Behaves like Fetcher but reads pages from a dictionary."""

    def __init__(self, pages: dict, redirects: dict | None = None):
        self.pages, self.redirects = pages, redirects or {}
        self.requested = []

    def fetch(self, url: str) -> Page:
        self.requested.append(url)
        url = self.redirects.get(url, url)
        if url not in self.pages:
            raise FetchError(f"HTTP 404: {url}", 404)
        body = self.pages[url]
        if isinstance(body, int):
            raise FetchError(f"HTTP {body}: {url}", body)
        return Page(url, 200, body.encode(), "utf-8")


SITE = {
    BASE + "/": '<title>Phase5 Check</title><a href="/contact-us">C</a>'
                '<a href="/contact-us#form">C2</a><a href="/blog">B</a>'
                '<a href="https://other.test/about">elsewhere</a>'
                '<p>Mail info@phase5-check.test Phone: 01700-000001</p>',
    BASE + "/contact-us": '<a href="mailto:INFO@phase5-check.test">m</a>'
                          '<a href="mailto:sales@phase5-check.test">s</a>'
                          '<a href="tel:+8801700000001">t</a>',
    BASE + "/about-us": '<meta name="description" content="About text">',
}


def check(condition: bool, label: str) -> None:
    if not condition:
        raise SystemExit(f"FAILED: {label}")
    print(f"OK  {label}")


def check_cleaning() -> None:
    check(normalize_domain("https://WWW.Acme.com:443/x") == "acme.com",
          "domain normalized")
    check(normalize_url("Acme.com/a?utm_source=x&id=2#top")
          == "https://acme.com/a?id=2", "URL normalized")
    check(all(normalize_url(u) is None for u in
              ("", "not a url", "ftp://a.com", "http://[bad", "http://a.com:99999")),
          "invalid URLs rejected")
    check(url_key("http://www.a.com/x/") == url_key("https://a.com/x"),
          "same page recognised")
    check(normalize_phone("+880 (0) 1700-000001") == "+8801700000001",
          "international phone normalized")
    check(normalize_phone("call me") is None, "invalid phone rejected")
    check(list(dedupe_phones({"01700-000001": "a", "+880 1700 000001": "b"}))
          == ["+8801700000001"], "local and international duplicate merged")
    check(classify(BASE + "/en/contact.html") == "contact"
          and classify(BASE + "/contact-lenses") is None, "contact page recognised")
    check(len(group_by_domain(
        ["a.com", "https://www.a.com/", "a.com/contact", "b.com"])) == 2,
        "URLs grouped by website")


def check_crawl():
    fetcher = FakeFetcher(SITE)
    result = crawl_site([BASE + "/"], fetcher, max_pages=5, max_depth=1)
    check(result.contact_page_url == BASE + "/contact-us", "contact page found")
    check(result.about_page_url == BASE + "/about-us", "unlinked about page guessed")
    check(result.company.description == "About text", "gaps filled from other pages")
    check(sorted(result.emails) ==
          ["info@phase5-check.test", "sales@phase5-check.test"],
          "emails merged without duplicates")
    check(list(result.phones) == ["+8801700000001"], "phones merged")
    check(len(fetcher.requested) == len(set(fetcher.requested)) == 4,
          "no page requested twice, only relevant pages")

    for pages, depth, expected, label in (
        (1, 1, 1, "page limit respected"),
        (5, 0, 1, "depth limit respected"),
    ):
        fake = FakeFetcher(SITE)
        crawl_site([BASE + "/"], fake, max_pages=pages, max_depth=depth)
        check(len(fake.requested) == expected, label)

    redirecting = FakeFetcher(
        {BASE + "/": "<title>x</title>"},
        {BASE + path: BASE + "/" for path in
         ("/contact", "/contact-us", "/about", "/about-us")},
    )
    soft = crawl_site([BASE + "/"], redirecting, max_pages=5, max_depth=1)
    check(soft.contact_page_url is None and len(soft.pages_visited) == 1,
          "redirect back to home page is not a contact page")

    limited = FakeFetcher({**SITE, BASE + "/contact-us": 429})
    crawl_site([BASE + "/"], limited, max_pages=5, max_depth=1)
    check(len(limited.requested) == 2, "stops when the site says too many requests")

    down = crawl_site([BASE + "/"], FakeFetcher({}), max_pages=5, max_depth=1)
    check(down.company is None and down.errors, "unavailable website handled")
    social = FakeFetcher({})
    crawl_site(["https://facebook.com/somepage"], social)
    check(social.requested == [], "social networks are not crawled")
    return result


def check_saving(result) -> None:
    with get_connection() as conn:
        try:
            first = save_result(conn, result)
            second = save_result(conn, result)
            saved = companies.get_company(conn, first)
            check(first == second, "saving twice keeps one company")
            check(len(saved["emails"]) == 2 and len(saved["phones"]) == 1,
                  "no duplicate contacts in the database")
            check(saved["contact_page_url"] == BASE + "/contact-us",
                  "contact page saved")
        finally:
            conn.rollback()  # leave no test data behind


if __name__ == "__main__":
    check_cleaning()
    check_saving(check_crawl())
    print("\nAll Phase 5 checks passed. Test data was rolled back.")
