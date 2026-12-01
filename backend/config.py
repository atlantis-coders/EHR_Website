"""Central configuration for the MediRecord EHR Flask application.

File:   backend/config.py

Every setting lives here so it can be changed in one place. Settings that
differ between machines, or that are secret, are read from environment
variables and never hard-coded:

    EHR_DATABASE   path of the SQLite file   (default: instance/ehr.db)
    SECRET_KEY     key used to sign session cookies (needed from Phase 6)

Phase 6 (authentication) will add the session lifetime, cookie flags and
email settings to this class.
"""

import os
import secrets
from pathlib import Path

# backend/config.py -> the project root is one level above the backend folder.
PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Config:
    # The database lives in instance/, which is excluded from Git and is never
    # served to browsers (see .gitignore).
    DATABASE = os.environ.get("EHR_DATABASE") or str(PROJECT_ROOT / "instance" / "ehr.db")

    # If SECRET_KEY is not set, a random one is generated each time the server
    # starts. That is safe (nothing is guessable or committed to Git) but every
    # restart signs out all users, which is acceptable for local development.
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)