"""Server-side checking of the patient form (used by "register" and "edit").

File:    backend/patient_validation.py
Author:  Josephine Namazzi (Role 5, EHR/CRUD Developer)

Why check on the server when the HTML form already has "required"?
    Anything in the browser can be switched off or bypassed: a user can
    remove "required" in the developer tools, or send a request without
    using the form at all. The server is the only place we control, so
    every rule is checked here. The database CHECK rules in schema.sql are
    a second safety net, not the first.

Mass assignment protection:
    This file reads ONLY the fields listed below, by name. Anything else
    in the request (for example doctor_id=2 or is_archived=1 added by an
    attacker) is simply never looked at.
"""

import re
from datetime import date

from .security import EMAIL_RE

# Allowed values. They match the CHECK rules in database/schema.sql exactly.
GENDERS = ("Male", "Female", "Other")
BLOOD_GROUPS = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "Unknown")
ALLERGY_CATEGORIES = ("Drug Allergy", "Food Allergy", "Other Allergy", "No Known Allergies")
NO_KNOWN_ALLERGIES = "No Known Allergies"

# Allow-lists: describe what IS allowed, and reject everything else.
PATIENT_CODE_RE = re.compile(r"^[A-Za-z0-9_-]{1,30}$")    # e.g. MR005, T-100
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")               # exactly YYYY-MM-DD
PHONE_RE = re.compile(r"^[0-9+()./ -]{5,25}$")             # digits and common separators

MAX_NAME = 50
MAX_EMAIL = 120
MAX_ADDRESS = 300
MAX_HISTORY = 5000


def split_name(full_name):
    """'Mary Ann Johnson' -> ('Mary Ann', 'Johnson'); None if there is only one word.

    The form has one "Full Name" box but the database stores first_name and
    last_name separately, so the LAST word becomes the last name.
    """
    words = full_name.split()
    if len(words) < 2:
        return None
    return " ".join(words[:-1]), words[-1]


def check_date_of_birth(text, today=None):
    """Return an error message, or None if the date is acceptable."""
    today = today or date.today()
    if not DATE_RE.match(text):
        return "Please enter the date of birth as YYYY-MM-DD (use the date picker)."
    try:
        born = date.fromisoformat(text)          # rejects impossible dates such as 2026-02-30
    except ValueError:
        return "That date of birth does not exist."
    if born > today:
        return "The date of birth cannot be in the future."
    if born.year < 1900:
        return "Please check the year of birth (before 1900 is not accepted)."
    return None


def validate_patient_form(form):
    """Check the submitted patient form.

    Returns three things:
      values  - what the user typed, to show again in the form if something is wrong
      errors  - a list of messages for the user (empty list = everything is fine)
      clean   - the checked values ready for the database (None if there are errors)
    """
    # 1. Read ONLY the expected fields. .strip() removes spaces at both ends;
    #    " ".join(x.split()) also turns double spaces inside a name into one.
    values = {
        "patientId": form.get("patientId", "").strip(),
        "fullName": " ".join(form.get("fullName", "").split()),
        "dob": form.get("dob", "").strip(),
        "gender": form.get("gender", ""),
        "phone": form.get("phone", "").strip(),
        "email": form.get("email", "").strip().lower(),
        "address": form.get("address", "").strip(),
        "bloodGroup": form.get("bloodGroup", ""),
        "allergies": form.getlist("allergies"),       # checkboxes: a list of ticked values
        "medicalHistory": form.get("medicalHistory", "").strip(),
    }

    # 2. Check every field and collect ALL problems, so the doctor can fix
    #    them in one go instead of one at a time.
    errors = []

    if not PATIENT_CODE_RE.match(values["patientId"]):
        errors.append("Patient ID is required: 1-30 letters, digits, '-' or '_' (e.g. MR005).")

    names = split_name(values["fullName"])
    if names is None:
        errors.append("Please enter the patient's first and last name.")
    elif len(names[0]) > MAX_NAME or len(names[1]) > MAX_NAME:
        errors.append(f"First and last name are limited to {MAX_NAME} characters each.")

    dob_error = check_date_of_birth(values["dob"])
    if dob_error:
        errors.append(dob_error)

    if values["gender"] not in GENDERS:
        errors.append("Please choose a gender.")

    if not PHONE_RE.match(values["phone"]) or sum(c.isdigit() for c in values["phone"]) < 5:
        errors.append("Please enter a valid phone number (at least 5 digits).")

    if values["email"] and (len(values["email"]) > MAX_EMAIL
                            or not EMAIL_RE.match(values["email"])):
        errors.append("Please enter a valid email address, or leave it empty.")

    if len(values["address"]) > MAX_ADDRESS:
        errors.append(f"The address is too long (maximum {MAX_ADDRESS} characters).")

    if values["bloodGroup"] and values["bloodGroup"] not in BLOOD_GROUPS:
        errors.append("Please choose a blood group from the list.")

    allergies = values["allergies"]
    if any(a not in ALLERGY_CATEGORIES for a in allergies) or len(set(allergies)) != len(allergies):
        errors.append("Please choose allergies from the list.")
    elif NO_KNOWN_ALLERGIES in allergies and len(allergies) > 1:
        # The database cannot check this rule (it spans several rows), so it lives here.
        errors.append("'No Known Allergies' cannot be combined with another allergy.")

    if len(values["medicalHistory"]) > MAX_HISTORY:
        errors.append(f"The medical history is too long (maximum {MAX_HISTORY} characters).")

    if errors:
        return values, errors, None

    # 3. Everything passed: build the clean values. Empty optional fields
    #    become None, which is stored as NULL in the database.
    clean = {
        "patient_code": values["patientId"],
        "first_name": names[0],
        "last_name": names[1],
        "date_of_birth": values["dob"],
        "gender": values["gender"],
        "blood_group": values["bloodGroup"] or None,
        "phone": values["phone"],
        "email": values["email"] or None,
        "address": values["address"] or None,
        "allergies": allergies,
        "medical_history": values["medicalHistory"] or None,
    }
    return values, errors, clean