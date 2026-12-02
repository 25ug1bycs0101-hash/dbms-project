"""Initialize inventory.db from SQL files in sql/."""

import argparse
from pathlib import Path

from app.db import BASE_DIR, get_connection, get_db_path

SQL_DIR = BASE_DIR / "sql"
CORE_SCRIPTS = ("schema.sql", "triggers.sql", "views.sql")


def run_sql_file(conn, path: Path) -> None:
    """Run all SQL statements in a .sql script file."""
    sql_text = path.read_text(encoding="utf-8")
    conn.executescript(sql_text)
    # Re-enable foreign keys after executescript() completes its implicit commit.
    conn.execute("PRAGMA foreign_keys = ON;")


def init_database(
    db_path: str | Path | None = None,
    seed: bool = False,
    fresh: bool = False,
) -> Path:
    """Create or rebuild the SQLite database and optionally apply seed.sql."""
    target = Path(db_path) if db_path is not None else Path(get_db_path())

    if fresh and target.exists():
        target.unlink()
        print(f"Deleted existing database: {target}")

    conn = get_connection(target)
    try:
        for script_name in CORE_SCRIPTS:
            run_sql_file(conn, SQL_DIR / script_name)
            print(f"Executed sql/{script_name}")

        if seed:
            # Check if categories already exist so running --seed twice does not fail.
            row = conn.execute(
                "-- Count existing categories before seeding sample data\n"
                "SELECT COUNT(*) AS cnt FROM category;"
            ).fetchone()
            if row["cnt"] == 0:
                run_sql_file(conn, SQL_DIR / "seed.sql")
                print("Executed sql/seed.sql")
            else:
                print(
                    "Database already has data; skipped sql/seed.sql "
                    "(use --fresh --seed to rebuild from scratch)."
                )

        conn.commit()
    finally:
        conn.close()

    return target


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Initialize SQLite database (inventory.db) from sql/."
    )
    parser.add_argument(
        "--seed",
        action="store_true",
        help="Load sample data from sql/seed.sql.",
    )
    parser.add_argument(
        "--fresh",
        action="store_true",
        help="Delete inventory.db and rebuild from scratch.",
    )
    args = parser.parse_args()

    db_file = init_database(seed=args.seed, fresh=args.fresh)
    print(f"Database ready at: {db_file}")


if __name__ == "__main__":
    main()
