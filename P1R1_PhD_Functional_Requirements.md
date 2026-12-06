# P1R1 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Functional Requirements Specification

**Document:** `P1R1_PhD_Functional_Requirements.md`  
**Revision:** `R1` (Supersedes P1 for consistency & architectural corrections; original P1 preserved unchanged)  
**Phase:** P1 — Design-Only Specification (Zero Implementation)  
**Target Module:** VYASAⁿ SAMIKSHA (`sama_veda/phd`)  
**Date:** 2026-12-03 (IST)

---

## 1. Confirmed Scope & Non-Scope Boundaries

### Confirmed In-Scope Requirements (Locked)
1. **Internal Administration Only:** Operated exclusively by internal university authorities (`MANAGER`, `ASSISTANT_DEAN`, `DEAN`, `VICE_CHANCELLOR`). Platform `super_admin` configures subject/cluster/authority mappings in Atharva Admin without automatic operational Ph.D. access.
2. **Manual Candidate Creation:** No migration of legacy Excel datasets. `Manager` creates fresh candidate dossiers manually without requiring a candidate VYASA account (`users.id`).
3. **Subject Mapping Reuse:** Uses existing `nivaran_subjects` → `nivaran_subject_clusters` → `Assistant Dean` routing cleanly without duplicate subject registries.
4. **Step 1 — Pre-PhD Quality Check (`Manager → Dean → VC via e-Office`):** Assistant Dean is **not** a Step 1 approver. VC approval is tracked manually against the university's e-Office process (no e-Office API assumed).
5. **Step 2 — Thesis Evaluation:** Starts when `Manager` records `Thesis Sent Date`, dispatch proof, and three manually entered experts across three candidate slots. Replacement preserves full historical assignments.
6. **Overdue Reminders:** Daily reminders starting strictly on **Day 16** (`days_pending > 15` calendar days in `Asia/Kolkata`) until report receipt, addressed strictly to the relevant dynamically resolved `Assistant Dean`. For all **initial** 3 experts, the pending timer uses the candidate's `Thesis Sent Date`.
7. **Formal Dean ↔ Assistant Dean Directives:** Candidate-linked formal administrative directives with responses, attachments, follow-up remarks, and closure.
8. **VIVA Scheduling & Automatic Closure:** Triggered only when all **three current** active expert reports are `RECEIVED`. One of the **three current** assigned experts is selected and `viva_date` recorded, transitioning the case to `CLOSED`. System scope ends at VIVA scheduling.

### Confirmed Out-of-Scope (Do Not Build)
- Candidate login, self-registration, candidate dashboard, or candidate notifications.
- Migration of historical Excel spreadsheets or `NEON_DEV` sample data as production business data.
- External university e-Office API integration.
- Post-scheduling VIVA execution (`VIVA conducted`, final bound thesis submission, degree notification, convocation).

---

## 2. Detailed Functional Requirements (R1 Corrected)

### FR-01: Access & Separation of Duties
- **FR-01.1:** Operational access requires an active `User` (`is_active == True`, `is_deleted == False`) holding either an active `NivaranAuthority` assignment (`MANAGER`, `ASSISTANT_DEAN`, `DEAN`) or core platform role `vice_chancellor`.
- **FR-01.2:** `applicant`, `sama_content_admin`, `sama_content_editor`, `administrator`, `anudaan_*`, and configuration-only `super_admin` (not holding an operational authority role) MUST receive `403 Forbidden` on all Ph.D. endpoints and screens.

### FR-02: Candidate Creation, Metadata & Post-Dispatch Subject Governance
- **FR-02.1:** `Manager` creates a candidate dossier with: `candidate_name`, globally unique normalized `registration_number`, `candidate_email` (record only, never used for login or emails), optional `enrollment_number` and `candidate_phone`, `subject_id` (from active `nivaran_subjects`), `research_centre` (via `sama_phd_research_centres` + snapshot), `supervisor` (via `sama_phd_supervisors` + snapshot, optional `co_supervisor_name`), `admission_batch`, optional `admission_date`, `research_mode`, and `thesis_title`.
- **FR-02.2:** Selecting `subject_id` previews the owning `SubjectCluster` and resolved `Assistant Dean` (`Subject → SubjectCluster → Assistant Dean`, verifying `NivaranAuthority.is_active == True` and `User.is_active == True`). Handling when the mapped Assistant Dean is inactive or unassigned during onboarding is tracked under **[P1-E]**.
- **FR-02.3 (Post-Dispatch Subject Correction Protection):**
  - Pre-dispatch (`QC_DRAFT`, `RETURNED_BY_DEAN`, `DEAN_APPROVED`, `VC_EOFFICE_PENDING`, `VC_RETURNED`, `VC_APPROVED`): `Manager` may update `subject_id` with mandatory audit `change_reason` (re-validating active routing).
  - **After Thesis Dispatch (`REPORTS_PENDING`, `READY_FOR_VIVA`):** Ordinary candidate metadata edits MUST **NOT** silently change `subject_id` (which would silently alter Step 2 Assistant Dean reminder & directive jurisdiction). Any subject correction post-dispatch requires an explicit audited correction flow with formal approval rules governed by **[P1-C]**.
  - This candidate-level correction is completely distinct from **Super Admin** transferring a `SubjectCluster`'s `assistant_dean_id` in `/admin/atharva/*`, which dynamically updates Assistant Dean jurisdiction across the cluster while preserving snapshots.

### FR-03: Step 1 — Pre-PhD Quality Check & Multi-Round VC e-Office
- **FR-03.1:** `Manager` uploads Step 1 dossier document(s) (`QUALITY_CHECK_DOSSIER`, optional `PLAGIARISM_REPORT`, `OTHER`) to the private vault and records structured Committee Review details (`sama_phd_committee_reviews`: committee name, meeting date, member roster, outcome, remarks). Whether a separate `COMMITTEE_REVIEW_MINUTES` PDF upload is mandatory before submission to Dean is governed by **[P1-A]**.
- **FR-03.2:** `Manager` submits Step 1 (`SUBMITTED_TO_DEAN`). Any active `DEAN` can review and decide (`APPROVED`, `RETURNED`, or `REJECTED`) with mandatory remarks (`>= 5` chars).
  - `RETURNED` transitions to `RETURNED_BY_DEAN`; Manager revises and resubmits as `round_number + 1`.
  - `REJECTED` transitions to `REJECTED_BY_DEAN`; post-rejection resubmission vs terminal closure is governed by **[PBD-05]**.
  - `APPROVED` transitions to `DEAN_APPROVED`.
- **FR-03.3 (Distinct VC e-Office Lifecycle & Multi-Round Retention):**
  - After `DEAN_APPROVED`, e-Office tracking records each VC e-Office submission/decision round as a distinct immutable record (`eoffice_round_number`, `is_current`), NEVER overwriting prior e-Office rounds.
  - Recording `SENT_TO_VC` moves stage to **`VC_EOFFICE_PENDING`** (mandatory `eoffice_file_number` & `sent_to_vc_date`).
  - Recording `VC_APPROVED` (requires `eoffice_file_number`, `vc_decision_date`, and uploaded `VC_EOFFICE_PROOF` document) moves stage to **`VC_APPROVED`**.
  - Recording `VC_RETURNED` moves stage to **`VC_RETURNED`** (strictly distinct from `RETURNED_BY_DEAN`!). From `VC_RETURNED`, Manager can either (a) revise QC dossier and resubmit through Dean (`SUBMITTED_TO_DEAN`) or (b) clarify/re-forward through a new VC e-Office round (`VC_EOFFICE_PENDING` -> creating `eoffice_round_number + 1`).
  - Recording `VC_REJECTED` moves stage to **`VC_REJECTED`**.
  - Write permissions on e-Office tracking (`MANAGER` + `DEAN` vs also `VICE_CHANCELLOR`) are governed by **[PBD-02]**.

### FR-04: Step 2 — Thesis Dispatch & Three Manual Experts
- **FR-04.1:** Step 2 starts only from `VC_APPROVED` (verified Dean approval + `VC_APPROVED` e-Office proof). `Manager` records `thesis_sent_date` (`Asia/Kolkata`), dispatch reference/remarks, mandatory `THESIS_DISPATCH_PROOF` document, and **3 manually entered experts** in slots `1`, `2`, `3`.
- **FR-04.2 (Expert Replacement):** Before closure, `Manager` can replace the active expert in any slot `1`, `2`, or `3` with replacement details, `dispatch_date`, and mandatory `replacement_reason`. Prior assignment stays preserved (`is_current = False`, `replaced_at`, `replacement_reason`, `replaced_by_assignment_id`), and its evaluation shifts to `SUPERSEDED_BY_REPLACEMENT`.

### FR-05: Individual Report Tracking, Corrections & Replaced-Expert Late Reports
- **FR-05.1:** Each expert assignment owns an independent 1:1 `sama_phd_expert_evaluations` record (`PENDING`, `RECEIVED`, `SUPERSEDED_BY_REPLACEMENT`). Recording `RECEIVED` requires `report_received_date` (`>= baseline/dispatch` and `<= today_ist()`), mandatory `EXPERT_REPORT` PDF/DOCX upload, and remarks/recommendation.
- **FR-05.2 (Report Correction & Idempotency):** Re-uploading a corrected report on a `RECEIVED` current evaluation **never overwrites** the prior document. It creates `version_number = prev + 1` in `sama_phd_documents` (enforced via single-current partial unique index), increments `report_version`, requires `correction_reason`, and logs prior vs new values in `CentralAuditService` and `sama_phd_candidate_stage_history`. Submitting the exact same `sha256_checksum` on the same version behaves idempotently without creating duplicate versions.
- **FR-05.3 (Replaced Expert Late Report):** If a report arrives later for a **replaced** (`is_current == False`, `SUPERSEDED_BY_REPLACEMENT`) assignment, it MUST **NOT** count toward the 3 current experts' report total and MUST **NOT** alter `workflow_stage`. Preserving it via dedicated archival evidence (`REPLACED_EXPERT_LATE_REPORT` + `late_report_*` columns + audit log) vs general correspondence vault is governed by **[P1-D]**.

### FR-06: Overdue Reminders (`Day 16+` Daily in `Asia/Kolkata`)
- **FR-06.1:** For all **initial** active expert assignments (`assignment_sequence == 1`), `days_pending = (today_ist() - candidate.thesis_sent_date).days` (confirmed rule).
- **FR-06.2 — UNRESOLVED POLICY [PBD-01]:** For **replacement** active expert assignments (`assignment_sequence >= 2`), whether `baseline_date` uses the candidate's original `thesis_sent_date` (Option A) or the replacement expert's `dispatch_date` (Option B) is **`PENDING_USER_SIGN_OFF`**.
- **FR-06.3:** When `days_pending > 15` (first firing **Day 16**) and candidate is in `REPORTS_PENDING` (`is_cancelled == False`), the system emits one daily notification per overdue evaluation to the **dynamically resolved active Assistant Dean** (`Subject → SubjectCluster → Assistant Dean`, `User.is_active == True`), continuing daily until `report_status == 'RECEIVED'`.
- **FR-06.4 (Retry & Unavailability Separation):** Reminder event obligation is separated from delivery attempts: transient failures or temporarily unavailable/inactive Assistant Deans allow same-day retry once resolved without generating fabricated recipients or duplicate sends once `DISPATCHED`. Email preference opt-out handling is governed by **[PBD-07]**.

### FR-07: Formal Dean ↔ Assistant Dean Directives
- **FR-07.1:** Any active `DEAN` can issue a formal candidate-scoped directive addressed dynamically to the candidate's active Subject Cluster `Assistant Dean`.
- **FR-07.2:** Scoped `Assistant Dean` views directives in their cluster and submits formal responses with remarks and optional `DIRECTIVE_ATTACHMENT`. `DEAN` adds follow-up remarks or closes directives with closure remarks. Complete chronological numbered history is retained.
- **FR-07.3:** Creating **new** directives after candidate `CLOSED` or `CANCELLED` is prohibited. Continuing **already-open** directives post-closure is governed by **[P1-B]**.

### FR-08: VIVA Scheduling, Closure & Rescheduling
- **FR-08.1:** When all 3 active expert slots (`1, 2, 3`) have `report_status == 'RECEIVED'`, `workflow_stage` auto-transitions to `READY_FOR_VIVA`.
- **FR-08.2:** Authorized authority (**[PBD-06]**: `MANAGER` vs `MANAGER`/`DEAN`) selects **1 of the 3 current active experts** and records `viva_date` (plus optional venue/remarks).
- **FR-08.3 (VIVA Date Policy):** Past VIVA dates (`viva_date < today_ist()`) are **not permitted** at scheduling time (`422`); `viva_date` MUST satisfy `viva_date >= today_ist()` and `viva_date >= max(report_received_dates)`.
- **FR-08.4:** Saving the VIVA schedule transitions the candidate atomically to `CLOSED` (`step2_status = 'VIVA_SCHEDULED'`) and terminates Step 2 overdue reminders. Whether VIVA rescheduling is permitted while keeping `CLOSED` is governed by **[PBD-03]**.
