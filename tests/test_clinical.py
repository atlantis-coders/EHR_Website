"""Tests for adding medications and vital signs.

File:   tests/test_clinical.py

Run:  python -m unittest tests.test_clinical -v
Re-uses the temporary-database setup of tests/test_app_flow.py.
"""

import unittest

import tests.test_app_flow as flow


class ClinicalTest(unittest.TestCase):
    # Borrow the helpers (temporary database, login, CSRF) from the main flow tests.
    setUp = flow.AppFlowTest.setUp
    sql = flow.AppFlowTest.sql
    token = flow.AppFlowTest.token
    post = flow.AppFlowTest.post
    login = flow.AppFlowTest.login
    other_client = flow.AppFlowTest.other_client
    patient_of = flow.AppFlowTest.patient_of

    def setUp_patient(self):
        self.login()
        return self.patient_of("dr_weber")["patient_id"]

    def count(self, table, pid):
        return self.sql(f"SELECT COUNT(*) c FROM {table} WHERE patient_id=?", (pid,))[0]["c"]

    # ---------- medications ----------
    def test_add_medication_appears_on_patient_page(self):
        pid = self.setUp_patient()
        before = self.count("medications", pid)
        r = self.post(f"/patients/{pid}/medications/add",
                      {"medication_name": "Ibuprofen", "dosage": "400 mg", "frequency": "Twice daily",
                       "start_date": "2026-12-01", "end_date": "2026-12-08", "notes": "With food"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.count("medications", pid), before + 1)
        html = self.client.get(f"/patients/{pid}").get_data(as_text=True)
        self.assertIn("Ibuprofen", html)
        self.assertIn("Add a medication", html)           # the form is on the page

    def test_medication_validation(self):
        pid = self.setUp_patient()
        before = self.count("medications", pid)
        bad_forms = [
            {"medication_name": ""},
            {"medication_name": "X", "start_date": "not-a-date"},
            {"medication_name": "X", "start_date": "2026-12-10", "end_date": "2026-12-01"},
            {"medication_name": "X" * 101},
            {"medication_name": "X", "notes": "n" * 501},
        ]
        for data in bad_forms:
            r = self.post(f"/patients/{pid}/medications/add", data, follow_redirects=True)
            self.assertIn("alert-danger", r.get_data(as_text=True), data)
        self.assertEqual(self.count("medications", pid), before)

    def test_medication_html_is_escaped(self):
        pid = self.setUp_patient()
        self.post(f"/patients/{pid}/medications/add", {"medication_name": "<script>alert(1)</script>"})
        html = self.client.get(f"/patients/{pid}").get_data(as_text=True)
        self.assertNotIn("<script>alert(1)", html)

    # ---------- vital signs ----------
    def test_add_vitals_appear_on_patient_page(self):
        pid = self.setUp_patient()
        before = self.count("vital_signs", pid)
        r = self.post(f"/patients/{pid}/vitals/add",
                      {"weight_kg": "71,5", "height_cm": "180", "temperature_c": "36.8",
                       "systolic_bp": "118", "diastolic_bp": "76", "pulse_bpm": "64"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.count("vital_signs", pid), before + 1)
        row = self.sql("SELECT * FROM vital_signs WHERE patient_id=? ORDER BY vital_id DESC", (pid,))[0]
        self.assertEqual((row["weight_kg"], row["systolic_bp"], row["diastolic_bp"]), (71.5, 118, 76))
        self.assertIn("118/76", self.client.get(f"/patients/{pid}").get_data(as_text=True))

    def test_single_vital_sign_is_enough(self):
        pid = self.setUp_patient()
        before = self.count("vital_signs", pid)
        self.post(f"/patients/{pid}/vitals/add", {"pulse_bpm": "70"})
        self.assertEqual(self.count("vital_signs", pid), before + 1)

    def test_vitals_validation(self):
        pid = self.setUp_patient()
        before = self.count("vital_signs", pid)
        bad_forms = [
            {},                                                     # nothing entered
            {"systolic_bp": "120"},                                 # only one blood pressure value
            {"diastolic_bp": "80", "pulse_bpm": "70"},
            {"temperature_c": "60"},                                # impossible
            {"weight_kg": "-5"},
            {"weight_kg": "abc"},
            {"weight_kg": "nan"},
            {"weight_kg": "inf"},
            {"pulse_bpm": "70.5"},                                  # must be whole
            {"systolic_bp": "20", "diastolic_bp": "10"},
        ]
        for data in bad_forms:
            r = self.post(f"/patients/{pid}/vitals/add", data, follow_redirects=True)
            self.assertIn("alert-danger", r.get_data(as_text=True), data)
        self.assertEqual(self.count("vital_signs", pid), before)

    # ---------- security ----------
    def test_cannot_add_records_to_another_doctors_patient(self):
        weber_patient = self.patient_of("dr_weber")["patient_id"]
        meds, vitals = self.count("medications", weber_patient), self.count("vital_signs", weber_patient)
        okafor = self.other_client()
        self.login("dr_okafor", "OkaforDemo#2026!", client=okafor)
        r1 = self.post(f"/patients/{weber_patient}/medications/add", {"medication_name": "Evil"}, client=okafor)
        r2 = self.post(f"/patients/{weber_patient}/vitals/add", {"pulse_bpm": "70"}, client=okafor)
        self.assertEqual((r1.status_code, r2.status_code), (404, 404))
        self.assertEqual(self.count("medications", weber_patient), meds)
        self.assertEqual(self.count("vital_signs", weber_patient), vitals)

    def test_login_and_csrf_are_required(self):
        pid = self.patient_of("dr_weber")["patient_id"]
        # logged out
        r = self.post(f"/patients/{pid}/medications/add", {"medication_name": "X"})
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login", r.headers["Location"])
        # logged in but no CSRF token
        self.login()
        r = self.client.post(f"/patients/{pid}/vitals/add", data={"pulse_bpm": "70"})
        self.assertEqual(r.status_code, 400)

    def test_unknown_patient_returns_404(self):
        self.login()
        self.assertEqual(self.post("/patients/99999/medications/add", {"medication_name": "X"}).status_code, 404)


if __name__ == "__main__":
    unittest.main()
