# SHODHSETU – Bulk Import Readiness & Relationship Audit

**Audit Scope:** Cross-entity dependency analysis, duplicate resolution rules, bulk import safety classification, Excel/JSON representation assessment, and consolidated field matrix for **Research Centres**, **Supervisors**, and **Research Scholars**.

---

## 1. Relationship & Dependency Audit

### Creation Order (Dependency Graph)
1. **Prerequisites (Must Exist First):**
   - **System `User` (Manager):** `created_by_user_id` (`NOT NULL` FK -> `users.id`) is required for `PhdResearchCentre`, `PhdSupervisor`, `PhdCandidate`, and recommended for `ApplicantProfile`.
   - **NIVARAN `Subject` (`nivaran_subjects`):** Optional for `PhdResearchCentre` (unused), optional for `PhdSupervisor` and `ApplicantProfile` (manual), **mandatory** for `PhdCandidate` and self-registered `ApplicantProfile`.
2. **Level 1 — Research Centres (`sama_phd_research_centres`):**
   - **Independent:** Has no dependency on Supervisors or Scholars. Must be created **before** Supervisors or Scholars that reference `research_centre_id`.
3. **Level 2 — Supervisors / Faculty Researchers (`sama_phd_supervisors`):**
   - **Optional FK to Research Centre:** `research_centre_id` -> `sama_phd_research_centres.id` (`ondelete="RESTRICT"`, nullable).
   - **Optional FK to Subject:** `subject_id` -> `nivaran_subjects.id` (`ondelete="RESTRICT"`, nullable).
   - **Independent Creation:** Can be created without a Research Centre, Subject, or `User` login account (`user_id` is nullable).
   - Must exist **before** Scholars are linked to them via `anveshan_scholar_supervisions` or `sama_phd_candidates.supervisor_id`.
4. **Level 3 — Research Scholars (`applicant_profiles` / `sama_phd_candidates`):**
   - **Link to Supervisors:** Linked via `anveshan_scholar_supervisions` (`applicant_profile_id` / `phd_candidate_id` -> `supervisor_id`). Optional at creation (`AnveshanScholarService.create_scholar`), mandatory on `assign_supervisor`. Only **active** supervisors (`is_active=True`) can be assigned.
   - **Link to Research Centres:** `research_centre_id` on `ApplicantProfile` / `PhdCandidate`. Optional at creation; automatically falls back to `supervisor.research_centre_id` if omitted when a supervisor is assigned.
   - **Independent Creation:** Can be created independently of both Supervisors and Research Centres (and without a `User` login account).

### How Existing Records Are Resolved Without Creating Duplicates
| Entity | Natural / Unique Keys Checked in Existing Code | Resolution Rule for Bulk Import |
|---|---|---|
| **Research Centre** | 1. `lower(trim(centre_code))` (globally unique if non-null)<br>2. `(lower(trim(name)), centre_type)` (unique pair) | Match by `centre_code` first (if present), else by `(lower(trim(name)), centre_type)`. |
| **Supervisor** | 1. `lower(trim(employee_or_faculty_code))` (DB unique index)<br>2. `lower(trim(email))` (service-level check)<br>3. `lower(trim(full_name))` + digits-only `phone`<br>4. `lower(trim(full_name))` + `date_of_birth` | Match by `employee_or_faculty_code` first, then `email`, then `(full_name, phone)` or `(full_name, date_of_birth)`. Never merge with Scholars. |
| **Research Scholar** | 1. `lower(trim(registration_number))` across **both** `applicant_profiles.phd_registration_number` and `sama_phd_candidates.registration_number`<br>2. `lower(trim(email))` if linked to `users` | Match by normalized `registration_number` across both tables; secondary match by `university_roll_number` or `email` (flagged for review, not auto-merged). |

---

## 2. Bulk Import Readiness Assessment

### A. Research Centres (`sama_phd_research_centres`)
- **Safe to Import Directly:** `name`, `centre_code`, `centre_type`, `city_or_campus`, `is_active`.
- **External API Enrichment:** None.
- **Manual Verification:** Confirm `centre_type` (`UNIVERSITY_DEPARTMENT`, `AFFILIATED_COLLEGE_CENTRE`, `OTHER`) and standardize `city_or_campus` spelling.
- **Never Overwrite on Bulk Import:** `id`, `created_by_user_id`, `created_at`, `updated_at`.
- **Pre-Validation:** Validate `name` length >= 2, `centre_type` enum, and intra-file + DB uniqueness of `centre_code` and `(name, centre_type)`.

### B. Supervisors (`sama_phd_supervisors` + Extended / Scopus)
- **Safe to Import Directly:** `full_name`, `faculty_category`, `designation`, `employee_or_faculty_code`, `date_of_birth`, `email`, `phone`, `campus_or_college`, `affiliation_name`, `academic_qualifications`, `research_expertise`, `research_interests`, `orcid`, `wos_researcher_id`, `google_scholar_url`, `vidwan_id`.
- **External API Enrichment:**
  - `scopus_author_id` -> enrich/verify via `ElsevierScopusClient` (`AnveshanScopusService`).
  - `google_scholar_url` -> fetch metrics via SerpApi (`google_scholar_service.py`) post-import.
- **Manual Verification:**
  - `date_of_superannuation` overrides (must trigger `AnveshanSuperannuationOverrideHistory` if different from DOB+62).
  - `scopus_author_id` (must enter `PENDING_VERIFICATION` unless Manager explicitly verifies).
  - `AnveshanPublicProfile.is_public_visible` (must remain `False` by default).
- **Never Overwrite on Bulk Import:** `id`, `user_id` (login link), `created_by_user_id`, `created_at`, `updated_at`, `verified_scopus_id` (if already `VERIFIED`), `AnveshanSupervisorProfileKey` credentials, `AnveshanPublicProfile` visibility flags, `AnveshanSuperannuationOverrideHistory`.
- **Pre-Validation:** Resolve `research_centre_id` (by `centre_code` or `name`+`centre_type`) and `subject_id` (by `nivaran_subjects.name` or `code`); validate `phone` (10–15 digits), `email` format, `date_of_birth` (1920..today), `date_of_superannuation > date_of_birth`.

### C. Research Scholars (`applicant_profiles` + `anveshan_scholar_supervisions`)
- **Safe to Import Directly:** `manual_full_name`, `manual_email`, `manual_contact_number`, `phd_registration_number`, `university_roll_number`, `department`, `campus_or_college`, `co_supervisor_name`, `batch`, `registration_date`, `research_title`, `research_area`, `research_status`, `award_or_completion_date`.
- **External API Enrichment:** `scopus_author_id` -> enrich/verify via `ElsevierScopusClient`.
- **Manual Verification:**
  - Supervisor assignment (`supervisor_id`) if name-matched rather than `employee_or_faculty_code`-matched.
  - `scopus_author_id` verification (`PENDING_VERIFICATION` by default).
  - Public visibility (`AnveshanPublicProfile.is_public_visible = False` by default).
- **Never Overwrite on Bulk Import:** `id`, `user_id` (portal login link), `created_by_user_id`, `created_at`, `updated_at`, linked `PhdCandidate` workflow stages (`workflow_stage`, `step1_status`, `step2_status`), `AnveshanScholarSupervision` historical rows (`is_current = False`), `verified_scopus_id`.
- **Pre-Validation:** Resolve `subject_id` (`nivaran_subjects`), `research_centre_id` (`sama_phd_research_centres`), and `supervisor_id` (`sama_phd_supervisors`, must be `is_active=True`); validate `award_or_completion_date >= registration_date`; check `registration_number` uniqueness across **both** `applicant_profiles` and `sama_phd_candidates`.

---

## 3. Excel vs. JSON Representation Assessment

| Aspect | Excel (`.xlsx` / `.csv`) | JSON |
|---|---|---|
| **Research Centres** | **Lossless.** Flat 1-row-per-centre model maps 1:1 to columns. | **Lossless.** |
| **Supervisors (Core `PhdSupervisor`)** | **Lossless** for core fields + 1:1 links (`orcid`, `scopus_author_id`, `google_scholar_url`, `vidwan_id`, `wos_researcher_id`). | **Lossless.** |
| **Supervisors (Extended 1:N / JSONB)** | **Lossy in a single sheet.** `educational_qualifications_json`, `teaching_experience_json`, `administrative_roles_json`, and 1:N tables (publications, projects, patents, awards, talks, historical scholars) cannot be cleanly represented in one flat sheet without multi-sheet workbooks or delimited cells. | **Lossless.** Nested arrays/objects represent JSONB and 1:N child records cleanly. |
| **Research Scholars (Core + Active Supervision)** | **Lossless** for 1-row-per-scholar with current `supervisor_code` / `research_centre_code`. | **Lossless.** |
| **Research Scholars (Historical Supervisions)** | **Lossy in a single sheet** if importing multiple historical supervisor changes per scholar; requires a separate `supervision_history` sheet. | **Lossless** via nested `supervisions[]` array. |

**Recommendation:** Use **multi-sheet Excel** (Centres, Supervisors, Scholars) for core master data bulk import, and **JSON** if extended 1:N supervisor portfolios or historical supervision timelines must be imported without loss.

---

## 4. Consolidated Field Matrix (All Three Entities)

> Legend: **M** = Mandatory, **C** = Conditional, **O** = Optional, **S** = System Generated.

| Entity | Field | DB Column | Data Type | M / C / O / S | Condition / Exact Rule |
|---|---|---|---|---|---|
| **Research Centre** | ID | `id` | `UUID` | **S** | `uuid.uuid4` |
| **Research Centre** | Centre Name | `name` | `String(255)` | **M** | `length(trim(name)) >= 2`; unique with `centre_type` |
| **Research Centre** | Centre Code | `centre_code` | `String(40)` | **O** | Globally unique (case-insensitive) if provided |
| **Research Centre** | Centre Type | `centre_type` | `String(40)` | **O / S** | Defaults to `UNIVERSITY_DEPARTMENT`; enum of 3 values |
| **Research Centre** | Campus / City | `city_or_campus` | `String(120)` | **O** | Free text |
| **Research Centre** | Active / Audit | `is_active`, `created_by_user_id`, `created_at`, `updated_at` | `Boolean` / `UUID` / `DateTime` | **S** | `is_active` editable on update |
| **Supervisor** | ID, Audit & Timestamps | `id`, `created_by_user_id`, `created_at`, `updated_at`, `is_active` | `UUID` / `DateTime` / `Boolean` | **S** | `is_active` editable on update |
| **Supervisor** | User Account Link | `user_id` | `UUID` | **O / S** | Nullable; linked only via Self-Service Enable |
| **Supervisor** | Faculty Category | `faculty_category` | `String(32)` | **O / S** | Defaults to `SUPERVISOR`; `SUPERVISOR` or `FACULTY_RESEARCHER` |
| **Supervisor** | Full Name | `full_name` | `String(200)` | **M** | `length(trim(full_name)) >= 2` |
| **Supervisor** | Employee / Faculty Code | `employee_or_faculty_code` | `String(64)` | **O** | Globally unique (case-insensitive) if provided |
| **Supervisor** | Email | `email` | `String(255)` | **C** | Unique in service layer if set; required to provision `User` login |
| **Supervisor** | Phone | `phone` | `String(30)` | **C** | Optional in backend/DB; **required in Frontend UI** when `SUPERVISOR` |
| **Supervisor** | Date of Birth | `date_of_birth` | `Date` | **C** | 1920-01-01..today; triggers auto-superannuation (age 62) |
| **Supervisor** | Superannuation Date & Meta | `date_of_superannuation`, `calculated_*`, `effective_*`, `is_*_overridden` | `Date` / `Boolean` / `Text` | **C / S** | Auto-calculated from DOB; manual value must be `> date_of_birth` |
| **Supervisor** | Research Centre & Subject | `research_centre_id`, `subject_id` | `UUID` | **O** | Must exist in `sama_phd_research_centres` / `nivaran_subjects` if set |
| **Supervisor** | Academic & Bio Fields | `designation`, `campus_or_college`, `affiliation_name`, `academic_qualifications`, `research_expertise`, `research_interests`, `photo_url` | `String` / `Text` | **O** | `photo_url` must start with `http(s)://`, `/uploads/`, or `/assets/` |
| **Supervisor** | External IDs | `verified_scopus_id`, `orcid`, `wos_researcher_id`, `google_scholar_url`, `vidwan_id` | `String` | **C / O** | Scopus ID: 8–12 digits + Manager verification; GS URL: `scholar.google.*` |
| **Research Scholar** | ID, Audit & Timestamps | `id`, `created_by_user_id`, `created_at`, `updated_at`, `is_active` | `UUID` / `DateTime` / `Boolean` | **S** | `is_active` editable on update |
| **Research Scholar** | User Account Link | `user_id` | `UUID` | **C / S** | Mandatory on `/auth/register`; `NULL` on manual ANVESHAN create |
| **Research Scholar** | Full Name | `manual_full_name` (or `users.first_name`+`last_name`) | `String(200)` | **M** | `min_length=2` |
| **Research Scholar** | Email & Contact Number | `manual_email`, `manual_contact_number` | `String(255)` / `String(30)` | **C** | Mandatory on `/auth/register` & `PhdCandidate`; Optional on manual create |
| **Research Scholar** | PhD Registration Number | `phd_registration_number` | `String(100)` | **C** | Mandatory on `/auth/register` & `PhdCandidate`; Optional on manual create; unique if set |
| **Research Scholar** | University Roll Number | `university_roll_number` | `String(100)` | **C** | Mandatory on `/auth/register`; Optional on manual create |
| **Research Scholar** | Subject | `subject_id`, `subject_name` | `UUID` / `String(150)` | **C** | Mandatory on `/auth/register` & `PhdCandidate`; Optional on manual create |
| **Research Scholar** | Research Centre & Supervisor | `research_centre_id`, `supervisor_id` | `UUID` | **O / C** | Optional at create (centre falls back to supervisor's centre); `supervisor_id` must be active |
| **Research Scholar** | Academic & Research Fields | `department`, `campus_or_college`, `co_supervisor_name`, `batch`, `registration_date`, `research_title`, `research_area`, `profile_photo_url` | `String` / `Date` / `Text` | **O** | `batch` mandatory on `PhdCandidate` (`admission_batch`) |
| **Research Scholar** | Research Status & Completion | `research_status`, `award_or_completion_date` | `String(32)` / `Date` | **C / S** | Defaults `REGISTERED`; `award_or_completion_date >= registration_date`; terminal status closes supervision |
| **Research Scholar** | Scopus Author ID | `anveshan_scopus_profiles.*` | `String(50)` | **C** | 8–12 digits if provided; `PENDING_VERIFICATION` unless Manager-verified |
