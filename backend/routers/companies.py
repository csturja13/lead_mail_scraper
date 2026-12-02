"""Endpoints for reading and deleting collected companies."""
from fastapi import APIRouter, HTTPException, Query, Response

from database import get_connection
from repositories import companies
from schemas import CompanyDetail, CompanyList, RecordId

router = APIRouter(prefix="/api/companies", tags=["companies"])


@router.get("", response_model=CompanyList)
def list_companies(
    search: str | None = Query(None, max_length=100),
    has_email: bool | None = None,
    page: int = Query(1, ge=1, le=100_000),
    page_size: int = Query(20, ge=1, le=100),
):
    with get_connection() as conn:
        return companies.list_companies(
            conn, search=search, has_email=has_email, page=page, page_size=page_size
        )


@router.get("/{company_id}", response_model=CompanyDetail)
def get_company(company_id: RecordId):
    with get_connection() as conn:
        company = companies.get_company(conn, company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Company not found")
    return company


@router.delete("/{company_id}", status_code=204)
def delete_company(company_id: RecordId):
    with get_connection() as conn:
        deleted = companies.delete_company(conn, company_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Company not found")
    return Response(status_code=204)
