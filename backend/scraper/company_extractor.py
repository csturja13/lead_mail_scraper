"""Combine all extractors into one record for a company's own web page.

Missing information stays None (stored as NULL). This treats the page as
belonging to ONE company; it is not meant for directory listing pages.
"""
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from scraper.email_extractor import extract_emails
from scraper.extractor import ParsedPage
from scraper.phone_extractor import extract_phones
from scraper.social_extractor import extract_social_links
from scraper.structured_data import find_organization

# Title parts are separated by | or :: or a dash with spaces around it.
TITLE_SEPARATORS = re.compile(r"\s*(?:\||::|»)\s*|\s+[-–—]\s+")
GENERIC_TITLES = {
    "home", "homepage", "home page", "welcome", "index", "about", "about us",
    "contact", "contact us", "services", "our services",
}


@dataclass
class CompanyInfo:
    name: str | None
    website_url: str
    domain: str
    description: str | None
    industry: str | None
    address: str | None
    source_url: str
    emails: list[str] = field(default_factory=list)
    phones: list[str] = field(default_factory=list)
    social_links: list[dict] = field(default_factory=list)


def _matches_domain(text: str, domain: str) -> bool:
    squashed = "".join(c for c in text.lower() if c.isalnum())
    labels = [
        label.replace("-", "") for label in domain.split(".")[:-1]
        if len(label) > 2 and label not in ("com", "org", "net")
    ]
    return len(squashed) > 2 and any(
        label in squashed or squashed in label for label in labels
    )


def _name_from_title(title: str | None, headings: list[str], domain: str) -> str | None:
    parts = [
        p.strip() for p in TITLE_SEPARATORS.split(title or "")
        if p.strip() and p.strip().lower() not in GENERIC_TITLES
    ]
    # Best evidence: text that resembles the domain name.
    for candidate in parts + headings:
        if len(candidate) <= 80 and _matches_domain(candidate, domain):
            return candidate
    # Otherwise sites usually put their name last: "Web Design | Acme".
    if parts and len(parts[-1].split()) <= 5:
        return parts[-1]
    return None  # better empty than a slogan


def extract_company(page: ParsedPage, page_url: str) -> CompanyInfo:
    parts = urlsplit(page_url)
    domain = (parts.hostname or "").lower().removeprefix("www.")
    org = find_organization(page.json_ld, domain)

    return CompanyInfo(
        # Most reliable first: structured data, site metadata, then guesses.
        name=org.name or page.site_name
        or _name_from_title(page.title, page.headings, domain),
        website_url=f"{parts.scheme}://{parts.netloc.lower()}/",
        domain=domain,
        description=org.description or page.description,
        industry=org.industry,  # never guessed
        address=org.address,
        source_url=page_url,
        emails=extract_emails(page.text, page.mailto_links, org.emails, domain),
        phones=extract_phones(page.text, page.tel_links, org.phones),
        social_links=extract_social_links(page.links + org.same_as),
    )
