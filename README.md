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
- SUS (System Usability Scale) evaluation

## Technology
| Layer | Technology |
|---|---|
| Frontend | HTML5, CSS3, Bootstrap 5, a little JavaScript, Flatpickr (datepicker) |
| Backend | Python + Flask (Jinja2 templates) |
| Database | SQLite |
| Security | Werkzeug password hashing |
| Email | Flask-Mail |

## System architecture
![Architecture](docs/architecture-diagram.png)

## Team and roles
| # | Role | Responsibilities | Member |
|---|---|---|---|
| 1 | Project Manager & System Architecture | Planning, task division, technology decisions, architecture diagram, integration | Francis |
| 2 | Frontend / UI Developer | HTML, CSS, Bootstrap pages, navigation, dashboard | Rita |
| 3 | Authentication Developer | Registration, login, password checks, email confirmation, forgot password, logout, access protection | Jubair |
| 4 | Database Developer | Database design, tables, relationships, queries, connection to the app | Jesse |
| 5 | EHR / CRUD Developer | Create, read, update, delete patient records; doctor sees only own patients | Josephine |
| 6 | Medical Data & Forms Developer | Clinical sections, form inputs, datepicker, image upload/display, validation | Ruben |
| 7 | Testing, SUS & Documentation | Testing, SUS survey and score, screenshots, report and presentation support | Senam |

## Folder structure
```
ehr-project/
├── app.py              # Flask application (starting point)
├── requirements.txt    # Python packages
├── templates/          # HTML pages (Jinja2)
├── static/
│   ├── css/            # Stylesheets
│   ├── js/             # JavaScript files
│   └── uploads/        # Uploaded medical images
├── instance/           # SQLite database file (not committed)
└── docs/               # Architecture diagram, report, presentation
```

> **Note (planned):** The first HTML pages (`index`, `login`, `register`, `dashboard`, `patients`, `add-patient`, `edit-patient`, `view-patient`) are currently in the repository root together with the `auth`, `css`, `js` and `images` folders. They will be connected to the Flask backend step by step (pages into `templates/`, CSS/JS/images into `static/`).

## How to run the project
```bash
# 1. Clone the repository
git clone <repository-url>
cd ehr-project

# 2. Create a virtual environment
python -m venv venv
# Windows:  venv\Scripts\activate
# Mac/Linux: source venv/bin/activate

# 3. Install packages
pip install -r requirements.txt

# 4. Start the app
python app.py
```
Then open http://127.0.0.1:5000 in your browser.

## Team rules (Git workflow)
1. Never work directly on `main`.
2. Create your own branch: `git checkout -b role-name/feature` (example: `auth/login-page`).
3. Commit small and often, with a clear message, under your own name.
4. When your feature works, open a **Pull Request**; the Project Manager merges it.
5. Pull the latest `main` before you start new work: `git pull origin main`.

## Important dates
- **07.12.2026** – Live presentation and demo (10 min + 5 min Q&A)
- **18.12.2026, 23:59** – Final submission (report max. 20 pages, code, demo)
