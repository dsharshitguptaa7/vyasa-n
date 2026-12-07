# P1R2 — VYASAᴺ SAMIKSHA Ph.D. Process Management: Frontend Screen Specification

**Document:** `P1R2_PhD_Frontend_Screen_Specification.md`  
**Revision:** `R2` (Synchronizes all `13` persisted stage counts, adds `P1-E` Option A vs B UI states, two-step `P1-C` Subject Correction UI, `PBD-08` Past VIVA Date calendar rules, `PBD-05` `REJECTED_BY_DEAN` edit/upload locks, `EmailOutbox` permanent failure badges + `P1-F` retry button, and `P1-D` post-closure late report view)  
**Module Root:** `frontend/src/modules/sama-veda/phd/`  
**Shell & Kit:** `WorkspaceShell`, `UnifiedSidebar`, `AuthorityScopedRoute`, `WorkflowActionModal`, `@vyasa/ui`  
**Date:** 2026-12-03 (IST)

---

## 1. Authenticated Shell, Navigation & Role Route Map

Registered in [App.tsx](file:///c:/Projects/VYASA/frontend/src/App.tsx) inside `PersistentWorkspaceOrGuestOutlet` + `<AuthorityScopedRoute>` (**strictly outside `DualModeOutletLayout`**). Navigation items in `getSamikshaNavItems(auth)` ([navigation.ts](file:///c:/Projects/VYASA/frontend/src/config/navigation.ts)) render only for `MANAGER`, `ASSISTANT_DEAN`, `DEAN`, and `VICE_CHANCELLOR` (never `super_admin` without authority role, `applicant`, `sama_content_*`, or guests).

*(Route table matches `P1R1` & `P1R2 RBAC` 1:1 across all 10 routes: `/phd`, `/candidates`, `/candidates/new`, `/candidates/:id`, `/dean-approvals` [`DEAN | MANAGER(RO) | VC(RO)`], `/vc-eoffice`, `/reports-monitoring`, `/overdue-reminders`, `/viva-queue`, `/directives`.)*

---

## 2. Synchronized Stage Badges & 13-Stage Dashboard Funnel (`PhdDashboardPage`)

- `<PhdStageBadge />` renders all **13 persisted workflow stages**: `QC_DRAFT`, `SUBMITTED_TO_DEAN`, `RETURNED_BY_DEAN`, `REJECTED_BY_DEAN`, `DEAN_APPROVED`, `VC_EOFFICE_PENDING`, `VC_RETURNED` (`"VC Returned (e-Office)"`), `VC_REJECTED`, `VC_APPROVED`, `REPORTS_PENDING`, `READY_FOR_VIVA`, `CLOSED`, `CANCELLED`.
- `THESIS_DISPATCHED` renders in the timeline/activity log as a milestone badge and contributes to the **`Thesis Dispatched (Cumulative)` KPI card**, never as a contradictory `0`-count funnel stage.
- Additional operational KPI/alert indicators: **`Pending Subject Corrections`**, **`Routing Unavailable Warnings`**, and **`Failed Reminder Emails`** (`email_outbox.status === 'FAILED'`).

---

## 3. Screen-Level Updates Across Roles (R2 Corrections)

### 3.1 Manager — Candidate Create (`CandidateCreatePage`) & Dossier (`CandidateDetailPage`)
- **`P1-E` Inactive/Unassigned Assistant Dean UI:**
  - `SubjectAuthorityPreview` checks `routing-preview` status (`is_routable`, `is_authority_active`, `is_user_active`).
  - Under **`P1-E` Option A:** Shows red blocking alert (`"Cannot onboard candidate: Cluster '<name>' lacks an active Assistant Dean account. Contact Super Admin."`) and disables `Create Candidate`.
  - Under **`P1-E` Option B:** Shows amber warning banner allowing `Save as QC_DRAFT`, while clearly stating Step 2 Dispatch and Directives remain blocked until resolved.
- **`PBD-05` `REJECTED_BY_DEAN` Terminal Edit Lock:**
  - When `PBD-05` Option A is active and `workflow_stage === 'REJECTED_BY_DEAN'`, `Edit Metadata`, `Upload QC Doc`, `Committee Review`, and `Resubmit to Dean` buttons are hidden/removed (read-only banner with Dean rejection remarks).
- **Tab 1 & `P1-C` Two-Step Subject Correction Modal:**
  - Direct subject edit allowed in `Edit Metadata` **only** pre-dispatch (`QC_DRAFT`..`VC_APPROVED`).
  - In `REPORTS_PENDING` / `READY_FOR_VIVA`, the subject field is read-only with a **`Request Subject Correction`** CTA (`MANAGER` only) opening a modal: selects `requested_subject_id` (previewing new active Assistant Dean), requires `reason` (`>= 10` chars), and confirms `"Subject and Assistant Dean jurisdiction will remain unchanged until Dean approves this request."` Pending/historical correction requests display cleanly in Tab 1 & Dean Approval Queue.
- **Tab 2 Multi-Round VC e-Office UI:**
  - Displays immutable `e-Office Rounds History` table (`Round #`, `File No.`, `Sent Date`, `Initiated By`, `Outcome`, `Decision Date`, `Finalized By`, `Proof Download`).
  - Separate actions: **`Initiate VC e-Office Round`** (`POST /vc-eoffice/rounds`) and **`Finalize Active VC Outcome`** (`POST /vc-eoffice/rounds/{id}/decision`). Once decided, all fields on that round become permanently read-only!
- **Tab 4 Report Tracking, Receipt Dates, Permanent Email Failure & Late Report Archive:**
  - Report upload modal enforces `report_received_date` bounds (`>= thesis_sent_date` for initial experts; `>= assignment.dispatch_date` for replacements; `<= today_ist()`) and displays `Original Receipt Date (v1)` alongside `Current Receipt Date` on corrections (`correction_reason` required).
  - Replaced historical expert rows display **`Archive Late Report`** action *(even when `CLOSED`, if **`P1-D`=A1**)* opening an archival modal explicitly labeled `"Archival Only — Does not affect 3/3 report completion, VIVA selection, or case closure"`.
  - `Reminder Events & Delivery Log` displays **`EMAIL_FAILED (3/3 Attempts)`** badges with scrubbed error details and, if **`P1-F`=A**, an audited **`Retry Email Dispatch`** button for `MANAGER`/`DEAN`.
- **Tab 5 VIVA Scheduling & `PBD-08` Past Date UI:**
  - Under **`PBD-08` Option A:** Date picker `min = max(today_ist(), max_report_received_date)` (past dates disabled).
  - Under **`PBD-08` Option B / C:** Date picker `min = max_report_received_date`; selecting `< today_ist()` triggers an amber warning and reveals a required justification input (`backdate_reason` / Dean override note).

### 3.2 Dean, Assistant Dean & VC Views
- **Dean (`/dean-approvals`, `/directives`):** Adds dedicated **`Subject Correction Requests`** tab/queue (`Approve`/`Reject` with remarks -> immediately updates candidate subject & shifts Assistant Dean jurisdiction); shows read-only e-Office finalized rounds; `MANAGER` & `VICE_CHANCELLOR` view `/dean-approvals` strictly read-only.
- **Assistant Dean (`/phd`, `/overdue-reminders`, `/directives`):** Header badge shows active cluster scope; if a post-dispatch subject correction transfers a candidate out or into their cluster, list refreshes cleanly; open directives on `CLOSED` candidates follow **`P1-B`** lock/continuation rules with explicit banner.
- **Vice Chancellor (`/phd`, `/dean-approvals`, `/vc-eoffice`):** Executive read-only tracking across all 13 stages and multi-round VC e-Office proofs (`Update` buttons hidden unless **`PBD-02`** grants VC write access).
