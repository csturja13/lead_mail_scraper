"""Numbers for the dashboard."""
from fastapi import APIRouter

from database import get_connection
from repositories import companies
from schemas import StatsOut

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=StatsOut)
def dashboard_stats():
    with get_connection() as conn:
        return companies.get_stats(conn)
