"""Database access layer: how Flask talks to SQLite.

File:   backend/db.py

Key ideas (useful to be able to explain):

1. One connection per request.
   get_db() opens a connection the first time a request needs one and stores
   it in flask.g, an object that lives only for the current request. Later
   calls in the same request reuse it. close_db() closes it when the request
   ends, even if an error occurred.

2. Foreign keys are switched on for every connection.
   SQLite stores PRAGMA foreign_keys per connection and defaults to OFF, so
   without this line REFERENCES clauses are silently ignored and orphan
   records could be created.

3. Rows behave like dictionaries.
   row_factory = sqlite3.Row lets code write row["first_name"] instead of
   remembering column positions.

4. All-or-nothing changes use transaction().
   When one operation touches several tables (for example creating a patient
   together with their allergies and first encounter), either every statement
   is saved or none is.

5. SQL always uses ? placeholders.
   Values are passed separately from the SQL text, so user input can never
   change the meaning of a statement (SQL injection). Never build SQL by
   joining strings.
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from flask import current_app, g


def get_db():
    """Return this request's SQLite connection, opening it on first use."""
    if "db" not in g:
        db_path = Path(current_app.config["DATABASE"])

        # sqlite3.connect() silently CREATES an empty database if the file does
        # not exist, which would hide a missing setup step behind confusing
        # "no such table" errors later. Fail early with a clear message instead.
        if not db_path.is_file():
            raise RuntimeError(
                f"Database file not found: {db_path}\n"
                "Create it from the project root with:\n"
                "    python database/init_db.py --sample"
            )

        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")

        # Defensive check: confirm the setting really took effect.
        if conn.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
            conn.close()
            raise RuntimeError("This SQLite build cannot enforce foreign keys.")

        g.db = conn
    return g.db


def close_db(exception=None):
    """Close the connection at the end of the request (registered in init_app)."""
    conn = g.pop("db", None)
    if conn is not None:
        # Closing with an unfinished transaction discards (rolls back) it.
        conn.close()


def init_app(app):
    """Register the cleanup function with the Flask application."""
    app.teardown_appcontext(close_db)


@contextmanager
def transaction():
    """Run several statements as one unit: all are saved, or none is.

    Usage:
        with transaction() as db:
            cur = db.execute("INSERT INTO patients (...) VALUES (?, ?)", (a, b))
            db.execute("INSERT INTO allergies (patient_id, ...) VALUES (?, ?)",
                       (cur.lastrowid, c))
        # reaching this line means everything was committed

    If any statement raises an exception, everything done inside the block is
    rolled back and the exception is re-raised so the caller can handle it
    (for example by returning HTTP 409 for a duplicate patient code).
    """
    conn = get_db()
    if conn.in_transaction:
        raise RuntimeError("A transaction is already open; nested transactions "
                           "are not supported.")

    conn.execute("BEGIN")
    try:
        yield conn
    except BaseException:
        conn.rollback()
        raise
    else:
        conn.commit()


def describe_integrity_error(exc):
    """Turn a sqlite3.IntegrityError into (kind, details) for friendly API errors.

    kind is one of: "unique", "not_null", "check", "foreign_key", "other".
    Example: inserting a duplicate patient code for the same doctor gives
        ("unique", ["patients.doctor_id", "patients.patient_code"])
    which the patient endpoint can translate into HTTP 409 Conflict with the
    message "That patient ID is already used".
    """
    message = str(exc)
    # UNIQUE and NOT NULL messages list column names separated by commas.
    for prefix, kind in (("UNIQUE constraint failed:", "unique"),
                         ("NOT NULL constraint failed:", "not_null")):
        if message.startswith(prefix):
            return kind, [part.strip() for part in message[len(prefix):].split(",")]
    # A CHECK message contains the rule itself (which may contain commas),
    # so it is returned whole rather than split.
    if message.startswith("CHECK constraint failed:"):
        return "check", [message[len("CHECK constraint failed:"):].strip()]
    if message.startswith("FOREIGN KEY constraint failed"):
        return "foreign_key", []
    return "other", [message]