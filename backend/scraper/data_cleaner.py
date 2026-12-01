"""Normalize domains, URLs and phone numbers, and remove duplicates."""
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_PARAMS = {"fbclid", "gclid", "msclkid", "mc_cid", "mc_eid"}


def normalize_domain(value: str) -> str | None:
    """'https://WWW.Acme.com:443/x' and 'acme.com.' both become 'acme.com'."""
    value = value.strip()
    if "//" not in value:
        value = "//" + value
    try:
        host = urlsplit(value).hostname
        if not host:
            return None
        host = host.rstrip(".").encode("idna").decode("ascii")
    except (ValueError, UnicodeError):
        return None
    return host.removeprefix("www.") or None


def normalize_url(url: str) -> str | None:
    """A tidy http(s) URL, or None if it is not valid.

    Adds https:// if no scheme was typed, and removes the #fragment,
    default ports and tracking parameters. Safety (private addresses) is
    checked separately by url_safety when the page is fetched.
    """
    url = url.strip()
    if not url or any(c.isspace() for c in url):
        return None
    if "://" not in url:
        url = "https://" + url
    try:
        parts = urlsplit(url)
        scheme = parts.scheme.lower()
        host, port = parts.hostname, parts.port
    except ValueError:
        return None
    if scheme not in ("http", "https") or not host or "." not in host:
        return None
    if parts.username or parts.password:
        return None

    netloc = host.rstrip(".")
    if port and port != {"http": 80, "https": 443}[scheme]:
        netloc += f":{port}"
    query = urlencode([
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not key.startswith("utm_") and key not in TRACKING_PARAMS
    ])
    return urlunsplit((scheme, netloc, parts.path or "/", query, ""))


def url_key(url: str) -> str:
    """Two URLs with the same key are treated as the same page."""
    parts = urlsplit(url)
    path = re.sub(r"/index\.(html?|php)$", "/", parts.path).rstrip("/")
    return f"{normalize_domain(url)}{path}?{parts.query}"


def normalize_phone(phone: str) -> str | None:
    """Digits only, keeping a leading '+'. Country codes are never guessed."""
    phone = phone.strip()
    if phone.startswith("00"):
        phone = "+" + phone[2:]
    if phone.startswith("+"):
        phone = phone.replace("(0)", "")  # "+44 (0) 20" -> "+44 20"
    compact = re.sub(r"[\s().\-‐-–/]", "", phone)
    if not re.fullmatch(r"\+?[0-9]{7,15}", compact):
        return None
    return compact


def dedupe_phones(phones: dict[str, str]) -> dict[str, str]:
    """Takes {phone: source_url} and returns it normalized and deduplicated.

    A local number is dropped when an international number ends with the
    same digits: 01712345678 duplicates +8801712345678.
    """
    cleaned: dict[str, str] = {}
    for phone, source in phones.items():
        normalized = normalize_phone(phone)
        if normalized:
            cleaned.setdefault(normalized, source)

    international = [p for p in cleaned if p.startswith("+")]
    results = {}
    for phone, source in cleaned.items():
        local = phone.lstrip("0")
        duplicate = (
            not phone.startswith("+")
            and len(local) >= 8
            and any(other.endswith(local) for other in international)
        )
        if not duplicate:
            results[phone] = source
    return results
