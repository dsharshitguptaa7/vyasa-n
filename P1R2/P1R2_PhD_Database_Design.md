# P1R2 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Relational Database Design

**Document:** `P1R2_PhD_Database_Design.md`  
**Revision:** `R2` (Supersedes P1 & P1R1; adds `sama_phd_subject_correction_requests` Table 16, PostgreSQL composite same-candidate FKs across all candidate-owned references, VC e-Office creation-vs-outcome field immutability, `first_report_received_date` preservation, and `THESIS_DISPATCHED` reconciled as milestone event)  
**Phase:** Design-Only Specification (Zero Migrations/Tables Created)  
**Database Engine:** PostgreSQL (SQLAlchemy 2.x + Alembic; session timezone `Asia/Kolkata`)  
**Namespace:** `sama_phd_*` (`16` cohesive tables; zero collisions against existing `103` tables at head `8b29c54e1039`)  
**Date:** 2026-12-03 (IST)

---

## 1. Key R2 Structural Upgrades

1. **Same-Candidate Composite Foreign Keys Across All Related Tables (Issue J):**
   Simple single-column FKs (e.g., `supporting_document_id -> sama_phd_documents(id)`) do NOT prevent row A from referencing candidate B's document or expert. In R2, parent tables expose `UNIQUE (candidate_id, id)`, and child/peer tables declare PostgreSQL **composite `MATCH SIMPLE` foreign keys** `(candidate_id, <ref>_id) REFERENCES parent (candidate_id, id) ON DELETE RESTRICT`:
   - In PostgreSQL `MATCH SIMPLE`, if the nullable ref column (`supporting_document_id`, `proof_document_id`, `dispatch_document_id`, `attachment_document_id`, etc.) is `NULL`, the composite FK allows `NULL`; whenever non-null, PostgreSQL guarantees `ref.candidate_id == row.candidate_id` **at the database engine level**!
   - Non-null FKs (`committee_review_id`, `step1_approval_id`, `expert_assignment_id`, `selected_expert_assignment_id`, `evaluation_id`, `directive_id`) enforce exact same-candidate ownership unconditionally in PostgreSQL.
2. **Post-Dispatch Subject Correction Registry (`sama_phd_subject_correction_requests` — Table 16, Issue B / `P1-C`):** Preserves original `subject_id`, `subject_name_snapshot`, `subject_cluster_id_snapshot`, and `original_assistant_dean_authority_id_snapshot` cleanly alongside Manager request and Dean decision audit trail.
3. **VC e-Office Field-Level Mutability Clarification (`sama_phd_vc_eoffice_records`, Issue D):** Separates creation columns (100% immutable on insert) from one-time outcome columns (written once to finalize `VC_EOFFICE_PENDING` -> `VC_APPROVED | VC_RETURNED | VC_REJECTED`, after which 100% of the row is frozen forever).
4. **Canonical 13 Resting Workflow Stages (Issue E):** Removed `THESIS_DISPATCHED` from `sama_phd_candidates.workflow_stage` `CHECK` constraint (`13` resting stages); recorded instead in `sama_phd_candidate_stage_history.action_name = 'STEP2_THESIS_DISPATCHED'` (`STAGE_TRANSITION`: `VC_APPROVED -> REPORTS_PENDING`).
5. **Original Report Date Retention (Issue K & N):** Added `first_report_received_date DATE NULL` alongside `report_received_date DATE NULL` on `sama_phd_expert_evaluations` so corrected re-uploads never lose the initial receipt date.

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    nivaran_subjects ||--o{ sama_phd_candidates : "subject_id (RESTRICT)"
    sama_phd_research_centres ||--o{ sama_phd_candidates : "research_centre_id (RESTRICT)"
    sama_phd_supervisors ||--o{ sama_phd_candidates : "supervisor_id (RESTRICT)"

    sama_phd_candidates ||--o{ sama_phd_candidate_stage_history : "stage and milestone history"
    sama_phd_candidates ||--o{ sama_phd_subject_correction_requests : "post-dispatch subject corrections"
    sama_phd_candidates ||--o{ sama_phd_documents : "versioned private vault"
    sama_phd_candidates ||--o{ sama_phd_committee_reviews : "QC review cycles"
    sama_phd_candidates ||--o{ sama_phd_step1_approvals : "Dean approval rounds"
    sama_phd_candidates ||--o{ sama_phd_vc_eoffice_records : "multi-round e-Office records"
    sama_phd_candidates ||--o{ sama_phd_expert_assignments : "3 active slots + replaced history"
    sama_phd_candidates ||--o{ sama_phd_viva_schedules : "VIVA schedule + reschedules"
    sama_phd_candidates ||--o{ sama_phd_directives : "Dean directives"

    sama_phd_expert_assignments ||--|| sama_phd_expert_evaluations : "composite FK (candidate_id, assignment_id)"
    sama_phd_expert_evaluations ||--o{ sama_phd_reminder_events : "composite FK (candidate_id, evaluation_id)"
    sama_phd_reminder_events ||--o{ sama_phd_reminder_attempts : "delivery attempts + outbox link"
    sama_phd_expert_assignments ||--o{ sama_phd_viva_schedules : "composite FK (candidate_id, selected_expert_id)"

    sama_phd_directives ||--o{ sama_phd_directive_messages : "composite FK (candidate_id, directive_id)"
    sama_phd_documents ||--o{ sama_phd_directive_messages : "composite FK (candidate_id, attachment_doc_id)"
```

---

## 3. Master Tables & Composite Constraints (`16` Tables)

> **Global Conventions:** PK `id UUID DEFAULT gen_random_uuid()`, timestamps `TIMESTAMPTZ NOT NULL DEFAULT now()`, dates `DATE` (`Asia/Kolkata`), `ON DELETE RESTRICT` on domain/evidentiary FKs.

### Tables 1–2: `sama_phd_research_centres` & `sama_phd_supervisors`
- Unchanged from R1 (`uq_sama_phd_rc_name_norm`, `uq_sama_phd_rc_code_norm`, `uq_sama_phd_sup_code_norm`; optional FKs to `nivaran_subjects.id` and `sama_phd_research_centres.id`).

### Table 3: `sama_phd_candidates`
- Core fields identical to R1, with **R2 corrections**:
  - `workflow_stage CHECK IN ('QC_DRAFT','SUBMITTED_TO_DEAN','RETURNED_BY_DEAN','REJECTED_BY_DEAN','DEAN_APPROVED','VC_EOFFICE_PENDING','VC_RETURNED','VC_REJECTED','VC_APPROVED','REPORTS_PENDING','READY_FOR_VIVA','CLOSED','CANCELLED')` (`13` resting persisted states; `THESIS_DISPATCHED` is an event in Table 4!).
  - `step1_status CHECK IN ('NOT_SUBMITTED','SUBMITTED_TO_DEAN','RETURNED_BY_DEAN','REJECTED_BY_DEAN','DEAN_APPROVED','VC_EOFFICE_PENDING','VC_RETURNED','VC_REJECTED','VC_APPROVED')`.
  - `step2_status CHECK IN ('NOT_STARTED','REPORTS_IN_PROGRESS','READY_FOR_VIVA','VIVA_SCHEDULED')`.
  - **Composite Same-Candidate FK (Issue J):** `thesis_dispatch_document_id` enforced via `FOREIGN KEY (id, thesis_dispatch_document_id) REFERENCES sama_phd_documents (candidate_id, id) ON DELETE RESTRICT` (`use_alter=True`).
  - Normalized registration number unique index `uq_sama_phd_cand_reg_no_norm` (optional conditional `WHERE is_cancelled = FALSE` governed by **`PBD-04`**).

### Table 4: `sama_phd_candidate_stage_history`
- Tracks both transitions (`STAGE_TRANSITION`) and same-stage events (`SAME_STAGE_ACTION` / `ADMINISTRATIVE_LOG`), including `STEP2_THESIS_DISPATCHED` (`VC_APPROVED -> REPORTS_PENDING`), `PHD_POST_DISPATCH_SUBJECT_CORRECTED`, `PHD_REPLACED_EXPERT_LATE_REPORT_ARCHIVED`, `PHD_VIVA_RESCHEDULED`, `PHD_EXPERT_REPORT_CORRECTED`, and `PHD_REMINDER_EMAIL_PERMANENT_FAILURE`.

### Table 5: `sama_phd_documents`
- Includes **`uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)`** (target for all composite same-candidate FKs!).
- Includes **`uq_sama_phd_doc_one_current_per_group` (`UNIQUE (candidate_id, document_group_key) WHERE is_current = TRUE`)**, `uq_sama_phd_doc_group_ver (candidate_id, document_group_key, version_number)`, and composite self-FK `(candidate_id, replaces_document_id) REFERENCES sama_phd_documents (candidate_id, id) ON DELETE RESTRICT`.
- Categories include `'REPLACED_EXPERT_LATE_REPORT'` (`P1-D`).

### Table 6: `sama_phd_committee_reviews`
- Includes **`UNIQUE (candidate_id, id)`** (`uq_sama_phd_comm_cand_id`).
- Composite FK `(candidate_id, supporting_document_id) REFERENCES sama_phd_documents (candidate_id, id) ON DELETE RESTRICT`.
- Unique cycle `(candidate_id, review_cycle_number)`.

### Table 7: `sama_phd_step1_approvals`
- Includes **`UNIQUE (candidate_id, id)`** (`uq_sama_phd_step1_cand_id`).
- Composite FK **`(candidate_id, committee_review_id) REFERENCES sama_phd_committee_reviews (candidate_id, id) ON DELETE RESTRICT`**.
- Partial unique index `uq_sama_phd_step1_one_pending (candidate_id) WHERE decision = 'PENDING'`.

### Table 8: `sama_phd_vc_eoffice_records` *(Issue D Mutability & Composite FKs)*
**Purpose:** Multi-round VC e-Office history preserving every submission round and finalized outcome without overwrite.

| Column Group | Column | Mutability After Insert | Notes / Constraints |
| :--- | :--- | :--- | :--- |
| **Round Identity & Submission** | `id`, `candidate_id`, `eoffice_round_number`, `step1_approval_id`, `eoffice_file_number`, `sent_to_vc_date`, `initiated_by_user_id`, `initiated_by_role_snapshot`, `initiated_by_name_snapshot`, `created_at` | **IMMUTABLE FOREVER** *(100% locked on insert)* | Composite FK `(candidate_id, step1_approval_id) REFERENCES sama_phd_step1_approvals (candidate_id, id)` |
| **Round Active Pointer** | `is_current BOOLEAN` | Flipped `TRUE -> FALSE` **only** when a newer round `N+1` starts | Partial unique index `WHERE is_current = TRUE` |
| **VC Outcome Fields** | `vc_status` (`VC_EOFFICE_PENDING` \| `VC_APPROVED` \| `VC_RETURNED` \| `VC_REJECTED`), `vc_decision_date`, `remarks`, `proof_document_id`, `decided_recorded_by_user_id`, `decided_recorded_by_role_snapshot`, `decided_recorded_by_name_snapshot`, `decided_recorded_at` | **Write-Once Transition:** Editable **only** when `vc_status == 'VC_EOFFICE_PENDING' AND is_current == TRUE` -> frozen forever upon outcome! | Composite FK `(candidate_id, proof_document_id) REFERENCES sama_phd_documents (candidate_id, id)` |

- **No Generic `updated_at` Confusion:** Instead of an ambiguous `updated_at`, outcomes timestamp explicitly via `decided_recorded_at TIMESTAMPTZ NULL`, and any service update after `vc_status != 'VC_EOFFICE_PENDING'` is rejected (`409`).

### Table 9: `sama_phd_expert_assignments`
- Includes **`UNIQUE (candidate_id, id)`** (`uq_sama_phd_exp_cand_id`).
- Partial unique index `uq_sama_phd_exp_one_current_per_slot ON sama_phd_expert_assignments (candidate_id, slot_number) WHERE is_current = TRUE`.
- Composite FKs:
  - `(candidate_id, dispatch_document_id) REFERENCES sama_phd_documents (candidate_id, id) ON DELETE RESTRICT`
  - `(candidate_id, replaced_by_assignment_id) REFERENCES sama_phd_expert_assignments (candidate_id, id) ON DELETE RESTRICT`

### Table 10: `sama_phd_expert_evaluations`
- Includes **`UNIQUE (candidate_id, id)`** (`uq_sama_phd_eval_cand_id`) and `UNIQUE (expert_assignment_id)`.
- Added **`first_report_received_date DATE NULL`** alongside `report_received_date DATE NULL` so report corrections preserve original receipt date losslessly!
- Composite FKs:
  - **`(candidate_id, expert_assignment_id) REFERENCES sama_phd_expert_assignments (candidate_id, id) ON DELETE RESTRICT`**
  - `(candidate_id, report_document_id) REFERENCES sama_phd_documents (candidate_id, id) ON DELETE RESTRICT`
  - `(candidate_id, late_report_document_id) REFERENCES sama_phd_documents (candidate_id, id) ON DELETE RESTRICT` (`P1-D`)

### Tables 11–12: `sama_phd_reminder_events` & `sama_phd_reminder_attempts`
- `sama_phd_reminder_events`:
  - `UNIQUE (evaluation_id, reminder_date_ist)` (`uq_sama_phd_rem_evt_eval_date`)
  - Composite FKs: **`(candidate_id, expert_assignment_id)`** and **`(candidate_id, evaluation_id)`**!
  - Nullable `cluster_id_snapshot`, `resolved_recipient_authority_id`, `resolved_recipient_user_id` (zero fabricated recipients!).
  - `event_status CHECK IN ('PENDING_DISPATCH','DISPATCHED','FAILED_NEEDS_RETRY','BLOCKED_UNROUTABLE')`.
- `sama_phd_reminder_attempts`:
  - `UNIQUE (reminder_event_id, attempt_number)`.
  - `attempt_outcome CHECK IN ('DISPATCHED_IN_APP_AND_EMAIL','DISPATCHED_IN_APP_EMAIL_SKIPPED_PREF','BLOCKED_UNASSIGNED_CLUSTER','BLOCKED_INACTIVE_AUTHORITY','BLOCKED_INACTIVE_USER','NOTIFICATION_ENGINE_ERROR','MANUAL_EMAIL_RETRY_QUEUED')`.
  - Links `notification_id` (`SET NULL`) & `email_outbox_id` (`SET NULL`), enabling UI to surface `email_outbox.status == 'FAILED'` clearly.

### Tables 13–14: `sama_phd_directives` & `sama_phd_directive_messages`
- `sama_phd_directives` exposes **`UNIQUE (candidate_id, id)`** (`uq_sama_phd_dir_cand_id`).
- `sama_phd_directive_messages` carries non-null `candidate_id` (`NOT NULL FK sama_phd_candidates.id`) + two **composite FKs**:
  - **`(candidate_id, directive_id) REFERENCES sama_phd_directives (candidate_id, id) ON DELETE RESTRICT`**
  - **`(candidate_id, attachment_document_id) REFERENCES sama_phd_documents (candidate_id, id) ON DELETE RESTRICT`**

### Table 15: `sama_phd_viva_schedules` *(Issues D, I & J)*
- DB-Enforced Constraints:
  - Partial unique index `uq_sama_phd_viva_one_current ON sama_phd_viva_schedules (candidate_id) WHERE is_current = TRUE`
  - `uq_sama_phd_viva_cand_seq (candidate_id, reschedule_sequence)`
  - **Composite FK:** `(candidate_id, selected_expert_assignment_id) REFERENCES sama_phd_expert_assignments (candidate_id, id) ON DELETE RESTRICT`
  - **Composite FK:** `(candidate_id, supporting_document_id) REFERENCES sama_phd_documents (candidate_id, id) ON DELETE RESTRICT`
  - **Composite Self-FK:** `(candidate_id, previous_schedule_id) REFERENCES sama_phd_viva_schedules (candidate_id, id) ON DELETE RESTRICT`
  - `CHECK (all_three_reports_verified = TRUE)` *(attestation flag only; accompanied by mandatory service-layer `SELECT ... FOR UPDATE` verification of all 3 current slots)*.

### Table 16 (New in R2): `sama_phd_subject_correction_requests` *(Issue B / `P1-C`)*
**Purpose:** Formal Manager-requested, Dean-approved post-dispatch subject correction workflow preserving original subject & Assistant Dean snapshots.

| Column | Type | Null | Constraints / Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | PK |
| `candidate_id` | `UUID` | NO | `FK sama_phd_candidates.id ON DELETE RESTRICT` |
| `original_subject_id` | `UUID` | NO | `FK nivaran_subjects.id ON DELETE RESTRICT` *(preserved permanently)* |
| `original_subject_name_snapshot` | `VARCHAR(200)` | NO | |
| `original_cluster_id_snapshot` | `UUID` | YES | |
| `original_assistant_dean_authority_id_snapshot` | `UUID` | YES | |
| `requested_subject_id` | `UUID` | NO | `FK nivaran_subjects.id ON DELETE RESTRICT` |
| `requested_subject_name_snapshot` | `VARCHAR(200)` | NO | |
| `requested_cluster_id_snapshot` | `UUID` | YES | |
| `reason` | `TEXT` | NO | `length(trim(reason)) >= 10` |
| `status` | `VARCHAR(30)` | NO | `CHECK IN ('PENDING_DEAN_APPROVAL','APPROVED','REJECTED','CANCELLED')` |
| `requested_by_user_id` | `UUID` | NO | `FK users.id ON DELETE RESTRICT` |
| `requested_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |
| `decided_by_user_id` / `decided_by_authority_id` | `UUID` | YES | `FK users.id` / `nivaran_authorities.id ON DELETE RESTRICT` |
| `decision_remarks` | `TEXT` | YES | Mandatory on `APPROVED`/`REJECTED` |
| `decided_at` / `effective_from_at` | `TIMESTAMPTZ` | YES | Effective immediately upon `APPROVED` commit |

- **Constraint:** Partial unique index `uq_sama_phd_subj_corr_one_pending ON sama_phd_subject_correction_requests (candidate_id) WHERE status = 'PENDING_DEAN_APPROVAL'`.
