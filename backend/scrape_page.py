"""Try the scraper on one page:  python scrape_page.py https://example.com/"""
import sys

from scraper.crawler import Fetcher
from scraper.errors import FetchError
from scraper.extractor import parse_html


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scrape_page.py <url>")
        return 2

    try:
        with Fetcher() as fetcher:
            page = fetcher.fetch(sys.argv[1])
    except FetchError as error:
        print(f"{type(error).__name__}: {error}")
        return 1

    parsed = parse_html(page.content, page.url, page.encoding)
    print(f"Final URL:   {page.url}")
    print(f"Title:       {parsed.title}")
    print(f"Description: {parsed.description}")
    print(f"Headings:    {parsed.headings[:5]}")
    print(f"Links:       {len(parsed.links)}")
    for link in parsed.links[:10]:
        print(f"  {link}")
    print(f"Text start:  {parsed.text[:200]}")
    return 0


if __name__ == "__main__":
    # Avoid crashes when a Windows console cannot show some characters.
    sys.stdout.reconfigure(errors="replace")
    raise SystemExit(main())
