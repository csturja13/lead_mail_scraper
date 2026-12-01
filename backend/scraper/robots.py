"""robots.txt rules for one website."""
from protego import Protego

ALLOW_ALL = ""
DISALLOW_ALL = "User-agent: *\nDisallow: /"


def rules_for_response(status_code: int, text: str) -> Protego:
    """Turn the robots.txt response into rules, erring on the side of caution."""
    if 200 <= status_code < 300:
        return Protego.parse(text)
    # 401/403: access refused. 429 and 5xx: the rules are unknown.
    if status_code in (401, 403, 429) or status_code >= 500:
        return Protego.parse(DISALLOW_ALL)
    # Other 4xx (usually 404): the site has no robots.txt.
    return Protego.parse(ALLOW_ALL)
