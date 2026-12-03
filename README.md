# Lead Generation Tool

Local B2B lead generation and web scraping app (FastAPI, PostgreSQL, React).

## Status
- Phase 1: project setup and PostgreSQL connection
- Phase 2: database schema and raw SQL CRUD
- Phase 3: safe page fetching and basic parsing
- Phase 4: email, phone, name and social link extraction
- Phase 5: contact page discovery, crawl limits, deduplication, cleaning
- Phase 6: REST API and background scraping jobs
- Phase 7: React dashboard

## Run the backend (PowerShell)
    cd backend
    .\.venv\Scripts\Activate.ps1
    uvicorn main:app --reload

## Run the frontend (second PowerShell window)
    cd frontend
    npm install        # first time only
    npm run dev        # http://localhost:5173
