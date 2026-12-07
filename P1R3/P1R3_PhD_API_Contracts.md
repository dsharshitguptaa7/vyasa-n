# P1R3 — VYASAᴺ SAMIKSHA Ph.D. Process Management: REST API Contracts

**Document:** `P1R3_PhD_API_Contracts.md`  
**Revision:** `R3` (Implements `R3-02` two-mode immutable VC e-Office rounds, `R3-03` `PBD-08` Option C override APIs, `R3-04` `P1-E` B1/B2 Step 1 gating, `R3-05` `P1-D` Option B, `R3-06` `P1-C` cancellation API, `R3-07` field-level `PATCH` rules, `R3-09` row-locked round numbering, `R3-10` dynamic outbox attempt fields)  
**Base Prefix:** `/api/modules/sama-veda/phd`  
**Envelope:** `ApiResponse[T]` ([response.py](file:///c:/Projects/VYASA/backend/app/schemas/response.py))  
**Date:** 2026-12-03 (IST)

---

## 1. Global Conventions & Error Codes

- Auth (`get_current_user` -> `401`), Operational Authority Role (`403`), Dynamic `assert_candidate_scope` (`403 PHD_SCOPE_FORBIDDEN`), `SELECT ... FOR UPDATE` + `expected_version` (`409 CONCURRENT_MODIFICATION`).
- Standard Error Codes: `PHD_REG_NO_DUPLICATE`, `PHD_ROUTING_INACTIVE_OR_UNASSIGNED`, `PHD_SCOPE_FORBIDDEN`, `PHD_SUBJECT_LOCKED_AFTER_DISPATCH`, `PHD_FIELD_LOCKED_FOR_STAGE`, `PHD_CASE_TERMINAL_REJECTED`, `PHD_INVALID_STAGE_TRANSITION`, `PHD_PREREQUISITE_MISSING`, `PHD_ALL_REPORTS_NOT_RECEIVED`, `PHD_INVALID_VIVA_EXPERT`, `PHD_INVALID_VIVA_DATE`, `PHD_VIVA_OVERRIDE_REQUIRED`, `PHD_INVALID_REPORT_DATE`, `PHD_STORAGE_VALIDATION_FAILED`, `CONCURRENT_MODIFICATION`.

---

## 2. Lookups, Onboarding (`P1-E`), Metadata (`R3-07`) & Subject Correction (`R3-06`)

- **`GET /subjects/routing-preview`**, **`GET/POST/PATCH /research-centres`**, **`GET/POST/PATCH /supervisors`**.
- **`POST /candidates`** (`MANAGER`):
  - **Under `P1-E` Option A:** Fails `422 PHD_ROUTING_INACTIVE_OR_UNASSIGNED` if mapped Assistant Dean is unassigned or inactive.
  - **Under `P1-E` Option B:** Succeeds into `QC_DRAFT` with `routing_status: "UNROUTABLE"` and `routing_warning`.
- **`GET /candidates`** & **`GET /candidates/{candidate_id}`** (`MANAGER | ASSISTANT_DEAN (scoped) | DEAN | VICE_CHANCELLOR`):
  - Detail payload exposes `routing_health`, `subject_correction_requests[]`, `vc_eoffice_rounds[]`, `current_experts[]`, `historical_experts[]`, `viva_date_override_requests[]` *(when `PBD-08`=C)*, `viva_schedule_history[]`, `documents[]`, `directives[]`, and `stage_history[]`.
- **`PATCH /candidates/{candidate_id}`** (`MANAGER`):
  - Enforces exact **Field Group × 13-Stage Matrix** (`P1R3_PhD_RBAC_Matrix.md` §3): rejects any locked field in the request with `422/409 PHD_FIELD_LOCKED_FOR_STAGE`; returns `409 PHD_CASE_TERMINAL_REJECTED` in `REJECTED_BY_DEAN` (`PBD-05`=A) & `VC_REJECTED`; returns `409 PHD_SUBJECT_LOCKED_AFTER_DISPATCH` if `subject_id` is supplied in `REPORTS_PENDING`/`READY_FOR_VIVA`; requires non-empty `change_reason` for edits from `DEAN_APPROVED` onward.

### Post-Dispatch Subject Correction Endpoints (`P1-C` & `R3-06`)
- **`POST /candidates/{candidate_id}/subject-correction-requests`** (`MANAGER`, in `REPORTS_PENDING`/`READY_FOR_VIVA`) -> `{ requested_subject_id, reason (min 10 chars), expected_version }`. Creates `PENDING_DEAN_APPROVAL`.
- **`GET /subject-correction-requests`** (`MANAGER | DEAN | VICE_CHANCELLOR | ASSISTANT_DEAN (scoped)`).
- **`POST /subject-correction-requests/{request_id}/decision`** (`DEAN`) -> `{ decision: "APPROVED"|"REJECTED", decision_remarks }`. On `APPROVED`, immediately updates `candidate.subject_id` & snapshots, preserves request originals, shifts future/retryable reminders & open directives, logs `PHD_POST_DISPATCH_SUBJECT_CORRECTED`, notifies post-commit.
- **`POST /subject-correction-requests/{request_id}/cancel`** *(New in `R3-06`; pending policy under `P1-C`)*:
  - **Roles:** Initiator `MANAGER` (withdraw) and/or `DEAN` (administrative cancel).
  - **Precondition:** `status == 'PENDING_DEAN_APPROVAL'` only (`409` if already `APPROVED`/`REJECTED`/`CANCELLED`).
  - **Request:** `{ cancellation_reason: str (min 10 chars) }`.
  - **Effects:** Sets `status = 'CANCELLED'`, captures `cancelled_by_*` & `cancelled_at`, keeps record permanently visible in `subject_correction_requests[]`, writes `PHD_SUBJECT_CORRECTION_CANCELLED` to stage history & `CentralAuditService`, and immediately frees partial index so a new request can be submitted.

- **`POST /candidates/{candidate_id}/cancel`** (`MANAGER` pre-Dean; per `PBD-04` post-Dean).

---

## 3. Private Document Vault & `P1-D` Option B (`R3-05`)

- **`POST /candidates/{candidate_id}/documents`** (`MANAGER`, `DEAN`, `ASSISTANT_DEAN` scoped for `DIRECTIVE_ATTACHMENT`):
  - Enforces single-current via `uq_sama_phd_doc_one_current_per_group`.
  - **Under `P1-D` Option B:** `MANAGER` may upload general correspondence (`category = "OTHER"`) for a replaced expert's late report strictly **before closure** (`409` once `CLOSED` or `CANCELLED`); requires descriptive `title`; NOT linked to `sama_phd_expert_evaluations.late_report_*`; visible in Vault only; logs `PHD_DOCUMENT_UPLOADED` only; zero notifications; zero effect on 3/3 completion or VIVA.
- **`GET /candidates/{candidate_id}/documents`** & **`GET /documents/{document_id}/download`** (`FileResponse` + positive allowlist + audit).

---

## 4. Step 1 & Immutable Multi-Round VC e-Office Endpoints (`R3-02`, `R3-04`, `R3-09`)

- **`POST /candidates/{candidate_id}/committee-reviews`** (`MANAGER`; blocked in `REJECTED_BY_DEAN` if `PBD-05`=A).
- **`POST /candidates/{candidate_id}/step1/submit`** (`MANAGER`):
  - Validates `P1-A` (`COMMITTEE_REVIEW_MINUTES`).
  - **Under `P1-E` Option B:** Sub-Option **B1** allows submission cleanly when unrouted; Sub-Option **B2** returns `422 PHD_ROUTING_INACTIVE_OR_UNASSIGNED` until active Assistant Dean routing exists.
- **`GET /step1/dean-queue`** (`DEAN | MANAGER | VICE_CHANCELLOR`) & **`POST /candidates/{candidate_id}/step1/dean-decision`** (`DEAN`).
- **`GET /step1/vc-eoffice-queue`** (`MANAGER | DEAN | VICE_CHANCELLOR`).
- **`POST /candidates/{candidate_id}/step1/vc-eoffice/rounds`** (`MANAGER | DEAN`, optional `VC` per `PBD-02`):
  - Acquires `SELECT ... FOR UPDATE` on `sama_phd_candidates` AND current `sama_phd_vc_eoffice_records` row (`R3-09` concurrent round guard); verifies stage in `('DEAN_APPROVED', 'VC_RETURNED')` (`409` if `VC_EOFFICE_PENDING` already open); computes `eoffice_round_number = COALESCE(MAX, 0) + 1` enforced by `UNIQUE(candidate_id, eoffice_round_number)`; flips any prior `VC_RETURNED` round `is_current = FALSE`.
  - **Two Explicit Modes (`record_mode`):**
    1. `INITIATE_ONLY`: `{ record_mode: "INITIATE_ONLY", eoffice_file_number, sent_to_vc_date, initiation_remarks?, expected_version }` -> creates `VC_EOFFICE_PENDING` round (submission + `initiation_remarks` immutable forever; outcome fields `NULL`).
    2. `INITIATE_WITH_DECISION` *(Single-step direct log)*: `{ record_mode: "INITIATE_WITH_DECISION", eoffice_file_number, sent_to_vc_date, initiation_remarks?, vc_status: "VC_APPROVED"|"VC_RETURNED"|"VC_REJECTED", vc_decision_date (>= sent_to_vc_date), decision_remarks?, proof_document_id? (mandatory if VC_APPROVED), expected_version }` -> inserts Round `N` directly in final outcome state (`decided_recorded_at = created_at`), **100% immutable from birth** (`/decision` disabled on it).
- **`POST /candidates/{candidate_id}/step1/vc-eoffice/rounds/{round_id}/decision`** (`MANAGER | DEAN`, optional `VC` per `PBD-02`):
  - Locks candidate + round `FOR UPDATE`; validates `round.candidate_id == candidate_id` AND `round.is_current == True` AND `round.vc_status == 'VC_EOFFICE_PENDING'` (`409` if already finalized!).
  - Request: `{ vc_status: "VC_APPROVED"|"VC_RETURNED"|"VC_REJECTED", vc_decision_date (>= sent_to_vc_date), decision_remarks?, proof_document_id? (mandatory if VC_APPROVED), expected_version }` -> freezes outcome permanently! Never modifies `eoffice_file_number`, `sent_to_vc_date`, or `initiation_remarks`. `VC_RETURNED` transitions candidate stage to **`VC_RETURNED`**.

---

## 5. Step 2, Past VIVA Date Override (`PBD-08` Option C) & Dynamic Outbox Telemetry

- **`POST /candidates/{candidate_id}/step2/dispatch`** (`MANAGER`): Allowed only from `VC_APPROVED` AND **strictly verifies active Assistant Dean routing under both `P1-E` Option A and Option B** (`422` if unroutable). Logs `STEP2_THESIS_DISPATCHED` -> transitions candidate to **`REPORTS_PENDING`**.
- **`POST /candidates/{candidate_id}/step2/experts/{slot_number}/replace`** (`MANAGER`).
- **`POST /candidates/{candidate_id}/step2/experts/{assignment_id}/report`** (`MANAGER`): Validations (`assignment_sequence == 1`: `>= thesis_sent_date` & `<= today_ist()`; `assignment_sequence >= 2`: `>= assignment.dispatch_date` & `<= today_ist()`); preserves `first_report_received_date`; idempotent on identical `sha256_checksum`; requires `correction_reason` on `v2+`.
- **`POST /candidates/{candidate_id}/step2/experts/{assignment_id}/archive-late-report`** (`MANAGER`, `P1-D` A1 pre/post-`CLOSED` or A2 pre-`CLOSED` only; disabled under Option B).
- **`GET /step2/overdue-reports`** & **`GET /candidates/{candidate_id}/reminders`** (`MANAGER | ASSISTANT_DEAN (scoped) | DEAN | VICE_CHANCELLOR`):
  - Every attempt returns live outbox metadata: `{ email_outbox_id, email_outbox_status, email_attempt_count, email_max_attempts, email_last_attempt_at, email_error_message }` (no hardcoded `3`!).
- **`POST /reminders/events/{event_id}/retry-email`** (`MANAGER | DEAN`, gated by **`P1-F`**): Retries `EMAIL` channel only on existing `Notification` when `email_outbox.status == 'FAILED'`.

### `PBD-08` Option C: Past VIVA Date Override APIs *(R3-03 — Conditional on `PBD-08` Option C)*
- **`POST /candidates/{candidate_id}/viva-date-override-requests`** (`MANAGER`):
  - Allowed in `READY_FOR_VIVA` (`INITIAL_SCHEDULE`), or `CLOSED` if `PBD-03`=B (`RESCHEDULE`).
  - Request: `{ request_context: "INITIAL_SCHEDULE"|"RESCHEDULE", proposed_viva_date: DATE (< today_ist() and >= max(3 report_received_dates)), override_reason: str (min 10 chars) }` -> creates `PENDING_DEAN_APPROVAL`, notifies active `DEAN`s.
- **`POST /viva-date-override-requests/{request_id}/decision`** (`DEAN`): `{ decision: "APPROVED"|"REJECTED", decision_remarks: str (min 5 chars) }` -> notifies `MANAGER`. On `REJECTED`, scheduling `< today_ist()` remains blocked.
- **`POST /viva-date-override-requests/{request_id}/withdraw`** (`MANAGER`): Allowed only while `PENDING_DEAN_APPROVAL` -> sets `WITHDRAWN`.
- **`POST /candidates/{candidate_id}/viva-schedule`** (`MANAGER`, or `DEAN` per `PBD-06`) & **`PATCH /candidates/{candidate_id}/viva-schedule`** (`PBD-03`):
  - Verifies transactional `FOR UPDATE` 3/3 invariant + same-candidate `selected_expert_assignment_id` (`is_current == True`).
  - Date validation per **`PBD-08`**: Option A rejects `< today_ist()`; Option B requires `backdate_reason` if `< today_ist()`; Option C requires matching `APPROVED` `override_request_id` (sets it to **`CONSUMED`** atomically!). Rescheduling obeys the exact same `PBD-08` rules.

---

## 6. Directives & 13-Stage Dashboard (`GET /dashboard/summary`)

- **`GET /directives`**, **`POST /candidates/{id}/directives`**, **`GET /directives/{id}`**, **`POST /directives/{id}/respond`**, **`POST /followup`**, **`POST /close`** (post-closure continuation per `P1-B`).
- **`GET /dashboard/summary`**: `kpis.stage_counts` contains the exact **13 persisted `workflow_stage` keys** (`QC_DRAFT`..`CANCELLED`, zero `THESIS_DISPATCHED` bucket) + `thesis_dispatched_cumulative`, `pending_subject_correction_requests`, `pending_viva_override_requests`, and `failed_reminder_emails_count`.
