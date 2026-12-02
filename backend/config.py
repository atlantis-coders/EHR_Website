"""Central configuration for the MediRecord EHR Flask application.

File:   backend/config.py

Every setting lives here so it can be changed in one place. Settings that
differ between machines, or that are secret, are read from environment
variables and never hard-coded:

    EHR_DATABASE   path of the SQLite file   (default: instance/ehr.db)
    SECRET_KEY     key used to sign session cookies
    MAIL_USER      Gmail address used to send confirmation / reset emails
    MAIL_PASS      Gmail *app password* for that address
    (If MAIL_USER is not set, emails are printed in the terminal instead.)
"""

import os
import secrets
from datetime import timedelta
from pathlib import Path

# backend/config.py -> the project root is one level above the backend folder.
PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Config:
    # The database lives in instance/, which is excluded from Git and is never
    # served to browsers (see .gitignore).
    DATABASE = os.environ.get("EHR_DATABASE") or str(PROJECT_ROOT / "instance" / "ehr.db")

    # Uploaded patient photos live in instance/ too and are only served through
    # a route that checks the logged-in doctor owns the patient.
    UPLOAD_FOLDER = os.environ.get("EHR_UPLOADS") or str(PROJECT_ROOT / "instance" / "uploads")
    MAX_CONTENT_LENGTH = 6 * 1024 * 1024        # reject requests larger than 6 MB
    MAX_PHOTO_BYTES = 5 * 1024 * 1024           # a single photo: at most 5 MB

    # If SECRET_KEY is not set, a random one is generated each time the server
    # starts. That is safe (nothing is guessable or committed to Git) but every
    # restart signs out all users, which is acceptable for local development.
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

    # Session cookie safety.
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)

    # Email (Gmail SMTP). Leave MAIL_USER unset to print emails in the terminal.
    MAIL_USER = os.environ.get("MAIL_USER")
    MAIL_PASS = os.environ.get("MAIL_PASS")
    MAIL_HOST = os.environ.get("MAIL_HOST", "smtp.gmail.com")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "465"))

    VERIFY_TOKEN_HOURS = 24
    RESET_TOKEN_HOURS = 1
    CSRF_ENABLED = True
