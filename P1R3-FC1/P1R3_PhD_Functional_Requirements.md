# P1R3-FC1 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Functional Requirements Specification

**Document:** `P1R3_PhD_Functional_Requirements.md` *(Revised in Package `P1R3-FC1`)*  
**Phase:** Design-Only Specification (Zero Code, Models, Migrations, or Config Changes)  
**Target Module:** VYASAⁿ SAMIKSHA (`sama_veda/phd`)  
**Date:** 2026-12-03 (IST)

> **Focused Correction Summary (`P1R3 → P1R3-FC1`):**
> - **FC1-01 (`FAIL-01`):** Explicitly resolved `PBD-05` Option A vs Option B metadata, document, committee review, Step 1 resubmission, audit, API, and frontend rules (`FR-02.5` & `FR-03.2`), keeping `PBD-05` **`PENDING SIGN-OFF`**.
> - **FC1-03 (`OPEN-03`):** Standardized all `P1-D` Option B general vault `OTHER` upload references onto canonical `POST /candidates/{candidate_id}/documents`.
> - **FC1-04:** Expanded `FR-08` to reflect complete `PBD-08` Option C override context/date-matching/atomic-consumption/rollback invariants (`PENDING SIGN-OFF`).

---

## 1. Confirmed Requirements (Locked Baseline)

1. Internal university administrative system only (`MANAGER`, `ASSISTANT_DEAN`, `DEAN`, `VICE_CHANCELLOR`); `super_admin` configures Subject/Cluster/Authority mappings in `/admin/atharva/*` without automatic operational access.
2. Zero candidate login, self-registration, candidate dashboard, or Excel migration. `Manager` creates candidate dossiers manually without `users.id`.
3. Existing `nivaran_subjects → nivaran_subject_clusters → Assistant Dean` mapping is reused without duplication.
4. **Step 1 (`Manager → Dean → VC via e-Office`):** Assistant Dean is not a Step 1 approver; VC approval is tracked manually against e-Office (no external e-Office API).
5. **Step 2:** Starts when `Manager` records `Thesis Sent Date`, dispatch proof, and 3 manually entered experts (`Slots 1, 2, 3`). Replacement preserves history.
6. **Overdue Reminders:** Initial 3 experts measure calendar days (`Asia/Kolkata`) from `candidate.thesis_sent_date`, firing Day 16+ daily until receipt strictly to the dynamically resolved active `Assistant Dean`.
7. **Directives:** Formal Dean ↔ Assistant Dean candidate-linked directives with responses, attachments, follow-up remarks, and closure.
8. **VIVA Closure:** Requires all 3 current expert reports `RECEIVED`, selects 1 of the 3 current experts, records `viva_date`, and transitions candidate to **`CLOSED`**. Scope ends at VIVA scheduling.

---

## 2. Detailed Functional Requirements (`P1R3-FC1`)

### FR-01: Access Control & Isolation
- Active `User` (`is_active == True`, `is_deleted == False`) holding active `NivaranAuthority` (`MANAGER`, `ASSISTANT_DEAN`, `DEAN`) or core role `vice_chancellor`. All others (`applicant`, `sama_content_*`, `administrator`, `anudaan_*`, non-authority `super_admin`) receive `403 Forbidden`.

### FR-02: Candidate Creation, Subject Routing (`P1-E`) & Metadata Editing (`FC1-01`)
- **FR-02.1:** `Manager` creates candidate dossiers with unique normalized `registration_number` (`409` on duplicate), `candidate_name`, `candidate_email`, `subject_id`, `research_centre`, `supervisor`, `admission_batch`, `research_mode`, and optional metadata. Zero `users.id` dependency.
- **FR-02.2 — Routing & `P1-E` (`PENDING SIGN-OFF`):**
  - **Option A (`BLOCK_ON_CREATE`):** Reject `POST /candidates` (`422 PHD_ROUTING_INACTIVE_OR_UNASSIGNED`) when mapped Assistant Dean is unassigned or inactive.
  - **Option B (`ALLOW_QC_DRAFT`):** Allow creation in `QC_DRAFT` with warning; **Step 2 Dispatch** and **Directives** remain blocked until active routing exists. **Step 1 Submission Sub-Policies:** **B1** (Allow Step 1 Submit/Dean/VC with warning) vs **B2** (Block `POST /candidates/{id}/step1/submit` until active AD exists).
- **FR-02.3 — Mid-Lifecycle Inactivation:** Dossier stays readable (`MANAGER`/`DEAN`/`VC`), displays unavailable-routing warning, blocks new directives (`422`), and records `BLOCKED_UNROUTABLE` reminder attempts without fabricated recipients.
- **FR-02.4 — Post-Dispatch Subject Correction (`P1-C` — `PENDING SIGN-OFF`):**
  - Pre-dispatch: `Manager` may update `subject_id` via `PATCH /candidates/{candidate_id}` with mandatory `change_reason` *(unless stage-locked — see FR-02.5)*.
  - Post-dispatch (`REPORTS_PENDING`, `READY_FOR_VIVA`): Direct `PATCH /candidates/{candidate_id}` edit of `subject_id` is **prohibited (`409`)**. Requires **`P1-C`** two-step request (`PENDING_DEAN_APPROVAL`) -> Dean decision (`APPROVED`/`REJECTED`) or pre-decision withdrawal/cancellation (`CANCELLED`, mandatory `cancellation_reason`, audit event, re-enables new request).
- **FR-02.5 — Explicit Stage-Based Candidate Metadata Rules & `PBD-05` Alignment (`FC1-01`):**
  - **Immutable System Fields (`G1` — never editable):** `id`, `case_code`, `created_at`, `created_by_user_id`, optional `vyasa_user_id`/`applicant_profile_id`.
  - **`QC_DRAFT`, `RETURNED_BY_DEAN`, `VC_RETURNED`:** `Manager` may edit `registration_number` (`G2`, uniqueness verified, `change_reason` required after initial save), Academic Identity (`G3`), Pre-Dispatch Thesis/Co-Supervisor (`G4`), Contact Metadata (`G5`), and `subject_id` (`G6`, with mandatory `change_reason` + active routing check).
  - **`DEAN_APPROVED`, `VC_EOFFICE_PENDING`, `VC_APPROVED`:** `G1`, `G2` (`registration_number`), and `G3` (Academic Identity) are **locked (`409`)**; `G4`, `G5`, and `G6` (`subject_id`) remain editable by `Manager` with mandatory `change_reason`.
  - **`REPORTS_PENDING`, `READY_FOR_VIVA`:** `G1`, `G2`, `G3`, and `G4` are **locked (`409`)**; only `G5` (`candidate_email`, `candidate_phone`) is editable via `PATCH /candidates/{candidate_id}` (`change_reason` mandatory); `G6` (`subject_id`) is locked in `PATCH` and changeable solely via **`P1-C`**.
  - **`SUBMITTED_TO_DEAN`, `VC_REJECTED`, `CLOSED`, `CANCELLED`:** **All fields locked (`409`)**.
  - **`REJECTED_BY_DEAN` (`PBD-05` — `PENDING SIGN-OFF`):** Both branches explicitly defined:
    - **If `PBD-05` Option A (`Terminal Rejection`):** `REJECTED_BY_DEAN` is terminal (`-> CANCELLED` only). **All field groups (`G1`–`G6`) are locked (`409 PHD_CASE_TERMINAL_REJECTED`)**, document uploads (`POST /candidates/{candidate_id}/documents`), committee reviews, and Step 1 submissions are **blocked (`409`)**, and UI hides all edit/upload/resubmit controls.
    - **If `PBD-05` Option B (`Revision & Resubmission Permitted`):** `REJECTED_BY_DEAN` permits `Manager` revision symmetrically to `RETURNED_BY_DEAN`: `G2` (`registration_number`, `change_reason` mandatory + uniqueness re-check), `G3` (Academic Identity), `G4` (Thesis/Co-Sup), `G5` (Contact), and `G6` (`subject_id`, `change_reason` mandatory + `P1-E` routing check) are editable via `PATCH /candidates/{candidate_id}`; `Manager` may upload revised documents (`POST /candidates/{candidate_id}/documents`, version `v2+`), record a new committee review cycle (`review_cycle_number + 1`), and submit a new Step 1 round (`round_number + 1 -> SUBMITTED_TO_DEAN`), preserving the prior `REJECTED` round, prior documents, and Dean rejection remarks unchanged in audit (`PHD_CANDIDATE_UPDATED`, `PHD_COMMITTEE_REVIEW_RECORDED`, `STEP1_RESUBMITTED_TO_DEAN`).

### FR-03: Step 1 — Quality Check & Immutable VC e-Office Rounds
- **FR-03.1 (`P1-A`):** Structured `sama_phd_committee_reviews` + `QUALITY_CHECK_DOSSIER` mandatory before Dean submission; separate `COMMITTEE_REVIEW_MINUTES` upload remains **`P1-A` (`PENDING SIGN-OFF`)**.
- **FR-03.2 (`PBD-05`):** Active `DEAN` approves (`DEAN_APPROVED`), returns (`RETURNED_BY_DEAN`), or rejects (`REJECTED_BY_DEAN`) with remarks. Edit/resubmit rules in `REJECTED_BY_DEAN` follow FR-02.5 (`PBD-05` Option A vs Option B, **`PENDING SIGN-OFF`**).
- **FR-03.3 (VC e-Office Strict Round Immutability):** Unique sequential `(candidate_id, eoffice_round_number)`; supports `INITIATE_ONLY` -> `/decision` AND `INITIATE_WITH_DECISION` (atomic final state frozen from birth). Submission fields (`eoffice_file_number`, `sent_to_vc_date`, `initiation_remarks`, initiator snapshots, `created_at`) immutable on `INSERT`; outcome fields (`vc_status`, `vc_decision_date`, `decision_remarks`, `proof_document_id`, decided snapshots, `decided_recorded_at`) write-once then frozen forever; `is_current` flips only when newer round starts after `VC_RETURNED`. `VC_RETURNED` is strictly distinct from `RETURNED_BY_DEAN`. (`PBD-02` **`PENDING SIGN-OFF`**.)

### FR-04 & FR-05: Step 2 Dispatch, Experts, Reports & `P1-D` Option B Canonical Endpoint (`FC1-03`)
- Step 2 starts from `VC_APPROVED` -> records `thesis_sent_date`, `THESIS_DISPATCH_PROOF`, 3 experts -> emits **`STEP2_THESIS_DISPATCHED`** milestone event -> transitions candidate to persisted **`REPORTS_PENDING`**.
- `report_received_date`: Initial (`seq=1`) requires `thesis_sent_date <= report_received_date <= today_ist()` (& `>= dispatch_date`); Replacement (`seq>=2`) requires `dispatch_date <= report_received_date <= today_ist()`. Corrections preserve `first_report_received_date`, create `vN+1` doc (`uq_sama_phd_doc_one_current_per_group`), and deduplicate identical `sha256_checksum` retries.
- **Replaced Expert Late Report (`P1-D` — `PENDING SIGN-OFF`):**
  - **Option A1 / A2:** Structured `POST /candidates/{candidate_id}/step2/experts/{assignment_id}/archive-late-report` (`REPLACED_EXPERT_LATE_REPORT`, pre- & post-`CLOSED` [A1] or pre-`CLOSED` only [A2]).
  - **Option B (`General Vault OTHER Pre-Closure Only`):** `MANAGER` uploads general correspondence strictly via the canonical document upload endpoint **`POST /candidates/{candidate_id}/documents`** with `category = "OTHER"`, strictly **pre-closure** (`409` once `CLOSED` or `CANCELLED`), descriptive `title`/explanation, zero replaced-expert FK link, Vault-only visibility, `PHD_DOCUMENT_UPLOADED` audit event only, zero notifications, zero effect on 3/3 counts or VIVA.

### FR-06: Overdue Reminders, Same-Day Recovery & Dynamic Outbox Telemetry
- Initial 3 experts use `candidate.thesis_sent_date`; replacements follow **`PBD-01` (`PENDING SIGN-OFF`)**.
- Single `sama_phd_reminder_events` row per `(evaluation_id, reminder_date_ist)`; `BLOCKED_UNROUTABLE` retries same-day without duplicate events; `EmailOutbox` failures surface dynamic `EMAIL_FAILED ({attempt_count}/{max_attempts} Attempts)`; `PBD-07` & `P1-F` remain **`PENDING SIGN-OFF`**.

### FR-07 & FR-08: Directives, VIVA Scheduling & `PBD-08` Override Lifecycle (`FC1-04`)
- Directives continuation post-closure governed by **`P1-B` (`PENDING SIGN-OFF`)**; new directives blocked after `CLOSED`.
- VIVA scheduling requires `READY_FOR_VIVA`, transactional `SELECT ... FOR UPDATE` verification of 3/3 active `RECEIVED` reports + 1 of 3 current experts (`PBD-06` **`PENDING SIGN-OFF`**), sets **`CLOSED`**, and supports optional rescheduling under **`PBD-03` (`PENDING SIGN-OFF`)**.
- **`PBD-08` Past VIVA Date Policy (`PENDING SIGN-OFF`):** Options A (prohibit `< today_ist()`), B (allow `>= max_report_dates` with `backdate_reason`), and C (Dean override request `INITIAL_SCHEDULE` / `RESCHEDULE` -> Dean Approve/Reject prerequisite -> Manager schedules consuming exact matching candidate/date/context override atomically -> `CONSUMED`, rolling back cleanly to `APPROVED` if scheduling fails).
