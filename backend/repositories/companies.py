"""SQL for companies and their emails, phones and social links.

Every function takes an open connection, so the caller decides what belongs
in one transaction. Values are always passed as parameters (%s), never
pasted into the SQL text, which prevents SQL injection.
"""
from psycopg import Connection

COMPANY_FIELDS = (
    "name", "website_url", "domain", "contact_page_url", "about_page_url",
    "address", "location", "industry", "description", "source_url",
)


def _clean(value: str | None) -> str | None:
    """Trim text and turn empty strings into NULL."""
    if value is None:
        return None
    return value.strip() or None


def upsert_company(conn: Connection, data: dict) -> int:
    """Insert a company, or update the one with the same domain.

    New NULL values never overwrite existing data, and the first
    source_url is kept. Without a domain, a new row is always inserted.
    """
    values = {field: _clean(data.get(field)) for field in COMPANY_FIELDS}
    if values["domain"]:
        values["domain"] = values["domain"].lower()

    row = conn.execute(
        """
        INSERT INTO companies (
            name, website_url, domain, contact_page_url, about_page_url,
            address, location, industry, description, source_url
        ) VALUES (
            %(name)s, %(website_url)s, %(domain)s, %(contact_page_url)s,
            %(about_page_url)s, %(address)s, %(location)s, %(industry)s,
            %(description)s, %(source_url)s
        )
        ON CONFLICT (domain) DO UPDATE SET
            name             = COALESCE(EXCLUDED.name, companies.name),
            website_url      = COALESCE(EXCLUDED.website_url, companies.website_url),
            contact_page_url = COALESCE(EXCLUDED.contact_page_url, companies.contact_page_url),
            about_page_url   = COALESCE(EXCLUDED.about_page_url, companies.about_page_url),
            address          = COALESCE(EXCLUDED.address, companies.address),
            location         = COALESCE(EXCLUDED.location, companies.location),
            industry         = COALESCE(EXCLUDED.industry, companies.industry),
            description      = COALESCE(EXCLUDED.description, companies.description),
            updated_at       = now()
        RETURNING id
        """,
        values,
    ).fetchone()
    return row["id"]


def add_email(conn: Connection, company_id: int, email: str, source_url: str) -> None:
    conn.execute(
        """
        INSERT INTO company_emails (company_id, email, source_url)
        VALUES (%s, %s, %s)
        ON CONFLICT (company_id, email) DO NOTHING
        """,
        (company_id, email.strip().lower(), source_url),
    )


def add_phone(conn: Connection, company_id: int, phone: str, source_url: str) -> None:
    conn.execute(
        """
        INSERT INTO company_phones (company_id, phone, source_url)
        VALUES (%s, %s, %s)
        ON CONFLICT (company_id, phone) DO NOTHING
        """,
        (company_id, phone.strip(), source_url),
    )


def add_social_link(
    conn: Connection, company_id: int, platform: str, url: str, source_url: str
) -> None:
    conn.execute(
        """
        INSERT INTO company_social_links (company_id, platform, url, source_url)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (company_id, url) DO NOTHING
        """,
        (company_id, platform.strip().lower(), url.strip(), source_url),
    )


def get_company(conn: Connection, company_id: int) -> dict | None:
    """One company with all its related rows, or None if it does not exist."""
    company = conn.execute(
        "SELECT * FROM companies WHERE id = %s", (company_id,)
    ).fetchone()
    if company is None:
        return None

    company["emails"] = conn.execute(
        "SELECT email, source_url FROM company_emails "
        "WHERE company_id = %s ORDER BY id",
        (company_id,),
    ).fetchall()
    company["phones"] = conn.execute(
        "SELECT phone, source_url FROM company_phones "
        "WHERE company_id = %s ORDER BY id",
        (company_id,),
    ).fetchall()
    company["social_links"] = conn.execute(
        "SELECT platform, url, source_url FROM company_social_links "
        "WHERE company_id = %s ORDER BY id",
        (company_id,),
    ).fetchall()
    return company


MAX_EXPORT_ROWS = 50_000


def _build_filter(search: str | None, has_email: bool | None) -> tuple[str, dict]:
    """The WHERE clause shared by the list and the CSV export.

    search:    text found in the name, domain, industry, location or an email
    has_email: True = only companies with emails, False = only without
    """
    pattern = None
    if _clean(search):
        # Treat % and _ typed by the user as ordinary characters.
        escaped = (
            search.strip()
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
        )
        pattern = f"%{escaped}%"

    # A fixed piece of SQL written by us; the user's input stays a parameter.
    where = """
        WHERE (
            %(pattern)s::text IS NULL
            OR companies.name     ILIKE %(pattern)s
            OR companies.domain   ILIKE %(pattern)s
            OR companies.industry ILIKE %(pattern)s
            OR companies.location ILIKE %(pattern)s
            OR EXISTS (SELECT 1 FROM company_emails e
                       WHERE e.company_id = companies.id
                         AND e.email ILIKE %(pattern)s)
        ) AND (
            %(has_email)s::boolean IS NULL
            OR EXISTS (SELECT 1 FROM company_emails e2
                       WHERE e2.company_id = companies.id) = %(has_email)s
        )
    """
    return where, {"pattern": pattern, "has_email": has_email}


def list_companies(
    conn: Connection, search: str | None = None, has_email: bool | None = None,
    page: int = 1, page_size: int = 20,
) -> dict:
    """One page of companies, newest first."""
    page = max(page, 1)
    page_size = min(max(page_size, 1), 100)
    where, params = _build_filter(search, has_email)
    params = {**params, "limit": page_size, "offset": (page - 1) * page_size}

    total = conn.execute(
        "SELECT count(*) AS total FROM companies " + where, params
    ).fetchone()["total"]
    items = conn.execute(
        """
        SELECT companies.*,
               (SELECT count(*) FROM company_emails e3
                WHERE e3.company_id = companies.id) AS email_count,
               (SELECT count(*) FROM company_phones p
                WHERE p.company_id = companies.id) AS phone_count
        FROM companies
        """ + where
        + " ORDER BY companies.created_at DESC, companies.id DESC"
        + " LIMIT %(limit)s OFFSET %(offset)s",
        params,
    ).fetchall()
    return {"items": items, "total": total, "page": page, "page_size": page_size}


def export_companies(
    conn: Connection, search: str | None = None, has_email: bool | None = None,
    limit: int = MAX_EXPORT_ROWS,
) -> list[dict]:
    """Every matching company (up to `limit`) with ALL its emails and phones.

    "emails" and "phones" are Python lists, so nothing is lost when a
    company has several. Newest companies come first.
    """
    where, params = _build_filter(search, has_email)
    params = {**params, "limit": limit}
    return conn.execute(
        """
        SELECT companies.name, companies.website_url, companies.location,
               companies.address, companies.industry, companies.description,
               companies.contact_page_url, companies.source_url,
               COALESCE((SELECT array_agg(em.email ORDER BY em.id)
                         FROM company_emails em
                         WHERE em.company_id = companies.id), ARRAY[]::text[]) AS emails,
               COALESCE((SELECT array_agg(ph.phone ORDER BY ph.id)
                         FROM company_phones ph
                         WHERE ph.company_id = companies.id), ARRAY[]::text[]) AS phones
        FROM companies
        """ + where
        + " ORDER BY companies.created_at DESC, companies.id DESC LIMIT %(limit)s",
        params,
    ).fetchall()


def delete_company(conn: Connection, company_id: int) -> bool:
    """Delete a company (related rows cascade). False if it was not found."""
    cursor = conn.execute("DELETE FROM companies WHERE id = %s", (company_id,))
    return cursor.rowcount == 1


def get_stats(conn: Connection) -> dict:
    return conn.execute(
        """
        SELECT
            (SELECT count(*) FROM companies) AS total_companies,
            (SELECT count(DISTINCT email) FROM company_emails) AS total_emails
        """
    ).fetchone()
