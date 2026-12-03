"""End-to-end tests of the integrated MediRecord application.

File:   tests/test_app_flow.py

Run from the project root (the folder that contains app.py):

    python -m unittest tests.test_app_flow -v

Every test builds a temporary database from database/schema.sql and
database/sample_data.sql, so the real instance/ehr.db is never touched.
"""

import io
import os
import re
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend import create_app

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = (ROOT / "database" / "schema.sql").read_text(encoding="utf-8")
SAMPLE = (ROOT / "database" / "sample_data.sql").read_text(encoding="utf-8")

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64           # starts like a real PNG file
STRONG = "Str0ng!Passw0rd#2026"

PATIENT = {"patientId": "T100", "fullName": "Nina Example", "dob": "1990-05-05",
           "gender": "Female", "phone": "0100 123456", "email": "nina@example.com",
           "address": "Example Street 1", "bloodGroup": "O+",
           "medicalHistory": "Asthma since childhood."}


class AppFlowTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db_path = os.path.join(self.tmp, "ehr.db")
        conn = sqlite3.connect(self.db_path)
        conn.executescript(SCHEMA + SAMPLE)
        conn.commit()
        conn.close()
        self.app = create_app({"DATABASE": self.db_path, "TESTING": True,
                               "UPLOAD_FOLDER": os.path.join(self.tmp, "uploads")})
        self.client = self.app.test_client()
        self.emails = []
        patcher = mock.patch("backend.auth.send_email",
                             lambda to, subject, body: self.emails.append((to, subject, body)) or True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(shutil.rmtree, self.tmp, True)

    # ---------- helpers ----------
    def sql(self, query, args=()):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            return conn.execute(query, args).fetchall()
        finally:
            conn.close()

    def token(self, client=None):
        """Read the CSRF token from a page, like a browser would."""
        client = client or self.client
        html = client.get("/login").get_data(as_text=True)
        return re.search(r'name="_csrf" value="([0-9a-f]+)"', html).group(1)

    def post(self, url, data=None, client=None, **kwargs):
        client = client or self.client
        data = dict(data or {})
        data["_csrf"] = self.token(client)
        return client.post(url, data=data, **kwargs)

    def login(self, username="dr_weber", password="WeberDemo#2026!", client=None):
        return self.post("/login", {"username": username, "password": password}, client=client)

    def other_client(self):
        return self.app.test_client()

    def patient_of(self, username):
        return self.sql("SELECT p.* FROM patients p JOIN doctors d ON d.doctor_id = p.doctor_id "
                        "WHERE d.username = ? AND p.is_archived = 0 ORDER BY p.patient_id",
                        (username,))[0]

    # ---------- public pages ----------
    def test_public_pages_load(self):
        for url in ("/", "/ehr-info", "/about", "/login", "/register", "/forgot", "/api/health"):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_static_css_is_served_but_database_is_not(self):
        self.assertEqual(self.client.get("/static/css/style.css").status_code, 200)
        self.assertEqual(self.client.get("/instance/ehr.db").status_code, 404)
        self.assertEqual(self.client.get("/static/../instance/ehr.db").status_code, 404)

    def test_protected_pages_redirect_when_logged_out(self):
        for url in ("/dashboard", "/patients/", "/patients/add", "/patients/1"):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertIn("/login", r.headers["Location"])

    def test_post_without_csrf_token_is_rejected(self):
        r = self.client.post("/login", data={"username": "dr_weber", "password": "x"})
        self.assertEqual(r.status_code, 400)

    # ---------- registration and login ----------
    def register(self, **overrides):
        data = {"full_name": "Dr Test Person", "email": "test.person@example.com",
                "username": "drtest", "registration_number": "REG-777",
                "password": STRONG, "password_confirm": STRONG, "terms": "1"}
        data.update(overrides)
        return self.post("/register", data)

    def test_register_confirm_and_login(self):
        r = self.register()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(self.emails), 1)
        # Not confirmed yet: login must fail.
        r = self.login("drtest", STRONG)
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("dashboard", r.headers.get("Location", ""))
        # Confirm through the emailed link, then log in.
        link = re.search(r"/confirm/(\S+)", self.emails[0][2]).group(1)
        self.assertEqual(self.client.get(f"/confirm/{link}").status_code, 200)
        r = self.login("drtest", STRONG)
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers["Location"].endswith("/dashboard"))
        # The link works only once.
        self.assertIn("invalid", self.client.get(f"/confirm/{link}").get_data(as_text=True).lower())
        # The raw token is never stored, only its hash.
        raw = self.sql("SELECT token_hash FROM auth_tokens")[0]["token_hash"]
        self.assertNotEqual(raw, link)

    def test_weak_password_and_duplicates_rejected(self):
        self.register(password="short", password_confirm="short")
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM doctors WHERE username='drtest'")[0]["c"], 0)
        self.register(password="alllowercase12!!", password_confirm="alllowercase12!!")
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM doctors WHERE username='drtest'")[0]["c"], 0)
        self.register(username="dr_weber")
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM doctors")[0]["c"], 2)
        self.register(email="alice.weber@example.com")
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM doctors")[0]["c"], 2)

    def test_wrong_password_and_unknown_user(self):
        for user, pw in (("dr_weber", "wrong"), ("nobody", "WeberDemo#2026!")):
            r = self.login(user, pw)
            self.assertEqual(r.status_code, 200)
            self.assertIn("Invalid username or password", r.get_data(as_text=True))

    def test_logout_ends_session(self):
        self.login()
        self.assertEqual(self.client.get("/dashboard").status_code, 200)
        self.client.get("/logout")
        self.assertEqual(self.client.get("/dashboard").status_code, 302)

    def test_forgot_and_reset_password(self):
        self.post("/forgot", {"email": "alice.weber@example.com"})
        self.assertEqual(len(self.emails), 1)
        token = re.search(r"/reset/(\S+)", self.emails[0][2]).group(1)
        new_pw = "N3w!Passw0rd#Strong"
        self.post(f"/reset/{token}", {"password": new_pw, "password_confirm": new_pw})
        self.assertEqual(self.login("dr_weber", new_pw).status_code, 302)
        # Unknown email: same neutral answer, no email sent.
        self.post("/forgot", {"email": "nobody@example.com"})
        self.assertEqual(len(self.emails), 1)

    # ---------- patient CRUD ----------
    def test_dashboard_and_list_show_only_own_patients(self):
        self.login()
        own = self.patient_of("dr_weber")
        other = self.patient_of("dr_okafor")
        html = self.client.get("/patients/").get_data(as_text=True)
        self.assertIn(own["last_name"], html)
        self.assertNotIn(other["last_name"], html)
        self.assertEqual(self.client.get("/dashboard").status_code, 200)

    def test_create_read_update_delete(self):
        self.login()
        data = dict(PATIENT, allergies=["Drug Allergy", "Food Allergy"])
        r = self.post("/patients/add", data, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 302)
        pid = int(r.headers["Location"].rstrip("/").split("/")[-1])

        # Read
        html = self.client.get(f"/patients/{pid}").get_data(as_text=True)
        self.assertIn("Nina Example", html)
        self.assertIn("Drug Allergy", html)
        self.assertIn("Asthma since childhood.", html)

        # Update (change name, tick No Known Allergies only, clear history)
        edit = dict(PATIENT, patientId="T100", fullName="Nina Changed", allergies=["No Known Allergies"],
                    medicalHistory="")
        r = self.post(f"/patients/{pid}/edit", edit, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 302)
        row = self.sql("SELECT * FROM patients WHERE patient_id=?", (pid,))[0]
        self.assertEqual(row["last_name"], "Changed")
        cats = [a["category"] for a in self.sql("SELECT category FROM allergies WHERE patient_id=?", (pid,))]
        self.assertEqual(cats, ["No Known Allergies"])
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM medical_history WHERE patient_id=?", (pid,))[0]["c"], 0)

        # Delete (archive)
        r = self.post(f"/patients/{pid}/delete")
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.sql("SELECT is_archived FROM patients WHERE patient_id=?", (pid,))[0][0], 1)
        self.assertEqual(self.client.get(f"/patients/{pid}").status_code, 404)
        self.assertNotIn("Nina", self.client.get("/patients/").get_data(as_text=True))

    # Photo upload and display belong to Role 6 (Ruben). These two tests describe
    # the finished feature. They are skipped until it is delivered: then remove
    # the @unittest.skip lines and make them pass.
    @unittest.skip("Photo upload/display is Role 6's job and is not on main yet")
    def test_photo_upload_and_display(self):
        self.login()
        data = dict(PATIENT, patientPhoto=(io.BytesIO(PNG), "me.png"))
        r = self.post("/patients/add", data, content_type="multipart/form-data")
        pid = int(r.headers["Location"].rstrip("/").split("/")[-1])
        photo = self.client.get(f"/patients/{pid}/photo")
        self.assertEqual(photo.status_code, 200)
        self.assertEqual(photo.data, PNG)

    def test_edit_form_is_prefilled(self):
        self.login()
        own = self.patient_of("dr_weber")
        html = self.client.get(f"/patients/{own['patient_id']}/edit").get_data(as_text=True)
        self.assertIn(own["patient_code"], html)
        self.assertIn(own["date_of_birth"], html)

    def test_other_doctors_patient_is_not_reachable(self):
        weber_patient = self.patient_of("dr_weber")["patient_id"]
        okafor = self.other_client()
        self.login("dr_okafor", "OkaforDemo#2026!", client=okafor)
        for suffix in ("", "/edit", "/photo"):
            self.assertEqual(okafor.get(f"/patients/{weber_patient}{suffix}").status_code, 404, suffix)
        r = self.post(f"/patients/{weber_patient}/edit", dict(PATIENT), client=okafor)
        self.assertEqual(r.status_code, 404)
        r = self.post(f"/patients/{weber_patient}/delete", client=okafor)
        self.assertEqual(r.status_code, 404)
        self.assertEqual(self.sql("SELECT is_archived FROM patients WHERE patient_id=?", (weber_patient,))[0][0], 0)

    def test_validation_errors_keep_the_form_and_save_nothing(self):
        self.login()
        before = self.sql("SELECT COUNT(*) c FROM patients")[0]["c"]
        bad = dict(PATIENT, dob="2999-01-01", fullName="Single")
        r = self.post("/patients/add", bad, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Single", r.get_data(as_text=True))       # form re-filled
        bad = dict(PATIENT, allergies=["No Known Allergies", "Drug Allergy"])
        self.assertEqual(self.post("/patients/add", bad, content_type="multipart/form-data").status_code, 200)
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM patients")[0]["c"], before)

    def test_duplicate_patient_code_for_same_doctor_is_rejected(self):
        self.login()
        code = self.patient_of("dr_weber")["patient_code"]
        r = self.post("/patients/add", dict(PATIENT, patientId=code), content_type="multipart/form-data")
        self.assertEqual(r.status_code, 200)
        self.assertIn("already used", r.get_data(as_text=True))

    @unittest.skip("Photo upload/display is Role 6's job and is not on main yet")
    def test_fake_image_is_rejected(self):
        self.login()
        data = dict(PATIENT, patientPhoto=(io.BytesIO(b"<script>alert(1)</script>"), "evil.png"))
        r = self.post("/patients/add", data, content_type="multipart/form-data")
        self.assertEqual(r.status_code, 200)
        self.assertIn("must be a JPG", r.get_data(as_text=True))
        self.assertEqual(self.sql("SELECT COUNT(*) c FROM patients WHERE patient_code='T100'")[0]["c"], 0)

    def test_html_in_names_is_escaped(self):
        self.login()
        data = dict(PATIENT, fullName="<script>alert(1)</script> Smith")
        r = self.post("/patients/add", data, content_type="multipart/form-data")
        pid = r.headers["Location"].rstrip("/").split("/")[-1]
        html = self.client.get(f"/patients/{pid}").get_data(as_text=True)
        self.assertNotIn("<script>alert(1)", html)
        self.assertIn("&lt;script&gt;", html)


if __name__ == "__main__":
    unittest.main()
