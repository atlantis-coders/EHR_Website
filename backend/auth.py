"""Doctor accounts: registration, email confirmation, login, logout, password reset.

File:   backend/auth.py   (adapted from the Authentication developer's prototype
        so it uses the shared database design: doctors + auth_tokens tables)
"""

import re
import secrets
import sqlite3
from datetime import timedelta

from flask import (Blueprint, current_app, flash, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from .db import describe_integrity_error, get_db, transaction
from .mailer import send_email
from .security import (EMAIL_RE, hash_token, iso, now_utc, password_error,
                       split_full_name)

bp = Blueprint("auth", __name__)

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")
# Used to spend the same time on unknown usernames (avoids revealing which exist).
_DUMMY_HASH = generate_password_hash("not-a-real-password")


def _create_token(conn, doctor_id, purpose, hours):
    """Store the SHA-256 of a new random token; return the raw token for the email."""
    token = secrets.token_urlsafe(32)
    expires = iso(now_utc() + timedelta(hours=hours))
    conn.execute(
        "INSERT INTO auth_tokens (doctor_id, token_hash, purpose, expires_at) "
        "VALUES (?, ?, ?, ?)", (doctor_id, hash_token(token), purpose, expires))
    return token


def _find_valid_token(token, purpose):
    row = get_db().execute(
        "SELECT token_id, doctor_id, expires_at, used_at FROM auth_tokens "
        "WHERE token_hash = ? AND purpose = ?", (hash_token(token), purpose)).fetchone()
    if row and row["used_at"] is None and row["expires_at"] > iso(now_utc()):
        return row
    return None


@bp.route("/register", methods=["GET", "POST"])
def register():
    values = {}
    if request.method == "POST":
        f = request.form
        full_name = " ".join(f.get("full_name", "").split())
        email = f.get("email", "").strip().lower()
        username = f.get("username", "").strip()
        reg_no = f.get("registration_number", "").strip()
        password = f.get("password", "")
        values = {"full_name": full_name, "email": email,
                  "username": username, "registration_number": reg_no}

        names = split_full_name(full_name)
        error = None
        if not (full_name and email and username and reg_no and password):
            error = "Please fill in all fields."
        elif not names:
            error = "Please enter your first and last name."
        elif not EMAIL_RE.match(email) or len(email) > 120:
            error = "Please enter a valid email address."
        elif not USERNAME_RE.match(username):
            error = "Username must be 3-30 letters, numbers, dots, dashes or underscores."
        elif len(reg_no) > 40:
            error = "The registration number is too long."
        elif not f.get("terms"):
            error = "Please accept the Terms and Conditions."
        elif password != f.get("password_confirm", ""):
            error = "Passwords do not match."
        else:
            error = password_error(password)

        if not error:
            try:
                with transaction() as conn:
                    cur = conn.execute(
                        "INSERT INTO doctors (first_name, last_name, username, email, "
                        "medical_registration_number, password_hash) VALUES (?, ?, ?, ?, ?, ?)",
                        (names[0], names[1], username, email, reg_no,
                         generate_password_hash(password)))
                    token = _create_token(conn, cur.lastrowid, "email_verification",
                                          current_app.config["VERIFY_TOKEN_HOURS"])
            except sqlite3.IntegrityError as exc:
                kind, cols = describe_integrity_error(exc)
                joined = " ".join(cols)
                if kind == "unique" and "username" in joined:
                    error = "That username is already taken."
                elif kind == "unique" and "email" in joined:
                    error = "That email address is already registered."
                elif kind == "unique":
                    error = "That medical registration number is already registered."
                else:
                    error = "Registration failed. Please check your entries."

        if error:
            flash(error, "danger")
            return render_template("register.html", values=values)

        link = url_for("auth.confirm", token=token, _external=True)
        sent = send_email(email, "Confirm your MediRecord account",
                          f"Hello Dr. {names[1]},\n\nPlease confirm your account:\n{link}\n\n"
                          f"The link is valid for {current_app.config['VERIFY_TOKEN_HOURS']} hours.\n")
        text = ("We sent you a confirmation link. You can log in after clicking it."
                if sent else
                "Your account was created, but the confirmation email could not be sent. "
                "Please contact the administrator.")
        return render_template("message.html", title="Check your email", text=text)
    return render_template("register.html", values=values)


@bp.route("/confirm/<token>")
def confirm(token):
    row = _find_valid_token(token, "email_verification")
    if not row:
        return render_template("message.html", title="Invalid link",
                               text="This confirmation link is invalid, expired or already used.")
    now = iso(now_utc())
    with transaction() as conn:
        conn.execute("UPDATE doctors SET email_verified = 1, updated_at = ? WHERE doctor_id = ?",
                     (now, row["doctor_id"]))
        conn.execute("UPDATE auth_tokens SET used_at = ? WHERE token_id = ?",
                     (now, row["token_id"]))
    return render_template("message.html", title="Email confirmed",
                           text="Your account is active. You can now log in.", show_login=True)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        doctor = get_db().execute("SELECT * FROM doctors WHERE username = ?",
                                  (username,)).fetchone()
        stored = doctor["password_hash"] if doctor else _DUMMY_HASH
        password_ok = check_password_hash(stored, password)
        if not doctor or not password_ok:
            flash("Invalid username or password.", "danger")
        elif not doctor["email_verified"]:
            flash("Please confirm your email first (check your inbox).", "warning")
        else:
            session.clear()
            session.permanent = True
            session["doctor_id"] = doctor["doctor_id"]
            session["doctor_name"] = f"Dr. {doctor['first_name']} {doctor['last_name']}"
            return redirect(url_for("main.dashboard"))
    return render_template("login.html")


@bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.home"))


@bp.route("/forgot", methods=["GET", "POST"])
def forgot():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        doctor = get_db().execute("SELECT doctor_id FROM doctors WHERE email = ?",
                                  (email,)).fetchone()
        if doctor:
            with transaction() as conn:
                # Older unused reset links stop working.
                conn.execute("UPDATE auth_tokens SET used_at = ? WHERE doctor_id = ? "
                             "AND purpose = 'password_reset' AND used_at IS NULL",
                             (iso(now_utc()), doctor["doctor_id"]))
                token = _create_token(conn, doctor["doctor_id"], "password_reset",
                                      current_app.config["RESET_TOKEN_HOURS"])
            link = url_for("auth.reset", token=token, _external=True)
            send_email(email, "Reset your MediRecord password",
                       f"Click to set a new password (valid {current_app.config['RESET_TOKEN_HOURS']} hour):\n{link}\n")
        # Same answer whether or not the email exists.
        return render_template("message.html", title="Check your email",
                               text="If this email is registered, a reset link was sent.")
    return render_template("forgot.html")


@bp.route("/reset/<token>", methods=["GET", "POST"])
def reset(token):
    row = _find_valid_token(token, "password_reset")
    if not row:
        return render_template("message.html", title="Invalid link",
                               text="This reset link is invalid or expired.")
    if request.method == "POST":
        password = request.form.get("password", "")
        if password != request.form.get("password_confirm", ""):
            flash("Passwords do not match.", "danger")
        elif password_error(password):
            flash(password_error(password), "danger")
        else:
            now = iso(now_utc())
            with transaction() as conn:
                conn.execute("UPDATE doctors SET password_hash = ?, updated_at = ? WHERE doctor_id = ?",
                             (generate_password_hash(password), now, row["doctor_id"]))
                conn.execute("UPDATE auth_tokens SET used_at = ? WHERE doctor_id = ? "
                             "AND purpose = 'password_reset' AND used_at IS NULL",
                             (now, row["doctor_id"]))
            return render_template("message.html", title="Password changed",
                                   text="You can now log in with your new password.", show_login=True)
    return render_template("reset.html")
