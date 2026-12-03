"""Phase 6 checks. Runs the API in memory against your PostgreSQL database.

Needs the database from Phase 2. The website is faked, so no internet is
used. Everything this script creates is deleted again at the end.
"""
from fastapi.testclient import TestClient

import services.scraping_service as scraping_service
from check_crawling import BASE, FakeFetcher, SITE
from database import get_connection
from main import app
from repositories import jobs

DOMAIN = "phase5-check.test"  # the fake site from the Phase 5 checks


class FakeSession(FakeFetcher):
    """FakeFetcher that also works in a "with" block."""

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        pass


def check(condition: bool, label: str) -> None:
    if not condition:
        raise SystemExit(f"FAILED: {label}")
    print(f"OK  {label}")


def cleanup(job_ids: list[int]) -> None:
    with get_connection() as conn:
        conn.execute("DELETE FROM companies WHERE domain = %s", (DOMAIN,))
        if job_ids:
            conn.execute("DELETE FROM scraping_jobs WHERE id = ANY(%s)", (job_ids,))


def run(client: TestClient, job_ids: list[int]) -> None:
    def start(body: dict):
        response = client.post("/api/scrape/start", json=body)
        if response.status_code == 202:
            job_ids.append(response.json()["job_id"])
        return response

    # --- input validation ---
    check(start({"urls": []}).status_code == 422, "empty URL list rejected")
    check(start({"urls": ["not a url"]}).status_code == 422, "invalid URL rejected")
    check(start({"urls": [f"a{i}.com" for i in range(21)]}).status_code == 422,
          "too many URLs rejected")
    check(client.get("/api/companies?page_size=1000").status_code == 422,
          "page size limit enforced")
    check(client.get("/api/scrape/status/999999999").status_code == 404,
          "unknown job gives 404")
    check(client.get("/api/scrape/status/99999999999999999999").status_code == 422,
          "huge id rejected")

    # --- a successful job (fake website) ---
    scraping_service.Fetcher = lambda: FakeSession(SITE)
    before = client.get("/api/dashboard/stats").json()
    response = start({
        "urls": [BASE + "/", "https://www.phase5-check.test/#top", "nothing.invalid"],
        "keyword": "  testing ", "location": "",
    })
    check(response.status_code == 202 and response.json()["status"] == "pending",
          "job accepted")
    job = client.get(f"/api/scrape/status/{response.json()['job_id']}").json()
    # TestClient waits for the background task, so the job is already done.
    check(job["status"] == "completed", "job completed")
    check(job["keyword"] == "testing" and job["location"] is None,
          "keyword and location cleaned")
    check(job["total_sources"] == 2 and job["finished_sources"] == 2,
          "duplicate URL merged, all sources finished")
    check(job["successful_sources"] == 1 and job["failed_sources"] == 1,
          "one source succeeded, one failed")
    check(any("HTTP 404" in (s["error_message"] or "") for s in job["sources"]),
          "failure reason is recorded")

    # --- reading the data ---
    found = client.get("/api/companies", params={"search": "phase5"}).json()
    check(found["total"] == 1, "search finds the company")
    company = found["items"][0]
    check(company["email_count"] == 2 and company["phone_count"] == 1,
          "list shows contact counts")
    check(client.get("/api/companies", params={"search": "%"}).json()["total"] == 0,
          "% in search is not a wildcard")
    check(client.get("/api/companies", params={"search": "sales@phase5"}).json()
          ["total"] == 1, "search finds companies by email")
    with_email = client.get("/api/companies", params={"has_email": "true"}).json()
    check(any(c["id"] == company["id"] for c in with_email["items"]),
          "has_email filter")
    detail = client.get(f"/api/companies/{company['id']}").json()
    check(len(detail["emails"]) == 2 and detail["phones"][0]["phone"]
          == "+8801700000001", "detail has emails and phones")
    after = client.get("/api/dashboard/stats").json()
    check(after["total_companies"] == before["total_companies"] + 1
          and after["total_emails"] == before["total_emails"] + 2,
          "dashboard stats updated")

    # --- a job that fails ---
    scraping_service.Fetcher = lambda: FakeSession({})
    failed = start({"urls": ["https://unreachable.phase6-check.test/"]})
    job = client.get(f"/api/scrape/status/{failed.json()['job_id']}").json()
    check(job["status"] == "failed" and job["error_message"], "failed job reported")

    # --- crash handling and server restart ---
    class Broken:
        def __enter__(self):
            raise RuntimeError("boom")
        def __exit__(self, *exc_info):
            pass
    scraping_service.Fetcher = lambda: Broken()
    crashed = start({"urls": ["https://crash.phase6-check.test/"]})
    check(client.get(f"/api/scrape/status/{crashed.json()['job_id']}").json()
          ["status"] == "failed", "crash inside a crawl does not break the API")

    with get_connection() as conn:
        stuck = jobs.create_job(conn, ["https://stuck.phase6-check.test/"])
        jobs.start_job(conn, stuck)
        job_ids.append(stuck)
        check(jobs.mark_interrupted_jobs(conn) >= 1, "interrupted jobs found")
    stuck_job = client.get(f"/api/scrape/status/{stuck}").json()
    check(stuck_job["status"] == "failed"
          and stuck_job["sources"][0]["status"] == "skipped",
          "interrupted job marked failed")

    # --- browser access and deleting ---
    preflight = client.options("/api/companies", headers={
        "Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    check(preflight.headers.get("access-control-allow-origin")
          == "http://localhost:5173", "React app origin allowed (CORS)")
    evil = client.options("/api/companies", headers={
        "Origin": "http://evil.test", "Access-Control-Request-Method": "GET"})
    check("access-control-allow-origin" not in evil.headers, "other origins refused")

    check(client.delete(f"/api/companies/{company['id']}").status_code == 204,
          "company deleted")
    check(client.get(f"/api/companies/{company['id']}").status_code == 404,
          "deleted company is gone")
    check(client.delete(f"/api/companies/{company['id']}").status_code == 404,
          "deleting twice gives 404")


if __name__ == "__main__":
    original_fetcher = scraping_service.Fetcher
    created: list[int] = []
    cleanup([])  # remove test data left behind by an earlier interrupted run
    try:
        with TestClient(app) as client:  # "with" also runs the startup code
            run(client, created)
    finally:
        scraping_service.Fetcher = original_fetcher
        cleanup(created)
    print("\nAll Phase 6 checks passed. Test data was deleted.")
