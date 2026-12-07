# P1 — VYASAᴺ SAMIKSHA Ph.D. Process Management: Frontend Screen Specification

**Document:** `P1_PhD_Frontend_Screen_Specification.md`  
**Phase:** P1 — Complete Technical & Functional Design (Design-Only; Zero Implementation)  
**Module Root:** `frontend/src/modules/sama-veda/phd/`  
**UI Kit & Shell:** `WorkspaceShell`, `UnifiedSidebar`, `AuthorityScopedRoute`, `WorkflowActionModal`, `@vyasa/ui` (`PageContainer`, `SectionHeading`, `TableCard`, `Card`, `Badge`, `Button`, `Input`, `Select`, `Modal`, `Toast`, `LoadingState`, `EmptyState`, `ErrorState`)  
**Date:** 2026-12-03 (IST)

---

## 1. Routing, Shell & Navigation Integration

### Critical Routing Guard Requirement ([App.tsx](file:///c:/Projects/VYASA/frontend/src/App.tsx#L364-L535))
- **NEVER** register Ph.D. routes under `<Route element={<DualModeOutletLayout />}>` (which renders guest `PublicShell`).
- Register all Ph.D. routes under `PersistentWorkspaceOrGuestOutlet` alongside authenticated workspace routes, wrapped in `<AuthorityScopedRoute allowedRoles={...}>`.
- `WorkspaceShell` + `UnifiedSidebar` remain persistent. Add a dedicated **"Ph.D. Process Management"** subsection inside `getSamikshaNavItems(auth)` ([navigation.ts](file:///c:/Projects/VYASA/frontend/src/config/navigation.ts#L431-L499)), strictly gated by `auth.isManager || auth.isAssistantDean || auth.isDean || auth.isViceChancellor` (excluding `applicant`, `super_admin` without authority role, `sama_content_*`, and guests).

### Canonical Route Map (`frontend/src/modules/sama-veda/phd/routes.tsx`)

| Route Path | Screen Component | Allowed Roles (`AuthorityScopedRoute`) | Sidebar Entry Label |
| :--- | :--- | :--- | :--- |
| `/modules/sama-veda/phd` | `PhdDashboardPage` | `MANAGER`, `ASSISTANT_DEAN`, `DEAN`, `VICE_CHANCELLOR` | `Ph.D. Overview` |
| `/modules/sama-veda/phd/candidates` | `CandidateDirectoryPage` | `MANAGER`, `ASSISTANT_DEAN`, `DEAN`, `VICE_CHANCELLOR` | `Candidates` *(scoped for AD)* |
| `/modules/sama-veda/phd/candidates/new` | `CandidateCreatePage` | `MANAGER` | `Add Candidate` *(Manager only)* |
| `/modules/sama-veda/phd/candidates/:id` | `CandidateDetailPage` *(multi-tab operational dossier covering Quality Check, VC e-Office, Thesis Dispatch, Experts, Reports, VIVA, Directives, Documents, History)* | `MANAGER`, `ASSISTANT_DEAN`, `DEAN`, `VICE_CHANCELLOR` | *(Accessed from tables)* |
| `/modules/sama-veda/phd/dean-approvals` | `DeanApprovalQueuePage` | `DEAN`, `MANAGER` *(view submitted status)*, `VICE_CHANCELLOR` *(read-only overview)* | `Quality Check Approvals` *(Dean / VC)* |
| `/modules/sama-veda/phd/vc-eoffice` | `VcEofficeOverviewPage` | `VICE_CHANCELLOR`, `DEAN`, `MANAGER` | `VC e-Office Tracking` |
| `/modules/sama-veda/phd/reports-monitoring` | `ExpertReportsMonitoringPage` | `MANAGER`, `ASSISTANT_DEAN`, `DEAN`, `VICE_CHANCELLOR` | `Expert Reports & Overdue` |
| `/modules/sama-veda/phd/overdue-reminders` | `OverdueRemindersPage` | `ASSISTANT_DEAN`, `MANAGER`, `DEAN`, `VICE_CHANCELLOR` | `Overdue & Reminder History` |
| `/modules/sama-veda/phd/viva-queue` | `VivaSchedulingQueuePage` | `MANAGER`, `DEAN` *(read/optional schedule)* | `VIVA Scheduling` *(Manager / Dean)* |
| `/modules/sama-veda/phd/directives` | `DirectivesConsolePage` | `DEAN`, `ASSISTANT_DEAN`, `MANAGER` *(read-only)*, `VICE_CHANCELLOR` *(read-only)* | `Dean Directives` |

---

## 2. Shared Cross-Cutting UI Rules

- **Standard Shell States:** Every screen uses `@vyasa/ui` `PageContainer` + `SectionHeading`, `TableCard` (`loading`, `isEmpty`, `emptyTitle`, `emptyDescription`), `ErrorState` with explicit `Retry` button on API failures, `Toast` feedback on mutations, and `WorkflowActionModal` for stateful remarks/confirmations.
- **No Synthetic Data:** All KPIs default to real API database counts (`0` shown honestly when empty).
- **Dynamic Assistant Dean Badge:** Candidate headers and creation previews always show the **live resolved Assistant Dean** from `Subject → SubjectCluster → Assistant Dean`, with an amber warning banner if the mapped `User` is inactive or unassigned.
- **Private Document Downloads:** Every file button calls `GET /api/modules/sama-veda/phd/documents/{document_id}/download` with the Bearer token via Blob fetch (never raw unauthenticated links).

---

## 3. Manager Screens

### 3.1 Manager — Ph.D. Dashboard (`/modules/sama-veda/phd`)
- **Purpose:** University-wide operational command center across Step 1, Step 2, overdue evaluations, and ready-for-VIVA cases.
- **Main Components:**
  - Role header showing `"Institutional Operational Scope"` + quick CTA `+ Add Candidate` (`MANAGER` only).
  - KPI strip (`Card` grid): Total Active Candidates, Pending Dean Approvals, Pending VC e-Office, Reports Pending, Overdue Reports (`> 15` Days), Ready for VIVA, VIVA Scheduled / Closed.
  - Stage Funnel Breakdown card (`QC_DRAFT`, `SUBMITTED_TO_DEAN`, `RETURNED_BY_DEAN`, `VC_EOFFICE_PENDING`, `REPORTS_PENDING`, `READY_FOR_VIVA`, `CLOSED`).
  - Action Queues (`TableCard` tabs): `Returned by Dean`, `Ready for Step 2 Dispatch`, `Overdue (>15d)`, `Ready for VIVA`.
- **Filters:** Optional `Admission Batch`, `Subject`, `Research Centre` filter bar affecting funnel & queues.
- **Empty State:** `"No Ph.D. candidates registered yet"` with primary button `Register First Candidate`.
- **Loading/Error State:** `LoadingState` skeleton cards + `ErrorState` retry.
- **Permission Restrictions:** Edit/create CTAs rendered only for `MANAGER`.

### 3.2 Manager — Candidate Directory (`/modules/sama-veda/phd/candidates`)
- **Purpose:** Searchable, paginated master ledger of all registered Ph.D. candidates.
- **Main Components:** Search input (`case_code`, `registration_number`, `name`, `email`, `supervisor`), filter controls, `TableCard`.
- **Filters:** `Workflow Stage`, `Step 1 Status`, `Step 2 Status`, `Subject`, `Research Centre`, `Admission Batch`, `Overdue > 15d Only`, `Include Cancelled`.
- **Table Columns:** `Case Code`, `Reg. No.`, `Candidate Name`, `Subject & Cluster`, `Supervisor & Research Centre`, `Batch`, `Current Stage (Badge)`, `Step 2 Reports (e.g., 2/3)`, `Max Days Pending`, `Actions (View Dossier)`.
- **Actions:** Navigate to `CandidateDetailPage`, navigate to `CandidateCreatePage` (`MANAGER`), export CSV (client-side current view only—if explicitly approved).
- **Empty / Loading / Error States:** Built into `TableCard` (`"No candidates match your filters"` + `Reset Filters`).
- **Permission Restrictions:** Manager sees all; Assistant Dean scoped by API; no delete button anywhere.

### 3.3 Manager — Add Candidate (`/modules/sama-veda/phd/candidates/new`)
- **Purpose:** Manual onboarding form creating a fresh candidate dossier without requiring a candidate VYASA login.
- **Main Components:**
  - Candidate Identity Section (`candidate_name`, `registration_number` with real-time format/duplicate feedback, `enrollment_number`, `candidate_email`, `candidate_phone`, `admission_batch`, `admission_date`, `research_mode`, `thesis_title`).
  - Academic Mapping Card: `Subject` dropdown (`nivaran_subjects`) -> live read-only **`SubjectAuthorityPreview`** card showing owning `Subject Cluster` and resolved active `Assistant Dean` (name/email/active status). Blocks save if subject is unmapped or Assistant Dean user is inactive.
  - Research Centre & Supervisor Card: Select existing `sama_phd_research_centres` / `sama_phd_supervisors` OR click inline quick-add modal (`+ Add Research Centre`, `+ Add Supervisor`).
- **Actions:** `Create Candidate Dossier (Draft)` -> redirects to `/modules/sama-veda/phd/candidates/:id`.
- **Validation / Error States:** Inline field errors for `409 PHD_REG_NO_DUPLICATE` and `422 PHD_ROUTING_INACTIVE_OR_UNASSIGNED`.
- **Permission Restrictions:** Route wrapped strictly in `allowedRoles={['MANAGER']}`.

### 3.4 Manager — Candidate Detail & Embedded Operational Workspaces (`/modules/sama-veda/phd/candidates/:id`)
To avoid fragmented navigation, `CandidateDetailPage` provides a persistent candidate summary banner (Registration No., Subject, Live Resolved Assistant Dean, Stage Badge, Version) and role-aware tabs covering the full workflow:
1. **Tab 1 — Overview & Stage History:** Candidate metadata (`Edit Metadata` modal for Manager when unlocked; `Cancel Case` modal with reason), `sama_phd_candidate_stage_history` chronological audit timeline.
2. **Tab 2 — Quality Check Management (Step 1):**
   - **Purpose:** Manager manages QC documents, Committee Review, submission to Dean, and manual VC e-Office tracking.
   - **Main Components:** Document upload dropzone (`QUALITY_CHECK_DOSSIER`, `COMMITTEE_REVIEW_MINUTES`, `PLAGIARISM_REPORT`), Committee Review form (`committee_name`, `meeting_date`, dynamic member table, `review_outcome`, `remarks`, linked doc), `Step1ApprovalRounds` history cards showing Dean remarks (highlighted alert banner if `RETURNED_BY_DEAN`), and `VC e-Office Tracking` card (`eoffice_file_number`, `sent_to_vc_date`, `vc_status`, `vc_decision_date`, `VC_EOFFICE_PROOF` upload).
   - **Actions:** `Save Committee Review`, `Submit Case to Dean` (`WorkflowActionModal`), `Update VC e-Office Status` (`VcEofficeModal`).
   - **Restrictions:** Locked when `SUBMITTED_TO_DEAN` or `CLOSED`; VC e-Office disabled until `DEAN_APPROVED`.
3. **Tab 3 — Thesis Dispatch & Expert Management (Step 2):**
   - **Purpose:** Initiate Step 2 (`Thesis Sent Date` + Dispatch Proof + 3 manual experts) and manage slot-level expert replacements with full history.
   - **Main Components:**
     - **Step 2 Dispatch Header:** `thesis_sent_date`, `dispatch_reference`, `THESIS_DISPATCH_PROOF` upload, `thesis_dispatch_remarks`.
     - **Active Expert Panel (3 Cards: Slot 1, Slot 2, Slot 3):** Expert Name, Designation, Institution, Email, Phone, Specialization, Dispatch Date, Status Badge, Pending Days (`IST`). Action button: `Replace Expert` (`ExpertReplacementModal` requiring new expert details + mandatory `replacement_reason` + `dispatch_date`).
     - **Historical / Replaced Experts Ledger (`TableCard`):** Collapsible table clearly labelled `"Replaced / Historical Experts (Read-Only Audit)"` showing `Slot`, `Seq`, `Expert Name`, `Institution`, `Dispatch Date`, `Replaced At`, `Replacement Reason`, `Superseded Evaluation Status`.
   - **Restrictions:** Locked until `step1_status === 'VC_APPROVED'`; frozen in `CLOSED`/`CANCELLED`.
4. **Tab 4 — Report Tracking & Reminder History:**
   - **Purpose:** Track all 3 experts' reports independently (`PENDING` vs `RECEIVED`) and inspect Day-16+ reminders sent to Assistant Dean.
   - **Main Components:** Three independent `ExpertEvaluationCard` panels (`Record / Update Report` button opens `ReportUploadModal` requiring `report_received_date`, `recommendation`, `remarks`, `EXPERT_REPORT` file; displays document version `v1`, `v2` + Download button) + `ReminderHistoryTable` (`reminder_date_ist`, `days_pending_at_send`, `baseline_policy_used`, `recipient_name_snapshot`, `dispatch_status`, `email_outbox_status`).
5. **Tab 5 — VIVA Scheduling & Closure:**
   - **Purpose:** Select 1 of the 3 current experts and record `viva_date` to close the case.
   - **Main Components:** Readiness checklist banner (`3/3 Current Expert Reports Received`), radio/select card strictly listing ONLY the 3 `is_current === true` experts, `viva_date` picker, `viva_venue_or_mode`, `remarks`, optional `VIVA_SUPPORTING` upload, and `Schedule VIVA & Close Case` (`WorkflowActionModal` warning that scheduling closes the case permanently).
   - **Restrictions:** Disabled (`409` guard + disabled button with explanation `"All 3 active expert reports must be received before scheduling VIVA"`) until 3/3 reports exist.
6. **Tab 6 — Directives & Tab 7 — Private Document Vault:**
   - Chronological candidate-scoped Dean–Assistant Dean directives (`DirectiveThreadPanel`) and categorized versioned document vault (`DocumentVaultPanel`) with role-gated actions.

### 3.5 Manager Dedicated Queue Views (`/reports-monitoring` & `/viva-queue`)
- **Report Tracking & Overdue Queue (`/modules/sama-veda/phd/reports-monitoring`):**
  - **Columns:** `Case Code`, `Candidate Name`, `Subject`, `Slot #`, `Expert Name & Institution`, `Baseline Date`, `Days Pending (IST)`, `Overdue Badge (>15d)`, `Report Status`, `Actions (Record Report / Open Dossier)`.
  - **Filters:** `Status (Pending/Received)`, `Overdue Only (>=16d)`, `Subject`, `Batch`.
- **VIVA Scheduling Queue (`/modules/sama-veda/phd/viva-queue`):**
  - Lists candidates in `READY_FOR_VIVA` (all 3 reports received) and recently `CLOSED` (`VIVA_SCHEDULED`) cases with direct `Schedule VIVA` modal trigger.

---

## 4. Assistant Dean Screens (`ASSISTANT_DEAN` — Strictly Cluster-Scoped)

All Assistant Dean screens show a subtle scope pill in the header: `"Scoped to Cluster: <Cluster Name(s)>"`.

### 4.1 Assigned Candidate Overview (`/modules/sama-veda/phd` & `/candidates`)
- **Purpose:** Read-only monitoring of Ph.D. candidates belonging to the Assistant Dean's active Subject Cluster(s).
- **Main Components:** Scoped KPI cards (`Assigned Candidates`, `Pending Reports in My Cluster`, `Overdue > 15 Days`, `Open Dean Directives`), `TableCard` directory.
- **Columns:** `Case Code`, `Reg. No.`, `Candidate Name`, `Subject`, `Supervisor`, `Stage`, `Pending/Received Reports (x/3)`, `Max Pending Days`, `Open Directives`, `Actions (View Dossier)`.
- **Empty State:** `"No Ph.D. candidates currently belong to your assigned Subject Cluster(s)."`
- **Restrictions:** Cannot edit candidate, upload QC/expert reports, replace experts, or schedule VIVA. Can view dossier and download documents solely within assigned cluster(s).

### 4.2 Pending Expert Reports & Overdue Reports (`/modules/sama-veda/phd/reports-monitoring` & `/overdue-reminders`)
- **Purpose:** Focused action views highlighting pending evaluations (`Pending Expert Reports` tab) and those strictly exceeding `15` calendar days in `Asia/Kolkata` (`Overdue Reports (Day 16+)` tab).
- **Main Components:** Split KPI bar (`Total Pending`, `16–30 Days Overdue`, `30+ Days Critical`), filterable `TableCard`.
- **Filters:** `Subject` (only subjects in cluster), `Pending Bucket (All Pending | Overdue >= 16d | 30+d)`, `Search`.
- **Columns:** `Case Code`, `Candidate Name`, `Subject`, `Slot`, `Expert Name`, `Thesis/Dispatch Date`, `Days Pending (IST)`, `Reminders Sent Count`, `Last Reminded (IST)`, `Action (Open Dossier)`.
- **Empty State:** `"All expert reports in your assigned subjects are on track or received."`

### 4.3 Reminder History (`/modules/sama-veda/phd/overdue-reminders` — History Tab)
- **Purpose:** Transparent audit view of every automated Day-16+ reminder sent to the Assistant Dean (or predecessor in the cluster).
- **Columns:** `Reminder Date (IST)`, `Candidate & Reg. No.`, `Slot & Expert`, `Baseline Date Used`, `Policy Applied`, `Days Pending`, `Recipient Snapshot`, `In-App Status`, `Email Delivery Status`.
- **Filters:** `Date Range`, `Candidate`, `Email Status (PENDING/SENT/FAILED)`.

### 4.4 Dean Directives & Directive Response (`/modules/sama-veda/phd/directives`)
- **Purpose:** Two-pane formal administrative directive workspace modeled after [AuthorityDirectivesPage.tsx](file:///c:/Projects/VYASA/frontend/src/features/directives/AuthorityDirectivesPage.tsx), scoped to formal Dean ↔ Assistant Dean candidate directives.
- **Main Components:**
  - Left Rail: Search & status-filtered directive list (`SAM-DIR-...`, Candidate Name & Reg. No., Priority Badge, Status Badge `OPEN`/`RESPONDED`/`UNDER_REVIEW`/`CLOSED`).
  - Right Detail Pane: Directive header (`Candidate Link`, `Subject`, `Initiating Dean`, `Status`), chronological numbered message cards (`DIRECTIVE_ISSUED`, `ASSISTANT_DEAN_RESPONSE`, `DEAN_FOLLOWUP`, `DIRECTIVE_CLOSED` with authenticated attachment download buttons), and **Formal Response Composer** (Remarks textarea `min 5 chars` + optional `DIRECTIVE_ATTACHMENT` upload + `Submit Formal Response` button with confirmation).
- **Restrictions:** Composer hidden/locked when `status === 'CLOSED'` (`"Directive closed by Dean on <IST timestamp>"`). Only active cluster owner Assistant Dean can submit responses (`403` otherwise).

---

## 5. Dean Screens (`DEAN`)

### 5.1 Quality Check Approval Queue (`/modules/sama-veda/phd/dean-approvals`)
- **Purpose:** Dedicated Step 1 review workbench for `DEAN`.
- **Main Components:** Queue tabs (`Pending Approval`, `Approved / In VC e-Office`, `Returned / Rejected`), `TableCard`, quick-inspect drawer or direct navigation to `CandidateDetailPage`.
- **Filters:** `Decision Status`, `Subject`, `Research Centre`, `Search`.
- **Columns:** `Case Code`, `Candidate & Reg. No.`, `Subject & Cluster`, `Committee Outcome`, `Round #`, `Submitted By & Date (IST)`, `VC e-Office Status`, `Actions (Review / Approve / Return / Reject)`.
- **Actions:** Opens review modal (`WorkflowActionModal`) with mandatory `remarks` for `Approve`, `Return for Correction`, or `Reject`; plus `Update VC e-Office` action on `DEAN_APPROVED` rows.
- **Empty State:** `"No Step 1 Quality Check submissions are currently awaiting Dean review."`

### 5.2 Candidate Overview & Expert Report Monitoring (`/candidates` & `/reports-monitoring`)
- **Purpose:** Institutional oversight across all subjects, clusters, Step 2 progress, and overdue evaluations.
- **Additional Filters (Dean/VC):** Filter by `Subject Cluster` / `Assistant Dean` to identify bottlenecks across schools/clusters.
- **Actions:** From any candidate row or `CandidateDetailPage`, Dean has CTA button **`Issue Directive to Assistant Dean`**.

### 5.3 Assistant Dean Directives & Review/Closure (`/modules/sama-veda/phd/directives`)
- **Purpose:** Issue new formal candidate directives to the dynamically resolved Assistant Dean, monitor responses, send follow-up remarks, and formally close directives.
- **Main Components:** `+ Issue Formal Directive` modal (select candidate -> dynamically displays owning `Subject Cluster` and active `Assistant Dean`, enters `subject_title`, `priority`, `body`, optional attachment), two-pane directive thread view, `Request Clarification / Follow-up` composer, and `Review & Close Directive` (`WorkflowActionModal` requiring `closure_remarks`).
- **Empty State:** `"No directives issued yet. Issue a formal directive from any candidate dossier or via '+ Issue Formal Directive'."`

---

## 6. Vice Chancellor (VC) Screens (`VICE_CHANCELLOR`)

### 6.1 VC Approval Overview (`/modules/sama-veda/phd` & `/dean-approvals`)
- **Purpose:** Executive read-only visibility across institutional Ph.D. throughput, Step 1 Dean approvals, overdue Step 2 bottlenecks, and VIVA pipeline.
- **Main Components:** Institutional KPI summary + Stage Funnel + read-only `DeanApprovalQueuePage` and `CandidateDirectoryPage`.
- **Restrictions:** All operational Step 1 Dean approvals, candidate creation, expert edits, and VIVA scheduling controls are hidden (no mutation permissions unless Policy Decision grants VC e-Office update rights).

### 6.2 VC e-Office Approval Tracking (`/modules/sama-veda/phd/vc-eoffice`)
- **Purpose:** Focused tracking ledger showing Step 1 cases `DEAN_APPROVED` awaiting/having university e-Office VC determination.
- **Filters:** `VC e-Office Status (NOT_INITIATED | SENT_TO_VC | VC_APPROVED | VC_RETURNED | VC_REJECTED)`, `Subject`, `Date Range`, `Search`.
- **Columns:** `Case Code`, `Candidate & Reg. No.`, `Subject`, `Dean Approved Date`, `e-Office File No.`, `Sent to VC Date`, `VC Status Badge`, `VC Decision Date`, `Proof Document (Download)`, `Recorded By`.
- **Actions:** View proof document / open candidate dossier; (`Manager` and `Dean` see `Record / Update e-Office Status` action on this view; VC sees read-only unless e-Office write access is enabled by university policy).
