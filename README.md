# Lead Generation Tool

A small, locally hosted tool that collects **publicly listed business contact
details** (emails, phone numbers, social links, contact pages) from company
websites you give it, stores them in PostgreSQL, and shows them in a React
dashboard with CSV export. Free and open source; no paid APIs.

It does **not** search the internet for companies. You provide the website
URLs, and it reads those sites politely.

## What it does

- Reads company websites (home page, plus the Contact and About pages) and extracts: company name, website, emails, phone numbers, address, description, social profiles, and the page each value came from.
- Obeys robots.txt, waits between requests, limits pages per site, and blocks requests to private or internal addresses (SSRF protection).
- Stores results in PostgreSQL using raw SQL (psycopg 3, no ORM). Missing information is stored as NULL.
- Removes duplicate companies (same domain), emails, phones and URLs.
- Runs scraping as background jobs and shows progress in the dashboard.
- Exports the collected data to CSV.

## Architecture

    React dashboard (localhost:5173)
            |  REST / JSON (axios)
    FastAPI backend (127.0.0.1:8000)
            |-- routers/       HTTP endpoints
            |-- services/      background job logic
            |-- scraper/       fetching, parsing, extracting, crawling
            |-- repositories/  raw SQL
            |
    PostgreSQL: lead_generation_db

## Folder structure

    lead_generation_tool/
    |-- README.md
    |-- backend/
    |   |-- main.py              FastAPI app, CORS, startup
    |   |-- config.py            settings from environment / .env
    |   |-- database.py          PostgreSQL connection
    |   |-- schemas.py           Pydantic request/response models
    |   |-- routers/             scraping, companies, dashboard, export
    |   |-- services/            scraping_service.py (background jobs)
    |   |-- repositories/        companies.py, jobs.py (all SQL)
    |   |-- scraper/             crawler, url_safety, robots, extractors,
    |   |                        contact_finder, data_cleaner, site_crawler
    |   |-- sql/                 create_database.sql, schema.sql
    |   |-- check_*.py           automated checks
    |   |-- run_checks.py        runs every check
    |   |-- diagnose.py          finds setup problems
    |   |-- scrape_page.py, extract_company.py, crawl_sites.py
    |   |                        small command line tools for experiments
    |   |-- requirements.txt, .env.example
    |-- frontend/                React app (Vite)

## Setup on Windows (PowerShell + VS Code)

1. **Install** Python 3.12 or newer (tick "Add python.exe to PATH"), PostgreSQL (keep port 5432 and remember the `postgres` password), Node.js LTS **20.19 or newer**, and VS Code.
2. **Open the project folder** in VS Code: `code $HOME\Projects\lead_generation_tool`
3. **Create the virtual environment and install packages**

       cd backend
       python -m venv .venv
       Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
       .\.venv\Scripts\Activate.ps1
       python -m pip install --upgrade pip
       pip install -r requirements.txt

4. **Create the database** (replace `17` with your PostgreSQL version folder):

       $psql = "C:\Program Files\PostgreSQL\17\bin\psql.exe"
       & $psql -h 127.0.0.1 -U postgres -c "CREATE DATABASE lead_generation_db;"

5. **Create the tables**

       & $psql -h 127.0.0.1 -U postgres -d lead_generation_db -v ON_ERROR_STOP=1 -f sql\schema.sql

6. **Configure** (never commit `.env`)

       Copy-Item .env.example .env
       code .env

   Set `DB_PASSWORD`, and put your real contact email in `SCRAPER_USER_AGENT`
   so website owners can reach you.

7. **Check the setup:** `python diagnose.py`
8. **Start the backend:** `uvicorn main:app --reload` (API docs: http://127.0.0.1:8000/docs)
9. **Start the frontend** in a second terminal:

       cd frontend
       npm install
       npm run dev

10. **Open** http://localhost:5173
11. **Test:** run `python run_checks.py` in `backend` (PostgreSQL must be running).

## Configuration (backend/.env)

| Variable | Default | Meaning |
|---|---|---|
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` | 127.0.0.1, 5432, lead_generation_db, postgres | Database connection |
| `DB_PASSWORD` | (empty) | Database password |
| `SCRAPER_USER_AGENT` | LeadGenTool/0.1 | Sent to websites. Include a contact email. |
| `SCRAPER_TIMEOUT` | 10 | Seconds to wait for a response |
| `SCRAPER_DELAY` | 2 | Minimum seconds between requests to one website |
| `SCRAPER_MAX_BYTES` | 2000000 | Largest page that is downloaded |
| `SCRAPER_MAX_PAGES` | 5 | Page attempts per website |
| `SCRAPER_MAX_DEPTH` | 1 | Link depth (0 = only the URLs you give) |
| `SCRAPER_CONCURRENCY` | 3 | Websites crawled at the same time (max 8) |
| `CORS_ORIGINS` | localhost:5173, 127.0.0.1:5173 | Sites allowed to call the API |

Frontend: `VITE_API_URL` (default `http://127.0.0.1:8000`) in `frontend/.env`.

Fixed limits: 20 URLs per job, 5 redirects, ports 80/443 only, CSV export up
to 50,000 companies, 100 rows per page.

## Using the dashboard

1. Enter one or more website URLs (one per line) and press **Start scraping**. Keyword and location are saved with the job for your reference; they do not search anything.
2. Watch the job status. Each website shows success or the reason it failed.
3. Browse, search (name, domain, industry, location, email) and filter the table. Click a company for its details and the source page of each contact.
4. **Export CSV** downloads all companies matching the current search and filter.

## API

| Method and path | Purpose |
|---|---|
| `POST /api/scrape/start` | Start a job: `{"urls": [...], "keyword": "", "location": ""}` |
| `GET /api/scrape/status/{job_id}` | Job status and per-website results |
| `GET /api/companies` | List: `search`, `has_email`, `page`, `page_size` |
| `GET /api/companies/{id}` | One company with emails, phones, social links |
| `DELETE /api/companies/{id}` | Delete a company and its contacts |
| `GET /api/dashboard/stats` | Total companies and emails |
| `GET /api/export/csv` | CSV download; same `search` and `has_email` filters |
| `GET /api/health`, `/api/health/db` | Is the API / database reachable |

## CSV format

One line per company. Columns: Company name, Website, Email, Phone, Location,
Industry, Description, Contact page, Source URL.

- Several emails or phones are joined in one cell with `; `, so nothing is lost.
- Missing data is an empty cell.
- Location is the stated location, or the address when there is none.
- The file is UTF-8 with a byte order mark so Excel shows accents and Bengali correctly.
- Cells that begin with `=`, `+`, `-` or `@` get a leading `'` so a spreadsheet cannot run scraped text as a formula. Normalized phone numbers such as `+8801700000001` are left alone. Excel may still show a long phone number in scientific notation; format that column as Text, or import with Data > From Text/CSV.

## Ethics and safety

- Respects robots.txt (a site with an unreadable or forbidden robots.txt is skipped), uses delays, and identifies itself with a User-Agent.
- Never logs in, never solves or bypasses CAPTCHAs, stops a site when it answers 429 or 503, and never crawls social networks.
- Only collects business contact details that the site publishes. It does not decode hidden or obfuscated emails, and it ignores personal LinkedIn profiles.
- Blocks localhost, private, link-local and cloud-metadata addresses, re-checks every redirect, and checks the IP again when connecting.
- Email checks are syntax only. They do not prove a mailbox exists, and the tool never probes mail servers.
- **You** are responsible for using it lawfully. robots.txt is not a site's terms of service; read the terms, and follow the privacy and anti-spam laws that apply to you before contacting anyone.
- The API has no login. Run it only on your own computer; do not expose port 8000 to a network.

## Tests and troubleshooting

- `python run_checks.py` runs all automated checks (PostgreSQL required; no internet needed).
- `python diagnose.py` reports setup problems with a suggested fix for each.

| Problem | Fix |
|---|---|
| `password authentication failed` | Fix `DB_PASSWORD` in `.env` |
| `connection refused` | Start the PostgreSQL service (`services.msc`) |
| `relation ... does not exist` | Run `sql\schema.sql` (step 5) |
| `No module named ...` | Activate `.venv`, then `pip install -r requirements.txt` |
| Page says "Cannot reach the backend" | Start `uvicorn`, and open the app at localhost:5173 |
| Job stays "pending" | Another job is running; jobs run one at a time |
| A site fails with `robots.txt disallows` or `HTTP 403` | The site does not allow it. Do not work around this. |
| `Port 5173 is already in use` | Close the other `npm run dev` |

## Known limitations

- **JavaScript-only sites:** the scraper reads the HTML the server sends. Pages that build their content in the browser show little or nothing. Playwright is installed (`requirements.txt`) but not used yet; supporting it means running `playwright install chromium` and adding a rendering step in `scraper/crawler.py`.
- **No discovery:** it does not search for companies, and directory pages are not split into separate companies. Each URL is treated as one company website.
- **One company, two domains** appear as two companies.
- **Jobs run in memory** (FastAPI BackgroundTasks): a server restart loses a running job (it is marked failed on the next start), one job runs at a time, and there is no cancel button. A queue such as Celery or RQ would fix this.
- **Phone detection is cautious:** numbers in plain text are accepted only with a `+` or a label such as "Phone".
- **Industry** is read only from structured data and is otherwise empty. Company names from page titles are a best guess.

## Adding a new source later

Write a function that returns a list of company website URLs (for example from a
permitted directory's own API or an uploaded list), then pass them to
`POST /api/scrape/start` or `crawl_many()` in `scraper/site_crawler.py`. The
fetching, safety checks, extraction and storage are shared.
