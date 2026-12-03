"""Patient EHR records: list, register, view, edit and archive (CRUD).

File:    backend/patients.py
Author:  Josephine Namazzi (Role 5, EHR/CRUD Developer)

The most important security rule of the whole project lives in this file:

    A doctor may only ever see or change THEIR OWN patients.

How this file enforces it:
  1. Every route has @login_required (Role 3's login guard from security.py),
     so a visitor who is not logged in is sent to the login page.
  2. The doctor's id is ALWAYS read from the session (set by the login code),
     never from the form or the URL, so it cannot be faked by the user.
  3. Every route that works on one patient calls get_owned_patient(), which
     looks the patient up by BOTH patient_id AND doctor_id. Another doctor's
     patient therefore looks exactly like a patient that does not exist: 404.

"Delete" archives the patient (is_archived = 1) instead of erasing the row.
This follows the database design (all clinical tables use ON DELETE RESTRICT),
and medical records must be kept (in Germany for 10 years, section 630f BGB).

Build stages:
  Stage 2: security skeleton. Every route exists and already checks login
      and ownership.
  Stage 3: READ - the patient list and the patient record page.
  Stage 4: CREATE - register a new patient.
  Stage 5: UPDATE - edit a patient.
  Stage 6 (this version): DELETE - archive a patient.
"""

import sqlite3
from datetime import date

from flask import (Blueprint, abort, current_app, flash, redirect, render_template,
                   request, send_from_directory, session, url_for)

from .db import describe_integrity_error, get_db, transaction
from .patient_validation import validate_patient_form
from .security import login_required   # Role 3's login guard: one login system for the whole app
from .photos import delete_photo, save_photo

# The medical-history textarea is stored as one row in medical_history with this
# condition_name. view_patient.html shows rows with this exact name as plain text.
HISTORY_SUMMARY = "Medical history (summary)"

# A Blueprint is a group of related routes. All of them start with /patients,
# and their names start with "patients." (for example url_for("patients.view")).
bp = Blueprint("patients", __name__, url_prefix="/patients")


# ---------------------------------------------------------------------------
# Security helpers (also used by Role 6: see clinical.py)
# ---------------------------------------------------------------------------

@bp.after_request
def do_not_cache_patient_pages(response):
    """Tell the browser never to store patient pages.

    Without this, after a doctor logs out on a shared clinic computer, the
    next person could press the Back button and see patient data again from
    the browser's cache. This runs only for routes in THIS blueprint.
    """
    response.headers["Cache-Control"] = "no-store"
    return response


def get_owned_patient(patient_id):
    """Return the patient row ONLY if it belongs to the logged-in doctor.

    Returns a 404 "Not Found" page in every other case:
      - the patient belongs to another doctor,
      - the patient does not exist,
      - the patient is archived ("deleted"),
      - nobody is logged in.
    Using the same answer for all of them means an attacker cannot even find
    out whether a patient id exists ("fail closed").

    Use it at the start of EVERY route that works on one patient, before
    reading or changing anything:

        patient = get_owned_patient(patient_id)
    """
    doctor_id = session.get("doctor_id")   # .get() returns None instead of crashing
    if doctor_id is None:
        abort(404)

    # The ? placeholders send the values separately from the SQL text,
    # so nothing typed by a user can change the meaning of the query.
    patient = get_db().execute(
        "SELECT * FROM patients "
        "WHERE patient_id = ? AND doctor_id = ? AND is_archived = 0",
        (patient_id, doctor_id),
    ).fetchone()

    if patient is None:
        abort(404)
    return patient


# The first version of this file called the helper get_own_patient, and
# Role 6's clinical.py imports it under that name. Both names point to the
# SAME function, so there is only one security check in the application.
get_own_patient = get_owned_patient


def age_from(date_of_birth, today=None):
    """Age in whole years from a 'YYYY-MM-DD' date of birth.

    Example: born 1981-01-15
        on 2027-01-14 -> 45   (birthday not reached yet this year)
        on 2027-01-15 -> 46   (birthday today)

    The trick: subtract the years, then subtract 1 more if this year's
    birthday is still ahead. (month, day) pairs compare like dates:
    (1, 14) < (1, 15) is True, so the birthday has not happened yet.
    `today` is only passed by the tests, to use a fixed date.
    """
    born = date.fromisoformat(date_of_birth)
    today = today or date.today()
    birthday_still_ahead = (today.month, today.day) < (born.month, born.day)
    return today.year - born.year - int(birthday_still_ahead)


# ---------------------------------------------------------------------------
# Routes. The route NAMES must stay the same because the navigation bar,
# the dashboard and clinical.py link to them with url_for().
# ---------------------------------------------------------------------------

@bp.route("/")
@login_required
def list_patients():
    """READ: the logged-in doctor's ACTIVE patients, sorted by last name.

    Two conditions in the WHERE clause do all the work:
      doctor_id = ?      -> only this doctor's patients (value from the session)
      is_archived = 0    -> "deleted" (archived) patients are hidden
    Only the columns the table shows are selected (no address, email, etc.):
    a page should never load more patient data than it needs.
    """
    patients = get_db().execute(
        "SELECT patient_id, patient_code, first_name, last_name, "
        "       date_of_birth, gender, phone "
        "FROM patients "
        "WHERE doctor_id = ? AND is_archived = 0 "
        "ORDER BY last_name COLLATE NOCASE, first_name COLLATE NOCASE",
        (session["doctor_id"],),
    ).fetchall()
    return render_template("patients.html", patients=patients, age_from=age_from)


@bp.route("/add", methods=["GET", "POST"])
@login_required
def add():
    """CREATE: register a new patient.

    GET  -> show the empty form.
    POST -> check the form; if fine, save and go to the new patient's page.
    """
    if request.method == "GET":
        return render_template("patient_form.html", mode="add", values={}, photo=None)

    values, errors, clean = validate_patient_form(request.form)

    filename = None
    if not errors:
        filename, photo_error = save_photo(request.files.get("patientPhoto"))
        if photo_error:
            errors.append(photo_error)

    if not errors:
        try:
            patient_id = save_new_patient(clean, filename)
        except sqlite3.IntegrityError as exc:
            delete_photo(filename)
            kind, _details = describe_integrity_error(exc)
            if kind == "unique":
                errors.append("That Patient ID is already used by one of your patients "
                              "(it may belong to an archived patient). Please choose another.")
            else:
                errors.append("The patient could not be saved. Please check the entries.")
        else:
            flash(f"Patient {clean['first_name']} {clean['last_name']} registered successfully.",
                  "success")
            return redirect(url_for("patients.view", patient_id=patient_id))

    # Something was wrong: show the same form again, filled with what the
    # doctor typed, plus the error messages.
    for message in errors:
        flash(message, "danger")
    return render_template("patient_form.html", mode="add", values=values, photo=None)


def save_new_patient(clean, photo_filename=None):
    """Insert the patient, the ticked allergies and the history text.

    transaction() makes the three steps ONE unit: if any step fails, none of
    them is saved, so there is never a patient with half of their data.
    Returns the new patient's id.
    """
    with transaction() as conn:
        cursor = conn.execute(
            "INSERT INTO patients (doctor_id, patient_code, first_name, last_name, "
            "date_of_birth, gender, blood_group, phone, email, address, photo_filename) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (session["doctor_id"],
             clean["patient_code"], clean["first_name"], clean["last_name"],
             clean["date_of_birth"], clean["gender"], clean["blood_group"],
             clean["phone"], clean["email"], clean["address"], photo_filename),
        )
        patient_id = cursor.lastrowid               # the id SQLite just created

        for category in clean["allergies"]:         # one row per ticked checkbox
            conn.execute("INSERT INTO allergies (patient_id, category) VALUES (?, ?)",
                         (patient_id, category))

        if clean["medical_history"]:
            conn.execute("INSERT INTO medical_history (patient_id, condition_name, description) "
                         "VALUES (?, ?, ?)",
                         (patient_id, HISTORY_SUMMARY, clean["medical_history"]))
    return patient_id


def load_records(patient_id):
    """Read every record linked to one patient, for display on the record page.

    IMPORTANT: call this only AFTER get_owned_patient(patient_id) has passed.
    These queries filter by patient_id alone; the ownership check before
    them is what guarantees the patient belongs to the logged-in doctor.

    Returns a dictionary such as {"allergies": [...], "medications": [...]}.
    Newest entries come first, except allergies and history (order entered).
    """
    db = get_db()

    def rows(sql):
        return db.execute(sql, (patient_id,)).fetchall()

    return {
        "allergies": rows("SELECT * FROM allergies WHERE patient_id = ? ORDER BY allergy_id"),
        "history": rows("SELECT * FROM medical_history WHERE patient_id = ? ORDER BY history_id"),
        "medications": rows("SELECT * FROM medications WHERE patient_id = ? "
                            "ORDER BY medication_id"),
        "encounters": rows("SELECT * FROM encounters WHERE patient_id = ? "
                           "ORDER BY exam_date DESC"),
        "vitals": rows("SELECT * FROM vital_signs WHERE patient_id = ? "
                       "ORDER BY recorded_at DESC"),
        "immunizations": rows("SELECT * FROM immunizations WHERE patient_id = ? "
                              "ORDER BY date_administered DESC"),
        "labs": rows("SELECT * FROM lab_results WHERE patient_id = ? "
                     "ORDER BY test_date DESC"),
    }


def clinical_tables(records):
    """Turn the clinical records into simple tables for the template.

    The template draws every table the same way, so each one is just:
        (title, column headings, list of rows)
    Adding a new table later means adding one entry here, not new HTML.
    """
    def blood_pressure(v):
        # Stored as two numbers; shown as "120/80". None if not measured.
        if v["systolic_bp"] is None:
            return None
        return f"{v['systolic_bp']}/{v['diastolic_bp']}"

    return [
        ("Medications",
         ["Medication", "Dosage", "Frequency", "Start", "End"],
         [(m["medication_name"], m["dosage"], m["frequency"], m["start_date"], m["end_date"])
          for m in records["medications"]]),
        ("Encounters",
         ["Date", "Reason for visit", "Clinical notes"],
         [(e["exam_date"], e["reason_for_visit"], e["clinical_notes"])
          for e in records["encounters"]]),
        ("Vital signs",
         ["Recorded", "Weight (kg)", "Height (cm)", "Temp (°C)", "Blood pressure", "Pulse"],
         [(v["recorded_at"], v["weight_kg"], v["height_cm"], v["temperature_c"],
           blood_pressure(v), v["pulse_bpm"])
          for v in records["vitals"]]),
        ("Immunizations",
         ["Vaccine", "Dose", "Date", "Next due"],
         [(i["vaccine_name"], i["dose_number"], i["date_administered"], i["next_due_date"])
          for i in records["immunizations"]]),
        ("Laboratory results",
         ["Test", "Result", "Unit", "Reference range", "Date"],
         [(lab["test_name"], lab["result_value"], lab["unit"], lab["reference_range"],
           lab["test_date"])
          for lab in records["labs"]]),
    ]


@bp.route("/<int:patient_id>")
@login_required
def view(patient_id):
    """READ: one patient's full record.

    Step 1 is ALWAYS the ownership check. Only after it passes do we read
    the patient's other records.
    """
    patient = get_owned_patient(patient_id)          # 404 unless it is this doctor's patient
    records = load_records(patient_id)
    return render_template(
        "view_patient.html",
        p=patient,
        age=age_from(patient["date_of_birth"]),
        allergies=records["allergies"],
        history=records["history"],
        sections=clinical_tables(records),
    )


@bp.route("/<int:patient_id>/photo")
@login_required
def photo(patient_id):
    """Send the photo only to the doctor who owns the patient."""
    patient = get_owned_patient(patient_id)
    if not patient["photo_filename"]:
        abort(404)
    response = send_from_directory(current_app.config["UPLOAD_FOLDER"], patient["photo_filename"])
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def form_values_from_database(patient):
    """Fill the edit form with what is currently stored for this patient.

    The keys are the form's field names, the same ones validate_patient_form()
    reads, so the form, the checker and the database always agree.
    """
    db = get_db()
    allergy_rows = db.execute(
        "SELECT DISTINCT category FROM allergies WHERE patient_id = ? ORDER BY category",
        (patient["patient_id"],)).fetchall()
    summary = db.execute(
        "SELECT description FROM medical_history WHERE patient_id = ? AND condition_name = ?",
        (patient["patient_id"], HISTORY_SUMMARY)).fetchone()
    return {
        "patientId": patient["patient_code"],
        "fullName": f"{patient['first_name']} {patient['last_name']}",
        "dob": patient["date_of_birth"],
        "gender": patient["gender"],
        "phone": patient["phone"],
        "email": patient["email"] or "",
        "address": patient["address"] or "",
        "bloodGroup": patient["blood_group"] or "",
        "allergies": [row["category"] for row in allergy_rows],
        "medicalHistory": summary["description"] if summary else "",
    }


@bp.route("/<int:patient_id>/edit", methods=["GET", "POST"])
@login_required
def edit(patient_id):
    """UPDATE: edit a patient's information.

    GET  -> the form, pre-filled from the database.
    POST -> check the form with the SAME rules as registration, then save.
    The ownership check comes first in both cases.
    """
    patient = get_owned_patient(patient_id)          # 404 unless it is this doctor's patient

    if request.method == "GET":
        return render_template("patient_form.html", mode="edit",
                               values=form_values_from_database(patient), photo=patient)

    values, errors, clean = validate_patient_form(request.form)

    new_file = None
    if not errors:
        new_file, photo_error = save_photo(request.files.get("patientPhoto"))
        if photo_error:
            errors.append(photo_error)

    if not errors:
        old_file = patient["photo_filename"]
        final_file = new_file or (None if request.form.get("remove_photo") else old_file)
        try:
            save_patient_changes(patient_id, clean, final_file)
        except sqlite3.IntegrityError as exc:
            delete_photo(new_file)
            kind, _details = describe_integrity_error(exc)
            if kind == "unique":
                errors.append("That Patient ID is already used by another of your patients "
                              "(it may belong to an archived patient). Please choose another.")
            else:
                errors.append("The changes could not be saved. Please check the entries.")
        else:
            if final_file != old_file:
                delete_photo(old_file)
            flash("Patient record updated successfully.", "success")
            return redirect(url_for("patients.view", patient_id=patient_id))

    for message in errors:
        flash(message, "danger")
    return render_template("patient_form.html", mode="edit", values=values, photo=patient)


def save_patient_changes(patient_id, clean, photo_filename):
    """Save the edited form as ONE transaction (all of it, or nothing)."""
    with transaction() as conn:
        # 1. The patient row. The WHERE clause repeats the ownership rule as a
        #    second lock: even if this function were ever called without the
        #    check, it could only change THIS doctor's active patient.
        #    photo_filename is not in the list, so an existing photo is kept.
        conn.execute(
            "UPDATE patients SET patient_code = ?, first_name = ?, last_name = ?, "
            "date_of_birth = ?, gender = ?, blood_group = ?, phone = ?, email = ?, "
            "address = ?, photo_filename = ?, "
            "updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') "
            "WHERE patient_id = ? AND doctor_id = ? AND is_archived = 0",
            (clean["patient_code"], clean["first_name"], clean["last_name"],
             clean["date_of_birth"], clean["gender"], clean["blood_group"],
             clean["phone"], clean["email"], clean["address"], photo_filename,
             patient_id, session["doctor_id"]),
        )

        # 2. Allergies: compare what is stored with what is ticked now.
        #    Example: stored {Drug, Food}, ticked {Drug, Other}
        #      -> remove Food, add Other, and KEEP the Drug row with its details
        #         (e.g. "Penicillin, skin rash"), because it is still ticked.
        stored = {row["category"] for row in conn.execute(
            "SELECT category FROM allergies WHERE patient_id = ?", (patient_id,))}
        ticked = set(clean["allergies"])
        for category in stored - ticked:              # unticked -> remove
            conn.execute("DELETE FROM allergies WHERE patient_id = ? AND category = ?",
                         (patient_id, category))
        for category in ticked - stored:              # newly ticked -> add
            conn.execute("INSERT INTO allergies (patient_id, category) VALUES (?, ?)",
                         (patient_id, category))

        # 3. The history textarea is ONE summary row. Other history rows
        #    (specific diagnoses such as "Hypertension") are never touched here.
        summary = conn.execute(
            "SELECT history_id FROM medical_history WHERE patient_id = ? AND condition_name = ?",
            (patient_id, HISTORY_SUMMARY)).fetchone()
        text = clean["medical_history"]
        if text and summary:                          # changed text -> update the row
            conn.execute("UPDATE medical_history SET description = ?, "
                         "updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') "
                         "WHERE history_id = ?", (text, summary["history_id"]))
        elif text:                                    # first time text -> new row
            conn.execute("INSERT INTO medical_history (patient_id, condition_name, description) "
                         "VALUES (?, ?, ?)", (patient_id, HISTORY_SUMMARY, text))
        elif summary:                                 # textarea emptied -> remove the row
            conn.execute("DELETE FROM medical_history WHERE history_id = ?",
                         (summary["history_id"],))


@bp.route("/<int:patient_id>/delete", methods=["POST"])   # POST only: a link can never archive
@login_required
def delete(patient_id):
    """DELETE: archive a patient. Nothing is erased.

    Why POST only?  A GET link could be triggered without the doctor meaning
    to (a prefetching browser, an <img> tag on another website). A POST needs
    a submitted form, and every form carries the CSRF token.

    The "Are you sure?" question is asked in the browser before this route
    is reached: the Delete forms have data-confirm, handled by static/js/script.js.
    """
    patient = get_owned_patient(patient_id)          # 404 unless it is this doctor's ACTIVE patient

    with transaction() as conn:
        # Both columns change together; a CHECK rule in schema.sql guarantees
        # that is_archived = 1 always comes with an archived_at time.
        # The WHERE clause repeats the ownership rule as a second lock.
        conn.execute(
            "UPDATE patients "
            "SET is_archived = 1, "
            "    archived_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now'), "
            "    updated_at  = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') "
            "WHERE patient_id = ? AND doctor_id = ? AND is_archived = 0",
            (patient_id, session["doctor_id"]),
        )

    flash(f"Patient {patient['first_name']} {patient['last_name']} was deleted "
          "(archived: the record is kept but no longer shown).", "success")
    return redirect(url_for("patients.list_patients"))