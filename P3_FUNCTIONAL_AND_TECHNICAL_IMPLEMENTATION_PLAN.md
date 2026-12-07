# P3 Functional and Technical Implementation Plan
## VYASAᴺ SAMIKSHA — Ph.D. Process Management

**Date:** 2026-12-03 (IST)  
**Basis:** Original Phased Roadmap (`P1_PhD_Risks_Open_Decisions.md` §4, `P1R1` §4, `P1R2` §3) + `P1R3-FC1` Design Package  
**Prerequisite:** P2 Database Foundation + Backend Core (completed & manually upgraded to `8b29c54e1040`), plus **explicit university governance sign-off on gating pending policy decisions**.

---

## 1. Position of P3 Within the Project Phase Plan

Per the documented Phase Roadmap (`P1` -> `P1R2`):
- **Completed — P2 (Database Foundation + Backend Core):** Normalized 15 `sama_phd_*` tables, Alembic `8b29c54e1040`, `exceptions.py`, `dependencies.py` (RBAC + cluster scope), `routing_adapter.py`, `candidate_service.py` (Centres, Supervisors, Onboarding, 13-stage `G2`–`G6` editability, optimistic locking), `document_service.py` (`storage_service` private vault + versioning), core Pydantic schemas, `/api/modules/sama-veda/phd/*` core routes, and `CentralAuditService` lazy integration.
- **This Phase — P3 (Backend Workflows, Policy Migrations, Notifications & Scheduler):** Implements **all remaining backend workflow execution, conditional schema migrations (`PBD-04` index / `P1-C` / `PBD-08` Opt C if selected), `SAMIKSHA_PHD` notifications, daily `Asia/Kolkata` overdue reminder scanner, directives, VIVA closure, and live 13-stage dashboard telemetry APIs**.
- **Next Phase — P4 (Frontend Implementation & End-to-End UAT):** Dedicated frontend build under `frontend/src/modules/sama-veda/phd/` inside `<AuthorityScopedRoute>` (outside `DualModeOutletLayout`), navigation integration (`navigation.ts`), and 4-persona UAT *(planned in P4 per original roadmap; this plan documents the exact UI screen bindings each P3 endpoint powers without merging P4 frontend build into P3 unless explicitly re-scoped).*

---

## 2. Reused VYASA & P2 Foundations (Zero Duplicate Infrastructure)

Every P3 service MUST reuse existing VYASA & P2 primitives:
- **Auth, RBAC & Scoping:** `get_phd_actor`, `require_phd_manager`, `require_phd_dean`, `require_phd_roles(...)`, `assert_candidate_scope` ([dependencies.py](file:///C:/Projects/VYASA/backend/app/modules/sama_veda/phd/dependencies.py)).
- **Subject Routing & Multi-Dean Resolution:** `PhdRoutingAdapter` (`check_onboarding_routing`, `resolve_subject_routing`, `resolve_active_deans`, `build_snapshot_from_subject`) ([routing_adapter.py](file:///C:/Projects/VYASA/backend/app/modules/sama_veda/phd/services/routing_adapter.py)).
- **Document Vault:** `PhdDocumentService` & `sama_phd_documents` (`uq_sama_phd_doc_one_current_per_group`, canonical `POST /candidates/{id}/documents`).
- **Stage History & Audit:** `PhdCandidateStageHistory` (`STAGE_TRANSITION`, `SAME_STAGE_ACTION`, `ADMINISTRATIVE_LOG`) + `_log_phd_audit` (`CentralAuditService`).
- **Timezone & Concurrency:** `now_ist()`, `today_ist()` (`Asia/Kolkata`, [timezone.py](file:///C:/Projects/VYASA/backend/app/core/timezone.py)), `SELECT ... FOR UPDATE`, PostgreSQL `pg_try_advisory_lock`.
- **Notifications & Email:** `NotificationPillarRegistry`, `NotificationEngine.process_event()` *(called strictly post-commit)*, `EmailOutbox` + `EmailOutboxWorker`.

---

## 3. P3 Feature-by-Feature Implementation Breakdown

> **Sequencing Principle:** Execute P3 in `5` clean backend increments (Sprints `P3.1`–`P3.5`), preceded by **Sprint `P3.0` (Additive Policy Migrations & Config)** immediately after policy sign-off.

### P3.0 — Policy Sign-Off Config & Conditional Additive Migration
- **Purpose:** Lock approved runtime options for all 14 decisions and apply any required additive schema changes cleanly on top of `8b29c54e1040`:
  - If **`P1-C` Option A** approved: add Table #16 `sama_phd_subject_correction_requests` (`uq_sama_phd_subj_corr_one_pending`, cancellation columns, composite FKs).
  - If **`PBD-08` Option C** approved: add Table #17 `sama_phd_viva_date_override_requests` (`uq_sama_phd_viva_ovr_cand_id`, `uq_sama_phd_viva_ovr_one_pending`, NO reverse FK `consumed_by_viva_schedule_id`) + add `override_request_id` (`fk_sama_phd_viva_override`, `uq_sama_phd_viva_one_schedule_per_override`) on `sama_phd_viva_schedules`.
  - If **`PBD-04` conditional `registration_number` reuse** approved: swap `uq_sama_phd_cand_reg_no_norm` to `WHERE is_cancelled IS FALSE`.
- **Note:** Zero breaking changes to P2's 15 tables.

---

### Feature P3.1 — Step 1 Quality Check, Dean Approvals & Immutable Multi-Round VC e-Office
- **Functional Objective:** Execute internal Pre-Ph.D. verification from `QC_DRAFT` through Dean decision and manual VC e-Office approval (`VC_APPROVED`) prior to thesis dispatch.
- **Authorities Involved:** `MANAGER` (committee reviews, submit/resubmit QC, VC e-Office entry), `DEAN` (approve/return/reject QC, optional VC e-Office entry), `VICE_CHANCELLOR` (read-only per `PBD-02` Option A, or write if Option B approved), `ASSISTANT_DEAN` (cluster-scoped read-only).
- **Workflow & State Transitions:**
  - `QC_DRAFT` / `RETURNED_BY_DEAN` / (`REJECTED_BY_DEAN` if `PBD-05`=B) -> `SUBMITTED_TO_DEAN` (`P1-E` B1 allows / B2 blocks unrouted).
  - `SUBMITTED_TO_DEAN` -> `DEAN_APPROVED` | `RETURNED_BY_DEAN` | `REJECTED_BY_DEAN`.
  - `DEAN_APPROVED` / `VC_RETURNED` -> `VC_EOFFICE_PENDING` (`INITIATE_ONLY`) or atomic `VC_APPROVED` / `VC_RETURNED` / `VC_REJECTED` (`INITIATE_WITH_DECISION`); `VC_EOFFICE_PENDING` -> `VC_APPROVED` | `VC_RETURNED` | `VC_REJECTED` (write-once `/decision`).
  - `VC_RETURNED` -> round `N+1` e-Office OR `SUBMITTED_TO_DEAN` (QC revision) OR `CANCELLED`.
- **Backend Service & APIs:**
  - New `backend/app/modules/sama_veda/phd/services/step1_service.py` + `schemas/step1.py`.
  - Endpoints:
    - `POST /candidates/{candidate_id}/committee-reviews`
    - `POST /candidates/{candidate_id}/step1/submit`
    - `GET /step1/dean-queue`
    - `POST /candidates/{candidate_id}/step1/dean-decision`
    - `GET /step1/vc-eoffice-queue`
    - `POST /candidates/{candidate_id}/step1/vc-eoffice/rounds` (`INITIATE_ONLY` | `INITIATE_WITH_DECISION`)
    - `POST /candidates/{candidate_id}/step1/vc-eoffice/rounds/{round_id}/decision`
- **Database Usage:** Existing P2 tables `sama_phd_committee_reviews`, `sama_phd_step1_approvals` (`uq_sama_phd_step1_one_pending`), `sama_phd_vc_eoffice_records` (`uq_sama_phd_vce_round`, `uq_sama_phd_vce_one_current`), `sama_phd_candidate_stage_history`.
- **Future Frontend Screens (Phase 4 Spec `§2.2 Tab 2`):** Step 1 QC submission checklist, Dean Approval Queue page & modal, VC e-Office Two-Mode Initiation & Round History timeline (`initiation_remarks` distinct from `decision_remarks`).
- **RBAC, Notifications & Audit:** `MANAGER`/`DEAN` strictly separated on Step 1 submission vs Dean decision; `central_audit` records `PHD_COMMITTEE_REVIEW_RECORDED`, `STEP1_SUBMITTED_TO_DEAN` / `STEP1_RESUBMITTED_TO_DEAN`, `STEP1_DEAN_APPROVED`/`RETURNED`/`REJECTED`, `VC_EOFFICE_ROUND_INITIATED`/`DECIDED`; post-commit notifications (`SAMIKSHA_PHD`) alert active Deans on submit & Manager on Dean/VC decisions.
- **Dependencies on P2 & Policies:** Reuses `PhdCandidateService`, `PhdDocumentService`, `PhdRoutingAdapter.resolve_active_deans()`. Gated by **`P1-E`, `P1-A`, `PBD-05`, `PBD-02`**.
- **Acceptance Criteria Summary:** Multi-round VC history strictly immutable (`initiation_*` immutable on insert; outcome write-once; `VC_RETURNED` never conflated with `RETURNED_BY_DEAN`; `VC_APPROVED` rejects missing `proof_document_id` at both service & DB CHECK level).

---

### Feature P3.2 — Candidate Cancellation & Post-Dispatch Subject Correction (`P1-C`, `PBD-04`)
- **Functional Objective:** Provide audited candidate cancellation and post-dispatch Academic Subject reassignment without corrupting active cluster routing or Step 2 history.
- **Authorities Involved:** `MANAGER` (pre-Dean cancel; request/withdraw subject correction), `DEAN` (post-Dean cancel concurrence per `PBD-04`; approve/reject/cancel subject correction per `P1-C`).
- **Workflow & State Transitions:**
  - Any non-closed/non-terminal stage -> `CANCELLED` (requires `cancellation_reason`, sets `is_cancelled=True`, `cancelled_at`).
  - Post-dispatch (`REPORTS_PENDING`, `READY_FOR_VIVA`): `subject_id` reassignment updates `PhdCandidate.subject_id` + snapshots (`subject_name_snapshot`, `subject_cluster_id_snapshot`) cleanly once approved per `P1-C`.
- **Backend Service & APIs:**
  - `POST /candidates/{candidate_id}/cancel` (in `candidate_service.py`).
  - New `subject_correction_service.py` (if `P1-C` Option A/B): `POST /candidates/{candidate_id}/subject-correction-requests`, `GET /subject-correction-requests`, `POST /subject-correction-requests/{request_id}/decision`, `POST /subject-correction-requests/{request_id}/cancel`.
- **Database Changes:** None for `PBD-04` unless conditional `registration_number` reuse selected (index swap in `P3.0`); Table #16 (`sama_phd_subject_correction_requests`) iff `P1-C` Option A.
- **Future Frontend Screens (Phase 4 Spec `§2.2 Tab 1`):** Cancellation confirmation modal; Post-Dispatch `Request Subject Correction` / Withdraw / Dean Approval Queue cards.
- **RBAC, Notifications & Audit:** `CentralAuditService` logs `PHD_CANDIDATE_CANCELLED`, `PHD_SUBJECT_CORRECTION_REQUESTED`/`APPROVED`/`REJECTED`/`CANCELLED`; post-commit notification to newly resolved vs previous Assistant Dean upon approved subject move.
- **Dependencies on P2 & Policies:** Reuses `PhdRoutingAdapter`, `PhdCandidate` version lock. Gated by **`PBD-04`**, **`P1-C`**.

---

### Feature P3.3 — Step 2 Thesis Dispatch, 3-Slot Experts, Report Tracking & Late Archival
- **Functional Objective:** Manage thesis dispatch (`VC_APPROVED` -> `REPORTS_PENDING`), manual 3-slot expert assignment & replacement history, independent report tracking toward `READY_FOR_VIVA`, and replaced-expert late correspondence (`P1-D`).
- **Authorities Involved:** `MANAGER` (all Step 2 write actions); `ASSISTANT_DEAN` (cluster-scoped view), `DEAN` & `VICE_CHANCELLOR` (read-all).
- **Workflow & State Transitions:**
  - `VC_APPROVED` -> `REPORTS_PENDING` (via `STEP2_THESIS_DISPATCHED` event in stage history; requires `thesis_sent_date`, `THESIS_DISPATCH_PROOF` doc, 3 experts in Slots `1,2,3`, and **active Assistant Dean route unconditionally under all `P1-E` options**).
  - Pre-closure Slot Replacement (`Slots 1..3`): sets old assignment `is_current=False`, `replaced_at=now()`, `replaced_by_assignment_id=new.id`; marks old evaluation `SUPERSEDED_BY_REPLACEMENT`; inserts new `seq+1` assignment + `PENDING` evaluation; if candidate was `READY_FOR_VIVA` (all 3 received) and new slot is `PENDING`, auto-reverts `workflow_stage` `READY_FOR_VIVA -> REPORTS_PENDING`.
  - Report Recording & Correction: validates date bounds (`>= thesis_sent_date` for `seq=1`, `>= dispatch_date` for `seq>=2`, `<= today_ist()`), preserves `first_report_received_date` on report corrections (`vN+1` doc, SHA-256 duplicate guard); when 3/3 active slots are `RECEIVED`, auto-transitions `REPORTS_PENDING -> READY_FOR_VIVA`.
  - Late Report (`P1-D`): either `/archive-late-report` (`Option A1/A2`) or canonical `/documents` `OTHER` pre-closure (`Option B`).
- **Backend Service & APIs:**
  - New `backend/app/modules/sama_veda/phd/services/step2_service.py` + `schemas/step2.py`.
  - Endpoints:
    - `POST /candidates/{candidate_id}/step2/dispatch`
    - `POST /candidates/{candidate_id}/step2/experts/{slot_number}/replace`
    - `POST /candidates/{candidate_id}/step2/experts/{assignment_id}/report`
    - `POST /candidates/{candidate_id}/step2/experts/{assignment_id}/archive-late-report` *(iff `P1-D` Option A1/A2)*
- **Database Usage:** Existing P2 tables `sama_phd_candidates` (dispatch fields + `fk_sama_phd_cand_dispatch_doc`), `sama_phd_expert_assignments` (`uq_sama_phd_exp_one_current_per_slot`), `sama_phd_expert_evaluations`, `sama_phd_documents`. Zero DDL changes required.
- **Future Frontend Screens (Phase 4 Spec `§2.2 Tabs 3–4`):** Step 2 Dispatch & 3-Slot Expert Manager panel, Replacement modal preserving history, Report receipt/correction form, `Archive Late Report` vs `OTHER` Vault behavior.
- **RBAC, Notifications & Audit:** `MANAGER`-only mutations with `SELECT ... FOR UPDATE`; emits `phd.step2_dispatched`, `phd.expert_replaced`, `phd.all_three_reports_received` post-commit; full stage-history + audit trails.
- **Dependencies on P2 & Policies:** Reuses `PhdRoutingAdapter`, `PhdDocumentService`, `PhdCandidate`. Gated by **`P1-E` (dispatch check confirmed required under both A/B)**, **`P1-D`**.

---

### Feature P3.4 — Notifications (`SAMIKSHA_PHD`), Day-16+ Reminder Scheduler & Outbox Telemetry
- **Functional Objective:** Automate daily Day-16+ overdue evaluation alerts to the dynamically resolved active Cluster Assistant Dean, handle mid-lifecycle inactivation cleanly via `BLOCKED_UNROUTABLE` same-day recovery, and expose `EmailOutbox` delivery telemetry (`P1-F`, `PBD-01`, `PBD-07`).
- **Authorities Involved:** System background scanner (`Asia/Kolkata` daily); recipient `ASSISTANT_DEAN`; operational monitors `MANAGER`, `DEAN` (manual email retry if `P1-F`=A).
- **Backend Service & APIs:**
  - New `backend/app/services/notifications/sama_phd_catalogue.py` + registration of `"SAMIKSHA_PHD"` in `NotificationPillarRegistry._bootstrap_builtin_pillars()` ([registry.py](file:///C:/Projects/VYASA/backend/app/services/notifications/registry.py)).
  - New `backend/app/modules/sama_veda/phd/services/reminder_service.py` + FastAPI lifespan / scheduler hook guarded by PostgreSQL `pg_try_advisory_lock`.
  - Endpoints:
    - `GET /step2/overdue-reports` (paginated, cluster-scoped for AD, shows `days_pending_ist` & latest event/outbox telemetry)
    - `GET /candidates/{candidate_id}/reminders` (joins `EmailOutbox` dynamically: `email_attempt_count`, `email_max_attempts`, `email_error_message`)
    - `POST /reminders/events/{event_id}/retry-email` *(iff `P1-F` Option A)*
- **Database Usage:** Existing P2 tables `sama_phd_reminder_events` (`uq_sama_phd_rem_evt_eval_date`, `ck_sama_phd_rem_evt_gt15`) & `sama_phd_reminder_attempts` (`uq_sama_phd_rem_att_num`, FKs to `notifications` & `email_outbox`). Zero DDL changes required.
- **Concurrency & Idempotency Guarantees:**
  - PostgreSQL advisory lock prevents concurrent uvicorn workers from scanning simultaneously; `SELECT ... FOR UPDATE SKIP LOCKED` + `UNIQUE(evaluation_id, reminder_date_ist)` prevents duplicate daily alerts.
  - Same-day routing resolution retries (`BLOCKED_UNROUTABLE`) reuse the single daily `sama_phd_reminder_events` row and append new attempt rows until `DISPATCHED` without fabricating recipients.
  - Strictly commits reminder rows before calling `NotificationEngine.process_event()`, then updates event/attempt outcome cleanly.
- **Future Frontend Screens (Phase 4 Spec `§2.2 Tab 4` & `OverdueRemindersPage`):** Dynamic `EMAIL_FAILED (attempt/max Attempts)` badge, scrubbed error message, optional `Retry Email Dispatch` CTA.
- **Dependencies on P2 & Policies:** Reuses `PhdRoutingAdapter.resolve_subject_routing`, `NotificationEngine`, `EmailOutbox`, **and DevOps live `EmailOutboxWorker`**. Gated by **`PBD-01`**, **`PBD-07`**, **`P1-F`**.

---

### Feature P3.5 — Directives, VIVA Scheduling/Closure (`PBD-08`) & 13-Stage Dashboard API
- **Functional Objective:** Enable formal candidate-linked Dean <-> Assistant Dean directives, finalize VIVA scheduling (selecting 1 of 3 verified active experts, optional past-date override, auto-transition to `CLOSED`), and serve live 13-stage KPI telemetry.
- **Authorities Involved:** Directives (`DEAN` issues/follows up/closes, scoped `ASSISTANT_DEAN` responds with attachment, `MANAGER`/`VC` read-only); VIVA (`MANAGER` or `DEAN` per `PBD-06`; `DEAN` approves `PBD-08` Option C override).
- **Workflow & State Transitions:**
  - Directives: `OPEN` -> `RESPONDED` <-> `UNDER_REVIEW` -> `CLOSED` (pre-closure creation only; `CLOSED` continuation governed by `P1-B`).
  - VIVA Initial (`READY_FOR_VIVA -> CLOSED`): `FOR UPDATE` verifies `3/3` active `RECEIVED` reports + `selected_expert_assignment_id` in active 3 + `viva_date` satisfies `PBD-08` (+ optional single-consumption override `APPROVED -> CONSUMED` cleanly rolled back if scheduling fails); sets `reschedule_sequence=1`, `all_three_reports_verified=True`, `workflow_stage="CLOSED"`.
  - VIVA Reschedule (`PATCH /viva-schedule`, if `PBD-03`=B): appends `reschedule_sequence + 1`, marks prior `is_current=False`, keeps `CLOSED`.
- **Backend Services & APIs:**
  - New `directive_service.py`, `viva_service.py` (or inside `step2_service.py`), `dashboard_service.py`, `schemas/directive.py`, `schemas/viva.py`, `schemas/dashboard.py`.
  - Endpoints:
    - `GET /directives`, `POST /candidates/{candidate_id}/directives`, `GET /directives/{directive_id}`, `POST /directives/{directive_id}/respond`, `POST /directives/{directive_id}/followup`, `POST /directives/{directive_id}/close`
    - `POST /candidates/{candidate_id}/viva-date-override-requests`, `POST /viva-date-override-requests/{request_id}/decision`, `POST /viva-date-override-requests/{request_id}/withdraw` *(iff `PBD-08` Option C)*
    - `POST /candidates/{candidate_id}/viva-schedule`, `PATCH /candidates/{candidate_id}/viva-schedule` *(if `PBD-03`=B)*
    - `GET /dashboard/summary` (returns exact 13 persisted `workflow_stage` counts + cumulative dispatched count, cluster-scoped for Assistant Dean).
- **Database Usage:** `sama_phd_directives`, `sama_phd_directive_messages`, `sama_phd_viva_schedules`, plus Table #17 (`sama_phd_viva_date_override_requests` + `override_request_id` FK/index from `P3.0` iff `PBD-08` Option C).
- **Future Frontend Screens (Phase 4 Spec `§1`, `§2.2 Tabs 5–6` & Directives):** 13-stage funnel `PhdDashboardPage`, Directives Inbox/Thread tab, VIVA Scheduling & Past-Date Override Request/Approval panel.
- **Dependencies on P2 & Policies:** Reuses `PhdRoutingAdapter`, `PhdDocumentService` (`DIRECTIVE_ATTACHMENT`), `PhdCandidate`. Gated by **`P1-B`**, **`PBD-06`**, **`PBD-03`**, **`PBD-08`**.

---

## 4. Recommended P3 Execution Sequence

1. **Gate:** Governance signs off pending decisions (Batch A–D in [P2_REMAINING_BLOCKERS_AND_SIGNOFF.md](file:///C:/Projects/VYASA/P2_REMAINING_BLOCKERS_AND_SIGNOFF.md)), and DevOps provisions isolated `TEST_DATABASE_URL` (`vyasa_test_db`).
2. **P3.0:** Author & run additive policy migration(s) (only for approved `P1-C` / `PBD-08` / `PBD-04` conditional options) + config flags on `vyasa_test_db` (`upgrade` + `downgrade` + `re-upgrade`).
3. **P3.1 + P3.2 (Step 1 + Cancellation/Subject Correction):** Build `step1_service.py` (Committee Reviews, Dean Queue/Decisions, Immutable Multi-Round VC e-Office), candidate `/cancel`, and `subject_correction_service.py` + full tests.
4. **P3.3 + P3.4 (Step 2 + `SAMIKSHA_PHD` Notifications + IST Reminder Engine):** Build `step2_service.py`, `sama_phd_catalogue.py`, `reminder_service.py` (`pg_try_advisory_lock` + same-day recovery + outbox telemetry) + concurrency/idempotency tests.
5. **P3.5 (Directives + VIVA Closure/Override + 13-Stage Dashboard API):** Build `directive_service.py`, `viva_service.py`, `dashboard_service.py` + complete P3 API & PostgreSQL test suite.
6. **Phase 4 Handoff:** Lock OpenAPI schemas for `frontend/src/modules/sama-veda/phd/` (`P4` Frontend & UAT).
