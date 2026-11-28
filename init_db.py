"""
init_db.py -- run once to bootstrap the SQLite database.

Usage:
    python init_db.py
    python init_db.py --seed    (apply seed data on top)

The script is idempotent: all CREATE TABLE / TRIGGER / VIEW
statements use IF NOT EXISTS / DROP-then-CREATE, so re-running
is safe for development.
"""

import argparse
import sqlite3
import sys
from pathlib import Path

# Force UTF-8 output so Unicode chars print correctly on Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

DB_PATH  = Path("inventory.db")
SQL_DIR  = Path("sql")

SCRIPTS = [
    SQL_DIR / "schema.sql",
    SQL_DIR / "triggers.sql",
    SQL_DIR / "views.sql",
]


def run_script(conn: sqlite3.Connection, path: Path) -> None:
    print(f"  >> {path}")
    sql = path.read_text(encoding="utf-8")
    # Execute each statement separately to surface errors clearly.
    # sqlite3.executescript() auto-commits, which skips our
    # PRAGMA foreign_keys; we replicate it manually.
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(sql)


def init(seed: bool = False) -> None:
    print(f"\n{'='*50}")
    print(f"  Initialising database: {DB_PATH.resolve()}")
    print(f"{'='*50}")

    conn = sqlite3.connect(DB_PATH)
    try:
        for script in SCRIPTS:
            run_script(conn, script)

        if seed:
            run_script(conn, SQL_DIR / "seed.sql")
            print("\n  [OK] Seed data applied.")

        conn.commit()
        print("\n  [OK] Database ready.\n")
    finally:
        conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Initialise the inventory database.")
    parser.add_argument("--seed", action="store_true",
                        help="Load seed data after creating schema.")
    parser.add_argument("--fresh", action="store_true",
                        help="Delete existing database before initialising.")
    args = parser.parse_args()

    if args.fresh and DB_PATH.exists():
        DB_PATH.unlink()
        print(f"  [DEL] Deleted existing {DB_PATH}")

    init(seed=args.seed)
