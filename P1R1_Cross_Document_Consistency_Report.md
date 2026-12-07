# P1R1 — Cross-Document Consistency & Architecture Audit Report

**Document:** `P1R1_Cross_Document_Consistency_Report.md`  
**Revision Reviewed:** `P1R1` Package (`9` revised design documents; original `P1_PhD_*.md` preserved unchanged)  
**Scope:** Strictly Documentation & Architecture Review (Zero Application Code, Migrations, or DB Changes)  
**Date:** 2026-12-03 (IST)

---

## 1. Executive Summary

This report documents every inconsistency, schema edge case, and policy ambiguity identified in the initial P1 design package, details the **14 mandatory architectural corrections (A–N)** applied across the `P1R1` documentation suite, verifies 1-to-1 cross-document alignment across all 9 `P1R1_PhD_*.md` deliverables, and inventories the **12 Pending Policy Decisions (`PENDING_USER_SIGN_OFF`)** that must be signed off before Phase 1 implementation begins.

---

## 2. Issues Identified in Initial P1 & Corrections Applied in P1R1 (`A–N`)

| ID | Issue Identified in Initial P1 | P1R1 Correction Applied Across Package |
| :--- | :--- | :--- |
| **A** | VC return overwrote workflow back to `RETURNED_BY_DEAN`; `sama_phd_vc_eoffice_records` had `UNIQUE(candidate_id)` overwriting prior e-Office cycles; stage names mixed `REJECTED_BY_VC` vs `VC_REJECTED`. | Introduced distinct `VC_RETURNED` & `VC_EOFFICE_PENDING` states and unified `VC_REJECTED` across DB `CHECK`, State Machine, API, Frontend badges, and Dashboard `stage_counts`. Removed `UNIQUE(candidate_id)` on `sama_phd_vc_eoffice_records`; added `eoffice_round_number`, `is_current`, `UNIQUE(candidate_id, eoffice_round_number)`, and partial unique index `WHERE is_current = TRUE` so every e-Office submission/return/decision round is preserved historically. |
| **B** | `sama_phd_reminder_logs` combined logical reminder identity with delivery attempts and required `NOT NULL` recipient FKs, causing failed/inactive attempts to risk blocking valid same-day retries or forcing fabricated recipients. | Replaced with 2-table design: **`sama_phd_reminder_events`** (`UNIQUE(evaluation_id, reminder_date_ist)` + nullable recipient fields + retryable `event_status IN ('PENDING_DISPATCH','DISPATCHED','FAILED_NEEDS_RETRY','BLOCKED_UNROUTABLE')`) and **`sama_phd_reminder_attempts`** (ordered append-only log of dispatch/block outcomes). Preserves Day-16+ `Asia/Kolkata` policy while enabling safe same-day retries once transient failures or inactive Assistant Dean accounts are resolved. |
| **C** | `sama_phd_documents` lacked a partial unique DB constraint ensuring only one `is_current = TRUE` document per logical group. | Added PostgreSQL partial unique index **`uq_sama_phd_doc_one_current_per_group`** on `(candidate_id, document_group_key) WHERE is_current = TRUE` plus `SELECT ... FOR UPDATE` version swap rules retaining all prior versions for audit and download. |
| **D** | `sama_phd_viva_schedules` mixed DB constraints with service checks, lacked a DB-level candidate-to-expert cross-check, and left past VIVA dates unspecified. | Separated **DB invariants** (composite `FOREIGN KEY (candidate_id, selected_expert_assignment_id) REFERENCES sama_phd_expert_assignments (candidate_id, id)`, `CHECK (all_three_reports_verified = TRUE)`) from **transactional `SELECT ... FOR UPDATE` checks** (`workflow_stage == 'READY_FOR_VIVA'`, 3/3 active `RECEIVED` docs, `is_current == True`). Explicitly prohibited past VIVA dates at scheduling (`viva_date >= today_ist()` and `>= max(report_received_dates)`). |
| **E** | `P1` mixed whether `COMMITTEE_REVIEW_MINUTES` was optional alongside structured `sama_phd_committee_reviews` + `QUALITY_CHECK_DOSSIER`. | Reconciled across FR, DB, API, UI, and State Machine: structured review + `QUALITY_CHECK_DOSSIER` are confirmed mandatory, and whether a separate `COMMITTEE_REVIEW_MINUTES` upload is mandatory is captured as **`P1-A` (`PENDING_USER_SIGN_OFF`)**. |
| **F** | Replaced expert's late-arriving report was rejected cleanly only onto superseded slot and loosely pushed to `OTHER` without structured tracking/audit. | Defined `POST /step2/experts/{assignment_id}/archive-late-report`, `REPLACED_EXPERT_LATE_REPORT` category, `late_report_*` archival columns on `sama_phd_expert_evaluations`, `PHD_REPLACED_EXPERT_LATE_REPORT_ARCHIVED` audit log, strict exclusion from 3/3 report completion, and formal decision **`P1-D` (`PENDING_USER_SIGN_OFF`)**. |
| **G** | Ordinary `PATCH /candidates/{id}` permitted `subject_id` changes even after Step 2 Thesis Dispatch, risking silent Assistant Dean jurisdiction shifts mid-evaluation. | Locked `subject_id` in `PATCH /candidates/{id}` once thesis dispatch occurs (`409 PHD_SUBJECT_LOCKED_AFTER_DISPATCH`); separated **candidate subject correction** (`POST /subject-correction`, **`P1-C`**) from **Super Admin cluster transfer** in `/admin/atharva/*` (dynamic cluster routing retained). |
| **H** | Directives continuation after candidate reaches `CLOSED` was ambiguous regarding Assistant Dean responses/attachments vs Dean closure. | Clarified across State Machine, RBAC, API, and UI: creating **new** directives or Step 2 mutations after `CLOSED` is strictly blocked (`409`); continuing/closing **already-open** directives is isolated cleanly as **`P1-B` (`PENDING_USER_SIGN_OFF`)**. |
| **I** | Dean queue permissions (`MANAGER` read-only vs hidden), VC e-Office tracking roles, and Super Admin isolation had minor cross-doc wording gaps. | Synchronized 1:1 across RBAC, API, and Frontend routes: `GET /step1/dean-queue` & `/dean-approvals` allow `DEAN` (decide), `MANAGER` (read-only), `VICE_CHANCELLOR` (read-only); `PUT/POST /step1/vc-eoffice` allows `MANAGER` & `DEAN` (`VC` controlled by **`PBD-02`**); `super_admin` has zero operational Ph.D. access. |
| **J** | `sama_phd_viva_schedules` was 1:1 without revision columns, conflicting with optional post-closure rescheduling (`PATCH /viva-schedule`). | Added `reschedule_sequence`, `is_current` partial unique index, `previous_schedule_id`, `change_reason`, full `PATCH /candidates/{id}/viva-schedule` contract, `PHD_VIVA_RESCHEDULED` audit event, and explicit retention of candidate `workflow_stage == 'CLOSED'` (governed by **`PBD-03`**). |
| **K** | Initial vs replacement expert reminder baseline phrasing needed clearer separation. | Explicitly locked confirmed policy: **initial 3 experts (`assignment_sequence == 1`) MUST use `candidate.thesis_sent_date`**. **`PBD-01`** applies strictly to **replacement experts (`assignment_sequence >= 2`)**. |
| **L** | `P1` suggested bypassing `NotificationPreference.email_enabled = False` unilaterally and used `NORMAL` priority instead of `NotificationPriority.MEDIUM`. | Fixed `NotificationPriority` enum (`LOW`/`MEDIUM`/`HIGH`/`CRITICAL`), documented `NotificationEngine.process_event()`'s `db.commit()` transaction boundary, separated in-app vs mandatory email delivery tracking, and preserved **`PBD-07` (`PENDING_USER_SIGN_OFF`)** without silently mandating bypass. |
| **M** | `sama_phd_candidate_stage_history` implied stage transitions only; dashboard `stage_counts` merged rejections and omitted `VC_RETURNED` & `THESIS_DISPATCHED`. | Added `event_category` (`STAGE_TRANSITION`, `SAME_STAGE_ACTION`, `ADMINISTRATIVE_LOG`) to `sama_phd_candidate_stage_history`; aligned `GET /dashboard/summary` and `PhdDashboardPage` to display all **14 canonical `workflow_stage` states** 1:1. |
| **N** | Report correction semantics needed explicit versioning, reason validation, and idempotency specification. | Specified `report_version`, mandatory `correction_reason` on re-uploads (`RECEIVED -> RECEIVED`), non-destructive `vN+1` vault versioning, `Idempotency-Key` / `(expected_report_version, sha256_checksum)` duplicate-submission guard, and audit diff logging. |

---

## 3. Cross-Document Validation Matrix (`P1R1` Suite)

All nine `P1R1` documents were cross-checked against each other and verified codebase facts:

| Validation Dimension | Verified Consistent Across All 9 `P1R1` Documents? | Notes / Exact Anchors Verified |
| :--- | :---: | :--- |
| **Canonical Workflow Stages (`14` states) & `step1_status` / `step2_status`** | **PASS** | Identical enum strings across `Database_Design`, `Workflow_State_Machine`, `API_Contracts`, `Frontend_Screen_Specification`, and `Dashboard` counts. |
| **Database Entities, FKs, Partial Unique Indexes & Retention (`15` tables)** | **PASS** | `sama_phd_research_centres` .. `sama_phd_viva_schedules` match ER diagram, constraints, and API schemas cleanly; zero collision with existing 103 tables at Alembic head `8b29c54e1039`. |
| **RBAC Parity (`API_Contracts` ↔ `RBAC_Matrix` ↔ `Frontend_Screen_Specification`)** | **PASS** | `/dean-approvals`, `/vc-eoffice`, `/directives`, `/viva-queue`, post-dispatch subject correction, late archival, and `super_admin` exclusion match across all 3 docs. |
| **Notification Priority & Engine Behavior (`engine.py` / `contracts.py`)** | **PASS** | Uses exact `LOW` / `MEDIUM` / `HIGH` / `CRITICAL` enum; commits domain DB transaction before invoking `NotificationEngine.process_event()`. |
| **Reminder Idempotency & Multi-Worker Safety** | **PASS** | PostgreSQL advisory lock + `sama_phd_reminder_events` `(evaluation_id, reminder_date_ist)` + `sama_phd_reminder_attempts` + `NotificationEngine` `event_id` deduplication. |
| **Document Storage & Versioning (`storage_service`)** | **PASS** | Single-current partial unique index `WHERE is_current = TRUE`, private ACL, magic-byte check, zero public URLs, positive-allowlist `FileResponse` download. |
| **12 Pending Policy Decisions (`PBD-01`–`PBD-07`, `P1-A`–`P1-E`)** | **PASS** | Every pending decision is explicitly marked `PENDING_USER_SIGN_OFF` across all relevant docs with zero silent assumptions. |

---

## 4. Pending User Decisions Inventory (`PENDING_USER_SIGN_OFF`)

All 12 unresolved policy decisions are specified in full (exact question, options, operational/technical implications, *Recommendation Only*, and status) inside [P1R1_PhD_Risks_Open_Decisions.md](file:///c:/Projects/VYASA/P1R1_PhD_Risks_Open_Decisions.md):

- **PBD-01:** Replacement expert reminder baseline (`candidate.thesis_sent_date` vs replacement `dispatch_date`). *(Initial 3 experts locked to `thesis_sent_date`.)*
- **PBD-02:** VC e-Office update permission (`MANAGER`/`DEAN` only vs also `VICE_CHANCELLOR`).
- **PBD-03:** VIVA rescheduling after closure (strictly immutable vs audited reschedule keeping `CLOSED`).
- **PBD-04:** Post-Dean candidate cancellation authority & cancelled `registration_number` reuse policy.
- **PBD-05:** `REJECTED_BY_DEAN` terminal vs allowing resubmission round.
- **PBD-06:** VIVA scheduling authority (`MANAGER` only vs `MANAGER` + `DEAN`).
- **PBD-07:** Mandatory Day-16+ email reminders vs `NotificationPreference.email_enabled` opt-out.
- **P1-A:** Mandatory separate upload of `COMMITTEE_REVIEW_MINUTES` alongside structured review + `QUALITY_CHECK_DOSSIER`.
- **P1-B:** Continuation/closure of already-open directives after candidate `CLOSED`.
- **P1-C:** Approval requirement for candidate `subject_id` correction after Thesis Dispatch.
- **P1-D:** Structured archival of replaced expert's late report (`REPLACED_EXPERT_LATE_REPORT`) vs general vault `OTHER`.
- **P1-E:** Onboarding behavior (`POST /candidates`) when mapped Assistant Dean is inactive or unassigned.

---

## 5. Remaining Architecture & Operational Risks

1. **Unverified Production Runtime State (`BLOCKED` in P0):** Live `DIGITALOCEAN_PROD` Alembic revision, active `EmailOutboxWorker` process (`run_email_worker.py`), DigitalOcean `STORAGE_PROVIDER=spaces` (`ACL="private"`), `BREVO_API_KEY`, and `User.is_active` across all 10 Subject Cluster Assistant Deans remain unverified without production access.
2. **Email Queue Backlog Observed in `NEON_DEV`:** Empirical P0 check showed `45 PENDING / 0 SENT` rows in `email_outbox` because `Dockerfile` and `render.yaml` do not auto-start `run_email_worker.py`. Continuous worker execution in DigitalOcean is a hard prerequisite for Day-16 email reminders.
3. **Notification Transaction Sequencing Risk:** Since `NotificationEngine.process_event()` executes `db.commit()`, Ph.D. services must invoke notification calls only after the primary workflow transaction commits.

---

## 6. Final Verdict

### Design Readiness Verdict: **DOCUMENTATION READY FOR POLICY SIGN-OFF (`P1R1` COMPLETE)**

- The `P1R1` design suite resolves every cross-document inconsistency (`A–N`), reflects verified VYASAᴺ repository internals accurately without claiming unverified production runtime states, and preserves all confirmed functional boundaries.
- **Next Gate Before Implementation Planning:** Obtain explicit user sign-off on **PBD-01`–`PBD-07** and **P1-A`–`P1-E**, plus DevOps verification of `DIGITALOCEAN_PROD` (`alembic current == 8b29c54e1039`, running `EmailOutboxWorker`, private Spaces config, and active authority `User` accounts).
