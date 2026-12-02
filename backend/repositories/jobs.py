"""SQL for scraping jobs and the URLs (sources) belonging to each job."""
from psycopg import Connection


def create_job(
    conn: Connection, urls: list[str],
    keyword: str | None = None, location: str | None = None,
) -> int:
    """Create a pending job with one source row per URL."""
    job_id = conn.execute(
        "INSERT INTO scraping_jobs (keyword, location) VALUES (%s, %s) RETURNING id",
        (keyword, location),
    ).fetchone()["id"]

    for url in urls:
        conn.execute(
            """
            INSERT INTO scraping_sources (job_id, url) VALUES (%s, %s)
            ON CONFLICT (job_id, url) DO NOTHING
            """,
            (job_id, url),
        )
    return job_id


def start_job(conn: Connection, job_id: int) -> None:
    conn.execute(
        "UPDATE scraping_jobs SET status = 'running', started_at = now() "
        "WHERE id = %s",
        (job_id,),
    )


def finish_job(
    conn: Connection, job_id: int, status: str, error_message: str | None = None
) -> None:
    """status is 'completed' or 'failed'."""
    conn.execute(
        "UPDATE scraping_jobs SET status = %s, error_message = %s, "
        "finished_at = now() WHERE id = %s",
        (status, error_message, job_id),
    )


def update_source(
    conn: Connection, source_id: int, status: str,
    company_id: int | None = None, error_message: str | None = None,
) -> None:
    """status is 'success', 'failed' or 'skipped'."""
    conn.execute(
        "UPDATE scraping_sources SET status = %s, company_id = %s, "
        "error_message = %s, scraped_at = now() WHERE id = %s",
        (status, company_id, error_message, source_id),
    )


def get_job(conn: Connection, job_id: int) -> dict | None:
    """A job with its sources, or None if it does not exist."""
    job = conn.execute(
        "SELECT * FROM scraping_jobs WHERE id = %s", (job_id,)
    ).fetchone()
    if job is None:
        return None

    job["sources"] = conn.execute(
        "SELECT * FROM scraping_sources WHERE job_id = %s ORDER BY id",
        (job_id,),
    ).fetchall()
    return job


def mark_interrupted_jobs(conn: Connection) -> int:
    """Fail jobs left 'pending' or 'running' by a server that stopped.

    Background tasks live in memory, so a restart loses them. Returns the
    number of jobs that were marked as failed.
    """
    rows = conn.execute(
        "UPDATE scraping_jobs SET status = 'failed', finished_at = now(), "
        "error_message = 'Interrupted: the server stopped while this job was "
        "unfinished' WHERE status IN ('pending', 'running') RETURNING id"
    ).fetchall()
    if not rows:
        return 0
    conn.execute(
        "UPDATE scraping_sources SET status = 'skipped', "
        "error_message = 'Job was interrupted' "
        "WHERE status = 'pending' AND job_id = ANY(%s)",
        ([row["id"] for row in rows],),
    )
    return len(rows)
