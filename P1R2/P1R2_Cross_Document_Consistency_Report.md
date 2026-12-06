# P1R2 — Cross-Document Consistency & Final Audit Report

**Document:** `P1R2_Cross_Document_Consistency_Report.md`  
**Revision:** `R2` (Fresh consistency audit over `c:\Projects\VYASA\P1R2\*`; original `P1` and `P1R1` files preserved untouched)  
**Scope:** Strictly Documentation & Architecture Audit (Zero Code, Migrations, or Config Changes)  
**Date:** 2026-12-03 (IST)

> **Status Definitions Used in This Report:**
> - `PASS`: Consistent and fully documented across all affected documents.
> - `OPEN`: Design paths documented consistently, but requires explicit user policy sign-off or production verification.
> - `FAIL`: Documents remain inconsistent or incomplete.

---

## 1. Detailed Findings, Corrections & Verification Register

### Issues A–K From P1R1 Review

| Finding ID | Original Issue | Documents Affected | Correction Made in P1R2 | Verification Result |
| :--- | :--- | :--- | :--- | :---: |
| **FND-R2-A** | `P1-E` (Inactive/Unassigned Assistant Dean) needed both options kept genuinely open (`PENDING SIGN-OFF`) plus mid-lifecycle inactivation rules across API, UI, DB & workflow. | `Functional_Req`, `System_Arch`, `Database`, `Workflow`, `API`, `Frontend`, `Notifications`, `Risks_Open` | Removed any pre-selected block in API/UI/Workflow; documented both Option A (block `POST /candidates` `422`) and Option B (allow `QC_DRAFT` + warning, block Step 2 Dispatch & Directives), nullable `cluster_id_snapshot`, and mid-lifecycle inactivation behavior (`BLOCKED_UNROUTABLE` attempts, dossier alert, blocked directives). | **`OPEN`** *(Cross-doc consistent; policy awaiting sign-off as `P1-E`)* |
| **FND-R2-B** | `P1-C` (Post-dispatch subject correction) lacked full workflow, request/approval schema, effective timing, reminder/open-directive impact, and UI screens. | `Functional_Req`, `System_Arch`, `Database`, `Workflow`, `RBAC`, `API`, `Frontend`, `Notifications`, `Risks_Open` | Added Table 16 (`sama_phd_subject_correction_requests`), Manager request + Dean approve/reject APIs, immediate post-approval transition rules (preserving original snapshots, updating retryable/future reminders & open directive scope, notifying both Assistant Deans), Dean queue tab, and strict block (`409`) on direct `PATCH /candidates` subject edits post-dispatch. | **`OPEN`** *(Two-step workflow complete; policy `P1-C` awaiting sign-off)* |
| **FND-R2-C** | Past VIVA dates were silently assumed prohibited without an explicit policy decision. | `Functional_Req`, `Workflow`, `API`, `Frontend`, `Risks_Open` | Created **`PBD-08: Past VIVA Date Policy`** documenting Options A (`Prohibit < today_ist()`), B (`Allow >= max_report_dates with backdate_reason`), and C (`Dean override only`), plus API/UI rules for each option without selecting one. | **`OPEN`** *(Policy `PBD-08` awaiting sign-off)* |
| **FND-R2-D** | Contradiction between FR ("VC rounds immutable"), API (allowing updates), and DB (`updated_at` on `sama_phd_vc_eoffice_records`). | `Functional_Req`, `System_Arch`, `Database`, `Workflow`, `RBAC`, `API`, `Frontend` | Split submission fields (`eoffice_file_number`, `sent_to_vc_date`, `initiated_by_*`, `created_at` — 100% immutable on insert) from write-once outcome fields (`vc_status`, `vc_decision_date`, `proof_document_id`, `decided_recorded_*`, `decided_recorded_at` — frozen forever after decision); removed generic `updated_at`; split API into `POST /vc-eoffice/rounds` and `POST /vc-eoffice/rounds/{id}/decision`. | **`PASS`** *(Technical & cross-doc design consistent; `PBD-02` on VC role access tracked separately)* |
| **FND-R2-E** | Ambiguity over whether `THESIS_DISPATCHED` is a persisted stage (`stage_counts`) or a milestone event into `REPORTS_PENDING`. | `Functional_Req`, `System_Arch`, `Database`, `Workflow`, `RBAC`, `API`, `Frontend` | Defined `THESIS_DISPATCHED` strictly as an append-only milestone event (`STEP2_THESIS_DISPATCHED`, `VC_APPROVED -> REPORTS_PENDING`); removed it from `workflow_stage CHECK` and `kpis.stage_counts`, yielding **13 exact persisted stages** + `thesis_dispatched_cumulative` metric everywhere. | **`PASS`** |
| **FND-R2-F** | Incomplete handling of a replaced expert's late report arriving *after* candidate closure (`CLOSED`). | `Functional_Req`, `Database`, `Workflow`, `RBAC`, `API`, `Frontend`, `Notifications`, `Risks_Open` | Specified before & after `CLOSED` behavior under `P1-D` (Options A1/A2/B): archival storage (`REPLACED_EXPERT_LATE_REPORT` + `late_report_*`), zero effect on 3/3 active counts/stage/`viva_schedule`, scoped view access, `IN_APP` informational Dean notice (`LOW`), and audit logging. | **`OPEN`** *(Archival model consistent; `P1-D` awaiting sign-off)* |
| **FND-R2-G** | Metadata editing (`PATCH /candidates`) in `REJECTED_BY_DEAN` was not blocked when `PBD-05` treats Dean rejection as terminal. | `Functional_Req`, `Workflow`, `RBAC`, `API`, `Frontend`, `Risks_Open` | Synchronized `PBD-05` Option A across all docs: `PATCH /candidates`, doc uploads, committee edits, and Step 1 submit all return `409 PHD_CASE_TERMINAL_REJECTED` and UI hides edit controls in `REJECTED_BY_DEAN` (just as in `VC_REJECTED`). Option B documented cleanly alongside it. | **`OPEN`** *(Cross-doc aligned; `PBD-05` awaiting sign-off)* |
| **FND-R2-H** | Incomplete behavior for `EmailOutbox` permanent failure (`FAILED` after max attempts exhausted). | `Functional_Req`, `API`, `Frontend`, `Notifications`, `Risks_Open` | Verified `EmailOutboxWorker` code mechanics and documented retry ownership (`EmailOutboxWorker`), terminal `FAILED` state + `NotificationDelivery.FAILED`, `CentralAuditService` alert + UI badges, automatic next-day reminder generation, duplicate prevention, zero preference bypass, and **`P1-F`** (`PENDING SIGN-OFF`) for manual same-day email retry. | **`OPEN`** *(Failure lifecycle consistent; `P1-F` manual retry & prod worker verification open)* |
| **FND-R2-I** | `all_three_reports_verified = TRUE` appeared over-relied upon without clearly separating DB constraints vs transactional service locking. | `Functional_Req`, `Database`, `Workflow`, `API`, `Risks_Open` | Clarified `all_three_reports_verified` is attestation only; documented 4 PostgreSQL DB constraints + 7-step `SELECT ... FOR UPDATE` transactional checks over candidate + 3 active assignments + 3 evaluations. | **`PASS`** *(VIVA verification invariants consistent; `PBD-06`/`PBD-08` tracked in policy register)* |
| **FND-R2-J** | Single-column FKs across candidate-owned tables did not guarantee referenced documents/reviews/experts belonged to the same candidate. | `Database`, `API`, `Risks_Open` | Added `UNIQUE (candidate_id, id)` on parent tables and PostgreSQL **composite `MATCH SIMPLE` FKs** `(candidate_id, <ref>_id)` across `candidates`, `documents`, `committee_reviews`, `step1_approvals`, `vc_eoffice_records`, `expert_assignments`, `expert_evaluations`, `reminder_events`, `directive_messages`, and `viva_schedules`, paired with service validation. | **`PASS`** |
| **FND-R2-K** | Mismatch on `report_received_date` validation baseline vs reminder calculation, late reports, and re-uploaded corrections. | `Functional_Req`, `Workflow`, `API`, `Frontend`, `Notifications`, `Risks_Open` | Aligned everywhere: initial experts validate `thesis_sent_date <= report_received_date <= today_ist()` (and `>= dispatch_date`); replacement experts validate `assignment.dispatch_date <= report_received_date <= today_ist()`; late reports validate `>= assignment.dispatch_date`; corrections preserve `first_report_received_date`; `PBD-01` reminder baseline kept explicitly open. | **`OPEN`** *(Date rules consistent; `PBD-01` replacement baseline awaiting sign-off)* |

### Cross-Document Package Checks (P1R2 Suite)

| Check ID | Dimension Verified Across All 10 P1R2 Docs | Result | Notes |
| :--- | :--- | :---: | :--- |
| **CHK-01** | Canonical 13 Persisted Stages & Stage Counts Reconciliation | **`PASS`** | All 10 docs use identical 13 `workflow_stage` names; `THESIS_DISPATCHED` stays event-only. |
| **CHK-02** | RBAC Parity (`RBAC_Matrix` ↔ `API_Contracts` ↔ `Frontend_Screen_Spec`) | **`PASS`** | No role or endpoint contradictions; `super_admin` isolated to `/admin/atharva/*`. |
| **CHK-03** | Single-Current Document Versioning (`uq_sama_phd_doc_one_current_per_group`) | **`PASS`** | Identical partial unique index & version retention across DB, API, UI, Audit. |
| **CHK-04** | Reminder Event/Attempt Split & `NotificationEngine` Post-Commit Boundary | **`PASS`** | Aligns with verified [engine.py](file:///c:/Projects/VYASA/backend/app/services/notifications/engine.py), [email_outbox.py](file:///c:/Projects/VYASA/backend/app/models/email_outbox.py), and [email_worker.py](file:///c:/Projects/VYASA/backend/app/workers/email_worker.py). |
| **CHK-05** | Production Worker / Spaces / `DIGITALOCEAN_PROD` Readiness (from P0) | **`OPEN`** | Verified `BLOCKED` in P0 (`NEON_DEV` had 45 `PENDING` outbox rows & no worker in `Dockerfile`/`render.yaml`); requires DevOps verification pre-launch. |

---

## 2. Open Policy Register Summary (`14` Items — `PENDING SIGN-OFF`)

Every policy item is documented with options, implications, non-binding recommendation, and status `PENDING SIGN-OFF` in [P1R2_PhD_Risks_Open_Decisions.md](file:///c:/Projects/VYASA/P1R2/P1R2_PhD_Risks_Open_Decisions.md):
- `PBD-01` Replacement expert reminder baseline
- `PBD-02` VC e-Office write permission
- `PBD-03` VIVA rescheduling after closure
- `PBD-04` Post-Dean cancellation & registration number reservation
- `PBD-05` `REJECTED_BY_DEAN` terminality & resubmission
- `PBD-06` VIVA scheduling authorization (`MANAGER` vs `MANAGER | DEAN`)
- `PBD-07` Email preference bypass vs honoring user opt-outs
- `PBD-08` Past VIVA date policy *(added in R2)*
- `P1-A` Mandatory separate `COMMITTEE_REVIEW_MINUTES` upload
- `P1-B` Continuation of already-open directives after `CLOSED`
- `P1-C` Post-dispatch candidate subject correction workflow
- `P1-D` Replaced expert late report archival (including post-`CLOSED`)
- `P1-E` Inactive/unassigned Assistant Dean handling at onboarding
- `P1-F` Manual email retry for permanently `FAILED` reminder outbox jobs *(added in R2)*

---

## 3. Consistency Verdict

- **Cross-Document Technical Consistency (`FAIL` count):** **`0 FAIL` findings** — all 10 `P1R2` documents are internally synchronized in terminology, enums, database constraints, API contracts, RBAC permissions, frontend UI specifications, and error handling.
- **Overall Package Status:** **`OPEN` — READY FOR BUSINESS-POLICY SIGN-OFF ONLY** (cannot be marked fully `PASS` for implementation until the **14 `PENDING SIGN-OFF` policy decisions** and **production worker/Spaces/database checks** are finalized by the user and DevOps).
