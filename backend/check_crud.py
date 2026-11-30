"""Phase 2 check: exercises every query, then rolls everything back."""
import psycopg

from database import get_connection
from repositories import companies, jobs

# .test is a reserved ending, so this can never clash with a real company.
DOMAIN = "phase2-check.test"
URL = f"https://{DOMAIN}/"


def check(condition: bool, label: str) -> None:
    if not condition:
        raise SystemExit(f"FAILED: {label}")
    print(f"OK  {label}")


def run(conn: psycopg.Connection) -> None:
    company_id = companies.upsert_company(conn, {
        "name": "Phase Two Test Co",
        "domain": DOMAIN.upper(),
        "website_url": URL,
        "industry": "",
        "source_url": URL,
    })
    check(company_id > 0, "create company")

    same_id = companies.upsert_company(conn, {
        "name": None, "domain": DOMAIN,
        "description": "Added later", "source_url": URL,
    })
    check(same_id == company_id, "same domain does not create a duplicate")

    for email in ("Info@phase2-check.test", "info@phase2-check.test"):
        companies.add_email(conn, company_id, email, URL)
    companies.add_phone(conn, company_id, "+8801000000000", URL)
    companies.add_social_link(
        conn, company_id, "LinkedIn", "https://linkedin.com/company/example", URL
    )

    company = companies.get_company(conn, company_id)
    check(company["name"] == "Phase Two Test Co", "NULL does not overwrite data")
    check(company["description"] == "Added later", "new data is merged")
    check(company["industry"] is None, "empty text is stored as NULL")
    check(len(company["emails"]) == 1, "duplicate email is ignored")
    check(len(company["phones"]) == 1, "phone saved")
    check(len(company["social_links"]) == 1, "social link saved")

    result = companies.list_companies(conn, search="phase two")
    check(any(c["id"] == company_id for c in result["items"]), "search finds it")
    check(companies.get_stats(conn)["total_companies"] >= 1, "dashboard stats")

    job_id = jobs.create_job(conn, [URL, URL], keyword="test")
    jobs.start_job(conn, job_id)
    source_id = jobs.get_job(conn, job_id)["sources"][0]["id"]
    jobs.update_source(conn, source_id, "success", company_id=company_id)
    jobs.finish_job(conn, job_id, "completed")
    job = jobs.get_job(conn, job_id)
    check(job["status"] == "completed", "job status updates")
    check(len(job["sources"]) == 1, "duplicate job URL is ignored")

    check(companies.delete_company(conn, company_id), "delete company")
    check(companies.get_company(conn, company_id) is None, "company is gone")
    left = conn.execute(
        "SELECT count(*) AS n FROM company_emails WHERE company_id = %s",
        (company_id,),
    ).fetchone()["n"]
    check(left == 0, "emails deleted with the company (cascade)")
    source = jobs.get_job(conn, job_id)["sources"][0]
    check(source["company_id"] is None, "job history is kept")


if __name__ == "__main__":
    with get_connection() as conn:
        try:
            run(conn)
        finally:
            conn.rollback()  # leave no test data behind
    print("\nAll Phase 2 checks passed. Test data was rolled back.")
