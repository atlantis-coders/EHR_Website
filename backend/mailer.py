"""Send email (Gmail SMTP). Without MAIL_USER the email is printed in the terminal.

File:   backend/mailer.py

Settings (environment variables, see config.py):
    MAIL_USER, MAIL_PASS   Gmail address and Gmail *app password*
    MAIL_HOST              default smtp.gmail.com
    MAIL_PORT              465 (SSL, default) or 587 (STARTTLS, try this if 465 is blocked)

If sending fails for any reason, the email text is printed in the terminal instead,
so a doctor can still be confirmed during a demo (copy the link from the terminal).
"""

import smtplib
from email.message import EmailMessage

from flask import current_app

TIMEOUT_SECONDS = 15        # give up quickly instead of making the user wait


def _print_email(to, subject, body, note=""):
    print(f"\n--- EMAIL to {to} {note}---\n{subject}\n\n{body}\n--------------------\n", flush=True)


def send_email(to, subject, body):
    """Return True if the email was sent (or printed in development mode)."""
    cfg = current_app.config
    if not cfg.get("MAIL_USER"):
        _print_email(to, subject, body)
        return True

    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = cfg["MAIL_USER"], to, subject
    msg.set_content(body)

    host, port = cfg["MAIL_HOST"], int(cfg["MAIL_PORT"])
    try:
        if port == 465:
            smtp = smtplib.SMTP_SSL(host, port, timeout=TIMEOUT_SECONDS)
        else:
            smtp = smtplib.SMTP(host, port, timeout=TIMEOUT_SECONDS)
        with smtp as server:
            if port != 465:
                server.ehlo()
                server.starttls()
                server.ehlo()
            server.login(cfg["MAIL_USER"], cfg["MAIL_PASS"])
            server.send_message(msg)
        return True
    except smtplib.SMTPAuthenticationError:
        reason = "Gmail refused the login (check MAIL_USER and the app password)"
    except Exception as exc:                # network, VPN, firewall, timeout, ...
        reason = f"{type(exc).__name__}: {exc}"

    current_app.logger.error("Could not send email to %s - %s (host %s, port %s)", to, reason, host, port)
    _print_email(to, subject, body, note="(NOT SENT - copy the link from here) ")
    return False
