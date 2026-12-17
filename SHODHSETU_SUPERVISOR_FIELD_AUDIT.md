# SHODHSETU – Supervisor Field Audit

**Audit Scope:** Read-only audit of the existing SHODHSETU (ANVESHAN) & SAMIKSHA Supervisor / Faculty Researcher implementation.  
**Classification Legend:**
- **Confirmed Existing Behaviour:** Verified directly in database models, Pydantic schemas, routers, services, or frontend forms.
- **Proposed Business Rules:** Recommended rules for bulk import / governance not yet enforced in code.
- **Missing or Inconsistent Implementation:** Gaps or discrepancies observed between DB, backend API, and frontend UI.

---

## 1. Canonical Researcher Identity & Profile Tables

### Confirmed Existing Behaviour
Supervisors and Faculty Researchers share one canonical institutional table, **`sama_phd_supervisors`** (`PhdSupervisor`), differentiated by `faculty_category` (`'SUPERVISOR'` vs `'FACULTY_RESEARCHER'`). Scholars (`applicant_profiles` / `sama_phd_candidates`) are **strictly separated** and never merged into `sama_phd_supervisors` by name alone.

| Table | ORM Model | Source File | Relationship to `sama_phd_supervisors` |
|---|---|---|---|
| `sama_phd_supervisors` | `PhdSupervisor` | `backend/app/modules/sama_veda/phd/models/registry.py` | **Canonical Supervisor / Faculty Researcher entity** |
| `users` | `User` | `backend/app/models/user.py` | Optional 1:1 login account (`PhdSupervisor.user_id` -> `users.id`, nullable, unique when not null) |
| `anveshan_public_profiles` | `AnveshanPublicProfile` | `backend/app/modules/anveshan/models.py` | Optional 1:1 public showcase & visibility flags (`supervisor_id` unique FK) |
| `anveshan_supervisor_profile_details` | `AnveshanSupervisorProfileDetail` | `backend/app/modules/anveshan/profile_extended_models.py` | Optional 1:1 extended academic links (ORCID, WoS, Google Scholar, Vidwan), JSON lists, section visibility flags |
| `anveshan_scopus_profiles` | `AnveshanScopusProfile` | `backend/app/modules/anveshan/scopus_models.py` | Optional 1:1 Scopus link, verification workflow, and cached metrics (`supervisor_id` unique FK) |
| `anveshan_google_scholar_metric_snapshots` | `AnveshanGoogleScholarMetricSnapshot` | `backend/app/modules/anveshan/profile_extended_models.py` | 1:N point-in-time Google Scholar metric snapshots |
| `anveshan_supervisor_profile_keys` | `AnveshanSupervisorProfileKey` | `backend/app/modules/anveshan/profile_key_models.py` | Optional 1:1 salted HMAC-SHA256 secret key for limited self-service public profile editing |
| `anveshan_supervisor_documents` & `_versions` | `AnveshanSupervisorDocument`, `AnveshanSupervisorDocumentVersion` | `backend/app/modules/anveshan/document_models.py` | 1:N private vault documents, Academic CV, and Profile Photo |
| `anveshan_superannuation_override_history` | `AnveshanSuperannuationOverrideHistory` | `backend/app/modules/anveshan/models.py` | 1:N audit trail of DOB/superannuation calculations & overrides |
| `anveshan_supervisor_publications`, `_projects`, `_patents`, `_copyrights`, `_consultancies`, `_awards`, `_fellowships`, `_memberships`, `_talks`, `_historical_scholars` | Various `AnveshanSupervisor*` | `backend/app/modules/anveshan/profile_extended_models.py` | 1:N extended academic portfolio tables |
| `anveshan_supervisor_scholar_reviews` | `AnveshanSupervisorScholarReview` | `backend/app/modules/anveshan/scholar_review_models.py` | 1:N scholar testimonials requiring explicit scholar consent |

---

## 2. Login Account Separation & Self-Service Access

### Confirmed Existing Behaviour
- **Can a Supervisor exist without a linked login account?** **Yes.**
  - `PhdSupervisor.user_id` is `nullable=True` (`ForeignKey("users.id", ondelete="SET NULL")`).
  - Partial unique index `uq_sama_phd_sup_user_id` ensures a `User` can link to at most one `PhdSupervisor` when `user_id IS NOT NULL`.
- **Two self-service access mechanisms exist:**
  1. **Manager-Provisioned Login Account (`SupervisorAccessService`, `backend/app/modules/anveshan/services/supervisor_access_service.py`):**
     - Manager enables self-service via `POST /api/v1/anveshan/supervisors/{supervisor_id}/self-service-access/enable`.
     - Creates/links a `User` with role `"supervisor"`, `must_change_password=True`, and a CSPRNG temporary password.
  2. **Secret Key Limited Session (`supervisor_profile_key_service.py`, `AnveshanSupervisorProfileKey`):**
     - Manager issues an 8-character alphanumeric secret key (stored as HMAC-SHA256 hash) allowing limited 7-field public profile editing via HttpOnly cookie + CSRF header without a `User` account.

---

## 3. Core Columns, Constraints & Centre Mapping (`sama_phd_supervisors`)

### Constraints & Indexes
- `ck_sama_phd_sup_name_len`: `length(trim(full_name)) >= 2`
- `ck_sama_phd_sup_dates_order`: `date_of_superannuation IS NULL OR date_of_birth IS NULL OR date_of_superannuation > date_of_birth`
- `ck_sama_phd_sup_faculty_category`: `faculty_category IN ('SUPERVISOR', 'FACULTY_RESEARCHER')`
- `uq_sama_phd_sup_code_norm`: `UNIQUE (lower(trim(employee_or_faculty_code))) WHERE employee_or_faculty_code IS NOT NULL`
- `uq_sama_phd_sup_user_id`: `UNIQUE (user_id) WHERE user_id IS NOT NULL`
- Non-unique indexes on `full_name`, `research_centre_id`, `subject_id`, `campus_or_college`, `is_active`, `faculty_category`.

### Centre & Subject Mapping
- `research_centre_id`: `UUID`, `nullable=True`, FK -> `sama_phd_research_centres.id` (`ondelete="RESTRICT"`).
- `subject_id`: `UUID`, `nullable=True`, FK -> `nivaran_subjects.id` (`ondelete="RESTRICT"`).
- **Important:** At the database and API level, both `research_centre_id` and `subject_id` are **optional** (`nullable=True`), though validated for existence if provided.

---

## 4. Email, ORCID, Scopus & Google Scholar Fields & External Fetching

### Confirmed Existing Behaviour
| Identifier / Profile | Storage Location | External API Fetching | Verification / Governance |
|---|---|---|---|
| **Email** | `sama_phd_supervisors.email` (`String(255)`, nullable) | None | Validated as `EmailStr` in `PhdSupervisorCreate`/`Update`; checked for case-insensitive uniqueness in `PhdRegistryService._assert_no_duplicate_supervisor`. |
| **Scopus Author ID** | `anveshan_scopus_profiles` (`candidate_submitted_scopus_id`, `pending_review_scopus_id`, `verified_scopus_id`) + manual link `anveshan_supervisor_profile_details.scopus_author_id_link` | **Yes** — Elsevier Scopus API via `ElsevierScopusClient` & `AnveshanScopusService` (`GET /api/v1/anveshan/scopus/lookup`, `POST .../scopus/link`, `.../verify`, `.../sync`). | Strict separation between submitted/pending IDs and Manager-verified IDs (`uq_anv_scopus_verified_id` partial unique index). |
| **Google Scholar** | `anveshan_supervisor_profile_details.google_scholar_url` (`String(500)`) + `anveshan_google_scholar_metric_snapshots` | **Yes** — SerpApi `engine=google_scholar_author` (`backend/app/modules/anveshan/services/google_scholar_service.py`) with per-supervisor rate throttling and `SELF_REPORTED` fallback. | SSRF-safe URL validation (`scholar.google.*` + `user` query param); never scrapes directly. |
| **ORCID** | `anveshan_supervisor_profile_details.orcid` (`String(64)`) & `anveshan_scopus_profiles.orcid` (`String(64)`) | **No** — No ORCID API client or external ORCID lookup exists. | Stored as plain string; Scopus sync may populate `anveshan_scopus_profiles.orcid` if returned by Scopus. |
| **WoS / Vidwan** | `anveshan_supervisor_profile_details.wos_researcher_id`, `vidwan_id` (`String(64)`) | **No** — Manual entry only. | Stored in extended profile detail. |

---

## 5. Duplicate Detection & Identity Matching Rules

### Confirmed Existing Behaviour (`PhdRegistryService._assert_no_duplicate_supervisor`)
When creating or updating a `PhdSupervisor` in `backend/app/modules/sama_veda/phd/services/candidate_service.py`:
1. **`employee_or_faculty_code`:** If provided, must be globally unique (case-insensitive, trimmed) -> raises `PHD_DUPLICATE_SUPERVISOR_CODE` (`409`).
2. **`email`:** If provided, must be globally unique across `sama_phd_supervisors.email` (case-insensitive, trimmed) -> raises `PHD_DUPLICATE_SUPERVISOR_EMAIL` (`409`). *(Note: enforced in service layer, not a DB unique index).*
3. **`full_name` + `phone`:** If `full_name` (case-insensitive, trimmed) matches an existing supervisor AND normalized digits-only `phone` matches -> raises `PHD_DUPLICATE_SUPERVISOR`.
4. **`full_name` + `date_of_birth`:** If `full_name` (case-insensitive, trimmed) matches an existing supervisor AND `date_of_birth` matches -> raises `PHD_DUPLICATE_SUPERVISOR`.

---

## 6. Public Profile Visibility & Mobile-Number Privacy Rules

### Confirmed Existing Behaviour
- **Opt-in Default:** `AnveshanPublicProfile.is_public_visible` defaults strictly to `False`. A supervisor is never visible on public SHODHSETU endpoints until a Manager enables `is_public_visible = True`.
- **Granular Section Flags:** `is_photo_public`, `is_qualifications_public`, `is_interests_public`, `is_co_supervisor_public`, `is_achievements_public` (on `AnveshanPublicProfile`, all default `False`); `is_identifiers_public` (default `True`), `is_projects_public`, `is_ip_public`, `is_awards_public`, `is_historical_scholars_public` (default `False` on `AnveshanSupervisorProfileDetail`).
- **Strict Allow-List Privacy (`backend/app/modules/anveshan/public_schemas.py`):**
  - `PublicSupervisorCardOut` and `PublicSupervisorProfileOut` **intentionally omit**: `phone` (mobile number), `email` (private/institutional email), `date_of_birth`, `date_of_superannuation` / `effective_superannuation_date`, `employee_or_faculty_code`, `user_id`, and unverified Scopus submissions.
  - Mobile numbers (`phone`) are **never** exposed on any public endpoint.

---

## 7. Schemas, APIs & Frontend Forms

- **Create/Update Schemas:** `PhdSupervisorCreate`, `PhdSupervisorUpdate`, `PhdSupervisorOut` (`backend/app/modules/sama_veda/phd/schemas/registry.py`), `AnveshanSupervisorOut`, `AnveshanSupervisorDetailOut` (`backend/app/modules/anveshan/schemas.py`).
- **API Endpoints:**
  - `GET /api/v1/anveshan/supervisors`, `GET /api/v1/anveshan/supervisors/{supervisor_id}`
  - `POST /api/v1/anveshan/supervisors` (Manager only)
  - `PATCH /api/v1/anveshan/supervisors/{supervisor_id}` (Manager only)
  - `POST /api/v1/anveshan/researchers/faculty` (Manager only — creates `SUPERVISOR` or `FACULTY_RESEARCHER`)
  - Plus Scopus endpoints (`/supervisors/{id}/scopus/*`), Self-Service Access endpoints (`/supervisors/{id}/self-service-access/*`), Extended Profile endpoints, and Public Visibility endpoints.
- **Frontend Form (`SupervisorFormModal` in `frontend/src/modules/anveshan/components/AnveshanDirectoryModals.tsx`):**
  - **Discrepancy:** Frontend sets `isPhoneRequired = form.faculty_category !== 'FACULTY_RESEARCHER'`, making `phone` required for `SUPERVISOR` in the UI, whereas the backend `PhdSupervisorCreate` schema and DB column `sama_phd_supervisors.phone` allow `None` / `NULL`.

---

## 8. Field Classification Matrix — Supervisors (`sama_phd_supervisors` + Core Links)

| Field | Database Column | Data Type | Mandatory | Conditional | Optional | System Generated | Source |
|---|---|---|---|---|---|---|---|
| ID | `id` | `UUID` | No | No | No | **Yes** (`uuid.uuid4`) | System |
| User Account Link | `user_id` | `UUID` (FK `users.id`) | No | No | **Yes** | Via Self-Service Enable | System / Manager Action |
| Faculty Category | `faculty_category` | `String(32)` | No (defaults `'SUPERVISOR'`) | No | **Yes** (`SUPERVISOR` / `FACULTY_RESEARCHER`) | Default if omitted | Manual / Import / Auto-sync |
| Full Name | `full_name` | `String(200)` | **Yes** (min 2 chars) | No | No | No | Manual / Import |
| Designation | `designation` | `String(120)` | No | No | **Yes** | No | Manual / Import |
| Employee / Faculty Code | `employee_or_faculty_code` | `String(64)` | No | No | **Yes** (unique if set) | No | Manual / Import |
| Date of Birth | `date_of_birth` | `Date` | No | **Yes** (drives auto-superannuation) | **Yes** | No | Manual / Import |
| Date of Superannuation | `date_of_superannuation` | `Date` | No | **Yes** (must be > DOB) | **Yes** | Auto-calculated (age 62) if DOB set | System / Manual Override |
| Calculated Superannuation | `calculated_superannuation_date` | `Date` | No | No | No | **Yes** (from DOB) | System |
| Effective Superannuation | `effective_superannuation_date` | `Date` | No | No | No | **Yes** (override or calc) | System |
| Superannuation Override Flags/Meta | `is_superannuation_overridden`, `_reason`, `_by_user_id`, `_at`, `superannuation_review_required` | `Boolean` / `Text` / `UUID` / `DateTime` | No | Reason if overridden | Reason | **Yes** (flags/audit) | System / Manager |
| Email | `email` | `String(255)` | No | **Yes** (unique if set; required for self-service `User` provisioning) | **Yes** | No | Manual / Import |
| Phone / Mobile | `phone` | `String(30)` | **No** (Backend) / **Yes** for `SUPERVISOR` (Frontend UI) | Frontend-required for `SUPERVISOR` | **Yes** (10–15 digits if set) | No | Manual / Import |
| Subject / Department | `subject_id` | `UUID` (FK `nivaran_subjects.id`) | No | No | **Yes** | No | Lookup (`nivaran_subjects`) |
| Campus / College | `campus_or_college` | `String(200)` | No | No | **Yes** | Auto-filled in UI from Centre | Manual / Import |
| Research Centre | `research_centre_id` | `UUID` (FK `sama_phd_research_centres.id`) | No | No | **Yes** | No | Lookup (`sama_phd_research_centres`) |
| Affiliation Name | `affiliation_name` | `String(255)` | No | No | **Yes** | No | Manual / Import |
| Academic Qualifications | `academic_qualifications` | `Text` | No | No | **Yes** | No | Manual / Import |
| Research Expertise | `research_expertise` | `Text` | No | No | **Yes** | No | Manual / Import |
| Research Interests | `research_interests` | `Text` | No | No | **Yes** | No | Manual / Import |
| Photo URL | `photo_url` | `String(500)` | No | No | **Yes** (`http(s)://`, `/uploads/`, `/assets/`) | Or via Document Upload | Manual / Upload |
| Active Flag | `is_active` | `Boolean` | No | No | Update only | **Yes** on create (`True`) | System / Manager |
| Created By / Timestamps | `created_by_user_id`, `created_at`, `updated_at` | `UUID` / `DateTime(tz)` | No | No | No | **Yes** | System |
| Scopus Author ID | `anveshan_scopus_profiles.verified_scopus_id` / `pending_review_scopus_id` | `String(50)` | No | **Yes** (8–12 digits if set) | **Yes** | Metadata via Scopus API | Manual + Scopus API |
| ORCID / WoS / Google Scholar / Vidwan | `anveshan_supervisor_profile_details.*` | `String(64)` / `String(500)` | No | No | **Yes** | Google Scholar metrics via SerpApi | Manual + SerpApi |

---

## 9. Missing or Inconsistent Implementation
1. **Phone Mandatory Discrepancy:** Frontend `SupervisorFormModal` enforces `phone` as mandatory for `SUPERVISOR` (`isPhoneRequired`), while backend `PhdSupervisorCreate` and PostgreSQL `sama_phd_supervisors` allow `phone` to be `NULL`.
2. **Email Uniqueness Not Enforced in DB:** `PhdRegistryService._assert_no_duplicate_supervisor` enforces case-insensitive email uniqueness in Python, but `sama_phd_supervisors` has **no** database-level unique index on `lower(trim(email))` (unlike `employee_or_faculty_code`). Concurrent bulk inserts could bypass Python checks unless a DB index or locking is used.
3. **No ORCID External Verification:** ORCID is stored as a free `String(64)` in `anveshan_supervisor_profile_details.orcid` and `anveshan_scopus_profiles.orcid` with no ORCID API validation or format regex check in `PhdSupervisorCreate`.
