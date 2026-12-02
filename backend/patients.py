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
  Stage 2 (this version): security skeleton. Every route exists and already
      checks login and ownership; the pages themselves arrive in Stages 3-6.
"""

from datetime import date

from flask import Blueprint, abort, render_template, session

from .db import get_db
from .security import login_required   # Role 3's login guard: one login system for the whole app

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
# Stage 2: each route already applies the security checks and then shows a
# placeholder page. Stages 3-6 replace the placeholders with the real pages.
# ---------------------------------------------------------------------------

def _coming_soon(feature, stage):
    return render_template("message.html", title=f"{feature} - coming in Stage {stage}",
                           text="This page is being rebuilt by the CRUD developer.")


@bp.route("/")
@login_required
def list_patients():
    """READ: the logged-in doctor's active patients (Stage 3)."""
    return _coming_soon("Patient list", 3)


@bp.route("/add", methods=["GET", "POST"])
@login_required
def add():
    """CREATE: register a new patient (Stage 4)."""
    return _coming_soon("Register patient", 4)


@bp.route("/<int:patient_id>")
@login_required
def view(patient_id):
    """READ: one patient's record (Stage 3)."""
    get_owned_patient(patient_id)
    return _coming_soon("Patient record", 3)


@bp.route("/<int:patient_id>/photo")
@login_required
def photo(patient_id):
    """Patient photo (kept for the image feature; final owner agreed with Role 6)."""
    get_owned_patient(patient_id)
    abort(404)


@bp.route("/<int:patient_id>/edit", methods=["GET", "POST"])
@login_required
def edit(patient_id):
    """UPDATE: edit a patient (Stage 5)."""
    get_owned_patient(patient_id)
    return _coming_soon("Edit patient", 5)


@bp.route("/<int:patient_id>/delete", methods=["POST"])   # POST only: a link can never archive
@login_required
def delete(patient_id):
    """DELETE (archive) a patient (Stage 6)."""
    get_owned_patient(patient_id)
    return _coming_soon("Archive patient", 6)