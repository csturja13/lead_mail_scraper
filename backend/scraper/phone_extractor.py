"""Find phone numbers. (Full normalization is added in Phase 5.)

Plain text is full of numbers (prices, dates, IDs), so a number in the text
is only accepted if it starts with "+" or follows a word such as "Phone".
"""
import re
from urllib.parse import unquote

NUMBER = r"\d[\d ().\-‐-–]{5,20}\d"
INTERNATIONAL = re.compile(r"(?<![\w+])\+" + NUMBER + r"(?!\w)")
LABELLED = re.compile(
    r"\b(?:phone|telephone|tel|mobile|cell|hotline|call(?: us)?)\b"
    r"(?: ?(?:number|no))?[ .:#\-]{0,4}"
    r"((?:\+|\()?" + NUMBER + r")(?!\w)",
    re.IGNORECASE,
)


def _digits(phone: str) -> str:
    return re.sub(r"\D", "", phone)


def extract_phones(text: str, tel_links: list[str], structured: list[str]) -> list[str]:
    """Unique phone numbers; the most reliable sources come first."""
    candidates = [
        unquote(link.split(":", 1)[1]).split(";")[0] for link in tel_links
    ]
    candidates += structured
    candidates += INTERNATIONAL.findall(text)
    candidates += LABELLED.findall(text)

    results, seen = [], set()
    for value in candidates:
        phone = " ".join(value.split())
        digits = _digits(phone)
        # Real numbers have 7 to 15 digits and are not one repeated digit.
        if not 7 <= len(digits) <= 15 or len(set(digits)) == 1:
            continue
        if len(phone) > 30 or digits in seen:
            continue
        seen.add(digits)
        results.append(phone)
    return results
