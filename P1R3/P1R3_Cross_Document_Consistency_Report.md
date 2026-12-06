# P1R3 — Cross-Document Consistency & Final Technical Audit Report

**Document:** `P1R3_Cross_Document_Consistency_Report.md`  
**Revision:** `R3` (Audits all 10 files inside `c:\Projects\VYASA\P1R3\`; `P1`, `P1R1`, and `P1R2` remain untouched)  
**Scope:** Strictly Documentation & Technical Consistency Audit (Zero Code, Models, Migrations, or Config Changes)  
**Date:** 2026-12-03 (IST)

> **Audit Status Key:**
> - **`PASS`**: Technically consistent, relational targets & API/RBAC/UI mappings verified across all affected documents with zero ambiguity.
> - **`OPEN`**: Technical alternatives are completely and consistently documented, but policy selection (`PENDING SIGN-OFF`) or production access is required.
> - **`FAIL`**: Documents remain inconsistent or incomplete.

---

## 1. Focused Correction Verification (`R3-01` through `R3-10`)

| Finding ID | Original Issue | Documents Changed | Exact Correction Applied | Verification Result |
| :--- | :--- | :--- | :--- | :---: |
| **`R3-01`** | Self-referencing composite FK `(candidate_id, previous_schedule_id)` on `sama_phd_viva_schedules` lacked an explicit `UNIQUE(candidate_id, id)` target, and nullable composite FK `MATCH SIMPLE` semantics needed verification across tables. | `Database`, `System_Arch` | Explicitly added `uq_sama_phd_viva_cand_id UNIQUE (candidate_id, id)` on `sama_phd_viva_schedules` (plus `uq_sama_phd_viva_ovr_cand_id` on `sama_phd_viva_date_override_requests`), audited all 19 composite FKs against exact referenced unique constraints (`cand_id`, matching column order & `UUID` type), paired nullable composite FKs with explicit `CHECK` rules, and separated DB constraints from `SELECT ... FOR UPDATE` service checks. | **`PASS`** |
| **`R3-02`** | Contradictions on VC e-Office round mutability (`remarks` passed on create yet treated as outcome column, `is_current` pointer vs historical evidence, single-step vs two-step creation across FR/DB/API/Workflow/UI). | `Functional_Req`, `System_Arch`, `Database`, `Workflow`, `RBAC`, `API`, `Frontend`, `Notifications` | Split into 6 distinct concepts (`Round Identity`, `Submission Details`, **`initiation_remarks`** [immutable on INSERT], **`decision_remarks` + VC Outcome** [write-once], **`is_current`** pointer, and append-only audit events). Documented two explicit modes across all 5 docs (`INITIATE_ONLY` -> `/decision`, and `INITIATE_WITH_DECISION` inserted atomically in final state & frozen from birth). | **`PASS`** |
| **`R3-03`** | `PBD-08` Option C (`Dean override only` for past VIVA dates) lacked complete request/approval workflow, schema, APIs, RBAC, UI, audit & rescheduling behavior. | `Functional_Req`, `System_Arch`, `Database`, `Workflow`, `RBAC`, `API`, `Frontend`, `Notifications`, `Risks_Open` | Designed conditional Table 17 (`sama_phd_viva_date_override_requests` for `INITIAL_SCHEDULE` and `RESCHEDULE`), Manager request + withdraw, Dean Approve/Reject pre-scheduling requirement, `APPROVED -> CONSUMED` consumption at `POST/PATCH /viva-schedule`, rejection lock, audit events, and 3-option UI datepicker specs. Kept `PBD-08` Options A/B/C open (`PENDING SIGN-OFF`). | **`OPEN`** *(Technical workflow verified across all docs; `PBD-08` awaiting user sign-off)* |
| **`R3-04`** | `P1-E` Option B left Step 1 submission behavior ambiguous (`"optional check"` without full consequences). | `Functional_Req`, `System_Arch`, `Workflow`, `RBAC`, `API`, `Frontend`, `Risks_Open` | Explicitly documented Option A (`Block on Create`) vs Option B (`Allow QC_DRAFT` with **Sub-Option B1** `[Allow Step 1 Submit/Dean/VC with warning; block Step 2 & Directives]` vs **Sub-Option B2** `[Block Step 1 Submit too until active AD exists]`), covering Dean notifications, AD jurisdiction, reminders, visibility, and mid-lifecycle deactivation. | **`OPEN`** *(Options & implications complete; `P1-E` awaiting user sign-off)* |
| **`R3-05`** | `P1-D` Option B (`General OTHER vault pre-closure only`) was under-specified on uploader role, expert linkage, mandatory explanation, historical UI visibility, audit, notifications, and closure block. | `Functional_Req`, `Workflow`, `RBAC`, `API`, `Frontend`, `Notifications`, `Risks_Open` | Fully documented Option B alongside A1 & A2: `MANAGER` uploads via `POST /documents` (`category="OTHER"`) pre-closure only (`409` on `CLOSED`/`CANCELLED`), no FK link to superseded expert, hidden from replaced-expert table (Vault only), descriptive title/reason, standard `PHD_DOCUMENT_UPLOADED` audit, zero notifications, zero count/VIVA impact. | **`OPEN`** *(All 3 options completely specified; `P1-D` awaiting user sign-off)* |
| **`R3-06`** | `CANCELLED` status existed on `sama_phd_subject_correction_requests` without an API contract or cancellation rules. | `Functional_Req`, `Database`, `Workflow`, `RBAC`, `API`, `Frontend`, `Notifications`, `Risks_Open` | Added `POST /subject-correction-requests/{id}/cancel` (`PENDING_DEAN_APPROVAL -> CANCELLED` only, mandatory `cancellation_reason`, explicit `cancelled_*` columns), permanent dossier visibility, immediate partial-index unlock for re-submission, `PHD_SUBJECT_CORRECTION_CANCELLED` audit, and pending actor policy (`MANAGER` withdraw / `DEAN` cancel) inside `P1-C`. | **`OPEN`** *(Cancellation contract complete; `P1-C` awaiting user sign-off)* |
| **`R3-07`** | Candidate metadata editing permissions in `REPORTS_PENDING` vs other stages lacked field-level clarity across API, RBAC, workflow & UI. | `Functional_Req`, `RBAC`, `API`, `Frontend` | Created authoritative **6-Field-Group × 13-Stage Matrix** (`P1R3_PhD_RBAC_Matrix.md` §3): separated `G1` immutable identity, `G2` `registration_number`, `G3` academic identity, `G4` thesis/co-sup, `G5` contact (`email`/`phone` editable in `REPORTS_PENDING`/`READY_FOR_VIVA` with reason), and `G6` `subject_id` (`P1-C` post-dispatch). Aligned `PBD-05` Option A lock on `REJECTED_BY_DEAN`. | **`PASS`** *(Matrix synchronized; `PBD-05` choice tracked in Policy Register)* |
| **`R3-08`** | `BLOCKED_UNROUTABLE` same-day recovery needed exact step-by-step deduplication, dual same-day transfer handling, and recipient audit preservation. | `Functional_Req`, `System_Arch`, `Notifications`, `Risks_Open` | Documented exact recovery lifecycle: reuses existing `sama_phd_reminder_events` row (`FOR UPDATE SKIP LOCKED`, never creating a 2nd daily event), appends Attempt #2 with active AD, preserves `DISPATCHED` unchanged if routed & sent earlier same day (new AD takes over `today_ist() + 1`), respects `PBD-07`, and keeps all historical blocked/dispatched attempts in `sama_phd_reminder_attempts`. | **`PASS`** |
| **`R3-09`** | Required explicit `UNIQUE(candidate_id, eoffice_round_number)` verification plus concurrent round numbering and historical immutability checks. | `Functional_Req`, `Database`, `Workflow`, `API` | Verified explicit **`uq_sama_phd_vce_round UNIQUE (candidate_id, eoffice_round_number)`** and `uq_sama_phd_vce_one_current` (`WHERE is_current = TRUE`), `SELECT ... FOR UPDATE` round-number calculation (`COALESCE(MAX,0)+1`), and immutable finalized rounds. | **`PASS`** |
| **`R3-10`** | Frontend showed hardcoded `EMAIL_FAILED (3/3 Attempts)`, failing to represent permanent provider errors occurring before `max_attempts`. | `Functional_Req`, `API`, `Frontend`, `Notifications`, `Risks_Open` | Replaced fixed `3/3` across all docs with dynamic **`EMAIL_FAILED ({attempt_count}/{max_attempts} Attempts)`** driven by live `email_outbox.attempt_count` & `email_outbox.max_attempts`, covering immediate permanent errors (`1/max`), retry exhaustion, scrubbed errors, next-day scheduling, and `P1-F` manual retry. | **`PASS`** *(Dynamic telemetry & UI verified; `P1-F` manual retry choice `OPEN`)* |

---

## 2. Section 4 Additional Technical Verification Checklist (`12/12` Verified)

| # | Verification Requirement | Result | Evidence |
| :--- | :--- | :---: | :--- |
| **1** | Every composite FK has a valid referenced unique constraint | **`PASS`** | All 19 composite FKs mapped 1:1 to `uq_*_cand_id UNIQUE (candidate_id, id)` in `P1R3_PhD_Database_Design.md` §1. |
| **2** | Every unique index has correct column order & predicate | **`PASS`** | `uq_sama_phd_vce_round (candidate_id, eoffice_round_number)`, `uq_sama_phd_rem_evt_eval_date (evaluation_id, reminder_date_ist)`, functional `(lower(trim(registration_number)))`. |
| **3** | Every partial unique index consistent across documents | **`PASS`** | `WHERE is_current = TRUE` (Docs, VC e-Office, Experts/slot, VIVA), `WHERE decision = 'PENDING'` (Step 1), `WHERE status = 'PENDING_DEAN_APPROVAL'` (`P1-C`, `PBD-08`). |
| **4** | Every API endpoint has a corresponding RBAC rule | **`PASS`** | Reconciled 1:1 across `P1R3_PhD_RBAC_Matrix.md` §2–3 & `P1R3_PhD_API_Contracts.md`. |
| **5** | Every frontend action has a corresponding API contract | **`PASS`** | `Initiate Sent to VC`, `Record Completed VC Decision`, `Finalize Active VC Outcome`, `Withdraw Subject Request`, `Request Dean Override`, `Retry Email Dispatch`, `Archive Late Report` all match API endpoints. |
| **6** | Every workflow transition has actor & validation rule | **`PASS`** | Verified across all `13` canonical persisted stages (`THESIS_DISPATCHED` strictly milestone event only). |
| **7** | Every pending policy decision remains `PENDING SIGN-OFF` | **`PASS`** | All 14 items (`PBD-01`–`PBD-08`, `P1-A`–`P1-F`) carry status `PENDING SIGN-OFF`. |
| **8** | No frontend screen implies an unapproved policy | **`PASS`** | Option A/B/C branches explicitly documented for `P1-E`, `P1-D`, `P1-C`, `PBD-05`, `PBD-08`, `P1-F`. |
| **9** | No database constraint silently enforces an unresolved policy | **`PASS`** | Nullable `cluster_id_snapshot` (`P1-E`), nullable `supporting_document_id` (`P1-A`), nullable `late_report_*` (`P1-D`), conditional `PBD-08` Table 17 / `backdate_reason`. |
| **10** | No historical evidence or finalized decision can be overwritten | **`PASS`** | `ON DELETE RESTRICT`, immutable VC submission/outcome, immutable Step 1 rounds, replaced experts, versioned documents, `first_report_received_date`. |
| **11** | Reminder events and attempts remain idempotent | **`PASS`** | PostgreSQL advisory lock + `(evaluation_id, reminder_date_ist)` + `NotificationEngine` `(user_id, event_id)` + single-event recovery rule. |
| **12** | Every status & enum identical across all 10 documents | **`PASS`** | Exact 13 persisted `workflow_stage` enums, `step1_status`, `step2_status`, `NotificationPriority` (`LOW`/`MEDIUM`/`HIGH`/`CRITICAL`), and outbox statuses match. |

---

## 3. Open Policy Register (`14` Items — `PENDING SIGN-OFF`) & Production Blockers

- **14 Unresolved Decisions (`OPEN` / `PENDING SIGN-OFF`):** `PBD-01`, `PBD-02`, `PBD-03`, `PBD-04`, `PBD-05`, `PBD-06`, `PBD-07`, `PBD-08` *(new in R2/R3)*, `P1-A`, `P1-B`, `P1-C`, `P1-D`, `P1-E`, `P1-F` *(new in R2/R3)* — all detailed neutrally with non-binding recommendations in [P1R3_PhD_Risks_Open_Decisions.md](file:///c:/Projects/VYASA/P1R3/P1R3_PhD_Risks_Open_Decisions.md).
- **Production Infrastructure Gate (`OPEN` / `BLOCKED` in P0):** Live `DIGITALOCEAN_PROD` Alembic head (`8b29c54e1039`), active `EmailOutboxWorker` (`run_email_worker.py` — `NEON_DEV` had 45 `PENDING` rows), `STORAGE_PROVIDER=spaces` (`ACL="private"`), `BREVO_API_KEY`, and active `User` accounts for all 10 Assistant Deans must be verified by DevOps separately prior to staging/production rollout.

---

## 4. Final Audit Verdict

- **`FAIL` Findings Remaining:** **`0 FAIL`**
- **Technically Verified (`PASS`):** `R3-01`, `R3-02`, `R3-07`, `R3-08`, `R3-09`, `R3-10`, plus all `12/12` Section 4 cross-document consistency checks.
- **Open Policy / Environment Items (`OPEN`):** `R3-03` (`PBD-08`), `R3-04` (`P1-E`), `R3-05` (`P1-D`), `R3-06` (`P1-C`), remaining policy register (`PBD-01`–`07`, `P1-A`, `P1-B`, `P1-F`), and production infrastructure verification.
- **Package Readiness Statement:** The **`P1R3` documentation package is technically consistent (`0 FAIL`) and ready for final business-policy sign-off**. Implementation MUST remain paused until your explicit policy decisions and go-ahead.
