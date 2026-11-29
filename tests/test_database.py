"""Database tests for the MediRecord EHR schema.

File:   tests/test_database.py

Run from the project root (the folder containing index.html):

    python -m unittest tests.test_database -v

Each test builds a fresh in-memory SQLite database from database/schema.sql and
database/sample_data.sql, so tests never touch instance/ehr.db and never
affect each other. Only the standard library plus Werkzeug is needed.
"""

import sqlite3
import unittest
from pathlib import Path

from werkzeug.security import check_password_hash

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = (ROOT / "database" / "schema.sql").read_text(encoding="utf-8")
SAMPLE = (ROOT / "database" / "sample_data.sql").read_text(encoding="utf-8")

NOW = "strftime('%Y-%m-%dT%H:%M:%SZ','now')"


def make_db(with_sample=True, foreign_keys=True):
    conn = sqlite3.connect(":memory:")
    if foreign_keys:
        conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    # schema.sql starts with PRAGMA foreign_keys = ON; remove it when the test
    # needs a connection that behaves like SQLite's default (enforcement OFF).
    conn.executescript(SCHEMA if foreign_keys
                       else SCHEMA.replace("PRAGMA foreign_keys = ON;", ""))
    if with_sample:
        conn.executescript(SAMPLE)
    return conn


class DatabaseTestCase(unittest.TestCase):
    def setUp(self):
        self.db = make_db()

    def tearDown(self):
        self.db.close()

    def new_patient(self, doctor_id=1, code="MR900", **overrides):
        values = dict(doctor_id=doctor_id, patient_code=code, first_name="Test",
                      last_name="Person", date_of_birth="1990-01-01",
                      gender="Other", phone="000")
        values.update(overrides)
        cols = ", ".join(values)
        marks = ", ".join("?" for _ in values)
        return self.db.execute(
            f"INSERT INTO patients ({cols}) VALUES ({marks})", tuple(values.values()))


class TestCreation(DatabaseTestCase):
    def test_all_ten_tables_exist(self):
        names = {r[0] for r in self.db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        self.assertEqual(names, {
            "doctors", "patients", "encounters", "medical_history", "medications",
            "allergies", "vital_signs", "immunizations", "lab_results", "auth_tokens"})

    def test_sample_data_loaded_and_consistent(self):
        counts = {t: self.db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
                  for t in ("doctors", "patients", "encounters", "medical_history",
                            "medications", "allergies", "vital_signs",
                            "immunizations", "lab_results")}
        self.assertEqual(counts["doctors"], 2)
        self.assertEqual(counts["patients"], 5)
        self.assertTrue(all(n > 0 for n in counts.values()), counts)
        self.assertEqual(self.db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_sample_doctor_passwords_verify(self):
        for username, password in (("dr_weber", "WeberDemo#2026!"),
                                   ("dr_okafor", "OkaforDemo#2026!")):
            row = self.db.execute(
                "SELECT password_hash, email_verified FROM doctors WHERE username=?",
                (username,)).fetchone()
            self.assertTrue(check_password_hash(row["password_hash"], password))
            self.assertFalse(check_password_hash(row["password_hash"], "wrong-password"))
            self.assertEqual(row["email_verified"], 1)

    def test_primary_keys_are_generated_and_increase(self):
        first = self.new_patient(code="MR901").lastrowid
        second = self.new_patient(code="MR902").lastrowid
        self.assertEqual(first, 6)          # sample data used ids 1-5
        self.assertEqual(second, first + 1)

    def test_autoincrement_never_reuses_an_id(self):
        new_id = self.new_patient(code="MR901").lastrowid
        self.db.execute("DELETE FROM patients WHERE patient_id = ?", (new_id,))
        again = self.new_patient(code="MR902").lastrowid
        self.assertGreater(again, new_id)


class TestForeignKeys(DatabaseTestCase):
    def test_pragma_off_silently_accepts_orphans(self):
        """Demonstrates WHY PRAGMA foreign_keys = ON is needed on every connection."""
        conn = make_db(with_sample=False, foreign_keys=False)
        conn.execute(
            "INSERT INTO patients (doctor_id, patient_code, first_name, last_name,"
            " date_of_birth, gender, phone) VALUES (999,'X1','A','B','1990-01-01','Other','1')")
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0], 1)
        conn.close()

    def test_patient_with_missing_doctor_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.new_patient(doctor_id=999)

    def test_child_record_with_missing_patient_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO medications (patient_id, medication_name)"
                            " VALUES (999, 'Ghost drug')")

    def test_physical_delete_of_patient_with_records_is_refused(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("DELETE FROM patients WHERE patient_id = 1")

    def test_physical_delete_of_doctor_with_patients_is_refused(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("DELETE FROM doctors WHERE doctor_id = 1")

    def test_deleting_doctor_cascades_only_to_auth_tokens(self):
        cur = self.db.execute(
            "INSERT INTO doctors (first_name,last_name,username,email,"
            "medical_registration_number,password_hash) "
            "VALUES ('No','Patients','temp_doc','temp@example.com','DEMO-REG-9','h')")
        doctor_id = cur.lastrowid
        self.db.execute(
            "INSERT INTO auth_tokens (doctor_id, token_hash, purpose, expires_at) "
            "VALUES (?, 'abc123', 'password_reset', '2030-01-01T00:00:00Z')", (doctor_id,))
        self.db.execute("DELETE FROM doctors WHERE doctor_id = ?", (doctor_id,))
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM auth_tokens").fetchone()[0], 0)


class TestUniqueConstraints(DatabaseTestCase):
    def test_duplicate_username_rejected_case_insensitively(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(
                "INSERT INTO doctors (first_name,last_name,username,email,"
                "medical_registration_number,password_hash) "
                "VALUES ('A','B','DR_WEBER','other@example.com','R-1','h')")

    def test_duplicate_email_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(
                "INSERT INTO doctors (first_name,last_name,username,email,"
                "medical_registration_number,password_hash) "
                "VALUES ('A','B','someone','alice.weber@example.com','R-2','h')")

    def test_email_must_be_lowercase(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(
                "INSERT INTO doctors (first_name,last_name,username,email,"
                "medical_registration_number,password_hash) "
                "VALUES ('A','B','someone','Mixed@Example.com','R-3','h')")

    def test_duplicate_patient_code_same_doctor_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.new_patient(doctor_id=1, code="MR001")

    def test_duplicate_patient_code_differs_only_by_case_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.new_patient(doctor_id=1, code="mr001")

    def test_same_patient_code_for_different_doctor_allowed(self):
        # MR001 already exists for doctors 1 and 2 in the sample data.
        rows = self.db.execute(
            "SELECT doctor_id FROM patients WHERE patient_code='MR001' ORDER BY doctor_id"
        ).fetchall()
        self.assertEqual([r[0] for r in rows], [1, 2])

    def test_archived_patient_still_holds_its_code(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.new_patient(doctor_id=1, code="MR003")   # patient 3 is archived

    def test_duplicate_token_hash_rejected(self):
        sql = ("INSERT INTO auth_tokens (doctor_id, token_hash, purpose, expires_at)"
               " VALUES (1, 'same', 'email_verification', '2030-01-01T00:00:00Z')")
        self.db.execute(sql)
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute(sql)


class TestCheckConstraints(DatabaseTestCase):
    def test_impossible_date_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.new_patient(code="D1", date_of_birth="2026-02-30")

    def test_wrong_date_format_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.new_patient(code="D2", date_of_birth="15/01/1981")

    def test_invalid_gender_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.new_patient(code="G1", gender="Unknown")

    def test_invalid_blood_group_rejected_but_null_allowed(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.new_patient(code="B1", blood_group="C+")
        self.new_patient(code="B2", blood_group=None)      # empty select is fine

    def test_patient_code_with_spaces_or_too_long_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.new_patient(code=" MR950")
        with self.assertRaises(sqlite3.IntegrityError):
            self.new_patient(code="X" * 31)

    def test_archive_flag_and_timestamp_must_agree(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.new_patient(code="A1", is_archived=1)                      # no timestamp
        with self.assertRaises(sqlite3.IntegrityError):
            self.new_patient(code="A2", is_archived=0,
                             archived_at="2026-10-01T09:30:00Z")            # timestamp, not archived

    def test_medication_end_before_start_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO medications (patient_id, medication_name, start_date, end_date)"
                            " VALUES (1,'X','2026-05-01','2026-04-01')")

    def test_vital_signs_need_at_least_one_measurement(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO vital_signs (patient_id, recorded_at)"
                            " VALUES (1, '2026-11-20T10:00:00Z')")

    def test_blood_pressure_must_be_both_values_or_neither(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO vital_signs (patient_id, recorded_at, systolic_bp)"
                            " VALUES (1, '2026-11-20T10:00:00Z', 120)")

    def test_vital_sign_values_outside_plausible_range_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO vital_signs (patient_id, recorded_at, temperature_c)"
                            " VALUES (1, '2026-11-20T10:00:00Z', 98.6)")   # Fahrenheit typed by mistake

    def test_bad_timestamp_rejected(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO vital_signs (patient_id, recorded_at, pulse_bpm)"
                            " VALUES (1, '20/11/2026 10:00', 70)")

    def test_allergy_category_and_severity_restricted(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO allergies (patient_id, category) VALUES (1,'Pollen')")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO allergies (patient_id, category, severity)"
                            " VALUES (1,'Drug Allergy','Extreme')")

    def test_allergen_defaults_to_not_specified(self):
        cur = self.db.execute("INSERT INTO allergies (patient_id, category)"
                              " VALUES (4,'Drug Allergy')")
        row = self.db.execute("SELECT allergen FROM allergies WHERE allergy_id=?",
                              (cur.lastrowid,)).fetchone()
        self.assertEqual(row[0], "Not specified")

    def test_auth_token_purpose_restricted(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.execute("INSERT INTO auth_tokens (doctor_id, token_hash, purpose, expires_at)"
                            " VALUES (1,'h','login','2030-01-01T00:00:00Z')")


class TestCrudOperations(DatabaseTestCase):
    def test_select_active_patients_excludes_archived(self):
        sql = ("SELECT patient_code FROM patients WHERE doctor_id=? AND is_archived=0"
               " ORDER BY last_name, first_name")
        # Ordered by last name: Dr Weber has Johnson (MR002) then Smith (MR001);
        # Dr Okafor has Brown (MR002) then Williams (MR001).
        self.assertEqual([r[0] for r in self.db.execute(sql, (1,))], ["MR002", "MR001"])
        self.assertEqual([r[0] for r in self.db.execute(sql, (2,))], ["MR002", "MR001"])
        # Dr Weber has 3 patients in total; the third is archived.
        total = self.db.execute("SELECT COUNT(*) FROM patients WHERE doctor_id=1").fetchone()[0]
        self.assertEqual(total, 3)

    def test_insert_patient_and_read_back(self):
        pid = self.new_patient(code="MR777", first_name="Nina", last_name="Test",
                               blood_group="A-").lastrowid
        row = self.db.execute("SELECT * FROM patients WHERE patient_id=?", (pid,)).fetchone()
        self.assertEqual((row["first_name"], row["doctor_id"], row["is_archived"]),
                         ("Nina", 1, 0))
        self.assertRegex(row["created_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

    def test_update_patient_scoped_to_owner(self):
        cur = self.db.execute(
            f"UPDATE patients SET phone=?, updated_at={NOW} WHERE patient_id=? AND doctor_id=?",
            ("0999999999", 1, 1))
        self.assertEqual(cur.rowcount, 1)
        phone = self.db.execute("SELECT phone FROM patients WHERE patient_id=1").fetchone()[0]
        self.assertEqual(phone, "0999999999")

    def test_age_can_be_derived_from_date_of_birth(self):
        row = self.db.execute(
            "SELECT CAST((julianday('2026-11-29') - julianday(date_of_birth)) / 365.25 AS INTEGER)"
            " FROM patients WHERE patient_id=1").fetchone()
        self.assertEqual(row[0], 45)            # born 1981-01-15

    def test_multiple_vital_sign_records_over_time(self):
        rows = self.db.execute("SELECT weight_kg FROM vital_signs WHERE patient_id=1"
                               " ORDER BY recorded_at").fetchall()
        self.assertEqual([r[0] for r in rows], [86.5, 85.2])


class TestSoftDelete(DatabaseTestCase):
    ARCHIVE = (f"UPDATE patients SET is_archived=1, archived_at={NOW}, updated_at={NOW}"
               " WHERE patient_id=? AND doctor_id=? AND is_archived=0")
    RESTORE = (f"UPDATE patients SET is_archived=0, archived_at=NULL, updated_at={NOW}"
               " WHERE patient_id=? AND doctor_id=? AND is_archived=1")

    def counts(self, pid):
        return {t: self.db.execute(f"SELECT COUNT(*) FROM {t} WHERE patient_id=?", (pid,)).fetchone()[0]
                for t in ("encounters", "medical_history", "medications",
                          "vital_signs", "lab_results", "immunizations", "allergies")}

    def test_archive_hides_patient_but_keeps_all_records(self):
        before = self.counts(1)
        self.assertEqual(self.db.execute(self.ARCHIVE, (1, 1)).rowcount, 1)
        active = [r[0] for r in self.db.execute(
            "SELECT patient_id FROM patients WHERE doctor_id=1 AND is_archived=0")]
        self.assertNotIn(1, active)
        self.assertEqual(self.counts(1), before)             # nothing was deleted
        row = self.db.execute("SELECT is_archived, archived_at FROM patients"
                              " WHERE patient_id=1").fetchone()
        self.assertEqual(row["is_archived"], 1)
        self.assertIsNotNone(row["archived_at"])

    def test_restore_returns_patient_to_active_list(self):
        self.db.execute(self.ARCHIVE, (1, 1))
        self.assertEqual(self.db.execute(self.RESTORE, (1, 1)).rowcount, 1)
        row = self.db.execute("SELECT is_archived, archived_at FROM patients"
                              " WHERE patient_id=1").fetchone()
        self.assertEqual((row["is_archived"], row["archived_at"]), (0, None))

    def test_already_archived_patient_in_sample_data_keeps_its_records(self):
        self.assertEqual(self.db.execute(
            "SELECT is_archived FROM patients WHERE patient_id=3").fetchone()[0], 1)
        counts = self.counts(3)
        self.assertGreater(counts["encounters"], 0)
        self.assertGreater(counts["medications"], 0)

    def test_archiving_twice_affects_no_rows(self):
        self.db.execute(self.ARCHIVE, (1, 1))
        self.assertEqual(self.db.execute(self.ARCHIVE, (1, 1)).rowcount, 0)


class TestOwnership(DatabaseTestCase):
    """Doctor A (id 1) must never reach Doctor B's (id 2) data."""

    OWNED_MED = ("SELECT m.medication_name FROM medications m"
                 " JOIN patients p ON p.patient_id = m.patient_id"
                 " WHERE m.medication_id=? AND p.doctor_id=?")

    def test_each_doctor_sees_only_own_patients(self):
        for doctor_id, expected in ((1, {1, 2, 3}), (2, {4, 5})):
            ids = {r[0] for r in self.db.execute(
                "SELECT patient_id FROM patients WHERE doctor_id=?", (doctor_id,))}
            self.assertEqual(ids, expected)

    def test_doctor_cannot_read_other_doctors_patient_by_id(self):
        sql = "SELECT * FROM patients WHERE patient_id=? AND doctor_id=?"
        self.assertIsNone(self.db.execute(sql, (4, 1)).fetchone())   # A asks for B's patient
        self.assertIsNone(self.db.execute(sql, (1, 2)).fetchone())   # B asks for A's patient
        self.assertIsNotNone(self.db.execute(sql, (4, 2)).fetchone())

    def test_doctor_cannot_update_or_archive_other_doctors_patient(self):
        upd = self.db.execute("UPDATE patients SET phone='hacked' WHERE patient_id=? AND doctor_id=?",
                              (4, 1))
        self.assertEqual(upd.rowcount, 0)
        arc = self.db.execute("UPDATE patients SET is_archived=1, archived_at='2026-11-29T00:00:00Z'"
                              " WHERE patient_id=? AND doctor_id=? AND is_archived=0", (1, 2))
        self.assertEqual(arc.rowcount, 0)
        self.assertEqual(self.db.execute("SELECT is_archived FROM patients WHERE patient_id=1")
                         .fetchone()[0], 0)

    def test_ownership_join_protects_related_records(self):
        # Ramipril (patient 5, Dr Okafor) and Metformin (patient 1, Dr Weber).
        okafor_med = self.db.execute(
            "SELECT medication_id FROM medications WHERE medication_name='Ramipril'").fetchone()[0]
        weber_med = self.db.execute(
            "SELECT medication_id FROM medications WHERE medication_name='Metformin'").fetchone()[0]
        self.assertIsNone(self.db.execute(self.OWNED_MED, (okafor_med, 1)).fetchone())
        self.assertIsNone(self.db.execute(self.OWNED_MED, (weber_med, 2)).fetchone())
        self.assertEqual(self.db.execute(self.OWNED_MED, (okafor_med, 2)).fetchone()[0], "Ramipril")
        self.assertEqual(self.db.execute(self.OWNED_MED, (weber_med, 1)).fetchone()[0], "Metformin")


if __name__ == "__main__":
    unittest.main()