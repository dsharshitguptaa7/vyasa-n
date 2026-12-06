# P1 — VYASAⁿ SAMIKSHA Ph.D. Process Management: REST API Contracts

**Document:** `P1_PhD_API_Contracts.md`  
**Phase:** P1 — Complete Technical & Functional Design (Design-Only)  
**Base Prefix:** `/api/modules/sama-veda/phd` *(mounted via [sama_veda/router.py](file:///c:/Projects/VYASA/backend/app/modules/sama_veda/router.py) under `/modules/sama-veda`)*  
**Envelope Convention:** Standard VYASAⁿ `ApiResponse[T]` ([response.py](file:///c:/Projects/VYASA/backend/app/schemas/response.py)): `{ "success": bool, "message": str | null, "data": T | null, "error": { "code": str, "details": any } | null, "timestamp": ISO8601 }`  
**Date:** 2026-12-03 (IST)

---

## 1. Global API Conventions

- **Authentication:** `Authorization: Bearer <access_token>` validated by `get_current_user`. Unauthenticated calls -> `401 Unauthorized`.
- **Authorization:** Every endpoint uses `sama_veda/phd/dependencies.py` (`MANAGER`, `ASSISTANT_DEAN`, `DEAN`, `VICE_CHANCELLOR`). Unauthorized roles (including `applicant`, `super_admin`, `sama_content_admin`, `sama_content_editor`) -> `403 Forbidden`.
- **Assistant Dean Jurisdiction:** On every candidate-scoped read or directive action, `assert_candidate_scope` dynamically joins `Candidate.subject_id -> Subject -> SubjectCluster -> assistant_dean_id` (plus `NivaranAuthority.is_active` & `User.is_active`). Out-of-cluster access -> `403 Forbidden`.
- **Dates & Timezones:** Date inputs (`thesis_sent_date`, `dispatch_date`, `report_received_date`, `viva_date`, `sent_to_vc_date`) use ISO `YYYY-MM-DD` evaluated in `Asia/Kolkata`. Timestamps serialize as timezone-aware ISO-8601 UTC (`Z` / `+00:00`), formatted in IST on the frontend via `@vyasa/ui`.
- **Concurrency:** State-changing candidate endpoints accept optional `expected_version: int` and use `SELECT ... FOR UPDATE`; mismatch returns `409 Conflict` (`CONCURRENT_MODIFICATION`).
- **Standard Error Codes:** `PHD_REG_NO_DUPLICATE`, `PHD_ROUTING_INACTIVE_OR_UNASSIGNED`, `PHD_SCOPE_FORBIDDEN`, `PHD_INVALID_STAGE_TRANSITION`, `PHD_PREREQUISITE_MISSING`, `PHD_ALL_REPORTS_NOT_RECEIVED`, `PHD_INVALID_VIVA_EXPERT`, `PHD_STORAGE_VALIDATION_FAILED`, `CONCURRENT_MODIFICATION`.

---

## 2. Reference Lookup & Subject Routing Endpoints

### 2.1 List Active Subjects With Resolved Assistant Dean Preview
- **`GET /subjects/routing-preview`**
- **Role:** `MANAGER | ASSISTANT_DEAN | DEAN | VICE_CHANCELLOR`
- **Scope:** Assistant Dean receives only subjects inside their assigned cluster(s); others receive all active subjects from `nivaran_subjects`.
- **Response (`data`):** List of `{ subject_id, subject_name, subject_code, is_subject_active, cluster_id, cluster_name, assistant_dean: { authority_id, user_id, name, email, is_authority_active, is_user_active } | null, is_routable: bool, routing_warning: str | null }`.
- **Errors:** `401`, `403`.

### 2.2 Research Centres Registry CRUD
- **`GET /research-centres`** (`?search=&centre_type=&is_active=&page=1&page_size=25`) — Roles: `All 4 Ph.D. roles`
- **`POST /research-centres`** — Role: `MANAGER`
  - **Request:** `{ name: str, centre_code?: str, centre_type: "UNIVERSITY_DEPARTMENT"|"AFFILIATED_COLLEGE_CENTRE"|"OTHER", city_or_campus?: str }`
  - **Errors:** `409` duplicate normalized name/type.
- **`PATCH /research-centres/{centre_id}`** — Role: `MANAGER` (rename, update code, toggle `is_active`).

### 2.3 Supervisors Registry CRUD
- **`GET /supervisors`** (`?search=&subject_id=&research_centre_id=&is_active=&page=1&page_size=25`) — Roles: `All 4 Ph.D. roles`
- **`POST /supervisors`** — Role: `MANAGER`
  - **Request:** `{ full_name, designation?, employee_or_faculty_code?, email?, phone?, subject_id?, research_centre_id?, affiliation_name? }`
- **`PATCH /supervisors/{supervisor_id}`** — Role: `MANAGER`

---

## 3. Candidate Dossier Endpoints

### 3.1 Create Candidate
- **`POST /candidates`**
- **Role:** `MANAGER`
- **Scope:** Global (validates `subject_id` exists, `Subject.is_active == True`, `SubjectCluster.is_active == True`, and dynamically resolves an active `ASSISTANT_DEAN` whose linked `User.is_active == True and not User.is_deleted`).
- **Request Schema (`PhdCandidateCreateRequest`):**
  ```json
  {
    "candidate_name": "string (2..200)",
    "registration_number": "string (3..80)",
    "enrollment_number": "string | null",
    "candidate_email": "EmailStr",
    "candidate_phone": "string | null",
    "subject_id": "UUID",
    "research_centre_id": "UUID | null",
    "research_centre_name": "string (required if id omitted)",
    "supervisor_id": "UUID | null",
    "supervisor_name": "string (required if id omitted)",
    "supervisor_email": "EmailStr | null",
    "supervisor_designation": "string | null",
    "co_supervisor_name": "string | null",
    "admission_batch": "string (2..60)",
    "admission_date": "YYYY-MM-DD | null",
    "research_mode": "FULL_TIME | PART_TIME | OTHER",
    "thesis_title": "string | null"
  }
  ```
- **Response (`201 Created`):** `PhdCandidateDetailOut` with generated `case_code` (`SAM-PHD-YYYY-NNNN`), `workflow_stage: "QC_DRAFT"`, and `resolved_assistant_dean` preview.
- **Validation & Errors:** `409 PHD_REG_NO_DUPLICATE`, `422 PHD_ROUTING_INACTIVE_OR_UNASSIGNED`.

### 3.2 List & Search Candidates
- **`GET /candidates`**
- **Role:** `MANAGER | ASSISTANT_DEAN | DEAN | VICE_CHANCELLOR`
- **Scope:** Assistant Dean strictly filtered to candidates whose `subject_id` belongs to their active cluster(s).
- **Query Params:** `search` (matches `case_code`, `registration_number`, `candidate_name`, `candidate_email`, `supervisor_name_snapshot`), `workflow_stage`, `step1_status`, `step2_status`, `subject_id`, `cluster_id`, `research_centre_id`, `admission_batch`, `overdue_only: bool`, `include_cancelled: bool`, `sort_by` (`created_at|updated_at|thesis_sent_date`), `sort_dir` (`asc|desc`), `page=1`, `page_size=20`.
- **Response (`200 OK`):** `{ items: PhdCandidateSummaryOut[], total: int, page: int, page_size: int }`. *(Summary includes `days_since_thesis_sent`, `pending_reports_count`, `overdue_reports_count`, `open_directives_count`, `resolved_assistant_dean_name`.)*

### 3.3 Candidate Full Detail Dossier
- **`GET /candidates/{candidate_id}`**
- **Role:** `MANAGER | ASSISTANT_DEAN | DEAN | VICE_CHANCELLOR`
- **Scope:** `assert_candidate_scope` enforced for `ASSISTANT_DEAN`.
- **Response (`200 OK`):** Full dossier containing candidate fields, live `resolved_assistant_dean`, `committee_reviews[]`, `step1_approvals[]`, `vc_eoffice_record`, `current_experts[]` (Slots 1–3 with per-slot `evaluation` & `days_pending_ist`), `historical_experts[]` (replaced assignments + prior evaluations), `viva_schedule`, `directives[]` summary, `documents[]` (current & historical versions), and `stage_history[]`.
- **Errors:** `403 PHD_SCOPE_FORBIDDEN`, `404`.

### 3.4 Update Candidate Metadata
- **`PATCH /candidates/{candidate_id}`**
- **Role:** `MANAGER`
- **Validation:** Permitted only while `workflow_stage IN ('QC_DRAFT', 'RETURNED_BY_DEAN', 'DEAN_APPROVED', 'VC_EOFFICE_PENDING', 'VC_APPROVED', 'REPORTS_PENDING')` with field restrictions after Step 1 submission (`registration_number` & `subject_id` edits after submission require non-empty `change_reason` logged to audit & stage history; re-validates uniqueness & active routing). Blocked (`409`) in `SUBMITTED_TO_DEAN`, `CLOSED`, `CANCELLED`.

### 3.5 Cancel Candidate Case
- **`POST /candidates/{candidate_id}/cancel`**
- **Role:** `MANAGER` *(or `DEAN` if post-Dean approval per RBAC rule)*
- **Request:** `{ reason: str (min 10 chars), expected_version?: int }`
- **Response:** Updated `PhdCandidateDetailOut` (`workflow_stage: "CANCELLED"`, `is_cancelled: true`).
- **Errors:** `409` if `CLOSED` or already `CANCELLED`.

---

## 4. Document Vault Endpoints

### 4.1 Upload Private Ph.D. Document
- **`POST /candidates/{candidate_id}/documents`** *(Multipart `multipart/form-data`)*
- **Role:** `MANAGER` *(for QC, committee, VC proof, dispatch, report, VIVA docs)* OR `DEAN` *(for `VC_EOFFICE_PROOF`, `DEAN_SUPPORTING`, `DIRECTIVE_ATTACHMENT`)* OR `ASSISTANT_DEAN` *(scoped only for `DIRECTIVE_ATTACHMENT`)*
- **Form Fields:** `file: UploadFile`, `category: PhdDocumentCategory`, `title: str`, `document_group_key?: str` (auto-versioned if group already exists).
- **Validation:** Delegates to `storage_service.save_file(..., subfolder=f"sama_veda/phd/{candidate_id}")`: enforces max upload limit (`<= 20 MB`), `sanitize_filename()`, `verify_magic_bytes()` (PDF/PNG/JPG/DOCX), SHA-256 checksum, `ACL="private"`.
- **Response (`201 Created`):** `PhdDocumentOut` (`id`, `category`, `version_number`, `is_current`, `original_filename`, `mime_type`, `file_size_bytes`, `sha256_checksum`, `uploaded_at`, `uploaded_by_name`).
- **Errors:** `400/415/413 PHD_STORAGE_VALIDATION_FAILED`, `403`, `409` if candidate `CLOSED`.

### 4.2 Download Private Ph.D. Document (Authenticated Stream)
- **`GET /documents/{document_id}/download`**
- **Role:** `MANAGER | ASSISTANT_DEAN | DEAN | VICE_CHANCELLOR`
- **Scope:** Resolves parent candidate -> enforces `assert_candidate_scope` (`ASSISTANT_DEAN` blocked if candidate cluster not theirs, returning `403`). Validates `storage_key.startswith(f"sama_veda/phd/{candidate_id}/")`. Streams via `FileResponse` with `Content-Disposition: attachment` & `Cache-Control: private, no-store`. Records `DOCUMENT_DOWNLOADED` in `audit_logs`.

---

## 5. Step 1 — Quality Check, Dean Approval & VC e-Office Endpoints

### 5.1 Record / Update Committee Review (Step 1)
- **`POST /candidates/{candidate_id}/committee-reviews`**
- **Role:** `MANAGER`
- **Validation:** Permitted only in `QC_DRAFT` or `RETURNED_BY_DEAN`. Links optional/required `supporting_document_id` (must belong to `candidate_id`). Creates or updates current `review_cycle_number` record.
- **Request:** `{ committee_name, meeting_date: DATE, committee_members: [{name, designation, role_in_committee, department?}], review_outcome, remarks, supporting_document_id?: UUID }`.

### 5.2 Submit Step 1 Case to Dean
- **`POST /candidates/{candidate_id}/step1/submit`**
- **Role:** `MANAGER`
- **Validation:** Case must be in `QC_DRAFT` or `RETURNED_BY_DEAN`; verifies at least 1 `sama_phd_committee_reviews` record for the current cycle AND mandatory QC document (`QUALITY_CHECK_DOSSIER`) uploaded; verifies active `DEAN` exists. Creates `sama_phd_step1_approvals` (`decision='PENDING'`) and transitions candidate to `SUBMITTED_TO_DEAN`. Emits `SAMIKSHA_PHD` notification to active Dean(s).
- **Request:** `{ submission_remarks?: str, expected_version?: int }`
- **Errors:** `409 PHD_INVALID_STAGE_TRANSITION`, `422 PHD_PREREQUISITE_MISSING`.

### 5.3 Dean Step 1 Approval Queue
- **`GET /step1/dean-queue`**
- **Role:** `DEAN` *(and read-only for `VICE_CHANCELLOR` oversight)*
- **Query Params:** `decision` (`PENDING|APPROVED|RETURNED|REJECTED`), `subject_id`, `search`, `page`, `page_size`.

### 5.4 Dean Decision (`Approve` / `Return` / `Reject`)
- **`POST /candidates/{candidate_id}/step1/dean-decision`**
- **Role:** `DEAN`
- **Request:** `{ decision: "APPROVED" | "RETURNED" | "REJECTED", remarks: str (min 5 chars), expected_version?: int }`
- **Effects:** Updates active `PENDING` `sama_phd_step1_approvals` row -> transitions candidate stage (`DEAN_APPROVED`, `RETURNED_BY_DEAN`, or `REJECTED_BY_DEAN`) -> notifies `MANAGER` (+ writes `sama_phd_vc_eoffice_records` shell with `NOT_INITIATED` on `APPROVED`).

### 5.5 Record / Update VC e-Office Tracking (Manual)
- **`PUT /candidates/{candidate_id}/step1/vc-eoffice`**
- **Role:** `MANAGER | DEAN` *(+ `VICE_CHANCELLOR` optional per Policy Decision)*
- **Validation:** Requires `step1_status IN ('DEAN_APPROVED', 'VC_RETURNED')` or existing `VC_EOFFICE_PENDING` record.
- **Request:** `{ vc_status: "SENT_TO_VC"|"VC_APPROVED"|"VC_RETURNED"|"VC_REJECTED", eoffice_file_number: str, sent_to_vc_date?: DATE, vc_decision_date?: DATE, remarks?: str, proof_document_id?: UUID, expected_version?: int }`
- **Rules:**
  - `vc_status == 'VC_APPROVED'` **requires** `eoffice_file_number`, `vc_decision_date`, and `proof_document_id` (category `VC_EOFFICE_PROOF` belonging to `candidate_id`).
  - `vc_status == 'VC_RETURNED'` transitions candidate back to `RETURNED_BY_DEAN` (`step1_status = 'VC_RETURNED'`) so Manager can amend & resubmit.
  - `vc_status == 'VC_REJECTED'` transitions candidate to `REJECTED_BY_VC`.

---

## 6. Step 2 — Thesis Dispatch, Experts, Reports & VIVA Endpoints

### 6.1 Initiate Step 2 (Thesis Sent Date + Dispatch Doc + 3 Initial Experts)
- **`POST /candidates/{candidate_id}/step2/dispatch`**
- **Role:** `MANAGER`
- **Validation:** `workflow_stage == 'VC_APPROVED'` (both Dean and VC approvals verified). Requires `thesis_sent_date`, `dispatch_document_id` (existing uploaded `THESIS_DISPATCH_PROOF`), and **exactly 3 expert items** covering slots `1`, `2`, `3`.
- **Request:**
  ```json
  {
    "thesis_sent_date": "YYYY-MM-DD",
    "thesis_dispatch_reference": "string | null",
    "thesis_dispatch_remarks": "string | null",
    "dispatch_document_id": "UUID",
    "experts": [
      { "slot_number": 1, "expert_name": "...", "expert_designation": "...", "expert_institution": "...", "expert_email": "...", "expert_phone": "...", "expert_specialization": "...", "dispatch_date": "YYYY-MM-DD | null" },
      { "slot_number": 2, ... },
      { "slot_number": 3, ... }
    ]
  }
  ```
- **Effects:** Saves dispatch details on candidate, creates 3 `sama_phd_expert_assignments` (`is_current=True`, `assignment_sequence=1`) and 3 `sama_phd_expert_evaluations` (`report_status='PENDING'`), transitions candidate atomically to `REPORTS_PENDING` (recording `THESIS_DISPATCHED` -> `REPORTS_PENDING` in stage history).

### 6.2 Replace Expert in Slot (`1`, `2`, or `3`)
- **`POST /candidates/{candidate_id}/step2/experts/{slot_number}/replace`**
- **Role:** `MANAGER`
- **Validation:** `workflow_stage IN ('REPORTS_PENDING', 'READY_FOR_VIVA')`; `slot_number IN (1,2,3)`. Mandatory `replacement_reason` (`>= 10` chars) and replacement expert fields + `dispatch_date`.
- **Effects:** Never deletes prior expert! Marks active `assignment` `is_current=False`, `replaced_at=now()`, `replacement_reason=...`, marks prior evaluation `SUPERSEDED_BY_REPLACEMENT`, creates new `assignment` (`assignment_sequence = prev + 1`, `is_current=True`) + new `PENDING` evaluation row, and ensures candidate `workflow_stage == 'REPORTS_PENDING'`.

### 6.3 Record / Update Individual Expert Report
- **`POST /candidates/{candidate_id}/step2/experts/{assignment_id}/report`**
- **Role:** `MANAGER`
- **Validation:** `assignment` must belong to `candidate_id` AND `is_current == True`. Requires `report_received_date` (`>= assignment.dispatch_date` and `<= today_ist()`), `report_document_id` (category `EXPERT_REPORT` belonging to `candidate_id`), and `remarks` / optional `recommendation`.
- **Effects:** Updates `sama_phd_expert_evaluations` -> `RECEIVED`. Checks if all 3 `is_current == True` slots now have `report_status == 'RECEIVED'`; if `3/3`, auto-transitions `workflow_stage` -> `READY_FOR_VIVA` (`step2_status = 'READY_FOR_VIVA'`) and notifies Manager/Dean!

### 6.4 Overdue Reports & Reminder History Ledger
- **`GET /step2/overdue-reports`**
- **Role:** `MANAGER | ASSISTANT_DEAN | DEAN | VICE_CHANCELLOR`
- **Scope:** Assistant Dean sees **only** overdue active evaluations within their currently mapped Subject Cluster(s).
- **Query Params:** `min_days_pending=16`, `subject_id`, `cluster_id`, `search`, `page`, `page_size`.
- **Response:** Per-evaluation list with `candidate_id`, `case_code`, `registration_number`, `candidate_name`, `subject_name`, `slot_number`, `expert_name`, `thesis_sent_date`, `expert_dispatch_date`, `days_pending_ist`, `resolved_assistant_dean_name`, `last_reminder_sent_at`, `total_reminders_sent`.

- **`GET /candidates/{candidate_id}/reminders`**
- **Role:** `MANAGER | ASSISTANT_DEAN (scoped) | DEAN | VICE_CHANCELLOR`
- **Response:** Chronological rows from `sama_phd_reminder_logs` with `reminder_date_ist`, `days_pending_at_send`, `baseline_policy_used`, `baseline_date`, `recipient_name_snapshot`, `dispatch_status`, `email_outbox_status` (joined cleanly from `email_outbox`).

### 6.5 Schedule VIVA & Close Case
- **`POST /candidates/{candidate_id}/viva-schedule`**
- **Role:** `MANAGER` *(or `DEAN` if permitted in RBAC)*
- **Validation (Hard Invariants):**
  1. `workflow_stage == 'READY_FOR_VIVA'`
  2. Count of active (`is_current == True`) evaluations with `report_status == 'RECEIVED'` and `report_document_id IS NOT NULL` equals **3**
  3. `selected_expert_assignment_id` belongs to `candidate_id` AND `is_current == True`
  4. `viva_date >= max(report_received_dates)`
- **Request:** `{ selected_expert_assignment_id: UUID, viva_date: YYYY-MM-DD, viva_venue_or_mode?: str, remarks?: str, supporting_document_id?: UUID, expected_version?: int }`
- **Effects:** Inserts `sama_phd_viva_schedules`, sets `workflow_stage = 'CLOSED'`, `step2_status = 'VIVA_SCHEDULED'`, `closed_at = now_utc()`, writes stage history + audit log, notifies Dean & Assistant Dean of case closure.

---

## 7. Dean ↔ Assistant Dean Directives Endpoints

### 7.1 List Directives
- **`GET /directives`** (`?candidate_id=&status=&priority=&subject_id=&search=&page=1&page_size=20`)
- **Role:** `DEAN | ASSISTANT_DEAN (scoped) | MANAGER (read-only) | VICE_CHANCELLOR (read-only)`
- **Note:** For `ASSISTANT_DEAN`, filters strictly via live join `sama_phd_directives.candidate_id -> Candidate.subject_id -> Subject.subject_cluster_id -> SubjectCluster.assistant_dean_id == actor.authority.id` so transferred Assistant Deans see current cluster cases immediately.

### 7.2 Create Formal Directive (Dean -> Assistant Dean)
- **`POST /candidates/{candidate_id}/directives`**
- **Role:** `DEAN`
- **Request:** `{ subject_title: str (5..255), priority: "NORMAL"|"HIGH"|"URGENT", body: str (min 10 chars), attachment_document_id?: UUID }`
- **Validation:** Dynamically resolves active Assistant Dean (`User.is_active == True`) for `candidate.subject_id`. Fails (`422`) with clear actionable message if cluster lacks an active Assistant Dean account. Creates `sama_phd_directives` (`OPEN`) + sequence `1` `DIRECTIVE_ISSUED` message + sends `SAMIKSHA_PHD` notification/email to Assistant Dean.

### 7.3 Directive Detail & Chronological History
- **`GET /directives/{directive_id}`**
- **Role:** `DEAN | ASSISTANT_DEAN (scoped via parent candidate) | MANAGER | VICE_CHANCELLOR`
- **Response:** Directive header + dynamically resolved current Assistant Dean + ordered `messages[]` (with attachment metadata & download URL).

### 7.4 Assistant Dean Formal Response
- **`POST /directives/{directive_id}/respond`**
- **Role:** `ASSISTANT_DEAN`
- **Scope:** Must currently own the parent candidate's Subject Cluster (`403` otherwise).
- **Validation:** Directive must not be `CLOSED` (`409` otherwise).
- **Request:** `{ body: str (min 5 chars), attachment_document_id?: UUID }`
- **Effects:** Appends `ASSISTANT_DEAN_RESPONSE` message (`sequence_no = prev + 1`), updates directive `status = 'RESPONDED'`, notifies Dean(s).

### 7.5 Dean Follow-up or Close Directive
- **`POST /directives/{directive_id}/followup`** — Role: `DEAN`. Appends `DEAN_FOLLOWUP`, updates status -> `UNDER_REVIEW`, notifies scoped Assistant Dean.
- **`POST /directives/{directive_id}/close`** — Role: `DEAN`. Requires `closure_remarks` (`min 5 chars`), appends `DIRECTIVE_CLOSED`, transitions status -> `CLOSED` (terminal), sets `closed_at`, notifies scoped Assistant Dean.

---

## 8. Dashboard & KPI Summary Endpoint

### 8.1 Role-Scoped KPI Dashboard
- **`GET /dashboard/summary`**
- **Role:** `MANAGER | ASSISTANT_DEAN | DEAN | VICE_CHANCELLOR`
- **Scope:** `ASSISTANT_DEAN` metrics strictly aggregated over candidates inside their active Subject Cluster(s); `MANAGER`, `DEAN`, `VICE_CHANCELLOR` see university-wide metrics. Zero synthetic/mock numbers; all counts queried live from `sama_phd_*`.
- **Response (`200 OK`):**
  ```json
  {
    "scope": "CLUSTER_SCOPED | INSTITUTIONAL",
    "cluster_names": ["string"],
    "kpis": {
      "total_active_candidates": 0,
      "stage_counts": {
        "QC_DRAFT": 0,
        "SUBMITTED_TO_DEAN": 0,
        "RETURNED_BY_DEAN": 0,
        "DEAN_APPROVED": 0,
        "VC_EOFFICE_PENDING": 0,
        "VC_APPROVED": 0,
        "REPORTS_PENDING": 0,
        "READY_FOR_VIVA": 0,
        "CLOSED": 0,
        "REJECTED": 0,
        "CANCELLED": 0
      },
      "pending_dean_approvals": 0,
      "pending_vc_approvals": 0,
      "thesis_dispatched_count": 0,
      "expert_reports_pending": 0,
      "expert_reports_received": 0,
      "overdue_expert_reports_gt15d": 0,
      "viva_scheduled_count": 0,
      "closed_cases_count": 0,
      "open_directives_count": 0
    },
    "attention_queues": {
      "overdue_evaluations": [],
      "pending_step1_items": [],
      "open_directives": []
    }
  }
  ```
