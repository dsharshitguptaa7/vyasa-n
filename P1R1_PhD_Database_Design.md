# P1R1 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Relational Database Design

**Document:** `P1R1_PhD_Database_Design.md`  
**Revision:** `R1` (Adds multi-round VC e-Office, Reminder Event/Attempt split, single-current document partial index, stage history event categorization, VIVA composite FK + reschedule retention, and late report archive fields)  
**Phase:** P1 — Design-Only Specification (Zero Migrations/Tables Created)  
**Database Engine:** PostgreSQL (SQLAlchemy 2.x + Alembic; session timezone `Asia/Kolkata`)  
**Namespace:** `sama_phd_*` (`15` cohesive tables; verified zero collisions against `103` existing tables at head `8b29c54e1039`)  
**Date:** 2026-12-03 (IST)

---

## 1. Entity Evaluation & Key R1 Structural Corrections

1. **Reuse Without Duplication:** `nivaran_subjects` (mandatory FK `subject_id RESTRICT`), `nivaran_subject_clusters`, `nivaran_authorities`, `users` (actors only; `vyasa_user_id` on candidate strictly nullable), `applicant_profiles` (optional nullable ref only), `audit_logs`, `notifications`, `notification_deliveries`, `email_outbox`.
2. **Research Centres & Supervisors (`sama_phd_research_centres`, `sama_phd_supervisors`):** Retained as normalized internal registries + immutable candidate-level snapshots (`*_name_snapshot`) so KPI filters stay consistent while closed records remain historically accurate and `sama_research_authors` stays decoupled. Experts remain candidate-scoped (`sama_phd_expert_assignments`).
3. **R1 Table Additions & Revisions (`15` tables total):**
   - **Correction A (`sama_phd_vc_eoffice_records`):** Converted from 1:1 `UNIQUE(candidate_id)` to multi-round (`eoffice_round_number`, `is_current`, `UNIQUE(candidate_id, eoffice_round_number)`, partial unique index `WHERE is_current = TRUE`) + `VC_RETURNED` / `VC_REJECTED` alignment.
   - **Correction B (`sama_phd_reminder_events` + `sama_phd_reminder_attempts`):** Replaced single `sama_phd_reminder_logs` with a 2-table Event/Attempt split supporting nullable recipients when unassigned/inactive and safe same-day retries.
   - **Correction C (`sama_phd_documents`):** Added partial unique index `uq_sama_phd_doc_one_current_per_group` on `(candidate_id, document_group_key) WHERE is_current = TRUE` and `'REPLACED_EXPERT_LATE_REPORT'` category.
   - **Correction D & J (`sama_phd_viva_schedules`):** Added `UNIQUE(candidate_id, id)` on `sama_phd_expert_assignments` + composite `FOREIGN KEY (candidate_id, selected_expert_assignment_id)` enforcing same-candidate expert integrity in PostgreSQL, plus `reschedule_sequence` / `is_current` / `previous_schedule_id` / `change_reason` for `PBD-03`.
   - **Correction F & N (`sama_phd_expert_evaluations`):** Added `report_version` + `last_correction_reason` for report updates and nullable `late_report_*` archival columns (`P1-D`).
   - **Correction M (`sama_phd_candidate_stage_history`):** Added `event_category` (`STAGE_TRANSITION`, `SAME_STAGE_ACTION`, `ADMINISTRATIVE_LOG`) so both stage transitions and same-stage milestones live cleanly in one chronological history.

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    nivaran_subjects ||--o{ sama_phd_candidates : "subject_id (RESTRICT)"
    nivaran_subjects ||--o{ sama_phd_supervisors : "subject_id (optional)"
    sama_phd_research_centres ||--o{ sama_phd_candidates : "research_centre_id (RESTRICT)"
    sama_phd_research_centres ||--o{ sama_phd_supervisors : "research_centre_id"
    sama_phd_supervisors ||--o{ sama_phd_candidates : "supervisor_id (RESTRICT)"

    sama_phd_candidates ||--o{ sama_phd_candidate_stage_history : "stage & action history"
    sama_phd_candidates ||--o{ sama_phd_documents : "versioned private vault"
    sama_phd_candidates ||--o{ sama_phd_committee_reviews : "QC review cycles"
    sama_phd_candidates ||--o{ sama_phd_step1_approvals : "Dean review rounds"
    sama_phd_candidates ||--o{ sama_phd_vc_eoffice_records : "multi-round e-Office history"
    sama_phd_candidates ||--o{ sama_phd_expert_assignments : "3 active slots + replaced history"
    sama_phd_candidates ||--o{ sama_phd_viva_schedules : "VIVA schedule + reschedule history"
    sama_phd_candidates ||--o{ sama_phd_directives : "Dean directives"

    sama_phd_expert_assignments ||--|| sama_phd_expert_evaluations : "1:1 independent evaluation"
    sama_phd_expert_evaluations ||--o{ sama_phd_reminder_events : "daily reminder obligation"
    sama_phd_reminder_events ||--o{ sama_phd_reminder_attempts : "delivery & retry attempts"
    sama_phd_expert_assignments ||--o{ sama_phd_viva_schedules : "composite FK (candidate_id, expert_id)"

    sama_phd_directives ||--o{ sama_phd_directive_messages : "chronological thread"
    sama_phd_documents ||--o{ sama_phd_committee_reviews : "supporting_document_id"
    sama_phd_documents ||--o{ sama_phd_vc_eoffice_records : "proof_document_id"
    sama_phd_documents ||--o{ sama_phd_expert_assignments : "dispatch_document_id"
    sama_phd_documents ||--o{ sama_phd_expert_evaluations : "report & late archive docs"
    sama_phd_documents ||--o{ sama_phd_directive_messages : "attachment_document_id"
```

---

## 3. Detailed Table Specifications

> **PostgreSQL Global Rules:** All PKs `id UUID PRIMARY KEY DEFAULT gen_random_uuid()`, timestamps `TIMESTAMPTZ NOT NULL DEFAULT now()`, dates `DATE` in `Asia/Kolkata`, and `ON DELETE RESTRICT` on domain/evidentiary FKs. No cascade deletes.

### Table 1: `sama_phd_research_centres`
- Columns: `id` (PK), `centre_code VARCHAR(40) NULL`, `name VARCHAR(255) NOT NULL`, `centre_type VARCHAR(40) NOT NULL CHECK IN ('UNIVERSITY_DEPARTMENT','AFFILIATED_COLLEGE_CENTRE','OTHER')`, `city_or_campus VARCHAR(120) NULL`, `is_active BOOLEAN NOT NULL DEFAULT TRUE`, `created_by_user_id UUID FK users.id RESTRICT`, `created_at`, `updated_at`.
- Indexes: `uq_sama_phd_rc_name_norm` functional unique `(lower(trim(name)), centre_type)`; `uq_sama_phd_rc_code_norm` partial unique `(lower(trim(centre_code))) WHERE centre_code IS NOT NULL`; `ix_sama_phd_rc_active (is_active)`.

### Table 2: `sama_phd_supervisors`
- Columns: `id` (PK), `full_name VARCHAR(200) NOT NULL`, `designation VARCHAR(120) NULL`, `employee_or_faculty_code VARCHAR(64) NULL`, `email VARCHAR(255) NULL`, `phone VARCHAR(30) NULL`, `subject_id UUID NULL FK nivaran_subjects.id RESTRICT`, `research_centre_id UUID NULL FK sama_phd_research_centres.id RESTRICT`, `affiliation_name VARCHAR(255) NULL`, `is_active BOOLEAN NOT NULL DEFAULT TRUE`, `created_by_user_id UUID FK users.id RESTRICT`, `created_at`, `updated_at`.
- Indexes: `ix_sama_phd_sup_name`, `ix_sama_phd_sup_centre`, `ix_sama_phd_sup_subject`, `uq_sama_phd_sup_code_norm` partial unique where code non-null.

### Table 3: `sama_phd_candidates`
**Purpose:** Core candidate dossier (zero `users.id` login dependency).

| Column | Type | Null | Constraints / Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | PK |
| `case_code` | `VARCHAR(40)` | NO | `UNIQUE` (`SAM-PHD-YYYY-NNNN`) |
| `registration_number` | `VARCHAR(80)` | NO | Unique via `uq_sama_phd_cand_reg_no_norm` |
| `enrollment_number` | `VARCHAR(80)` | YES | |
| `candidate_name` | `VARCHAR(200)` | NO | |
| `candidate_email` | `VARCHAR(255)` | NO | Administrative record only |
| `candidate_phone` | `VARCHAR(30)` | YES | |
| `subject_id` | `UUID` | NO | `FK nivaran_subjects.id ON DELETE RESTRICT` |
| `subject_name_snapshot` | `VARCHAR(200)` | NO | |
| `subject_cluster_id_snapshot` | `UUID` | YES | |
| `research_centre_id` | `UUID` | YES | `FK sama_phd_research_centres.id ON DELETE RESTRICT` |
| `research_centre_name_snapshot` | `VARCHAR(255)` | NO | |
| `supervisor_id` | `UUID` | YES | `FK sama_phd_supervisors.id ON DELETE RESTRICT` |
| `supervisor_name_snapshot` | `VARCHAR(200)` | NO | |
| `supervisor_email_snapshot` | `VARCHAR(255)` | YES | |
| `supervisor_designation_snapshot` | `VARCHAR(120)` | YES | |
| `co_supervisor_name` | `VARCHAR(200)` | YES | |
| `admission_batch` | `VARCHAR(60)` | NO | |
| `admission_date` | `DATE` | YES | |
| `research_mode` | `VARCHAR(30)` | NO | `CHECK IN ('FULL_TIME','PART_TIME','OTHER')` |
| `thesis_title` | `TEXT` | YES | |
| `vyasa_user_id` | `UUID` | YES | `FK users.id ON DELETE SET NULL` *(optional only)* |
| `applicant_profile_id` | `UUID` | YES | `FK applicant_profiles.id ON DELETE SET NULL` *(optional only)* |
| `workflow_stage` | `VARCHAR(40)` | NO | `CHECK IN ('QC_DRAFT','SUBMITTED_TO_DEAN','RETURNED_BY_DEAN','REJECTED_BY_DEAN','DEAN_APPROVED','VC_EOFFICE_PENDING','VC_RETURNED','VC_REJECTED','VC_APPROVED','THESIS_DISPATCHED','REPORTS_PENDING','READY_FOR_VIVA','CLOSED','CANCELLED')` |
| `step1_status` | `VARCHAR(40)` | NO | `CHECK IN ('NOT_SUBMITTED','SUBMITTED_TO_DEAN','RETURNED_BY_DEAN','REJECTED_BY_DEAN','DEAN_APPROVED','VC_EOFFICE_PENDING','VC_RETURNED','VC_REJECTED','VC_APPROVED')` |
| `step2_status` | `VARCHAR(40)` | NO | `CHECK IN ('NOT_STARTED','THESIS_DISPATCHED','REPORTS_IN_PROGRESS','READY_FOR_VIVA','VIVA_SCHEDULED')` |
| `thesis_sent_date` | `DATE` | YES | Step 2 start date & initial 3-expert reminder baseline |
| `thesis_dispatch_reference` | `VARCHAR(150)` | YES | |
| `thesis_dispatch_remarks` | `TEXT` | YES | |
| `thesis_dispatch_document_id` | `UUID` | YES | `FK sama_phd_documents.id ON DELETE RESTRICT` *(use_alter)* |
| `is_cancelled` | `BOOLEAN` | NO | `DEFAULT FALSE` |
| `cancelled_at` | `TIMESTAMPTZ` | YES | |
| `cancelled_by_user_id` | `UUID` | YES | `FK users.id ON DELETE RESTRICT` |
| `cancellation_reason` | `TEXT` | YES | |
| `closed_at` | `TIMESTAMPTZ` | YES | |
| `closed_by_user_id` | `UUID` | YES | `FK users.id ON DELETE RESTRICT` |
| `version` | `INTEGER` | NO | `DEFAULT 1` (optimistic locking) |
| `created_by_user_id` | `UUID` | NO | `FK users.id ON DELETE RESTRICT` |
| `updated_by_user_id` | `UUID` | YES | `FK users.id ON DELETE RESTRICT` |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

- **Unique & Search Indexes:** `uq_sama_phd_cand_case_code (case_code)`; functional unique index `uq_sama_phd_cand_reg_no_norm ON sama_phd_candidates (lower(trim(registration_number)))` *(note **[PBD-04]** if cancelled records ever allow reuse -> conditional `WHERE is_cancelled = FALSE`)*; `ix_sama_phd_cand_subject_stage (subject_id, workflow_stage)`; `ix_sama_phd_cand_stage_created (workflow_stage, created_at DESC)`; `ix_sama_phd_cand_batch (admission_batch)`.

### Table 4: `sama_phd_candidate_stage_history`
**Purpose:** Append-only timeline storing **both** workflow stage transitions (`STAGE_TRANSITION`) and significant same-stage actions (`SAME_STAGE_ACTION`, e.g., committee review saved, document uploaded, subject corrected, expert report recorded, replaced expert late report archived, VIVA rescheduled).

| Column | Type | Null | Constraints / Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | PK |
| `candidate_id` | `UUID` | NO | `FK sama_phd_candidates.id ON DELETE RESTRICT` |
| `event_category` | `VARCHAR(30)` | NO | `CHECK IN ('STAGE_TRANSITION','SAME_STAGE_ACTION','ADMINISTRATIVE_LOG')` |
| `step_domain` | `VARCHAR(30)` | NO | `ONBOARDING`, `SUBJECT_CORRECTION`, `STEP1_DEAN`, `STEP1_VC_EOFFICE`, `STEP2_DISPATCH`, `STEP2_EXPERT`, `STEP2_REPORT`, `VIVA_CLOSURE`, `CANCELLATION` |
| `from_stage` | `VARCHAR(40)` | YES | NULL on creation; equals `to_stage` for `SAME_STAGE_ACTION` |
| `to_stage` | `VARCHAR(40)` | NO | |
| `action_name` | `VARCHAR(80)` | NO | |
| `actor_user_id` | `UUID` | NO | `FK users.id ON DELETE RESTRICT` |
| `actor_authority_id` | `UUID` | YES | `FK nivaran_authorities.id ON DELETE RESTRICT` |
| `actor_role_snapshot` | `VARCHAR(60)` | NO | |
| `actor_name_snapshot` | `VARCHAR(180)` | NO | |
| `remarks` | `TEXT` | YES | |
| `metadata_json` | `JSONB` | YES | |
| `created_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

- **Constraints & Indexes:** `CHECK ((event_category = 'STAGE_TRANSITION' AND (from_stage IS DISTINCT FROM to_stage)) OR (event_category IN ('SAME_STAGE_ACTION','ADMINISTRATIVE_LOG')))`; `ix_sama_phd_hist_cand_time (candidate_id, created_at ASC)`; `ix_sama_phd_hist_cat (candidate_id, event_category)`.

### Table 5: `sama_phd_documents`
**Purpose:** Private versioned vault metadata (`storage_service`, private ACL).

| Column | Type | Null | Constraints / Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | PK |
| `candidate_id` | `UUID` | NO | `FK sama_phd_candidates.id ON DELETE RESTRICT` |
| `category` | `VARCHAR(50)` | NO | `CHECK IN ('QUALITY_CHECK_DOSSIER','COMMITTEE_REVIEW_MINUTES','PLAGIARISM_REPORT','DEAN_SUPPORTING','VC_EOFFICE_PROOF','THESIS_DISPATCH_PROOF','EXPERT_DISPATCH_PROOF','EXPERT_REPORT','REPLACED_EXPERT_LATE_REPORT','DIRECTIVE_ATTACHMENT','VIVA_SUPPORTING','OTHER')` |
| `document_group_key` | `VARCHAR(120)` | NO | Logical slot key (e.g., `qc_dossier`, `committee_minutes:cycle1`, `vc_proof:round1`, `expert_report:slot1:seq1`) |
| `version_number` | `INTEGER` | NO | `CHECK (version_number >= 1)` |
| `is_current` | `BOOLEAN` | NO | `DEFAULT TRUE` |
| `replaces_document_id` | `UUID` | YES | `FK sama_phd_documents.id ON DELETE RESTRICT` |
| `title` | `VARCHAR(255)` | NO | |
| `original_filename` / `stored_filename` | `VARCHAR(255)` | NO | |
| `storage_key` | `VARCHAR(512)` | NO | `UNIQUE`; must start with `sama_veda/phd/{candidate_id}/` |
| `mime_type` | `VARCHAR(120)` | NO | Magic-byte validated |
| `file_size_bytes` | `BIGINT` | NO | `CHECK (file_size_bytes > 0)` |
| `sha256_checksum` | `CHAR(64)` | NO | |
| `uploaded_by_user_id` | `UUID` | NO | `FK users.id ON DELETE RESTRICT` |
| `uploaded_by_role_snapshot` | `VARCHAR(60)` | NO | |
| `is_archived` | `BOOLEAN` | NO | `DEFAULT FALSE` |
| `archived_reason` | `TEXT` | YES | |
| `created_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

- **Unique Constraints & Partial Indexes (Correction C):**
  - `uq_sama_phd_doc_storage_key (storage_key)`
  - `uq_sama_phd_doc_group_ver (candidate_id, document_group_key, version_number)`
  - **`uq_sama_phd_doc_one_current_per_group` (Partial Unique Index):** `ON sama_phd_documents (candidate_id, document_group_key) WHERE is_current = TRUE` — enforces at PostgreSQL level that at most **one** current version exists per candidate & logical document group while retaining all older versions for audit & download.
  - `ix_sama_phd_doc_cat_curr (candidate_id, category, is_current)`

### Table 6: `sama_phd_committee_reviews`
- Columns: `id` (PK), `candidate_id` (`FK RESTRICT`), `review_cycle_number INTEGER NOT NULL CHECK (>=1)`, `committee_name VARCHAR(200) NOT NULL`, `meeting_date DATE NOT NULL`, `committee_members_json JSONB NOT NULL`, `review_outcome VARCHAR(50) NOT NULL CHECK IN ('RECOMMENDED','RECOMMENDED_WITH_MODIFICATIONS','DEFERRED','NOT_RECOMMENDED')`, `remarks TEXT NOT NULL`, `supporting_document_id UUID NULL FK sama_phd_documents.id RESTRICT` *(governed by **[P1-A]**)*, `recorded_by_user_id UUID NOT NULL FK users.id RESTRICT`, `created_at`, `updated_at`.
- Unique: `uq_sama_phd_comm_cycle (candidate_id, review_cycle_number)`.

### Table 7: `sama_phd_step1_approvals`
- Columns: `id` (PK), `candidate_id` (`FK RESTRICT`), `round_number INTEGER NOT NULL CHECK (>=1)`, `committee_review_id UUID NOT NULL FK sama_phd_committee_reviews.id RESTRICT`, `submitted_by_user_id UUID NOT NULL FK users.id RESTRICT`, `submitted_by_authority_id UUID NULL FK nivaran_authorities.id RESTRICT`, `submission_remarks TEXT NULL`, `submitted_at TIMESTAMPTZ NOT NULL`, `decision VARCHAR(30) NOT NULL DEFAULT 'PENDING' CHECK IN ('PENDING','APPROVED','RETURNED','REJECTED')`, `decided_by_user_id UUID NULL FK users.id RESTRICT`, `decided_by_authority_id UUID NULL FK nivaran_authorities.id RESTRICT`, `decided_by_name_snapshot VARCHAR(180) NULL`, `decision_remarks TEXT NULL`, `decided_at TIMESTAMPTZ NULL`.
- Constraints: `uq_sama_phd_step1_round (candidate_id, round_number)`; partial unique index `uq_sama_phd_step1_one_pending (candidate_id) WHERE decision = 'PENDING'`.

### Table 8: `sama_phd_vc_eoffice_records` *(Revised for Multi-Round History — Correction A)*
**Purpose:** Tracks every VC e-Office submission, return, rejection, and approval round chronologically without ever overwriting previous e-Office rounds.

| Column | Type | Null | Constraints / Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | PK |
| `candidate_id` | `UUID` | NO | `FK sama_phd_candidates.id ON DELETE RESTRICT` *(no longer 1:1 UNIQUE)* |
| `eoffice_round_number` | `INTEGER` | NO | `CHECK (eoffice_round_number >= 1)` |
| `is_current` | `BOOLEAN` | NO | `DEFAULT TRUE` |
| `step1_approval_id` | `UUID` | NO | `FK sama_phd_step1_approvals.id ON DELETE RESTRICT` |
| `eoffice_file_number` | `VARCHAR(120)` | NO | Mandatory on every e-Office round |
| `sent_to_vc_date` | `DATE` | NO | |
| `vc_status` | `VARCHAR(30)` | NO | `CHECK IN ('VC_EOFFICE_PENDING','VC_APPROVED','VC_RETURNED','VC_REJECTED')` |
| `vc_decision_date` | `DATE` | YES | Required when `vc_status IN ('VC_APPROVED','VC_RETURNED','VC_REJECTED')` |
| `remarks` | `TEXT` | YES | |
| `proof_document_id` | `UUID` | YES | `FK sama_phd_documents.id ON DELETE RESTRICT` *(mandatory when `VC_APPROVED`)* |
| `recorded_by_user_id` | `UUID` | NO | `FK users.id ON DELETE RESTRICT` |
| `recorded_by_role_snapshot` | `VARCHAR(60)` | NO | |
| `recorded_by_name_snapshot` | `VARCHAR(180)` | NO | |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

- **Unique Constraints & Indexes:**
  - `uq_sama_phd_vce_round (candidate_id, eoffice_round_number)`
  - Partial unique index `uq_sama_phd_vce_one_current ON sama_phd_vc_eoffice_records (candidate_id) WHERE is_current = TRUE`
  - `CHECK ((vc_status = 'VC_EOFFICE_PENDING') OR (vc_decision_date IS NOT NULL))`

### Table 9: `sama_phd_expert_assignments`
- Columns: `id` (PK), `candidate_id` (`FK RESTRICT`), `slot_number SMALLINT NOT NULL CHECK IN (1,2,3)`, `assignment_sequence INTEGER NOT NULL CHECK (>=1)`, `is_current BOOLEAN NOT NULL DEFAULT TRUE`, `expert_name VARCHAR(200) NOT NULL`, `expert_designation VARCHAR(150) NULL`, `expert_institution VARCHAR(255) NOT NULL`, `expert_email VARCHAR(255) NOT NULL`, `expert_phone VARCHAR(30) NULL`, `expert_specialization VARCHAR(200) NULL`, `expert_category VARCHAR(30) NULL`, `dispatch_date DATE NOT NULL`, `dispatch_reference VARCHAR(150) NULL`, `dispatch_document_id UUID NULL FK sama_phd_documents.id RESTRICT`, `assigned_by_user_id UUID NOT NULL FK users.id RESTRICT`, `assigned_at TIMESTAMPTZ NOT NULL`, `replaced_at TIMESTAMPTZ NULL`, `replaced_by_user_id UUID NULL FK users.id RESTRICT`, `replacement_reason TEXT NULL`, `replaced_by_assignment_id UUID NULL FK sama_phd_expert_assignments.id RESTRICT`.
- Constraints & Indexes:
  - `uq_sama_phd_exp_slot_seq (candidate_id, slot_number, assignment_sequence)`
  - **`uq_sama_phd_exp_cand_id (candidate_id, id)`** *(supports composite FK from `sama_phd_viva_schedules`!)*
  - Partial unique index `uq_sama_phd_exp_one_current_per_slot ON sama_phd_expert_assignments (candidate_id, slot_number) WHERE is_current = TRUE`
  - `CHECK ((is_current = TRUE AND replaced_at IS NULL) OR (is_current = FALSE AND replaced_at IS NOT NULL))`

### Table 10: `sama_phd_expert_evaluations`
- Columns: `id` (PK), `candidate_id` (`FK RESTRICT`), `expert_assignment_id UUID UNIQUE FK sama_phd_expert_assignments.id RESTRICT`, `report_status VARCHAR(40) NOT NULL DEFAULT 'PENDING' CHECK IN ('PENDING','RECEIVED','SUPERSEDED_BY_REPLACEMENT')`, `report_version INTEGER NOT NULL DEFAULT 0`, `report_received_date DATE NULL`, `recommendation VARCHAR(50) NULL`, `remarks TEXT NULL`, `last_correction_reason TEXT NULL`, `report_document_id UUID NULL FK sama_phd_documents.id RESTRICT`, `recorded_by_user_id UUID NULL FK users.id RESTRICT`, `recorded_at TIMESTAMPTZ NULL`, `superseded_at TIMESTAMPTZ NULL`, **Late Archive Fields (`P1-D`):** `late_report_received_date DATE NULL`, `late_report_document_id UUID NULL FK sama_phd_documents.id RESTRICT`, `late_report_remarks TEXT NULL`, `late_report_recorded_by_user_id UUID NULL FK users.id RESTRICT`, `late_report_recorded_at TIMESTAMPTZ NULL`, `created_at`, `updated_at`.
- Indexes: `ix_sama_phd_eval_pending (report_status, candidate_id) WHERE report_status = 'PENDING'`.

### Table 11 & Table 12: `sama_phd_reminder_events` & `sama_phd_reminder_attempts` *(Correction B)*
**Purpose:** Cleanly separates daily overdue reminder **event identity** (one logical obligation per overdue active evaluation per IST calendar date) from **delivery/retry attempts** (supporting transient failures and temporarily inactive/unassigned Assistant Deans without fabricated recipient IDs).

#### Table 11: `sama_phd_reminder_events`
| Column | Type | Null | Constraints / Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | PK |
| `candidate_id` | `UUID` | NO | `FK sama_phd_candidates.id ON DELETE RESTRICT` |
| `expert_assignment_id` | `UUID` | NO | `FK sama_phd_expert_assignments.id ON DELETE RESTRICT` |
| `evaluation_id` | `UUID` | NO | `FK sama_phd_expert_evaluations.id ON DELETE RESTRICT` |
| `reminder_date_ist` | `DATE` | NO | Calendar date in `Asia/Kolkata` |
| `baseline_policy_used` | `VARCHAR(40)` | NO | `CHECK IN ('INITIAL_THESIS_SENT_DATE','REPLACEMENT_THESIS_SENT_DATE','REPLACEMENT_EXPERT_DISPATCH_DATE')` |
| `baseline_date` | `DATE` | NO | Exact `DATE` used |
| `days_pending_at_event` | `INTEGER` | NO | `CHECK (days_pending_at_event > 15)` |
| `subject_id_snapshot` | `UUID` | NO | `FK nivaran_subjects.id ON DELETE RESTRICT` |
| `cluster_id_snapshot` | `UUID` | YES | `FK nivaran_subject_clusters.id ON DELETE RESTRICT` *(nullable if subject unassigned)* |
| `event_status` | `VARCHAR(30)` | NO | `CHECK IN ('PENDING_DISPATCH','DISPATCHED','FAILED_NEEDS_RETRY','BLOCKED_UNROUTABLE')` |
| `resolved_recipient_authority_id` | `UUID` | YES | `FK nivaran_authorities.id ON DELETE RESTRICT` *(nullable until resolved active!)* |
| `resolved_recipient_user_id` | `UUID` | YES | `FK users.id ON DELETE RESTRICT` *(nullable until resolved active!)* |
| `final_notification_id` | `UUID` | YES | `FK notifications.id ON DELETE SET NULL` |
| `attempt_count` | `INTEGER` | NO | `DEFAULT 0` |
| `last_attempt_at` | `TIMESTAMPTZ` | YES | |
| `dispatched_at` | `TIMESTAMPTZ` | YES | |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

- **Unique & Partial Indexes:**
  - `uq_sama_phd_rem_evt_eval_date (evaluation_id, reminder_date_ist)` — ensures max 1 reminder obligation per evaluation per IST day.
  - `ix_sama_phd_rem_evt_retryable (reminder_date_ist, event_status) WHERE event_status IN ('PENDING_DISPATCH','FAILED_NEEDS_RETRY','BLOCKED_UNROUTABLE')`.

#### Table 12: `sama_phd_reminder_attempts`
| Column | Type | Null | Constraints / Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | PK |
| `reminder_event_id` | `UUID` | NO | `FK sama_phd_reminder_events.id ON DELETE RESTRICT` |
| `attempt_number` | `INTEGER` | NO | `CHECK (attempt_number >= 1)` |
| `attempt_outcome` | `VARCHAR(40)` | NO | `CHECK IN ('DISPATCHED_IN_APP_AND_EMAIL','DISPATCHED_IN_APP_EMAIL_SKIPPED_PREF','BLOCKED_UNASSIGNED_CLUSTER','BLOCKED_INACTIVE_AUTHORITY','BLOCKED_INACTIVE_USER','NOTIFICATION_ENGINE_ERROR')` |
| `resolved_authority_id` | `UUID` | YES | `FK nivaran_authorities.id ON DELETE RESTRICT` *(NULL if unassigned — never fabricated!)* |
| `resolved_user_id` | `UUID` | YES | `FK users.id ON DELETE RESTRICT` *(NULL if unassigned — never fabricated!)* |
| `recipient_name_snapshot` | `VARCHAR(180)` | YES | |
| `recipient_email_snapshot` | `VARCHAR(255)` | YES | |
| `notification_id` | `UUID` | YES | `FK notifications.id ON DELETE SET NULL` |
| `email_outbox_id` | `UUID` | YES | `FK email_outbox.id ON DELETE SET NULL` |
| `error_detail` | `VARCHAR(500)` | YES | |
| `attempted_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

- **Unique Index:** `uq_sama_phd_rem_att_num (reminder_event_id, attempt_number)`.

### Table 13 & Table 14: `sama_phd_directives` & `sama_phd_directive_messages`
- `sama_phd_directives`: `id` (PK), `directive_code UNIQUE`, `candidate_id FK RESTRICT`, `subject_title`, `priority CHECK IN ('NORMAL','HIGH','URGENT')`, `status CHECK IN ('OPEN','RESPONDED','UNDER_REVIEW','CLOSED')`, `initiated_by_user_id`, `initiated_by_authority_id`, `initiated_by_name_snapshot`, `target_authority_id_snapshot NULL`, `target_name_snapshot NULL`, `last_activity_at`, `closed_at`, `closed_by_user_id`, `closure_remarks`, `created_at`, `updated_at`.
- `sama_phd_directive_messages`: `id` (PK), `directive_id FK RESTRICT`, `sequence_no INTEGER CHECK (>=1)`, `message_type CHECK IN ('DIRECTIVE_ISSUED','ASSISTANT_DEAN_RESPONSE','DEAN_FOLLOWUP','DIRECTIVE_CLOSED')`, `sender_user_id`, `sender_authority_id`, `sender_role_snapshot`, `sender_name_snapshot`, `body`, `attachment_document_id FK sama_phd_documents.id RESTRICT NULL`, `created_at`. Unique `(directive_id, sequence_no)`.

### Table 15: `sama_phd_viva_schedules` *(Revised with Composite FK & Reschedule History — Corrections D & J)*
**Purpose:** Records VIVA expert selection (1 of candidate's 3 active experts) & scheduled date triggering `CLOSED`, preserving prior date rows if `PBD-03` permits rescheduling.

| Column | Type | Null | Constraints / Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | PK |
| `candidate_id` | `UUID` | NO | `FK sama_phd_candidates.id ON DELETE RESTRICT` |
| `reschedule_sequence` | `INTEGER` | NO | `DEFAULT 1 CHECK (reschedule_sequence >= 1)` |
| `is_current` | `BOOLEAN` | NO | `DEFAULT TRUE` |
| `previous_schedule_id` | `UUID` | YES | `FK sama_phd_viva_schedules.id ON DELETE RESTRICT` |
| `selected_expert_assignment_id` | `UUID` | NO | `FK sama_phd_expert_assignments.id ON DELETE RESTRICT` |
| `selected_expert_name_snapshot` | `VARCHAR(200)` | NO | |
| `selected_expert_institution_snapshot` | `VARCHAR(255)` | NO | |
| `viva_date` | `DATE` | NO | `>= max(3 report dates)` & `>= today_ist()` at schedule time |
| `viva_venue_or_mode` | `VARCHAR(200)` | YES | |
| `remarks` | `TEXT` | YES | |
| `change_reason` | `TEXT` | YES | Mandatory when `reschedule_sequence > 1` (`PBD-03`) |
| `supporting_document_id` | `UUID` | YES | `FK sama_phd_documents.id ON DELETE RESTRICT` |
| `all_three_reports_verified` | `BOOLEAN` | NO | `CHECK (all_three_reports_verified = TRUE)` |
| `scheduled_by_user_id` | `UUID` | NO | `FK users.id ON DELETE RESTRICT` |
| `scheduled_by_role_snapshot` | `VARCHAR(60)` | NO | |
| `scheduled_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |

- **Database-Enforced vs. Service-Layer Invariants:**
  - **DB-Enforced:**
    - `uq_sama_phd_viva_cand_seq (candidate_id, reschedule_sequence)`
    - Partial unique index `uq_sama_phd_viva_one_current ON sama_phd_viva_schedules (candidate_id) WHERE is_current = TRUE`
    - **Composite Foreign Key:** `FOREIGN KEY (candidate_id, selected_expert_assignment_id) REFERENCES sama_phd_expert_assignments (candidate_id, id) ON DELETE RESTRICT` (guarantees DB-level match between VIVA expert and candidate!)
    - `CHECK (all_three_reports_verified = TRUE)` & `CHECK (reschedule_sequence = 1 OR change_reason IS NOT NULL)`
  - **Service-Layer Transactional (`SELECT ... FOR UPDATE`):**
    - Locks candidate row + 3 current `sama_phd_expert_assignments` + 3 `sama_phd_expert_evaluations` before scheduling; verifies `selected_expert.is_current == True`, 3/3 active evaluations have `report_status == 'RECEIVED'` and `report_document_id IS NOT NULL`, and `viva_date >= today_ist()`.
