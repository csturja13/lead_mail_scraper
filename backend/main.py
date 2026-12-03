"""FastAPI entry point."""
import logging
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from config import settings
from database import check_connection, get_connection
from repositories import jobs
from routers import companies, dashboard, export, scraping

logger = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Background tasks are lost when the server stops, so jobs that were
    # still unfinished can never complete. Mark them as failed.
    try:
        with get_connection() as conn:
            count = jobs.mark_interrupted_jobs(conn)
        if count:
            logger.warning("Marked %s interrupted job(s) as failed", count)
    except psycopg.OperationalError:
        logger.warning("Database unavailable at startup")
    yield


app = FastAPI(title="Lead Generation Tool", version="1.0.0", lifespan=lifespan)

# Lets the React app (another origin, localhost:5173) call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type"],
)

app.include_router(scraping.router)
app.include_router(companies.router)
app.include_router(dashboard.router)
app.include_router(export.router)


@app.exception_handler(psycopg.OperationalError)
async def database_unavailable(request: Request, error: psycopg.OperationalError):
    # Details go to the terminal only, not to the API client.
    logger.error("Database error: %s", error)
    return JSONResponse(status_code=503, content={"detail": "Database unavailable"})


@app.get("/api/health")
def health():
    """Is the API itself running?"""
    return {"status": "ok"}


# A normal "def" (not "async def"): psycopg calls here block, and FastAPI
# runs normal functions in a thread pool so other requests are not stalled.
@app.get("/api/health/db")
def health_db():
    """Can the API reach PostgreSQL?"""
    try:
        info = check_connection()
    except psycopg.OperationalError:
        logger.exception("Database connection failed")
        raise HTTPException(status_code=503, detail="Database unavailable")
    return {"status": "ok", "database": info["database"]}
