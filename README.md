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
# Who did what (evidence from the Git history)

This file is generated from the commit history of the `main` branch (state of 9 December 2026). Every statement can be checked on GitHub: open the commit hash, or run `git log --author=<name> --name-status`.

Commit counts do **not** measure effort. One commit can hold 31 files, and some commits only delete and re-upload files.

## Names: GitHub account = name in the commits = person

| Person | GitHub account | Name shown in commits |
|---|---|---|
| Francis | Francis455 | Francis455 |
| Rita | owusurita529-sys | owusurita529-sys |
| Jubair | jubair211 | Jubair Hossen Raju, jubair211 |
| Jesse | jessessozi-stack | SSOZI JESSE |
| Josephine | NamazziJosephine | Josephine Namazzi |
| Ruben | Ruben311jpg | Rupepe |
| Senam | SDayie | SDayie |

## Commits on `main`

| Person | Commits |
|---|---|
| Francis | 18 |
| Ruben | 11 |
| Senam | 9 |
| Josephine | 5 |
| Jubair | 5 (4 + 1) |
| Jesse | 5 |
| Rita | 1 |
| **Total** | **54** |

## Roles and evidence

### 1. Francis Ntim (Francis455): Project Manager, System Architect and Integrator
- `d9f1d4f`: project structure, architecture diagram and README.
- `2619a1d`: integration of frontend, authentication, database and patient CRUD into one Flask app (31 files, including `auth.py`, `main.py`, `security.py`, `mailer.py` and 13 templates).
- Merges: `8c2c8b9` (Jesse's database branch), `b89ff4b` (Ruben's Pull Request #2), `4055ad0` (Pull Request #3), `d7738fd` (Pull Request #5), and the merge of Pull Request #7 (Jesse's commit `8b0aa3d`, now the tip of `main`, `26fd94a`).
- Extensions: `clinical.py` (medication and vital-signs forms), email update, offline libraries, test files, README and architecture diagram updates.
- `458177c` (Pull Request #5): integrated the SUS evaluation section into `backend/templates/index.html` and added `backend/static/css/sus_evaluation_home.css`. The external reference link was replaced by plain text so the offline test passes. Senam is listed as co-author.

### 2. Rita Aniwaa Owusu (owusurita529-sys): Frontend / UI Developer
- `b9994f9`: all frontend pages (index, login, register, dashboard, patients, add/edit/view patient), CSS, JavaScript and images (11 files). These became the templates and static files of the integrated app.

### 3. Jubair Hossen Raju (jubair211): Authentication Developer
- `baf8ebe` and Pull Request #1: the `auth/` module (registration, email, login).
- README updates for the authentication module, role and architecture wording.

### 4. Jesse Ssozi (jessessozi-stack): Database Developer
- `b9387a4` (initial commit of the repository), SQLite schema, sample data, `backend/db.py`, database tests.
- `8b0aa3d` (merged by Pull Request #7): rewritten data dictionary, ERD (`ERD.md`, `erd.pdf`, `erd.png`, `erd.svg`), `generate_erd.py` and `tests/test_data_dictionary.py`.

### 5. Josephine Namazzi (NamazziJosephine): EHR / CRUD Developer
- Five commits "Role 5 Stage 2 to Stage 6": patient ownership check, patient list and record page, registration with server-side validation, edit with allergy and history sync, archiving instead of deleting.
- Files: `backend/patients.py`, `backend/patient_validation.py`, `tests/test_patient_crud.py`.
- Her branch was added by fast-forward, so no merge commit shows a name. Her five commits are on `main`.

### 6. Rubén Peña (Ruben311jpg): Medical Data & Forms Developer
- Pull Request #2: "Add patient photo upload and display", "Update branch with latest main", "Fix saving vital signs", "Add medication and vital signs forms".
- Earlier commits (2 December) with medication and vital-signs code. `backend/clinical.py` contains work of Ruben and Francis, and the file history credits both.

### 7. Senam Dayie (SDayie): Testing, SUS & Documentation
- `aa20247` (8 December): `Testing_and_SUS_evaluation/` with `SUS_Evaluation_Responses.xlsx`, 38 figure images, `index.html`, `sus-evaluation.html` and `styles.css`. The folder was re-uploaded in `9009f44` (9 December).
- `d6b7e5e` (merged as Pull Request #3): HTML and CSS of the SUS evaluation section for the home page. It is integrated in the Flask app by Pull Request #5.
- `7e65cc9` (merged as Pull Request #6): updated the role description in the README.
- Her 9 commits include 3 deletions (`7f6d943`, `79a2fc4`, `90253a6`) of her own folders before re-uploads.
- Not visible on GitHub: test cases and results, report text, presentation material.

## Integration summary
Frontend (Rita), authentication (Jubair), database (Jesse) and patient CRUD (Josephine) were developed separately and integrated into one Flask application by Francis (`2619a1d`). Ruben's clinical forms came in through Pull Request #2, and Senam's SUS section through Pull Requests #3 and #5.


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
