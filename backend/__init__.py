"""MediRecord EHR Flask application (application factory).

File:   backend/__init__.py

Start the development server from the project root (the folder that contains
index.html) with:

    python -m flask --app backend run --debug

Flask finds the create_app() function below automatically. Later phases add
blueprints here: auth (Phase 6), patients (Phase 7), EHR records (Phase 8) and
photo upload (Phase 9).

This module does not replace the teammate's existing auth/app.py prototype; it
is the new, integrated application. Both default to port 5000, so run only one
at a time (or add --port 5001 to this command).
"""

import sqlite3

from flask import Flask, jsonify

from . import db
from .config import Config


def create_app(test_config=None):
    """Create and configure the application.

    test_config lets tests override settings (for example a temporary database)
    without touching the real instance/ehr.db.
    """
    # static_folder=None: Flask's automatic /static route is switched off so
    # nothing is exposed by accident. Pages, CSS, JS and images will be served
    # through explicit routes in Phase 10 (an allow-list, not the whole folder).
    app = Flask(__name__, static_folder=None)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    db.init_app(app)

    @app.get("/api/health")
    def health():
        """Development check that Flask can reach the database.

        Returns only counts and settings, never patient data.
        """
        conn = db.get_db()
        table_count = conn.execute(
            "SELECT COUNT(*) FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchone()[0]
        foreign_keys_on = conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        return jsonify(
            status="ok",
            database="connected",
            foreign_keys=foreign_keys_on,
            tables=table_count,
            sqlite_version=sqlite3.sqlite_version,
        )

    return app