# P1R3 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Relational Database Design

**Document:** `P1R3_PhD_Database_Design.md`  
**Revision:** `R3` (Verifies & fixes `UNIQUE(candidate_id, id)` targets on ALL composite FKs including `sama_phd_viva_schedules`, separates `initiation_remarks` vs `decision_remarks` on VC e-Office rounds, enforces `UNIQUE(candidate_id, eoffice_round_number)`, adds `P1-C` explicit withdrawal/cancellation columns, adds `PBD-08` Option C `sama_phd_viva_date_override_requests` table, and audits nullable composite FK semantics)  
**Phase:** Design-Only Specification (Zero Migrations/Tables Created)  
**Database Engine:** PostgreSQL (SQLAlchemy 2.x + Alembic; session timezone `Asia/Kolkata`)  
**Namespace:** `sama_phd_*` (`16` core tables + `1` conditional table for `PBD-08` Option C; zero collisions against `103` existing tables at head `8b29c54e1039`)  
**Date:** 2026-12-03 (IST)

---

## 1. Composite Foreign Key & Referenced Unique Constraint Verification (`R3-01` & Sec. 4)

Every composite foreign key `(candidate_id, ref_id)` in this design has been verified against an explicit `UNIQUE (candidate_id, id)` (or `PRIMARY KEY` / `UNIQUE`) constraint with matching column order and `UUID` data types:

| Referencing Table | Composite FK Columns | Referenced Parent Table | Exact Referenced Unique Constraint (`parent(col1, col2)`) | Nullability & PostgreSQL `MATCH SIMPLE` Semantics |
| :--- | :--- | :--- | :--- | :--- |
| `sama_phd_candidates` | `(id, thesis_dispatch_document_id)` | `sama_phd_documents` | `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` | `id` NOT NULL; nullable doc ref -> checked iff non-null (`use_alter=True`) |
| `sama_phd_documents` | `(candidate_id, replaces_document_id)` | `sama_phd_documents` | `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` | Nullable -> checked iff non-null; paired with `CHECK ((version_number = 1 AND replaces_document_id IS NULL) OR (version_number > 1 AND replaces_document_id IS NOT NULL))` |
| `sama_phd_committee_reviews` | `(candidate_id, supporting_document_id)` | `sama_phd_documents` | `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` | Nullable (required if `P1-A`=A) -> checked iff non-null |
| `sama_phd_step1_approvals` | `(candidate_id, committee_review_id)` | `sama_phd_committee_reviews` | `uq_sama_phd_comm_cand_id UNIQUE (candidate_id, id)` | Both NOT NULL -> always strictly enforced |
| `sama_phd_vc_eoffice_records` | `(candidate_id, step1_approval_id)` | `sama_phd_step1_approvals` | `uq_sama_phd_step1_cand_id UNIQUE (candidate_id, id)` | Both NOT NULL -> always strictly enforced |
| `sama_phd_vc_eoffice_records` | `(candidate_id, proof_document_id)` | `sama_phd_documents` | `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` | Nullable (`NULL` while pending; NOT NULL when `VC_APPROVED` enforced via `CHECK`) |
| `sama_phd_expert_assignments` | `(candidate_id, dispatch_document_id)` | `sama_phd_documents` | `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` | Nullable -> checked iff non-null |
| `sama_phd_expert_assignments` | `(candidate_id, replaced_by_assignment_id)` | `sama_phd_expert_assignments` | `uq_sama_phd_exp_cand_id UNIQUE (candidate_id, id)` | Nullable -> checked iff non-null; paired with `CHECK` on `is_current` |
| `sama_phd_expert_evaluations` | `(candidate_id, expert_assignment_id)` | `sama_phd_expert_assignments` | `uq_sama_phd_exp_cand_id UNIQUE (candidate_id, id)` | Both NOT NULL + `UNIQUE (expert_assignment_id)` -> strict 1:1 same-candidate link |
| `sama_phd_expert_evaluations` | `(candidate_id, report_document_id)` | `sama_phd_documents` | `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` | Nullable (`NULL` while `PENDING`; checked iff non-null) |
| `sama_phd_expert_evaluations` | `(candidate_id, late_report_document_id)` | `sama_phd_documents` | `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` | Nullable (`P1-D`; checked iff non-null) |
| `sama_phd_reminder_events` | `(candidate_id, expert_assignment_id)` | `sama_phd_expert_assignments` | `uq_sama_phd_exp_cand_id UNIQUE (candidate_id, id)` | Both NOT NULL -> always strictly enforced |
| `sama_phd_reminder_events` | `(candidate_id, evaluation_id)` | `sama_phd_expert_evaluations` | `uq_sama_phd_eval_cand_id UNIQUE (candidate_id, id)` | Both NOT NULL -> always strictly enforced |
| `sama_phd_directive_messages` | `(candidate_id, directive_id)` | `sama_phd_directives` | `uq_sama_phd_dir_cand_id UNIQUE (candidate_id, id)` | Both NOT NULL -> always strictly enforced |
| `sama_phd_directive_messages` | `(candidate_id, attachment_document_id)` | `sama_phd_documents` | `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` | Nullable -> checked iff non-null |
| `sama_phd_viva_schedules` | `(candidate_id, selected_expert_assignment_id)` | `sama_phd_expert_assignments` | `uq_sama_phd_exp_cand_id UNIQUE (candidate_id, id)` | Both NOT NULL -> always strictly enforced |
| `sama_phd_viva_schedules` | `(candidate_id, supporting_document_id)` | `sama_phd_documents` | `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` | Nullable -> checked iff non-null |
| **`sama_phd_viva_schedules`** *(R3-01)* | **`(candidate_id, previous_schedule_id)`** | **`sama_phd_viva_schedules`** | **`uq_sama_phd_viva_cand_id UNIQUE (candidate_id, id)`** *(Explicitly added in R3!)* | Nullable (`NULL` when `reschedule_sequence = 1`; enforced when `reschedule_sequence > 1` via `CHECK`) |
| `sama_phd_viva_schedules` *(R3-03)* | `(candidate_id, override_request_id)` | `sama_phd_viva_date_override_requests` | `uq_sama_phd_viva_ovr_cand_id UNIQUE (candidate_id, id)` | Nullable (`PBD-08` Option C conditional table; checked iff non-null) |

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    nivaran_subjects ||--o{ sama_phd_candidates : "subject_id (RESTRICT)"
    sama_phd_research_centres ||--o{ sama_phd_candidates : "research_centre_id (RESTRICT)"
    sama_phd_supervisors ||--o{ sama_phd_candidates : "supervisor_id (RESTRICT)"

    sama_phd_candidates ||--o{ sama_phd_candidate_stage_history : "stage and action events"
    sama_phd_candidates ||--o{ sama_phd_subject_correction_requests : "P1-C requests"
    sama_phd_candidates ||--o{ sama_phd_documents : "versioned vault"
    sama_phd_candidates ||--o{ sama_phd_committee_reviews : "QC reviews"
    sama_phd_candidates ||--o{ sama_phd_step1_approvals : "Dean rounds"
    sama_phd_candidates ||--o{ sama_phd_vc_eoffice_records : "VC rounds (UNIQUE cand, round)"
    sama_phd_candidates ||--o{ sama_phd_expert_assignments : "3 active slots + history"
    sama_phd_candidates ||--o{ sama_phd_viva_schedules : "VIVA schedule + reschedules"
    sama_phd_candidates ||--o{ sama_phd_viva_date_override_requests : "PBD-08 Option C overrides"
    sama_phd_candidates ||--o{ sama_phd_directives : "Dean directives"

    sama_phd_expert_assignments ||--|| sama_phd_expert_evaluations : "composite FK (cand, assign_id)"
    sama_phd_expert_evaluations ||--o{ sama_phd_reminder_events : "UNIQUE (eval_id, reminder_date_ist)"
    sama_phd_reminder_events ||--o{ sama_phd_reminder_attempts : "UNIQUE (event_id, attempt_num)"
    sama_phd_expert_assignments ||--o{ sama_phd_viva_schedules : "composite FK (cand, selected_id)"
    sama_phd_viva_date_override_requests ||--o{ sama_phd_viva_schedules : "composite FK (cand, override_id)"
    sama_phd_directives ||--o{ sama_phd_directive_messages : "composite FK (cand, directive_id)"
```

---

## 3. Revised & Verified Table Definitions (R3 Deltas & Full Core Constraints)

### Tables 1–7 (`research_centres`, `supervisors`, `candidates`, `stage_history`, `documents`, `committee_reviews`, `step1_approvals`)
- **`sama_phd_candidates`:** `13` canonical persisted `workflow_stage` values (`QC_DRAFT`, `SUBMITTED_TO_DEAN`, `RETURNED_BY_DEAN`, `REJECTED_BY_DEAN`, `DEAN_APPROVED`, `VC_EOFFICE_PENDING`, `VC_RETURNED`, `VC_REJECTED`, `VC_APPROVED`, `REPORTS_PENDING`, `READY_FOR_VIVA`, `CLOSED`, `CANCELLED`). No `THESIS_DISPATCHED` resting stage. Under `P1-E` Option B, `subject_cluster_id_snapshot` is nullable until mapped. Functional index `uq_sama_phd_cand_reg_no_norm` enforces uniqueness *(unless conditional `WHERE is_cancelled = FALSE` selected under `PBD-04`)*.
- **`sama_phd_documents`:** Includes `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)`, `uq_sama_phd_doc_group_ver UNIQUE (candidate_id, document_group_key, version_number)`, and partial unique index **`uq_sama_phd_doc_one_current_per_group ON sama_phd_documents (candidate_id, document_group_key) WHERE is_current = TRUE`**.
- **`sama_phd_committee_reviews` & `sama_phd_step1_approvals`:** Include `uq_sama_phd_comm_cand_id UNIQUE (candidate_id, id)` and `uq_sama_phd_step1_cand_id UNIQUE (candidate_id, id)`; partial index `uq_sama_phd_step1_one_pending (candidate_id) WHERE decision = 'PENDING'`.

### Table 8: `sama_phd_vc_eoffice_records` *(R3-02 & R3-09 Final Immutability Model)*

| Logical Group | Column | Type | Null | Mutability Rule |
| :--- | :--- | :--- | :--- | :--- |
| **1. Round Identity** | `id`, `candidate_id`, `eoffice_round_number`, `step1_approval_id` | `UUID` / `INT` | NO | **100% Immutable immediately on `INSERT`** |
| **2. Submission Details** | `eoffice_file_number` (`VARCHAR(120)`), `sent_to_vc_date` (`DATE`), `initiated_by_user_id`, `initiated_by_role_snapshot`, `initiated_by_name_snapshot`, `created_at` | `VARCHAR` / `DATE` / `UUID` / `TIMESTAMPTZ` | NO | **100% Immutable immediately on `INSERT`** |
| **3. Initiation Remarks** | **`initiation_remarks`** (`TEXT`) | `TEXT` | YES | **100% Immutable immediately on `INSERT`** *(separate from VC decision remarks!)* |
| **4. VC Decision Details** | `vc_status` (`VC_EOFFICE_PENDING`\|`VC_APPROVED`\|`VC_RETURNED`\|`VC_REJECTED`), `vc_decision_date` (`DATE`), **`decision_remarks`** (`TEXT`), `proof_document_id` (`UUID`), `decided_recorded_by_user_id`, `decided_recorded_by_role_snapshot`, `decided_recorded_by_name_snapshot`, `decided_recorded_at` (`TIMESTAMPTZ`) | See left | See below | **Write-Once:** Either `NULL`/`VC_EOFFICE_PENDING` on initiation and written **once** when finalized, OR populated atomically on single-step direct `INSERT` (`decided_recorded_at = created_at`). Once `vc_status != 'VC_EOFFICE_PENDING'`, **permanently frozen**! |
| **5. Current-Round Pointer** | `is_current` (`BOOLEAN`) | `BOOLEAN` | NO | Flips `TRUE -> FALSE` **only** when Round `N+1` starts after `VC_RETURNED` |

- **Constraints & Indexes on `sama_phd_vc_eoffice_records`:**
  - **`uq_sama_phd_vce_round`: `UNIQUE (candidate_id, eoffice_round_number)`** *(R3-09 mandatory constraint)*
  - **`uq_sama_phd_vce_one_current`:** Partial unique index `ON sama_phd_vc_eoffice_records (candidate_id) WHERE is_current = TRUE`
  - `CHECK (eoffice_round_number >= 1)`
  - `CHECK ((vc_status = 'VC_EOFFICE_PENDING' AND vc_decision_date IS NULL AND decided_recorded_at IS NULL) OR (vc_status IN ('VC_APPROVED','VC_RETURNED','VC_REJECTED') AND vc_decision_date IS NOT NULL AND decided_recorded_at IS NOT NULL))`
  - `CHECK ((vc_status != 'VC_APPROVED') OR (proof_document_id IS NOT NULL))` *(DB guarantees `VC_APPROVED` always carries a proof document!)*
  - Composite FKs: `(candidate_id, step1_approval_id)` and `(candidate_id, proof_document_id)`.

### Tables 9–14 (`expert_assignments`, `expert_evaluations`, `reminder_events`, `reminder_attempts`, `directives`, `directive_messages`)
- **`sama_phd_expert_assignments`:** `uq_sama_phd_exp_cand_id UNIQUE (candidate_id, id)`, `uq_sama_phd_exp_slot_seq UNIQUE (candidate_id, slot_number, assignment_sequence)`, and partial unique index `uq_sama_phd_exp_one_current_per_slot ON sama_phd_expert_assignments (candidate_id, slot_number) WHERE is_current = TRUE`.
- **`sama_phd_expert_evaluations`:** `uq_sama_phd_eval_cand_id UNIQUE (candidate_id, id)`, `UNIQUE (expert_assignment_id)`, `first_report_received_date` preserved alongside `report_received_date`, `late_report_*` archival columns (`P1-D`).
- **`sama_phd_reminder_events` & `sama_phd_reminder_attempts`:** `uq_sama_phd_rem_evt_eval_date UNIQUE (evaluation_id, reminder_date_ist)`, retryable partial index `ix_sama_phd_rem_evt_retryable`, nullable recipient FKs for `BLOCKED_UNROUTABLE`, `uq_sama_phd_rem_att_num UNIQUE (reminder_event_id, attempt_number)`.
- **`sama_phd_directives` & `sama_phd_directive_messages`:** `uq_sama_phd_dir_cand_id UNIQUE (candidate_id, id)` + composite FKs on messages & attachments.

### Table 15: `sama_phd_viva_schedules` *(R3-01 Verified)*
- **DB Constraints (Enforced by PostgreSQL):**
  - `PRIMARY KEY (id)`
  - **`uq_sama_phd_viva_cand_id UNIQUE (candidate_id, id)`** *(Explicit parent target for composite self-FK!)*
  - `uq_sama_phd_viva_cand_seq UNIQUE (candidate_id, reschedule_sequence)`
  - `uq_sama_phd_viva_one_current` partial unique index `ON sama_phd_viva_schedules (candidate_id) WHERE is_current = TRUE`
  - Composite FK `(candidate_id, selected_expert_assignment_id) REFERENCES sama_phd_expert_assignments (candidate_id, id) ON DELETE RESTRICT`
  - Composite FK `(candidate_id, supporting_document_id) REFERENCES sama_phd_documents (candidate_id, id) ON DELETE RESTRICT`
  - **Composite Self-FK:** `(candidate_id, previous_schedule_id) REFERENCES sama_phd_viva_schedules (candidate_id, id) ON DELETE RESTRICT`
  - Conditional Composite FK (`PBD-08` Option C): `(candidate_id, override_request_id) REFERENCES sama_phd_viva_date_override_requests (candidate_id, id) ON DELETE RESTRICT`
  - `CHECK (all_three_reports_verified = TRUE)` *(attestation flag only)*
  - `CHECK ((reschedule_sequence = 1 AND previous_schedule_id IS NULL) OR (reschedule_sequence > 1 AND previous_schedule_id IS NOT NULL AND change_reason IS NOT NULL))`
  - Optional column `backdate_reason TEXT NULL` (used if `PBD-08` Option B is approved).
- **Transactional Service-Layer Invariants (`SELECT ... FOR UPDATE`):** Locks candidate row + 3 active `expert_assignments` + 3 `expert_evaluations`; verifies `len == 3`, slots `{1,2,3}`, all 3 `report_status == 'RECEIVED'` with valid `report_document_id`, `selected_expert.is_current == True`, and `viva_date` rules per **`PBD-08`**.

### Table 16: `sama_phd_subject_correction_requests` *(`P1-C` + `R3-06` Cancellation)*
- Core fields from R2 **plus explicit cancellation tracking (`R3-06`)**:
  - `cancelled_by_user_id UUID NULL FK users.id ON DELETE RESTRICT`
  - `cancelled_by_role_snapshot VARCHAR(40) NULL`
  - `cancellation_reason TEXT NULL`
  - `cancelled_at TIMESTAMPTZ NULL`
- Constraints:
  - `status CHECK IN ('PENDING_DEAN_APPROVAL','APPROVED','REJECTED','CANCELLED')`
  - Partial unique index `uq_sama_phd_subj_corr_one_pending ON sama_phd_subject_correction_requests (candidate_id) WHERE status = 'PENDING_DEAN_APPROVAL'`
  - `CHECK ((status != 'CANCELLED') OR (cancellation_reason IS NOT NULL AND cancelled_at IS NOT NULL AND cancelled_by_user_id IS NOT NULL))`

### Table 17 (Conditional — Included Iff `PBD-08` Option C Approved): `sama_phd_viva_date_override_requests` *(`R3-03`)*
**Purpose:** Supports Manager-requested, Dean-approved override for scheduling or rescheduling a VIVA with `viva_date < today_ist()`.

| Column | Type | Null | Constraints / Notes |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | NO | PK |
| `candidate_id` | `UUID` | NO | `FK sama_phd_candidates.id ON DELETE RESTRICT` |
| `request_context` | `VARCHAR(30)` | NO | `CHECK IN ('INITIAL_SCHEDULE','RESCHEDULE')` |
| `proposed_viva_date` | `DATE` | NO | Must satisfy `< today_ist()` and `>= max(3 report_received_dates)` |
| `override_reason` | `TEXT` | NO | `length(trim(override_reason)) >= 10` |
| `status` | `VARCHAR(30)` | NO | `CHECK IN ('PENDING_DEAN_APPROVAL','APPROVED','REJECTED','CONSUMED','WITHDRAWN')` |
| `requested_by_user_id` | `UUID` | NO | `FK users.id ON DELETE RESTRICT` |
| `requested_at` | `TIMESTAMPTZ` | NO | `DEFAULT now()` |
| `decided_by_user_id` / `decided_by_authority_id` | `UUID` | YES | `FK users.id` / `nivaran_authorities.id ON DELETE RESTRICT` |
| `decision_remarks` | `TEXT` | YES | Mandatory when `APPROVED` or `REJECTED` |
| `decided_at` | `TIMESTAMPTZ` | YES | |
| `consumed_by_viva_schedule_id` | `UUID` | YES | `FK sama_phd_viva_schedules.id ON DELETE RESTRICT` *(use_alter)* |
| `consumed_at` | `TIMESTAMPTZ` | YES | |

- **Constraints:** `uq_sama_phd_viva_ovr_cand_id UNIQUE (candidate_id, id)`; partial unique index `uq_sama_phd_viva_ovr_one_pending ON sama_phd_viva_date_override_requests (candidate_id) WHERE status = 'PENDING_DEAN_APPROVAL'`.
