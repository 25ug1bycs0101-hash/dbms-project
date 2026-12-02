"""Small SQLite connection helper for the Automated Inventory Reorder System."""

from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = str(BASE_DIR / "inventory.db")


def get_db_path() -> str:
    """Return the active SQLite database path (defaults to inventory.db)."""
    return os.environ.get("INVENTORY_DB_PATH", DEFAULT_DB_PATH)


def get_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys enabled and dict-like rows."""
    target = str(db_path) if db_path is not None else get_db_path()
    conn = sqlite3.connect(target, timeout=10.0)
    # SQLite ignores foreign keys by default, so enable them on every connection.
    conn.execute("PRAGMA foreign_keys = ON;")
    # Make rows behave like dicts (access columns by name via row['col']).
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def get_db(db_path: str | Path | None = None):
    """Context manager that yields a SQLite connection and commits or rolls back."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
