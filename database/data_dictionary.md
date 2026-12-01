This document is the column-level reference for the ehr.db design. It extends the existing doctors table written by the group and adds the tables the lecturer's EHR requirements need. Nothing here has been committed to the repository yet: database/schema.sql is created in Phase 4.
1. Conventions used throughout
Topic
Rule
Reason
Primary keys
INTEGER PRIMARY KEY AUTOINCREMENT, named <thing>_id
SQLite generates it. AUTOINCREMENT stops an id being reused after a row is removed, which matters for medical records.
Dates
TEXT in ISO form YYYY-MM-DD, enforced with CHECK (date(col) IS col)
SQLite has no date type. The CHECK rejects impossible dates such as 1990-02-30 and wrong formats such as 15/01/1981.
Timestamps
TEXT as YYYY-MM-DD HH:MM:SS in UTC, default CURRENT_TIMESTAMP
One format everywhere, so text comparison sorts correctly.
Booleans
INTEGER 0 or 1 with CHECK (col IN (0,1))
SQLite has no boolean type.
Case-insensitive uniqueness
COLLATE NOCASE on username, email, patient_code
Otherwise DrSmith and drsmith would be different accounts.
Audit columns
Every table has created_at. Tables whose rows can be edited also have updated_at.
updated_at is set by the UPDATE statements in the application.
Measurement units
Part of the column name (weight_kg)
Avoids ambiguity about kg or lb.
Foreign keys
Declared with REFERENCES. Enforcement needs PRAGMA foreign_keys = ON on every connection.
SQLite ignores foreign keys by default.
2. Tables at a glance
Table
Purpose
Belongs to
doctors
Registered doctor accounts
none (top level)
auth_tokens
Email-verification and password-reset tokens
doctor
patients
Patient demographics and archive status
doctor
encounters
Examination visits with date and clinical notes
patient
medical_history
Conditions and diagnoses
patient
medications
Prescribed or taken medications
patient
allergies
Allergy categories and details
patient
vital_signs
Measurements over time
patient
immunizations
Vaccinations
patient
lab_results
Laboratory tests and results
patient
Radiology images and billing are deliberately excluded. If implemented later they get their own tables (radiology_images, billing tables) and are not added to patients.
3. Column definitions
3.1 doctors
Column
Type
Constraints
Purpose
doctor_id
INTEGER
PK, AUTOINCREMENT
Internal id. The only thing stored in the Flask session.
full_name
TEXT
NOT NULL
Single full-name field, matching the registration form.
username
TEXT
NOT NULL, UNIQUE, NOCASE
Login name.
email
TEXT
NOT NULL, UNIQUE, NOCASE
Alternative login, verification and reset emails.
medical_registration_number
TEXT
NOT NULL, UNIQUE
Professional registration number collected by the form.
password_hash
TEXT
NOT NULL
Werkzeug scrypt hash. The password itself is never stored.
email_verified
INTEGER
NOT NULL, DEFAULT 0, CHECK 0 or 1
Becomes 1 when the emailed link is used. Replaces the old is_confirmed.
created_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Registration time.
updated_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Last change.
3.2 auth_tokens
Column
Type
Constraints
Purpose
token_id
INTEGER
PK, AUTOINCREMENT
Internal id.
doctor_id
INTEGER
NOT NULL, FK to doctors, ON DELETE CASCADE
Token owner.
token_type
TEXT
NOT NULL, CHECK in ('email_verification', 'password_reset')
What the token may be used for.
token_hash
TEXT
NOT NULL, UNIQUE
SHA-256 hex digest of the emailed token. The raw token is never stored, so a leaked database cannot be used to confirm or reset accounts.
expires_at
TEXT
NOT NULL
UTC expiry. Proposed: 24 hours for verification, 1 hour for reset (the existing reset lifetime).
used_at
TEXT
NULL
Set when the token is consumed. A non-NULL value means it cannot be used again.
created_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Creation time.
3.3 patients
Column
Type
Constraints
Purpose
patient_id
INTEGER
PK, AUTOINCREMENT
Internal id. Used in all relationships and API URLs.
doctor_id
INTEGER
NOT NULL, FK to doctors, ON DELETE RESTRICT
Owning doctor. Always taken from the session, never from the request.
patient_code
TEXT
NOT NULL, NOCASE
The identifier the doctor types (for example MR005). TEXT because codes contain letters and leading zeros.
full_name
TEXT
NOT NULL
Patient's full name.
date_of_birth
TEXT
NOT NULL, date CHECK
Age is calculated from this and never stored.
gender
TEXT
NOT NULL, CHECK in ('Male', 'Female', 'Other')
Radio input value.
blood_group
TEXT
NULL, CHECK in the nine form options
Empty selection is stored as NULL.
phone
TEXT
NOT NULL
TEXT so a leading 0 is kept.
email
TEXT
NULL
Optional on the form.
address
TEXT
NULL
Home address textarea.
photo_filename
TEXT
NULL
Random server-generated filename of the patient photograph. The file lives in protected storage.
no_known_allergies
INTEGER
NOT NULL, DEFAULT 0, CHECK 0 or 1
1 means allergies were assessed and none exist. This is different from nothing recorded yet.
is_archived
INTEGER
NOT NULL, DEFAULT 0, CHECK 0 or 1
Soft-delete flag.
archived_at
TEXT
NULL
UTC time of archiving.
created_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Registration time.
updated_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Last change.
Table-level constraints: UNIQUE (doctor_id, patient_code) and CHECK ((is_archived = 0 AND archived_at IS NULL) OR (is_archived = 1 AND archived_at IS NOT NULL)).
3.4 encounters
Column
Type
Constraints
Purpose
encounter_id
INTEGER
PK, AUTOINCREMENT
Internal id.
patient_id
INTEGER
NOT NULL, FK to patients, ON DELETE RESTRICT
Patient seen.
exam_date
TEXT
NOT NULL, date CHECK
Examination date. Planned home of the native date input.
reason_for_visit
TEXT
NULL
Short reason.
clinical_notes
TEXT
NULL
Clinical notes textarea.
created_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Creation time.
updated_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Last change.
3.5 medical_history
Column
Type
Constraints
Purpose
history_id
INTEGER
PK, AUTOINCREMENT
Internal id.
patient_id
INTEGER
NOT NULL, FK to patients, ON DELETE RESTRICT
Patient.
condition_name
TEXT
NOT NULL
Condition or diagnosis. The form's free-text history is saved as one row named 'General medical history'.
diagnosis_date
TEXT
NULL, date CHECK
When diagnosed.
description
TEXT
NULL
Description. Receives the Medical History textarea.
clinical_notes
TEXT
NULL
Additional clinical notes.
created_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Creation time.
updated_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Last change.
3.6 medications
Column
Type
Constraints
Purpose
medication_id
INTEGER
PK, AUTOINCREMENT
Internal id.
patient_id
INTEGER
NOT NULL, FK to patients, ON DELETE RESTRICT
Patient.
medication_name
TEXT
NOT NULL
Drug name.
dosage
TEXT
NULL
For example 500 mg.
frequency
TEXT
NULL
For example twice daily.
start_date
TEXT
NULL, date CHECK
Start.
end_date
TEXT
NULL, date CHECK
End. A table CHECK requires end_date on or after start_date.
notes
TEXT
NULL
Notes.
created_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Creation time.
updated_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Last change.
3.7 allergies
Column
Type
Constraints
Purpose
allergy_id
INTEGER
PK, AUTOINCREMENT
Internal id.
patient_id
INTEGER
NOT NULL, FK to patients, ON DELETE RESTRICT
Patient.
category
TEXT
NOT NULL, CHECK in ('Drug', 'Food', 'Other')
The checkbox the form collects. One row per ticked box.
allergen
TEXT
NULL
Specific substance. Nullable because the current form only collects the category.
reaction
TEXT
NULL
Reaction.
severity
TEXT
NULL, CHECK in ('Mild', 'Moderate', 'Severe')
Severity.
notes
TEXT
NULL
Notes.
created_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Creation time.
updated_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Last change.
3.8 vital_signs
Column
Type
Constraints
Purpose
vital_id
INTEGER
PK, AUTOINCREMENT
Internal id.
patient_id
INTEGER
NOT NULL, FK to patients, ON DELETE RESTRICT
Patient.
recorded_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
When measured. Many rows per patient give a history over time.
weight_kg
REAL
NULL, CHECK plausible range
Weight.
height_cm
REAL
NULL, CHECK plausible range
Height.
temperature_c
REAL
NULL, CHECK plausible range
Body temperature.
bp_systolic
INTEGER
NULL, CHECK plausible range
Systolic pressure.
bp_diastolic
INTEGER
NULL, CHECK plausible range
Diastolic pressure.
pulse_bpm
INTEGER
NULL, CHECK plausible range
Pulse.
created_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Creation time.
updated_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Last change.
Table-level constraints proposed: systolic greater than diastolic when both are present, and at least one measurement present.
3.9 immunizations
Column
Type
Constraints
Purpose
immunization_id
INTEGER
PK, AUTOINCREMENT
Internal id.
patient_id
INTEGER
NOT NULL, FK to patients, ON DELETE RESTRICT
Patient.
vaccine_name
TEXT
NOT NULL
Vaccine.
dose_number
INTEGER
NULL, CHECK at least 1
Dose in a series.
date_given
TEXT
NOT NULL, date CHECK
Date administered.
next_due_date
TEXT
NULL, date CHECK
Booster or next dose.
notes
TEXT
NULL
Notes.
created_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Creation time.
updated_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Last change.
3.10 lab_results
Column
Type
Constraints
Purpose
lab_id
INTEGER
PK, AUTOINCREMENT
Internal id.
patient_id
INTEGER
NOT NULL, FK to patients, ON DELETE RESTRICT
Patient.
test_name
TEXT
NOT NULL
Test performed.
result_value
TEXT
NOT NULL
TEXT because results can be numeric or descriptive (5.4 or Positive).
unit
TEXT
NULL
Unit of the result.
reference_range
TEXT
NULL
Normal range.
test_date
TEXT
NOT NULL, date CHECK
Date of the test.
notes
TEXT
NULL
Notes.
created_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Creation time.
updated_at
TEXT
NOT NULL, DEFAULT CURRENT_TIMESTAMP
Last change.
4. Relationships
Every relationship is one-to-many. There is no many-to-many relationship, because each patient belongs to exactly one doctor.
Parent
Child
Foreign key
Cardinality
ON DELETE
Reason
doctors
patients
patients.doctor_id
one to zero-or-many
RESTRICT
A doctor who still has patients cannot be removed. This column is the ownership rule.
doctors
auth_tokens
auth_tokens.doctor_id
one to zero-or-many
CASCADE
Tokens are disposable and have no clinical value.
patients
encounters
encounters.patient_id
one to zero-or-many
RESTRICT
Patients are archived, never deleted. RESTRICT blocks an accidental hard delete.
patients
medical_history
medical_history.patient_id
one to zero-or-many
RESTRICT
Same.
patients
medications
medications.patient_id
one to zero-or-many
RESTRICT
Same.
patients
allergies
allergies.patient_id
one to zero-or-many
RESTRICT
Same.
patients
vital_signs
vital_signs.patient_id
one to zero-or-many
RESTRICT
Same.
patients
immunizations
immunizations.patient_id
one to zero-or-many
RESTRICT
Same.
patients
lab_results
lab_results.patient_id
one to zero-or-many
RESTRICT
Same.
Child tables carry no doctor_id. Ownership is checked by joining to patients and filtering on the session doctor, so there is one source of truth for who owns a patient.
5. Indexes
Index
Purpose
UNIQUE (doctor_id, patient_code) on patients
Enforces per-doctor patient codes. Its index also serves "all patients of doctor X" lookups (confirmed with EXPLAIN QUERY PLAN).
patient_id on every child table
SQLite does not index foreign-key columns automatically. Needed for fast per-patient lookups and ownership joins.
(patient_id, exam_date) on encounters, (patient_id, recorded_at) on vital_signs
Chronological listings.
UNIQUE (token_hash) and (doctor_id, token_type) on auth_tokens
Token lookup and clearing old tokens.
6. Existing form fields mapped to columns
Form
HTML id
API parameter
Column
Register
fullName
full_name
doctors.full_name
Register
email
email
doctors.email
Register
newUsername
username
doctors.username
Register
registrationNumber
medical_registration_number
doctors.medical_registration_number
Register
newPassword
password
doctors.password_hash (hashed)
Register
confirmPassword, terms
password_confirm, terms
validation only
Login
username, password, rememberMe
username, password, remember_me
lookup, and session lifetime
Add patient
patientId
patient_code
patients.patient_code
Add patient
fullName
full_name
patients.full_name
Add patient
dob
date_of_birth
patients.date_of_birth
Add patient
gender
gender
patients.gender
Add patient
phone, email, address
phone, email, address
patients.phone, .email, .address
Add patient
bloodGroup
blood_group
patients.blood_group
Add patient
allergies (4 checkboxes)
allergies (list)
one allergies.category row per ticked category, or patients.no_known_allergies = 1
Add patient
medicalHistory
medical_history
medical_history.description
Add patient
patientPhoto
patient_photo (file)
patients.photo_filename
The backend must reject 'No Known Allergies' ticked together with any other allergy box.
7. Lecturer's mandatory form elements
Requirement
Satisfied by
Column
3 or more ordinary inputs
Patient code, full name, phone
patients.patient_code, .full_name, .phone
One checkbox (patient-related)
Allergy categories
allergies.category, patients.no_known_allergies
One radio input
Gender
patients.gender
JavaScript datepicker
Date of birth, flatpickr (already built)
patients.date_of_birth
Native date input
Examination date, new field the frontend developer must add
encounters.exam_date
One textarea
Medical history (existing), clinical notes (new)
medical_history.description, encounters.clinical_notes
Image upload and display
Patient photograph
patients.photo_filename
The Remember Me and Terms checkboxes do not count toward the checkbox requirement.
8. Assumptions and open items
1.  Single full name. full_name is used instead of first_name and last_name because the existing forms and Flask code use one name field. Reversible if the group prefers two fields (both forms would need changing).
2.  Doctors table rebuilt. id becomes doctor_id, is_confirmed becomes email_verified, and the token columns move to auth_tokens. Each member's local ehr.db contains only test accounts and should be deleted and re-created from schema.sql.
3.  Column names differ slightly from the directive where units or splitting add clarity: weight_kg, height_cm, temperature_c, pulse_bpm, and blood pressure as two columns.
4.  Plausible-range CHECK values on vital signs and the verification-token lifetime are proposals to confirm in Phase 4.
5.  Native date input needs an Add Visit form (examination date and clinical notes) to exist on the frontend. This needs agreeing with the frontend developer.
6.  Verification status. A scratch SQLite 3.45.1 prototype of doctors, patients and medications confirmed case-insensitive uniqueness, per-doctor patient codes, date CHECKs, RESTRICT behaviour, soft deletion and the ownership query. The remaining tables are verified in Phase 4.