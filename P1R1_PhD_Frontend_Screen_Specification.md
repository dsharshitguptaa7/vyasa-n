# P1R1 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Frontend Screen Specification

**Document:** `P1R1_PhD_Frontend_Screen_Specification.md`  
**Revision:** `R1` (Reconciles Dean Queue & VC e-Office RBAC, distinct `VC_EOFFICE_PENDING`/`VC_RETURNED`/`VC_REJECTED` badges & tabs, VIVA date `min=today_ist()` & reschedule modal, replaced-expert late report archival UI, post-dispatch subject lock, and all 14 dashboard funnel stages)  
**Module Root:** `frontend/src/modules/sama-veda/phd/`  
**Shell & Kit:** `WorkspaceShell`, `UnifiedSidebar`, `AuthorityScopedRoute`, `WorkflowActionModal`, `@vyasa/ui`  
**Date:** 2026-12-03 (IST)

---

## 1. Routing & Navigation Guard ([App.tsx](file:///c:/Projects/VYASA/frontend/src/App.tsx) & [navigation.ts](file:///c:/Projects/VYASA/frontend/src/config/navigation.ts))

- All Ph.D. routes live inside `PersistentWorkspaceOrGuestOutlet` wrapped in `<AuthorityScopedRoute>`, **never** inside `DualModeOutletLayout`.
- `getSamikshaNavItems(auth)` adds Ph.D. items strictly when `auth.isManager || auth.isAssistantDean || auth.isDean || auth.isViceChancellor`. `super_admin` without an operational authority role sees configuration screens in `/admin/atharva/*` only.

| Route | Component | Allowed Roles (Matches RBAC & API 1:1) |
| :--- | :--- | :--- |
| `/modules/sama-veda/phd` | `PhdDashboardPage` | `MANAGER`, `ASSISTANT_DEAN`, `DEAN`, `VICE_CHANCELLOR` |
| `/modules/sama-veda/phd/candidates` | `CandidateDirectoryPage` | `MANAGER`, `ASSISTANT_DEAN`, `DEAN`, `VICE_CHANCELLOR` |
| `/modules/sama-veda/phd/candidates/new` | `CandidateCreatePage` | `MANAGER` |
| `/modules/sama-veda/phd/candidates/:id` | `CandidateDetailPage` | `MANAGER`, `ASSISTANT_DEAN`, `DEAN`, `VICE_CHANCELLOR` |
| `/modules/sama-veda/phd/dean-approvals` | `DeanApprovalQueuePage` | `DEAN`, `MANAGER` *(read-only)*, `VICE_CHANCELLOR` *(read-only)* |
| `/modules/sama-veda/phd/vc-eoffice` | `VcEofficeOverviewPage` | `VICE_CHANCELLOR`, `DEAN`, `MANAGER` |
| `/modules/sama-veda/phd/reports-monitoring` | `ExpertReportsMonitoringPage` | `MANAGER`, `ASSISTANT_DEAN`, `DEAN`, `VICE_CHANCELLOR` |
| `/modules/sama-veda/phd/overdue-reminders` | `OverdueRemindersPage` | `ASSISTANT_DEAN`, `MANAGER`, `DEAN`, `VICE_CHANCELLOR` |
| `/modules/sama-veda/phd/viva-queue` | `VivaSchedulingQueuePage` | `MANAGER`, `DEAN` *(VC read-only via dashboard/directory)* |
| `/modules/sama-veda/phd/directives` | `DirectivesConsolePage` | `DEAN`, `ASSISTANT_DEAN`, `MANAGER` *(read-only)*, `VICE_CHANCELLOR` *(read-only)* |

---

## 2. Synchronized Stage Badges, Labels & Dashboard KPIs (Correction A & M)

All screens share `<PhdStageBadge />` displaying consistent labels across the exact 14 stages:
- `QC_DRAFT` (Slate), `SUBMITTED_TO_DEAN` (Blue), `RETURNED_BY_DEAN` (Amber), `REJECTED_BY_DEAN` (Red)
- `DEAN_APPROVED` (Teal), `VC_EOFFICE_PENDING` (Indigo), `VC_RETURNED` (Orange — clearly labeled `"VC Returned (e-Office)"`, distinct from `"Returned by Dean"`), `VC_REJECTED` (Red), `VC_APPROVED` (Emerald)
- `THESIS_DISPATCHED` (Cyan), `REPORTS_PENDING` (Purple), `READY_FOR_VIVA` (Green), `CLOSED` (Navy/Locked), `CANCELLED` (Muted Gray)

**Dashboard (`PhdDashboardPage`) Funnel & KPI Reconciliation:**
- **Top KPIs:** `Total Active Candidates`, `Pending Dean Approvals`, `Pending VC e-Office`, `VC Returned (Action Needed)`, `Reports Pending`, `Overdue Reports (>15d)`, `Ready for VIVA`, `Closed Cases (VIVA Scheduled)`.
- **Full Stage Funnel Card:** Renders counts for **every** non-collapsed stage (`QC_DRAFT`, `SUBMITTED_TO_DEAN`, `RETURNED_BY_DEAN`, `REJECTED_BY_DEAN`, `DEAN_APPROVED`, `VC_EOFFICE_PENDING`, `VC_RETURNED`, `VC_REJECTED`, `VC_APPROVED`, `THESIS_DISPATCHED`, `REPORTS_PENDING`, `READY_FOR_VIVA`, `CLOSED`, `CANCELLED`), matching `kpis.stage_counts` 1:1.

---

## 3. Manager Screens

1. **Ph.D. Dashboard (`/modules/sama-veda/phd`):** Institutional KPIs, full 14-stage funnel, action tabs (`Returned by Dean`, `Returned by VC`, `Ready for Step 2 Dispatch`, `Overdue (>15d)`, `Ready for VIVA`), `+ Add Candidate` CTA. Filters: `Batch`, `Subject`, `Research Centre`.
2. **Candidate Directory (`/candidates`):** Filterable `TableCard` (`workflow_stage` dropdown with all 14 stages, `Subject`, `Research Centre`, `Batch`, `Overdue > 15d`, `Include Cancelled`). Zero delete controls.
3. **Add Candidate (`/candidates/new`):** Manual onboarding form (no `users.id` needed) with live `SubjectAuthorityPreview` showing owning Cluster & active Assistant Dean (`P1-E` rule banner/block if inactive or unassigned), plus Research Centre & Supervisor quick-add modals.
4. **Candidate Detail (`/candidates/:id` — 7 Role-Gated Tabs):**
   - **Tab 1 Overview & History:** Metadata editor (`subject_id` locked once `REPORTS_PENDING`/`READY_FOR_VIVA`; shows `Request Subject Correction` trigger per **`P1-C`**), `Cancel Case`, and timeline with filter (`All Events` vs `Stage Changes Only` using `event_category`).
   - **Tab 2 Quality Check & Step 1 (Manager → Dean → VC e-Office):**
     - QC Document Vault (`QUALITY_CHECK_DOSSIER`, `COMMITTEE_REVIEW_MINUTES` badge indicating required/optional per **`P1-A`**, `PLAGIARISM_REPORT`), Committee Review form, Step 1 Dean approval rounds history (`Round 1`, `Round 2`...), and **Multi-Round VC e-Office History Table + Active Round Panel** (`Round #`, `File No.`, `Sent Date`, `Status`, `Decision Date`, `Proof Download`, `Remarks`). When `VC_RETURNED`, displays distinct orange alert banner with options to `Re-forward Clarification to VC e-Office (Round N+1)` or `Revise & Resubmit to Dean`.
   - **Tab 3 Thesis Dispatch & Experts:** Step 2 initiation form (disabled until `VC_APPROVED` with proof), 3 Active Expert cards (`Slot 1`, `Slot 2`, `Slot 3`) with `Replace Expert` modal (`replacement_reason`, `dispatch_date`), and collapsible **`Replaced / Historical Experts`** audit table (never deleted).
   - **Tab 4 Report Tracking & Reminders:** Independent Slot 1/2/3 evaluation panels (`Record Report` / `Correct Report` modal requiring `correction_reason` & keeping version `v1/v2+`), **`Archive Late Report`** button on superseded historical rows (enabled per **`P1-D`**, clearly badged `"Archival Only — Does Not Count Toward 3/3"`), and **Reminder History** table showing `Reminder Event Date (IST)`, `Event Status`, `Days Pending`, `Baseline Policy`, and expandable **Delivery Attempts** (`Attempt #`, `Outcome`, `Resolved Assistant Dean`, `EmailOutbox Status`).
   - **Tab 5 VIVA Scheduling & Closure:** Enabled strictly at `READY_FOR_VIVA` (`3/3` active reports verified). Radio list of **strictly the 3 current active experts**, `viva_date` input (`min = max(today_ist(), max_report_dates)` — past VIVA dates blocked!), venue, remarks, `Schedule VIVA & Close Case` confirmation modal. If **`PBD-03`** permits post-closure rescheduling, shows `Reschedule VIVA Date` modal alongside immutable revision history (`Seq 1`, `Seq 2`...).
   - **Tab 6 Directives & Tab 7 Document Vault:** Candidate directive threads (closed-case rules per **`P1-B`**) and categorized private vault listing every version (`v1`, `v2`, ..., active `Current` badge) with authenticated Blob downloads.
5. **Report Tracking Queue (`/reports-monitoring`) & VIVA Queue (`/viva-queue`):** Dedicated Manager filterable queues with quick-action modals.

---

## 4. Assistant Dean Screens (Cluster-Scoped)

1. **Assigned Candidate Overview (`/phd` & `/candidates`):** Header badge `"Scoped to Cluster(s): ..."`, cluster-filtered KPIs & `TableCard`. Read-only on dossiers & private documents.
2. **Pending & Overdue Reports (`/reports-monitoring` & `/overdue-reminders`):** Tabs for `Pending Reports`, `Overdue (Day 16+)`, and `Reminder Events & Delivery Log` (showing exact `Attempt Outcome` and `EmailOutbox` delivery state).
3. **Dean Directives & Response (`/directives`):** Two-pane formal thread view ([AuthorityDirectivesPage.tsx](file:///c:/Projects/VYASA/frontend/src/features/directives/AuthorityDirectivesPage.tsx) pattern) scoped to cluster candidates. Response composer allows remarks + optional `DIRECTIVE_ATTACHMENT`; displays closed-candidate notice per **`P1-B`** or closed-directive lock.

---

## 5. Dean Screens

1. **Quality Check Approval Queue (`/dean-approvals`):** Full review tabs (`Pending Approval`, `Dean Approved / VC Pending`, `VC Returned`, `Returned by Dean`, `Rejected`), `Approve / Return / Reject` via `WorkflowActionModal`, plus `Record/Update VC e-Office` modal. *(Note: `MANAGER` & `VICE_CHANCELLOR` accessing `/dean-approvals` see the identical queue in strict read-only mode, matching `GET /step1/dean-queue`.)*
2. **Institutional Overview & Expert Monitoring (`/candidates`, `/reports-monitoring`):** Adds `Subject Cluster` and `Assistant Dean` filters + direct `Issue Formal Directive` trigger.
3. **Assistant Dean Directives & Closure (`/directives`):** Issue directive modal (blocked when candidate `CLOSED`/`CANCELLED`), follow-up remarks, and `Review & Close Directive` (`WorkflowActionModal`).

---

## 6. Vice Chancellor Screens

1. **Approval Overview (`/phd`, `/dean-approvals`):** Executive read-only KPI dashboard, 14-stage funnel, and Step 1 / VC e-Office oversight queues.
2. **VC e-Office Tracking (`/vc-eoffice`):** Dedicated ledger of all e-Office rounds (`VC_EOFFICE_PENDING`, `VC_APPROVED`, `VC_RETURNED`, `VC_REJECTED`), `eoffice_file_number`, dates, and authenticated proof downloads. Action controls (`Update VC e-Office`) remain hidden for VC unless **`PBD-02`** grants VC write permission.
