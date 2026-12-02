"""Initialize the SQLite database (inventory.db) from files in sql/."""

import argparse
from pathlib import Path

from app.db import BASE_DIR, get_connection, get_db_path

SQL_DIR = BASE_DIR / "sql"
CORE_SQL_FILES = ("schema.sql", "triggers.sql", "views.sql")


def run_sql_file(conn, path: Path) -> None:
    """Execute a multi-statement SQL script against the given connection."""
    sql_text = path.read_text(encoding="utf-8")
    conn.executescript(sql_text)


def init_database(
    db_path: str | Path | None = None,
    seed: bool = False,
    fresh: bool = False,
) -> Path:
    """Create or rebuild the SQLite database and optionally load sample seed data."""
    target = Path(db_path) if db_path is not None else Path(get_db_path())

    if fresh and target.exists():
        target.unlink()
        print(f"Removed existing database: {target}")

    conn = get_connection(target)
    try:
        for filename in CORE_SQL_FILES:
            sql_file = SQL_DIR / filename
            run_sql_file(conn, sql_file)
            print(f"Executed {filename}")

        if seed:
            # Check whether seed data is already loaded to avoid duplicate key errors.
            row = conn.execute(
                "-- Count existing categories before running seed data\n"
                "SELECT COUNT(*) AS total FROM category;"
            ).fetchone()
            if row["total"] == 0:
                run_sql_file(conn, SQL_DIR / "seed.sql")
                print("Executed seed.sql")
            else:
                print(
                    "Database already contains data; skipped seed.sql. "
                    "Use --fresh --seed to rebuild from scratch."
                )

        conn.commit()
    finally:
        conn.close()

    return target


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Initialize SQLite database for Automated Inventory Reorder System."
    )
    parser.add_argument(
        "--seed",
        action="store_true",
        help="Insert sample categories, products, suppliers, stock, and sales history.",
    )
    parser.add_argument(
        "--fresh",
        action="store_true",
        help="Delete the existing .db file and rebuild from scratch.",
    )
    args = parser.parse_args()

    db_file = init_database(seed=args.seed, fresh=args.fresh)
    print(f"Database ready at: {db_file}")


if __name__ == "__main__":
    main()
