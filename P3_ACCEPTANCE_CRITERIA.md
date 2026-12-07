# P3 Acceptance Criteria
## VYASAᴺ SAMIKSHA — Ph.D. Process Management

**Date:** 2026-12-03 (IST)  
**Benchmark:** `P1R3-FC1` Design Package + `vyasa` Coding & Isolation Standards  
**Scope:** Backend Workflows (`P3.0`–`P3.5`), Notifications/Reminders, Concurrency, and Database Integrity (Frontend UI acceptance belongs to `P4`)

---

## 1. Per-Feature Functional & Security Acceptance Criteria

### AC-P3.0 — Policy Configuration & Additive Schema Migrations
1. All `14` approved policy decisions are explicitly bound cleanly (no implicit fallback defaults for unresolved policies).
2. Any conditional additive migrations (`sama_phd_subject_correction_requests` for `P1-C` Option A, `sama_phd_viva_date_override_requests` + `override_request_id` FK for `PBD-08` Option C, or conditional `uq_sama_phd_cand_reg_no_norm` swap for `PBD-04`) pass cleanly: `alembic heads` has a single head; `alembic upgrade head` -> `alembic downgrade 8b29c54e1040` -> `alembic upgrade head` executes cleanly on isolated `TEST_DATABASE_URL` (`vyasa_test_db`) with zero errors.

### AC-P3.1 — Step 1 Quality Check, Dean Approvals & Immutable Multi-Round VC e-Office
1. **Committee Review & Submit:** `MANAGER` records structured committee review (`committee_members_json` non-empty, `review_outcome` valid enum) and required documents (`P1-A` rule enforced) before `POST /step1/submit` transitions `QC_DRAFT`/`RETURNED_BY_DEAN`/(conditional `REJECTED_BY_DEAN` per `PBD-05`) -> `SUBMITTED_TO_DEAN`; respects `P1-E` `B1`/`B2`.
2. **Dean Queue & Decision:** Only active `DEAN` can decide `SUBMITTED_TO_DEAN` -> `DEAN_APPROVED` | `RETURNED_BY_DEAN` | `REJECTED_BY_DEAN`; `ASSISTANT_DEAN` and `super_admin` receive `403`. `uq_sama_phd_step1_one_pending` prevents duplicate concurrent pending rounds.
3. **`PBD-05` Enforcement:** `REJECTED_BY_DEAN` obeys approved Option A (all edits/uploads/committee/resubmit return `409 PHD_CASE_TERMINAL_REJECTED`) OR Option B (Manager revision + `v2+` doc + `cycle+1` + `round+1` preserving prior rejected round intact).
4. **Immutable Multi-Round VC e-Office:**
   - Supports both `INITIATE_ONLY` (`-> VC_EOFFICE_PENDING`) and `INITIATE_WITH_DECISION` (`-> VC_APPROVED`/`VC_RETURNED`/`VC_REJECTED`, frozen immediately on INSERT).
   - Once inserted, `eoffice_file_number`, `sent_to_vc_date`, `initiation_remarks`, and initiator snapshots are immutable (`409` on mutation attempts).
   - Once outcome is set on `VC_EOFFICE_PENDING` via `/decision`, outcome fields (`vc_status`, `vc_decision_date`, `decision_remarks`, `proof_document_id`) are frozen forever; `VC_APPROVED` without `proof_document_id` fails at both service and DB `CHECK` (`ck_sama_phd_vce_approved_proof`).
   - `VC_RETURNED` never overwrites Round `N`; starting Round `N+1` sets Round `N.is_current = False` and inserts sequential `eoffice_round_number = N+1` (`uq_sama_phd_vce_round`).
   - `PBD-02` RBAC (`VICE_CHANCELLOR` read-only vs write) matches approved sign-off.

### AC-P3.2 — Candidate Cancellation & Post-Dispatch Subject Correction
1. **`POST /cancel`:** Enforces `PBD-04` authority (`MANAGER` / `DEAN`), requires `cancellation_reason`, sets `is_cancelled=True`, `cancelled_at`, `workflow_stage="CANCELLED"`, prevents duplicate cancellation (`409`), and enforces `PBD-04` registration uniqueness (`global` vs `WHERE is_cancelled IS FALSE`).
2. **Post-Dispatch Subject Correction (`P1-C`):** Enforces `P1-C` approved option cleanly; in Option A, `uq_sama_phd_subj_corr_one_pending` allows at most one `PENDING_DEAN_APPROVAL` request per candidate; withdrawal/cancellation requires mandatory `cancellation_reason`, sets `CANCELLED`, frees the partial unique index, and allows subsequent resubmission; upon `APPROVED`, updates `PhdCandidate.subject_id` + snapshots + dynamic Assistant Dean visibility immediately.

### AC-P3.3 — Step 2 Thesis Dispatch, 3-Slot Experts, Reports & Late Archival
1. **Dispatch:** Transition `VC_APPROVED -> REPORTS_PENDING` requires active Cluster + active Assistant Dean + active `User` (`is_active=True`, `not is_deleted`) unconditionally under all `P1-E` options (`422` otherwise), records `thesis_sent_date` (`<= today_ist()`), valid `THESIS_DISPATCH_PROOF` document (`fk_sama_phd_cand_dispatch_doc`), 3 distinct manual experts (`Slots 1,2,3`), and emits `STEP2_THESIS_DISPATCHED` stage history event (no `THESIS_DISPATCHED` resting stage).
2. **Replacement Preservation:** Replacing any slot (`1..3`) pre-closure sets old `is_current=False`, `replaced_at`, `replaced_by_assignment_id`, sets old evaluation `SUPERSEDED_BY_REPLACEMENT`, inserts `assignment_sequence + 1` with `PENDING` evaluation; if stage was `READY_FOR_VIVA`, reverts `workflow_stage` -> `REPORTS_PENDING`.
3. **Report Receipt & Correction Bounds:** Rejects future dates (`> today_ist()`), `< thesis_sent_date` for initial (`seq=1`), and `< dispatch_date` for replacements (`seq>=2`). Corrections increment `report_version`, preserve `first_report_received_date` untouched, create `vN+1` vault doc, and ignore/deduplicate identical `sha256_checksum` retries. Receiving 3/3 active reports automatically transitions `REPORTS_PENDING -> READY_FOR_VIVA`.
4. **Late Report Archival (`P1-D`):** Matches approved `P1-D` Option A1 (`archive-late-report` pre/post-closed), Option A2 (pre-closed only), or Option B (`POST /candidates/{candidate_id}/documents` `category="OTHER"`, pre-closure only, zero notifications, zero 3/3 count impact).

### AC-P3.4 — Notifications (`SAMIKSHA_PHD`), Day-16+ Reminder Scheduler & Outbox Telemetry
1. `"SAMIKSHA_PHD"` registered cleanly in `NotificationPillarRegistry`; **zero direct calls to `NotificationEngine.process_event()` before `db.commit()`** (verified by code inspection & test).
2. Day-16+ IST scanner (`today_ist() - baseline_date > 15`) obeys `PBD-01` baseline rule and acquires PostgreSQL `pg_try_advisory_lock` + `FOR UPDATE SKIP LOCKED`.
3. Multi-worker concurrent invocation produces **zero duplicate reminders** (`uq_sama_phd_rem_evt_eval_date` enforces 1 row per `(evaluation_id, reminder_date_ist)`).
4. Routing inactivation mid-Step 2 creates `BLOCKED_UNROUTABLE` event + `BLOCKED_*` attempt without fabricating recipients; once AD is re-activated/reassigned same day, same-day retry reuses the existing event row (`attempt_number + 1`) and dispatches (`DISPATCHED`).
5. Dynamic cluster transfer (`AD1 -> AD2` via Super Admin UI/service) immediately routes Day-16+ reminders, directives, and read scope to `AD2` and revokes `AD1`'s access (`403`).
6. `GET /candidates/{id}/reminders` & `GET /step2/overdue-reports` dynamically reflect `EmailOutbox.attempt_count`, `max_attempts`, and `last_error` (`P1-F` retry endpoint tested if Option A).

### AC-P3.5 — Directives, VIVA Scheduling/Closure (`PBD-08`) & Dashboard API
1. **Directives:** Only active `DEAN` can issue/follow up/close pre-closure directives (`403` for `MANAGER`/`VC`/`super_admin`); only cluster-scoped `ASSISTANT_DEAN` can respond (`403` cross-cluster); immutable ordered `sequence_no` messages; post-closure continuation vs freeze obeys approved `P1-B`.
2. **VIVA Scheduling & Closure:** Transaction (`SELECT ... FOR UPDATE` on candidate + 3 active evaluations) rejects if `< 3` active `RECEIVED` reports (`409 PHD_ALL_REPORTS_NOT_RECEIVED`), rejects if `selected_expert_assignment_id` is not in the active 3 (`is_current=True`, same candidate), enforces `PBD-06` RBAC and `PBD-08` date rules, sets `all_three_reports_verified=True`, `workflow_stage="CLOSED"`, and `closed_at`.
3. **`PBD-08` Option C (if selected):** Validates candidate match (`422`), `proposed_viva_date == viva_date` (`422`), `request_context` (`INITIAL_SCHEDULE` for `POST` vs `RESCHEDULE` for `PATCH`, `422 PHD_VIVA_OVERRIDE_CONTEXT_MISMATCH`), `status == 'APPROVED'` (`409`/`422`), consumes atomically (`APPROVED -> CONSUMED` + `consumed_at`), enforces single consumption (`uq_sama_phd_viva_one_schedule_per_override`), and leaves `override.status == 'APPROVED'` (`consumed_at=NULL`, no `CONSUMED` audit, no closure alert) whenever scheduling fails & rolls back.
4. **Dashboard Summary (`GET /dashboard/summary`):** Returns exact `13` persisted stage counts (zero `THESIS_DISPATCHED` stage key), cluster-scoped for `ASSISTANT_DEAN` and university-wide for `MANAGER`/`DEAN`/`VC`.

---

## 2. Non-Functional, PostgreSQL & Regression Acceptance Criteria (P3 Definition of Done)

- **Audit Completeness:** Every Step 1, VC e-Office, Cancellation, Subject Correction, Step 2 Dispatch/Replacement/Report/Late Archive, Reminder Retry/Permanent Failure, Directive, and VIVA action writes an immutable `CentralAuditService` record (`module="SAMA_PHD"`).
- **Live Isolated PostgreSQL Verification:** Both `P2` (`8b29c54e1040`) and `P3` additive migrations + full P3 pytest suites pass **against live `TEST_DATABASE_URL` (`vyasa_test_db`)**, exercising real PostgreSQL partial unique indexes, composite FKs, `SELECT ... FOR UPDATE`, and `pg_try_advisory_lock`.
- **Zero Regression Across Existing Platform Modules:** Existing DB-free and DB-backed tests across SAMA CMS (`test_sama_veda_models_db_free.py`, `test_sama_permissions_db_free.py`), `test_isolation_guards.py`, NIVARAN, ANUDAAN, and VC Directives pass without regression.
- **No P4 Scope Leak & Clean Diff:** Zero unauthorized edits to existing platform auth (`get_current_user`), NIVARAN routing tables, `.env`/production secrets, or `DualModeOutletLayout`.
