"""Show what can be extracted:  python extract_company.py https://site/"""
import json
import sys
from dataclasses import asdict

from scraper.company_extractor import extract_company
from scraper.crawler import Fetcher
from scraper.errors import FetchError
from scraper.extractor import parse_html


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python extract_company.py <url>")
        return 2

    try:
        with Fetcher() as fetcher:
            page = fetcher.fetch(sys.argv[1])
    except FetchError as error:
        print(f"{type(error).__name__}: {error}")
        return 1

    parsed = parse_html(page.content, page.url, page.encoding)
    info = extract_company(parsed, page.url)
    print(json.dumps(asdict(info), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    raise SystemExit(main())
