# P1R2 — VYASAᴺ SAMIKSHA Ph.D. Process Management: REST API Contracts

**Document:** `P1R2_PhD_API_Contracts.md`  
**Revision:** `R2` (Adds two-step Subject Correction APIs, splits VC e-Office initiate-round vs finalize-outcome endpoints, aligns `REJECTED_BY_DEAN` edit block under `PBD-05`, reconciles `report_received_date` baselines, adds optional manual email retry `P1-F`, aligns `13` persisted `stage_counts`, and enforces same-candidate validation)  
**Base Prefix:** `/api/modules/sama-veda/phd`  
**Envelope:** `ApiResponse[T]` ([response.py](file:///c:/Projects/VYASA/backend/app/schemas/response.py))  
**Date:** 2026-12-03 (IST)

---

## 1. Global Conventions & Error Codes

- Auth (`get_current_user` -> `401`) + Authority role guard (`403`) + Dynamic `assert_candidate_scope` (`403 PHD_SCOPE_FORBIDDEN`).
- Row-locked updates (`SELECT ... FOR UPDATE`) + `expected_version: int` (`409 CONCURRENT_MODIFICATION`).
- Standard Error Codes: `PHD_REG_NO_DUPLICATE`, `PHD_ROUTING_INACTIVE_OR_UNASSIGNED`, `PHD_SCOPE_FORBIDDEN`, `PHD_SUBJECT_LOCKED_AFTER_DISPATCH`, `PHD_CASE_TERMINAL_REJECTED`, `PHD_INVALID_STAGE_TRANSITION`, `PHD_PREREQUISITE_MISSING`, `PHD_ALL_REPORTS_NOT_RECEIVED`, `PHD_INVALID_VIVA_EXPERT`, `PHD_INVALID_VIVA_DATE`, `PHD_INVALID_REPORT_DATE`, `PHD_STORAGE_VALIDATION_FAILED`, `CONCURRENT_MODIFICATION`.

---

## 2. Lookups & Candidate Dossier Endpoints

- **`GET /subjects/routing-preview`**, **`GET/POST/PATCH /research-centres`**, **`GET/POST/PATCH /supervisors`**.
- **`POST /candidates`** (`MANAGER`):
  - Validates normalized unique `registration_number` (`409`).
  - **Under `P1-E` Option A:** Blocks (`422 PHD_ROUTING_INACTIVE_OR_UNASSIGNED`) if cluster unassigned or Assistant Dean `is_active == False` / `User.is_active == False`.
  - **Under `P1-E` Option B:** Creates `QC_DRAFT` and returns `routing_warning: "Assistant Dean inactive or unassigned; Step 2 dispatch & directives blocked until resolved."`.
- **`GET /candidates`** & **`GET /candidates/{candidate_id}`** (`MANAGER | ASSISTANT_DEAN (scoped) | DEAN | VICE_CHANCELLOR`):
  - Detail response includes `subject_correction_requests[]`, `vc_eoffice_rounds[]`, `current_experts[]`, `historical_experts[]` (with `late_report_*`), `viva_schedule_history[]`, `documents[]`, `directives[]`, and `stage_history[]` (with `event_category`).
- **`PATCH /candidates/{candidate_id}`** (`MANAGER`):
  - **Blocked (`409 PHD_CASE_TERMINAL_REJECTED`)** in `REJECTED_BY_DEAN` *(when `PBD-05`=A)*, `VC_REJECTED`, `SUBMITTED_TO_DEAN`, `CLOSED`, `CANCELLED`.
  - **Blocks `subject_id` field (`409 PHD_SUBJECT_LOCKED_AFTER_DISPATCH`)** when `workflow_stage IN ('REPORTS_PENDING','READY_FOR_VIVA')`; Manager must use `POST /candidates/{id}/subject-correction-requests`.

### Post-Dispatch Subject Correction Endpoints *(Issue B / `P1-C`)*
- **`POST /candidates/{candidate_id}/subject-correction-requests`** (`MANAGER`):
  - Allowed only in `REPORTS_PENDING` / `READY_FOR_VIVA`. Requires `{ requested_subject_id: UUID, reason: str (min 10 chars), expected_version: int }`. Validates `requested_subject_id` active with active Assistant Dean (`422`), rejects if another request is `PENDING_DEAN_APPROVAL` (`409`). Leaves `candidate.subject_id` unchanged until Dean approval!
- **`GET /subject-correction-requests`** (`MANAGER | DEAN | VICE_CHANCELLOR | ASSISTANT_DEAN (scoped)`) — `?status=PENDING_DEAN_APPROVAL&page=1`.
- **`POST /subject-correction-requests/{request_id}/decision`** (`DEAN`):
  - Request: `{ decision: "APPROVED" | "REJECTED", decision_remarks: str (min 5 chars) }`.
  - On `APPROVED` (atomic `FOR UPDATE`): updates `candidate.subject_id`, `subject_name_snapshot`, `subject_cluster_id_snapshot`, preserves originals on request record, writes `PHD_POST_DISPATCH_SUBJECT_CORRECTED` (`SAME_STAGE_ACTION`) + audit log, re-scopes subsequent/retryable reminders & open directives immediately, and notifies Manager + old & new Assistant Deans post-commit.

- **`POST /candidates/{candidate_id}/cancel`** (`MANAGER` pre-Dean; per **`PBD-04`** post-Dean).

---

## 3. Private Document Vault Endpoints

- **`POST /candidates/{candidate_id}/documents`** (`MANAGER`, `DEAN`, `ASSISTANT_DEAN` for `DIRECTIVE_ATTACHMENT`): Single-current enforced by `uq_sama_phd_doc_one_current_per_group` (`is_current = TRUE`); blocked in `REJECTED_BY_DEAN` *(if `PBD-05`=A)*, `VC_REJECTED`, `CANCELLED`, and `CLOSED` *(except `DIRECTIVE_ATTACHMENT` if `P1-B`=A or `REPLACED_EXPERT_LATE_REPORT` if `P1-D`=A1)*.
- **`GET /candidates/{candidate_id}/documents`** & **`GET /documents/{document_id}/download`** (`FileResponse` + positive allowlist + audit).

---

## 4. Step 1 & Immutable VC e-Office Round Endpoints *(Issue D)*

- **`POST /candidates/{candidate_id}/committee-reviews`** (`MANAGER`; blocked in `REJECTED_BY_DEAN` if `PBD-05`=A).
- **`POST /candidates/{candidate_id}/step1/submit`** (`MANAGER`; checks `P1-A` minutes doc requirement; notifies active Deans post-commit).
- **`GET /step1/dean-queue`** (`DEAN | MANAGER (read-only) | VICE_CHANCELLOR (read-only)`).
- **`POST /candidates/{candidate_id}/step1/dean-decision`** (`DEAN`): `{ decision: "APPROVED"|"RETURNED"|"REJECTED", remarks: str (min 5 chars), expected_version?: int }`.
- **`GET /step1/vc-eoffice-queue`** (`MANAGER | DEAN | VICE_CHANCELLOR`).
- **`POST /candidates/{candidate_id}/step1/vc-eoffice/rounds`** (`MANAGER | DEAN`, optional `VC` per **`PBD-02`**):
  - Initiates a **new** e-Office round (`eoffice_round_number = prev + 1`) from `DEAN_APPROVED` or `VC_RETURNED`.
  - Request: `{ eoffice_file_number: str, sent_to_vc_date: DATE, remarks?: str, expected_version?: int }` -> sets `vc_status = "VC_EOFFICE_PENDING"` and `candidate.workflow_stage = "VC_EOFFICE_PENDING"`. Flips any previous `VC_RETURNED` round `is_current = FALSE` without altering its fields!
  - *(Supports optional single-step `outcome` payload `{ vc_status: "VC_APPROVED", vc_decision_date, proof_document_id }` on round creation directly from `DEAN_APPROVED`/`VC_RETURNED`, which creates and immediately finalizes that round.)*
- **`POST /candidates/{candidate_id}/step1/vc-eoffice/rounds/{round_id}/decision`** (`MANAGER | DEAN`, optional `VC` per **`PBD-02`**):
  - Finalizes an existing round **only** if `round.candidate_id == candidate_id` AND `round.is_current == True` AND `round.vc_status == "VC_EOFFICE_PENDING"` (`409` if already decided — guarantees finalized rounds are 100% immutable!).
  - Request: `{ vc_status: "VC_APPROVED" | "VC_RETURNED" | "VC_REJECTED", vc_decision_date: DATE (>= sent_to_vc_date), remarks?: str, proof_document_id?: UUID }`.
  - `VC_APPROVED` requires `proof_document_id` (`VC_EOFFICE_PROOF` owned by `candidate_id`). `VC_RETURNED` transitions candidate to distinct **`VC_RETURNED`**. `VC_REJECTED` transitions candidate to **`VC_REJECTED`**.

---

## 5. Step 2 — Dispatch, Experts, Reports, Late Archive, Reminders & VIVA

- **`POST /candidates/{candidate_id}/step2/dispatch`** (`MANAGER`):
  - Allowed only from `VC_APPROVED` (also checks `P1-E` Option B: routing MUST be active with active Assistant Dean before Step 2 can dispatch!).
  - Records `thesis_sent_date`, `THESIS_DISPATCH_PROOF`, and 3 active experts (`Slots 1..3`, each `dispatch_date >= thesis_sent_date`). Logs event `STEP2_THESIS_DISPATCHED` and transitions `candidate.workflow_stage` -> **`REPORTS_PENDING`**.
- **`POST /candidates/{candidate_id}/step2/experts/{slot_number}/replace`** (`MANAGER`): Marks old `is_current=False` & `SUPERSEDED_BY_REPLACEMENT`, inserts `assignment_sequence + 1` with `dispatch_date >= today_or_sent`, reverts `READY_FOR_VIVA` -> `REPORTS_PENDING`.
- **`POST /candidates/{candidate_id}/step2/experts/{assignment_id}/report`** (`MANAGER`):
  - Requires `assignment.candidate_id == candidate_id` AND `assignment.is_current == True`.
  - **`report_received_date` Validation (Issue K):**
    - If `assignment_sequence == 1` (initial expert): MUST satisfy `candidate.thesis_sent_date <= report_received_date <= today_ist()` and `>= assignment.dispatch_date`.
    - If `assignment_sequence >= 2` (replacement expert): MUST satisfy `assignment.dispatch_date <= report_received_date <= today_ist()`.
  - First upload (`PENDING -> RECEIVED`) sets `first_report_received_date = report_received_date` and `report_version = 1`.
  - Correction (`RECEIVED -> RECEIVED`): preserves `first_report_received_date`, requires `correction_reason`, creates `vN+1` doc (idempotent `200 OK` if identical `sha256_checksum` + `expected_report_version`), updates `report_received_date` / `recommendation` / `remarks`, audits diff.
  - Auto-transitions candidate to `READY_FOR_VIVA` when 3/3 active slots are `RECEIVED`.
- **`POST /candidates/{candidate_id}/step2/experts/{assignment_id}/archive-late-report`** (`MANAGER`, governed by **`P1-D`**):
  - Allowed on `assignment.candidate_id == candidate_id` AND `assignment.is_current == False` AND `evaluation.report_status == "SUPERSEDED_BY_REPLACEMENT"` (permitted before closure, and post-`CLOSED` if **`P1-D`=A1**).
  - Requires `{ late_report_received_date: DATE (>= assignment.dispatch_date and <= today_ist()), late_report_document_id: UUID (REPLACED_EXPERT_LATE_REPORT), late_report_remarks: str }`.
  - Does NOT change `report_status`, 3/3 counts, `workflow_stage`, or `viva_schedule`. Emits `SAME_STAGE_ACTION` + audit + optional Dean `IN_APP` notice.
- **`GET /step2/overdue-reports`** & **`GET /candidates/{candidate_id}/reminders`** (`MANAGER | ASSISTANT_DEAN (scoped) | DEAN | VICE_CHANCELLOR`):
  - Exposes `sama_phd_reminder_events[]` + nested `attempts[]` + live `email_outbox` (`status`, `attempt_count`, `max_attempts`, scrubbed `error_message`).
- **`POST /reminders/events/{event_id}/retry-email`** *(Optional per **`P1-F`**)* (`MANAGER | DEAN`):
  - Allowed only when `event.event_status == 'DISPATCHED'` and linked `email_outbox.status == 'FAILED'`. Re-queues an `EMAIL`-only `EmailOutbox` job referencing the **existing** `Notification` (zero duplicate `IN_APP` notifications) + logs `MANUAL_EMAIL_RETRY_QUEUED` attempt + audit event.
- **`POST /candidates/{candidate_id}/viva-schedule`** (`MANAGER`, or `MANAGER | DEAN` per **`PBD-06`**):
  - Executes `SELECT ... FOR UPDATE` on candidate + 3 active evaluations; checks 3/3 `RECEIVED` + documents + `selected_expert_assignment_id` in active 3 + `viva_date >= max(3 report_received_dates)` + **`PBD-08` past-date policy** (`backdate_reason` required if `PBD-08`=B allowed). Atomically sets **`CLOSED`**.
- **`PATCH /candidates/{candidate_id}/viva-schedule`** *(Conditional per **`PBD-03`**)* (`MANAGER` / `DEAN`): Reschedules date/venue (`is_current` revision row + `change_reason`), keeps `workflow_stage == 'CLOSED'`, checks `PBD-08`.

---

## 6. Directives & Reconciled 13-Stage Dashboard Endpoints

- **`GET /directives`**, **`POST /candidates/{id}/directives`** (`DEAN`, blocked on `CLOSED`/`CANCELLED`), **`GET /directives/{id}`**, **`POST /directives/{id}/respond`** (`ASSISTANT_DEAN` scoped; post-closure governed by **`P1-B`**), **`POST /directives/{id}/followup`** (`DEAN`), **`POST /directives/{id}/close`** (`DEAN`).
- **`GET /dashboard/summary`** (`MANAGER | ASSISTANT_DEAN (scoped) | DEAN | VICE_CHANCELLOR`):
  - Exact **13 persisted `workflow_stage` counts** (`QC_DRAFT`, `SUBMITTED_TO_DEAN`, `RETURNED_BY_DEAN`, `REJECTED_BY_DEAN`, `DEAN_APPROVED`, `VC_EOFFICE_PENDING`, `VC_RETURNED`, `VC_REJECTED`, `VC_APPROVED`, `REPORTS_PENDING`, `READY_FOR_VIVA`, `CLOSED`, `CANCELLED`) — zero phantom `THESIS_DISPATCHED` bucket (`thesis_dispatched_cumulative` counts `thesis_sent_date IS NOT NULL`)! Also includes `pending_subject_correction_requests` and `failed_reminder_emails_count`.
