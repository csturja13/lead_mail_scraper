"""FastAPI entry point."""
import logging

import psycopg
from fastapi import FastAPI, HTTPException

from database import check_connection

logger = logging.getLogger("uvicorn.error")

app = FastAPI(title="Lead Generation Tool", version="0.1.0")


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
        # Details go to the terminal only, not to the API client.
        logger.exception("Database connection failed")
        raise HTTPException(status_code=503, detail="Database unavailable")
    return {"status": "ok", "database": info["database"]}
