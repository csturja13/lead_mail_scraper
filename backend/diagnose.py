"""Look for setup problems:  python diagnose.py

Each line says OK, WARN or FAIL, and FAIL lines say how to fix the problem.
"""
import importlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
problems = 0


def report(status: str, label: str, hint: str = "") -> None:
    global problems
    print(f"{status:5} {label}")
    if hint:
        print(f"        -> {hint}")
    if status == "FAIL":
        problems += 1


def main() -> int:
    # --- Python and packages ---
    ok = sys.version_info >= (3, 10)
    report("OK" if ok else "FAIL", f"Python {sys.version.split()[0]}",
           "" if ok else "Python 3.10 or newer is required")
    if sys.prefix == sys.base_prefix:
        report("WARN", "Virtual environment is not active",
               r"Run .\.venv\Scripts\Activate.ps1 first")

    modules = {"fastapi": "fastapi", "uvicorn": "uvicorn", "psycopg": "psycopg",
               "dotenv": "python-dotenv", "requests": "requests",
               "bs4": "beautifulsoup4", "protego": "protego",
               "pandas": "pandas", "httpx": "httpx"}
    missing = []
    for module, package in modules.items():
        try:
            importlib.import_module(module)
        except ImportError:
            missing.append(package)
    report("OK" if not missing else "FAIL", "Python packages",
           "" if not missing else "Run: pip install -r requirements.txt  (missing: "
           + ", ".join(missing) + ")")
    if missing:
        return 1

    # --- settings ---
    from config import settings
    env_file = HERE / ".env"
    if env_file.exists():
        report("OK", ".env file")
    elif settings.db_password:
        report("WARN", "No .env file (using environment variables instead)")
    else:
        report("FAIL", ".env file", "Copy .env.example to .env and set DB_PASSWORD")
    if not settings.db_password:
        report("WARN", "DB_PASSWORD is empty", "Put your PostgreSQL password in .env")
    agent = settings.user_agent
    report("OK" if "@" in agent and "you@example.com" not in agent else "WARN",
           f"User-Agent: {agent}",
           "Put your real contact email in SCRAPER_USER_AGENT so website owners can reach you")

    # --- database ---
    import psycopg
    from database import get_connection
    try:
        with get_connection() as conn:
            report("OK", f"Connected to {settings.db_name} on "
                         f"{settings.db_host}:{settings.db_port}")
            tables = {row["table_name"] for row in conn.execute(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public'").fetchall()}
            needed = {"companies", "company_emails", "company_phones",
                      "company_social_links", "scraping_jobs", "scraping_sources"}
            gaps = sorted(needed - tables)
            report("OK" if not gaps else "FAIL", "Database tables",
                   "" if not gaps else "Missing: " + ", ".join(gaps)
                   + r". Run: psql ... -f sql\schema.sql")
            if not gaps:
                counts = conn.execute(
                    "SELECT (SELECT count(*) FROM companies) AS c, "
                    "(SELECT count(*) FROM scraping_jobs) AS j").fetchone()
                print(f"        {counts['c']} companies, {counts['j']} jobs stored")
    except psycopg.OperationalError as error:
        text = str(error).lower()
        if "password authentication" in text:
            hint = "Wrong DB_PASSWORD or DB_USER in .env"
        elif "does not exist" in text:
            hint = "Create the database (see the README, step 'Create the database')"
        else:
            hint = ("PostgreSQL is not running or DB_HOST/DB_PORT are wrong. "
                    "Start the service in services.msc")
        report("FAIL", "Database connection", hint)

    # --- API (optional) ---
    import requests
    try:
        requests.get("http://127.0.0.1:8000/api/health", timeout=2).raise_for_status()
        report("OK", "API is running at http://127.0.0.1:8000")
    except requests.RequestException:
        report("WARN", "API is not running at http://127.0.0.1:8000",
               "Start it with: uvicorn main:app --reload   (fine if you are only testing)")

    print()
    print("No problems found." if not problems else f"{problems} problem(s) found.")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
