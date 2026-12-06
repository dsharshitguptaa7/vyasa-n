# P1R2 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Risks, Edge Cases & Open Policy Register

**Document:** `P1R2_PhD_Risks_Open_Decisions.md`  
**Revision:** `R2` (Supersedes P1 & P1R1; marks all unresolved policy items strictly `PENDING SIGN-OFF`, keeps `P1-E` neutral, adds `PBD-08` & `P1-F`, aligns VC immutability, `EmailOutbox` permanent failure, `THESIS_DISPATCHED` event semantics, VIVA/DB composite FKs, and report receipt date validation)  
**Phase:** Design-Only Specification (Zero Implementation)  
**Date:** 2026-12-03 (IST)

---

## 1. Edge Case Matrix (R2 Complete)

| # | Edge Case | R2 Architectural & Validation Behavior |
| :--- | :--- | :--- |
| **1** | **Duplicate registration number** | `uq_sama_phd_cand_reg_no_norm ON sama_phd_candidates (lower(trim(registration_number)))` (`WHERE is_cancelled = FALSE` if `PBD-04` allows reuse) -> `409 PHD_REG_NO_DUPLICATE`. |
| **2** | **Inactive subject** | New candidates & subject corrections require `Subject.is_active == True` (`422`). Mid-pipeline deactivation keeps dossier readable (`RESTRICT`) and routes via `Subject -> SubjectCluster`. |
| **3** | **Unassigned Assistant Dean (at create / mid-lifecycle)** | At create: governed by **`P1-E`** (`PENDING SIGN-OFF`). Mid-lifecycle: candidate stays readable for Manager/Dean/VC; dossier displays warning; new directives blocked (`422`); reminder scanner writes `BLOCKED_UNROUTABLE` attempt (`NULL` recipient FKs) + notifies `DEAN`/`MANAGER`, allowing same-day retry when resolved. |
| **4** | **Inactive Assistant Dean (`User.is_active = False`)** | Same routing safeguard (`PhdRoutingAdapter` verifies `User.is_active == True and not User.is_deleted`). Prevents silent `NotificationEngine` drops without fabricating recipients. |
| **5** | **Assistant Dean transfer (`/admin/atharva/*`)** | Dynamic cluster lookup shifts live candidate visibility, reminders, directives, and document downloads immediately to incoming Assistant Dean while retaining historical snapshots. |
| **6** | **Multiple active Deans** | Any active `DEAN` can decide Step 1 / subject corrections / directives; row locks prevent double decisions (`409`); notifications reach all active Deans. |
| **7** | **Dean returns (`RETURNED_BY_DEAN`) / rejects (`REJECTED_BY_DEAN`)** | Under **`PBD-05`** Option A (terminal), `REJECTED_BY_DEAN` locks `PATCH /candidates`, doc uploads, committee edits, and Step 1 submit (`409 PHD_CASE_TERMINAL_REJECTED`). Under Option B, resubmission round `N+1` is allowed. |
| **8** | **VC e-Office pending / returned / rejected (`VC_EOFFICE_PENDING`, `VC_RETURNED`, `VC_REJECTED`)** | `VC_RETURNED` is strictly distinct from `RETURNED_BY_DEAN`. Each round's submission fields are immutable on insert; outcome finalizes once and locks the entire row forever; returning creates a new `eoffice_round_number` on re-submission without overwriting previous rounds. |
| **9** | **Post-dispatch subject correction** | Direct `PATCH /candidates` blocks `subject_id` in `REPORTS_PENDING`/`READY_FOR_VIVA` (`409`). Handled only via two-step **`P1-C`** (`sama_phd_subject_correction_requests`); original snapshots remain preserved forever; approved correction shifts live jurisdiction immediately. |
| **10** | **Expert replaced (`Slots 1..3`)** | Prior assignment marked `is_current=False` + evaluation `SUPERSEDED_BY_REPLACEMENT`; new sequence inserted (`is_current=True`); `READY_FOR_VIVA` reverts to `REPORTS_PENDING`. |
| **11** | **Replaced expert late report (before or after `CLOSED`)** | Handled per **`P1-D`** (`PENDING SIGN-OFF`). Never counts toward 3/3 active reports, never changes candidate stage or VIVA schedule, visible to authorized roles, audited as `SAME_STAGE_ACTION`. |
| **12** | **Report receipt date & duplicate correction upload** | Initial experts: `>= thesis_sent_date` (and `>= dispatch_date`); Replacement experts: `>= assignment.dispatch_date`; all `<= today_ist()`. Corrections preserve `first_report_received_date`, create `vN+1` doc (`uq_sama_phd_doc_one_current_per_group`), and deduplicate identical `sha256_checksum` retries. |
| **13** | **All 3 current reports not received** | Transactional `SELECT ... FOR UPDATE` on candidate + 3 active assignments/evaluations rejects `< 3` `RECEIVED` docs (`409`). |
| **14** | **VIVA expert mismatch / cross-candidate FK spoofing** | Blocked by PostgreSQL **composite FKs** `(candidate_id, <ref>_id)` across all domain tables PLUS transactional `FOR UPDATE` check verifying `selected_expert.is_current == True`. |
| **15** | **Past VIVA date / Post-closure VIVA reschedule** | Initial/rescheduled `viva_date` governed by **`PBD-08`** (`PENDING SIGN-OFF`). Post-closure reschedule governed by **`PBD-03`** (`PENDING SIGN-OFF`, preserves prior schedule row & keeps `CLOSED`). |
| **16** | **Candidate cancellation / Directives after `CLOSED`** | Cancellation governed by **`PBD-04`**. New directives after `CLOSED` are blocked (`409`); continuing already-open directives governed by **`P1-B`**. |
| **17** | **Concurrent reminder scans** | Protected by `pg_try_advisory_lock`, `sama_phd_reminder_events` (`UNIQUE(evaluation_id, reminder_date_ist)`), and `NotificationEngine` `(user_id, event_id)` deduplication. |
| **18** | **Permanent `EmailOutbox` failure / User opt-out** | `EmailOutboxWorker` exhausts `max_attempts` -> `FAILED` + `NotificationDelivery.FAILED`; audited & visible in UI; tomorrow generates next daily event; manual same-day email retry governed by **`P1-F`**; email opt-out preference governed by **`PBD-07`**. |

---

## 2. Complete Open Policy Register (`14` Items — Strictly `PENDING SIGN-OFF`)

> All 14 decisions below are **UNRESOLVED**. No code or configuration assumes their outcome. Recommendations are labeled *Recommendation Only*.

### PBD-01: Replacement Expert Reminder Baseline Date
*(Initial 3 experts are confirmed to use `candidate.thesis_sent_date`.)*
1. **Exact Question:** When an expert in Slot 1, 2, or 3 is replaced, should the replacement expert's `> 15` calendar-day overdue timer start from (A) original `candidate.thesis_sent_date` or (B) replacement `expert_assignment.dispatch_date`?
2. **Options:** Option A (`REPLACEMENT_THESIS_SENT_DATE`) | Option B (`REPLACEMENT_EXPERT_DISPATCH_DATE`).
3. **Implications:** Option A maintains end-to-end scholar SLA pressure (may trigger immediate alerts upon replacement); Option B gives each newly dispatched expert 15 days. Both columns exist in schema.
4. **Recommendation *(Recommendation Only)*:** Option B (`REPLACEMENT_EXPERT_DISPATCH_DATE`).
5. **Status:** `PENDING SIGN-OFF`

### PBD-02: VC e-Office Write Permissions
1. **Exact Question:** Should `VICE_CHANCELLOR` be strictly read-only on VC e-Office tracking (`MANAGER` & `DEAN` write), or also permitted to update VC e-Office status/proof?
2. **Options:** Option A (`VC` Read-Only; `MANAGER` + `DEAN` write) | Option B (`MANAGER` + `DEAN` + `VICE_CHANCELLOR` write).
3. **Implications:** Changes RBAC dependency on `POST /vc-eoffice/rounds*` and edit button visibility on `VcEofficeOverviewPage`.
4. **Recommendation *(Recommendation Only)*:** Option A (`VC` read-only oversight).
5. **Status:** `PENDING SIGN-OFF`

### PBD-03: VIVA Rescheduling After Closure
1. **Exact Question:** After VIVA is scheduled and the case becomes `CLOSED`, is VIVA date rescheduling prohibited or allowed via an audited revision flow that keeps `workflow_stage == 'CLOSED'`?
2. **Options:** Option A (Strictly prohibited once `CLOSED`) | Option B (Allowed via `PATCH /viva-schedule` preserving old schedule `is_current=False`, mandatory reason, keeping `CLOSED`).
3. **Implications:** Determines whether `PATCH /viva-schedule` and revision UI are exposed on `CLOSED` dossiers.
4. **Recommendation *(Recommendation Only)*:** Option B (audited date-only reschedule keeping `CLOSED` and selected expert locked).
5. **Status:** `PENDING SIGN-OFF`

### PBD-04: Candidate Cancellation Approval & Registration Number Reservation
1. **Exact Question:** After Step 1 receives `DEAN_APPROVED`, may `MANAGER` cancel unilaterally or is `DEAN` approval required; and does a cancelled `registration_number` stay permanently reserved or become reusable?
2. **Options:** Authority (`MANAGER` always vs `DEAN` post-Dean) & Uniqueness (Global vs `WHERE is_cancelled = FALSE`).
3. **Implications:** Prevents unapproved cancellation of Dean/VC-sanctioned cases and avoids historical registration number collisions.
4. **Recommendation *(Recommendation Only)*:** Require `DEAN` approval post-Dean, and keep `registration_number` globally reserved.
5. **Status:** `PENDING SIGN-OFF`

### PBD-05: Dean Rejection (`REJECTED_BY_DEAN`) Terminality & Editing
1. **Exact Question:** Is `REJECTED_BY_DEAN` terminal (all metadata/document/committee edits & resubmissions blocked; only read/cancel allowed) or can `MANAGER` revise and resubmit?
2. **Options:** Option A (Terminal — edit/resubmit APIs return `409`) | Option B (Allows Manager revision & new Step 1 round).
3. **Implications:** Option A preserves clean distinction from `RETURNED_BY_DEAN`; Option B avoids re-onboarding if appealed.
4. **Recommendation *(Recommendation Only)*:** Option A (terminal `REJECTED_BY_DEAN`).
5. **Status:** `PENDING SIGN-OFF`

### PBD-06: VIVA Scheduling Authorization
1. **Exact Question:** Should `POST /candidates/{id}/viva-schedule` be restricted to `MANAGER` only, or allowed for both `MANAGER` and `DEAN`?
2. **Options:** Option A (`MANAGER` only) | Option B (`MANAGER` + `DEAN`).
3. **Implications:** Sets FastAPI dependency on VIVA scheduling endpoint and Queue CTA visibility.
4. **Recommendation *(Recommendation Only)*:** Option A (`MANAGER` only).
5. **Status:** `PENDING SIGN-OFF`

### PBD-07: Mandatory Reminder Emails vs. User Email Preferences
1. **Exact Question:** Should Day-16+ `phd.step2_expert_overdue` emails bypass `NotificationPreference.email_enabled = False`, or respect existing user preferences while surfacing opt-outs to admins?
2. **Options:** Option A (Bypass preference for statutory overdue alerts) | Option B (Respect existing preference rules + log `DISPATCHED_IN_APP_EMAIL_SKIPPED_PREF`).
3. **Implications:** Option A requires a controlled preference-bypass parameter in `NotificationEngine`; Option B preserves user consent with administrative escalation.
4. **Recommendation *(Recommendation Only)*:** Option A (with explicit institutional policy notice in UI).
5. **Status:** `PENDING SIGN-OFF`

### PBD-08: Past VIVA Date Policy *(New in R2)*
1. **Exact Question:** At VIVA scheduling (or rescheduling under `PBD-03`), are **past VIVA dates (`viva_date < today_ist()`)** prohibited, permitted unconditionally once `>= max(3 report_received_dates)`, or permitted only with override justification / Dean authorization?
2. **Options:**
   - **Option A (`PROHIBIT_PAST_VIVA_DATE`):** Reject `viva_date < today_ist()` (`422 PHD_INVALID_VIVA_DATE`); calendar enforces `min = max(today_ist(), max_report_dates)`.
   - **Option B (`ALLOW_BACKDATED_WITH_REASON`):** Allow `viva_date < today_ist()` if `viva_date >= max(3 report_dates)` and mandatory `backdate_reason` is entered (handles delayed administrative recording of an already-scheduled date).
   - **Option C (`DEAN_OVERRIDE_ONLY`):** Disallow `< today_ist()` for `MANAGER` unless `DEAN` approves/overrides.
3. **Implications:** Affects API validation in `POST/PATCH /viva-schedule`, `sama_phd_viva_schedules` optional `backdate_reason` field, and UI datepicker bounds.
4. **Recommendation *(Recommendation Only)*:** Option B (`>= max_report_dates` with mandatory `backdate_reason` if `< today_ist()`) if administrative catch-up entry happens, or Option A if strictly forward scheduling is university policy.
5. **Status:** `PENDING SIGN-OFF`

### P1-A: Committee Minutes Mandatory Separate Upload
1. **Exact Question:** Must a separate `COMMITTEE_REVIEW_MINUTES` PDF be uploaded in addition to structured `sama_phd_committee_reviews` + `QUALITY_CHECK_DOSSIER` before `POST /step1/submit`?
2. **Options:** Option A (Mandatory separate `supporting_document_id NOT NULL`) | Option B (Optional separate upload).
3. **Implications:** Stricter evidence completeness vs avoiding forced file splitting when QC dossier is consolidated.
4. **Recommendation *(Recommendation Only)*:** Option A (mandatory signed minutes upload).
5. **Status:** `PENDING SIGN-OFF`

### P1-B: Continuation of Already-Open Directives After Candidate Closure (`CLOSED`)
1. **Exact Question:** Once a candidate reaches `CLOSED`, may **already-open** Dean directives continue (Assistant Dean response + attachments, Dean follow-up + closure), or must directives be frozen/closed prior to candidate closure?
2. **Options:** Option A (Existing open directives continue & close normally post-closure; new directives blocked) | Option B (Freeze directives at closure or require all directives `CLOSED` before VIVA scheduling).
3. **Implications:** Avoids blocking VIVA closure over pending administrative explanations while maintaining closure audit discipline.
4. **Recommendation *(Recommendation Only)*:** Option A.
5. **Status:** `PENDING SIGN-OFF`

### P1-C: Post-Dispatch Subject Correction Policy
1. **Exact Question:** What workflow governs changing a candidate's `subject_id` after Step 2 Thesis Dispatch (`REPORTS_PENDING` / `READY_FOR_VIVA`)? *(Direct `PATCH /candidates` modification is permanently prohibited.)*
2. **Options:** Option A (Two-step `MANAGER` Request + `DEAN` Approval via `sama_phd_subject_correction_requests`) | Option B (`DEAN`-only direct correction endpoint) | Option C (Prohibited post-dispatch — requires cancellation & re-entry).
3. **Implications:** Option A preserves original subject/cluster snapshots while safely migrating active jurisdiction, retryable/future reminders, and open directives upon Dean sign-off.
4. **Recommendation *(Recommendation Only)*:** Option A (Two-step Request + Dean Approval).
5. **Status:** `PENDING SIGN-OFF`

### P1-D: Replaced Expert Late Report Archival (Before & After `CLOSED`)
1. **Exact Question:** When a replaced expert submits a late report (either mid-evaluation or after candidate reaches `CLOSED`), should it be archived via dedicated `POST /step2/experts/{assignment_id}/archive-late-report` (`REPLACED_EXPERT_LATE_REPORT` + `late_report_*` columns without affecting 3/3 status or closure), allowed before `CLOSED` only, or stored only in general vault `OTHER`?
2. **Options:** Option A1 (Structured archival allowed before & after `CLOSED`) | Option A2 (Structured archival before `CLOSED` only) | Option B (No superseded action — general vault `OTHER` pre-closure only).
3. **Implications:** Links late evidence directly to the replaced expert assignment for RTI/audit without distorting active 3/3 report completion or `viva_schedule`.
4. **Recommendation *(Recommendation Only)*:** Option A1 (allow archival evidence both pre- and post-`CLOSED`, strictly read-only impact on status/VIVA).
5. **Status:** `PENDING SIGN-OFF`

### P1-E: Inactive or Unassigned Assistant Dean Handling *(Kept Neutral)*
1. **Exact Question:** When a candidate's selected subject maps to a cluster whose Assistant Dean is unassigned or inactive (`NivaranAuthority.is_active == False` or `User.is_active == False`), should candidate creation be blocked immediately or permitted in `QC_DRAFT` with a warning while blocking routing-dependent operations?
2. **Options:**
   - **Option A (`BLOCK_ON_CREATE`):** Reject `POST /candidates` (`422 PHD_ROUTING_INACTIVE_OR_UNASSIGNED`). Frontend blocks form submission.
   - **Option B (`ALLOW_QC_DRAFT_BLOCK_ROUTING_OPS`):** Allow `POST /candidates` into `QC_DRAFT` with persistent warning (`cluster_id_snapshot` nullable), and block routing-dependent actions (Step 2 Thesis Dispatch & Directives — plus optionally Step 1 submission) until Super Admin resolves an active Assistant Dean.
3. **Implications:** In `NEON_DEV` (6/10 clusters had `users.is_active = False`), Option A forces upfront admin account cleanup before any onboarding; Option B unblocks early clerical entry in `QC_DRAFT` while strictly preventing silent Step 2 reminder or directive failures. *(If an Assistant Dean turns inactive mid-lifecycle after creation, both options handle it identically via warning banners, blocked directives, and `BLOCKED_UNROUTABLE` reminder attempts.)*
4. **Recommendation *(Recommendation Only)*:** Either Option A (if production authority accounts are verified active pre-launch) or Option B (for operational resilience). **No option preselected.**
5. **Status:** `PENDING SIGN-OFF`

### P1-F: Manual Retry for Permanently Failed Reminder Emails *(New in R2)*
1. **Exact Question:** When a daily Day-16+ reminder email exhausts `EmailOutbox.max_attempts` and reaches `FAILED` (`today_ist()`), should `MANAGER`/`DEAN` have a manual `"Retry Email Dispatch"` action (`EMAIL`-only `EmailOutbox` re-queue linked to the same `Notification`) or wait for the next calendar day's automated reminder?
2. **Options:** Option A (Allow audited manual `EMAIL`-only retry via `POST /reminders/events/{id}/retry-email` without duplicating `IN_APP`) | Option B (Wait for tomorrow's scheduled reminder; ops handles outbox globally).
3. **Implications:** Prevents duplicate `IN_APP` alerts while letting operators recover same-day after fixing a transient Brevo/credential issue.
4. **Recommendation *(Recommendation Only)*:** Option A.
5. **Status:** `PENDING SIGN-OFF`

---

## 3. Infrastructure Dependencies & Implementation Sequence (Post-Sign-Off Only)

- **Hard Pre-Implementation Gate:** User sign-off on all 14 items (`PBD-01`–`PBD-08`, `P1-A`–`P1-F`) + DevOps verification on `DIGITALOCEAN_PROD` (`alembic current == 8b29c54e1039`, running `run_email_worker.py`, `STORAGE_PROVIDER=spaces`, active authority accounts).
- **Sequenced Phases (Not Started):** Phase 1 (`sama_phd_*` 16 tables + composite FKs + migration + `dependencies.py` & `PhdRoutingAdapter`) -> Phase 2 (Vault, Candidate CRUD, Subject Corrections, Step 1 Dean & Immutable VC e-Office) -> Phase 3 (Step 2 Dispatch, 3 Experts, Reports, Late Archive, VIVA Closure, `SAMIKSHA_PHD` Notifications + Scanner + Outbox Monitor) -> Phase 4 (Frontend under `AuthorityScopedRoute` + Full E2E/UAT).
