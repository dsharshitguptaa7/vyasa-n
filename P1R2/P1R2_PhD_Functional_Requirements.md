# P1R2 — VYASAᴺ SAMIKSHA Ph.D. Process Management: Functional Requirements Specification

**Document:** `P1R2_PhD_Functional_Requirements.md`  
**Revision:** `R2` (Supersedes P1 & P1R1; P1 and P1R1 preserved untouched)  
**Phase:** Design-Only Specification (Zero Code / Migrations / DB Changes)  
**Target Module:** VYASAᴺ SAMIKSHA (`sama_veda/phd`)  
**Date:** 2026-12-03 (IST)

> **Revision Summary (Changes from P1R1):**
> - Kept `P1-E` (Inactive/Unassigned Assistant Dean onboarding) completely open (`Option A` vs `Option B`, `PENDING SIGN-OFF`), including mid-lifecycle Assistant Dean inactivation behavior.
> - Expanded `P1-C` into a full two-step **Post-Dispatch Subject Correction** workflow (`Manager Request -> Dean Approve/Reject`) preserving original snapshots and clarifying reminder/directive transition rules.
> - Added **`PBD-08: Past VIVA Date Policy`** (`PENDING SIGN-OFF`) without assuming prohibition or permission.
> - Clarified **VC e-Office round immutability** (immutable submission fields + one-time immutable outcome transition + multi-round history).
> - Resolved **`THESIS_DISPATCHED`** uniformly as a historical milestone event (not a persisted resting `workflow_stage`).
> - Completed **`P1-D` (Late Report After Candidate Closure)** and **`PBD-05` (Terminal Dean Rejection metadata edit lock)** requirements.
> - Reconciled `report_received_date` validation across initial experts, replacement experts, late reports, and corrections, and added **`P1-F` (Manual Email Retry)** for permanent `EmailOutbox` failures.

---

## 1. Confirmed Requirements & Scope Boundaries

### Confirmed In-Scope (Locked)
1. **Internal Administration Only:** Operated solely by `MANAGER`, `ASSISTANT_DEAN`, `DEAN`, and `VICE_CHANCELLOR`. `super_admin` configures Subject/Cluster/Authority mappings in `/admin/atharva/*` without automatic operational access.
2. **Fresh Candidate Creation Only:** No candidate login, self-registration, candidate dashboard, or Excel data migration. `Manager` creates candidate records manually without requiring `users.id`.
3. **Existing Subject Mapping Reuse:** Reuses `nivaran_subjects → nivaran_subject_clusters → Assistant Dean` cleanly without duplicate subject tables.
4. **Step 1 (`Manager → Dean → VC via e-Office`):** Assistant Dean is not a Step 1 approver. VC approval is tracked manually against the university e-Office system (no external e-Office API).
5. **Step 2 (`Thesis Evaluation`):** Begins when `Manager` records `Thesis Sent Date`, dispatch proof, and 3 manually entered experts across 3 slots. Replacement preserves full history.
6. **Daily Overdue Reminders:** Initial 3 experts measure pending calendar days (`Asia/Kolkata`) from candidate `thesis_sent_date`; reminders fire strictly on `days_pending > 15` (first firing **Day 16**), daily until report receipt, addressed strictly to the dynamically resolved active `Assistant Dean`.
7. **Formal Dean ↔ Assistant Dean Directives:** Candidate-linked administrative directives with responses, attachments, follow-up remarks, and closure.
8. **VIVA Scheduling & Automatic Case Closure:** Permitted only when all **3 current** active expert reports are `RECEIVED`. One of the **3 current** active experts is selected and `viva_date` recorded, transitioning the case to **`CLOSED`**. Scope ends at VIVA scheduling.

---

## 2. Detailed Functional Requirements (R2)

### FR-01: Access Control & Isolation
- Active `User` (`is_active == True`, `is_deleted == False`) with active `NivaranAuthority` (`MANAGER`, `ASSISTANT_DEAN`, `DEAN`) or core role `vice_chancellor`.
- `applicant`, `sama_content_*`, `administrator`, `anudaan_*`, and non-authority `super_admin` receive `403 Forbidden`.

### FR-02: Candidate Creation, Subject Routing (`P1-E`) & Post-Dispatch Correction (`P1-C`)
- **FR-02.1:** `Manager` creates a candidate dossier (`candidate_name`, unique normalized `registration_number`, `candidate_email` for records only, `subject_id`, `research_centre`, `supervisor`, `admission_batch`, `research_mode`, optional `enrollment_number`/`candidate_phone`/`admission_date`/`thesis_title`). No `users.id` required.
- **FR-02.2 — Routing & `P1-E` (`PENDING SIGN-OFF`):** Selecting `subject_id` previews `SubjectCluster` and `Assistant Dean` (`NivaranAuthority.is_active == True` and `User.is_active == True`). Behavior when the mapped Assistant Dean is inactive or unassigned during onboarding remains **`PENDING SIGN-OFF`** under **`P1-E`**:
  - *Option A:* Block `POST /candidates` (`422`) until Super Admin resolves routing.
  - *Option B:* Allow creation in `QC_DRAFT` with an explicit warning, while blocking routing-dependent operations (e.g., Step 2 Dispatch / Directives) until active routing is available.
- **FR-02.3 — Mid-Lifecycle Assistant Dean Inactivation:** If a mapped Assistant Dean becomes inactive or unassigned *after* candidate creation, the candidate remains readable for `MANAGER`, `DEAN`, and `VICE_CHANCELLOR`; dossier headers display an unavailable-routing warning; new directives to that cluster are blocked (`422`); and daily Step 2 reminder scans record `BLOCKED_UNROUTABLE` attempts without fabricating recipients while alerting `DEAN`/`MANAGER`.
- **FR-02.4 — Subject Correction Pre- vs. Post-Dispatch (`P1-C` — `PENDING SIGN-OFF`):**
  - Pre-dispatch (`QC_DRAFT`, `RETURNED_BY_DEAN`, `VC_RETURNED`, `DEAN_APPROVED`, `VC_EOFFICE_PENDING`, `VC_APPROVED`): `Manager` may update `subject_id` via `PATCH /candidates/{id}` with mandatory `change_reason`.
  - **Post-Dispatch (`REPORTS_PENDING`, `READY_FOR_VIVA`):** Direct `PATCH /candidates/{id}` modification of `subject_id` is **prohibited (`409`)**. Subject correction requires a two-step formal correction workflow (**`P1-C`**): `Manager` submits a Subject Correction Request with new subject + mandatory reason -> `Dean` approves or rejects -> upon `APPROVED`, new `subject_id` takes immediate effect for live Assistant Dean scope, future/retryable reminders, and open directives, while original subject and cluster snapshots remain permanently preserved in history and request records. *(Super Admin cluster-to-Assistant-Dean transfers continue to take effect dynamically via `/admin/atharva/*`.)*

### FR-03: Step 1 — Pre-PhD Quality Check & VC e-Office Multi-Round Tracking
- **FR-03.1 (`P1-A` — `PENDING SIGN-OFF`):** `Manager` uploads `QUALITY_CHECK_DOSSIER` and saves structured `sama_phd_committee_reviews`. Whether a separate `COMMITTEE_REVIEW_MINUTES` upload is mandatory before Dean submission is governed by **`P1-A`**.
- **FR-03.2 (`PBD-05` — `PENDING SIGN-OFF`):** Active `DEAN` approves (`DEAN_APPROVED`), returns (`RETURNED_BY_DEAN`), or rejects (`REJECTED_BY_DEAN`) with mandatory remarks. If **`PBD-05`** confirms `REJECTED_BY_DEAN` as terminal, all metadata/document/committee editing and resubmission endpoints are **locked (`409`)** in `REJECTED_BY_DEAN` (identical to `VC_REJECTED`).
- **FR-03.3 (Immutable Round Details & Multi-Round VC e-Office History):**
  - Each VC e-Office cycle is stored as a distinct record in `sama_phd_vc_eoffice_records` (`eoffice_round_number`, `is_current`).
  - Submission details (`eoffice_file_number`, `sent_to_vc_date`, initiating user/role snapshots) are immutable once recorded for that round.
  - Recording the VC outcome (`VC_APPROVED`, `VC_RETURNED`, or `VC_REJECTED` with `vc_decision_date`, remarks, and mandatory `VC_EOFFICE_PROOF` on `VC_APPROVED`) finalizes that round **once**, locking 100% of its fields permanently.
  - **`VC_RETURNED`** transitions the candidate to the distinct workflow stage **`VC_RETURNED`** (never `RETURNED_BY_DEAN`), allowing Manager/Dean either to initiate a new e-Office round (`eoffice_round_number + 1 -> VC_EOFFICE_PENDING`) or revise and resubmit to Dean (`SUBMITTED_TO_DEAN`). Previous e-Office rounds are never overwritten. Write permissions (`MANAGER` & `DEAN` vs also `VC`) remain **`PBD-02` (`PENDING SIGN-OFF`)**.

### FR-04: Step 2 — Thesis Dispatch & Three-Expert Panel
- Starts strictly from `VC_APPROVED` (`VC_APPROVED` round + `VC_EOFFICE_PROOF` verified).
- `Manager` records `thesis_sent_date`, dispatch proof (`THESIS_DISPATCH_PROOF`), and 3 manually entered experts (`Slots 1, 2, 3`). Recording Step 2 logs a `STEP2_THESIS_DISPATCHED` milestone event and atomically places the candidate into resting stage **`REPORTS_PENDING`**.
- Expert replacement (`Slots 1, 2, 3`) preserves prior assignments (`is_current = False`, `replacement_reason`, `replaced_at`, `replaced_by_assignment_id`) and sets prior evaluation to `SUPERSEDED_BY_REPLACEMENT`.

### FR-05: Expert Report Tracking, Receipt Dates, Corrections & Late Reports (`P1-D`)
- **FR-05.1 (`report_received_date` Validation):**
  - Initial 3 experts (`assignment_sequence == 1`): `candidate.thesis_sent_date <= report_received_date <= today_ist()` (and `>= assignment.dispatch_date`).
  - Active replacement experts (`assignment_sequence >= 2`): `assignment.dispatch_date <= report_received_date <= today_ist()`.
- **FR-05.2 (Report Corrections):** Updating a `RECEIVED` current evaluation before closure requires mandatory `correction_reason`, preserves `first_report_received_date` alongside updated receipt date, uploads `version_number = prev + 1` in `sama_phd_documents` (enforced via single-current partial unique index), and behaves idempotently on identical `sha256_checksum` retries.
- **FR-05.3 — Replaced Expert Late Report (`P1-D` — `PENDING SIGN-OFF`):** If a report arrives later from a replaced (`is_current == False`, `SUPERSEDED_BY_REPLACEMENT`) expert—even **after** the candidate has reached `CLOSED`—handling follows **`P1-D`** (`archive-late-report` vs general correspondence). When archived, it stays strictly historical (`REPLACED_EXPERT_LATE_REPORT`), **never** changes `report_status` (`SUPERSEDED_BY_REPLACEMENT`), **never** counts toward the 3 current expert reports, and **never** alters `workflow_stage` or `sama_phd_viva_schedules`.

### FR-06: Overdue Reminders (`Day 16+` Daily, Retry & Permanent Failure Handling)
- **Initial 3 experts:** Pending duration uses `(today_ist() - candidate.thesis_sent_date).days`.
- **Replacement experts (`PBD-01` — `PENDING SIGN-OFF`):** Baseline (`candidate.thesis_sent_date` vs replacement `assignment.dispatch_date`) remains pending sign-off.
- Daily reminders fire on `days_pending > 15` (**Day 16+**) in `Asia/Kolkata` strictly to the active `Assistant Dean`.
- **Event vs Attempt & Permanent Email Failure:** Reminder event identity (`sama_phd_reminder_events`) is separated from delivery attempts (`sama_phd_reminder_attempts`). Permanent `EmailOutbox` exhaustion (`FAILED`) leaves `IN_APP` intact, surfaces failure visibly with audit trace, still generates next-day reminders if report stays `PENDING`, and leaves manual same-day email retry governed by **`P1-F` (`PENDING SIGN-OFF`)**. User email opt-out handling remains **`PBD-07` (`PENDING SIGN-OFF`)**.

### FR-07: Formal Dean ↔ Assistant Dean Directives
- Pre-closure directives allow `DEAN` issuance, scoped `ASSISTANT_DEAN` response + attachments, follow-ups, and closure. New directives after `CLOSED` are prohibited; continuing already-open directives post-closure remains **`P1-B` (`PENDING SIGN-OFF`)**.

### FR-08: VIVA Scheduling, Closure & `PBD-08` Past VIVA Date Policy
- Triggered only from `READY_FOR_VIVA` when transactional `SELECT ... FOR UPDATE` confirms all 3 active slots have `RECEIVED` reports and verified `EXPERT_REPORT` files, and the selected expert is 1 of the candidate's 3 current experts (`PBD-06`: `MANAGER` only vs `MANAGER | DEAN`).
- `viva_date` MUST satisfy `viva_date >= max(3 report_received_dates)`. Whether **past VIVA dates (`viva_date < today_ist()`)** are prohibited or allowed is governed by **`PBD-08` (`PENDING SIGN-OFF`)**.
- Saving VIVA schedule transitions candidate atomically to **`CLOSED`**; post-closure VIVA date rescheduling remains **`PBD-03` (`PENDING SIGN-OFF`)**.
