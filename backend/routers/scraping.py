"""Endpoints that start scraping jobs and report their progress."""
from fastapi import APIRouter, BackgroundTasks, HTTPException

from database import get_connection
from repositories import jobs
from schemas import JobStatusOut, RecordId, ScrapeRequest, ScrapeStartResponse
from services import scraping_service

router = APIRouter(prefix="/api/scrape", tags=["scraping"])


@router.post("/start", response_model=ScrapeStartResponse, status_code=202)
def start_scrape(request: ScrapeRequest, background_tasks: BackgroundTasks):
    """Create a job and run it in the background (202 = accepted, not done)."""
    with get_connection() as conn:
        job_id = jobs.create_job(
            conn, request.urls, keyword=request.keyword, location=request.location
        )
    background_tasks.add_task(scraping_service.run_job, job_id)
    return {"job_id": job_id, "status": "pending"}


@router.get("/status/{job_id}", response_model=JobStatusOut)
def scrape_status(job_id: RecordId):
    with get_connection() as conn:
        job = jobs.get_job(conn, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    statuses = [source["status"] for source in job["sources"]]
    job["total_sources"] = len(statuses)
    job["successful_sources"] = statuses.count("success")
    job["failed_sources"] = statuses.count("failed") + statuses.count("skipped")
    job["finished_sources"] = job["successful_sources"] + job["failed_sources"]
    return job
