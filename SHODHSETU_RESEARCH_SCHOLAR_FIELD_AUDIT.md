# SHODHSETU – Research Scholar Field Audit

**Audit Scope:** Read-only audit of the existing SHODHSETU (ANVESHAN), Applicant Registration, and SAMIKSHA Ph.D. Candidate implementation.  
**Classification Legend:**
- **Confirmed Existing Behaviour:** Verified directly in database models, Pydantic schemas, routers, services, or frontend forms.
- **Proposed Business Rules:** Recommended rules for bulk import / governance not yet enforced in code.
- **Missing or Inconsistent Implementation:** Gaps or discrepancies observed between DB, backend API, and frontend UI.

---

## 1. Canonical Researcher Identity & Dual-Track Architecture

### Confirmed Existing Behaviour
A Research Scholar in SHODHSETU is unified across **three** underlying tables by `AnveshanScholarService` (`backend/app/modules/anveshan/services/scholar_service.py`) without duplicating records or merging into Faculty (`sama_phd_supervisors`):

1. **`applicant_profiles` (`ApplicantProfile`, `backend/app/models/applicant_profile.py`)**
   - Stores portal-registered applicants (`user_id` linked to `users.id`) **AND** Manager-created manual scholars (`user_id = NULL`, using `manual_full_name`, `manual_email`, `manual_contact_number`).
   - `user_id` is `nullable=True`, `unique=True`, FK -> `users.id` (`ondelete="CASCADE"`).
2. **`users` (`User`, `backend/app/models/user.py`)**
   - Login account with role `"applicant"`. Optional for manual scholars and Ph.D. tracking candidates.
   - Holds `email` (unique, `NOT NULL`), `first_name`, `last_name`, `phone`, `password_hash`, `is_active`, `is_deleted`.
3. **`sama_phd_candidates` (`PhdCandidate`, `backend/app/modules/sama_veda/phd/models/candidate.py`)**
   - Internal Ph.D. Process Tracking dossier. Intentionally requires **no** VYASA login account (`vyasa_user_id` and `applicant_profile_id` are both `nullable=True`).
   - Stores institutional snapshots (`subject_name_snapshot`, `research_centre_name_snapshot`, `supervisor_name_snapshot`) alongside FKs.
4. **Temporal Supervision Table: `anveshan_scholar_supervisions` (`AnveshanScholarSupervision`, `backend/app/modules/anveshan/models.py`)**
   - Links `applicant_profile_id` and/or `phd_candidate_id` to `supervisor_id` (`sama_phd_supervisors.id`) with `supervision_role` (`'SUPERVISOR'` or `'CO_SUPERVISOR'`), `is_current`, `assigned_from`, `ended_at`, `change_reason`.
   - Partial unique indexes enforce **at most one current primary `'SUPERVISOR'`** per `applicant_profile_id` (`uq_anv_supv_one_current_primary_app`) and per `phd_candidate_id` (`uq_anv_supv_one_current_primary_cand`).
5. **Public Visibility & Scopus Links:**
   - `anveshan_public_profiles` (`AnveshanPublicProfile`, `target_type = 'SCHOLAR'`, `is_public_visible` defaults to `False`).
   - `anveshan_scopus_profiles` (`AnveshanScopusProfile`, linked by `applicant_profile_id`, `phd_candidate_id`, and/or `user_id`).

### Are Login Accounts Separate from Researcher Identities?
- **Confirmed Existing Behaviour:** **Yes.**
  - `ApplicantProfile.user_id` is `nullable=True` (`AnveshanScholarService.create_scholar` explicitly sets `user_id=None` and stores `manual_full_name`, `manual_email`, `manual_contact_number`).
  - `PhdCandidate.vyasa_user_id` and `PhdCandidate.applicant_profile_id` are both `nullable=True`.
  - A scholar can exist and be managed in SHODHSETU (`record_source = "MANUAL"` or `"PHD_TRACKING"`) with **no** `users` login account.

---

## 2. PhD Registration Number Requirements & Uniqueness Rules

### Confirmed Existing Behaviour
| Context | Field | Required? | Uniqueness Rule |
|---|---|---|---|
| **Self-Registration (`POST /api/v1/auth/register`)** | `ApplicantRegisterRequest.phd_registration_number` | **Mandatory** (`min_length=1, max_length=100`) | Case-insensitive uniqueness check against `ApplicantProfile.phd_registration_number` (`409` if found, including soft-deleted owners). |
| **Manual Scholar Create (`POST /api/v1/anveshan/scholars`)** | `ResearchScholarCreateRequest.registration_number` | **Optional** (`Optional[str]`) | `AnveshanScholarService.create_scholar` checks `ApplicantProfile.phd_registration_number` (case-insensitive, trimmed). **Gap:** Does *not* check `PhdCandidate.registration_number`. |
| **Scholar Update (`PATCH /api/v1/anveshan/scholars/{id}`)** | `ResearchScholarUpdateRequest.registration_number` | **Optional** (cannot be cleared on `PhdCandidate`-only records) | Checks **both** `PhdCandidate.registration_number` and `ApplicantProfile.phd_registration_number`. |
| **Ph.D. Candidate Dossier (`sama_phd_candidates`)** | `PhdCandidate.registration_number` | **Mandatory** (`NOT NULL`, `String(80)`) | DB partial/functional unique index `uq_sama_phd_cand_reg_no_norm`: `UNIQUE (lower(trim(registration_number)))`. |
| **`applicant_profiles` Table** | `ApplicantProfile.phd_registration_number` | **Nullable** (`String(100)`) | DB `unique=True` (exact-case column unique constraint, **not** `lower(trim(...))`). |

---

## 3. Research Centre & Supervisor Mapping

### Confirmed Existing Behaviour
- **Research Centre (`research_centre_id`):**
  - On `ApplicantProfile`: `nullable=True`, FK -> `sama_phd_research_centres.id` (`ondelete="SET NULL"`).
  - On `PhdCandidate`: `nullable=True`, FK -> `sama_phd_research_centres.id` (`ondelete="RESTRICT"`), but `research_centre_name_snapshot` is `NOT NULL`.
  - **Auto-fallback on Scholar Create:** In `AnveshanScholarService.create_scholar`, if `payload.research_centre_id` is omitted (`None`) but `payload.supervisor_id` is provided, `ap.research_centre_id` automatically inherits `sup.research_centre_id`.
- **Supervisor (`supervisor_id`):**
  - On `ResearchScholarCreateRequest`: `supervisor_id` is **Optional**. If provided, `PhdSupervisor` must exist and `is_active` must be `True`. Creates an `AnveshanScholarSupervision` row (`is_current = True` unless `research_status` is terminal like `AWARDED`/`COMPLETED`/`DISCONTINUED`), and promotes `FACULTY_RESEARCHER` -> `SUPERVISOR` via `sync_faculty_category`.
  - On `POST /api/v1/anveshan/scholars/{scholar_id}/assign-supervisor`: `supervisor_id` is **Mandatory** (`AssignScholarSupervisorRequest`). Retires previous active supervision row (`is_current = False`, sets `ended_at`) without deleting history.
  - `co_supervisor_name`: Optional `String(200)` stored on `ApplicantProfile` / `PhdCandidate` (not an FK to `sama_phd_supervisors`).

---

## 4. Applicant Registration, Researcher Lookup & OTP Claim Flow

### Confirmed Existing Behaviour
1. **Applicant Self-Registration (`POST /api/v1/auth/register`, `backend/app/api/routes/auth.py`):**
   - Frontend: `ApplicantRegisterPage.tsx` (`frontend/src/features/auth/ApplicantRegisterPage.tsx`).
   - Required fields: `full_name`, `email`, `password` (8+ chars, upper/lower/digit), `phone` (10-digit Indian mobile in UI; 10-digit/25-char in schema), `phd_registration_number`, `university_roll_number`, `subject_id` (validated against active `nivaran_subjects`).
   - Optional fields: `department`, `scopus_author_id` (8–12 digits; creates `AnveshanScopusProfile` in `PENDING_VERIFICATION`).
   - Atomically creates `User` (role `"applicant"`, `is_verified=False`) + `ApplicantProfile` (`user_id = new_user.id`).
2. **Researcher Lookup:**
   - **Confirmed:** `GET /api/v1/anveshan/scopus/lookup` (`AnveshanScopusService.lookup_author_preview`) looks up external Scopus Author profiles by Scopus Author ID or name.
   - **Missing:** There is **no** public/self-service "existing researcher lookup & OTP claim flow" to let a manually imported scholar (`user_id = NULL`) verify via email/mobile OTP and claim/link a `User` login account.

---

## 5. Field Classification Matrix — Research Scholars (`applicant_profiles` + `AnveshanScholarService`)

| Field | Database Column | Data Type | Mandatory | Conditional | Optional | System Generated | Source |
|---|---|---|---|---|---|---|---|
| ID | `applicant_profiles.id` | `UUID` | No | No | No | **Yes** (`uuid.uuid4`) | System |
| User Account Link | `applicant_profiles.user_id` | `UUID` (FK `users.id`) | **Yes** (Self-Reg) / **No** (Manual) | **Yes** (required only for self-registered portal login) | **Yes** (Manual) | **Yes** (on `/auth/register`) | System / Self-Reg |
| Full Name | `manual_full_name` (or `users.first_name` + `last_name`) | `String(200)` / `String(100)x2` | **Yes** (min 2 chars) | No | No | No | Manual / Import / Self-Reg |
| Email | `manual_email` (or `users.email`) | `String(255)` | **Yes** (Self-Reg) / **No** (Manual) | **Yes** (required on Self-Reg & `PhdCandidate`) | **Yes** (Manual ANVESHAN) | No | Manual / Import / Self-Reg |
| Contact Number | `manual_contact_number` (or `users.phone`) | `String(30)` / `String(20)` | **Yes** (Self-Reg) / **No** (Manual) | **Yes** (required on Self-Reg) | **Yes** (Manual ANVESHAN) | No | Manual / Import / Self-Reg |
| PhD Registration Number | `phd_registration_number` | `String(100)` | **Yes** (Self-Reg & `PhdCandidate`) / **No** (Manual) | **Yes** (required for Self-Reg & `PhdCandidate`; unique if set) | **Yes** (Manual ANVESHAN) | No | Manual / Import / Self-Reg |
| University Roll Number | `university_roll_number` | `String(100)` | **Yes** (Self-Reg) / **No** (Manual) | **Yes** (required on Self-Reg) | **Yes** (Manual ANVESHAN) | No | Manual / Import / Self-Reg |
| Subject | `subject_id`, `subject_name` | `UUID`, `String(150)` | **Yes** (Self-Reg & `PhdCandidate`) / **No** (Manual) | **Yes** (required on Self-Reg) | **Yes** (Manual ANVESHAN) | `subject_name` resolved from `Subject` | Lookup (`nivaran_subjects`) |
| Department | `department` | `String(150)` | No | No | **Yes** | Falls back to `subj.name` on manual create | Manual / Import / Fallback |
| Research Centre | `research_centre_id` | `UUID` (FK `sama_phd_research_centres.id`) | No | No | **Yes** | Falls back to `sup.research_centre_id` if omitted | Lookup / Supervisor |
| Campus / College | `campus_or_college` | `String(200)` | No | No | **Yes** | Falls back to `rc.city_or_campus` if omitted | Manual / Lookup |
| Supervisor | `anveshan_scholar_supervisions.supervisor_id` | `UUID` (FK `sama_phd_supervisors.id`) | No | **Yes** (must be active `PhdSupervisor` if set) | **Yes** | No | Lookup (`sama_phd_supervisors`) |
| Co-Supervisor Name | `co_supervisor_name` | `String(200)` | No | No | **Yes** | No | Manual / Import |
| Batch | `batch` | `String(60)` | **No** (Manual) / **Yes** (`PhdCandidate.admission_batch`) | **Yes** (required on `PhdCandidate`) | **Yes** (Manual) | No | Manual / Import |
| Registration Date | `registration_date` | `Date` | No | No | **Yes** | Used as `assigned_from` default if set | Manual / Import |
| Research Title | `research_title` | `Text` | No | No | **Yes** | No | Manual / Import |
| Research Area | `research_area` | `Text` | No | No | **Yes** | Falls back to `research_title` if omitted | Manual / Import |
| Research Status | `research_status` | `String(32)` | No (defaults `'REGISTERED'`) | **Yes** (terminal status closes active supervision) | **Yes** (7-value enum) | Default `'REGISTERED'` | Manual / Import / Workflow |
| Award / Completion Date | `award_or_completion_date` | `Date` | No | **Yes** (must be `>= registration_date`) | **Yes** | No | Manual / Import |
| Profile Photo URL | `profile_photo_url` | `String(500)` | No | No | **Yes** | No | Manual / Upload |
| Active Flag | `is_active` | `Boolean` | No | No | Update only | **Yes** on create (`True`) | System / Manager |
| Scopus Author ID | `anveshan_scopus_profiles.*` | `String(50)` | No | **Yes** (8–12 digits if set) | **Yes** | Metadata via Scopus API | Manual / Self-Reg + Scopus API |
| Created By / Timestamps | `created_by_user_id`, `created_at`, `updated_at` | `UUID` / `DateTime(tz)` | No | No | No | **Yes** | System |

---

## 6. Missing or Inconsistent Implementation
1. **No OTP Claim Flow:** There is no endpoint or UI workflow for a manually imported scholar (`user_id = NULL`) to look up their record and claim a `User` login account via OTP.
2. **Duplicate Check Gap on `create_scholar`:** `AnveshanScholarService.create_scholar` checks `ApplicantProfile.phd_registration_number` for duplicates, but does **not** check `PhdCandidate.registration_number` (whereas `update_scholar` checks both).
3. **Case-Sensitive DB Unique Constraint on `applicant_profiles.phd_registration_number`:** Unlike `sama_phd_candidates` (`uq_sama_phd_cand_reg_no_norm`), `applicant_profiles` only has `unique=True` (exact string), relying on Python checks for case-insensitive uniqueness.
4. **No `subject_id` FK Constraint on `applicant_profiles`:** `ApplicantProfile.subject_id` is a bare `UUID` column without a PostgreSQL `ForeignKey("nivaran_subjects.id")` constraint (unlike `PhdSupervisor.subject_id` and `PhdCandidate.subject_id`).
