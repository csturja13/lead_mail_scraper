"""Phase 8 checks: the CSV export. Needs the database from Phase 2.

Creates a few test companies, downloads the CSV through the API, and deletes
the test data again at the end.
"""
import csv
import io

from fastapi.testclient import TestClient

from database import get_connection
from main import app
from repositories import companies

TAG = "phase8-check.test"
HEADER = [
    "Company name", "Website", "Email", "Phone", "Location", "Industry",
    "Description", "Contact page", "Source URL",
]


def check(condition: bool, label: str) -> None:
    if not condition:
        raise SystemExit(f"FAILED: {label}")
    print(f"OK  {label}")


def add_company(conn, domain: str, **fields) -> int:
    return companies.upsert_company(conn, {
        "domain": f"{domain}.{TAG}", "source_url": f"https://{domain}.{TAG}/",
        **fields,
    })


def create_test_data() -> None:
    with get_connection() as conn:
        multi = add_company(conn, "multi", name="Multi Contact Ltd",
                            website_url=f"https://multi.{TAG}/",
                            address="12 Test Road, Dhaka", industry="Software",
                            description='Says "hello", has commas, and\na new line',
                            contact_page_url=f"https://multi.{TAG}/contact")
        for email in ("info@multi.test", "sales@multi.test"):
            companies.add_email(conn, multi, email, "https://multi.test/")
        for phone in ("+8801700000001", "+8801700000002"):
            companies.add_phone(conn, multi, phone, "https://multi.test/")

        add_company(conn, "empty")  # no name and no contacts at all

        evil = add_company(conn, "evil", name='=HYPERLINK("http://evil.test","x")',
                           description="@SUM(1+1)", location="-2+3")
        companies.add_email(conn, evil, "-bad@evil.test", "https://evil.test/")

        add_company(conn, "unicode", name="Café Ltd – বাংলা")


def cleanup() -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM companies WHERE domain LIKE %s", (f"%.{TAG}",))


def parse(response) -> list[dict]:
    text = response.content.decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text, newline="")))


def run(client: TestClient) -> None:
    response = client.get("/api/export/csv", params={"search": TAG})
    check(response.status_code == 200, "export succeeds")
    check(response.headers["content-type"].startswith("text/csv"), "content type is CSV")
    check("attachment" in response.headers["content-disposition"]
          and ".csv" in response.headers["content-disposition"],
          "browser is told to download a .csv file")
    check(response.content.startswith(b"\xef\xbb\xbf"), "UTF-8 byte order mark for Excel")
    check(response.content.decode("utf-8-sig").splitlines()[0] == ",".join(HEADER),
          "header row has the required columns in order")

    rows = {row["Website"] or row["Company name"]: row for row in parse(response)}
    check(len(parse(response)) == 4, "one line per company")

    multi = rows[f"https://multi.{TAG}/"]
    check(multi["Email"] == "info@multi.test; sales@multi.test",
          "several emails share one cell, none lost")
    check(multi["Phone"] == "+8801700000001; +8801700000002",
          "several phones share one cell, '+' kept")
    check(multi["Location"] == "12 Test Road, Dhaka", "address used when location is empty")
    check(multi["Description"] == 'Says "hello", has commas, and\na new line',
          "commas, quotes and new lines survive")
    check(multi["Contact page"] == f"https://multi.{TAG}/contact"
          and multi["Source URL"] == f"https://multi.{TAG}/", "contact page and source URL")

    empty = next(r for r in parse(response) if r["Source URL"] == f"https://empty.{TAG}/")
    check(all(value == "" for key, value in empty.items() if key != "Source URL"),
          "missing data is an empty cell, not 'None' or 'nan'")

    evil = next(r for r in parse(response) if "evil" in r["Source URL"])
    check(evil["Company name"].startswith("'="), "formula in name neutralised")
    check(evil["Description"].startswith("'@"), "formula in description neutralised")
    check(evil["Location"] == "'-2+3", "formula in location neutralised")
    check(evil["Email"] == "'-bad@evil.test", "formula-like email neutralised")

    check(any(r["Company name"] == "Café Ltd – বাংলা" for r in parse(response)),
          "accents and Bengali text survive")

    only = parse(client.get("/api/export/csv", params={"search": "multi." + TAG}))
    check(len(only) == 1, "search filter applies to the export")
    with_email = parse(client.get("/api/export/csv",
                                  params={"search": TAG, "has_email": "true"}))
    check(len(with_email) == 2, "has_email filter applies to the export")
    listed = client.get("/api/companies", params={"search": TAG, "has_email": "false"})
    exported = parse(client.get("/api/export/csv",
                                params={"search": TAG, "has_email": "false"}))
    check(len(exported) == listed.json()["total"] == 2,
          "export matches what the table shows")

    nothing = client.get("/api/export/csv", params={"search": "zzz-no-match-zzz"})
    check(nothing.status_code == 200 and parse(nothing) == []
          and nothing.content.decode("utf-8-sig").startswith("Company name"),
          "empty result gives a header-only file")
    check(client.get("/api/export/csv", params={"search": "x" * 101}).status_code == 422,
          "over-long search rejected")


if __name__ == "__main__":
    create_test_data()
    try:
        with TestClient(app) as client:
            run(client)
    finally:
        cleanup()
    print("\nAll Phase 8 checks passed. Test data was deleted.")
