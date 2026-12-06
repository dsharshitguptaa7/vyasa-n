# P1 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Functional Requirements Specification

**Document:** `P1_PhD_Functional_Requirements.md`  
**Phase:** P1 — Complete Technical & Functional Design (Design-Only)  
**Target Module:** VYASAⁿ SAMIKSHA (`sama_veda/phd`)  
**Date:** 2026-12-03 (IST)

---

## 1. Scope & Non-Scope Statement

### In-Scope
An internal administrative workflow system for managing the Ph.D. thesis processing lifecycle after candidate registration under **SAMIKSHA**, spanning:
1. Manual candidate dossier creation and master metadata management (`Manager`).
2. **Step 1 — Pre-PhD Quality Check** (`Manager → Dean → VC e-Office manual tracking`).
3. **Step 2 — Thesis Evaluation** (`Thesis Sent Date`, dispatch proof, 3 independent manual expert slots, historical expert replacement, individual report tracking).
4. **Automated Daily Overdue Reminders** (`> 15` calendar days pending, first firing Day 16 in `Asia/Kolkata`, sent strictly to the dynamically resolved `Assistant Dean`).
5. **Formal Dean ↔ Assistant Dean Directives** linked to specific candidates.
6. **VIVA Scheduling & Automatic Case Closure** once all 3 active expert reports are received and 1 of the 3 assigned experts is selected for VIVA.

### Explicitly Out of Scope (Do Not Build)
- Candidate login, candidate self-registration, candidate dashboard, or candidate-facing notifications/tracking pages.
- External e-Office API integration (university e-Office approval is recorded manually with reference number, date, status, and proof upload).
- Legacy Excel spreadsheet bulk migration (Manager creates fresh candidate dossiers manually).
- Post-scheduling VIVA execution workflows (VIVA conducted minutes, thesis corrections after VIVA, final softbound/hardbound submission, degree notification, convocation/degree award).
- Automatic reuse of `NEON_DEV` test rows as production master data.

---

## 2. Detailed Functional Requirements

### FR-01: System Access & Entry Model
- **FR-01.1:** Only authenticated institutional users holding an active `NivaranAuthority` role (`MANAGER`, `ASSISTANT_DEAN`, `DEAN`) or active core platform role `vice_chancellor` may access Ph.D. Process Management screens and APIs.
- **FR-01.2:** Platform `super_admin`, `administrator`, `applicant`, `sama_content_admin`, and `sama_content_editor` users without an institutional authority assignment MUST be denied access (`403 Forbidden`) to operational Ph.D. data and actions.
- **FR-01.3:** Super Admin continues to manage subjects, subject clusters, and authority mappings solely via existing `/admin/atharva/*` endpoints ([atharva_admin_router.py](file:///c:/Projects/VYASA/backend/app/admin/atharva_admin_router.py)).

### FR-02: Candidate Registration & Master Metadata
- **FR-02.1:** `Manager` can manually create a Ph.D. candidate record with:
  - Candidate Full Name (required)
  - Ph.D. Registration Number (required, globally unique after `trim()` + case-insensitive normalization)
  - Candidate Email (required, format-validated; used strictly for institutional records, **never** for candidate login or notifications)
  - Candidate Phone / Contact Number (optional administrative metadata)
  - Subject (required; selected from active `nivaran_subjects`)
  - Research Centre (department or affiliated research centre; maintained via internal registry or verified entry)
  - Supervisor Name & Affiliation/Details (maintained via internal supervisor registry or verified entry; co-supervisor optional)
  - Admission Year / Batch Code / Enrolment Number / Research Mode (e.g., Full-Time / Part-Time) / Thesis Title (administrative metadata)
- **FR-02.2:** Selecting a `Subject` MUST automatically resolve and preview the owning `SubjectCluster` and currently active `Assistant Dean` via `Subject → SubjectCluster → Assistant Dean`. If the subject is inactive or lacks an active Assistant Dean with an active `User` account, candidate creation MUST warn or block submission according to routing validation rules (`422 Unprocessable Entity` / explicit configuration error).
- **FR-02.3:** Creating a candidate MUST NOT require `users.id` or `applicant_profiles.id`. Optional non-mandatory linkage may be recorded only if desired for cross-reference, never as a login prerequisite.
- **FR-02.4:** Once created, `registration_number` and `subject_id` edits after Step 1 submission are restricted/audited (registration number uniqueness checked across all non-hard-deleted records; `subject_id` changes require reason and immediately update dynamic Assistant Dean scope).

### FR-03: Step 1 — Pre-PhD Quality Check (`Manager → Dean → VC`)
- **FR-03.1:** `Manager` uploads required Step 1 quality-check dossier documents (e.g., Pre-PhD Seminar/Quality Check Report, Plagiarism Clearance Report, Coursework/NOC/Synopsis Proof, Supporting Annexures) via private `storage_service`.
- **FR-03.2:** `Manager` records Quality Check Committee details: committee name/type, meeting date, chair & member details, review outcome summary, remarks, and committee supporting file(s).
- **FR-03.3:** `Manager` formally submits the Step 1 dossier to the **Dean** (`SUBMITTED_TO_DEAN`). Submission validates that required Step 1 fields, committee review entry, and mandatory QC document(s) exist.
- **FR-03.4:** **Assistant Dean is NOT a mandatory approver** in Step 1. Assistant Deans have read-only visibility of candidates in their assigned Subject Cluster.
- **FR-03.5:** Any active `DEAN` can review a `SUBMITTED_TO_DEAN` case and perform one of three actions, all requiring written remarks:
  1. **Approve (`DEAN_APPROVED`):** Moves Step 1 forward to VC e-Office tracking (`VC_EOFFICE_PENDING`).
  2. **Return for Correction (`RETURNED_BY_DEAN`):** Sends case back to `Manager` for updated committee details or corrected documents. Manager can update and resubmit as a new approval round (retaining full prior round history).
  3. **Reject (`REJECTED_BY_DEAN`):** Marks Step 1 rejected with mandatory rejection remarks. (Administrative reactivation/new submission requires documented reason or Manager resubmission policy—see state machine.)
- **FR-03.6:** After Dean approval, **VC approval is tracked manually** using the university's existing e-Office workflow:
  - `Manager` (or `Dean`, configurable in RBAC as Manager/Dean—recommended: `Manager` records administrative e-Office movement while `Dean` can also record/update, and `VC` has oversight view) enters:
    - e-Office File / Reference Number
    - Sent to VC Date (`IST`)
    - Current VC e-Office Status (`NOT_INITIATED`, `SENT_TO_VC`, `VC_APPROVED`, `VC_RETURNED`, `VC_REJECTED`)
    - VC Decision Date (`IST`, required when `VC_APPROVED`/`VC_RETURNED`/`VC_REJECTED`)
    - Remarks
    - Uploaded Approval / Return Proof Document (mandatory when recording `VC_APPROVED`)
- **FR-03.7:** Step 2 (`Thesis Evaluation`) CANNOT start until Step 1 has both `Dean Approved` AND `VC Approved (e-Office)` recorded with supporting proof.

### FR-04: Step 2 — Thesis Dispatch & Manual Three-Expert Panel
- **FR-04.1:** Step 2 starts when `Manager` records:
  - `Thesis Sent Date` (date in `Asia/Kolkata`, cannot precede VC approval date or future unreasonable boundary per validation)
  - Dispatch Reference / Courier / Email Dispatch Details
  - Supporting Thesis Dispatch Document (uploaded to private vault)
  - Three manually entered experts assigned to fixed panel slots **`1`**, **`2`**, and **`3`**:
    - Expert Name (required)
    - Designation / Title
    - Institution / University / Organization (required)
    - Email Address (required for administrative tracking)
    - Phone / Contact (optional)
    - Area of Specialization (optional)
    - Individual Dispatch Date (defaults to candidate `Thesis Sent Date` if dispatched together, or recorded individually)
- **FR-04.2:** Expert details are **per-candidate** (not pulled from a mandatory global directory; each candidate has exactly 3 active expert slots).
- **FR-04.3:** **Expert Replacement:** `Manager` can replace the active expert in Slot 1, 2, or 3 (before that slot's final report is accepted for VIVA, or if a report is unusable/reassigned per policy):
  - Requires: Replacement Expert Details, Replacement Date, and mandatory Replacement Reason.
  - System MUST mark the prior expert assignment as `is_current = False` (recording `replaced_at`, `replacement_reason`, and link to replacement assignment) and insert a new active assignment row for that slot (`assignment_sequence = prev + 1`).
  - Historical expert rows and their evaluation status MUST NEVER be deleted.
  - UI and API MUST clearly distinguish `Current Experts (Active Panel)` vs `Replaced / Historical Experts`.

### FR-05: Independent Expert Report Tracking
- **FR-05.1:** Each expert assignment (`Slot 1`, `Slot 2`, `Slot 3`, plus any historical replaced assignments) maintains its own evaluation record:
  - Report Status (`PENDING`, `RECEIVED`, `SUPERSEDED_BY_REPLACEMENT`)
  - Report Received Date (`IST`)
  - Evaluation Recommendation / Remarks (narrative + optional normalized classification)
  - Uploaded Expert Report Document (mandatory when status transitions to `RECEIVED`)
  - Calculated Pending Duration (in `Asia/Kolkata` calendar days)
- **FR-05.2:** Updating Slot 2 does not affect Slot 1 or Slot 3. Duplicate report uploads for the same slot increment document versioning (`v1`, `v2`, ...) or update with full audit history rather than silently overwriting storage blobs without trace.

### FR-06: Overdue Reminder System (`> 15` Calendar Days)
- **FR-06.1:** Overdue calculation uses **`Asia/Kolkata` calendar dates**:
  `days_pending = (today_ist() - baseline_date).days`
- **FR-06.2:** Reminder threshold is strictly greater than 15 calendar days (`days_pending > 15`, i.e., **first reminder fires on Day 16**).
- **FR-06.3:** Reminders fire **once daily** per overdue active expert evaluation (`report_status == 'PENDING'` and `is_current == True` and candidate case not closed/cancelled) until the expert report is recorded as `RECEIVED`.
- **FR-06.4:** **Recipient Rule:** Each overdue reminder is sent **strictly to the relevant `Assistant Dean`** dynamically resolved at execution time via `Candidate.subject_id → Subject → SubjectCluster → Assistant Dean` (provided `NivaranAuthority.is_active == True` and linked `User.is_active == True`). Never send reminders to candidates, experts, Managers (except dashboard visibility), or Deans as default primary reminder recipients.
- **FR-06.5:** Notifications use `NotificationEngine` (`SAMIKSHA_PHD` pillar) + `EmailOutbox` + `EmailOutboxWorker` (Brevo) and maintain independent in-app vs email delivery audit trails.
- **FR-06.6 — UNRESOLVED POLICY (Replacement Expert Reminder Baseline):**
  When an expert in Slot `k` is replaced on date `D_rep`, two candidate baselines exist for computing `days_pending`:
  - **Option A — Original Candidate Thesis Sent Date (`candidate.thesis_sent_date`):** Keeps overall candidate evaluation SLA anchored to initial dispatch; replacement immediately continues or triggers overdue alerts on Day 16 since original dispatch.
  - **Option B — Replacement Expert's Dispatch Date (`expert_assignment.dispatch_date`):** Resets the 15-day clock for the newly appointed expert so the Assistant Dean is reminded only if the *replacement* expert exceeds 15 calendar days.
  - *Design Decision:* **Do NOT hardcode either silently.** Schema and reminder service support a configuration/column (`reminder_baseline_policy`: `ORIGINAL_THESIS_SENT_DATE` vs `EXPERT_DISPATCH_DATE`), marked **[PENDING BUSINESS DECISION]** in [P1_PhD_Risks_Open_Decisions.md](file:///c:/Projects/VYASA/P1_PhD_Risks_Open_Decisions.md).

### FR-07: Formal Dean ↔ Assistant Dean Directives
- **FR-07.1:** Any active `DEAN` can initiate a formal administrative directive tied to a specific candidate, addressed automatically to the dynamically resolved `Assistant Dean` for that candidate's subject cluster.
- **FR-07.2:** The `Assistant Dean` scoped to that candidate can:
  - View directives addressed to their subject cluster
  - Submit one or more formal responses with remarks and optional supporting attachments (`sama_phd_documents`)
- **FR-07.3:** The `DEAN` can:
  - View all directives and Assistant Dean responses
  - Issue follow-up remarks / requests for clarification (re-opening / continuing dialogue)
  - Formally **Close** the directive with closure remarks once satisfied
- **FR-07.4:** Every directive maintains an immutable, numbered chronological message and attachment history (`DIRECTIVE_ISSUED`, `ASSISTANT_DEAN_RESPONSE`, `DEAN_FOLLOWUP`, `DIRECTIVE_CLOSED`). Closed directives reject further replies unless explicitly reopened (recommended: closed directives are terminal; Dean creates a new directive if new follow-up is needed).

### FR-08: VIVA Scheduling & Automatic Case Closure
- **FR-08.1:** VIVA scheduling is enabled **only** when **all 3 active expert slots (`1`, `2`, `3`)** for the candidate have `report_status == 'RECEIVED'` (and all 3 have uploaded report documents).
- **FR-08.2:** Authorized authority (`Manager`, or `Dean` if permitted—see RBAC Matrix) selects **exactly 1 of the 3 current assigned experts** (`is_current == True` for that candidate) as the VIVA Expert and records the `viva_date` (plus optional venue/remarks).
- **FR-08.3:** The backend strictly validates:
  1. Candidate is in Step 2 (`REPORTS_COMPLETED` / `READY_FOR_VIVA`).
  2. Count of `is_current == True` experts with `report_status == 'RECEIVED'` equals `3`.
  3. `selected_expert_assignment_id` belongs to `candidate_id` AND `is_current == True`.
- **FR-08.4:** Saving the VIVA schedule immediately transitions the candidate case to `CLOSED` (with `viva_status = 'SCHEDULED'` and `closed_at = now_utc()`), stops all future Step 2 overdue reminders, and writes an immutable stage history + audit event.
- **FR-08.5:** Case workflow **ends at VIVA scheduling & closure**; no VIVA conducted, final submission, or degree-award states exist.
