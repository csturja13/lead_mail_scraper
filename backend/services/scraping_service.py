"""Save crawl results to the database. (Background jobs come in Phase 6.)"""
from psycopg import Connection

from repositories import companies
from scraper.site_crawler import CrawlResult

MAX_DESCRIPTION = 2000


def save_result(conn: Connection, result: CrawlResult) -> int | None:
    """Insert or update one company. Returns its id, or None if no data.

    Companies are matched by domain, so scraping a site again updates it.
    The caller commits, so each company is saved completely or not at all.
    """
    info = result.company
    if info is None:
        return None

    description = info.description
    company_id = companies.upsert_company(conn, {
        "name": info.name,
        "website_url": info.website_url,
        "domain": info.domain,
        "contact_page_url": result.contact_page_url,
        "about_page_url": result.about_page_url,
        "address": info.address,
        "industry": info.industry,
        "description": description[:MAX_DESCRIPTION] if description else None,
        "source_url": info.source_url,
    })
    for email, source in result.emails.items():
        companies.add_email(conn, company_id, email, source)
    for phone, source in result.phones.items():
        companies.add_phone(conn, company_id, phone, source)
    for url, (platform, source) in result.social_links.items():
        companies.add_social_link(conn, company_id, platform, url, source)
    return company_id
