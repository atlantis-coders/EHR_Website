"""Create the MediRecord EHR SQLite database.

File:   database/init_db.py

Usage (run from the project root, the folder that contains index.html):

    python database/init_db.py                  # create instance/ehr.db (empty schema)
    python database/init_db.py --sample         # ...and load the fictional sample data
    python database/init_db.py --reset --sample # delete the old file first, then rebuild

Why --reset exists:
    schema.sql uses plain CREATE TABLE (not IF NOT EXISTS), so it can never
    silently leave an out-of-date table in place. To pick up a schema change,
    delete the old database and rebuild it. The script refuses to touch an
    existing database unless you pass --reset, so you cannot wipe data by
    accident.

Only the Python standard library is used (sqlite3, argparse, pathlib).
"""

import argparse
import sqlite3
import sys
from pathlib import Path

# database/init_db.py  ->  project root is one level up from this folder.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_FILE = PROJECT_ROOT / "database" / "schema.sql"
SAMPLE_FILE = PROJECT_ROOT / "database" / "sample_data.sql"
DEFAULT_DB = PROJECT_ROOT / "instance" / "ehr.db"

EXPECTED_TABLES = [
    "doctors", "patients", "encounters", "medical_history", "medications",
    "allergies", "vital_signs", "immunizations", "lab_results", "auth_tokens",
]


def connect(db_path):
    """Open a connection with foreign-key enforcement switched ON.

    SQLite stores this setting per connection and defaults to OFF, so every
    connection must run the PRAGMA or REFERENCES clauses are silently ignored.
    """
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


def build_database(db_path, load_sample=False, reset=False):
    db_path = Path(db_path)

    if db_path.exists():
        if not reset:
            sys.exit(f"Database already exists: {db_path}\n"
                     "Use --reset to delete it and rebuild from schema.sql.")
        db_path.unlink()

    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = connect(db_path)
    try:
        # executescript runs the whole file; the schema has no user input in it.
        conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
        if load_sample:
            conn.executescript(SAMPLE_FILE.read_text(encoding="utf-8"))
        conn.commit()

        # Safety net: list any row that violates a foreign key (should be none).
        problems = conn.execute("PRAGMA foreign_key_check").fetchall()
        if problems:
            sys.exit(f"Foreign key problems found: {[tuple(p) for p in problems]}")

        print(f"Database created: {db_path}")
        for table in EXPECTED_TABLES:
            count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"  {table:<16} {count:>3} rows")
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser(description="Create the MediRecord EHR database.")
    parser.add_argument("--db", default=str(DEFAULT_DB),
                        help="database file (default: instance/ehr.db)")
    parser.add_argument("--sample", action="store_true",
                        help="also load the fictional sample data")
    parser.add_argument("--reset", action="store_true",
                        help="delete an existing database file first")
    args = parser.parse_args()
    build_database(args.db, load_sample=args.sample, reset=args.reset)


if __name__ == "__main__":
    main()