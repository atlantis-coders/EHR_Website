"""Add medications and vital signs to a patient's record.

File:   backend/clinical.py

Both forms live on the patient details page (templates/_clinical_forms.html).
Same safety rules as patients.py:
  * login required,
  * the patient must belong to the logged-in doctor (otherwise 404),
  * every value is validated here before it reaches the database
    (the database has its own CHECK rules as a second safety net).
"""

import math
import sqlite3
from datetime import date

from flask import Blueprint, flash, redirect, request, url_for

from .db import describe_integrity_error, transaction
from .patients import get_own_patient
from .security import iso, login_required, now_utc

bp = Blueprint("clinical", __name__, url_prefix="/patients/<int:patient_id>")


def _back(patient_id):
    """Return to the patient page, scrolled to the clinical records."""
    return redirect(url_for("patients.view", patient_id=patient_id, _anchor="clinical"))


def _valid_date(text):
    try:
        date.fromisoformat(text)
        return True
    except ValueError:
        return False


def _number(text, low, high, label, integer=False):
    """Parse an optional number. Returns (value, error); value is None if empty."""
    text = text.strip().replace(",", ".")          # allow 36,6 as well as 36.6
    if not text:
        return None, None
    try:
        value = float(text)
    except ValueError:
        return None, f"{label} must be a number."
    if not math.isfinite(value) or not (low <= value <= high):
        return None, f"{label} must be between {low} and {high}."
    if integer:
        if value != int(value):
            return None, f"{label} must be a whole number."
        value = int(value)
    return value, None


@bp.route("/medications/add", methods=["POST"])
@login_required
def add_medication(patient_id):
    get_own_patient(patient_id)                     # 404 unless it is this doctor's patient
    f = request.form
    name = f.get("medication_name", "").strip()
    dosage = f.get("dosage", "").strip()
    frequency = f.get("frequency", "").strip()
    start = f.get("start_date", "").strip()
    end = f.get("end_date", "").strip()
    notes = f.get("notes", "").strip()

    error = None
    if not name or len(name) > 100:
        error = "Medication name is required (maximum 100 characters)."
    elif len(dosage) > 60 or len(frequency) > 60:
        error = "Dosage and frequency are limited to 60 characters."
    elif len(notes) > 500:
        error = "Notes are limited to 500 characters."
    elif start and not _valid_date(start):
        error = "Please enter a valid start date."
    elif end and not _valid_date(end):
        error = "Please enter a valid end date."
    elif start and end and end < start:
        error = "The end date cannot be before the start date."

    if error:
        flash(error, "danger")
        return _back(patient_id)
    try:
        with transaction() as conn:
            conn.execute(
                "INSERT INTO medications (patient_id, medication_name, dosage, frequency, "
                "start_date, end_date, notes) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (patient_id, name, dosage or None, frequency or None,
                 start or None, end or None, notes or None))
        flash("Medication added.", "success")
    except sqlite3.IntegrityError as exc:
        describe_integrity_error(exc)
        flash("The medication could not be saved. Please check the entries.", "danger")
    return _back(patient_id)


@bp.route("/vitals/add", methods=["POST"])
@login_required
def add_vitals(patient_id):
    get_own_patient(patient_id)
    f = request.form
    weight, e1 = _number(f.get("weight_kg", ""), 1, 500, "Weight")
    height, e2 = _number(f.get("height_cm", ""), 1, 272, "Height")
    temp, e3 = _number(f.get("temperature_c", ""), 25, 45, "Temperature")
    sys_bp, e4 = _number(f.get("systolic_bp", ""), 40, 300, "Systolic blood pressure", integer=True)
    dia_bp, e5 = _number(f.get("diastolic_bp", ""), 20, 200, "Diastolic blood pressure", integer=True)
    pulse, e6 = _number(f.get("pulse_bpm", ""), 20, 300, "Pulse", integer=True)

    error = next((e for e in (e1, e2, e3, e4, e5, e6) if e), None)
    if not error and (sys_bp is None) != (dia_bp is None):
        error = "Please enter both blood pressure values (systolic and diastolic), or neither."
    if not error and all(v is None for v in (weight, height, temp, sys_bp, pulse)):
        error = "Please enter at least one vital sign."

    if error:
        flash(error, "danger")
        return _back(patient_id)
    try:
        with transaction() as conn:
            conn.execute(
                "INSERT INTO vital_signs (patient_id, recorded_at, weight_kg, height_cm, "
                "temperature_c, systolic_bp, diastolic_bp, pulse_bpm) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (patient_id, iso(now_utc()), weight, height, temp, sys_bp, dia_bp, pulse))
        flash("Vital signs added.", "success")
    except sqlite3.IntegrityError as exc:
        describe_integrity_error(exc)
        flash("The vital signs could not be saved. Please check the entries.", "danger")
    return _back(patient_id)
