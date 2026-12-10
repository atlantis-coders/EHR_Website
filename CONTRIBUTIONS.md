# Who did what (evidence from the Git history)

This file is generated from the commit history of the `main` branch (state after the merge of Pull Request #7, commit `26fd94a`, on 9 December 2026). Later commits (the architecture diagram update and this file) are not counted in the table. Every statement can be checked on GitHub: open the commit hash, or run `git log --author=<name> --name-status`.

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

### 1. Francis (Francis455): Project Manager, System Architect and Integrator
- `d9f1d4f`: project structure, architecture diagram and README.
- `2619a1d`: integration of frontend, authentication, database and patient CRUD into one Flask app (31 files, including `auth.py`, `main.py`, `security.py`, `mailer.py` and 13 templates).
- Merges: `8c2c8b9` (Jesse's database branch), `b89ff4b` (Ruben's Pull Request #2), `4055ad0` (Pull Request #3), `d7738fd` (Pull Request #5), and the merge of Pull Request #7 (Jesse's commit `8b0aa3d`, merge commit `26fd94a`).
- Extensions: `clinical.py` (medication and vital-signs forms), email update, offline libraries, test files, README and architecture diagram updates.
- `458177c` (Pull Request #5): integrated the SUS evaluation section into `backend/templates/index.html` and added `backend/static/css/sus_evaluation_home.css`. The external reference link was replaced by plain text so the offline test passes. Senam is listed as co-author.
- Updated `docs/architecture-diagram.png` and `.svg`: team member names and roles replace the "Role N" labels.

### 2. Rita (owusurita529-sys): Frontend / UI Developer
- `b9994f9`: all frontend pages (index, login, register, dashboard, patients, add/edit/view patient), CSS, JavaScript and images (11 files). These became the templates and static files of the integrated app.

### 3. Jubair (jubair211): Authentication Developer
- `baf8ebe` and Pull Request #1: the `auth/` module (registration, email, login).
- README updates for the authentication module, role and architecture wording.

### 4. Jesse (jessessozi-stack): Database Developer
- `b9387a4` (initial commit of the repository), SQLite schema, sample data, `backend/db.py`, database tests.
- `8b0aa3d` (merged by Pull Request #7): rewritten data dictionary, ERD (`ERD.md`, `erd.pdf`, `erd.png`, `erd.svg`), `generate_erd.py` and `tests/test_data_dictionary.py`.

### 5. Josephine (NamazziJosephine): EHR / CRUD Developer
- Five commits "Role 5 Stage 2 to Stage 6": patient ownership check, patient list and record page, registration with server-side validation, edit with allergy and history sync, archiving instead of deleting.
- Files: `backend/patients.py`, `backend/patient_validation.py`, `tests/test_patient_crud.py`.
- Her branch was added by fast-forward, so no merge commit shows a name. Her five commits are on `main`.

### 6. Ruben (Ruben311jpg): Medical Data & Forms Developer
- Pull Request #2: "Add patient photo upload and display", "Update branch with latest main", "Fix saving vital signs", "Add medication and vital signs forms".
- Earlier commits (2 December) with medication and vital-signs code. `backend/clinical.py` contains work of Ruben and Francis, and the file history credits both.

### 7. Senam (SDayie): Testing, SUS & Documentation
- `aa20247` (8 December): `Testing_and_SUS_evaluation/` with `SUS_Evaluation_Responses.xlsx`, 38 figure images, `index.html`, `sus-evaluation.html` and `styles.css`. The folder was re-uploaded in `9009f44` (9 December).
- `d6b7e5e` (merged as Pull Request #3): HTML and CSS of the SUS evaluation section for the home page. It is integrated in the Flask app by Pull Request #5.
- `7e65cc9` (merged as Pull Request #6): updated the role description in the README.
- Her 9 commits include 3 deletions (`7f6d943`, `79a2fc4`, `90253a6`) of her own folders before re-uploads.
- Not visible on GitHub: test cases and results, report text, presentation material.

## Not merged (not counted above)
- Pull Request #4 (branch `SDayie-patch-2`) is open.

## Integration summary
Frontend (Rita), authentication (Jubair), database (Jesse) and patient CRUD (Josephine) were developed separately and integrated into one Flask application by Francis (`2619a1d`). Ruben's clinical forms came in through Pull Request #2, and Senam's SUS section through Pull Requests #3 and #5.
