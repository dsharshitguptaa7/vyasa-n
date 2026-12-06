# P1 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Relational Database Design

**Document:** `P1_PhD_Database_Design.md`  
**Phase:** P1 — Complete Technical & Functional Design (Design-Only; Zero Migrations/Tables Created)  
**Database Engine:** PostgreSQL (SQLAlchemy 2.x + Alembic; session timezone `Asia/Kolkata`)  
**Namespace:** `sama_phd_*` (Verified zero collisions against current 103 tables at Alembic head `8b29c54e1039`)  
**Date:** 2026-12-03 (IST)

---

## 1. Entity Evaluation & Normalization Decisions

The user request asks to evaluate 14 potential concepts (`Research centres`, `Supervisors`, `Candidates`, `Candidate stage history`, `Documents`, `Committee reviews`, `Approval requests/actions`, `VC e-Office tracking`, `Expert assignments`, `Expert report evaluations`, `Reminder logs`, `Dean directives`, `Directive messages`, `VIVA scheduling`) without creating redundant tables.

### Design Assessment Summary

| Concept | Decision | Rationale |
| :--- | :--- | :--- |
| **Subject Mapping** | **REUSE `nivaran_subjects` + `nivaran_subject_clusters`** | Explicitly mandated; zero duplication. Store `subject_id` FK (`RESTRICT`) + immutable audit snapshots. |
| **Research Centres** | **CREATE `sama_phd_research_centres` + candidate snapshot** | Hybrid pattern: a normalized registry prevents inconsistent spellings (`"Dept. of CS"` vs `"CS Department"`) across KPI filters, while `research_centre_name_snapshot` on `sama_phd_candidates` preserves historical records if a centre is renamed or deactivated. Does not duplicate existing schema (currently only unnormalized strings exist). |
| **Supervisors** | **CREATE `sama_phd_supervisors` + candidate snapshot** | Supervisors guide multiple scholars across cohorts; `sama_research_authors` is a Scopus publication attribution index (mixes external co-authors and scholars) and must **not** be overloaded. Store normalized `sama_phd_supervisors` (with optional nullable `research_centre_id` & `subject_id`) + required `supervisor_name_snapshot` on candidate. |
| **Candidates** | **CREATE `sama_phd_candidates`** | No Ph.D. candidate master table exists. `vyasa_user_id` and `applicant_profile_id` are strictly **nullable optional references**; zero dependency on `users.id`. |
| **Stage History** | **CREATE `sama_phd_candidate_stage_history`** | Append-only audit timeline of workflow stage changes (`from_stage`, `to_stage`, `step_domain`, remarks, actor snapshots). |
| **Documents** | **CREATE `sama_phd_documents`** | Unified private vault metadata table supporting versioning (`document_group_key`, `version_number`, `is_current`, `replaces_document_id`) across QC, committee, VC proof, dispatch, expert reports, and directive attachments. |
| **Committee Reviews** | **CREATE `sama_phd_committee_reviews`** | Holds multi-member JSONB / meeting date / recommendation per QC review round (supports Step 1 resubmission rounds without overwriting past committee feedback). |
| **Approval Requests / Actions** | **CREATE `sama_phd_step1_approvals`** | One structured table per submission/review round (`round_number`, submission metadata + Dean decision & remarks) rather than two separate request + action tables—cleaner and 100% lossless. |
| **VC e-Office Tracking** | **CREATE `sama_phd_vc_eoffice_records`** | Isolates optional manual e-Office lifecycle (`eoffice_file_number`, `sent_to_vc_date`, `vc_status`, `vc_decision_date`, `proof_document_id`) from Step 1 Dean approval rounds; changes also log to `sama_phd_candidate_stage_history` and `audit_logs`. |
| **Expert Assignments** | **CREATE `sama_phd_expert_assignments`** | Candidate-scoped 3-slot model (`slot_number IN (1,2,3)`). Partial unique index `UNIQUE(candidate_id, slot_number) WHERE is_current = TRUE` enforces max 3 active experts while keeping replaced experts forever. |
| **Expert Report Evaluations** | **CREATE `sama_phd_expert_evaluations`** | 1:1 with `expert_assignment_id` so each assigned/replaced expert's report status, receipt date, recommendation, remarks, and report file are independently tracked without collision. |
| **Reminder Logs** | **CREATE `sama_phd_reminder_logs`** | Enforces multi-worker idempotency via `UNIQUE(evaluation_id, reminder_date_ist)` and records resolved Assistant Dean, policy applied, days pending, `notification_id`, and `email_outbox_id`. |
| **Dean Directives & Messages** | **CREATE `sama_phd_directives` + `sama_phd_directive_messages`** | Mirrors [vc_directive.py](file:///c:/Projects/VYASA/backend/app/models/vc_directive.py): header tracks formal directive lifecycle & candidate linkage; child message table stores chronological formal turns and attachment pointers. |
| **VIVA Scheduling** | **CREATE `sama_phd_viva_schedules`** | Dedicated table with FKs enforcing that `selected_expert_assignment_id` belongs to the candidate's active 3-expert panel (`is_current = TRUE`) when 3/3 reports are received. Allows explicit `viva_date` auditability. |

**Result:** **14 cohesive `sama_phd_*` tables** (plus reuse of 6 core/NIVARAN tables).

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    nivaran_subjects ||--o{ sama_phd_candidates : "subject_id (RESTRICT)"
    nivaran_subjects ||--o{ sama_phd_supervisors : "subject_id (optional)"
    sama_phd_research_centres ||--o{ sama_phd_candidates : "research_centre_id (RESTRICT)"
    sama_phd_research_centres ||--o{ sama_phd_supervisors : "research_centre_id"
    sama_phd_supervisors ||--o{ sama_phd_candidates : "supervisor_id (RESTRICT)"

    sama_phd_candidates ||--o{ sama_phd_candidate_stage_history : "has history"
    sama_phd_candidates ||--o{ sama_phd_documents : "owns vault files"
    sama_phd_candidates ||--o{ sama_phd_committee_reviews : "has QC reviews"
    sama_phd_candidates ||--o{ sama_phd_step1_approvals : "has Dean review rounds"
    sama_phd_candidates ||--o| sama_phd_vc_eoffice_records : "has VC e-Office status"
    sama_phd_candidates ||--o{ sama_phd_expert_assignments : "3 active slots + replaced"
    sama_phd_candidates ||--o| sama_phd_viva_schedules : "final VIVA schedule"
    sama_phd_candidates ||--o{ sama_phd_directives : "has Dean directives"

    sama_phd_expert_assignments ||--|| sama_phd_expert_evaluations : "1:1 independent report"
    sama_phd_expert_evaluations ||--o{ sama_phd_reminder_logs : "daily reminders"
    sama_phd_expert_assignments ||--o| sama_phd_viva_schedules : "selected VIVA expert"

    sama_phd_directives ||--o{ sama_phd_directive_messages : "chronological thread"
    sama_phd_documents ||--o{ sama_phd_committee_reviews : "supporting_document_id"
    sama_phd_documents ||--o{ sama_phd_vc_eoffice_records : "proof_document_id"
    sama_phd_documents ||--o{ sama_phd_expert_assignments : "dispatch_document_id"
    sama_phd_documents ||--o{ sama_phd_expert_evaluations : "report_document_id"
    sama_phd_documents ||--o{ sama_phd_directive_messages : "attachment_document_id"
```

---

## 3. Detailed Table Specifications

> **Global Conventions (PostgreSQL):**
> - Primary Keys: `id UUID PRIMARY KEY DEFAULT gen_random_uuid()`
> - Timestamps: `TIMESTAMPTZ NOT NULL DEFAULT now()` (`created_at`, `updated_at`)
> - Calendar dates (IST): `DATE` (evaluated cleanly in `Asia/Kolkata`)
> - Historical integrity: `ON DELETE RESTRICT` on all domain parent/evidentiary foreign keys; zero physical cascade deletes on submitted cases, approvals, evaluations, directives, documents, or logs.

---

### Table 1: `sama_phd_research_centres`
**Purpose:** Internal directory of university departments and recognized affiliated research centres where Ph.D. candidates pursue research.

| Column | Data Type | Nullable | Constraints / Default |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | `PK` |
| `centre_code` | `VARCHAR(40)` | YES | Unique when non-null (functional `lower(trim(centre_code))`) |
| `name` | `VARCHAR(255)` | NO | `length(trim(name)) >= 2` |
| `centre_type` | `VARCHAR(40)` | NO | `CHECK (centre_type IN ('UNIVERSITY_DEPARTMENT', 'AFFILIATED_COLLEGE_CENTRE', 'OTHER'))` |
| `city_or_campus` | `VARCHAR(120)` | YES | |
| `is_active` | `BOOLEAN` | NO | `DEFAULT TRUE` |
| `created_by_user_id` | `UUID` | NO | `FK -> users.id ON DELETE RESTRICT` |
| `created_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

- **Unique Constraints / Indexes:** `uq_sama_phd_rc_name_norm` functional unique index on `(lower(trim(name)), centre_type)`; `ix_sama_phd_rc_active` on `(is_active)`.
- **Delete Behaviour:** `RESTRICT` if referenced by any `sama_phd_candidates` or `sama_phd_supervisors`; deactivate via `is_active = FALSE`.

---

### Table 2: `sama_phd_supervisors`
**Purpose:** Internal directory of Ph.D. research supervisors managed by Managers. Decoupled from `sama_research_authors` and `users`.

| Column | Data Type | Nullable | Constraints / Default |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | `PK` |
| `full_name` | `VARCHAR(200)` | NO | `length(trim(full_name)) >= 2` |
| `designation` | `VARCHAR(120)` | YES | e.g., Professor, Associate Professor |
| `employee_or_faculty_code` | `VARCHAR(64)` | YES | Optional unique functional index when present |
| `email` | `VARCHAR(255)` | YES | Lowercased on save |
| `phone` | `VARCHAR(30)` | YES | |
| `subject_id` | `UUID` | YES | `FK -> nivaran_subjects.id ON DELETE RESTRICT` |
| `research_centre_id` | `UUID` | YES | `FK -> sama_phd_research_centres.id ON DELETE RESTRICT` |
| `affiliation_name` | `VARCHAR(255)` | YES | Used if department/college name differs or supplemental |
| `is_active` | `BOOLEAN` | NO | `DEFAULT TRUE` |
| `created_by_user_id` | `UUID` | NO | `FK -> users.id ON DELETE RESTRICT` |
| `created_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

- **Indexes:** `ix_sama_phd_sup_name` on `(full_name)`; `ix_sama_phd_sup_centre` on `(research_centre_id)`; `ix_sama_phd_sup_subject` on `(subject_id)`.
- **Delete Behaviour:** `RESTRICT` on foreign references; soft-deactivate via `is_active = FALSE`.

---

### Table 3: `sama_phd_candidates`
**Purpose:** Master internal dossier for each Ph.D. candidate entering the Pre-PhD Quality Check and Thesis Evaluation pipeline. Does **not** require a VYASA user account.

| Column | Data Type | Nullable | Constraints / Default |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | `PK` |
| `case_code` | `VARCHAR(40)` | NO | `UNIQUE` (e.g., `SAM-PHD-2026-0001`) |
| `registration_number` | `VARCHAR(80)` | NO | Immutable-normalized unique key |
| `enrollment_number` | `VARCHAR(80)` | YES | Optional university enrolment ID |
| `candidate_name` | `VARCHAR(200)` | NO | |
| `candidate_email` | `VARCHAR(255)` | NO | Administrative record only (never sends login/notifications) |
| `candidate_phone` | `VARCHAR(30)` | YES | |
| `subject_id` | `UUID` | NO | `FK -> nivaran_subjects.id ON DELETE RESTRICT` |
| `subject_name_snapshot` | `VARCHAR(200)` | NO | Captured on create / subject change |
| `subject_cluster_id_snapshot` | `UUID` | YES | Snapshot at create/last routing check (live routing always joins `nivaran_subjects`) |
| `research_centre_id` | `UUID` | YES | `FK -> sama_phd_research_centres.id ON DELETE RESTRICT` |
| `research_centre_name_snapshot` | `VARCHAR(255)` | NO | Required display name even if centre later deactivated |
| `supervisor_id` | `UUID` | YES | `FK -> sama_phd_supervisors.id ON DELETE RESTRICT` |
| `supervisor_name_snapshot` | `VARCHAR(200)` | NO | Required snapshot |
| `supervisor_email_snapshot` | `VARCHAR(255)` | YES | Snapshot |
| `supervisor_designation_snapshot` | `VARCHAR(120)` | YES | Snapshot |
| `co_supervisor_name` | `VARCHAR(200)` | YES | Optional Co-Supervisor |
| `admission_batch` | `VARCHAR(60)` | NO | e.g., `2023-24`, `Winter 2022` |
| `admission_date` | `DATE` | YES | Optional registration/admission date |
| `research_mode` | `VARCHAR(30)` | NO | `DEFAULT 'FULL_TIME' CHECK (research_mode IN ('FULL_TIME', 'PART_TIME', 'OTHER'))` |
| `thesis_title` | `TEXT` | YES | Required before/at Step 2 dispatch |
| `vyasa_user_id` | `UUID` | YES | `FK -> users.id ON DELETE SET NULL` *(optional reference only; NULL by default)* |
| `applicant_profile_id` | `UUID` | YES | `FK -> applicant_profiles.id ON DELETE SET NULL` *(optional reference only)* |
| `workflow_stage` | `VARCHAR(50)` | NO | Authoritative overall stage enum (`CHECK` listed in State Machine doc) |
| `step1_status` | `VARCHAR(40)` | NO | `NOT_SUBMITTED`, `SUBMITTED_TO_DEAN`, `RETURNED_BY_DEAN`, `DEAN_APPROVED`, `REJECTED_BY_DEAN`, `VC_APPROVED`, `VC_RETURNED`, `VC_REJECTED` |
| `step2_status` | `VARCHAR(40)` | NO | `NOT_STARTED`, `THESIS_DISPATCHED`, `REPORTS_IN_PROGRESS`, `READY_FOR_VIVA`, `VIVA_SCHEDULED` |
| `thesis_sent_date` | `DATE` | YES | Set when Step 2 starts |
| `thesis_dispatch_reference` | `VARCHAR(150)` | YES | Courier / dispatch memo no. |
| `thesis_dispatch_remarks` | `TEXT` | YES | |
| `thesis_dispatch_document_id` | `UUID` | YES | `FK -> sama_phd_documents.id ON DELETE RESTRICT` *(use_alter=True)* |
| `is_cancelled` | `BOOLEAN` | NO | `DEFAULT FALSE` |
| `cancelled_at` | `TIMESTAMPTZ` | YES | |
| `cancelled_by_user_id` | `UUID` | YES | `FK -> users.id ON DELETE RESTRICT` |
| `cancellation_reason` | `TEXT` | YES | Required when `is_cancelled = TRUE` |
| `closed_at` | `TIMESTAMPTZ` | YES | Set automatically on VIVA scheduling |
| `closed_by_user_id` | `UUID` | YES | `FK -> users.id ON DELETE RESTRICT` |
| `version` | `INTEGER` | NO | `DEFAULT 1` (optimistic locking on concurrent edits) |
| `created_by_user_id` | `UUID` | NO | `FK -> users.id ON DELETE RESTRICT` |
| `updated_by_user_id` | `UUID` | YES | `FK -> users.id ON DELETE RESTRICT` |
| `created_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

- **Unique Constraints / Functional Indexes:**
  - `uq_sama_phd_cand_case_code` on `(case_code)`
  - `uq_sama_phd_cand_reg_no_norm`: **Functional UNIQUE INDEX** `ON sama_phd_candidates (lower(trim(registration_number)))` — enforces uniqueness regardless of case/spaces! (Pending policy option: whether a cancelled duplicate frees the registration number or keeps it reserved; keeping global uniqueness with Manager edit/reuse rule prevents confusion.)
- **Search & Filter Indexes:**
  - `ix_sama_phd_cand_subject_stage` on `(subject_id, workflow_stage)`
  - `ix_sama_phd_cand_stage_created` on `(workflow_stage, created_at DESC)`
  - `ix_sama_phd_cand_batch` on `(admission_batch)`
  - `ix_sama_phd_cand_thesis_sent` on `(thesis_sent_date) WHERE thesis_sent_date IS NOT NULL`

---

### Table 4: `sama_phd_candidate_stage_history`
**Purpose:** Append-only chronological audit trail of every workflow transition and administrative milestone on a candidate.

| Column | Data Type | Nullable | Constraints / Default |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | `PK` |
| `candidate_id` | `UUID` | NO | `FK -> sama_phd_candidates.id ON DELETE RESTRICT` |
| `step_domain` | `VARCHAR(30)` | NO | `ONBOARDING`, `STEP1_DEAN`, `STEP1_VC_EOFFICE`, `STEP2_DISPATCH`, `STEP2_EXPERT`, `STEP2_REPORT`, `VIVA_CLOSURE`, `CANCELLATION` |
| `from_stage` | `VARCHAR(50)` | YES | NULL on creation |
| `to_stage` | `VARCHAR(50)` | NO | |
| `action_name` | `VARCHAR(80)` | NO | e.g., `CANDIDATE_CREATED`, `SUBMITTED_TO_DEAN`, `DEAN_APPROVED`, `THESIS_DISPATCHED`, `EXPERT_REPLACED`, `VIVA_SCHEDULED` |
| `actor_user_id` | `UUID` | NO | `FK -> users.id ON DELETE RESTRICT` |
| `actor_authority_id` | `UUID` | YES | `FK -> nivaran_authorities.id ON DELETE RESTRICT` |
| `actor_role_snapshot` | `VARCHAR(60)` | NO | |
| `actor_name_snapshot` | `VARCHAR(180)` | NO | |
| `remarks` | `TEXT` | YES | |
| `metadata_json` | `JSONB` | YES | Structured contextual details (e.g., round number, slot, e-Office ref) |
| `created_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

- **Indexes:** `ix_sama_phd_hist_cand_time` on `(candidate_id, created_at ASC)`.
- **Retention:** Strictly append-only (`UPDATE`/`DELETE` prohibited at service layer).

---

### Table 5: `sama_phd_documents`
**Purpose:** Private document vault metadata for all Ph.D. artifacts, supporting version chains and strict jurisdiction downloads.

| Column | Data Type | Nullable | Constraints / Default |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | `PK` |
| `candidate_id` | `UUID` | NO | `FK -> sama_phd_candidates.id ON DELETE RESTRICT` |
| `category` | `VARCHAR(50)` | NO | `CHECK (category IN ('QUALITY_CHECK_DOSSIER','COMMITTEE_REVIEW_MINUTES','PLAGIARISM_REPORT','DEAN_SUPPORTING','VC_EOFFICE_PROOF','THESIS_DISPATCH_PROOF','EXPERT_DISPATCH_PROOF','EXPERT_REPORT','DIRECTIVE_ATTACHMENT','VIVA_SUPPORTING','OTHER'))` |
| `document_group_key` | `VARCHAR(120)` | NO | Logical slot key for versioning (e.g., `qc_dossier`, `expert_report:slot1:seq1`, `vc_proof`) |
| `version_number` | `INTEGER` | NO | `CHECK (version_number >= 1)` |
| `is_current` | `BOOLEAN` | NO | `DEFAULT TRUE` |
| `replaces_document_id` | `UUID` | YES | `FK -> sama_phd_documents.id ON DELETE RESTRICT` |
| `title` | `VARCHAR(255)` | NO | Display label / description |
| `original_filename` | `VARCHAR(255)` | NO | Sanitized original name |
| `stored_filename` | `VARCHAR(255)` | NO | Provider random-prefixed filename |
| `storage_key` | `VARCHAR(512)` | NO | `UNIQUE`; must start with `sama_veda/phd/{candidate_id}/` |
| `mime_type` | `VARCHAR(120)` | NO | Verified against magic bytes |
| `file_size_bytes` | `BIGINT` | NO | `CHECK (file_size_bytes > 0)` |
| `sha256_checksum` | `CHAR(64)` | NO | Hex SHA-256 from `StorageResult` |
| `uploaded_by_user_id` | `UUID` | NO | `FK -> users.id ON DELETE RESTRICT` |
| `uploaded_by_role_snapshot` | `VARCHAR(60)` | NO | |
| `is_archived` | `BOOLEAN` | NO | `DEFAULT FALSE` |
| `archived_reason` | `TEXT` | YES | Never hard-deleted from vault on normal workflow |
| `created_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

- **Unique Constraints & Indexes:**
  - `uq_sama_phd_doc_storage_key` on `(storage_key)`
  - `uq_sama_phd_doc_group_ver` on `(candidate_id, document_group_key, version_number)`
  - Partial index `ix_sama_phd_doc_current` on `(candidate_id, category, is_current)`
- **Retention:** Zero silent overwrites. Re-uploading a document in the same `document_group_key` marks the previous row `is_current = FALSE` and inserts `version_number = prev + 1` with `replaces_document_id`.

---

### Table 6: `sama_phd_committee_reviews`
**Purpose:** Records Step 1 Quality-Check / RAC committee details, meetings, member list, remarks, and supporting document per submission cycle.

| Column | Data Type | Nullable | Constraints / Default |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | `PK` |
| `candidate_id` | `UUID` | NO | `FK -> sama_phd_candidates.id ON DELETE RESTRICT` |
| `review_cycle_number` | `INTEGER` | NO | `DEFAULT 1 CHECK (review_cycle_number >= 1)` |
| `committee_name` | `VARCHAR(200)` | NO | e.g., RAC / Pre-PhD Quality Check Committee |
| `meeting_date` | `DATE` | NO | |
| `committee_members_json` | `JSONB` | NO | Array of `{name, designation, role_in_committee, department}` |
| `review_outcome` | `VARCHAR(50)` | NO | `CHECK (review_outcome IN ('RECOMMENDED', 'RECOMMENDED_WITH_MODIFICATIONS', 'DEFERRED', 'NOT_RECOMMENDED'))` |
| `remarks` | `TEXT` | NO | Committee observations |
| `supporting_document_id` | `UUID` | YES | `FK -> sama_phd_documents.id ON DELETE RESTRICT` |
| `recorded_by_user_id` | `UUID` | NO | `FK -> users.id ON DELETE RESTRICT` |
| `created_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

- **Unique Constraints:** `uq_sama_phd_comm_cycle` on `(candidate_id, review_cycle_number)`.

---

### Table 7: `sama_phd_step1_approvals`
**Purpose:** Tracks each formal Manager → Dean submission and Dean determination round (`Approve`, `Return for Correction`, `Reject`).

| Column | Data Type | Nullable | Constraints / Default |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | `PK` |
| `candidate_id` | `UUID` | NO | `FK -> sama_phd_candidates.id ON DELETE RESTRICT` |
| `round_number` | `INTEGER` | NO | `CHECK (round_number >= 1)` |
| `committee_review_id` | `UUID` | NO | `FK -> sama_phd_committee_reviews.id ON DELETE RESTRICT` |
| `submitted_by_user_id` | `UUID` | NO | `FK -> users.id ON DELETE RESTRICT` |
| `submitted_by_authority_id` | `UUID` | YES | `FK -> nivaran_authorities.id ON DELETE RESTRICT` |
| `submission_remarks` | `TEXT` | YES | |
| `submitted_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |
| `decision` | `VARCHAR(30)` | NO | `DEFAULT 'PENDING' CHECK (decision IN ('PENDING', 'APPROVED', 'RETURNED', 'REJECTED'))` |
| `decided_by_user_id` | `UUID` | YES | `FK -> users.id ON DELETE RESTRICT` |
| `decided_by_authority_id` | `UUID` | YES | `FK -> nivaran_authorities.id ON DELETE RESTRICT` |
| `decided_by_name_snapshot` | `VARCHAR(180)` | YES | |
| `decision_remarks` | `TEXT` | YES | Mandatory at service layer on Approve/Return/Reject |
| `decided_at` | `TIMESTAMPTZ` | YES | |

- **Constraints:** `uq_sama_phd_step1_round` on `(candidate_id, round_number)`; partial unique index `uq_sama_phd_step1_one_pending` on `(candidate_id) WHERE decision = 'PENDING'` (guarantees only one active pending Dean review per candidate at a time!).

---

### Table 8: `sama_phd_vc_eoffice_records`
**Purpose:** Manual tracking of post-Dean VC approval handled via the existing university e-Office system (no external e-Office API assumed).

| Column | Data Type | Nullable | Constraints / Default |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | `PK` |
| `candidate_id` | `UUID` | NO | `UNIQUE FK -> sama_phd_candidates.id ON DELETE RESTRICT` |
| `step1_approval_id` | `UUID` | NO | `FK -> sama_phd_step1_approvals.id ON DELETE RESTRICT` *(must be `APPROVED`)* |
| `eoffice_file_number` | `VARCHAR(120)` | YES | Required once `sent_to_vc` / `vc_approved` |
| `sent_to_vc_date` | `DATE` | YES | |
| `vc_status` | `VARCHAR(30)` | NO | `DEFAULT 'NOT_INITIATED' CHECK (vc_status IN ('NOT_INITIATED', 'SENT_TO_VC', 'VC_APPROVED', 'VC_RETURNED', 'VC_REJECTED'))` |
| `vc_decision_date` | `DATE` | YES | Required when `vc_status IN ('VC_APPROVED','VC_RETURNED','VC_REJECTED')` |
| `remarks` | `TEXT` | YES | |
| `proof_document_id` | `UUID` | YES | `FK -> sama_phd_documents.id ON DELETE RESTRICT` *(mandatory when `VC_APPROVED`)* |
| `recorded_by_user_id` | `UUID` | NO | `FK -> users.id ON DELETE RESTRICT` |
| `recorded_by_role_snapshot` | `VARCHAR(60)` | NO | |
| `updated_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |
| `created_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

---

### Table 9: `sama_phd_expert_assignments`
**Purpose:** Per-candidate manual expert entries across three fixed panel slots (`1`, `2`, `3`), retaining complete immutable history of replaced experts.

| Column | Data Type | Nullable | Constraints / Default |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | `PK` |
| `candidate_id` | `UUID` | NO | `FK -> sama_phd_candidates.id ON DELETE RESTRICT` |
| `slot_number` | `SMALLINT` | NO | `CHECK (slot_number IN (1, 2, 3))` |
| `assignment_sequence` | `INTEGER` | NO | `CHECK (assignment_sequence >= 1)` (1 = initial, 2+ = replacement) |
| `is_current` | `BOOLEAN` | NO | `DEFAULT TRUE` |
| `expert_name` | `VARCHAR(200)` | NO | |
| `expert_designation` | `VARCHAR(150)` | YES | |
| `expert_institution` | `VARCHAR(255)` | NO | University / Research Institute |
| `expert_email` | `VARCHAR(255)` | NO | Administrative record |
| `expert_phone` | `VARCHAR(30)` | YES | |
| `expert_specialization` | `VARCHAR(200)` | YES | |
| `expert_category` | `VARCHAR(30)` | YES | Optional (`INDIAN`, `FOREIGN`, `INDUSTRY`, etc.) |
| `dispatch_date` | `DATE` | NO | Individual expert thesis dispatch date (defaults to `thesis_sent_date` on initial panel) |
| `dispatch_reference` | `VARCHAR(150)` | YES | |
| `dispatch_document_id` | `UUID` | YES | `FK -> sama_phd_documents.id ON DELETE RESTRICT` |
| `assigned_by_user_id` | `UUID` | NO | `FK -> users.id ON DELETE RESTRICT` |
| `assigned_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |
| `replaced_at` | `TIMESTAMPTZ` | YES | Non-null iff `is_current = FALSE` and replaced |
| `replaced_by_user_id` | `UUID` | YES | `FK -> users.id ON DELETE RESTRICT` |
| `replacement_reason` | `TEXT` | YES | Mandatory on replacement |
| `replaced_by_assignment_id` | `UUID` | YES | `FK -> sama_phd_expert_assignments.id ON DELETE RESTRICT` |

- **Unique Constraints & Indexes:**
  - `uq_sama_phd_exp_slot_seq` on `(candidate_id, slot_number, assignment_sequence)`
  - **Partial Unique Index `uq_sama_phd_exp_one_current_per_slot`:** `ON sama_phd_expert_assignments (candidate_id, slot_number) WHERE is_current = TRUE` — guarantees strictly at most 3 current experts per candidate while allowing unlimited historical replacements!
  - `CHECK ((is_current = TRUE AND replaced_at IS NULL) OR (is_current = FALSE AND replaced_at IS NOT NULL))`

---

### Table 10: `sama_phd_expert_evaluations`
**Purpose:** Independent report tracking record per expert assignment (`1:1`), preserving separate status, document, receipt date, and remarks for every current and replaced expert.

| Column | Data Type | Nullable | Constraints / Default |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | `PK` |
| `candidate_id` | `UUID` | NO | `FK -> sama_phd_candidates.id ON DELETE RESTRICT` |
| `expert_assignment_id` | `UUID` | NO | `UNIQUE FK -> sama_phd_expert_assignments.id ON DELETE RESTRICT` |
| `report_status` | `VARCHAR(40)` | NO | `DEFAULT 'PENDING' CHECK (report_status IN ('PENDING', 'RECEIVED', 'SUPERSEDED_BY_REPLACEMENT'))` |
| `report_received_date` | `DATE` | YES | Required when `RECEIVED` (`IST`) |
| `recommendation` | `VARCHAR(50)` | YES | e.g., `RECOMMENDED_FOR_AWARD`, `MINOR_REVISION`, `MAJOR_REVISION`, `NOT_RECOMMENDED`, `SEE_REMARKS` |
| `remarks` | `TEXT` | YES | Evaluation summary / remarks |
| `report_document_id` | `UUID` | YES | `FK -> sama_phd_documents.id ON DELETE RESTRICT` *(mandatory when `RECEIVED`)* |
| `recorded_by_user_id` | `UUID` | YES | `FK -> users.id ON DELETE RESTRICT` |
| `recorded_at` | `TIMESTAMPTZ` | YES | |
| `superseded_at` | `TIMESTAMPTZ` | YES | Populated if assignment is replaced while `PENDING` |
| `created_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

- **Indexes:**
  - `ix_sama_phd_eval_pending` on `(report_status, candidate_id) WHERE report_status = 'PENDING'` — makes the daily reminder scan O(pending rows).

---

### Table 11: `sama_phd_reminder_logs`
**Purpose:** Idempotency lock and immutable audit log of every Day-16+ daily reminder sent to the dynamically resolved Assistant Dean.

| Column | Data Type | Nullable | Constraints / Default |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | `PK` |
| `candidate_id` | `UUID` | NO | `FK -> sama_phd_candidates.id ON DELETE RESTRICT` |
| `expert_assignment_id` | `UUID` | NO | `FK -> sama_phd_expert_assignments.id ON DELETE RESTRICT` |
| `evaluation_id` | `UUID` | NO | `FK -> sama_phd_expert_evaluations.id ON DELETE RESTRICT` |
| `reminder_date_ist` | `DATE` | NO | Calendar date in `Asia/Kolkata` (`today_ist()`) |
| `baseline_policy_used` | `VARCHAR(40)` | NO | `CHECK (baseline_policy_used IN ('ORIGINAL_THESIS_SENT_DATE', 'EXPERT_DISPATCH_DATE'))` |
| `baseline_date` | `DATE` | NO | Exact `DATE` used to calculate `days_pending_at_send` |
| `days_pending_at_send` | `INTEGER` | NO | `CHECK (days_pending_at_send > 15)` |
| `subject_id_snapshot` | `UUID` | NO | `FK -> nivaran_subjects.id ON DELETE RESTRICT` |
| `cluster_id_snapshot` | `UUID` | NO | `FK -> nivaran_subject_clusters.id ON DELETE RESTRICT` |
| `recipient_authority_id` | `UUID` | NO | `FK -> nivaran_authorities.id ON DELETE RESTRICT` |
| `recipient_user_id` | `UUID` | NO | `FK -> users.id ON DELETE RESTRICT` |
| `recipient_name_snapshot` | `VARCHAR(180)` | NO | |
| `recipient_email_snapshot` | `VARCHAR(255)` | NO | |
| `notification_id` | `UUID` | YES | `FK -> notifications.id ON DELETE SET NULL` |
| `email_outbox_id` | `UUID` | YES | `FK -> email_outbox.id ON DELETE SET NULL` |
| `dispatch_status` | `VARCHAR(30)` | NO | `CHECK (dispatch_status IN ('QUEUED', 'SENT_SYNC', 'FAILED', 'SKIPPED_INACTIVE_USER'))` |
| `error_detail` | `VARCHAR(500)` | YES | Scrubbed error if skipped/failed |
| `created_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

- **Unique Constraint (Multi-Worker Deduplication):**
  - `uq_sama_phd_rem_eval_date` on **`(evaluation_id, reminder_date_ist)`** — guarantees at PostgreSQL level that even if 4 web workers scan concurrently on Day 16, only ONE reminder can ever be persisted and sent per evaluation per IST calendar day!

---

### Table 12: `sama_phd_directives` & Table 13: `sama_phd_directive_messages`
**Purpose:** Formal candidate-linked administrative directive workflow between **Dean** and the dynamically resolved **Assistant Dean**.

#### `sama_phd_directives`
| Column | Data Type | Nullable | Constraints / Default |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | `PK` |
| `directive_code` | `VARCHAR(40)` | NO | `UNIQUE` (e.g., `SAM-DIR-2026-0001`) |
| `candidate_id` | `UUID` | NO | `FK -> sama_phd_candidates.id ON DELETE RESTRICT` |
| `subject_title` | `VARCHAR(255)` | NO | Formal directive subject line |
| `priority` | `VARCHAR(20)` | NO | `DEFAULT 'NORMAL' CHECK (priority IN ('NORMAL', 'HIGH', 'URGENT'))` |
| `status` | `VARCHAR(30)` | NO | `DEFAULT 'OPEN' CHECK (status IN ('OPEN', 'RESPONDED', 'UNDER_REVIEW', 'CLOSED'))` |
| `initiated_by_user_id` | `UUID` | NO | `FK -> users.id ON DELETE RESTRICT` |
| `initiated_by_authority_id` | `UUID` | NO | `FK -> nivaran_authorities.id ON DELETE RESTRICT` |
| `initiated_by_name_snapshot` | `VARCHAR(180)` | NO | |
| `target_authority_id_snapshot` | `UUID` | YES | Resolved Assistant Dean at creation (live authorization still resolves dynamically via candidate's current SubjectCluster!) |
| `target_name_snapshot` | `VARCHAR(180)` | YES | |
| `last_activity_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |
| `closed_at` | `TIMESTAMPTZ` | YES | |
| `closed_by_user_id` | `UUID` | YES | `FK -> users.id ON DELETE RESTRICT` |
| `closure_remarks` | `TEXT` | YES | |
| `created_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

#### `sama_phd_directive_messages`
| Column | Data Type | Nullable | Constraints / Default |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | `PK` |
| `directive_id` | `UUID` | NO | `FK -> sama_phd_directives.id ON DELETE RESTRICT` |
| `sequence_no` | `INTEGER` | NO | `CHECK (sequence_no >= 1)` |
| `message_type` | `VARCHAR(40)` | NO | `CHECK (message_type IN ('DIRECTIVE_ISSUED', 'ASSISTANT_DEAN_RESPONSE', 'DEAN_FOLLOWUP', 'DIRECTIVE_CLOSED'))` |
| `sender_user_id` | `UUID` | NO | `FK -> users.id ON DELETE RESTRICT` |
| `sender_authority_id` | `UUID` | NO | `FK -> nivaran_authorities.id ON DELETE RESTRICT` |
| `sender_role_snapshot` | `VARCHAR(40)` | NO | `'DEAN'` or `'ASSISTANT_DEAN'` |
| `sender_name_snapshot` | `VARCHAR(180)` | NO | |
| `body` | `TEXT` | NO | Mandatory remarks/response text |
| `attachment_document_id` | `UUID` | YES | `FK -> sama_phd_documents.id ON DELETE RESTRICT` |
| `created_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

- **Unique Constraint:** `uq_sama_phd_dir_msg_seq` on `(directive_id, sequence_no)`.

---

### Table 14 (Count Check: #13 Logical Table Group): `sama_phd_viva_schedules`
*(Note: Counting `sama_phd_directives` and `sama_phd_directive_messages` as tables 12 & 13 makes this Table 14 — total 14 tables.)*
**Purpose:** Records VIVA expert selection (strictly 1 of the 3 current experts) and VIVA schedule date triggering automatic case closure.

| Column | Data Type | Nullable | Constraints / Default |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | `PK` |
| `candidate_id` | `UUID` | NO | `UNIQUE FK -> sama_phd_candidates.id ON DELETE RESTRICT` |
| `selected_expert_assignment_id` | `UUID` | NO | `FK -> sama_phd_expert_assignments.id ON DELETE RESTRICT` |
| `selected_expert_name_snapshot` | `VARCHAR(200)` | NO | |
| `selected_expert_institution_snapshot` | `VARCHAR(255)` | NO | |
| `viva_date` | `DATE` | NO | Scheduled VIVA date (`IST`) |
| `viva_venue_or_mode` | `VARCHAR(200)` | YES | Optional room / online / department info |
| `remarks` | `TEXT` | YES | |
| `supporting_document_id` | `UUID` | YES | `FK -> sama_phd_documents.id ON DELETE RESTRICT` |
| `all_three_reports_verified` | `BOOLEAN` | NO | `CHECK (all_three_reports_verified = TRUE)` |
| `scheduled_by_user_id` | `UUID` | NO | `FK -> users.id ON DELETE RESTRICT` |
| `scheduled_by_role_snapshot` | `VARCHAR(60)` | NO | |
| `scheduled_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

- **Referential Integrity Invariant (Service + Composite Check):** Before inserting `sama_phd_viva_schedules`, the service layer locks the candidate row (`SELECT ... FOR UPDATE`), verifies `selected_expert.candidate_id == candidate.id` AND `selected_expert.is_current == True`, verifies 3/3 `is_current == True` experts have `report_status == 'RECEIVED'`, writes the schedule, and atomically transitions `candidate.workflow_stage = 'CLOSED'` and `candidate.closed_at = now_utc()`.

---

## 4. Historical Retention & Delete Rules

1. **No Physical Deletions:** No endpoint exposes `DELETE` on candidates, approvals, VC proofs, historical experts, evaluations, directives, or reminder logs.
2. **All Evidentiary Foreign Keys Use `ON DELETE RESTRICT`:** Prevents accidental `users`, `nivaran_subjects`, `nivaran_authorities`, or `sama_phd_documents` deletion while referenced by Ph.D. records.
3. **Immutable Authority & Entity Snapshots:** Because Assistant Deans transfer across clusters and Deans/Managers rotate, every action table snapshots `*_name_snapshot`, `*_role_snapshot`, and `*_email_snapshot` alongside live FKs, while *read/action permissions* always resolve dynamically.
4. **Replaced Expert Baseline Policy Impact (`sama_phd_reminder_logs` + `sama_phd_expert_assignments`):**
   - Both `sama_phd_candidates.thesis_sent_date` (Option A) and `sama_phd_expert_assignments.dispatch_date` (Option B) are stored as non-null `DATE` columns.
   - `sama_phd_reminder_logs.baseline_policy_used` + `baseline_date` permanently record which date triggered any historical reminder, preventing audit ambiguity even if policy is later reviewed.
