# P1R3-FC1 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Frontend Screen Specification

**Document:** `P1R3_PhD_Frontend_Screen_Specification.md` *(Revised in Package `P1R3-FC1`)*  
**Module Root:** `frontend/src/modules/sama-veda/phd/`  
**Shell & Kit:** `WorkspaceShell`, `UnifiedSidebar`, `AuthorityScopedRoute`, `WorkflowActionModal`, `@vyasa/ui`  
**Date:** 2026-12-03 (IST)

> **Focused Correction Summary (`P1R3 → P1R3-FC1`):**
> - **FC1-01:** Explicitly matched `REJECTED_BY_DEAN` UI controls to `PBD-05` Option A (hidden edit/upload/committee/resubmit controls) vs Option B (revision & Step 1 resubmit enabled symmetrically with `RETURNED_BY_DEAN`).
> - **FC1-03:** Standard Vault `OTHER` uploads for `P1-D` Option B call canonical `POST /candidates/{candidate_id}/documents`.
> - **FC1-04:** Clarified `PBD-08` Option C UI behavior (`INITIAL_SCHEDULE` vs `RESCHEDULE` override request card, rejection recovery, rollback retry).

---

## 1. Shell, Guarded Routes & 13-Stage Dashboard (`PhdDashboardPage`)

- Authenticated routes inside `PersistentWorkspaceOrGuestOutlet` + `<AuthorityScopedRoute>`, strictly outside `DualModeOutletLayout`.
- `<PhdStageBadge />` and `PhdDashboardPage` stage funnel render the exact **13 persisted `workflow_stage` states** (`QC_DRAFT`..`CANCELLED`); `THESIS_DISPATCHED` renders in activity timelines and `Thesis Dispatched (Cumulative)`.

---

## 2. Screen-Level Behavioral Alignment (`FC1-01`..`FC1-04`)

### 2.1 Candidate Onboarding (`CandidateCreatePage` — `P1-E`)
- **Option A:** Unmapped/inactive Assistant Dean disables `Create Candidate` with blocking alert.
- **Option B:** Saves `QC_DRAFT` with amber warning (`Step 2 Dispatch & Directives blocked`). Sub-option B1 permits `Submit to Dean`; B2 disables `Submit to Dean` until active routing resolves.

### 2.2 Candidate Detail (`CandidateDetailPage`)
- **Tab 1 Metadata Editor, `REJECTED_BY_DEAN` (`PBD-05` — `FC1-01`) & `P1-C`:**
  - Enforces the exact **13-Stage Field Matrix**: in `REPORTS_PENDING`/`READY_FOR_VIVA`, only `candidate_email` & `candidate_phone` are editable (`change_reason` required); `subject_id` triggers `Request Subject Correction` (`Withdraw / Cancel Request` while `PENDING_DEAN_APPROVAL`, plus `DEAN` `Approve`/`Reject`).
  - **Under `PBD-05` Option A (`REJECTED_BY_DEAN` Terminal):** All `Edit Metadata`, `Upload Document`, `Committee Review`, and `Resubmit to Dean` buttons are hidden; shows read-only terminal banner with Dean rejection remarks.
  - **Under `PBD-05` Option B (`REJECTED_BY_DEAN` Revisable):** Shows `Edit Metadata` (`G2`–`G6`, mandatory `change_reason` on `reg_no`/`subject_id`), `Upload Document (v2+)` via `POST /candidates/{candidate_id}/documents`, `Record New Committee Review`, and `Resubmit Step 1 to Dean` symmetrically with `RETURNED_BY_DEAN`, displaying previous rejected round & remarks read-only above.

- **Tab 2 Step 1 & VC e-Office Two-Mode UI:**
  - Immutable `e-Office Rounds History` (`initiation_remarks` distinct from `decision_remarks`).
  - `Initiate Sent to VC` (`INITIATE_ONLY`), `Record Completed VC Decision` (`INITIATE_WITH_DECISION`), and `Finalize Active VC Outcome` (`/decision` on `VC_EOFFICE_PENDING` round).

- **Tab 4 Report Tracking, `P1-D` (`FC1-03`) & Dynamic Outbox Badges (`R3-10`):**
  - Enforces `report_received_date` bounds (`>= thesis_sent_date` initial; `>= dispatch_date` replacement; `<= today_ist()`), showing `Original Receipt Date (v1)`.
  - **`P1-D` Options A1/A2:** Historical replaced rows show `Archive Late Report` (`archive-late-report`, blocked post-`CLOSED` under A2, allowed under A1).
  - **`P1-D` Option B:** Superseded historical expert rows have **NO** archival button. Managers record late correspondence solely in **Tab 7 Document Vault** (`POST /candidates/{candidate_id}/documents`, `category = "OTHER"`, strictly **pre-closure**; upload CTA hidden/disabled once `CLOSED` or `CANCELLED`).
  - **Reminder History (`OverdueRemindersPage` & Tab 4):** Renders dynamic **`EMAIL_FAILED (${email_attempt_count}/${email_max_attempts} Attempts)`** badge + scrubbed `email_error_message` + optional `Retry Email Dispatch` (`P1-F`=A).

- **Tab 5 VIVA Scheduling & `PBD-08` Datepicker (`FC1-04`):**
  - **Option A:** `min = max(today_ist(), max_report_received_date)`.
  - **Option B:** `min = max_report_received_date`; `< today_ist()` requires `backdate_reason`.
  - **Option C:** `min = max_report_received_date`; selecting `< today_ist()` checks for an `APPROVED` override matching **`request_context`** (`INITIAL_SCHEDULE` or `RESCHEDULE`) and **`proposed_viva_date == viva_date`**. If rejected (`REJECTED`), displays rejection remarks and keeps `Schedule VIVA` disabled until Manager picks `>= today_ist()` or submits a new justified override request. If scheduling fails after approval, the approved override stays selectable for retry.
