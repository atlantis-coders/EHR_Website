"""Patient EHR records: list, create, read, update and delete (CRUD).

File:   backend/patients.py

Ownership rule (the most important line of the project):
    every query that touches a patient also checks  doctor_id = session["doctor_id"].
A doctor who types another doctor's patient id into the address bar gets
"404 Not Found", exactly as if the patient did not exist.

"Delete" archives the patient (is_archived = 1). Medical records are never
physically erased by the application; this follows the database design.
"""

import os
import secrets
import sqlite3
from datetime import date

from flask import (Blueprint, abort, current_app, flash, redirect, render_template,
                   request, send_from_directory, session, url_for)

from .db import describe_integrity_error, get_db, transaction
from .security import EMAIL_RE, iso, login_required, now_utc, split_full_name

bp = Blueprint("patients", __name__, url_prefix="/patients")

GENDERS = ("Male", "Female", "Other")
BLOOD_GROUPS = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "Unknown")
ALLERGY_CATEGORIES = ("Drug Allergy", "Food Allergy", "Other Allergy", "No Known Allergies")
HISTORY_LABEL = "Medical history (summary)"   # the row that holds the textarea text
PHONE_CHARS = set("0123456789+-()./ ")


# ---------- helpers ----------
def age_from(dob):
    """Whole years between a 'YYYY-MM-DD' date of birth and today."""
    born = date.fromisoformat(dob)
    today = date.today()
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


def get_own_patient(patient_id):
    """Return the patient only if it belongs to the logged-in doctor and is not archived."""
    row = get_db().execute(
        "SELECT * FROM patients WHERE patient_id = ? AND doctor_id = ? AND is_archived = 0",
        (patient_id, session["doctor_id"])).fetchone()
    if row is None:
        abort(404)
    return row


def detect_image_type(head):
    """Look at the first bytes of the file, not the file name, to find the real type."""
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def save_photo(file_storage):
    """Validate and store an uploaded photo. Returns (filename, error)."""
    data = file_storage.read(current_app.config["MAX_PHOTO_BYTES"] + 1)
    if len(data) > current_app.config["MAX_PHOTO_BYTES"]:
        return None, "The photo is larger than 5 MB."
    kind = detect_image_type(data[:16])
    if kind is None:
        return None, "The photo must be a JPG, PNG, GIF or WEBP image."
    folder = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(folder, exist_ok=True)
    filename = f"{secrets.token_hex(16)}.{kind}"      # random name: the original is never used
    with open(os.path.join(folder, filename), "wb") as out:
        out.write(data)
    return filename, None


def remove_photo_file(filename):
    if filename:
        try:
            os.remove(os.path.join(current_app.config["UPLOAD_FOLDER"], filename))
        except OSError:
            pass


def parse_form(form):
    """Read and validate the patient form. Returns (values, errors).
    `values` always holds what to show again in the form; when `errors` is
    empty it also holds the cleaned data ready for the database."""
    code = form.get("patientId", "").strip()
    full_name = " ".join(form.get("fullName", "").split())
    dob = form.get("dob", "").strip()
    gender = form.get("gender", "")
    phone = form.get("phone", "").strip()
    email = form.get("email", "").strip().lower()
    address = form.get("address", "").strip()
    blood = form.get("bloodGroup", "")
    allergies = [a for a in form.getlist("allergies") if a in ALLERGY_CATEGORIES]
    history = form.get("medicalHistory", "").strip()

    errors = []
    if not code or len(code) > 30:
        errors.append("Patient ID is required (maximum 30 characters).")
    names = split_full_name(full_name)
    if not names:
        errors.append("Please enter the patient's first and last name.")
    try:
        born = date.fromisoformat(dob)
        if born > date.today() or born.year < 1900:
            raise ValueError
    except ValueError:
        errors.append("Please choose a valid date of birth (not in the future).")
    if gender not in GENDERS:
        errors.append("Please choose a gender.")
    if not (5 <= len(phone) <= 25 and set(phone) <= PHONE_CHARS):
        errors.append("Please enter a valid phone number.")
    if email and (not EMAIL_RE.match(email) or len(email) > 120):
        errors.append("Please enter a valid email address or leave it empty.")
    if len(address) > 300:
        errors.append("The address is too long (maximum 300 characters).")
    if blood and blood not in BLOOD_GROUPS:
        errors.append("Please choose a blood group from the list.")
    if "No Known Allergies" in allergies and len(allergies) > 1:
        errors.append("'No Known Allergies' cannot be combined with another allergy.")
    if len(history) > 5000:
        errors.append("The medical history is too long (maximum 5000 characters).")

    values = {"patientId": code, "fullName": full_name, "dob": dob, "gender": gender,
              "phone": phone, "email": email, "address": address, "bloodGroup": blood,
              "allergies": allergies, "medicalHistory": history}
    if not errors:
        values["clean"] = {"code": code, "first": names[0], "last": names[1], "dob": dob,
                           "gender": gender, "phone": phone, "email": email or None,
                           "address": address or None, "blood": blood or None}
    return values, errors


# ---------- list ----------
@bp.route("/")
@login_required
def list_patients():
    rows = get_db().execute(
        "SELECT patient_id, patient_code, first_name, last_name, date_of_birth, gender, phone "
        "FROM patients WHERE doctor_id = ? AND is_archived = 0 "
        "ORDER BY last_name COLLATE NOCASE, first_name COLLATE NOCASE",
        (session["doctor_id"],)).fetchall()
    return render_template("patients.html", patients=rows, age_from=age_from)


# ---------- create ----------
@bp.route("/add", methods=["GET", "POST"])
@login_required
def add():
    values = {"allergies": []}
    if request.method == "POST":
        values, errors = parse_form(request.form)
        photo = request.files.get("patientPhoto")
        filename = None
        if photo and photo.filename and not errors:
            filename, photo_error = save_photo(photo)
            if photo_error:
                errors.append(photo_error)
        if not errors:
            c = values["clean"]
            try:
                with transaction() as conn:
                    cur = conn.execute(
                        "INSERT INTO patients (doctor_id, patient_code, first_name, last_name, "
                        "date_of_birth, gender, blood_group, phone, email, address, photo_filename) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (session["doctor_id"], c["code"], c["first"], c["last"], c["dob"],
                         c["gender"], c["blood"], c["phone"], c["email"], c["address"], filename))
                    pid = cur.lastrowid
                    for category in values["allergies"]:
                        conn.execute("INSERT INTO allergies (patient_id, category) VALUES (?, ?)",
                                     (pid, category))
                    if values["medicalHistory"]:
                        conn.execute("INSERT INTO medical_history (patient_id, condition_name, description) "
                                     "VALUES (?, ?, ?)", (pid, HISTORY_LABEL, values["medicalHistory"]))
                flash("Patient registered successfully!", "success")
                return redirect(url_for("patients.view", patient_id=pid))
            except sqlite3.IntegrityError as exc:
                kind, _ = describe_integrity_error(exc)
                errors.append("That Patient ID is already used (it may belong to an archived patient)."
                              if kind == "unique" else "The patient could not be saved. Please check the entries.")
                remove_photo_file(filename)
        for e in errors:
            flash(e, "danger")
    return render_template("patient_form.html", mode="add", values=values, photo=None)


# ---------- read ----------
@bp.route("/<int:patient_id>")
@login_required
def view(patient_id):
    p = get_own_patient(patient_id)
    db = get_db()

    def rows(sql):
        return db.execute(sql, (patient_id,)).fetchall()

    def bp_text(v):
        return f"{v['systolic_bp']}/{v['diastolic_bp']}" if v["systolic_bp"] else None

    medications = rows("SELECT * FROM medications WHERE patient_id = ? ORDER BY medication_id")
    encounters = rows("SELECT * FROM encounters WHERE patient_id = ? ORDER BY exam_date DESC")
    vitals = rows("SELECT * FROM vital_signs WHERE patient_id = ? ORDER BY recorded_at DESC")
    immunizations = rows("SELECT * FROM immunizations WHERE patient_id = ? ORDER BY date_administered DESC")
    labs = rows("SELECT * FROM lab_results WHERE patient_id = ? ORDER BY test_date DESC")

    # Read-only clinical tables: (title, column headers, rows of cell values).
    sections = [
        ("Medications", ["Medication", "Dosage", "Frequency", "Start", "End"],
         [(m["medication_name"], m["dosage"], m["frequency"], m["start_date"], m["end_date"])
          for m in medications]),
        ("Encounters", ["Date", "Reason for visit", "Clinical notes"],
         [(e["exam_date"], e["reason_for_visit"], e["clinical_notes"]) for e in encounters]),
        ("Vital signs", ["Recorded", "Weight (kg)", "Height (cm)", "Temp (\u00b0C)", "Blood pressure", "Pulse"],
         [(v["recorded_at"], v["weight_kg"], v["height_cm"], v["temperature_c"], bp_text(v), v["pulse_bpm"])
          for v in vitals]),
        ("Immunizations", ["Vaccine", "Dose", "Date", "Next due"],
         [(i["vaccine_name"], i["dose_number"], i["date_administered"], i["next_due_date"])
          for i in immunizations]),
        ("Laboratory results", ["Test", "Result", "Unit", "Reference range", "Date"],
         [(l["test_name"], l["result_value"], l["unit"], l["reference_range"], l["test_date"])
          for l in labs]),
    ]

    return render_template(
        "view_patient.html", p=p, age=age_from(p["date_of_birth"]), sections=sections,
        allergies=rows("SELECT * FROM allergies WHERE patient_id = ? ORDER BY allergy_id"),
        history=rows("SELECT * FROM medical_history WHERE patient_id = ? ORDER BY history_id"))


@bp.route("/<int:patient_id>/photo")
@login_required
def photo(patient_id):
    p = get_own_patient(patient_id)
    if not p["photo_filename"]:
        abort(404)
    response = send_from_directory(current_app.config["UPLOAD_FOLDER"], p["photo_filename"])
    response.headers["Cache-Control"] = "private, max-age=300"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


# ---------- update ----------
@bp.route("/<int:patient_id>/edit", methods=["GET", "POST"])
@login_required
def edit(patient_id):
    p = get_own_patient(patient_id)
    db = get_db()
    if request.method == "POST":
        values, errors = parse_form(request.form)
        new_file = None
        photo_file = request.files.get("patientPhoto")
        if photo_file and photo_file.filename and not errors:
            new_file, photo_error = save_photo(photo_file)
            if photo_error:
                errors.append(photo_error)
        if not errors:
            c = values["clean"]
            old_file = p["photo_filename"]
            if new_file:
                final_file = new_file
            elif request.form.get("remove_photo"):
                final_file = None
            else:
                final_file = old_file
            try:
                with transaction() as conn:
                    conn.execute(
                        "UPDATE patients SET patient_code = ?, first_name = ?, last_name = ?, "
                        "date_of_birth = ?, gender = ?, blood_group = ?, phone = ?, email = ?, "
                        "address = ?, photo_filename = ?, updated_at = ? "
                        "WHERE patient_id = ? AND doctor_id = ?",
                        (c["code"], c["first"], c["last"], c["dob"], c["gender"], c["blood"],
                         c["phone"], c["email"], c["address"], final_file, iso(now_utc()),
                         patient_id, session["doctor_id"]))
                    # Allergies: keep rows (and their details) of categories still ticked.
                    existing = {r["category"] for r in conn.execute(
                        "SELECT category FROM allergies WHERE patient_id = ?", (patient_id,))}
                    wanted = set(values["allergies"])
                    for category in existing - wanted:
                        conn.execute("DELETE FROM allergies WHERE patient_id = ? AND category = ?",
                                     (patient_id, category))
                    for category in wanted - existing:
                        conn.execute("INSERT INTO allergies (patient_id, category) VALUES (?, ?)",
                                     (patient_id, category))
                    # Medical history textarea: one summary row, created / updated / removed.
                    row = conn.execute("SELECT history_id FROM medical_history "
                                       "WHERE patient_id = ? AND condition_name = ?",
                                       (patient_id, HISTORY_LABEL)).fetchone()
                    text = values["medicalHistory"]
                    if text and row:
                        conn.execute("UPDATE medical_history SET description = ?, updated_at = ? "
                                     "WHERE history_id = ?", (text, iso(now_utc()), row["history_id"]))
                    elif text:
                        conn.execute("INSERT INTO medical_history (patient_id, condition_name, description) "
                                     "VALUES (?, ?, ?)", (patient_id, HISTORY_LABEL, text))
                    elif row:
                        conn.execute("DELETE FROM medical_history WHERE history_id = ?", (row["history_id"],))
                if final_file != old_file:
                    remove_photo_file(old_file)
                flash("Patient record updated successfully!", "success")
                return redirect(url_for("patients.view", patient_id=patient_id))
            except sqlite3.IntegrityError as exc:
                kind, _ = describe_integrity_error(exc)
                errors.append("That Patient ID is already used by another of your patients."
                              if kind == "unique" else "The patient could not be saved. Please check the entries.")
                remove_photo_file(new_file)
        for e in errors:
            flash(e, "danger")
        return render_template("patient_form.html", mode="edit", values=values, photo=p)

    allergies = [r["category"] for r in db.execute(
        "SELECT category FROM allergies WHERE patient_id = ? ORDER BY allergy_id", (patient_id,))]
    summary = db.execute("SELECT description FROM medical_history WHERE patient_id = ? AND condition_name = ?",
                         (patient_id, HISTORY_LABEL)).fetchone()
    values = {"patientId": p["patient_code"], "fullName": f"{p['first_name']} {p['last_name']}",
              "dob": p["date_of_birth"], "gender": p["gender"], "phone": p["phone"],
              "email": p["email"] or "", "address": p["address"] or "",
              "bloodGroup": p["blood_group"] or "", "allergies": allergies,
              "medicalHistory": summary["description"] if summary else ""}
    return render_template("patient_form.html", mode="edit", values=values, photo=p)


# ---------- delete (archive) ----------
@bp.route("/<int:patient_id>/delete", methods=["POST"])
@login_required
def delete(patient_id):
    get_own_patient(patient_id)
    now = iso(now_utc())
    with transaction() as conn:
        conn.execute("UPDATE patients SET is_archived = 1, archived_at = ?, updated_at = ? "
                     "WHERE patient_id = ? AND doctor_id = ?",
                     (now, now, patient_id, session["doctor_id"]))
    flash("Patient record deleted successfully.", "success")
    return redirect(url_for("patients.list_patients"))


# ---------- clinical records: add ----------
VITAL_FIELDS = {   # column: (label, type, min, max)
    "weight_kg": ("Weight", float, 0.5, 500),
    "height_cm": ("Height", float, 20, 272),
    "temperature_c": ("Temperature", float, 30, 45),
    "systolic_bp": ("Systolic pressure", int, 50, 300),
    "diastolic_bp": ("Diastolic pressure", int, 20, 200),
    "pulse_bpm": ("Pulse", int, 20, 300),
}


def parse_medication(form):
    name = form.get("medication_name", "").strip()
    values = {"medication_name": name}
    errors = []
    if not name or len(name) > 100:
        errors.append("Medication name is required (maximum 100 characters).")
    for key in ("dosage", "frequency"):
        text = form.get(key, "").strip()
        if len(text) > 100:
            errors.append(f"{key.title()} is too long (maximum 100 characters).")
        values[key] = text or None
    for key in ("start_date", "end_date"):
        text = form.get(key, "").strip()
        values[key] = text or None
        if text:
            try:
                values[key] = date.fromisoformat(text).isoformat()
            except ValueError:
                errors.append("Please enter valid dates.")
    if not errors and values["start_date"] and values["end_date"]:
        if values["end_date"] < values["start_date"]:
            errors.append("The end date cannot be before the start date.")
    return values, errors


def parse_vitals(form):
    values, errors = {}, []
    for key, (label, cast, low, high) in VITAL_FIELDS.items():
        text = form.get(key, "").strip()
        values[key] = None
        if not text:
            continue
        try:
            number = cast(text)
            if not low <= number <= high:
                raise ValueError
            values[key] = number
        except ValueError:
            errors.append(f"{label} must be between {low} and {high}.")
    if not errors:
        sys_bp, dia_bp = values["systolic_bp"], values["diastolic_bp"]
        if all(v is None for v in values.values()):
            errors.append("Enter at least one measurement.")
        elif (sys_bp is None) != (dia_bp is None):
            errors.append("Enter both blood pressure values.")
        elif sys_bp is not None and sys_bp <= dia_bp:
            errors.append("Systolic must be greater than diastolic.")
    if not errors:
        values["recorded_at"] = iso(now_utc())
    return values, errors

def add_record(patient_id, table, parser, message):
    """Shared steps. `table` and the column names come from our code, never from the user."""
    get_own_patient(patient_id)
    values, errors = parser(request.form)
    if not errors:
        columns = ["patient_id", *values]
        marks = ", ".join("?" for _ in columns)
        try:
            with transaction() as conn:
                conn.execute(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({marks})",
                             (patient_id, *values.values()))
            flash(message, "success")
        except sqlite3.IntegrityError:
            errors.append("The record could not be saved. Please check the entries.")
    for e in errors:
        flash(e, "danger")
    return redirect(url_for("patients.view", patient_id=patient_id))


@bp.route("/<int:patient_id>/medications/add", methods=["POST"])
@login_required
def add_medication(patient_id):
    return add_record(patient_id, "medications", parse_medication, "Medication added.")


@bp.route("/<int:patient_id>/vitals/add", methods=["POST"])
@login_required
def add_vitals(patient_id):
    return add_record(patient_id, "vital_signs", parse_vitals, "Vital signs added.")
