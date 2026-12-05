"""Tests for backend/mailer.py (no real email is ever sent: smtplib is replaced).

Run:  python -m unittest tests.test_mailer -v
"""

import io
import smtplib
import unittest
from contextlib import redirect_stdout
from unittest import mock

from backend import create_app


def run_send(config, smtp_ssl=None, smtp=None):
    """Call send_email inside an app context; return (result, printed_text, mocks)."""
    from backend import mailer
    app = create_app({"TESTING": True, "DATABASE": ":memory:", **config})
    out = io.StringIO()
    with mock.patch.object(mailer.smtplib, "SMTP_SSL", smtp_ssl or mock.MagicMock()) as ssl_m, \
         mock.patch.object(mailer.smtplib, "SMTP", smtp or mock.MagicMock()) as plain_m, \
         app.app_context(), redirect_stdout(out):
        result = mailer.send_email("to@example.com", "Subject", "Link: http://127.0.0.1:5000/confirm/abc")
    return result, out.getvalue(), ssl_m, plain_m


GMAIL = {"MAIL_USER": "sender@gmail.com", "MAIL_PASS": "pw", "MAIL_HOST": "smtp.gmail.com"}


class MailerTest(unittest.TestCase):
    def test_without_mail_user_the_email_is_printed(self):
        result, printed, ssl_m, plain_m = run_send({"MAIL_USER": None})
        self.assertTrue(result)
        self.assertIn("http://127.0.0.1:5000/confirm/abc", printed)
        ssl_m.assert_not_called()
        plain_m.assert_not_called()

    def test_port_465_uses_ssl_with_timeout(self):
        result, printed, ssl_m, plain_m = run_send({**GMAIL, "MAIL_PORT": 465})
        self.assertTrue(result)
        ssl_m.assert_called_once_with("smtp.gmail.com", 465, timeout=15)
        plain_m.assert_not_called()
        server = ssl_m.return_value.__enter__.return_value
        server.login.assert_called_once_with("sender@gmail.com", "pw")
        server.send_message.assert_called_once()
        self.assertEqual(printed, "")                # nothing printed when it worked

    def test_port_587_uses_starttls(self):
        result, printed, ssl_m, plain_m = run_send({**GMAIL, "MAIL_PORT": 587})
        self.assertTrue(result)
        plain_m.assert_called_once_with("smtp.gmail.com", 587, timeout=15)
        ssl_m.assert_not_called()
        server = plain_m.return_value.__enter__.return_value
        server.starttls.assert_called_once()
        server.login.assert_called_once()

    def test_failure_returns_false_and_prints_the_link(self):
        broken = mock.MagicMock(side_effect=smtplib.SMTPServerDisconnected("Connection unexpectedly closed"))
        result, printed, _, _ = run_send({**GMAIL, "MAIL_PORT": 465}, smtp_ssl=broken)
        self.assertFalse(result)
        self.assertIn("NOT SENT", printed)
        self.assertIn("http://127.0.0.1:5000/confirm/abc", printed)

    def test_wrong_password_is_reported_without_leaking_it(self):
        server = mock.MagicMock()
        server.__enter__.return_value.login.side_effect = smtplib.SMTPAuthenticationError(535, b"bad")
        result, printed, _, _ = run_send({**GMAIL, "MAIL_PASS": "SECRETVALUE", "MAIL_PORT": 465},
                                         smtp_ssl=mock.MagicMock(return_value=server))
        self.assertFalse(result)
        self.assertNotIn("SECRETVALUE", printed)


if __name__ == "__main__":
    unittest.main()
