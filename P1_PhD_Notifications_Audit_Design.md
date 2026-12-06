# P1 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Notifications, Storage & Audit Design

**Document:** `P1_PhD_Notifications_Audit_Design.md`  
**Phase:** P1 — Complete Technical & Functional Design (Design-Only)  
**Target Infrastructure:** `NotificationEngine`, `NotificationPillarRegistry`, `EmailOutbox`, `EmailOutboxWorker` (`BrevoEmailProvider`), `storage_service`, `CentralAuditService`  
**Date:** 2026-12-03 (IST)

---

## 1. Notification Pillar Registration (`SAMIKSHA_PHD`)

Per [registry.py](file:///c:/Projects/VYASA/backend/app/services/notifications/registry.py#L65-L88) and [notification.py](file:///c:/Projects/VYASA/backend/app/models/notification.py#L128-L151), a new pillar **`SAMIKSHA_PHD`** (`display_name = "VYASA-N | SAMIKSHA Ph.D."`) can be registered safely inside `NotificationPillarRegistry._bootstrap_builtin_pillars()` without affecting `NIVARAN`, `VYASA_AI`, `VYASA_CORE`, or `VC_DIRECTIVES`.

### Complete Event Catalogue

| Event Type (`SAMIKSHA_PHD`) | Trigger Action | Resolved Recipients | Priority | Channels | Action Route |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `phd.step1_submitted` | Manager submits Step 1 to Dean | All active `DEAN`s (`User.is_active == True`) | `HIGH` | `IN_APP`, `EMAIL` | `/modules/sama-veda/phd/candidates/{id}` |
| `phd.step1_dean_approved` | Dean approves Step 1 | Submitting / active `MANAGER`s | `NORMAL` | `IN_APP`, `EMAIL` | `/modules/sama-veda/phd/candidates/{id}` |
| `phd.step1_dean_returned` | Dean returns Step 1 for correction | Submitting / active `MANAGER`s | `HIGH` | `IN_APP`, `EMAIL` | `/modules/sama-veda/phd/candidates/{id}` |
| `phd.step1_dean_rejected` | Dean rejects Step 1 | Submitting / active `MANAGER`s | `HIGH` | `IN_APP`, `EMAIL` | `/modules/sama-veda/phd/candidates/{id}` |
| `phd.vc_eoffice_updated` | VC e-Office recorded (`VC_APPROVED`/`RETURNED`/`REJECTED`) | Active `MANAGER`s & `DEAN`s | `NORMAL` | `IN_APP` *(Email optional on return/reject)* | `/modules/sama-veda/phd/candidates/{id}` |
| `phd.step2_expert_overdue` | Daily scan (`today_ist() - baseline_date > 15`, Day 16+) | **Strictly the dynamically resolved `ASSISTANT_DEAN`** for `candidate.subject_id` (`User.is_active == True`) | `CRITICAL` | **`IN_APP`, `EMAIL`** *(statutory/overdue reminder — see preference rule below)* | `/modules/sama-veda/phd/candidates/{id}?tab=reports` |
| `phd.step2_all_reports_received` | 3rd active expert report marked `RECEIVED` | Active `MANAGER`s & `DEAN`s | `HIGH` | `IN_APP`, `EMAIL` | `/modules/sama-veda/phd/candidates/{id}?tab=viva` |
| `phd.viva_scheduled_closed` | VIVA expert + `viva_date` saved (`CLOSED`) | Active `MANAGER`s, `DEAN`s, dynamically resolved `ASSISTANT_DEAN` | `NORMAL` | `IN_APP`, `EMAIL` | `/modules/sama-veda/phd/candidates/{id}` |
| `phd.directive_issued` | Dean creates formal directive | Dynamically resolved `ASSISTANT_DEAN` | `HIGH` | `IN_APP`, `EMAIL` | `/modules/sama-veda/phd/directives?directive={dir_id}` |
| `phd.directive_responded` | Assistant Dean submits response | Initiating `DEAN` (or all active `DEAN`s if transferred) | `HIGH` | `IN_APP`, `EMAIL` | `/modules/sama-veda/phd/directives?directive={dir_id}` |
| `phd.directive_followup` | Dean adds follow-up remark | Dynamically resolved `ASSISTANT_DEAN` | `HIGH` | `IN_APP`, `EMAIL` | `/modules/sama-veda/phd/directives?directive={dir_id}` |
| `phd.directive_closed` | Dean closes directive | Dynamically resolved `ASSISTANT_DEAN` | `NORMAL` | `IN_APP` | `/modules/sama-veda/phd/directives?directive={dir_id}` |

> **Preference Override Rule for Overdue Statutory Reminders:**  
> In [engine.py](file:///c:/Projects/VYASA/backend/app/services/notifications/engine.py#L135-L175), a user's `NotificationPreference.email_enabled == False` causes `EmailDeliveryAdapter` to mark delivery `SKIPPED`. Statutory Day-16+ `phd.step2_expert_overdue` alerts MUST either bypass non-critical user email opt-out (e.g., `force_mandatory_email=True` on `NotificationEvent` or policy flag) or flag opted-out Assistant Deans on the admin health monitor so overdue alerts are never silently suppressed.

---

## 2. Brevo Email Templates ([email_templates.py](file:///c:/Projects/VYASA/backend/app/services/notifications/email_templates.py) & [adapters.py](file:///c:/Projects/VYASA/backend/app/services/notifications/adapters.py))

Add dedicated HTML + plain-text email builders using the existing `render_email_layout(...)` design system and wire them inside `EmailDeliveryAdapter._render_email_content()`:

1. **`build_phd_overdue_report_reminder_email(...)`** (`phd.step2_expert_overdue`):
   - **Subject:** `[SAMIKSHA Ph.D.] Day {days_pending} Overdue Expert Report — {registration_number} ({subject_name})`
   - **Body Fields:** Candidate Name, Registration Number, Subject & Cluster, Expert Slot (`Slot 1/2/3`), Expert Name & Institution, Baseline Dispatch Date (`IST`), Calendar Days Pending (`days_pending`), `View Overdue Evaluation` CTA link -> `{PORTAL_BASE_URL}/modules/sama-veda/phd/candidates/{id}?tab=reports`.
   - **Safety:** Never expose confidential report documents or candidate email credentials in email bodies.
2. **`build_phd_step1_decision_email(...)`** (`phd.step1_submitted`, `phd.step1_dean_*`):
   - Shows Case Code, Candidate Name, Registration No., Subject, Decision/Remarks summary, and portal link.
3. **`build_phd_directive_email(...)`** (`phd.directive_issued`, `phd.directive_responded`, `phd.directive_followup`):
   - Shows Directive Code (`SAM-DIR-...`), Candidate Reg. No., Priority, Sender Role/Name, truncated directive excerpt, and portal link to `/modules/sama-veda/phd/directives?directive={id}`.

---

## 3. Daily Reminder Scheduler, Idempotency & Replacement Baseline Architecture

### 3.1 Critical Deployment Prerequisite (Verified in P0)
Per Section 5 of [P0_PhD_Architecture_Verification_Report.md](file:///c:/Projects/VYASA/P0_PhD_Architecture_Verification_Report.md):
- `NEON_DEV` currently shows `EMAIL_ASYNC_DISPATCH=True` with **`45` `PENDING` / `0` `SENT`** rows in `email_outbox`, and neither [Dockerfile](file:///c:/Projects/VYASA/Dockerfile) nor [render.yaml](file:///c:/Projects/VYASA/render.yaml) launches `run_email_worker.py`.
- **Mandatory Go-Live Requirement:** Before enabling automated Day-16 reminders, operations MUST run `python -m app.workers.email_worker` ([run_email_worker.py](file:///c:/Projects/VYASA/backend/scripts/run_email_worker.py)) continuously in DigitalOcean (or configure a supervisor/sidecar worker process) and verify `EMAIL_ENABLED=True` + `BREVO_API_KEY` + active `EmailOutboxWorker` heartbeats.

### 3.2 Two-Layer Concurrency & Idempotency Guard
Because VYASAⁿ runs web replicas with FastAPI `lifespan` loops ([main.py](file:///c:/Projects/VYASA/backend/app/main.py#L60-L87)), running a daily reminder scanner inside `lifespan` without cross-worker locking would risk duplicate evaluation scans. Our design enforces **three defense-in-depth layers**:
1. **PostgreSQL Advisory Lock (`pg_try_advisory_lock(hashtext('samiksha_phd_daily_reminder_scan'))`):** Only one worker/container acquires the lock per scheduler tick (`Asia/Kolkata` daily schedule window, e.g., `09:00 IST`, plus catch-up scan if missed earlier in the same IST date).
2. **Row-Level Database Unique Constraint:** Before calling `NotificationEngine.process_event()`, insert a `sama_phd_reminder_logs` row inside a savepoint/transaction protected by **`UNIQUE (evaluation_id, reminder_date_ist)`** where `reminder_date_ist = today_ist()`. On `IntegrityError`, skip cleanly (guaranteed zero duplicate reminders per evaluation per calendar day!).
3. **Notification Engine Event Deduplication:** Pass deterministic `event_id = f"phd_overdue:{evaluation_id}:{reminder_date_ist.isoformat()}"` to `NotificationEngine`, matching `(Notification.user_id, Notification.event_id)` checks.

### 3.3 Unresolved Policy: Replacement Expert Reminder Timer Baseline

Per Requirement 2F, the baseline date when an expert in Slot `k` has been **replaced** is **NOT finalized**. The scanner MUST support configuring this policy explicitly via typed enum/setting (`PHD_REPLACEMENT_REMINDER_BASELINE`), without silently choosing one:

| Aspect | Approach A: Original Candidate `thesis_sent_date` | Approach B: Replacement Expert's `dispatch_date` |
| :--- | :--- | :--- |
| **Baseline Query Expression** | `baseline = candidate.thesis_sent_date` for all active slots (initial or replacement) | `baseline = expert_assignment.dispatch_date` (which equals `thesis_sent_date` for initial experts, and replacement dispatch date for replacements) |
| **Day-16 Trigger on Replacement** | If Thesis Sent Date was already `>= 16` days ago when Expert B is appointed, Assistant Dean receives a Day-16+ reminder on the very next scan after replacement | Clock resets on replacement; Assistant Dean receives a reminder only when `(today_ist() - replacement.dispatch_date).days > 15` |
| **Operational Effect** | Maximizes pressure on overall thesis completion timeline; may create immediate noisy alerts for newly dispatched replacements | Gives the replacement expert a fair 15-calendar-day turnaround window before escalating to Assistant Dean |
| **Schema Impact** | Already supported cleanly: both dates are stored (`sama_phd_candidates.thesis_sent_date` and `sama_phd_expert_assignments.dispatch_date`), and `sama_phd_reminder_logs` records `baseline_policy_used` + `baseline_date` | Identical schema supports both approaches cleanly; requires zero schema redesign once policy is confirmed |

### 3.4 Dynamic Inactive-Assistant-Dean Safeguard
If at scan time `Candidate.subject_id -> Subject -> SubjectCluster -> Assistant Dean` resolves to an unassigned cluster, inactive `NivaranAuthority`, or inactive `User` (`users.is_active = False` or `is_deleted = True` — observed in 6/10 clusters in `NEON_DEV`):
- Do **NOT** fail the entire batch or silently drop the case.
- Log a row in `sama_phd_reminder_logs` with `dispatch_status = 'SKIPPED_INACTIVE_USER'` (or skip without locking out re-try once fixed? Better: log warning to `audit_logs` + raise high-priority system alert notification to active `DEAN`s / `MANAGER`s flagging `"Cluster '<name>' lacks an active Assistant Dean account to receive overdue Day-16 reminder"` so governance fixes the mapping immediately).

### 3.5 Independent Delivery Tracking & Retries
- `NotificationDelivery` tracks `channel="IN_APP"` (`SENT`) separately from `channel="EMAIL"` (`PENDING` -> `SENT`/`FAILED`).
- `EmailOutbox` persists retry metadata (`attempt_count`, `max_attempts`, `next_attempt_at` exponential backoff + jitter in [email_worker.py](file:///c:/Projects/VYASA/backend/app/workers/email_worker.py)).
- `EmailOutboxWorker.process_single_job()` updates both `EmailOutbox.status` and `NotificationDelivery.status`.
- UI `Reminder History` joins `sama_phd_reminder_logs` -> `email_outbox` so Manager, Dean, Assistant Dean, and VC can see whether an email is `PENDING` (worker backlog/off), `SENT`, or `FAILED` (`last_error` scrubbed).

---

## 4. Document Management Design (`storage_service` Integration)

- **Categories (`PhdDocumentCategory`):**
  `QUALITY_CHECK_DOSSIER`, `COMMITTEE_REVIEW_MINUTES`, `PLAGIARISM_REPORT`, `DEAN_SUPPORTING`, `VC_EOFFICE_PROOF`, `THESIS_DISPATCH_PROOF`, `EXPERT_DISPATCH_PROOF`, `EXPERT_REPORT`, `DIRECTIVE_ATTACHMENT`, `VIVA_SUPPORTING`, `OTHER`.
- **Upload & Validation Pipeline:**
  1. Authorize actor role & candidate scope + verify candidate is not `CLOSED`/`CANCELLED`.
  2. Enforce max size (`<= 20 MB`, configurable below `DEFAULT_MAX_UPLOAD_BYTES = 25 MB`) and allowed extensions (`.pdf`, `.png`, `.jpg`, `.jpeg`, `.docx`).
  3. Delegate to `storage_service.save_file(file, subfolder=f"sama_veda/phd/{candidate_id}", ...)` which runs `sanitize_filename()`, `verify_magic_bytes()`, path traversal guards, SHA-256 checksum, and `ACL="private"` on Spaces ([spaces.py](file:///c:/Projects/VYASA/backend/app/core/storage/spaces.py#L212-L222)).
- **Versioning:** Supplying an existing `document_group_key` (or re-uploading a corrected QC dossier / Step 2 expert report) automatically marks the previous `sama_phd_documents` row `is_current = False` and inserts `version_number = prev + 1` with `replaces_document_id`. Both old and new storage blobs remain retained privately.
- **Zero Public URLs:** `get_file_url(..., public=True)` is forbidden. Downloads go exclusively through `GET /api/modules/sama-veda/phd/documents/{doc_id}/download` with dynamic `assert_candidate_scope(...)` + `storage_key` prefix check (`sama_veda/phd/{candidate_id}/`) -> `FileResponse`.
- **Audit:** Every upload (`DOCUMENT_UPLOADED`, with `version_number` & `sha256_checksum`) and download (`DOCUMENT_DOWNLOADED`, recording downloader `user_id` & role) writes to `CentralAuditService`.

---

## 5. Comprehensive Audit Event Catalogue (`CentralAuditService`)

All mutations invoke `audit_service.log(..., module="sama_veda", ...)` inside the database transaction (`commit=False`) so audit trails are atomic with business state changes:

| Audit Action (`action`) | Entity Type | Trigger & Captured Metadata (`metadata_json`) |
| :--- | :--- | :--- |
| `PHD_RESEARCH_CENTRE_CREATED` / `UPDATED` | `sama_phd_research_centre` | Centre name, type, `is_active` diff |
| `PHD_SUPERVISOR_CREATED` / `UPDATED` | `sama_phd_supervisor` | Name, subject/centre links, `is_active` diff |
| `PHD_CANDIDATE_CREATED` / `UPDATED` / `CANCELLED` | `sama_phd_candidate` | `case_code`, normalized `registration_number`, `subject_id`, resolved AD snapshot, `change_reason` / `cancellation_reason` |
| `PHD_DOCUMENT_UPLOADED` / `DOWNLOADED` | `sama_phd_document` | `candidate_id`, `category`, `document_group_key`, `version_number`, `sha256_checksum`, `file_size_bytes` |
| `PHD_COMMITTEE_REVIEW_RECORDED` | `sama_phd_committee_review` | `candidate_id`, `review_cycle_number`, `review_outcome`, `meeting_date` |
| `PHD_STEP1_SUBMITTED` / `DEAN_APPROVED` / `DEAN_RETURNED` / `DEAN_REJECTED` | `sama_phd_step1_approval` | `round_number`, `decision`, `remarks`, Dean authority & user IDs |
| `PHD_VC_EOFFICE_UPDATED` | `sama_phd_vc_eoffice_record` | `eoffice_file_number`, `vc_status`, `vc_decision_date`, `proof_document_id` |
| `PHD_STEP2_THESIS_DISPATCHED` | `sama_phd_candidate` | `thesis_sent_date`, `dispatch_document_id`, 3 expert slot assignment IDs |
| `PHD_EXPERT_REPLACED` | `sama_phd_expert_assignment` | `slot_number`, `old_assignment_id`, `new_assignment_id`, `replacement_reason` |
| `PHD_EXPERT_REPORT_RECORDED` | `sama_phd_expert_evaluation` | `slot_number`, `assignment_id`, `report_received_date`, `recommendation`, `report_document_id`, auto-transition to `READY_FOR_VIVA` flag |
| `PHD_DAY16_REMINDER_DISPATCHED` / `SKIPPED` | `sama_phd_reminder_log` | `evaluation_id`, `reminder_date_ist`, `baseline_policy_used`, `days_pending_at_send`, `recipient_authority_id` |
| `PHD_DIRECTIVE_ISSUED` / `RESPONDED` / `FOLLOWUP` / `CLOSED` | `sama_phd_directive` | `directive_code`, `candidate_id`, `message_id`, `status_transition` |
| `PHD_VIVA_SCHEDULED_CASE_CLOSED` | `sama_phd_viva_schedule` | `candidate_id`, `selected_expert_assignment_id`, `viva_date`, `closed_at` |
