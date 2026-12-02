"""MediRecord EHR Flask application (application factory).

File:   backend/__init__.py

Start the development server from the project root (the folder that contains
app.py) with:

    python app.py

or:   python -m flask --app backend run --debug

This is the integrated application: the frontend pages (templates/ and static/),
the authentication code (auth.py), the patient CRUD (patients.py) and the
database layer (db.py).
"""

import sqlite3
from datetime import date

from flask import Flask, jsonify, render_template, session

from . import db
from .config import Config
from .security import csrf_token, verify_csrf


def create_app(test_config=None):
    """Create and configure the application.

    test_config lets tests override settings (for example a temporary database)
    without touching the real instance/ehr.db.
    """
    # Only backend/static (css, js, images) is public. Uploaded photos and the
    # database live in instance/ and are never served as plain files.
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    db.init_app(app)

    from . import auth, clinical, main, patients
    app.register_blueprint(main.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(patients.bp)
    app.register_blueprint(clinical.bp)

    app.before_request(verify_csrf)
    app.add_template_filter(patients.age_from, "age")

    @app.context_processor
    def inject_template_helpers():
        return {"csrf_token": csrf_token, "current_year": date.today().year}

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        return response

    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def friendly_error(error):
        messages = {400: "The request was not valid.", 404: "This page was not found.",
                    413: "The upload is too large."}
        text = getattr(error, "description", None) if error.code == 400 else None
        return render_template("message.html", title=f"Error {error.code}",
                               text=text or messages[error.code]), error.code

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
