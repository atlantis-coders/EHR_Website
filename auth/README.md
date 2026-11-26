# Authentication module (Role 3)

Run:
    pip install flask
    python app.py          -> http://127.0.0.1:5000

Email: set MAIL_USER and MAIL_PASS (Gmail app password) before running.
Without them, confirmation/reset links are printed in the terminal.

For the CRUD developer:
    from app import login_required      (or copy the decorator)
    @login_required above each patient route
    current doctor id = session["doctor_id"]
