"""Tests for the patient CRUD and its security (Role 5).

File:    tests/test_patient_crud.py
Author:  Josephine Namazzi (Role 5, EHR/CRUD Developer)

Run from the project root (the folder that contains app.py):

    python -m unittest tests.test_patient_crud -v

Every test uses a temporary copy of the database built from schema.sql and
sample_data.sql, so the real instance/ehr.db is never touched.

Sample data used (all fictional):
    dr_weber  (doctor 1): patients 1 MR001, 2 MR002 and 3 MR003 (3 is ARCHIVED)
    dr_okafor (doctor 2): patients 4 MR001 and 5 MR002
"""

import unittest
from datetime import date

from werkzeug.exceptions import NotFound

import tests.test_app_flow as flow
from backend.patients import age_from, get_own_patient, get_owned_patient

WEBER_PATIENT = 1          # active, belongs to dr_weber
WEBER_ARCHIVED = 3         # archived, belongs to dr_weber
OKAFOR_PATIENT = 4         # belongs to dr_okafor
MISSING_PATIENT = 999      # does not exist


class PatientTestBase(unittest.TestCase):
    """Re-use the team's existing test setup (temporary database, real login,
    real CSRF tokens) from tests/test_app_flow.py instead of writing a new one."""
    setUp = flow.AppFlowTest.setUp
    sql = flow.AppFlowTest.sql
    token = flow.AppFlowTest.token
    post = flow.AppFlowTest.post
    login = flow.AppFlowTest.login
    other_client = flow.AppFlowTest.other_client

    def helper_as(self, doctor_id, patient_id):
        """Call get_owned_patient() inside a fake request where doctor_id is logged in."""
        with self.app.test_request_context():
            from flask import session
            if doctor_id is not None:
                session["doctor_id"] = doctor_id
            return get_owned_patient(patient_id)


# ---------------------------------------------------------------------------
# Stage 2: ownership helper and access protection
# ---------------------------------------------------------------------------
class TestOwnershipHelper(PatientTestBase):
    def test_doctor_gets_own_patient(self):
        patient = self.helper_as(1, WEBER_PATIENT)
        self.assertEqual((patient["first_name"], patient["doctor_id"]), ("John", 1))

    def test_other_doctors_patient_gives_404(self):
        with self.assertRaises(NotFound):
            self.helper_as(1, OKAFOR_PATIENT)

    def test_archived_patient_gives_404(self):
        with self.assertRaises(NotFound):
            self.helper_as(1, WEBER_ARCHIVED)

    def test_missing_patient_gives_404(self):
        with self.assertRaises(NotFound):
            self.helper_as(1, MISSING_PATIENT)

    def test_nobody_logged_in_gives_404(self):
        with self.assertRaises(NotFound):
            self.helper_as(None, WEBER_PATIENT)

    def test_old_name_is_the_same_function(self):
        # clinical.py (Role 6) imports get_own_patient: it must be the same check.
        self.assertIs(get_own_patient, get_owned_patient)


class TestAge(unittest.TestCase):
    def test_day_before_birthday(self):
        self.assertEqual(age_from("1981-01-15", today=date(2027, 1, 14)), 45)

    def test_on_birthday(self):
        self.assertEqual(age_from("1981-01-15", today=date(2027, 1, 15)), 46)

    def test_born_on_29_february(self):
        # In a non-leap year the birthday counts as reached on 1 March.
        self.assertEqual(age_from("2000-02-29", today=date(2027, 2, 28)), 26)
        self.assertEqual(age_from("2000-02-29", today=date(2027, 3, 1)), 27)


class TestAccessProtection(PatientTestBase):
    GET_ROUTES = ["/patients/", "/patients/add", f"/patients/{WEBER_PATIENT}",
                  f"/patients/{WEBER_PATIENT}/edit", f"/patients/{WEBER_PATIENT}/photo"]
    POST_ROUTES = ["/patients/add", f"/patients/{WEBER_PATIENT}/edit",
                   f"/patients/{WEBER_PATIENT}/delete"]

    def test_logged_out_user_is_sent_to_login(self):
        for url in self.GET_ROUTES:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertIn("/login", r.headers["Location"], url)
        for url in self.POST_ROUTES:
            r = self.post(url)                         # valid CSRF token, but not logged in
            self.assertEqual(r.status_code, 302, url)
            self.assertIn("/login", r.headers["Location"], url)

    def test_doctor_cannot_reach_other_doctors_patient(self):
        self.login()                                   # dr_weber
        for suffix in ("", "/edit", "/photo"):
            r = self.client.get(f"/patients/{OKAFOR_PATIENT}{suffix}")
            self.assertEqual(r.status_code, 404, suffix)
        for suffix in ("/edit", "/delete"):
            r = self.post(f"/patients/{OKAFOR_PATIENT}{suffix}")
            self.assertEqual(r.status_code, 404, suffix)

    def test_archived_patient_cannot_be_opened(self):
        self.login()
        self.assertEqual(self.client.get(f"/patients/{WEBER_ARCHIVED}").status_code, 404)

    def test_archive_cannot_be_triggered_by_a_link(self):
        self.login()
        r = self.client.get(f"/patients/{WEBER_PATIENT}/delete")
        self.assertEqual(r.status_code, 405)          # 405 = method not allowed

    def test_post_without_csrf_token_is_rejected(self):
        self.login()
        for url in self.POST_ROUTES:
            r = self.client.post(url, data={})         # no _csrf field
            self.assertEqual(r.status_code, 400, url)

    def test_patient_pages_are_not_cached(self):
        self.login()
        r = self.client.get("/patients/")
        self.assertEqual(r.headers.get("Cache-Control"), "no-store")


# ---------------------------------------------------------------------------
# Stage 3: READ (patient list and patient record page)
# ---------------------------------------------------------------------------
class TestPatientList(PatientTestBase):
    def list_html(self, client=None):
        return (client or self.client).get("/patients/").get_data(as_text=True)

    def test_doctor_a_sees_only_own_active_patients(self):
        self.login()                                          # dr_weber
        html = self.list_html()
        self.assertIn("John Smith", html)                     # her patient 1
        self.assertIn("Mary Johnson", html)                   # her patient 2
        self.assertNotIn("Becker", html)                      # her ARCHIVED patient 3
        self.assertNotIn("Williams", html)                    # Okafor's patient 4
        self.assertNotIn("Brown", html)                       # Okafor's patient 5

    def test_doctor_b_sees_only_own_patients(self):
        okafor = self.other_client()
        self.login("dr_okafor", "OkaforDemo#2026!", client=okafor)
        html = self.list_html(okafor)
        self.assertIn("Sarah Williams", html)
        self.assertIn("David Brown", html)
        self.assertNotIn("Smith", html)
        self.assertNotIn("Johnson", html)

    def test_list_is_sorted_by_last_name(self):
        self.login()
        html = self.list_html()
        self.assertLess(html.index("Johnson"), html.index("Smith"))   # J before S

    def test_list_shows_age_calculated_from_date_of_birth(self):
        self.login()
        html = self.list_html()
        self.assertIn(f"<td>{age_from('1981-01-15')}</td>", html)    # John Smith

    def test_list_links_open_the_patient_record(self):
        self.login()
        self.assertIn('href="/patients/1"', self.list_html())

    def test_empty_list_shows_a_message(self):
        self.login()
        # Archive both active patients of dr_weber directly in the database.
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.execute("UPDATE patients SET is_archived = 1, archived_at = '2026-12-01T10:00:00Z' "
                     "WHERE doctor_id = 1")
        conn.commit()
        conn.close()
        self.assertIn("No patients yet.", self.list_html())


class TestPatientRecordPage(PatientTestBase):
    def test_record_shows_demographics_and_age(self):
        self.login()
        html = self.client.get(f"/patients/{WEBER_PATIENT}").get_data(as_text=True)
        for text in ("MR001", "John Smith", "1981-01-15", "Male", "0123456789",
                     "johnsmith@example.com", "Example Street 1, Germany", "O+"):
            self.assertIn(text, html)
        self.assertIn(f"{age_from('1981-01-15')} (born 1981-01-15)", html)

    def test_record_shows_linked_clinical_data(self):
        self.login()
        html = self.client.get(f"/patients/{WEBER_PATIENT}").get_data(as_text=True)
        self.assertIn("Penicillin", html)                      # allergy
        self.assertIn("Type 2 diabetes mellitus", html)        # medical history
        self.assertIn("Metformin", html)                       # medication
        self.assertIn("132/84", html)                          # vital signs (blood pressure)

    def test_record_does_not_show_other_patients_data(self):
        self.login()
        html = self.client.get(f"/patients/{WEBER_PATIENT}").get_data(as_text=True)
        self.assertNotIn("Asthma", html)                       # Mary Johnson's condition
        self.assertNotIn("Peanuts", html)                      # Okafor's patient's allergy

    def test_record_has_edit_and_back_links(self):
        self.login()
        html = self.client.get(f"/patients/{WEBER_PATIENT}").get_data(as_text=True)
        self.assertIn(f'href="/patients/{WEBER_PATIENT}/edit"', html)
        self.assertIn('href="/patients/"', html)


# ---------------------------------------------------------------------------
# Stage 4: CREATE (register a patient)
# ---------------------------------------------------------------------------
NEW_PATIENT = {"patientId": "MR010", "fullName": "Lena Maria Vogel", "dob": "1988-03-12",
               "gender": "Female", "phone": "+49 851 123456", "email": "Lena.Vogel@Example.com",
               "address": "Bahnhofstrasse 5, Deggendorf", "bloodGroup": "A-",
               "allergies": ["Drug Allergy", "Food Allergy"],
               "medicalHistory": "Migraine since 2010."}


class TestRegisterPatient(PatientTestBase):
    def count_patients(self):
        return self.sql("SELECT COUNT(*) FROM patients")[0][0]

    def register(self, client=None, **changes):
        return self.post("/patients/add", dict(NEW_PATIENT, **changes), client=client)

    def test_form_page_loads(self):
        self.login()
        r = self.client.get("/patients/add")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Register New Patient", r.get_data(as_text=True))

    def test_patient_is_registered_with_all_data(self):
        self.login()
        r = self.register()
        self.assertEqual(r.status_code, 302)                 # redirected to the new record
        new_id = int(r.headers["Location"].rstrip("/").split("/")[-1])

        p = self.sql("SELECT * FROM patients WHERE patient_id = ?", (new_id,))[0]
        self.assertEqual((p["doctor_id"], p["patient_code"], p["first_name"], p["last_name"]),
                         (1, "MR010", "Lena Maria", "Vogel"))
        self.assertEqual((p["date_of_birth"], p["gender"], p["blood_group"], p["email"]),
                         ("1988-03-12", "Female", "A-", "lena.vogel@example.com"))
        self.assertEqual(p["is_archived"], 0)

        cats = [r["category"] for r in self.sql(
            "SELECT category FROM allergies WHERE patient_id = ? ORDER BY allergy_id", (new_id,))]
        self.assertEqual(cats, ["Drug Allergy", "Food Allergy"])
        history = self.sql("SELECT description FROM medical_history WHERE patient_id = ?", (new_id,))
        self.assertEqual(history[0]["description"], "Migraine since 2010.")

        page = self.client.get(f"/patients/{new_id}").get_data(as_text=True)
        self.assertIn("registered successfully", page)       # success message shown
        self.assertIn("Lena Maria Vogel", self.client.get("/patients/").get_data(as_text=True))

    def test_optional_fields_can_be_empty(self):
        self.login()
        r = self.register(email="", address="", bloodGroup="", allergies=[], medicalHistory="")
        self.assertEqual(r.status_code, 302)
        p = self.sql("SELECT email, address, blood_group FROM patients WHERE patient_code='MR010'")[0]
        self.assertEqual(tuple(p), (None, None, None))       # stored as NULL

    def test_invalid_dates_are_rejected(self):
        self.login()
        before = self.count_patients()
        for bad in ("2999-01-01",      # future
                    "2026-02-30",      # impossible date
                    "12/03/1988",      # wrong format
                    "19880312",        # no dashes
                    "1850-06-01",      # before 1900
                    ""):               # missing
            r = self.register(dob=bad)
            self.assertEqual(r.status_code, 200, bad)        # form shown again
        self.assertEqual(self.count_patients(), before)      # nothing saved

    def test_required_and_listed_values_are_checked(self):
        self.login()
        before = self.count_patients()
        bad_inputs = [{"patientId": ""}, {"patientId": "MR 010"}, {"patientId": "X" * 31},
                      {"fullName": "Lena"}, {"gender": ""}, {"gender": "Unknown"},
                      {"phone": ""}, {"phone": "call me"}, {"email": "not-an-email"},
                      {"bloodGroup": "Z+"}, {"allergies": ["Cat Allergy"]},
                      {"allergies": ["No Known Allergies", "Drug Allergy"]}]
        for change in bad_inputs:
            self.assertEqual(self.register(**change).status_code, 200, change)
        self.assertEqual(self.count_patients(), before)

    def test_form_keeps_typed_values_after_an_error(self):
        self.login()
        html = self.register(dob="2999-01-01").get_data(as_text=True)
        self.assertIn("cannot be in the future", html)
        self.assertIn('value="Lena Maria Vogel"', html)

    def test_duplicate_code_for_same_doctor_is_rejected(self):
        self.login()
        before = self.count_patients()
        for code in ("MR001", "mr001"):                      # also when only the case differs
            html = self.register(patientId=code).get_data(as_text=True)
            self.assertIn("already used", html, code)
        self.assertEqual(self.count_patients(), before)

    def test_different_doctors_can_use_the_same_code(self):
        # MR003 belongs to dr_weber (archived). dr_okafor may still use MR003.
        okafor = self.other_client()
        self.login("dr_okafor", "OkaforDemo#2026!", client=okafor)
        r = self.register(client=okafor, patientId="MR003")
        self.assertEqual(r.status_code, 302)
        owners = [r["doctor_id"] for r in self.sql(
            "SELECT doctor_id FROM patients WHERE patient_code = 'MR003' ORDER BY doctor_id")]
        self.assertEqual(owners, [1, 2])

    def test_owner_cannot_be_chosen_through_form_fields(self):
        # Mass assignment attempt: extra fields that try to set the owner,
        # the id or the archive flag must be ignored.
        self.login()                                         # dr_weber = doctor 1
        r = self.register(doctor_id="2", patient_id="4", is_archived="1",
                          archived_at="2026-01-01T00:00:00Z")
        self.assertEqual(r.status_code, 302)
        p = self.sql("SELECT * FROM patients WHERE patient_code = 'MR010'")[0]
        self.assertEqual((p["doctor_id"], p["is_archived"]), (1, 0))
        self.assertNotEqual(p["patient_id"], 4)
        # dr_okafor's real patient 4 is untouched.
        self.assertEqual(self.sql("SELECT first_name FROM patients WHERE patient_id = 4")[0][0],
                         "Sarah")

    def test_sql_injection_is_stored_as_plain_text(self):
        self.login()
        attack = "Robert'); DROP TABLE patients;-- Tables"
        r = self.register(fullName=attack)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.sql("SELECT COUNT(*) FROM patients")[0][0], 6)   # 5 + 1, table intact
        stored = self.sql("SELECT first_name FROM patients WHERE patient_code='MR010'")[0][0]
        self.assertEqual(stored, "Robert'); DROP TABLE patients;--")
        # The list still shows only this doctor's patients (no records exposed).
        html = self.client.get("/patients/").get_data(as_text=True)
        self.assertNotIn("Williams", html)

    def test_html_in_a_name_is_shown_as_text(self):
        self.login()
        r = self.register(fullName="<script>alert(1)</script> Vogel")
        new_id = r.headers["Location"].rstrip("/").split("/")[-1]
        html = self.client.get(f"/patients/{new_id}").get_data(as_text=True)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)

    def test_register_without_csrf_token_is_rejected(self):
        self.login()
        before = self.count_patients()
        r = self.client.post("/patients/add", data=NEW_PATIENT)            # no _csrf
        self.assertEqual(r.status_code, 400)
        r = self.client.post("/patients/add", data=dict(NEW_PATIENT, _csrf="forged"))
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.count_patients(), before)


# ---------------------------------------------------------------------------
# Stage 5: UPDATE (edit a patient)
# ---------------------------------------------------------------------------
# John Smith (patient 1) as the edit form shows him, with a few changes.
JOHN_EDITED = {"patientId": "MR001", "fullName": "John Peter Smith", "dob": "1981-01-15",
               "gender": "Male", "phone": "0987 654321", "email": "john.smith@example.com",
               "address": "New Street 2, Germany", "bloodGroup": "O+",
               "allergies": ["Drug Allergy"], "medicalHistory": "Summary written by the doctor."}


class TestEditPatient(PatientTestBase):
    def edit(self, client=None, patient_id=WEBER_PATIENT, **changes):
        return self.post(f"/patients/{patient_id}/edit", dict(JOHN_EDITED, **changes), client=client)

    def john(self):
        return self.sql("SELECT * FROM patients WHERE patient_id = ?", (WEBER_PATIENT,))[0]

    def test_edit_form_is_prefilled_from_the_database(self):
        self.login()
        html = self.client.get(f"/patients/{WEBER_PATIENT}/edit").get_data(as_text=True)
        for expected in ('value="MR001"', 'value="John Smith"', 'value="1981-01-15"',
                         'value="0123456789"', 'value="johnsmith@example.com"',
                         "Example Street 1, Germany"):
            self.assertIn(expected, html)
        # Ticked checkbox and selected options come from the stored values.
        self.assertRegex(html, r'value="Drug Allergy"\s+checked')
        self.assertRegex(html, r'value="Male"\s+checked')
        self.assertIn('value="O+" selected', html)

    def test_changes_are_saved(self):
        self.login()
        before = self.john()["updated_at"]
        r = self.edit()
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers["Location"].endswith(f"/patients/{WEBER_PATIENT}"))
        john = self.john()
        self.assertEqual((john["first_name"], john["last_name"], john["phone"], john["address"]),
                         ("John Peter", "Smith", "0987 654321", "New Street 2, Germany"))
        self.assertEqual((john["doctor_id"], john["is_archived"]), (1, 0))   # unchanged
        self.assertGreaterEqual(john["updated_at"], before)
        page = self.client.get(f"/patients/{WEBER_PATIENT}").get_data(as_text=True)
        self.assertIn("updated successfully", page)
        self.assertIn("John Peter Smith", page)

    def test_still_ticked_allergy_keeps_its_details(self):
        self.login()
        self.edit(allergies=["Drug Allergy", "Food Allergy"])
        rows = self.sql("SELECT category, allergen FROM allergies WHERE patient_id = ? "
                        "ORDER BY allergy_id", (WEBER_PATIENT,))
        self.assertEqual([tuple(r) for r in rows],
                         [("Drug Allergy", "Penicillin"),            # kept, with its details
                          ("Food Allergy", "Not specified")])        # newly added

    def test_unticked_allergy_is_removed(self):
        self.login()
        self.edit(allergies=["No Known Allergies"])
        cats = [r[0] for r in self.sql("SELECT category FROM allergies WHERE patient_id = ?",
                                       (WEBER_PATIENT,))]
        self.assertEqual(cats, ["No Known Allergies"])

    def test_history_summary_is_added_changed_and_removed(self):
        self.login()
        summary = ("SELECT description FROM medical_history WHERE patient_id = ? "
                   "AND condition_name = 'Medical history (summary)'")
        specific = "SELECT COUNT(*) FROM medical_history WHERE patient_id = ? AND condition_name != " \
                   "'Medical history (summary)'"
        self.edit(medicalHistory="First text.")
        self.assertEqual(self.sql(summary, (WEBER_PATIENT,))[0][0], "First text.")
        self.edit(medicalHistory="Second text.")
        self.assertEqual(self.sql(summary, (WEBER_PATIENT,))[0][0], "Second text.")
        self.edit(medicalHistory="")
        self.assertEqual(self.sql(summary, (WEBER_PATIENT,)), [])
        # The two specific diagnoses (diabetes, hypertension) were never touched.
        self.assertEqual(self.sql(specific, (WEBER_PATIENT,))[0][0], 2)

    def test_invalid_changes_save_nothing(self):
        self.login()
        before = tuple(self.john())
        for change in ({"dob": "2999-01-01"}, {"dob": "2026-02-30"}, {"fullName": "John"},
                       {"gender": "x"}, {"patientId": ""}):
            r = self.edit(**change)
            self.assertEqual(r.status_code, 200, change)
        self.assertEqual(tuple(self.john()), before)

    def test_code_of_another_own_patient_is_rejected(self):
        self.login()
        html = self.edit(patientId="MR002").get_data(as_text=True)    # Mary Johnson's code
        self.assertIn("already used", html)
        self.assertEqual(self.john()["patient_code"], "MR001")

    def test_doctor_cannot_edit_other_doctors_patient(self):
        self.login()                                                    # dr_weber
        r = self.edit(patient_id=OKAFOR_PATIENT, fullName="Hacked Name")
        self.assertEqual(r.status_code, 404)
        sarah = self.sql("SELECT first_name, last_name FROM patients WHERE patient_id = 4")[0]
        self.assertEqual(tuple(sarah), ("Sarah", "Williams"))

    def test_owner_cannot_be_changed_through_form_fields(self):
        self.login()
        self.edit(doctor_id="2", is_archived="1", patient_id="4")
        john = self.john()
        self.assertEqual((john["doctor_id"], john["is_archived"]), (1, 0))

    def test_archived_patient_cannot_be_edited(self):
        self.login()
        self.assertEqual(self.client.get(f"/patients/{WEBER_ARCHIVED}/edit").status_code, 404)
        self.assertEqual(self.edit(patient_id=WEBER_ARCHIVED).status_code, 404)

    def test_edit_without_csrf_token_is_rejected(self):
        self.login()
        before = tuple(self.john())
        r = self.client.post(f"/patients/{WEBER_PATIENT}/edit", data=JOHN_EDITED)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(tuple(self.john()), before)


# ---------------------------------------------------------------------------
# Stage 6: DELETE (archive a patient)
# ---------------------------------------------------------------------------
class TestArchivePatient(PatientTestBase):
    def archive(self, patient_id=WEBER_PATIENT, client=None):
        return self.post(f"/patients/{patient_id}/delete", client=client)

    def row(self, patient_id=WEBER_PATIENT):
        return self.sql("SELECT * FROM patients WHERE patient_id = ?", (patient_id,))[0]

    def test_archive_sets_flag_and_time(self):
        self.login()
        r = self.archive()
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers["Location"].endswith("/patients/"))
        john = self.row()
        self.assertEqual(john["is_archived"], 1)
        self.assertRegex(john["archived_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

    def test_archived_patient_disappears_from_list_and_dashboard(self):
        self.login()
        dashboard_before = self.client.get("/dashboard").get_data(as_text=True)
        self.archive()
        html = self.client.get("/patients/").get_data(as_text=True)
        self.assertIn("was deleted", html)                         # message shown
        self.assertNotIn("<td>John Smith</td>", html)
        self.assertIn("Mary Johnson", html)                        # other patient still listed
        self.assertNotIn("Smith", self.client.get("/dashboard").get_data(as_text=True))
        self.assertIn("Smith", dashboard_before)

    def test_archived_patient_cannot_be_opened_edited_or_archived_again(self):
        self.login()
        self.archive()
        self.assertEqual(self.client.get(f"/patients/{WEBER_PATIENT}").status_code, 404)
        self.assertEqual(self.client.get(f"/patients/{WEBER_PATIENT}/edit").status_code, 404)
        self.assertEqual(self.archive().status_code, 404)

    def test_medical_records_are_kept(self):
        self.login()
        tables = ("allergies", "medical_history", "medications", "encounters", "vital_signs")
        count = "SELECT COUNT(*) FROM {} WHERE patient_id = ?"
        before = {t: self.sql(count.format(t), (WEBER_PATIENT,))[0][0] for t in tables}
        self.archive()
        after = {t: self.sql(count.format(t), (WEBER_PATIENT,))[0][0] for t in tables}
        self.assertEqual(after, before)                            # nothing erased
        self.assertEqual(self.row()["first_name"], "John")         # patient row still there

    def test_doctor_cannot_archive_other_doctors_patient(self):
        self.login()                                               # dr_weber
        self.assertEqual(self.archive(OKAFOR_PATIENT).status_code, 404)
        self.assertEqual(self.row(OKAFOR_PATIENT)["is_archived"], 0)

    def test_archive_needs_post_and_csrf_token(self):
        self.login()
        self.assertEqual(self.client.get(f"/patients/{WEBER_PATIENT}/delete").status_code, 405)
        r = self.client.post(f"/patients/{WEBER_PATIENT}/delete", data={})   # no _csrf
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.row()["is_archived"], 0)

    def test_delete_buttons_ask_for_confirmation(self):
        self.login()
        for url in ("/patients/", f"/patients/{WEBER_PATIENT}"):
            html = self.client.get(url).get_data(as_text=True)
            self.assertIn('data-confirm="Are you sure you want to delete this patient?"', html, url)

    def test_archived_code_stays_taken_for_the_same_doctor_only(self):
        self.login()
        self.archive()                                             # John Smith, MR001
        html = self.post("/patients/add", dict(NEW_PATIENT, patientId="MR001")).get_data(as_text=True)
        self.assertIn("already used", html)


# ---------------------------------------------------------------------------
# The full journey, as a doctor would use it in the demo
# ---------------------------------------------------------------------------
class TestFullCrudJourney(PatientTestBase):
    def test_create_read_update_archive(self):
        self.login()
        # Create
        r = self.post("/patients/add", NEW_PATIENT)
        pid = int(r.headers["Location"].rstrip("/").split("/")[-1])
        # Read
        self.assertIn("Lena Maria Vogel", self.client.get("/patients/").get_data(as_text=True))
        self.assertIn("Migraine since 2010.", self.client.get(f"/patients/{pid}").get_data(as_text=True))
        # Update
        self.post(f"/patients/{pid}/edit", dict(NEW_PATIENT, fullName="Lena Vogel-Schmidt"))
        self.assertIn("Lena Vogel-Schmidt", self.client.get(f"/patients/{pid}").get_data(as_text=True))
        # Delete (archive)
        self.post(f"/patients/{pid}/delete")
        # Look for her table row, not just her name: the success message
        # ("Patient Lena Vogel-Schmidt was deleted ...") contains the name too.
        self.assertNotIn("<td>Lena Vogel-Schmidt</td>",
                         self.client.get("/patients/").get_data(as_text=True))
        self.assertEqual(self.sql("SELECT is_archived FROM patients WHERE patient_id = ?", (pid,))[0][0], 1)


if __name__ == "__main__":
    unittest.main()