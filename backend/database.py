"""PostgreSQL connection helpers (raw psycopg 3, no ORM)."""
import psycopg
from psycopg.rows import dict_row

from config import settings


def get_connection() -> psycopg.Connection:
    """Open a new database connection.

    Use it in a "with" block: it commits on success, rolls back on an
    error, and always closes the connection.
    """
    # Separate arguments (not a URL string) mean that passwords containing
    # characters such as @ or # need no special escaping.
    return psycopg.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user=settings.db_user,
        password=settings.db_password,
        connect_timeout=5,
        row_factory=dict_row,  # rows come back as dictionaries
    )


def check_connection() -> dict:
    """Run a tiny query to prove that the database is reachable."""
    with get_connection() as conn:
        return conn.execute(
            "SELECT current_database() AS database, version() AS version"
        ).fetchone()


# Lets you test the connection with: python database.py
if __name__ == "__main__":
    try:
        info = check_connection()
    except psycopg.OperationalError as error:
        print(f"Connection FAILED:\n{error}")
        raise SystemExit(1)
    print("Connection OK")
    print(f"Database: {info['database']}")
    print(f"Server:   {info['version']}")
