"""Download the collected companies as a CSV file."""
import re
from datetime import date

import pandas as pd
from fastapi import APIRouter, Query, Response

from database import get_connection
from repositories import companies

router = APIRouter(prefix="/api/export", tags=["export"])

COLUMNS = [
    "Company name", "Website", "Email", "Phone", "Location", "Industry",
    "Description", "Contact page", "Source URL",
]
SEPARATOR = "; "  # joins several emails or phones inside one cell

# Spreadsheet programs run text starting with these characters as a formula.
# Scraped text is untrusted ("CSV injection"), so such cells get a leading '.
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")
PLAIN_PHONE = re.compile(r"\+[0-9]{7,15}")  # our own normalized phone format


def safe_cell(value: object) -> str:
    """Text for one CSV cell: empty for missing data, safe against formulas."""
    if value is None:
        return ""
    text = str(value)
    if text.startswith(FORMULA_START) and not PLAIN_PHONE.fullmatch(text):
        return "'" + text
    return text


def build_csv(rows: list[dict]) -> bytes:
    """One line per company. Several emails or phones share one cell."""
    records = [
        {
            "Company name": safe_cell(row["name"]),
            "Website": safe_cell(row["website_url"]),
            "Email": SEPARATOR.join(safe_cell(e) for e in row["emails"]),
            "Phone": SEPARATOR.join(safe_cell(p) for p in row["phones"]),
            # Companies rarely state a "location"; the address is the next best.
            "Location": safe_cell(row["location"] or row["address"]),
            "Industry": safe_cell(row["industry"]),
            "Description": safe_cell(row["description"]),
            "Contact page": safe_cell(row["contact_page_url"]),
            "Source URL": safe_cell(row["source_url"]),
        }
        for row in rows
    ]
    frame = pd.DataFrame(records, columns=COLUMNS)  # no rows -> header only
    text = frame.to_csv(index=False, lineterminator="\r\n")
    # The BOM makes Excel read the file as UTF-8 (names with accents, etc.).
    return ("﻿" + text).encode("utf-8")


@router.get("/csv")
def export_csv(
    search: str | None = Query(None, max_length=100),
    has_email: bool | None = None,
):
    """All companies matching the same filters as the dashboard table."""
    with get_connection() as conn:
        rows = companies.export_companies(conn, search=search, has_email=has_email)
    filename = f"companies_{date.today().isoformat()}.csv"
    return Response(
        content=build_csv(rows),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
