"""Send email (Gmail SMTP). Without MAIL_USER the email is printed in the terminal.

File:   backend/mailer.py
"""

import smtplib
from email.message import EmailMessage

from flask import current_app


def send_email(to, subject, body):
    """Return True if the email was sent (or printed in development mode)."""
    cfg = current_app.config
    if not cfg.get("MAIL_USER"):
        print(f"\n--- EMAIL to {to} ---\n{subject}\n\n{body}\n--------------------\n", flush=True)
        return True
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = cfg["MAIL_USER"], to, subject
    msg.set_content(body)
    try:
        with smtplib.SMTP_SSL(cfg["MAIL_HOST"], cfg["MAIL_PORT"]) as smtp:
            smtp.login(cfg["MAIL_USER"], cfg["MAIL_PASS"])
            smtp.send_message(msg)
        return True
    except Exception:                       # network, wrong password, ...
        current_app.logger.exception("Could not send email to %s", to)
        return False
