"""Basic HTML parsing with BeautifulSoup. (Contact details come in Phase 4.)"""
from dataclasses import dataclass, field
from urllib.parse import urldefrag, urljoin, urlsplit

from bs4 import BeautifulSoup


@dataclass
class ParsedPage:
    title: str | None = None
    description: str | None = None
    headings: list[str] = field(default_factory=list)
    links: list[str] = field(default_factory=list)
    text: str = ""


def _squash(text: str | None) -> str | None:
    """Collapse runs of whitespace. Empty results become None."""
    return " ".join(text.split()) or None if text else None


def parse_html(content: bytes, base_url: str, encoding: str | None = None) -> ParsedPage:
    # Given bytes, BeautifulSoup can detect the character set itself.
    soup = BeautifulSoup(content, "html.parser", from_encoding=encoding)
    page = ParsedPage()

    if soup.title:
        page.title = _squash(soup.title.get_text())

    meta = (
        soup.find("meta", attrs={"name": "description"})
        or soup.find("meta", attrs={"property": "og:description"})
    )
    if meta:
        page.description = _squash(meta.get("content"))

    for tag in soup.find_all(["h1", "h2"]):
        heading = _squash(tag.get_text(" "))
        if heading:
            page.headings.append(heading)

    links = []
    for anchor in soup.find_all("a", href=True):
        try:
            link = urldefrag(urljoin(base_url, anchor["href"].strip())).url
            scheme = urlsplit(link).scheme
        except ValueError:
            continue  # skip malformed links
        if scheme in ("http", "https"):
            links.append(link)
    page.links = list(dict.fromkeys(links))  # remove duplicates, keep order

    # Remove invisible content before collecting the text.
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    page.text = _squash(soup.get_text(" ")) or ""
    return page
