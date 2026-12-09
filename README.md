# EHR_Website

Our group is designing a functional EHR Website

## Overview

A web-based **Electronic Health Record (EHR)** application built **from scratch** by our team, designed from the point of view of a **doctor**.
Course: Essentials of Health Informatics – TH Deggendorf (Prof. Dr. Mouzhi Ge)

## Project goal
Doctors can register, log in, and **create, read, update and delete (CRUD)** the EHR records of **their own patients**.

## Main features
- Static pages: Home / EHR information, About us, Login, Doctor registration
- Doctor registration with email confirmation, login, strong password suggestion, forgot password
- Patient EHR CRUD (each doctor sees only their own patients)
- EHR form with: 3+ text inputs, checkbox, radio buttons, date field with datepicker, textarea, image upload and display
- Medication and vital signs records on the patient page
- Works without internet (Bootstrap and Flatpickr are stored in the project)
- SUS (System Usability Scale) evaluation

## Technology
| Layer | Technology |
|---|---|
| Frontend | HTML5, CSS3, Bootstrap 5, a little JavaScript, Flatpickr (datepicker) |
| Backend | Python + Flask (Jinja2 templates) |
| Database | SQLite |
| Security | Werkzeug password hashing, CSRF tokens, parameterised SQL queries |
| Email | Python smtplib (Gmail SMTP) |

## System architecture
![Architecture](docs/architecture-diagram.png)

## Team and roles
| # | Role | Responsibilities | Member |
|---|---|---|---|
| 1 | Project Manager & System Architecture | Planning, task division, technology decisions, architecture diagram, integration | Francis Ntim |
| 2 | Frontend / UI Developer | HTML, CSS, Bootstrap pages, navigation, dashboard | Rita Aniwaa Owusu |
| 3 | Authentication Developer | Registration, strong password suggestion, registration with email confirmation, login with username & password check, logout, forget password with email | Jubair Hossen Raju |
| 4 | Database Developer | Database design, tables, relationships, queries, connection to the app | Jesse Ssozi |
| 5 | EHR / CRUD Developer | Create, read, update, delete patient records; doctor sees only own patients | Josephine Namazzi |
| 6 | Medical Data & Forms Developer | Clinical sections, form inputs, datepicker, image upload/display, validation | Ruben Pena Perez |
| 7 | Testing, SUS & Documentation | EHR testing, SUS survey and score evaluation, screenshot documentation, report preparation, and HTML/CSS development for the documentation website and EHR homepage and presentation support | Senam Dayie |

## Folder structure
```
EHR_Website/
├── app.py                    # starts the application (python app.py)
├── requirements.txt          # Python packages (Flask)
├── backend/                  # Flask application
│   ├── __init__.py           # application factory, security headers, error pages
│   ├── config.py             # settings (database path, email, uploads)
│   ├── db.py                 # database connection and transactions (Database developer)
│   ├── auth.py               # registration, strong password suggestion, registration with email confirmation,
│   │                         #   login with username & password check, logout, forgot password with email
│   ├── patients.py           # patient EHR create / read / update / delete (archive) + photo upload and display
│   ├── patient_validation.py # server-side checking of the patient form (EHR/CRUD developer)
│   ├── clinical.py           # add medications and vital signs to a patient
│   ├── main.py               # home, EHR information, about, dashboard
│   ├── security.py           # CSRF protection, password rules, login guard
│   ├── mailer.py             # sends emails (or prints them in the terminal)
│   ├── templates/            # HTML pages (Jinja2), based on the Frontend developer's design
│   └── static/               # css, js, images, vendor (Bootstrap and Flatpickr, stored locally)
├── database/                 # schema.sql, sample_data.sql, init_db.py, data_dictionary.md
├── tests/                    # automatic tests (database + whole application)
├── tools/                    # make_offline.py (switches the pages to the local libraries)
├── instance/                 # the SQLite database and uploaded photos (never committed)
└── docs/                     # architecture diagram, report, presentation
```

## How to run the project
Open a terminal in the project folder, then:
```bash
# 1. Create and activate a virtual environment (first time only)
python -m venv venv
venv\Scripts\activate          # Windows   (Mac/Linux: source venv/bin/activate)

# 2. Install the packages (first time only)
pip install -r requirements.txt

# 3. Create the database with fictional sample data (first time only)
python database/init_db.py --sample

# 4. Start the application
python app.py
```
Then open http://127.0.0.1:5000 in your browser.

**Demo doctors** (already confirmed, fictional data):

| Username | Password |
|---|---|
| `dr_weber` | `WeberDemo#2026!` |
| `dr_okafor` | `OkaforDemo#2026!` |

**Emails:** by default the confirmation and password-reset emails are printed in the terminal window where the server runs (copy the link into the browser). To send real emails, set the environment variables `MAIL_USER` (Gmail address) and `MAIL_PASS` (a Gmail app password) before starting the server, for example `set MAIL_USER=...` and `set MAIL_PASS=...` in the same terminal window. If port 465 is blocked on your network, also set `MAIL_PORT=587`. If sending fails, the email text with the link is printed in the terminal, so a doctor can still be confirmed. Never put the app password in a file or on GitHub.

**Reset the database** to its starting state: `python database/init_db.py --sample --reset`

**Run the tests** (the last line should say OK): `python -m unittest discover -s tests -t .`

## Team rules (Git workflow)
1. Never work directly on `main`.
2. Create your own branch: `git checkout -b role-name/feature` (example: `auth/login-page`).
3. Commit small and often, with a clear message, under your own name.
4. When your feature works, open a **Pull Request**; the Project Manager merges it.
5. Pull the latest `main` before you start new work: `git pull origin main`.

## Important dates
- **07.12.2026** – Live presentation and demo (10 min + 5 min Q&A)
- **18.12.2026, 23:59** – Final submission (report max. 20 pages, code, demo)
