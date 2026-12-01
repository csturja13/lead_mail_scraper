"""Pick out company social media profiles from a list of links."""
from urllib.parse import parse_qs, urlsplit

PLATFORMS = {
    "linkedin.com": "linkedin",
    "facebook.com": "facebook",
    "instagram.com": "instagram",
    "twitter.com": "x",
    "x.com": "x",
    "youtube.com": "youtube",
}
# First path segments that are share buttons or single posts, not profiles.
NOT_PROFILES = {
    "share", "sharer", "sharer.php", "share.php", "intent", "plugins",
    "dialog", "tr", "p", "reel", "explore", "hashtag", "search", "watch",
    "login", "home", "privacy", "policies", "legal", "events", "groups",
}


def _profile(url: str) -> tuple[str, str] | None:
    """(platform, clean URL) if the link looks like a profile, else None."""
    try:
        parts = urlsplit(url.strip())
        host = (parts.hostname or "").removeprefix("www.").removeprefix("m.")
    except ValueError:
        return None

    # Country versions of LinkedIn look like bd.linkedin.com.
    if host.endswith(".linkedin.com"):
        host = "linkedin.com"
    platform = PLATFORMS.get(host)
    segments = [s for s in parts.path.split("/") if s]
    if parts.scheme not in ("http", "https") or not platform or not segments:
        return None

    first = segments[0].lower()
    if platform == "linkedin":
        # Company pages only. /in/ pages belong to individual people.
        if first not in ("company", "school", "showcase") or len(segments) < 2:
            return None
        segments = segments[:2]
    elif platform == "youtube":
        if first.startswith("@"):
            segments = segments[:1]
        elif first in ("channel", "c", "user") and len(segments) > 1:
            segments = segments[:2]
        else:
            return None
    elif platform == "facebook" and first == "profile.php":
        page_id = parse_qs(parts.query).get("id")
        if not page_id:
            return None
        return platform, f"https://{host}/profile.php?id={page_id[0]}"
    elif first in NOT_PROFILES or (platform != "facebook" and len(segments) > 1):
        return None
    elif platform == "facebook" and len(segments) > 1 and first != "pages":
        return None  # e.g. /SomePage/posts/123

    return platform, f"https://{host}/" + "/".join(segments)


def extract_social_links(urls: list[str]) -> list[dict]:
    results = {}
    for url in urls:
        found = _profile(url)
        if found:
            platform, clean = found
            results.setdefault(clean.lower(), {"platform": platform, "url": clean})
    return list(results.values())
