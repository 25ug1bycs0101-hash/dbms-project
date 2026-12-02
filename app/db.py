"""Small SQLite connection helper for the inventory system."""

import os
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = str(BASE_DIR / "inventory.db")


def get_db_path() -> str:
    """Return the active SQLite database file path."""
    return os.environ.get("INVENTORY_DB_PATH", DB_PATH)


def get_connection(db_path: str | Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys enabled and dict-like rows."""
    target = str(db_path) if db_path is not None else get_db_path()
    conn = sqlite3.connect(target, timeout=10.0)
    # SQLite disables foreign key checks by default, so enable them on every connection.
    conn.execute("PRAGMA foreign_keys = ON;")
    # Return rows as sqlite3.Row so columns can be accessed by name like a dict.
    conn.row_factory = sqlite3.Row
    return conn
