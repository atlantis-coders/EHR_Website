"""Small security helpers: tokens, CSRF protection, password rules, login guard.

File:   backend/security.py
"""

import hashlib
import re
import secrets
from datetime import datetime, timezone
from functools import wraps

from flask import abort, current_app, flash, redirect, request, session, url_for

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ---------- time and tokens ----------
def now_utc():
    return datetime.now(timezone.utc)


def iso(dt):
    """Format a datetime the way the database stores timestamps."""
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def hash_token(token):
    """Only the SHA-256 of a token is stored; the raw token lives in the email link."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


# ---------- CSRF ----------
def csrf_token():
    """Return this session's CSRF token (created on first use)."""
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


def verify_csrf():
    """Reject any POST whose hidden _csrf field does not match the session."""
    if not current_app.config.get("CSRF_ENABLED", True):
        return
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.form.get("_csrf", "")
        expected = session.get("_csrf", "")
        if not expected or not secrets.compare_digest(sent, expected):
            abort(400, description="The form expired or is invalid. Please go back and try again.")


# ---------- passwords ----------
def password_error(pw):
    """Return a message if the password is weak, otherwise None."""
    if len(pw) < 12:
        return "Password must have at least 12 characters."
    if not re.search(r"[a-z]", pw) or not re.search(r"[A-Z]", pw):
        return "Password needs upper- and lowercase letters."
    if not re.search(r"\d", pw):
        return "Password needs at least one number."
    if not re.search(r"[^A-Za-z0-9]", pw):
        return "Password needs at least one symbol."
    return None


# ---------- names ----------
def split_full_name(full_name):
    """'Mary Ann Johnson' -> ('Mary Ann', 'Johnson'). Returns None if one word only."""
    parts = " ".join(full_name.split()).rsplit(" ", 1)
    if len(parts) != 2 or not parts[0] or not parts[1]:
        return None
    return parts[0], parts[1]


# ---------- login guard ----------
def login_required(view):
    """Put @login_required under @bp.route on every page for logged-in doctors.
    The current doctor's id is session['doctor_id']."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "doctor_id" not in session:
            flash("Please log in first.", "warning")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped
