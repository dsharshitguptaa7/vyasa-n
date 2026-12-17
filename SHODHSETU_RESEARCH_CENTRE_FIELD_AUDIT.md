# SHODHSETU – Research Centre Field Audit

**Audit Scope:** Read-only audit of the existing SHODHSETU (ANVESHAN) & SAMIKSHA Research Centre implementation.  
**Classification Legend:**
- **Confirmed Existing Behaviour:** Verified directly in database models, Pydantic schemas, routers, services, or frontend forms.
- **Proposed Business Rules:** Recommended rules for bulk import / governance not yet enforced in code.
- **Missing or Inconsistent Implementation:** Gaps or discrepancies observed between DB, backend API, and frontend UI.

---

## 1. Database Table & ORM Model

### Confirmed Existing Behaviour
- **Database Table:** `sama_phd_research_centres`
- **ORM Model:** `PhdResearchCentre` in `backend/app/modules/sama_veda/phd/models/registry.py`
- **Enum:** `PhdResearchCentreType` in `backend/app/modules/sama_veda/phd/models/enums.py`:
  - `UNIVERSITY_DEPARTMENT` (default)
  - `AFFILIATED_COLLEGE_CENTRE`
  - `OTHER`

### Columns & Data Types (`sama_phd_research_centres`)
| Column | SQLAlchemy / PostgreSQL Type | Nullable | Default / Server Default | Notes |
|---|---|---|---|---|
| `id` | `UUID(as_uuid=True)` | `False` | `uuid.uuid4` (Python) | Primary Key |
| `centre_code` | `String(40)` | `True` | `None` | Optional short institutional code (e.g., `RC-UIET`) |
| `name` | `String(255)` | `False` | — | Centre name; must be `>= 2` trimmed chars |
| `centre_type` | `String(40)` | `False` | `'UNIVERSITY_DEPARTMENT'` | Validated by CHECK constraint |
| `city_or_campus` | `String(120)` | `True` | `None` | Campus or affiliated college city/location |
| `is_active` | `Boolean` | `False` | `True` / `server_default=true` | Soft active flag |
| `created_by_user_id` | `UUID(as_uuid=True)` | `False` | — | FK -> `users.id` (`ondelete="RESTRICT"`) |
| `created_at` | `DateTime(timezone=True)` | `False` | `func.now()` | System-generated creation timestamp |
| `updated_at` | `DateTime(timezone=True)` | `False` | `func.now()`, `onupdate=func.now()` | System-generated update timestamp |

### Constraints & Indexes
- **Check Constraints:**
  - `ck_sama_phd_rc_name_len`: `length(trim(name)) >= 2`
  - `ck_sama_phd_rc_type`: `centre_type IN ('UNIVERSITY_DEPARTMENT', 'AFFILIATED_COLLEGE_CENTRE', 'OTHER')`
- **Unique Indexes:**
  - `uq_sama_phd_rc_name_norm`: `UNIQUE (lower(trim(name)), centre_type)` — enforces case-insensitive, trimmed uniqueness of `name` scoped by `centre_type`.
  - `uq_sama_phd_rc_code_norm`: `UNIQUE (lower(trim(centre_code))) WHERE centre_code IS NOT NULL` — enforces global case-insensitive uniqueness of `centre_code` when provided.
- **Regular Indexes:**
  - `ix_sama_phd_rc_active`: `(is_active)`

### Foreign Key Relationships
- **Outbound FK:**
  - `created_by_user_id` -> `users.id` (`ondelete="RESTRICT"`)
- **Inbound FKs (from other entities):**
  - `sama_phd_supervisors.research_centre_id` -> `sama_phd_research_centres.id` (`ondelete="RESTRICT"`, nullable)
  - `sama_phd_candidates.research_centre_id` -> `sama_phd_research_centres.id` (`ondelete="RESTRICT"`, nullable)
  - `applicant_profiles.research_centre_id` -> `sama_phd_research_centres.id` (`ondelete="SET NULL"`, nullable)

### Institution, Department & Centre Relationships
- **Confirmed Existing Behaviour:**
  - There is **no separate `institutions` or `departments` table** in `sama_phd_research_centres`.
  - Instead, `centre_type` distinguishes `UNIVERSITY_DEPARTMENT` from `AFFILIATED_COLLEGE_CENTRE` and `OTHER`.
  - `city_or_campus` stores the campus or college name/city as free text (`String(120)`).
  - Academic departments/disciplines are modeled separately via NIVARAN's `nivaran_subjects` (`Subject`) and `nivaran_subject_clusters` (`SubjectCluster`), which are linked on `PhdSupervisor.subject_id`, `PhdCandidate.subject_id`, and `ApplicantProfile.subject_id` — **not** on `PhdResearchCentre`.

---

## 2. Schemas & API Endpoints

### Pydantic Schemas (`backend/app/modules/sama_veda/phd/schemas/registry.py` & `backend/app/modules/anveshan/schemas.py`)
- **Create:** `PhdResearchCentreCreate`
  - `name`: `str` (`min_length=2, max_length=255`, trimmed, required)
  - `centre_code`: `Optional[str]` (`max_length=40`, trimmed/empty->None)
  - `centre_type`: `PhdResearchCentreType` (defaults to `UNIVERSITY_DEPARTMENT`)
  - `city_or_campus`: `Optional[str]` (`max_length=120`, trimmed/empty->None)
- **Update:** `PhdResearchCentreUpdate`
  - All fields optional (`name`, `centre_code`, `centre_type`, `city_or_campus`, `is_active`).
- **Response:** `PhdResearchCentreOut`, `PhdResearchCentreDetailOut`, `AnveshanResearchCentreOut`, `AnveshanResearchCentreDetailOut`
  - Computed/aggregated read fields: `supervisor_count`, `active_supervisor_count`, `candidate_count`, `scholar_metrics`, `supervisors`, `scholars`.
- **Public Response:** `PublicResearchCentreOut` (`backend/app/modules/anveshan/public_schemas.py`)

### API Endpoints
Both `/api/v1/anveshan/...` (`backend/app/modules/anveshan/router.py`) and `/api/v1/sama-veda/phd/...` (`backend/app/modules/sama_veda/phd/router.py`) expose Research Centre endpoints backed by `PhdRegistryService` (`backend/app/modules/sama_veda/phd/services/candidate_service.py`):
- `GET /api/v1/anveshan/research-centres` (all PhD/ANVESHAN actors; enriched with `AnveshanScholarService.enrich_research_centres`)
- `GET /api/v1/anveshan/research-centres/{centre_id}` (all PhD/ANVESHAN actors)
- `POST /api/v1/anveshan/research-centres` (`require_phd_manager` — Manager only)
- `PATCH /api/v1/anveshan/research-centres/{centre_id}` (`require_phd_manager` — Manager only)
- Equivalent SAMIKSHA routes under `/api/v1/sama-veda/phd/research-centres*`.
- Public read endpoint: `GET /api/v1/anveshan/public/research-centres` (via `AnveshanPublicRepositoryService`).

---

## 3. Frontend Form Fields & Validations

### Confirmed Existing Behaviour
- **Component:** `ResearchCentreFormModal` in `frontend/src/modules/anveshan/components/AnveshanDirectoryModals.tsx`
- **Page:** `frontend/src/modules/anveshan/pages/AnveshanDirectoriesPage.tsx`
- **Form Fields:**
  1. `name` (`Centre Name *`) — `required`, client validation `form.name.trim().length >= 2`.
  2. `centre_code` (`Centre Code`) — optional text input.
  3. `centre_type` (`Centre Type`) — `<select>` defaulting to `UNIVERSITY_DEPARTMENT` (`UNIVERSITY_DEPARTMENT`, `AFFILIATED_COLLEGE_CENTRE`, `OTHER`).
  4. `city_or_campus` (`Campus / College`) — optional text input.
  5. `is_active` (`Status`) — shown only when editing an existing centre (`active` / `inactive`).

---

## 4. Field Classification Matrix — Research Centres

| Field | Database Column | Data Type | Mandatory | Conditional | Optional | System Generated | Source |
|---|---|---|---|---|---|---|---|
| ID | `id` | `UUID` | No | No | No | **Yes** (`uuid.uuid4`) | System |
| Centre Name | `name` | `String(255)` | **Yes** (min 2 chars) | No | No | No | Manual / Import |
| Centre Code | `centre_code` | `String(40)` | No | No | **Yes** (globally unique if set) | No | Manual / Import |
| Centre Type | `centre_type` | `String(40)` | No (defaults to `UNIVERSITY_DEPARTMENT`) | No | **Yes** (enum of 3 values) | Default if omitted | Manual / Import / Default |
| Campus / City | `city_or_campus` | `String(120)` | No | **Recommended** for `AFFILIATED_COLLEGE_CENTRE` (not enforced in code) | **Yes** | No | Manual / Import |
| Active Flag | `is_active` | `Boolean` | No | No | Update only | **Yes** on create (`True`) | System / Manager Update |
| Created By | `created_by_user_id` | `UUID` (FK `users.id`) | No (manual entry) | No | No | **Yes** (`actor.user_id`) | System (Auth Context) |
| Created At | `created_at` | `DateTime(tz)` | No | No | No | **Yes** (`func.now()`) | System |
| Updated At | `updated_at` | `DateTime(tz)` | No | No | No | **Yes** (`func.now()` / `onupdate`) | System |

---

## 5. Missing or Inconsistent Implementation
1. **No Delete Endpoint:** There is no `DELETE /research-centres/{centre_id}` endpoint; deactivation is handled via `PATCH` setting `is_active = false`.
2. **No `campus_or_college` normalization:** `city_or_campus` is free-text `String(120)` without a master table of campuses or affiliated colleges, which can lead to spelling variations during bulk import.
3. **No direct Subject/Department FK on Research Centre:** A Research Centre cannot be formally scoped to specific `nivaran_subjects` at the DB level; subject association is only inferred through linked supervisors or scholars.
