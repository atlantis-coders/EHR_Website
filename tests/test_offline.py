"""The website must work without internet (for example during the live demo).

File:   tests/test_offline.py

Checks that no page asks the browser to load a script, stylesheet or image from
another web address, and that the local copies of Bootstrap and Flatpickr are served.

Run:  python -m unittest tests.test_offline -v
"""

import re
import unittest

import tests.test_app_flow as flow

EXTERNAL = re.compile(r"""(?:src|href)\s*=\s*["']\s*(?:https?:)?//""", re.I)


class OfflineTest(unittest.TestCase):
    setUp = flow.AppFlowTest.setUp
    sql = flow.AppFlowTest.sql
    token = flow.AppFlowTest.token
    post = flow.AppFlowTest.post
    login = flow.AppFlowTest.login
    patient_of = flow.AppFlowTest.patient_of

    def assert_no_external(self, url):
        html = self.client.get(url).get_data(as_text=True)
        self.assertIsNone(EXTERNAL.search(html), f"{url} loads something from the internet")

    def test_public_pages_use_only_local_files(self):
        for url in ("/", "/ehr-info", "/about", "/login", "/register", "/forgot"):
            self.assert_no_external(url)

    def test_logged_in_pages_use_only_local_files(self):
        self.login()
        pid = self.patient_of("dr_weber")["patient_id"]
        for url in ("/dashboard", "/patients/", "/patients/add", f"/patients/{pid}",
                    f"/patients/{pid}/edit"):
            self.assert_no_external(url)

    def test_local_libraries_are_served(self):
        for path, marker in (("bootstrap/bootstrap.min.css", b"Bootstrap"),
                             ("bootstrap/bootstrap.bundle.min.js", b"Bootstrap"),
                             ("flatpickr/flatpickr.min.css", b"flatpickr"),
                             ("flatpickr/flatpickr.min.js", b"flatpickr")):
            r = self.client.get(f"/static/vendor/{path}")
            self.assertEqual(r.status_code, 200, path)
            self.assertIn(marker, r.data[:2000] + r.data[-2000:], path)


if __name__ == "__main__":
    unittest.main()
