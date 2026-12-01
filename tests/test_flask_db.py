"""Tests for the Flask <-> SQLite integration layer (Phase 5).

File:   tests/test_flask_db.py

Run from the project root (the folder containing index.html):

    python -m unittest tests.test_flask_db -v

Every test builds a temporary database file from database/schema.sql and
database/sample_data.sql in a temporary folder, so the real instance/ehr.db is
never touched.
"""

import os
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path

from backend import create_app
from backend.config import Config
from backend.db import describe_integrity_error, get_db, transaction

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = (ROOT / "database" / "schema.sql").read_text(encoding="utf-8")
SAMPLE = (ROOT / "database" / "sample_data.sql").read_text(encoding="utf-8")


def register_patient_with_records(doctor_id, code, allergy_category):
    """Example of a multi-table operation: the add-patient form saves a patient
    together with an allergy, an initial history entry and a first encounter.
    All four rows are saved together or not at all."""
    with transaction() as db:
        cur = db.execute(
            "INSERT INTO patients (doctor_id, patient_code, first_name, last_name,"
            " date_of_birth, gender, phone) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (doctor_id, code, "Nina", "Example", "1990-05-05", "Female", "0100"))
        patient_id = cur.lastrowid
        db.execute("INSERT INTO allergies (patient_id, category) VALUES (?, ?)",
                   (patient_id, allergy_category))
        db.execute("INSERT INTO medical_history (patient_id, condition_name, description)"
                   " VALUES (?, 'Medical history at registration', 'Typed in the form')",
                   (patient_id,))
        db.execute("INSERT INTO encounters (patient_id, exam_date) VALUES (?, '2026-11-29')",
                   (patient_id,))
    return patient_id


class FlaskDbTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.db_path = os.path.join(self.tmp, "test_ehr.db")
        conn = sqlite3.connect(self.db_path)
        conn.executescript(SCHEMA)
        conn.executescript(SAMPLE)
        conn.close()
        self.app = create_app({"DATABASE": self.db_path, "TESTING": True})

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def count(self, table):
        return get_db().execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


class TestConnection(FlaskDbTestCase):
    def test_health_endpoint_reports_connected_database(self):
        response = self.app.test_client().get("/api/health")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["database"], "connected")
        self.assertTrue(data["foreign_keys"])
        self.assertEqual(data["tables"], 10)

    def test_foreign_keys_are_on_for_every_connection(self):
        with self.app.app_context():
            self.assertEqual(get_db().execute("PRAGMA foreign_keys").fetchone()[0], 1)

    def test_same_connection_reused_within_one_request(self):
        with self.app.app_context():
            self.assertIs(get_db(), get_db())

    def test_connection_is_closed_when_request_ends(self):
        with self.app.app_context():
            conn = get_db()
        with self.assertRaises(sqlite3.ProgrammingError):
            conn.execute("SELECT 1")

    def test_a_new_request_gets_a_new_connection(self):
        with self.app.app_context():
            first = get_db()
        with self.app.app_context():
            self.assertIsNot(get_db(), first)

    def test_rows_support_access_by_column_name(self):
        with self.app.app_context():
            row = get_db().execute(
                "SELECT first_name, last_name FROM patients WHERE patient_id = 1").fetchone()
            self.assertEqual((row["first_name"], row["last_name"]), ("John", "Smith"))

    def test_missing_database_file_gives_clear_error_and_is_not_created(self):
        missing = os.path.join(self.tmp, "does_not_exist.db")
        app = create_app({"DATABASE": missing, "TESTING": True})
        with app.app_context():
            with self.assertRaises(RuntimeError) as ctx:
                get_db()
        self.assertIn("init_db.py", str(ctx.exception))
        self.assertFalse(os.path.exists(missing))      # no silent empty database

    def test_missing_database_returns_500_not_a_crash(self):
        app = create_app({"DATABASE": os.path.join(self.tmp, "nope.db"), "TESTING": False})
        self.assertEqual(app.test_client().get("/api/health").status_code, 500)

    def test_static_folder_is_not_exposed(self):
        self.assertEqual(self.app.test_client().get("/static/anything").status_code, 404)

    @unittest.skipIf(os.environ.get("EHR_DATABASE"), "EHR_DATABASE is set on this machine")
    def test_default_database_location_is_instance_folder(self):
        self.assertEqual(Path(Config.DATABASE), ROOT / "instance" / "ehr.db")


class TestParameterisedQueries(FlaskDbTestCase):
    def test_placeholder_blocks_sql_injection_but_concatenation_does_not(self):
        attack = "NOPE' OR '1'='1"
        with self.app.app_context():
            db = get_db()
            # DANGEROUS pattern, shown only to prove the point: the attacker's text
            # becomes part of the SQL and the condition is always true.
            unsafe = db.execute(
                "SELECT * FROM patients WHERE patient_code = '" + attack + "'").fetchall()
            self.assertEqual(len(unsafe), 5)           # every patient leaked
            # SAFE pattern used everywhere in this project: the value is bound
            # separately and is treated purely as data.
            safe = db.execute(
                "SELECT * FROM patients WHERE patient_code = ?", (attack,)).fetchall()
            self.assertEqual(safe, [])


class TestTransactions(FlaskDbTestCase):
    def test_successful_transaction_saves_every_table(self):
        with self.app.app_context():
            before = {t: self.count(t) for t in
                      ("patients", "allergies", "medical_history", "encounters")}
            patient_id = register_patient_with_records(1, "MR100", "Drug Allergy")
            after = {t: self.count(t) for t in before}
            for table in before:
                self.assertEqual(after[table], before[table] + 1, table)
            self.assertFalse(get_db().in_transaction)
        # Open a fresh connection to prove the data was really committed to disk.
        check = sqlite3.connect(self.db_path)
        self.assertEqual(check.execute(
            "SELECT patient_code FROM patients WHERE patient_id = ?", (patient_id,)
        ).fetchone()[0], "MR100")
        check.close()

    def test_failure_part_way_rolls_back_everything(self):
        with self.app.app_context():
            before = {t: self.count(t) for t in
                      ("patients", "allergies", "medical_history", "encounters")}
            # The allergy category is invalid, so the 2nd INSERT fails after the
            # patient row has already been inserted.
            with self.assertRaises(sqlite3.IntegrityError):
                register_patient_with_records(1, "MR101", "Pollen")
            after = {t: self.count(t) for t in before}
            self.assertEqual(after, before)             # no half-saved patient
            self.assertFalse(get_db().in_transaction)   # connection is usable again
            self.assertIsNone(get_db().execute(
                "SELECT 1 FROM patients WHERE patient_code = 'MR101'").fetchone())

    def test_connection_still_works_after_a_rolled_back_transaction(self):
        with self.app.app_context():
            with self.assertRaises(sqlite3.IntegrityError):
                register_patient_with_records(1, "MR102", "Pollen")
            register_patient_with_records(1, "MR102", "Food Allergy")   # same code now succeeds
            self.assertEqual(get_db().execute(
                "SELECT COUNT(*) FROM patients WHERE patient_code = 'MR102'").fetchone()[0], 1)

    def test_nested_transactions_are_refused(self):
        with self.app.app_context():
            with transaction():
                with self.assertRaises(RuntimeError):
                    with transaction():
                        pass

    def test_uncommitted_work_is_discarded_when_request_ends(self):
        with self.app.app_context():
            db = get_db()
            db.execute("UPDATE patients SET phone = 'CHANGED' WHERE patient_id = 1")
            # no commit: the request "ends" when the context exits
        check = sqlite3.connect(self.db_path)
        self.assertNotEqual(check.execute(
            "SELECT phone FROM patients WHERE patient_id = 1").fetchone()[0], "CHANGED")
        check.close()


class TestErrorTranslation(FlaskDbTestCase):
    def failure(self, sql, params=()):
        with self.app.app_context():
            try:
                with transaction() as db:
                    db.execute(sql, params)
            except sqlite3.IntegrityError as exc:
                return describe_integrity_error(exc)
        self.fail("expected an IntegrityError")

    def test_duplicate_patient_code_is_identified_as_unique(self):
        kind, details = self.failure(
            "INSERT INTO patients (doctor_id, patient_code, first_name, last_name,"
            " date_of_birth, gender, phone) VALUES (1,'MR001','A','B','1990-01-01','Other','1')")
        self.assertEqual(kind, "unique")
        self.assertEqual(details, ["patients.doctor_id", "patients.patient_code"])

    def test_missing_required_value_is_identified_as_not_null(self):
        kind, details = self.failure(
            "INSERT INTO patients (doctor_id, patient_code, last_name, date_of_birth,"
            " gender, phone) VALUES (1,'MR200','B','1990-01-01','Other','1')")
        self.assertEqual((kind, details), ("not_null", ["patients.first_name"]))

    def test_invalid_value_is_identified_as_check_and_message_is_not_split(self):
        kind, details = self.failure(
            "INSERT INTO patients (doctor_id, patient_code, first_name, last_name,"
            " date_of_birth, gender, phone) VALUES (1,'MR201','A','B','1990-01-01','Robot','1')")
        self.assertEqual(kind, "check")
        self.assertEqual(len(details), 1)

    def test_missing_parent_row_is_identified_as_foreign_key(self):
        kind, _ = self.failure(
            "INSERT INTO medications (patient_id, medication_name) VALUES (999, 'X')")
        self.assertEqual(kind, "foreign_key")


if __name__ == "__main__":
    unittest.main()