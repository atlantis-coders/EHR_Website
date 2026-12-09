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
Team and roles
Every contribution below can be checked on GitHub: click a commit link, or see
docs/CONTRIBUTIONS.md for the complete list.
#	Member	Role	What this person did	Where to find it
1	Francis Ntim	Project Manager, System Architect & Integrator	Planned and coordinated the project, proposed the technology stack, drew the architecture diagram, and wrote the project structure, README and Git workflow. Integrated the separate modules of the team into one running Flask application: converted the frontend pages into templates with a shared layout, adapted the authentication prototype to the shared database, and added the security helpers (CSRF protection, password rules), the email module and extra pages. Reviewed and merged the branches of Jesse and Rubén, added the medication and vital-signs forms, the offline libraries and the integration tests. The integration code was developed with AI assistance, as permitted by Prof. Ge.	Commits `d9f1d4f` (set-up), `2619a1d` (integration, 31 files), `8c2c8b9` and `b89ff4b` (merges), `bf3d57c`, `25cab14`, `9275d94`; `app.py`, `backend/__init__.py`, `auth.py`, `main.py`, `security.py`, `mailer.py`, `clinical.py`, `docs/architecture-diagram.png`, `tools/`, `tests/test_app_flow.py`
2	Rita Aniwaa Owusu	Frontend / UI Developer	Designed and built the pages in HTML, CSS and Bootstrap: home, login, registration, dashboard, patient list, add / edit / view patient, with the stylesheet, JavaScript and images. Her design is the basis of the templates of the integrated application.	Commit `b9994f9`; `index.html`, `login.html`, `register.html`, `dashboard.html`, `patients.html`, `add-patient.html`, `edit-patient.html`, `view-patient.html`, `css/`, `js/`, `images/` (repository root); reused in `backend/templates/` and `backend/static/`
3	Jubair Hossen Raju	Authentication Developer	Wrote the authentication module: registration with strong password suggestion, email confirmation, login with username and password check, logout, forgot password with email. Documented the module and updated the README wording for the roles.	Commit `baf8ebe` and Pull Request #1; `auth/app.py`, `auth/templates/`, `auth/README.md` (`f7d33d2`); README commits `6ec566f`, `d7c4b9c`. Integrated version: `backend/auth.py`
4	Jesse Ssozi	Database Developer	Created the repository. Designed the SQLite database (10 tables with relationships and rules) and wrote the sample data, the set-up script, the Flask database connection layer, the data dictionary and ERD, and the automatic database tests.	Commits `b9387a4`, `170734f`, `34bc40a`, `b8ea8b6`, `8b0aa3d`; `database/` (`schema.sql`, `sample_data.sql`, `init_db.py`, `data_dictionary.md`, `ERD.md`, `erd.png`), `backend/db.py`, `tests/test_database.py`, `tests/test_flask_db.py`, `tests/test_data_dictionary.py`
5	Josephine Namazzi	EHR / CRUD Developer	Built the patient create, read, update and delete (archive) functions, the rule that each doctor sees only their own patients, server-side form validation and allergy / history synchronisation. Wrote her own automatic tests (about 580 lines).	Commits `66d5026`, `328c101`, `6e9deef`, `b4fea91`, `90e4d0b` ("Role 5 Stage 2" to "Stage 6"); `backend/patients.py`, `backend/patient_validation.py`, `tests/test_patient_crud.py`
6	Rubén Peña	Medical Data & Forms Developer	Built patient photo upload and display, the handling of medication and vital-signs records, and fixed the saving of vital signs.	Commits `fa9dff4` (photo upload and display), `0b047eb`, `2bd8c3c`, `9dfe5c8`, `cddb9b7`; Pull Request #2; `backend/photos.py`, `backend/patients.py`
7	Senam Dayie	Testing, SUS & Documentation	Tested the application and documented it with screenshots, designed and ran the SUS usability survey and calculated the score, wrote the SUS evaluation section (HTML and CSS) for the homepage, prepared the report material and presents the live demo.	Pull Request #3 (commit `d6b7e5e`): `SUS_Evaluation_Homepage/index.html`, `sus_evaluation_home.css`; SUS questionnaire, score calculation and test screenshots in `docs/` (being added)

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
