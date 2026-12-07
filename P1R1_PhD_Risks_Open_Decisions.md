# P1R1 — VYASAᴺ SAMIKSHA Ph.D. Process Management: Edge Cases, Risks & Open Decisions

**Document:** `P1R1_PhD_Risks_Open_Decisions.md`  
**Revision:** `R1` (Updated edge-case resolutions A–N + all 12 formal Pending Policy Decisions `PBD-01`–`PBD-07` & `P1-A`–`P1-E` with `PENDING_USER_SIGN_OFF` status)  
**Phase:** P1 — Design-Only Specification (Zero Implementation)  
**Date:** 2026-12-03 (IST)

---

## 1. Edge Case Matrix (18 Verified Scenarios — R1 Reconciled)

| # | Edge Case | R1 Resolution & Technical Enforcement | Affected Artifacts |
| :--- | :--- | :--- | :--- |
| **1** | **Duplicate registration number** | Functional unique index `uq_sama_phd_cand_reg_no_norm` (`lower(trim(registration_number))`) + pre-check returning `409 PHD_REG_NO_DUPLICATE` with existing `case_code` reference. *(Cancelled reuse governed by **`PBD-04`**.)* | `sama_phd_candidates`, `POST/PATCH /candidates` |
| **2** | **Inactive subject** | `POST /candidates` & subject corrections require `Subject.is_active == True` (`422`). If deactivated mid-pipeline after registration, `ON DELETE RESTRICT` preserves dossier & cluster routing continues with warning. | `PhdRoutingAdapter`, `CandidateDetailPage` |
| **3** | **Unassigned Assistant Dean** | Onboarding behavior governed by **`P1-E`**; `POST /directives` blocks (`422`); reminder scanner writes nullable-recipient `sama_phd_reminder_attempts` (`BLOCKED_UNASSIGNED_CLUSTER`) + alerts `DEAN` & `MANAGER`, keeping `sama_phd_reminder_events` retryable once mapped. | `PhdRoutingAdapter`, `reminder_service`, `directive_service` |
| **4** | **Inactive Assistant Dean account (`User.is_active = False`)** | Directly mitigates P0 finding (6/10 clusters in `NEON_DEV` had `users.is_active = False`). `PhdRoutingAdapter` joins `User` & requires `is_active == True and not is_deleted`. Onboarding handling per **`P1-E`**; reminder scanner logs `BLOCKED_INACTIVE_USER`, alerts `DEAN`/`MANAGER`, and retries cleanly same day once user is activated. | `PhdRoutingAdapter`, `reminder_service` |
| **5** | **Assistant Dean transfer** | Dynamic join `Candidate.subject_id -> Subject.subject_cluster_id -> SubjectCluster.assistant_dean_id` shifts live dossier, overdue queue, open directives, and reminders to incoming Assistant Dean; prior actions/messages retain historical officer snapshots. | `dependencies.py`, `directive_service`, `reminder_service` |
| **6** | **Multiple active Deans** | Directly mitigates P0 finding (4 active Deans in `NEON_DEV`). Any active `DEAN` can decide Step 1 (`SELECT ... FOR UPDATE` + partial index prevents double decision -> `409`) and issue/close directives; notifications target **all** active Deans deterministically. | `dependencies.py`, `step1_service`, `NotificationEngine` |
| **7** | **Dean returns a case (`RETURNED_BY_DEAN`)** | Distinct from `VC_RETURNED`. Unlocks Manager edits, document versioning (`v2+`), and new `sama_phd_committee_reviews` cycle; preserves prior `sama_phd_step1_approvals` round untouched. | `step1_service`, `CandidateDetailPage` |
| **8** | **VC approval pending / returned (`VC_EOFFICE_PENDING`, `VC_RETURNED`, `VC_REJECTED`)** | Multi-round `sama_phd_vc_eoffice_records` (`eoffice_round_number`, `is_current=True` partial index) preserves every e-Office cycle. `VC_RETURNED` transitions to distinct stage **`VC_RETURNED`** (never `RETURNED_BY_DEAN`). Step 2 stays blocked (`409`) until `VC_APPROVED` with `VC_EOFFICE_PROOF`. | `step1_service`, `step2_service`, `VcEofficeOverviewPage` |
| **9** | **Expert replaced** | Marks old assignment `is_current=False` (`replaced_at`, `replacement_reason`, `replaced_by_assignment_id`) & prior evaluation `SUPERSEDED_BY_REPLACEMENT`; inserts `assignment_sequence + 1` (`is_current=True`) + new `PENDING` evaluation; reverts `READY_FOR_VIVA` -> `REPORTS_PENDING`. Partial unique index enforces `<= 1` active expert per slot. | `sama_phd_expert_assignments`, `sama_phd_expert_evaluations` |
| **10** | **Expert report received after replacement** | Governed by **`P1-D`**. When archived via `POST /step2/experts/{assignment_id}/archive-late-report`, stored in `late_report_*` columns + `REPLACED_EXPERT_LATE_REPORT` doc while keeping `report_status == 'SUPERSEDED_BY_REPLACEMENT'` — **never** counts toward 3/3 active reports and **never** alters stage. | `step2_service`, `sama_phd_expert_evaluations` |
| **11** | **Duplicate report upload / Report correction** | Protected by `uq_sama_phd_doc_one_current_per_group` (`is_current = TRUE`) + `Idempotency-Key` / `(expected_report_version, sha256_checksum)`. Exact retry returns idempotent `200 OK`; real correction requires `correction_reason`, creates `vN+1` doc without overwriting `v1`, and audits prior remarks/date. | `document_service`, `step2_service` |
| **12** | **All three reports not received** | `POST /viva-schedule` locks candidate + 3 active evaluations `FOR UPDATE` and rejects `< 3` `RECEIVED` docs with `409 PHD_ALL_REPORTS_NOT_RECEIVED`. | `step2_service`, `VivaScheduleModal` |
| **13** | **VIVA expert not among candidate's 3 current experts** | Enforced by **both** DB composite FK `(candidate_id, selected_expert_assignment_id) -> sama_phd_expert_assignments(candidate_id, id)` AND `FOR UPDATE` check `selected_expert.is_current == True`. | `sama_phd_viva_schedules`, `step2_service` |
| **14** | **VIVA past date / VIVA date changed** | Initial scheduling strictly forbids past dates (`viva_date < today_ist()` -> `422 PHD_INVALID_VIVA_DATE`) and requires `viva_date >= max(3 report dates)`. Post-closure rescheduling governed by **`PBD-03`** (`PATCH /viva-schedule` appends `reschedule_sequence + 1`, preserves old schedule, requires `change_reason`, keeps candidate **`CLOSED`**). | `sama_phd_viva_schedules`, `step2_service` |
| **15** | **Candidate record cancellation** | `POST /candidates/{id}/cancel` transitions pre-closure case to `CANCELLED`, stops reminders, retains full history; post-Dean approval gate & registration number reuse governed by **`PBD-04`**. | `candidate_service`, `sama_phd_candidates` |
| **16** | **Document access after authority transfer** | `GET /documents/{doc_id}/download` runs live `assert_candidate_scope`; outgoing Assistant Dean gets `403`, incoming Assistant Dean immediately accesses all candidate vault files (`FileResponse`). | `document_service`, `dependencies.py` |
| **17** | **Concurrent reminder execution** | `pg_try_advisory_lock` + `UNIQUE(evaluation_id, reminder_date_ist)` in `sama_phd_reminder_events` + `NotificationEngine` `(user_id, event_id)` deduplication prevents double sends while `sama_phd_reminder_attempts` allows safe same-day retry after transient failure or unblocking. | `reminder_service`, `sama_phd_reminder_events` |
| **18** | **Email delivery failure / opt-out** | `IN_APP` & `EMAIL` track independently (`NotificationDelivery`). Brevo errors retry in `EmailOutboxWorker` with backoff; `EmailDeliveryAdapter` opt-out skip handling governed by **`PBD-07`**. | `EmailOutbox`, `EmailOutboxWorker`, `sama_phd_reminder_attempts` |

---

## 2. Pending Policy Decisions (`PENDING_USER_SIGN_OFF`)

> **Important Notice:** All 12 items below remain **UNRESOLVED** pending explicit user/university governance sign-off. Recommendations are clearly labeled as *Recommendation Only* and MUST NOT be treated as approved policy or hardcoded without sign-off.

### PBD-01: Replacement Expert Reminder Baseline Date
1. **Exact Question:** *(Confirmed initial rule: the initial 3 experts always count pending days from the candidate's `thesis_sent_date`.)* When an expert in Slot 1, 2, or 3 is **replaced**, should the replacement expert's `> 15` calendar-day overdue timer be calculated from (A) the candidate's original `thesis_sent_date`, or (B) the replacement expert's individual `dispatch_date`?
2. **Options:**
   - **Option A (`REPLACEMENT_THESIS_SENT_DATE`):** Keep counting from `candidate.thesis_sent_date`.
   - **Option B (`REPLACEMENT_EXPERT_DISPATCH_DATE`):** Reset the 15-calendar-day window to the replacement expert's `dispatch_date`.
3. **Operational & Technical Implications:** Option A preserves end-to-end SLA urgency per scholar, but will immediately fire Day-16+ daily reminders to the Assistant Dean on Day 1 of appointing a replacement if the thesis was originally dispatched > 15 days earlier. Option B gives the replacement evaluator a full 15-day review window before escalation. Technically, both date columns (`sama_phd_candidates.thesis_sent_date` and `sama_phd_expert_assignments.dispatch_date`) and `sama_phd_reminder_events.baseline_policy_used` exist in the schema.
4. **Recommendation *(Recommendation Only)*:** Option B (`REPLACEMENT_EXPERT_DISPATCH_DATE`) to prevent immediate alert fatigue on newly appointed replacements, optionally paired with total-turnaround visibility on the dashboard.
5. **Status:** `PENDING_USER_SIGN_OFF`

### PBD-02: VC e-Office Tracking Write Permission
1. **Exact Question:** Should the `VICE_CHANCELLOR` role only have **read-only** visibility over VC e-Office tracking (`MANAGER` and `DEAN` enter e-Office status/proof), or should `VICE_CHANCELLOR` also be permitted to record/update VC e-Office status directly?
2. **Options:**
   - **Option A:** `VC` read-only; `MANAGER` & `DEAN` write (`PUT / POST /step1/vc-eoffice`).
   - **Option B:** `MANAGER`, `DEAN`, and `VICE_CHANCELLOR` can all record/update e-Office tracking.
3. **Operational & Technical Implications:** Because e-Office decisions occur outside VYASA and require uploading scanned/signed e-Office proof, clerical updates typically fall to `MANAGER` or Dean's office (`Option A`). Enabling `Option B` adds a write dependency check for `VICE_CHANCELLOR` and enables the edit modal on `VcEofficeOverviewPage`.
4. **Recommendation *(Recommendation Only)*:** Option A (`VC` read-only oversight; `MANAGER` & `DEAN` record e-Office status and proof).
5. **Status:** `PENDING_USER_SIGN_OFF`

### PBD-03: VIVA Rescheduling After Case Closure
1. **Exact Question:** Once VIVA is scheduled and the candidate case transitions to `CLOSED`, should subsequent changes to the scheduled VIVA date be **prohibited** (strictly immutable closure) or **allowed** via an audited reschedule workflow while keeping the case `CLOSED`?
2. **Options:**
   - **Option A:** Strictly immutable once `CLOSED` (no post-closure VIVA date edits).
   - **Option B:** Permitted via `PATCH /candidates/{id}/viva-schedule` (`MANAGER`/`DEAN`) requiring `change_reason`, preserving old schedule row (`is_current=False`), enforcing `viva_date >= today_ist()`, and keeping `workflow_stage == 'CLOSED'`.
3. **Operational & Technical Implications:** Option A matches strict closure semantics ("scope ends at VIVA scheduling") with zero post-closure mutations. Option B accommodates real-world university postponements (panel unavailability/holidays) without reopening Step 2 or restarting overdue reminders. `sama_phd_viva_schedules` supports both via `reschedule_sequence`.
4. **Recommendation *(Recommendation Only)*:** Option B (date/venue reschedule with mandatory reason & full history, keeping `CLOSED` status and selected VIVA expert locked).
5. **Status:** `PENDING_USER_SIGN_OFF`

### PBD-04: Candidate Cancellation After Dean Approval & Registration Number Reservation
1. **Exact Question:** Who can cancel a candidate record after Step 1 receives `DEAN_APPROVED` (`MANAGER` alone vs `DEAN` approval required), and should a `CANCELLED` candidate's `registration_number` remain permanently reserved or become reusable?
2. **Options:**
   - **Option A1/B1 (Authority):** `MANAGER` can cancel anytime pre-closure vs `MANAGER` pre-Dean only and `DEAN` (or dual confirmation) post-Dean approval.
   - **Option A2/B2 (Registration Number):** Functional unique index blocks reuse globally vs conditional `WHERE is_cancelled = FALSE` permits re-entry after cancellation.
3. **Operational & Technical Implications:** Requiring `DEAN` concurrence after `DEAN_APPROVED` prevents unilateral cancellation of Dean/VC-sanctioned files. Keeping `registration_number` globally unique prevents historical audit confusion if external records cite that number (typos should use `PATCH /candidates` before dispatch instead of cancel-and-recreate).
4. **Recommendation *(Recommendation Only)*:** Require `DEAN` approval/execution to cancel after `DEAN_APPROVED`, and reserve cancelled registration numbers (`uq_sama_phd_cand_reg_no_norm` global).
5. **Status:** `PENDING_USER_SIGN_OFF`

### PBD-05: Handling After `REJECTED_BY_DEAN`
1. **Exact Question:** When a Dean **Rejects** Step 1 (`REJECTED_BY_DEAN`, as opposed to `RETURNED_BY_DEAN`), is rejection terminal (only `CANCELLED` next) or may the Manager re-initiate a fresh Step 1 submission cycle?
2. **Options:**
   - **Option A:** Terminal rejection (`REJECTED_BY_DEAN -> CANCELLED` only; Dean uses `RETURNED_BY_DEAN` for fixable dossiers).
   - **Option B:** Allow Manager to prepare a new Committee Review cycle and resubmit (`REJECTED_BY_DEAN -> SUBMITTED_TO_DEAN` as `round_number + 1`).
3. **Operational & Technical Implications:** Option A enforces semantic clarity between *Return for Correction* and *Reject*. Option B avoids re-entering candidate master details if a rejected Pre-PhD quality check is appealed and re-presented later under the same registration number.
4. **Recommendation *(Recommendation Only)*:** Option A (terminal `REJECTED_BY_DEAN`; use `RETURNED_BY_DEAN` whenever revision/resubmission is expected).
5. **Status:** `PENDING_USER_SIGN_OFF`

### PBD-06: VIVA Scheduling Operational Authority
1. **Exact Question:** Should VIVA expert selection and VIVA date scheduling (`POST /viva-schedule`) be restricted exclusively to `MANAGER`, or permitted for both `MANAGER` and `DEAN`?
2. **Options:**
   - **Option A:** `MANAGER` only.
   - **Option B:** Both `MANAGER` and `DEAN` authorized.
3. **Operational & Technical Implications:** Step 2 execution (dispatch, expert entry, report recording) is owned by `MANAGER`; allowing `DEAN` too is a single dependency choice (`require_phd_manager` vs `require_phd_manager_or_dean`) if the Dean's office occasionally schedules VIVA directly.
4. **Recommendation *(Recommendation Only)*:** Option A (`MANAGER` executes operational Step 2 scheduling; `DEAN` retains oversight visibility).
5. **Status:** `PENDING_USER_SIGN_OFF`

### PBD-07: Mandatory Institutional Reminder Emails vs. User Email Preferences
1. **Exact Question:** Should daily Day-16+ `phd.step2_expert_overdue` institutional reminder emails bypass an Assistant Dean's personal `NotificationPreference.email_enabled = False` setting, or respect user email preferences while flagging the opt-out in monitoring?
2. **Options:**
   - **Option A:** Bypass `email_enabled = False` for statutory `phd.step2_expert_overdue` reminders (`force_mandatory_email=True` flag added to `NotificationEngine` / `EmailDeliveryAdapter`).
   - **Option B:** Respect existing `NotificationEngine` preference rules (in-app always recorded; email `SKIPPED` if opted out, logged in `sama_phd_reminder_attempts` + governance dashboard alert).
3. **Operational & Technical Implications:** Code inspection confirmed `EmailDeliveryAdapter` currently skips email if `preference.email_enabled == False`. Silent opt-out could cause an Assistant Dean to miss overdue thesis escalations, whereas bypassing requires an explicit architectural extension to `NotificationEngine` and user-policy consent.
4. **Recommendation *(Recommendation Only)*:** Option A (`force_mandatory_email=True` strictly for `phd.step2_expert_overdue` institutional SLA escalations).
5. **Status:** `PENDING_USER_SIGN_OFF`

---

### P1-A: Mandatory Separate Upload for Committee Minutes
1. **Exact Question:** In Step 1, alongside the structured `sama_phd_committee_reviews` form and `QUALITY_CHECK_DOSSIER` upload, must a **separate `COMMITTEE_REVIEW_MINUTES`** document upload be mandatory before submitting to Dean, or is it optional?
2. **Options:**
   - **Option A:** Mandatory separate `COMMITTEE_REVIEW_MINUTES` document (`supporting_document_id NOT NULL` on `sama_phd_committee_reviews`) required for `POST /step1/submit`.
   - **Option B:** Optional separate upload (`supporting_document_id` nullable; structured committee review + `QUALITY_CHECK_DOSSIER` suffice, or minutes can be attached optionally).
3. **Operational & Technical Implications:** Option A prevents incomplete committee submissions but forces Managers who scan consolidated dossiers into two uploads unless they split PDFs. Option B keeps workflow faster while still storing committee minutes cleanly whenever uploaded separately.
4. **Recommendation *(Recommendation Only)*:** Option A (require signed `COMMITTEE_REVIEW_MINUTES` upload on `sama_phd_committee_reviews` so Dean always has verifiable committee evidence).
5. **Status:** `PENDING_USER_SIGN_OFF`

### P1-B: Continuation of Already-Open Directives After Candidate Closure (`CLOSED`)
1. **Exact Question:** When a candidate reaches `CLOSED` (VIVA scheduled), can **already-open** Dean–Assistant Dean directives (`status IN ('OPEN','RESPONDED','UNDER_REVIEW')`) continue to receive Assistant Dean responses, attachments, Dean follow-ups, and formal closure, or must closure lock/freeze all directives immediately? *(Note: Creating **new** directives after closure is always prohibited.)*
2. **Options:**
   - **Option A:** Allow already-open directives to continue (`respond`, `followup`, `close` + `DIRECTIVE_ATTACHMENT` upload) until Dean closes them, while blocking **new** directives and Step 2 actions.
   - **Option B:** Freeze directives at candidate `CLOSED` (or block candidate VIVA closure until all open directives are closed first!).
3. **Operational & Technical Implications:** Option A avoids blocking VIVA scheduling over an administrative explanation thread while ensuring no directive is left permanently unclosed or unanswered. Blocking VIVA scheduling until directives close (`Option B variant`) could unexpectedly stall Step 2 timelines.
4. **Recommendation *(Recommendation Only)*:** Option A (allow existing open directives to complete and close after candidate `CLOSED`; block creating new directives).
5. **Status:** `PENDING_USER_SIGN_OFF`

### P1-C: Approval Requirement for Candidate Subject Correction After Thesis Dispatch
1. **Exact Question:** Once Step 2 has started (`Thesis Sent Date` recorded -> `REPORTS_PENDING` / `READY_FOR_VIVA`), what approval is required to correct a candidate's `subject_id` (since changing `subject_id` alters the dynamically resolved Assistant Dean)?
2. **Options:**
   - **Option A:** Dual-step workflow or direct `DEAN` execution (`POST /candidates/{id}/subject-correction` requires `DEAN` authorization/approval + mandatory reason).
   - **Option B:** `MANAGER` permitted with mandatory reason (`AUDIT` + automated alert notification to Dean & both old/new Assistant Deans).
   - **Option C:** Strictly prohibited after Thesis Dispatch (`must cancel and re-onboard`).
3. **Operational & Technical Implications:** Allowing silent Manager edits post-dispatch risks misrouting statutory Day-16 reminders or directives mid-evaluation. Option A protects jurisdiction integrity without forcing destructive cancellation for a legitimate clerical typo.
4. **Recommendation *(Recommendation Only)*:** Option A (require `DEAN` authorization/approval for any candidate `subject_id` correction after Thesis Dispatch, notifying affected Assistant Deans).
5. **Status:** `PENDING_USER_SIGN_OFF`

### P1-D: Archival Handling of Replaced Expert's Late Report
1. **Exact Question:** If a previously replaced expert (`is_current == False`, evaluation `SUPERSEDED_BY_REPLACEMENT`) sends a report after replacement, should it be archived directly on the superseded evaluation row (`REPLACED_EXPERT_LATE_REPORT` + `late_report_*` columns via dedicated endpoint), or stored only as a general vault attachment (`OTHER`) while blocking superseded slot actions?
2. **Options:**
   - **Option A:** Dedicated structured archival endpoint (`POST /step2/experts/{assignment_id}/archive-late-report`) recording `late_report_received_date`, `late_report_document_id` (`REPLACED_EXPERT_LATE_REPORT`), and remarks on the superseded evaluation while keeping `report_status == 'SUPERSEDED_BY_REPLACEMENT'` and excluding it from 3/3 counts.
   - **Option B:** Block any action on superseded evaluations (`409`); attach correspondence only via general Document Vault category `OTHER`.
3. **Operational & Technical Implications:** Option A links the late document directly to the exact historical expert row that produced it for RTI/university audit queries, with zero impact on Step 2 completion logic. Option B keeps the evaluation schema simpler.
4. **Recommendation *(Recommendation Only)*:** Option A (structured archival on the superseded evaluation row, explicitly excluded from 3/3 report completion).
5. **Status:** `PENDING_USER_SIGN_OFF`

### P1-E: Onboarding Behavior When Mapped Assistant Dean Is Inactive or Unassigned
1. **Exact Question:** During candidate creation (`POST /candidates`), if the selected `nivaran_subjects` entry maps to a `SubjectCluster` with no assigned Assistant Dean, an inactive `NivaranAuthority`, or an inactive `User` (`users.is_active == False`, as seen in 6/10 clusters in `NEON_DEV`), should candidate creation be **blocked** immediately (`422`) or allowed in `QC_DRAFT` with a blocking warning before Step 2 dispatch / directives?
2. **Options:**
   - **Option A:** Hard-block `POST /candidates` (`422 PHD_ROUTING_INACTIVE_OR_UNASSIGNED`) so Manager/Super Admin fixes cluster mapping up front.
   - **Option B:** Allow `QC_DRAFT` creation (since Assistant Dean is not a Step 1 approver) with a prominent amber warning banner, and require active Assistant Dean resolution before Step 2 dispatch / directive issuance.
3. **Operational & Technical Implications:** In `NEON_DEV`, 6 of 10 clusters currently fail `User.is_active == True`. Under Option A, Managers cannot onboard candidates in those 6 clusters until Super Admin activates those accounts; under Option B, Step 1 preparation can proceed while clearly flagging the routing gap before Step 2 reminders could ever be needed.
4. **Recommendation *(Recommendation Only)*:** Option A for production readiness (`422` block ensures clean routing from Day 1) **provided** DevOps/Super Admin activates all 10 production Assistant Dean `User` accounts prior to go-live; alternatively Option B if staged onboarding during admin setup is desired.
5. **Status:** `PENDING_USER_SIGN_OFF`

---

## 3. Technical Risks & Infrastructure Dependencies

1. **Production Worker Verification (`BLOCKED` in P0):** `EmailOutboxWorker` (`run_email_worker.py`) is not launched by `Dockerfile`/`render.yaml` and `NEON_DEV` showed `45 PENDING / 0 SENT` emails. Live production worker, `STORAGE_PROVIDER=spaces`, `BREVO_API_KEY`, `alembic current == 8b29c54e1039`, and active authority `User` rows in `DIGITALOCEAN_PROD` require verification with DevOps prior to deployment.
2. **`NotificationEngine.process_event()` Auto-Commit:** Calling `process_event()` inside an uncommitted business transaction commits early; all Ph.D. services must commit domain state before calling `NotificationEngine`.
3. **Security Regressions to Avoid:** Never expose `/modules/sama-veda/phd/*` inside `DualModeOutletLayout` and never use `require_sama_veda_access` or `require_permission` on Ph.D. endpoints.

---

## 4. Recommended Implementation Sequence (Post-Sign-Off)

1. **Gate 0 (Policy & Environment Sign-Off):** User approves `PBD-01`–`PBD-07` and `P1-A`–`P1-E`; DevOps verifies `DIGITALOCEAN_PROD` Alembic head (`8b29c54e1039`), active `EmailOutboxWorker`, private Spaces config, and active Assistant Dean / Manager / Dean / VC accounts.
2. **Phase 1 (Schema & Auth):** Implement `sama_veda/phd/models/*` (15 tables), idempotent Alembic migration, `dependencies.py`, `PhdRoutingAdapter`, and RBAC/routing tests.
3. **Phase 2 (Vault, Onboarding & Step 1):** Implement `document_service`, `candidate_service`, `step1_service` (multi-round Dean + VC e-Office), and `CentralAuditService` logging.
4. **Phase 3 (Step 2, Reminders, Directives & VIVA):** Implement `step2_service` (dispatch, 3-slot replacement, idempotent report tracking, late report archive, VIVA 3/3 gate + closure), `directive_service`, `SAMIKSHA_PHD` notification pillar + Brevo templates, and `reminder_service` (`pg_try_advisory_lock` + Event/Attempt tables).
5. **Phase 4 (Frontend & UAT):** Build `frontend/src/modules/sama-veda/phd/*` under `AuthorityScopedRoute`, update `getSamikshaNavItems(auth)`, and verify all 4 personas + cluster transfer + concurrent reminder scenarios via automated & UAT testing.
