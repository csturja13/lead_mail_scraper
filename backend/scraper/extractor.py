"""Basic HTML parsing with BeautifulSoup."""
from dataclasses import dataclass, field
from urllib.parse import urldefrag, urljoin, urlsplit

from bs4 import BeautifulSoup


@dataclass
class ParsedPage:
    title: str | None = None
    description: str | None = None
    site_name: str | None = None                             # og:site_name
    headings: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)           # http and https
    mailto_links: list[str] = field(default_factory=list)
    tel_links: list[str] = field(default_factory=list)
    json_ld: list[str] = field(default_factory=list)         # raw JSON blocks
    text: str = ""                                           # visible text


def _squash(text: str | None) -> str | None:
    """Collapse runs of whitespace. Empty results become None."""
    return " ".join(text.split()) or None if text else None


def _meta(soup: BeautifulSoup, attribute: str, value: str) -> str | None:
    tag = soup.find("meta", attrs={attribute: value})
    return _squash(tag.get("content")) if tag else None


def parse_html(content: bytes, base_url: str, encoding: str | None = None) -> ParsedPage:
    # Given bytes, BeautifulSoup can detect the character set itself.
    soup = BeautifulSoup(content, "html.parser", from_encoding=encoding)
    page = ParsedPage()

    if soup.title:
        page.title = _squash(soup.title.get_text())

    page.description = (
        _meta(soup, "name", "description")
        or _meta(soup, "property", "og:description")
    )
    page.site_name = _meta(soup, "property", "og:site_name")

    for tag in soup.find_all(["h1", "h2"]):
        heading = _squash(tag.get_text(" "))
        if heading:
            page.headings.append(heading)

    links, mailtos, tels = [], [], []
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        if href.lower().startswith("mailto:"):
            mailtos.append(href)
            continue
        if href.lower().startswith("tel:"):
            tels.append(href)
            continue
        try:
            link = urldefrag(urljoin(base_url, href)).url
            scheme = urlsplit(link).scheme
        except ValueError:
            continue  # skip malformed links
        if scheme in ("http", "https"):
            links.append(link)
    # dict.fromkeys removes duplicates and keeps the order.
    page.links = list(dict.fromkeys(links))
    page.mailto_links = list(dict.fromkeys(mailtos))
    page.tel_links = list(dict.fromkeys(tels))

    # Read structured data BEFORE the script tags are removed below.
    for tag in soup.find_all("script", attrs={"type": "application/ld+json"}):
        if tag.string:
            page.json_ld.append(str(tag.string))

    # Remove invisible content before collecting the text.
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    page.text = _squash(soup.get_text(" ")) or ""
    return page
