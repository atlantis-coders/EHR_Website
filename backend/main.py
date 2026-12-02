"""Public pages (home, EHR information, about) and the doctor's dashboard.

File:   backend/main.py
"""

from flask import Blueprint, render_template, session

from .db import get_db
from .security import iso, login_required, now_utc
from datetime import timedelta

bp = Blueprint("main", __name__)


@bp.route("/")
def home():
    return render_template("index.html")


@bp.route("/ehr-info")
def ehr_info():
    return render_template("ehr_info.html")


@bp.route("/about")
def about():
    return render_template("about.html")


@bp.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    doctor_id = session["doctor_id"]
    total = db.execute("SELECT COUNT(*) FROM patients WHERE doctor_id = ? AND is_archived = 0",
                       (doctor_id,)).fetchone()[0]
    since = iso(now_utc() - timedelta(days=30))
    recent_count = db.execute("SELECT COUNT(*) FROM patients WHERE doctor_id = ? "
                              "AND is_archived = 0 AND created_at >= ?",
                              (doctor_id, since)).fetchone()[0]
    records = db.execute(
        "SELECT (SELECT COUNT(*) FROM encounters e JOIN patients p ON p.patient_id = e.patient_id "
        "         WHERE p.doctor_id = ? AND p.is_archived = 0) "
        "     + (SELECT COUNT(*) FROM medical_history h JOIN patients p ON p.patient_id = h.patient_id "
        "         WHERE p.doctor_id = ? AND p.is_archived = 0)",
        (doctor_id, doctor_id)).fetchone()[0]
    recent = db.execute(
        "SELECT patient_id, patient_code, first_name, last_name, date_of_birth, gender "
        "FROM patients WHERE doctor_id = ? AND is_archived = 0 "
        "ORDER BY created_at DESC, patient_id DESC LIMIT 5", (doctor_id,)).fetchall()
    return render_template("dashboard.html", total=total, recent_count=recent_count,
                           records=records, recent=recent)
