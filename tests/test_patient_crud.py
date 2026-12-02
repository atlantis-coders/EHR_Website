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


if __name__ == "__main__":
    unittest.main()