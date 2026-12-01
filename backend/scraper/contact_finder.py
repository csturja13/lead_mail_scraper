"""Recognise Contact and About pages."""
import re
from urllib.parse import urlsplit

from scraper.data_cleaner import normalize_domain, normalize_url

PAGE_NAMES = {
    "contact": {"contact", "contact-us", "contactus", "contact_us",
                "get-in-touch", "reach-us"},
    "about": {"about", "about-us", "aboutus", "about_us", "who-we-are",
              "our-company", "company"},
}
# Tried only when the website does not link to such a page.
COMMON_PATHS = {
    "contact": ("/contact", "/contact-us"),
    "about": ("/about", "/about-us"),
}


def classify(url: str) -> str | None:
    """'contact', 'about' or None, judged by the last part of the path."""
    path = urlsplit(url).path.lower().rstrip("/")
    path = re.sub(r"/index\.(html?|php)$", "", path)
    name = re.sub(r"\.(html?|php|aspx?)$", "", path.rsplit("/", 1)[-1])
    for kind, names in PAGE_NAMES.items():
        if name in names:
            return kind
    return None


def find_pages(links: list[str], domain: str) -> dict[str, str]:
    """The best Contact and About link on the same website, if any."""
    found: dict[str, str] = {}
    # Shortest first: /contact is preferred over /fr/support/contact.
    for link in sorted(links, key=len):
        url = normalize_url(link)
        if url and normalize_domain(url) == domain:
            kind = classify(url)
            if kind:
                found.setdefault(kind, url)
    return found
