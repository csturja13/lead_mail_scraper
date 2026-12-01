"""Crawl one or more company websites.

    python crawl_sites.py https://site-one/ https://site-two/
    python crawl_sites.py --save https://site-one/
"""
import argparse
import json
import sys
from dataclasses import asdict

from database import get_connection
from scraper.site_crawler import crawl_many
from services.scraping_service import save_result


def main() -> int:
    parser = argparse.ArgumentParser(description="Crawl company websites")
    parser.add_argument("urls", nargs="+")
    parser.add_argument("--save", action="store_true", help="store in PostgreSQL")
    args = parser.parse_args()

    results = crawl_many(args.urls)
    for result in results:
        print(json.dumps(asdict(result), indent=2, ensure_ascii=False))
        if args.save:
            # One transaction per company.
            with get_connection() as conn:
                company_id = save_result(conn, result)
            print(f"Saved with id {company_id}" if company_id else "Nothing to save")
    return 0 if any(r.company for r in results) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    raise SystemExit(main())
