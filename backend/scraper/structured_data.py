"""Read schema.org "JSON-LD" data, which many sites embed for search engines."""
import json
from dataclasses import dataclass, field
from urllib.parse import urlsplit

ORGANIZATION_TYPES = {
    "Organization", "Corporation", "LocalBusiness", "ProfessionalService",
    "Store", "NGO", "EducationalOrganization", "MedicalOrganization",
}


@dataclass
class Organization:
    name: str | None = None
    description: str | None = None
    industry: str | None = None
    address: str | None = None
    emails: list[str] = field(default_factory=list)
    phones: list[str] = field(default_factory=list)
    same_as: list[str] = field(default_factory=list)


def _as_list(value) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _text(value) -> str | None:
    """Only accept real text; websites put all sorts of things in these fields."""
    if isinstance(value, str):
        return " ".join(value.split()) or None
    return None


def _address(value) -> str | None:
    for item in _as_list(value):
        if _text(item):
            return _text(item)
        if isinstance(item, dict):
            parts = []
            for key in ("streetAddress", "addressLocality", "addressRegion",
                        "postalCode", "addressCountry"):
                part = item.get(key)
                if isinstance(part, dict):
                    part = part.get("name")
                if _text(part):
                    parts.append(_text(part))
            if parts:
                return ", ".join(parts)
    return None


def _is_organization(node: dict) -> bool:
    return any(
        isinstance(t, str)
        and (t in ORGANIZATION_TYPES or t.endswith(("Business", "Organization")))
        for t in _as_list(node.get("@type"))
    )


def _all_nodes(blocks: list[str]) -> list[dict]:
    """Every JSON object in every block, in page order (nested ones too)."""
    nodes, stack = [], []
    for block in blocks:
        try:
            stack.append(json.loads(block, strict=False))
        except (ValueError, RecursionError):
            continue  # broken JSON is common; ignore it
    stack.reverse()
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            nodes.append(item)
            stack.extend(reversed(list(item.values())))
        elif isinstance(item, list):
            stack.extend(reversed(item))
    return nodes


def _same_site(url, domain: str) -> bool:
    try:
        host = (urlsplit(url).hostname or "").removeprefix("www.")
    except (ValueError, TypeError, AttributeError):
        return False
    return host == domain


def find_organization(blocks: list[str], domain: str) -> Organization:
    """The organization that owns the page, or an empty Organization."""
    candidates = [n for n in _all_nodes(blocks) if _is_organization(n)]
    if not candidates:
        return Organization()
    # Prefer the one whose own URL matches the site we are reading.
    node = next(
        (n for n in candidates if _same_site(n.get("url"), domain)), candidates[0]
    )

    org = Organization(
        name=_text(node.get("name")) or _text(node.get("legalName")),
        description=_text(node.get("description")),
        industry=_text(node.get("industry")),
        address=_address(node.get("address")),
        same_as=[u for u in _as_list(node.get("sameAs")) if isinstance(u, str)],
    )
    contacts = [c for c in _as_list(node.get("contactPoint")) if isinstance(c, dict)]
    for item in [node, *contacts]:
        org.emails += [v for v in _as_list(item.get("email")) if isinstance(v, str)]
        org.phones += [v for v in _as_list(item.get("telephone")) if isinstance(v, str)]
    return org
