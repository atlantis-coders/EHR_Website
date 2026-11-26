import os, re, secrets, smtplib, sqlite3
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from functools import wraps
from flask import (Flask, render_template, request, redirect,
                   url_for, session, flash, g)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret")
DB_FILE = "ehr.db"

# ---------- email settings (set as environment variables) ----------
# MAIL_USER = your Gmail address, MAIL_PASS = Gmail app password
# If MAIL_USER is not set, links are printed in the terminal (for testing).
MAIL_USER = os.environ.get("MAIL_USER")
MAIL_PASS = os.environ.get("MAIL_PASS")


# ---------- database ----------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_FILE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    # The Database developer may replace/extend this table definition.
    db = sqlite3.connect(DB_FILE)
    db.execute("""
        CREATE TABLE IF NOT EXISTS doctors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            is_confirmed INTEGER NOT NULL DEFAULT 0,
            confirm_token TEXT,
            reset_token TEXT,
            reset_token_expiry TEXT
        )""")
    db.commit()
    db.close()


# ---------- helpers ----------
def send_email(to, subject, body):
    if not MAIL_USER:
        print(f"\n--- EMAIL to {to} ---\n{subject}\n{body}\n--------------------\n")
        return
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = MAIL_USER, to, subject
    msg.set_content(body)
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
        smtp.login(MAIL_USER, MAIL_PASS)
        smtp.send_message(msg)


def password_error(pw):
    """Return an error text if the password is weak, else None."""
    if len(pw) < 8:
        return "Password must have at least 8 characters."
    if not re.search(r"[a-z]", pw) or not re.search(r"[A-Z]", pw):
        return "Password needs upper- and lowercase letters."
    if not re.search(r"\d", pw):
        return "Password needs at least one number."
    if not re.search(r"[^A-Za-z0-9]", pw):
        return "Password needs at least one symbol."
    return None


def login_required(view):
    """Use @login_required on every page that needs a logged-in doctor.
    The current doctor's id is session['doctor_id']."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "doctor_id" not in session:
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


# ---------- routes ----------
@app.route("/")
def home():
    return render_template("home.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form["full_name"].strip()
        username = request.form["username"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        confirm = request.form["password_confirm"]

        error = None
        if not (full_name and username and email and password):
            error = "Please fill in all fields."
        elif password != confirm:
            error = "Passwords do not match."
        else:
            error = password_error(password)

        db = get_db()
        if not error:
            taken = db.execute(
                "SELECT 1 FROM doctors WHERE username = ? OR email = ?",
                (username, email)).fetchone()
            if taken:
                error = "Username or email is already registered."

        if error:
            flash(error, "danger")
            return render_template("register.html")

        token = secrets.token_urlsafe(32)
        db.execute(
            "INSERT INTO doctors (username, email, full_name, password_hash, confirm_token) "
            "VALUES (?, ?, ?, ?, ?)",
            (username, email, full_name, generate_password_hash(password), token))
        db.commit()

        link = url_for("confirm", token=token, _external=True)
        send_email(email, "Confirm your EHR account",
                   f"Hello Dr. {full_name},\n\nPlease confirm your account:\n{link}\n")
        return render_template("message.html", title="Check your email",
                               text="We sent you a confirmation link. "
                                    "You can log in after clicking it.")
    return render_template("register.html")


@app.route("/confirm/<token>")
def confirm(token):
    db = get_db()
    doctor = db.execute("SELECT id FROM doctors WHERE confirm_token = ?",
                        (token,)).fetchone()
    if not doctor:
        return render_template("message.html", title="Invalid link",
                               text="This confirmation link is invalid or already used.")
    db.execute("UPDATE doctors SET is_confirmed = 1, confirm_token = NULL WHERE id = ?",
               (doctor["id"],))
    db.commit()
    return render_template("message.html", title="Email confirmed",
                           text="Your account is active. You can now log in.")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        doctor = get_db().execute("SELECT * FROM doctors WHERE username = ?",
                                  (username,)).fetchone()
        if not doctor or not check_password_hash(doctor["password_hash"], password):
            flash("Invalid username or password.", "danger")
        elif not doctor["is_confirmed"]:
            flash("Please confirm your email first.", "warning")
        else:
            session.clear()
            session["doctor_id"] = doctor["id"]
            session["doctor_name"] = doctor["full_name"]
            return redirect(url_for("patients"))
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/forgot", methods=["GET", "POST"])
def forgot():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        db = get_db()
        doctor = db.execute("SELECT id FROM doctors WHERE email = ?", (email,)).fetchone()
        if doctor:
            token = secrets.token_urlsafe(32)
            expiry = (datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1)).isoformat()
            db.execute("UPDATE doctors SET reset_token = ?, reset_token_expiry = ? WHERE id = ?",
                       (token, expiry, doctor["id"]))
            db.commit()
            link = url_for("reset", token=token, _external=True)
            send_email(email, "Reset your EHR password",
                       f"Click to set a new password (valid 1 hour):\n{link}\n")
        # same message whether or not the email exists
        return render_template("message.html", title="Check your email",
                               text="If this email is registered, a reset link was sent.")
    return render_template("forgot.html")


@app.route("/reset/<token>", methods=["GET", "POST"])
def reset(token):
    db = get_db()
    doctor = db.execute("SELECT id, reset_token_expiry FROM doctors WHERE reset_token = ?",
                        (token,)).fetchone()
    if not doctor or datetime.fromisoformat(doctor["reset_token_expiry"]) < datetime.now(timezone.utc).replace(tzinfo=None):
        return render_template("message.html", title="Invalid link",
                               text="This reset link is invalid or expired.")
    if request.method == "POST":
        password = request.form["password"]
        if password != request.form["password_confirm"]:
            flash("Passwords do not match.", "danger")
        elif password_error(password):
            flash(password_error(password), "danger")
        else:
            db.execute("UPDATE doctors SET password_hash = ?, reset_token = NULL, "
                       "reset_token_expiry = NULL WHERE id = ?",
                       (generate_password_hash(password), doctor["id"]))
            db.commit()
            return render_template("message.html", title="Password changed",
                                   text="You can now log in with your new password.")
    return render_template("reset.html")


# ---------- placeholder for the CRUD developer ----------
@app.route("/patients")
@login_required
def patients():
    # Replace with the real patient list.
    # Filter with: WHERE doctor_id = session["doctor_id"]
    return render_template("message.html", title="Patient list",
                           text=f"Logged in as {session['doctor_name']}.")


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
