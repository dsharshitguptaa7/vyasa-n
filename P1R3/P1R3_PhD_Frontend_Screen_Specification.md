# P1R3 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Frontend Screen Specification

**Document:** `P1R3_PhD_Frontend_Screen_Specification.md`  
**Revision:** `R3` (Updates dynamic `EMAIL_FAILED ({attempt_count}/{max_attempts} Attempts)` badge [`R3-10`], VC e-Office two-mode UI [`R3-02`], `PBD-08` Option C Dean override datepicker/modal [`R3-03`], `P1-E` Option A vs B1/B2 UI [`R3-04`], `P1-D` Option B Vault UX [`R3-05`], `P1-C` withdrawal CTA [`R3-06`], and exact 13-stage field-edit locking [`R3-07`])  
**Module Root:** `frontend/src/modules/sama-veda/phd/`  
**Shell & Kit:** `WorkspaceShell`, `UnifiedSidebar`, `AuthorityScopedRoute`, `WorkflowActionModal`, `@vyasa/ui`  
**Date:** 2026-12-03 (IST)

---

## 1. Shell, Guarded Routes & 13-Stage Dashboard (`PhdDashboardPage`)

- All routes live inside `PersistentWorkspaceOrGuestOutlet` + `<AuthorityScopedRoute>`, strictly **outside** `DualModeOutletLayout`. `getSamikshaNavItems(auth)` hides Ph.D. items from non-authority `super_admin`, `applicant`, and `sama_content_*`.
- `<PhdStageBadge />` and `PhdDashboardPage` stage funnel display the exact **13 persisted `workflow_stage` states** (`QC_DRAFT`, `SUBMITTED_TO_DEAN`, `RETURNED_BY_DEAN`, `REJECTED_BY_DEAN`, `DEAN_APPROVED`, `VC_EOFFICE_PENDING`, `VC_RETURNED`, `VC_REJECTED`, `VC_APPROVED`, `REPORTS_PENDING`, `READY_FOR_VIVA`, `CLOSED`, `CANCELLED`). `THESIS_DISPATCHED` appears only in timeline logs and feeds `Thesis Dispatched (Cumulative)`.
- KPI header includes `Pending Subject Corrections`, `Pending Past-VIVA Overrides` *(when `PBD-08`=C)*, `Routing Warnings`, and `Failed Reminder Emails` (`email_outbox_status === 'FAILED'`).

---

## 2. Screen-Level Behavioral Alignment (`R3-02` to `R3-10`)

### 2.1 Candidate Onboarding (`CandidateCreatePage` — `P1-E` / `R3-04`)
- `SubjectAuthorityPreview` queries `GET /subjects/routing-preview`:
  - **Under `P1-E` Option A:** Unmapped/inactive Assistant Dean renders red error alert and disables `Create Candidate`.
  - **Under `P1-E` Option B:** Unmapped/inactive Assistant Dean renders amber warning (`"Routing unavailable — saves to QC_DRAFT only; Step 2 Dispatch & Directives remain blocked"`). Sub-option B1 permits `Submit to Dean`; Sub-option B2 disables `Submit to Dean` until active routing resolves.

### 2.2 Candidate Detail (`CandidateDetailPage` — Stage-Based Field Locking `R3-07`)
- **Tab 1 Metadata Editor & `P1-C` (`R3-06`, `R3-07`):**
  - Renders fields strictly per the **13-stage Field Matrix**: e.g., in `REPORTS_PENDING` / `READY_FOR_VIVA`, only `candidate_email` & `candidate_phone` are editable (`change_reason` required); `candidate_name`, `registration_number`, `research_centre`, `supervisor`, `thesis_title` are read-only; `subject_id` displays **`Request Subject Correction`** CTA (`MANAGER` only).
  - Pending subject correction request card offers **`Withdraw / Cancel Request`** (`POST /subject-correction-requests/{id}/cancel`, `cancellation_reason` >= 10 chars, confirmation modal) strictly while `PENDING_DEAN_APPROVAL`, plus `Approve`/`Reject` actions for `DEAN`.
  - In `REJECTED_BY_DEAN` *(when `PBD-05`=A)*, `VC_REJECTED`, `SUBMITTED_TO_DEAN`, `CLOSED`, and `CANCELLED`, all `Edit Metadata`, `Upload`, and `Committee Review` actions are hidden.

- **Tab 2 Step 1 & VC e-Office Two-Mode UI (`R3-02`):**
  - Displays immutable `e-Office Rounds History` (`Round #`, `File No.`, `Sent Date`, `Initiation Remarks`, `Initiated By`, `Outcome`, `Decision Date`, `Decision Remarks`, `Finalized By`, `Proof Download`).
  - From `DEAN_APPROVED` or `VC_RETURNED`: offers two explicit buttons — **`Initiate Sent to VC`** (`record_mode="INITIATE_ONLY"`, captures `eoffice_file_number`, `sent_to_vc_date`, `initiation_remarks`) OR **`Record Completed VC Decision`** (`record_mode="INITIATE_WITH_DECISION"`, inserts completed round frozen from birth).
  - When a `VC_EOFFICE_PENDING` round is active: displays **`Finalize Active VC Outcome`** (`POST .../rounds/{id}/decision`, edits only decision fields, locking `eoffice_file_number`, `sent_to_vc_date`, and `initiation_remarks` read-only).

- **Tab 4 Report Tracking, Late Reports (`P1-D` Option B `R3-05`) & Dynamic Outbox Badges (`R3-10`):**
  - Report upload enforces `report_received_date` bounds (`>= thesis_sent_date` for initial slots; `>= dispatch_date` for replacements; `<= today_ist()`) and displays `Original Receipt Date (v1)`.
  - **Under `P1-D` Options A1/A2:** Historical replaced rows offer `Archive Late Report` (`REPLACED_EXPERT_LATE_REPORT`, disabled after `CLOSED` under A2, allowed under A1).
  - **Under `P1-D` Option B:** Superseded historical expert rows have **NO** archival button (`OTHER` late correspondence uploaded only in **Tab 7 Document Vault** strictly pre-closure, with no replaced-expert FK link and zero notification).
  - **Reminder History & Overdue Tables (`OverdueRemindersPage` & Tab 4):** Renders dynamic badge **`EMAIL_FAILED (${email_attempt_count}/${email_max_attempts} Attempts)`** from live `email_outbox` counts (e.g., `1/3` on immediate permanent failure or `3/3` / `5/5` on exhaustion), showing scrubbed `email_error_message` tooltip and optional **`Retry Email Dispatch`** button (`P1-F`=A) for `MANAGER`/`DEAN`.

- **Tab 5 VIVA Scheduling & `PBD-08` Datepicker Options (`R3-03`):**
  - Strictly lists 3 active experts when `READY_FOR_VIVA` (`3/3` reports received).
  - **Under `PBD-08` Option A:** Datepicker `min = max(today_ist(), max_report_received_date)`.
  - **Under `PBD-08` Option B:** Datepicker `min = max_report_received_date`; choosing `< today_ist()` shows warning + mandatory `backdate_reason` textarea.
  - **Under `PBD-08` Option C:** Datepicker `min = max_report_received_date`; choosing `< today_ist()` shows amber alert checking for an `APPROVED` `override_request_id` for that exact date. If absent, `Schedule VIVA` stays disabled and offers **`Request Dean Past-Date Override`** (`POST /viva-date-override-requests`); `DEAN` approves/rejects on candidate dossier / approval queue (`Approve`/`Reject` with remarks). Post-closure rescheduling (`PBD-03`=B) renders identical `PBD-08` datepicker & `RESCHEDULE` override rules.
