# P1R3 — VYASAᴺ SAMIKSHA Ph.D. Process Management: Functional Requirements Specification

**Document:** `P1R3_PhD_Functional_Requirements.md`  
**Revision:** `R3` (Focused Technical Consistency Corrections over P1R2; P1, P1R1, and P1R2 preserved untouched)  
**Phase:** Design-Only Specification (Zero Code, Models, Migrations, or Config Changes)  
**Target Module:** VYASAᴺ SAMIKSHA (`sama_veda/phd`)  
**Date:** 2026-12-03 (IST)

> **Revision History (P1R2 → P1R3):**
> - **R3-02:** Unified VC e-Office round immutability rules (`initiation_remarks` separated from write-once `decision_remarks`, explicit two-mode single-step vs two-step creation, `is_current` pointer semantics).
> - **R3-03:** Added full operational specification for `PBD-08` Option C (Dean Past VIVA Date Override Request/Approval workflow) alongside Options A and B (`PENDING SIGN-OFF`).
> - **R3-04:** Removed Step 1 ambiguity inside `P1-E` Option B, explicitly documenting Sub-Option B1 vs Sub-Option B2 (`PENDING SIGN-OFF`) and all routing/notification/reminder implications.
> - **R3-05:** Completed full specification of `P1-D` Option B (`OTHER` vault archival pre-closure only).
> - **R3-06:** Defined explicit withdrawal/cancellation behavior (`CANCELLED`) for pending `P1-C` subject correction requests.
> - **R3-07:** Replaced vague metadata-editing statements with an explicit field-level permission matrix across all 13 persisted workflow stages (aligned with `PBD-05`).
> - **R3-08 & R3-10:** Clarified same-day `BLOCKED_UNROUTABLE` reminder recovery (without creating duplicate daily events) and dynamic `{attempt_count}/{max_attempts}` email failure display.

---

## 1. Confirmed Requirements (Locked Baseline)

1. Internal university administrative system only (`MANAGER`, `ASSISTANT_DEAN`, `DEAN`, `VICE_CHANCELLOR`); `super_admin` configures Subject/Cluster/Authority mappings in `/admin/atharva/*` without automatic operational Ph.D. access.
2. Zero candidate login, self-registration, candidate dashboard, or legacy Excel migration. `Manager` creates candidate dossiers manually without requiring `users.id`.
3. Existing `nivaran_subjects → nivaran_subject_clusters → Assistant Dean` mapping is reused without duplication.
4. **Step 1 (`Manager → Dean → VC via e-Office`):** Assistant Dean is not a Step 1 approver. VC approval is tracked manually against the university e-Office process (no e-Office API).
5. **Step 2:** Starts when `Manager` records `Thesis Sent Date`, dispatch proof, and 3 manually entered experts (`Slots 1, 2, 3`). Replacement preserves full history.
6. **Overdue Reminders:** Initial 3 experts measure calendar days (`Asia/Kolkata`) from `candidate.thesis_sent_date`. Reminders fire strictly at `days_pending > 15` (Day 16+), daily until report receipt, addressed strictly to the dynamically resolved active `Assistant Dean`.
7. **Directives:** Formal Dean ↔ Assistant Dean candidate-linked directives with responses, attachments, follow-up remarks, and closure.
8. **VIVA Closure:** Requires all 3 current expert reports `RECEIVED`, selects 1 of the 3 current experts, records `viva_date`, and transitions candidate to **`CLOSED`**. System scope ends at VIVA scheduling.

---

## 2. Detailed Functional Requirements (R3 Corrected)

### FR-01: Access Control & Isolation
- Active `User` (`is_active == True`, `is_deleted == False`) holding active `NivaranAuthority` (`MANAGER`, `ASSISTANT_DEAN`, `DEAN`) or core role `vice_chancellor`.
- `applicant`, `sama_content_*`, `administrator`, `anudaan_*`, and non-authority `super_admin` always receive `403 Forbidden`.

### FR-02: Candidate Creation, Subject Routing (`P1-E`) & Metadata Editing (`R3-04`, `R3-07`)
- **FR-02.1:** `Manager` creates candidate records with normalized unique `registration_number` (`409` on duplicate), `candidate_name`, `candidate_email` (record only), `subject_id`, `research_centre`, `supervisor`, `admission_batch`, `research_mode`, and optional fields (`enrollment_number`, `candidate_phone`, `admission_date`, `thesis_title`). No `users.id` dependency.
- **FR-02.2 — Routing & `P1-E` (`PENDING SIGN-OFF`):** Selecting `subject_id` checks live `Subject → SubjectCluster → Assistant Dean` (`NivaranAuthority.is_active == True` and `User.is_active == True`). Both options remain explicitly open (`PENDING SIGN-OFF`):
  - **Option A (`BLOCK_ON_CREATE`):** Block `POST /candidates` (`422 PHD_ROUTING_INACTIVE_OR_UNASSIGNED`) unless active Assistant Dean routing exists.
  - **Option B (`ALLOW_QC_DRAFT`):** Allow creation in `QC_DRAFT` with prominent warning banner; **Step 2 Dispatch** and **Directives** remain blocked until valid routing exists. Step 1 submission under Option B has two explicit sub-policies (`PENDING SIGN-OFF`):
    - **Sub-Option B1:** Allow Step 1 submission (`SUBMITTED_TO_DEAN`), Dean review (`DEAN_APPROVED`), and VC e-Office tracking with warning (`Assistant Dean is not a Step 1 approver`), while blocking Step 2 Dispatch & Directives.
    - **Sub-Option B2:** Block `POST /step1/submit`, Step 2 Dispatch, and Directives until active Assistant Dean routing is configured (only `QC_DRAFT` preparation permitted).
- **FR-02.3 — Mid-Lifecycle Inactivation:** If a mapped Assistant Dean becomes inactive/unassigned after creation, the dossier remains readable to `MANAGER`, `DEAN`, and `VICE_CHANCELLOR`; dossier shows unavailable-routing alert; new directives are blocked (`422`); reminder scanner records `BLOCKED_UNROUTABLE` attempts without fabricated recipients and alerts `DEAN`/`MANAGER`.
- **FR-02.4 — Post-Dispatch Subject Correction (`P1-C`, `R3-06` — `PENDING SIGN-OFF`):**
  - Pre-dispatch (`QC_DRAFT`..`VC_APPROVED`, except locked `SUBMITTED_TO_DEAN` / `REJECTED_BY_DEAN` [`PBD-05`=A] / `VC_REJECTED`): `Manager` edits `subject_id` via `PATCH /candidates/{id}` with mandatory `change_reason`.
  - Post-dispatch (`REPORTS_PENDING`, `READY_FOR_VIVA`): Direct `PATCH /candidates` modification of `subject_id` is **prohibited (`409`)**. Requires two-step **`P1-C`** workflow: `Manager` submits request (`PENDING_DEAN_APPROVAL`) -> `Dean` approves (`APPROVED`) or rejects (`REJECTED`), or before decision the pending request can be withdrawn/cancelled (`CANCELLED`, requiring reason & mandatory audit event; frees candidate for new correction request). Approved corrections update jurisdiction immediately while preserving original snapshots.
- **FR-02.5 — Stage-Based Candidate Metadata Rules (`R3-07`):**
  - **Immutable Identity Fields:** `id`, `case_code`, `created_at`, `created_by_user_id`.
  - **`registration_number`:** Editable only pre-Dean approval (`QC_DRAFT`, `RETURNED_BY_DEAN`, `VC_RETURNED`); locked once `DEAN_APPROVED` (quoted on official e-Office & thesis dispatch records).
  - **Academic Identity (`candidate_name`, `enrollment_number`, `research_centre_*`, `supervisor_*`, `admission_batch`, `admission_date`, `research_mode`, `thesis_title`):** Editable in `QC_DRAFT`, `RETURNED_BY_DEAN`, `VC_RETURNED`; `thesis_title` & `co_supervisor_name` also editable pre-dispatch (`DEAN_APPROVED`..`VC_APPROVED`) with reason; locked in `REPORTS_PENDING` & `READY_FOR_VIVA` (already dispatched for thesis evaluation).
  - **Contact Metadata (`candidate_email`, `candidate_phone`):** Editable in `QC_DRAFT`..`READY_FOR_VIVA` (except locked while `SUBMITTED_TO_DEAN`) with mandatory `change_reason` + audit.
  - **All Fields Locked (`409`):** `SUBMITTED_TO_DEAN`, `REJECTED_BY_DEAN` *(when `PBD-05`=A)*, `VC_REJECTED`, `CLOSED`, `CANCELLED`.

### FR-03: Step 1 — Pre-PhD Quality Check & VC e-Office Rounds (`R3-02`, `R3-09`)
- **FR-03.1 (`P1-A`):** Committee review (`sama_phd_committee_reviews`) + `QUALITY_CHECK_DOSSIER` mandatory before Dean submission; separate `COMMITTEE_REVIEW_MINUTES` PDF requirement remains **`P1-A` (`PENDING SIGN-OFF`)**.
- **FR-03.2 (`PBD-05`):** Dean approves (`DEAN_APPROVED`), returns (`RETURNED_BY_DEAN`), or rejects (`REJECTED_BY_DEAN`) with remarks. Under `PBD-05` Option A (terminal), `REJECTED_BY_DEAN` locks all edits/uploads/resubmissions (`409`).
- **FR-03.3 (VC e-Office Strict Round Immutability):**
  - Each round is keyed by unique sequential `(candidate_id, eoffice_round_number)` (`1, 2, ...`).
  - Supports explicit two-step flow (`POST /rounds` in `VC_EOFFICE_PENDING` -> `POST /rounds/{id}/decision`) **and** explicit single-step direct outcome recording (`POST /rounds` with `record_mode="INITIATE_WITH_DECISION"` inserted atomically in final state and frozen from birth).
  - Submission fields (`eoffice_file_number`, `sent_to_vc_date`, **`initiation_remarks`**, initiating user snapshots, `created_at`) are **immutable immediately upon `INSERT`**.
  - Outcome fields (`vc_status`, `vc_decision_date`, **`decision_remarks`**, `proof_document_id`, decided user snapshots, `decided_recorded_at`) are **write-once** on a `VC_EOFFICE_PENDING` round and permanently frozen once finalized.
  - Only `is_current` flips (`TRUE -> FALSE`) when creating a newer round after `VC_RETURNED`, without altering any evidence field. `VC_RETURNED` transitions candidate to distinct stage **`VC_RETURNED`**. (`PBD-02` on VC write access remains **`PENDING SIGN-OFF`**.)

### FR-04 & FR-05: Step 2 Dispatch, Experts, Reports & Late Report Archival (`R3-05`, `R3-10`)
- Initiating Step 2 from `VC_APPROVED` records `thesis_sent_date`, `THESIS_DISPATCH_PROOF`, 3 experts (`Slots 1..3`), emits **`STEP2_THESIS_DISPATCHED`** milestone event, and transitions persisted stage to **`REPORTS_PENDING`**. (`THESIS_DISPATCHED` is an event, NOT a resting persisted stage.)
- **`report_received_date`:** Initial experts (`seq=1`) require `candidate.thesis_sent_date <= report_received_date <= today_ist()` (and `>= dispatch_date`); Replacement experts (`seq>=2`) require `assignment.dispatch_date <= report_received_date <= today_ist()`. Report corrections preserve `first_report_received_date`, require `correction_reason`, create `vN+1` vault doc (`uq_sama_phd_doc_one_current_per_group`), and deduplicate identical `sha256_checksum` retries.
- **Replaced Expert Late Report (`P1-D` — `PENDING SIGN-OFF`):** Fully specifies Option A1 (structured `archive-late-report` allowed pre- & post-`CLOSED`), Option A2 (structured archival pre-`CLOSED` only), and Option B (`MANAGER` uploads general vault `OTHER` pre-`CLOSED` only, not linked to replaced slot, standard `PHD_DOCUMENT_UPLOADED` audit, zero notification, zero effect on counts/VIVA, forbidden after `CLOSED`).

### FR-06: Overdue Reminders, Same-Day Recovery & Email Failures (`R3-08`, `R3-10`)
- Initial 3 experts always use `candidate.thesis_sent_date`; replacement experts follow **`PBD-01` (`PENDING SIGN-OFF`)**.
- Daily scan (`Asia/Kolkata`) creates at most one `sama_phd_reminder_events` row per `(evaluation_id, reminder_date_ist)`. If `BLOCKED_UNROUTABLE`, subsequent same-day ticks reuse that exact event row (never creating a duplicate event), resolve the newly active Assistant Dean dynamically, append a new `sama_phd_reminder_attempts` record, and emit 1 `IN_APP` + 1 `EMAIL` notification (`PBD-07` governs preference opt-out).
- Permanent `EmailOutbox` exhaustion (`FAILED`) surfaces dynamic **`EMAIL_FAILED ({attempt_count}/{max_attempts} Attempts)`** from outbox telemetry (supporting permanent errors before `max_attempts`, e.g., `1/3`), generates next-day reminders cleanly, and leaves same-day manual email retry under **`P1-F` (`PENDING SIGN-OFF`)**.

### FR-07 & FR-08: Directives, VIVA Scheduling (`PBD-08` Option C) & Closure (`R3-03`)
- Formal Dean ↔ Assistant Dean directives (`P1-B` governs continuing already-open directives after `CLOSED`; new directives strictly blocked post-closure).
- VIVA scheduling requires `READY_FOR_VIVA`, transactional `SELECT ... FOR UPDATE` verification of 3/3 active `RECEIVED` reports + 1 of 3 current experts (`PBD-06` governs `MANAGER` vs `MANAGER | DEAN`), and sets `CLOSED`.
- **Past VIVA Date Policy (`PBD-08` — `PENDING SIGN-OFF`):** Options A (prohibit `< today_ist()`), B (allow `>= max_report_dates` with `backdate_reason`), and **C (Dean Override Request -> Dean Approve/Reject -> Manager schedules VIVA consuming approved override)**. Rescheduling under `PBD-03` obeys the identical `PBD-08` policy.
