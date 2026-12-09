# Who did what – evidence from the Git history

This file lists what each team member contributed. Every statement can be checked on GitHub:
`https://github.com/atlantis-coders/EHR_Website/commit/<commit id>` shows the commit, its author and
the changed files. The overview below was made from `git log --name-status` on 6 December 2026
(41 commits). A commit count is **not** a measure of effort: one commit can contain many files.

## Names in the history

| Person | GitHub account | Name shown in commits |
|---|---|---|
| Francis Ntim | Francis455 | Francis455 |
| Rita Aniwaa Owusu | owusurita529-sys | owusurita529-sys |
| Jubair Hossen Raju | jubair211 | Jubair Hossen Raju, jubair211 |
| Jesse Ssozi | jessessozi-stack | SSOZI JESSE |
| Josephine Namazzi | NamazziJosephine | Josephine Namazzi |
| Rubén Peña | Ruben311jpg | Rupepe |
| Senam Dayie | SDayie | SDayie |

## Roles and contributions

| # | Member | Role | Contribution visible in the repository |
|---|---|---|---|
| 1 | **Francis Ntim** (14 commits) | Project Manager, System Architect and Integrator | **Project set-up (`d9f1d4f`, 1 Dec):** `.gitignore`, `app.py`, `requirements.txt`, architecture diagram in `docs/`, README with technology table, folder structure and Git workflow rules. **Integration (`2619a1d`, 2 Dec, 31 files):** combined the separate modules into one Flask application: new `backend/auth.py`, `main.py`, `security.py`, `mailer.py`, first `patients.py`; converted the frontend pages into 13 templates with a shared layout (`base.html`) plus new pages (About EHR, About us, forgot and reset password, messages); adapted `config.py` and `__init__.py`; `static/` files; `tests/test_app_flow.py`. **Merges:** Jesse's database branch (`8c2c8b9`), Rubén's Pull Request #2 (`b89ff4b`), and remote changes (`64e61c3`). **Extensions:** medication and vital-signs forms (`bf3d57c`: `clinical.py`, `_clinical_forms.html`, `test_clinical.py`); email timeout, port option and terminal fallback with tests (`25cab14`); Bootstrap and Flatpickr stored locally for offline use, `tools/make_offline.py`, `test_offline.py` (`9275d94`); test adjustment while the photo feature was pending (`5e0d224`); README and architecture diagram updates (`28788b6`, `fb5cd33`) |
| 2 | **Rita Aniwaa Owusu** (1 commit) | Frontend / UI Developer | `b9994f9` (26 Nov): the MediRecord pages `index`, `login`, `register`, `dashboard`, `patients`, `add-patient`, `edit-patient`, `view-patient`, with `css/style.css`, `js/script.js` and `images/`. These pages are the design base of the templates and static files of the integrated application |
| 3 | **Jubair Hossen Raju** (5 commits) | Authentication Developer | `baf8ebe` (26 Nov): `auth/` module with registration, email confirmation, login, strong password suggestion and password reset (`app.py`, 8 templates, README, requirements). Pull Request #1 (`51ee20d`). README for the module (`f7d33d2`) and README updates for the role and architecture wording (`6ec566f`, `d7c4b9c`, 3 Dec) |
| 4 | **Jesse Ssozi** (5 commits) | Database Developer | `b9387a4`: created the repository (initial commit). `170734f` (29 Nov): `database/schema.sql`, `sample_data.sql`, `init_db.py`, `data_dictionary.md`. `34bc40a`: `tests/test_database.py`. `b8ea8b6`: Flask database connection layer (`backend/db.py`, first `__init__.py` and `config.py`) with `tests/test_flask_db.py`. `8b0aa3d` (3 Dec): rewritten data dictionary, ERD (`ERD.md`, `erd.png`, `erd.svg`, `erd.pdf`, `generate_erd.py`) and `tests/test_data_dictionary.py` |
| 5 | **Josephine Namazzi** (5 commits) | EHR / CRUD Developer | Five commits on 2 Dec, "Role 5 Stage 2" to "Stage 6": patient ownership check and access protection (`66d5026`), patient list and record page (`328c101`), registration with server-side validation (`6e9deef`, new `backend/patient_validation.py`), edit with allergy and history sync (`b4fea91`), archiving instead of deleting (`90e4d0b`). She rewrote and extended `backend/patients.py` and wrote `tests/test_patient_crud.py` (about 580 lines). Her commits are on `main` through a fast-forward merge, which leaves no merge commit |
| 6 | **Rubén Peña** (11 commits) | Medical Data & Forms Developer | 2 Dec: medication and vital-signs record handling (`0b047eb`) and forms (`2bd8c3c`), several rounds of reorganizing the templates (`f263cc2`, `f4f93fc`, `8634a6a`, `7fdc026`, `bee834b`), then forms again (`9dfe5c8`) and "Fix saving vital signs" (`cddb9b7`). 3 Dec: **patient photo upload and display** (`fa9dff4`: new `backend/photos.py`, changes in `patients.py`, and the photo tests enabled in `tests/test_app_flow.py`). Branch updated with `main` (`a807768`). Merged through Pull Request #2 |
| 7 | **Senam Dayie** (1 commit, via Pull Request #3) | Testing, SUS & Documentation | Commit `d6b7e5e` (Pull Request #3, branch `SDayie-patch-1`): HTML and responsive CSS for the **SUS usability evaluation section** (`SUS_Evaluation_Homepage/index.html`, `sus_evaluation_home.css`; mean SUS score, number of participants, benchmark and reference). Outside Git: the SUS questionnaire (Google Forms), the score calculation (spreadsheet), the functional test screenshots and the live demo. *The questionnaire, results and test screenshots are being added to `docs/`.* |

## About the integration (Francis)

Each team member developed their own module separately. Francis defined the architecture and
combined the parts into one running Flask application (commit `2619a1d` and the merges listed
above). Where parts did not fit together, he changed or extended them: the authentication
prototype was adapted to the shared database tables, the page designs were turned into
templates with one shared layout, and the application structure, security helpers (CSRF
protection, password rules), email module and extra pages were added. The integration code was
developed with AI assistance, as permitted by Prof. Ge. The result was checked with automatic
tests (`tests/`).

## Shared area: medication and vital-signs forms

The history shows two contributions here, and both are credited. Rubén wrote the first handlers
and forms on 2 Dec (`0b047eb`, `2bd8c3c`) and later re-added the forms and fixed saving of vital
signs in Pull Request #2 (`9dfe5c8`, `cddb9b7`). Francis added a separate implementation in
`backend/clinical.py` and `backend/templates/_clinical_forms.html` (`bf3d57c`).
