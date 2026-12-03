"""Run every check script and show a summary:  python run_checks.py

Needs PostgreSQL running with the schema from Phase 2. No internet is used.
"""
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = [
    ("Database queries (Phase 2)", "check_crud.py"),
    ("Safe fetching (Phase 3)", "check_scraper.py"),
    ("Extraction (Phase 4)", "check_extraction.py"),
    ("Crawling and cleaning (Phase 5)", "check_crawling.py"),
    ("API and jobs (Phase 6)", "check_api.py"),
    ("CSV export (Phase 8)", "check_export.py"),
]


def main() -> int:
    failed = []
    for label, script in SCRIPTS:
        started = time.monotonic()
        try:
            result = subprocess.run(
                [sys.executable, script], cwd=HERE, capture_output=True,
                text=True, encoding="utf-8", errors="replace", timeout=300,
            )
            passed = result.returncode == 0
            output = (result.stdout + result.stderr).strip()
        except subprocess.TimeoutExpired:
            passed, output = False, "Timed out after 300 seconds"
        seconds = time.monotonic() - started
        print(f"{'PASS' if passed else 'FAIL'}  {label:36} {seconds:5.1f}s")
        if not passed:
            failed.append(label)
            print("\n".join("      " + line for line in output.splitlines()[-15:]))

    print()
    if failed:
        print(f"{len(failed)} of {len(SCRIPTS)} check groups FAILED.")
        print("Run  python diagnose.py  to look for setup problems.")
        return 1
    print(f"All {len(SCRIPTS)} check groups passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
