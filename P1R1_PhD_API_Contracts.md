# P1R1 — VYASAᴺ SAMIKSHA Ph.D. Process Management: REST API Contracts

**Document:** `P1R1_PhD_API_Contracts.md`  
**Revision:** `R1` (Reconciles Dean Queue/VC e-Office RBAC, multi-round VC e-Office responses, post-dispatch subject correction, report correction idempotency, late replaced-expert report archival, VIVA past-date/reschedule contracts, Reminder Event/Attempt history, and full 14-stage dashboard counts)  
**Base Prefix:** `/api/modules/sama-veda/phd` *(mounted on [sama_veda/router.py](file:///c:/Projects/VYASA/backend/app/modules/sama_veda/router.py))*  
**Envelope:** `ApiResponse[T]` ([response.py](file:///c:/Projects/VYASA/backend/app/schemas/response.py))  
**Date:** 2026-12-03 (IST)

---

## 1. Global Conventions & Error Codes

- **Auth & Role Guards (`sama_veda/phd/dependencies.py`):** Every endpoint checks `get_current_user` (`401`) + active `NivaranAuthority` / `vice_chancellor` role (`403`). `super_admin` without an authority role, `applicant`, and `sama_content_*` always receive `403`.
- **Scope (`assert_candidate_scope`):** Enforced for `ASSISTANT_DEAN` via live `Candidate.subject_id -> Subject.subject_cluster_id -> SubjectCluster.assistant_dean_id == actor.authority.id` (`403 PHD_SCOPE_FORBIDDEN`).
- **Concurrency:** Mutating endpoints accept `expected_version: int` and lock the `sama_phd_candidates` row via `SELECT ... FOR UPDATE` (`409 CONCURRENT_MODIFICATION`).
- **Standard Error Codes:** `PHD_REG_NO_DUPLICATE`, `PHD_ROUTING_INACTIVE_OR_UNASSIGNED`, `PHD_SCOPE_FORBIDDEN`, `PHD_SUBJECT_LOCKED_AFTER_DISPATCH`, `PHD_INVALID_STAGE_TRANSITION`, `PHD_PREREQUISITE_MISSING`, `PHD_ALL_REPORTS_NOT_RECEIVED`, `PHD_INVALID_VIVA_EXPERT`, `PHD_INVALID_VIVA_DATE`, `PHD_STORAGE_VALIDATION_FAILED`, `CONCURRENT_MODIFICATION`.

---

## 2. Lookups & Master Registries

- **`GET /subjects/routing-preview`** — Roles: `MANAGER | ASSISTANT_DEAN (scoped) | DEAN | VICE_CHANCELLOR`. Returns active `nivaran_subjects`, owning cluster, and live active Assistant Dean (`is_authority_active`, `is_user_active`, `is_routable`).
- **`GET /research-centres`**, **`POST /research-centres`** (`MANAGER`), **`PATCH /research-centres/{centre_id}`** (`MANAGER`).
- **`GET /supervisors`**, **`POST /supervisors`** (`MANAGER`), **`PATCH /supervisors/{supervisor_id}`** (`MANAGER`).

---

## 3. Candidate Dossier & Subject Correction Endpoints

### 3.1 Create Candidate
- **`POST /candidates`** — Role: `MANAGER`.
- **Validation:** Normalized registration number uniqueness (`409 PHD_REG_NO_DUPLICATE`), active `subject_id`, and active Assistant Dean routing rule per **`P1-E`** (`422 PHD_ROUTING_INACTIVE_OR_UNASSIGNED` if blocked).
- **Response (`201 Created`):** `PhdCandidateDetailOut` (`workflow_stage: "QC_DRAFT"`, `step1_status: "NOT_SUBMITTED"`, `step2_status: "NOT_STARTED"`).

### 3.2 Search & List Candidates
- **`GET /candidates`** — Roles: `MANAGER | ASSISTANT_DEAN (scoped) | DEAN | VICE_CHANCELLOR`.
- **Query Params:** `search`, `workflow_stage` (any of the 14 canonical stages), `step1_status`, `step2_status`, `subject_id`, `cluster_id`, `research_centre_id`, `admission_batch`, `overdue_only: bool`, `include_cancelled: bool`, `sort_by`, `sort_dir`, `page=1`, `page_size=20`.

### 3.3 Candidate Detail Dossier
- **`GET /candidates/{candidate_id}`** — Roles: `MANAGER | ASSISTANT_DEAN (scoped) | DEAN | VICE_CHANCELLOR`.
- **Response (`200 OK`):** Candidate fields, live `resolved_assistant_dean`, `committee_reviews[]`, `step1_approvals[]`, **`vc_eoffice_rounds[]`** (full multi-round history + `current_vc_eoffice_record`), `current_experts[]` (Slots 1–3 with `days_pending_ist` computed from `thesis_sent_date` for initial experts and per `PBD-01` for replaced experts), `historical_experts[]` (including any archival `late_report_*`), `viva_schedule_history[]` + `current_viva_schedule`, `directives[]`, `documents[]` (current + prior versions), and `stage_history[]` (with `event_category`).

### 3.4 Update Candidate Metadata (Pre-Dispatch Subject Lock)
- **`PATCH /candidates/{candidate_id}`** — Role: `MANAGER`.
- **Rules:**
  - Denied (`409`) in `SUBMITTED_TO_DEAN`, `CLOSED`, `CANCELLED`.
  - Updates `candidate_name`, `candidate_email`, `candidate_phone`, `research_centre_*`, `supervisor_*`, `co_supervisor_name`, `admission_batch`, `thesis_title`.
  - **`subject_id` Protection (Correction G):** Updating `subject_id` is allowed in `PATCH` **only** before Step 2 dispatch (`QC_DRAFT`, `RETURNED_BY_DEAN`, `DEAN_APPROVED`, `VC_EOFFICE_PENDING`, `VC_RETURNED`, `VC_APPROVED`) with mandatory `change_reason`; rejected (`409 PHD_SUBJECT_LOCKED_AFTER_DISPATCH`) in `REPORTS_PENDING` / `READY_FOR_VIVA`.

### 3.5 Post-Dispatch Candidate Subject Correction (`P1-C`)
- **`POST /candidates/{candidate_id}/subject-correction`**
- **Role:** **`P1-C`** (`DEAN` approval required / Manager-submitted + Dean-approved).
- **Request:** `{ new_subject_id: UUID, correction_reason: str (min 10 chars), expected_version: int }`.
- **Effects:** Validates `new_subject_id` active + active Assistant Dean, updates `subject_id` and `subject_name_snapshot`/`subject_cluster_id_snapshot`, records `SAME_STAGE_ACTION` in `sama_phd_candidate_stage_history` + `CentralAuditService`.

### 3.6 Cancel Candidate Case
- **`POST /candidates/{candidate_id}/cancel`** — Role: `MANAGER` (and `DEAN` concurrence post-Dean approval per **`PBD-04`**).
- **Request:** `{ reason: str (min 10 chars), expected_version?: int }` -> `workflow_stage: "CANCELLED"`.

---

## 4. Private Document Vault Endpoints (Single-Current Versioning)

- **`POST /candidates/{candidate_id}/documents`** *(Multipart)* — Roles: `MANAGER` (Step 1/2 docs), `DEAN` (`VC_EOFFICE_PROOF`, `DEAN_SUPPORTING`, `DIRECTIVE_ATTACHMENT`), `ASSISTANT_DEAN` (scoped, `DIRECTIVE_ATTACHMENT` on non-closed directive per `P1-B`).
  - Allowed only on non-closed/non-cancelled candidates (except `DIRECTIVE_ATTACHMENT` if `P1-B` enables open directive continuation).
  - Enforces single current version per `(candidate_id, document_group_key)` via row lock + `uq_sama_phd_doc_one_current_per_group` (`is_current = TRUE`). All prior versions retained privately (`is_current = FALSE`, `replaces_document_id`).
- **`GET /candidates/{candidate_id}/documents`** — Returns current + historical versions grouped by `document_group_key`.
- **`GET /documents/{document_id}/download`** — Roles: `MANAGER | ASSISTANT_DEAN (scoped) | DEAN | VICE_CHANCELLOR`. Streams via `FileResponse` + positive allowlist + `PHD_DOCUMENT_DOWNLOADED` audit.

---

## 5. Step 1 — Committee Review, Dean Approvals & Multi-Round VC e-Office

### 5.1 Committee Review
- **`POST /candidates/{candidate_id}/committee-reviews`** — Role: `MANAGER` (in `QC_DRAFT`, `RETURNED_BY_DEAN`, `VC_RETURNED`).

### 5.2 Submit Step 1 to Dean
- **`POST /candidates/{candidate_id}/step1/submit`** — Role: `MANAGER` (in `QC_DRAFT`, `RETURNED_BY_DEAN`, or `VC_RETURNED`).
- **Validation:** Requires `sama_phd_committee_reviews` record + `QUALITY_CHECK_DOSSIER` (plus separate `COMMITTEE_REVIEW_MINUTES` if required by **`P1-A`**).

### 5.3 Dean Approval Queue *(Reconciled Across RBAC & UI — Correction I)*
- **`GET /step1/dean-queue`**
- **Role:** **`DEAN | MANAGER (read-only) | VICE_CHANCELLOR (read-only)`**.
- **Query Params:** `decision` (`PENDING|APPROVED|RETURNED|REJECTED`), `vc_status` (`VC_EOFFICE_PENDING|VC_RETURNED|VC_REJECTED|VC_APPROVED`), `subject_id`, `search`, `page`, `page_size`.

### 5.4 Dean Decision
- **`POST /candidates/{candidate_id}/step1/dean-decision`** — Role: `DEAN`.
- **Request:** `{ decision: "APPROVED" | "RETURNED" | "REJECTED", remarks: str (min 5 chars), expected_version?: int }` -> transitions to `DEAN_APPROVED`, `RETURNED_BY_DEAN`, or `REJECTED_BY_DEAN`.

### 5.5 Multi-Round VC e-Office Tracking *(Corrections A & I)*
- **`GET /step1/vc-eoffice-queue`** — Roles: `MANAGER | DEAN | VICE_CHANCELLOR` (lists cases `DEAN_APPROVED` and all current/historical e-Office rounds).
- **`POST /candidates/{candidate_id}/step1/vc-eoffice`** *(Creates or updates the active VC e-Office round without overwriting prior rounds!)*
- **Role:** `MANAGER | DEAN` *(+ `VICE_CHANCELLOR` per **`PBD-02`**)*.
- **Request:** `{ action: "INITIATE_ROUND" | "RECORD_DECISION", vc_status: "VC_EOFFICE_PENDING" | "VC_APPROVED" | "VC_RETURNED" | "VC_REJECTED", eoffice_file_number: str, sent_to_vc_date: DATE, vc_decision_date?: DATE, remarks?: str, proof_document_id?: UUID, expected_version?: int }`.
- **Round Preservation Logic:**
  - From `DEAN_APPROVED` or `VC_RETURNED`: creates `eoffice_round_number = prev + 1` (`is_current = TRUE`, marking any previous `VC_RETURNED` round `is_current = FALSE`).
  - Updating an active `VC_EOFFICE_PENDING` round to `VC_APPROVED` / `VC_RETURNED` / `VC_REJECTED` updates the active `is_current = TRUE` row cleanly and sets `candidate.workflow_stage` & `candidate.step1_status` to **`VC_APPROVED`**, **`VC_RETURNED`** *(distinct from `RETURNED_BY_DEAN`)*, or **`VC_REJECTED`**.
  - `VC_APPROVED` strictly requires `eoffice_file_number`, `vc_decision_date >= sent_to_vc_date`, and `proof_document_id` (`VC_EOFFICE_PROOF`).

---

## 6. Step 2 — Dispatch, Experts, Reports, Late Reports, Reminders & VIVA

### 6.1 Initiate Step 2 Dispatch & 3 Experts
- **`POST /candidates/{candidate_id}/step2/dispatch`** — Role: `MANAGER`.
- **Validation:** `workflow_stage == 'VC_APPROVED'` (with `VC_EOFFICE_PROOF` verified), `thesis_sent_date >= vc_decision_date`, `dispatch_document_id` (`THESIS_DISPATCH_PROOF`), 3 distinct experts (`slot_number 1, 2, 3`). Atomically records `THESIS_DISPATCHED` -> `REPORTS_PENDING`.

### 6.2 Replace Expert
- **`POST /candidates/{candidate_id}/step2/experts/{slot_number}/replace`** — Role: `MANAGER`.
- **Validation:** `workflow_stage IN ('REPORTS_PENDING','READY_FOR_VIVA')`, mandatory `replacement_reason`, sets prior `is_current=False` & evaluation `SUPERSEDED_BY_REPLACEMENT`, inserts `assignment_sequence + 1` & new `PENDING` evaluation, ensures `workflow_stage == 'REPORTS_PENDING'`.

### 6.3 Record or Correct Current Expert Report *(Idempotent — Correction N)*
- **`POST /candidates/{candidate_id}/step2/experts/{assignment_id}/report`** — Role: `MANAGER`.
- **Headers / Concurrency:** Optional `Idempotency-Key` header + body `{ expected_report_version?: int, report_received_date: DATE, recommendation?: str, remarks: str, report_document_id: UUID, correction_reason?: str }`.
- **Rules:**
  - Allowed only on `assignment.is_current == True` and `workflow_stage IN ('REPORTS_PENDING', 'READY_FOR_VIVA')`.
  - First record (`report_version == 0 -> 1`): sets `RECEIVED`.
  - Correction (`report_version >= 1`): **requires `correction_reason`** (`>= 5` chars); if `report_document_id` matches the identical `sha256_checksum` already saved at `expected_report_version`, returns `200 OK` idempotently without creating duplicate versions; if new file/remarks, links new `vN+1` `EXPERT_REPORT` doc (`document_group_key = f"expert_report:slot{slot}:seq{seq}"`) and logs prior values + `correction_reason` to audit & `SAME_STAGE_ACTION` history.
  - When all 3 `is_current == True` experts have `RECEIVED`, auto-transitions candidate -> `READY_FOR_VIVA`.

### 6.4 Archive Replaced Expert's Late Report *(P1-D — Correction F)*
- **`POST /candidates/{candidate_id}/step2/experts/{assignment_id}/archive-late-report`**
- **Role:** `MANAGER` (governed by **`P1-D`**).
- **Validation:** `assignment.is_current == False` AND `evaluation.report_status == 'SUPERSEDED_BY_REPLACEMENT'`; `candidate.workflow_stage` not `CANCELLED` *(allow pre-closure; post-closure blocked unless archival exception)*. Requires `late_report_received_date`, `late_report_document_id` (`REPLACED_EXPERT_LATE_REPORT`), `late_report_remarks`.
- **Invariant:** Leaves `report_status == 'SUPERSEDED_BY_REPLACEMENT'` untouched; NEVER counts toward 3/3 active completion.

### 6.5 Overdue Reports & Reminder Events/Attempts History
- **`GET /step2/overdue-reports`** — Roles: `MANAGER | ASSISTANT_DEAN (scoped) | DEAN | VICE_CHANCELLOR`. Returns active pending evaluations (`days_pending_ist >= min_days_pending`), with `baseline_date` (`thesis_sent_date` for initial experts; per **`PBD-01`** for replacements) and latest event/attempt summary.
- **`GET /candidates/{candidate_id}/reminders`** — Roles: `MANAGER | ASSISTANT_DEAN (scoped) | DEAN | VICE_CHANCELLOR`. Returns `sama_phd_reminder_events[]` each nesting `attempts[]` and `email_outbox.status` (`PENDING`/`SENT`/`FAILED`).

### 6.6 Schedule VIVA & Close Case *(Corrections D & J)*
- **`POST /candidates/{candidate_id}/viva-schedule`** — Role: `MANAGER` *(or `MANAGER | DEAN` per **`PBD-06`**)*.
- **Validation (`FOR UPDATE`):** `workflow_stage == 'READY_FOR_VIVA'`, 3/3 active reports `RECEIVED` with documents, `selected_expert_assignment_id` belongs to `candidate_id` AND `is_current == True`, **`viva_date >= today_ist()`** and **`viva_date >= max(3 report_received_dates)`**.
- **Effects:** Inserts `sama_phd_viva_schedules` (`reschedule_sequence=1`, `is_current=True`), transitions candidate -> **`CLOSED`** (`step2_status='VIVA_SCHEDULED'`), stops future reminders.

- **`PATCH /candidates/{candidate_id}/viva-schedule`** *(Conditional on **`PBD-03`**)* — Role: `MANAGER` / `DEAN`.
- **Request:** `{ viva_date: DATE (>= today_ist()), viva_venue_or_mode?: str, change_reason: str (min 10 chars), remarks?: str, expected_version: int }`.
- **Effects:** Preserves prior schedule row (`is_current=False`), inserts `reschedule_sequence = prev + 1` with `previous_schedule_id`, keeps `candidate.workflow_stage == 'CLOSED'`, writes `PHD_VIVA_RESCHEDULED` (`SAME_STAGE_ACTION`) + audit log.

---

## 7. Directives Endpoints

- **`GET /directives`** — Roles: `DEAN | ASSISTANT_DEAN (scoped) | MANAGER (read-only) | VICE_CHANCELLOR (read-only)`.
- **`POST /candidates/{candidate_id}/directives`** — Role: `DEAN`. Blocked (`409`) if candidate is `CLOSED` or `CANCELLED`.
- **`GET /directives/{directive_id}`** — Roles: `DEAN | ASSISTANT_DEAN (scoped) | MANAGER (read-only) | VICE_CHANCELLOR (read-only)`.
- **`POST /directives/{directive_id}/respond`** — Role: `ASSISTANT_DEAN` (scoped to current cluster). Allowed on `OPEN`/`UNDER_REVIEW`; if candidate `CLOSED`, governed by **`P1-B`**.
- **`POST /directives/{directive_id}/followup`** & **`POST /directives/{directive_id}/close`** — Role: `DEAN` (post-closure continuation on already-open directives governed by **`P1-B`**).

---

## 8. Dashboard & Reporting Endpoint *(Reconciled Full State Counts — Correction M)*

- **`GET /dashboard/summary`** — Roles: `MANAGER | ASSISTANT_DEAN (scoped) | DEAN | VICE_CHANCELLOR`.
- **Response (`200 OK`):** Every valid `workflow_stage` reported explicitly:
  ```json
  {
    "scope": "CLUSTER_SCOPED | INSTITUTIONAL",
    "cluster_names": ["string"],
    "kpis": {
      "total_candidates": 0,
      "total_active_candidates": 0,
      "stage_counts": {
        "QC_DRAFT": 0,
        "SUBMITTED_TO_DEAN": 0,
        "RETURNED_BY_DEAN": 0,
        "REJECTED_BY_DEAN": 0,
        "DEAN_APPROVED": 0,
        "VC_EOFFICE_PENDING": 0,
        "VC_RETURNED": 0,
        "VC_REJECTED": 0,
        "VC_APPROVED": 0,
        "THESIS_DISPATCHED": 0,
        "REPORTS_PENDING": 0,
        "READY_FOR_VIVA": 0,
        "CLOSED": 0,
        "CANCELLED": 0
      },
      "pending_dean_approvals": 0,
      "pending_vc_eoffice_approvals": 0,
      "thesis_dispatched_cumulative": 0,
      "expert_reports_pending": 0,
      "expert_reports_received": 0,
      "overdue_expert_reports_gt15d": 0,
      "viva_scheduled_count": 0,
      "closed_cases_count": 0,
      "cancelled_cases_count": 0,
      "open_directives_count": 0
    },
    "attention_queues": {
      "overdue_evaluations": [],
      "pending_step1_items": [],
      "vc_eoffice_returned_items": [],
      "open_directives": []
    }
  }
  ```
