# P1R3-FC1 — VYASAⁿ SAMIKSHA Ph.D. Process Management: REST API Contracts

**Document:** `P1R3_PhD_API_Contracts.md` *(Revised in Package `P1R3-FC1`)*  
**Base Prefix:** `/api/modules/sama-veda/phd`  
**Envelope:** `ApiResponse[T]` ([response.py](file:///c:/Projects/VYASA/backend/app/schemas/response.py))  
**Date:** 2026-12-03 (IST)

> **Focused Correction Summary (`P1R3 → P1R3-FC1`):**
> - **FC1-01:** Documented explicit `PBD-05` Option A vs Option B guards on `PATCH /candidates/{candidate_id}`, `POST /candidates/{candidate_id}/documents`, `committee-reviews`, and `step1/submit`.
> - **FC1-02 & FC1-04:** Removed `consumed_by_viva_schedule_id`; documented forward lookup via `sama_phd_viva_schedules.override_request_id` (`uq_sama_phd_viva_one_schedule_per_override`), explicit error codes (`PHD_VIVA_OVERRIDE_REQUIRED`, `PHD_VIVA_OVERRIDE_CONTEXT_MISMATCH`), and atomic transaction rollback guarantees.
> - **FC1-03:** Enforced exact canonical endpoint path **`POST /candidates/{candidate_id}/documents`** across all `P1-D` Option B references.

---

## 1. Global Conventions & Error Codes

- Auth (`401`), Operational Authority Role (`403`), Dynamic `assert_candidate_scope` (`403 PHD_SCOPE_FORBIDDEN`), `SELECT ... FOR UPDATE` + `expected_version` (`409 CONCURRENT_MODIFICATION`).
- Standard Error Codes: `PHD_REG_NO_DUPLICATE`, `PHD_ROUTING_INACTIVE_OR_UNASSIGNED`, `PHD_SCOPE_FORBIDDEN`, `PHD_SUBJECT_LOCKED_AFTER_DISPATCH`, `PHD_FIELD_LOCKED_FOR_STAGE`, `PHD_CASE_TERMINAL_REJECTED`, `PHD_INVALID_STAGE_TRANSITION`, `PHD_PREREQUISITE_MISSING`, `PHD_ALL_REPORTS_NOT_RECEIVED`, `PHD_INVALID_VIVA_EXPERT`, `PHD_INVALID_VIVA_DATE`, `PHD_VIVA_OVERRIDE_REQUIRED`, `PHD_VIVA_OVERRIDE_CONTEXT_MISMATCH`, `PHD_INVALID_REPORT_DATE`, `PHD_STORAGE_VALIDATION_FAILED`, `CONCURRENT_MODIFICATION`.

---

## 2. Lookups, Onboarding (`P1-E`), Metadata (`FC1-01`) & Subject Correction

- **`GET /subjects/routing-preview`**, **`GET/POST/PATCH /research-centres`**, **`GET/POST/PATCH /supervisors`**.
- **`POST /candidates`** (`MANAGER`): `P1-E` Option A blocks (`422`) when unmapped/inactive AD; Option B creates `QC_DRAFT` with `routing_status: "UNROUTABLE"` + warning.
- **`GET /candidates`** & **`GET /candidates/{candidate_id}`**: Detail includes `override_requests[]` *(with derived `consumed_by_schedule` joined cleanly from `sama_phd_viva_schedules.override_request_id`, no circular FK!)*.
- **`PATCH /candidates/{candidate_id}`** (`MANAGER`):
  - Enforces the exact **13-Stage Field Matrix** (`P1R3_PhD_RBAC_Matrix.md` §3).
  - **`PBD-05` Option A:** In `REJECTED_BY_DEAN`, returns `409 PHD_CASE_TERMINAL_REJECTED`.
  - **`PBD-05` Option B:** In `REJECTED_BY_DEAN`, permits editing `G2` (`registration_number`, `change_reason` required + uniqueness check), `G3`, `G4`, `G5`, and `G6` (`subject_id`, mandatory `change_reason` + `P1-E` check), writing `PHD_CANDIDATE_UPDATED`.
  - **`REPORTS_PENDING` / `READY_FOR_VIVA`:** Only `G5` (`candidate_email`, `candidate_phone`) editable via `PATCH` with `change_reason`; `subject_id` returns `409 PHD_SUBJECT_LOCKED_AFTER_DISPATCH`.
- **`POST /candidates/{candidate_id}/subject-correction-requests`**, **`GET /subject-correction-requests`**, **`POST /subject-correction-requests/{request_id}/decision`**, **`POST /subject-correction-requests/{request_id}/cancel`** (`P1-C` mandatory `cancellation_reason`, frees partial unique index).
- **`POST /candidates/{candidate_id}/cancel`** (`PBD-04`).

---

## 3. Private Document Vault & Canonical `P1-D` Option B (`FC1-03`)

- **`POST /candidates/{candidate_id}/documents`** *(Canonical Document Upload Endpoint)*:
  - Roles: `MANAGER` (Step 1/2 & `P1-D` Option B), `DEAN` (`VC_EOFFICE_PROOF`, `DEAN_SUPPORTING`, `DIRECTIVE_ATTACHMENT`), `ASSISTANT_DEAN` (scoped `DIRECTIVE_ATTACHMENT`).
  - Blocked (`409`) in `SUBMITTED_TO_DEAN`, `REJECTED_BY_DEAN` *(under `PBD-05` Option A; allowed for `v2+` under Option B)*, `VC_REJECTED`, `CANCELLED`, and `CLOSED` *(except `DIRECTIVE_ATTACHMENT` if `P1-B`=A, or `REPLACED_EXPERT_LATE_REPORT` under `P1-D` A1 via `archive-late-report`)*.
  - **Under `P1-D` Option B:** `MANAGER` uploads general correspondence (`category = "OTHER"`) strictly via **`POST /candidates/{candidate_id}/documents`**, strictly **pre-closure** (`409` on `CLOSED`/`CANCELLED`), descriptive `title` required, NO superseded-expert FK linkage, Vault-only visibility, `PHD_DOCUMENT_UPLOADED` audit only, zero notifications, zero count/VIVA impact.
- **`GET /candidates/{candidate_id}/documents`** & **`GET /documents/{document_id}/download`** (`FileResponse` + positive allowlist + audit).

---

## 4. Step 1 & Immutable VC e-Office Rounds

- **`POST /candidates/{candidate_id}/committee-reviews`** (`MANAGER`; `409` in `REJECTED_BY_DEAN` under `PBD-05` Option A; creates `cycle+1` under Option B).
- **`POST /candidates/{candidate_id}/step1/submit`** (`MANAGER`; `409` in `REJECTED_BY_DEAN` under `PBD-05` Option A; creates `round+1` under Option B; `P1-E` B1 allows / B2 blocks when unrouted).
- **`GET /step1/dean-queue`** (`DEAN | MANAGER (RO) | VICE_CHANCELLOR (RO)`), **`POST /candidates/{candidate_id}/step1/dean-decision`** (`DEAN`), **`GET /step1/vc-eoffice-queue`**.
- **`POST /candidates/{candidate_id}/step1/vc-eoffice/rounds`** (`INITIATE_ONLY` or atomic frozen `INITIATE_WITH_DECISION`, `SELECT ... FOR UPDATE`, `UNIQUE(candidate_id, eoffice_round_number)`).
- **`POST /candidates/{candidate_id}/step1/vc-eoffice/rounds/{round_id}/decision`** (write-once transition on `VC_EOFFICE_PENDING` round -> freezes permanently; `VC_RETURNED` -> distinct `VC_RETURNED` stage).

---

## 5. Step 2, Past VIVA Date Override (`FC1-02`, `FC1-04`) & Outbox Telemetry

- **`POST /candidates/{candidate_id}/step2/dispatch`** (`MANAGER`, active AD required under both `P1-E` A & B -> event `STEP2_THESIS_DISPATCHED` -> `REPORTS_PENDING`).
- **`POST /candidates/{candidate_id}/step2/experts/{slot_number}/replace`** (`MANAGER`).
- **`POST /candidates/{candidate_id}/step2/experts/{assignment_id}/report`** (`MANAGER`; date validation per initial vs replacement; preserves `first_report_received_date`; idempotent retry).
- **`POST /candidates/{candidate_id}/step2/experts/{assignment_id}/archive-late-report`** (`MANAGER`, **`P1-D` A1/A2** only; disabled in Option B).
- **`GET /step2/overdue-reports`** & **`GET /candidates/{candidate_id}/reminders`** (`email_attempt_count`, `email_max_attempts`, `email_error_message` dynamically returned); **`POST /reminders/events/{event_id}/retry-email`** (`P1-F`).

### `PBD-08` Option C Override & VIVA Scheduling Contracts (`FC1-02`, `FC1-04`)
- **`POST /candidates/{candidate_id}/viva-date-override-requests`** (`MANAGER`): `{ request_context: "INITIAL_SCHEDULE"|"RESCHEDULE", proposed_viva_date (< today_ist(), >= max_report_dates), override_reason (min 10) }`.
- **`POST /viva-date-override-requests/{request_id}/decision`** (`DEAN`): `{ decision: "APPROVED"|"REJECTED", decision_remarks }`.
- **`POST /viva-date-override-requests/{request_id}/withdraw`** (`MANAGER`): while `PENDING_DEAN_APPROVAL` -> `WITHDRAWN`.
- **`POST /candidates/{candidate_id}/viva-schedule`** (`MANAGER`, or `DEAN` per `PBD-06`) & **`PATCH /candidates/{candidate_id}/viva-schedule`** (`PBD-03`):
  - **Atomic Transaction (`SELECT ... FOR UPDATE` on candidate + 3 active experts/evals + optional `override_request`):**
    1. Verifies `3/3` active `RECEIVED` docs & `selected_expert` in active 3 (`is_current == True`).
    2. Under `PBD-08` Option A: rejects `< today_ist()` (`422 PHD_INVALID_VIVA_DATE`).
    3. Under `PBD-08` Option B: requires `backdate_reason` if `< today_ist()`.
    4. Under `PBD-08` Option C: if `viva_date < today_ist()`, requires `override_request_id` where `candidate_id == candidate.id`, `status == 'APPROVED'`, `proposed_viva_date == viva_date`, AND `request_context == ('INITIAL_SCHEDULE' for POST else 'RESCHEDULE')` (`422 PHD_VIVA_OVERRIDE_REQUIRED` / `PHD_VIVA_OVERRIDE_CONTEXT_MISMATCH`). Inserts `sama_phd_viva_schedules` (`uq_sama_phd_viva_one_schedule_per_override` guarantees single consumption) and sets `override.status = 'CONSUMED'`, `override.consumed_at = now()`. Any failure rolls back atomically so `override.status` stays `APPROVED`!

---

## 6. Directives & 13-Stage Dashboard (`GET /dashboard/summary`)

- **`GET /directives`**, **`POST /candidates/{candidate_id}/directives`**, **`GET /directives/{directive_id}`**, **`POST /directives/{directive_id}/respond`**, **`POST /followup`**, **`POST /close`**.
- **`GET /dashboard/summary`**: Exact **13 persisted stages** (`QC_DRAFT`..`CANCELLED`, zero `THESIS_DISPATCHED` bucket) + `thesis_dispatched_cumulative`, `pending_subject_correction_requests`, `pending_viva_override_requests`, and `failed_reminder_emails_count`.
