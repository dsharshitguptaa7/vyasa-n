# P1R1 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Notifications, Storage & Audit Design

**Document:** `P1R1_PhD_Notifications_Audit_Design.md`  
**Revision:** `R1` (Reconciles `NotificationPriority` exact enum `MEDIUM`, post-commit dispatch order, Reminder Event vs Attempt split, same-day retry after transient failure or inactive AD recovery, `PBD-07` email preference behavior, `PBD-01` initial vs replacement baseline, single-current doc partial index, and late report audit events)  
**Date:** 2026-12-03 (IST)

---

## 1. Notification Pillar Registration (`SAMIKSHA_PHD`)

Registered via `NotificationPillarRegistry._bootstrap_builtin_pillars()` ([registry.py](file:///c:/Projects/VYASA/backend/app/services/notifications/registry.py#L65-L88)), using exact `NotificationPriority` values (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`) from [contracts.py](file:///c:/Projects/VYASA/backend/app/services/notifications/contracts.py#L7-L11):

| Event Type | Trigger | Resolved Active Recipients (`User.is_active == True`) | Priority | Channels |
| :--- | :--- | :--- | :--- | :--- |
| `phd.step1_submitted` | Step 1 submitted to Dean | All active `DEAN`s | `HIGH` | `IN_APP`, `EMAIL` |
| `phd.step1_dean_approved` | Dean approves Step 1 | Active `MANAGER`s | `MEDIUM` | `IN_APP`, `EMAIL` |
| `phd.step1_dean_returned` | Dean returns Step 1 | Active `MANAGER`s | `HIGH` | `IN_APP`, `EMAIL` |
| `phd.step1_dean_rejected` | Dean rejects Step 1 | Active `MANAGER`s | `HIGH` | `IN_APP`, `EMAIL` |
| `phd.vc_eoffice_updated` | VC e-Office decision recorded | Active `MANAGER`s & `DEAN`s | `MEDIUM` (`HIGH` on `VC_RETURNED`/`VC_REJECTED`) | `IN_APP`, `EMAIL` *(on Return/Reject/Approve)* |
| `phd.step2_expert_overdue` | Daily scan (`days_pending > 15`, Day 16+) | **Strictly the dynamically resolved `ASSISTANT_DEAN`** | `CRITICAL` | `IN_APP`, `EMAIL` *(email opt-out policy governed by **`PBD-07`**)* |
| `phd.routing_block_alert` | Overdue candidate lacks active Assistant Dean | Active `DEAN`s & `MANAGER`s | `HIGH` | `IN_APP`, `EMAIL` |
| `phd.step2_all_reports_received` | 3rd current expert report recorded | Active `MANAGER`s & `DEAN`s | `HIGH` | `IN_APP`, `EMAIL` |
| `phd.viva_scheduled_closed` | VIVA scheduled & case `CLOSED` | Active `MANAGER`s, `DEAN`s, scoped `ASSISTANT_DEAN` | `MEDIUM` | `IN_APP`, `EMAIL` |
| `phd.viva_rescheduled` | Post-closure reschedule (if **`PBD-03`**) | Active `MANAGER`s, `DEAN`s, scoped `ASSISTANT_DEAN` | `HIGH` | `IN_APP`, `EMAIL` |
| `phd.directive_issued` | Dean creates formal directive | Scoped `ASSISTANT_DEAN` | `HIGH` | `IN_APP`, `EMAIL` |
| `phd.directive_responded` | Assistant Dean submits response | Initiating/active `DEAN`s | `HIGH` | `IN_APP`, `EMAIL` |
| `phd.directive_followup` | Dean requests clarification | Scoped `ASSISTANT_DEAN` | `HIGH` | `IN_APP`, `EMAIL` |
| `phd.directive_closed` | Dean closes directive | Scoped `ASSISTANT_DEAN` | `LOW` | `IN_APP` |

### Critical Transaction Boundary Rule (`NotificationEngine.process_event`)
Verified in [engine.py](file:///c:/Projects/VYASA/backend/app/services/notifications/engine.py#L236): `NotificationEngine.process_event()` executes `db.commit()` at the end of recipient processing. Therefore, Ph.D. services MUST commit the business transaction (`sama_phd_*` tables + `CentralAuditService`) **before** invoking `NotificationEngine.process_event()` (or pass an isolated post-commit hook), ensuring notifications never prematurely commit partial workflow mutations.

---

## 2. Reminder Reliability, Idempotency & Retry Design (Correction B, K & L)

### 2.1 Overdue Baseline Formula (Correction K)
- **Initial 3 Experts (`assignment_sequence == 1`):** **CONFIRMED:** `baseline_date = candidate.thesis_sent_date`. Pending days = `(today_ist() - candidate.thesis_sent_date).days` (`Asia/Kolkata`). First reminder triggers when `days_pending > 15` (**Day 16**), repeating once daily until `report_status == 'RECEIVED'` or candidate exits `REPORTS_PENDING`.
- **Replacement Experts (`assignment_sequence >= 2`) — Unresolved [PBD-01]:** Either `candidate.thesis_sent_date` (`REPLACEMENT_THESIS_SENT_DATE`) or replacement `expert_assignment.dispatch_date` (`REPLACEMENT_EXPERT_DISPATCH_DATE`). Configurable setting `PHD_REPLACEMENT_REMINDER_BASELINE` — `PENDING_USER_SIGN_OFF`.

### 2.2 Separation of Reminder Event Identity vs. Delivery Attempts (No Permanent Lockout on Failure/Skip)
1. **Concurrency Lock:** Daily scanner runs inside a periodic scheduler tick (plus catch-up window during the same IST calendar date) guarded by `pg_try_advisory_lock(hashtext('samiksha_phd_daily_reminder_scan'))`.
2. **Event Identity (`sama_phd_reminder_events`):**
   - For every eligible overdue evaluation (`report_status == 'PENDING'`, `is_current == True`, candidate `workflow_stage == 'REPORTS_PENDING'`, `days_pending > 15`), `INSERT ... ON CONFLICT (evaluation_id, reminder_date_ist) DO NOTHING` creates one logical daily event row (`event_status = 'PENDING_DISPATCH'`).
   - Scanner queries events for `today_ist()` where `event_status IN ('PENDING_DISPATCH', 'FAILED_NEEDS_RETRY', 'BLOCKED_UNROUTABLE')`. Events already `DISPATCHED` are **never** re-sent that day.
3. **Attempt Execution (`sama_phd_reminder_attempts`):**
   - **Dynamic Routing Check:** Resolve `candidate.subject_id -> Subject -> SubjectCluster -> NivaranAuthority(ASSISTANT_DEAN) -> User`.
   - If cluster unassigned, authority inactive, or `User.is_active == False`: **do NOT fabricate a recipient**. Append an attempt row with `resolved_authority_id = NULL` (or authority ID if user inactive) and `attempt_outcome = 'BLOCKED_UNASSIGNED_CLUSTER' | 'BLOCKED_INACTIVE_AUTHORITY' | 'BLOCKED_INACTIVE_USER'`, set `event_status = 'BLOCKED_UNROUTABLE'`, and emit `phd.routing_block_alert` (deduplicated per cluster/day) to `DEAN` & `MANAGER`. If the Assistant Dean user is activated later the **same IST day**, the next scanner tick picks up `BLOCKED_UNROUTABLE`, appends Attempt #2, and successfully dispatches!
   - If `NotificationEngine.process_event()` raises an exception: append attempt `NOTIFICATION_ENGINE_ERROR`, set `event_status = 'FAILED_NEEDS_RETRY'` for same-day retry (preserving idempotent `event_id = f"phd_overdue:{evaluation_id}:{reminder_date_ist.isoformat()}"`).
   - On successful notification creation: check resulting `NotificationDelivery(channel='EMAIL')` status:
     - If queued to `EmailOutbox` (`PENDING`/`SENT`): set `event_status = 'DISPATCHED'`, `attempt_outcome = 'DISPATCHED_IN_APP_AND_EMAIL'`.
     - If user preference (`NotificationPreference.email_enabled == False`) caused `EmailDeliveryAdapter` to return `SKIPPED` *(when `PBD-07` does NOT bypass preferences)*: set `event_status = 'DISPATCHED'`, `attempt_outcome = 'DISPATCHED_IN_APP_EMAIL_SKIPPED_PREF'`, and surface opt-out warning for governance oversight.
4. **Transport Retries (`EmailOutboxWorker`):** `EmailOutbox` handles transient Brevo API failures automatically (`attempt_count`, exponential backoff + jitter up to `max_attempts`) and keeps `NotificationDelivery(channel='EMAIL')` synced independently from `IN_APP`. **Production Prerequisite:** `python -m app.workers.email_worker` ([run_email_worker.py](file:///c:/Projects/VYASA/backend/scripts/run_email_worker.py)) MUST run continuously in DigitalOcean (`NEON_DEV` currently has 45 `PENDING` / 0 `SENT` rows).

### 2.3 Email Preference Policy (`PBD-07` — Pending Sign-Off)
In-app notifications (`IN_APP`) and mandatory email reminders (`EMAIL`) are tracked separately. Whether `phd.step2_expert_overdue` bypasses `NotificationPreference.email_enabled == False` (`force_mandatory_email`) or honours user opt-outs with administrative escalation is kept explicitly as **`PBD-07` (`PENDING_USER_SIGN_OFF`)**.

### 2.4 Brevo Email Templates ([email_templates.py](file:///c:/Projects/VYASA/backend/app/services/notifications/email_templates.py))
Wire `build_phd_overdue_report_reminder_email`, `build_phd_step1_decision_email`, `build_phd_vc_eoffice_email`, `build_phd_directive_email`, and `build_phd_viva_closed_email` inside `EmailDeliveryAdapter._render_email_content()` ([adapters.py](file:///c:/Projects/VYASA/backend/app/services/notifications/adapters.py#L204-L312)).

---

## 3. Document Storage & Versioning (`storage_service`)

- Enforces `uq_sama_phd_doc_one_current_per_group ON sama_phd_documents (candidate_id, document_group_key) WHERE is_current = TRUE`.
- Uploading to an existing group acquires row lock on current doc -> sets `is_current = FALSE` -> inserts `version_number = prev + 1`, `is_current = TRUE`, `replaces_document_id`.
- Categories include `'REPLACED_EXPERT_LATE_REPORT'` (`P1-D`).
- All files uploaded via `storage_service.save_file(..., subfolder=f"sama_veda/phd/{candidate_id}")` (`ACL="private"`, magic-byte validation, SHA-256 checksum, max 20 MB), with **zero public URLs** and strict positive-allowlist `FileResponse` downloads.

---

## 4. Audit Events (`CentralAuditService`)

All mutations & downloads emit atomic `audit_service.log(..., module="sama_veda", ...)` events alongside `sama_phd_candidate_stage_history` (`STAGE_TRANSITION` vs `SAME_STAGE_ACTION`):
- `PHD_CANDIDATE_CREATED`, `PHD_CANDIDATE_UPDATED`, `PHD_CANDIDATE_SUBJECT_CORRECTED` (`P1-C`), `PHD_CANDIDATE_CANCELLED`
- `PHD_DOCUMENT_UPLOADED`, `PHD_DOCUMENT_DOWNLOADED`
- `PHD_COMMITTEE_REVIEW_RECORDED`, `PHD_STEP1_SUBMITTED`, `PHD_STEP1_DEAN_APPROVED`, `PHD_STEP1_DEAN_RETURNED`, `PHD_STEP1_DEAN_REJECTED`
- `PHD_VC_EOFFICE_ROUND_INITIATED`, `PHD_VC_EOFFICE_DECISION_RECORDED` (`VC_APPROVED`/`VC_RETURNED`/`VC_REJECTED`)
- `PHD_STEP2_THESIS_DISPATCHED`, `PHD_EXPERT_REPLACED`, `PHD_EXPERT_REPORT_RECORDED`, `PHD_EXPERT_REPORT_CORRECTED`, `PHD_REPLACED_EXPERT_LATE_REPORT_ARCHIVED` (`P1-D`)
- `PHD_REMINDER_EVENT_DISPATCHED`, `PHD_REMINDER_ATTEMPT_BLOCKED`, `PHD_REMINDER_ATTEMPT_FAILED`
- `PHD_DIRECTIVE_ISSUED`, `PHD_DIRECTIVE_RESPONDED`, `PHD_DIRECTIVE_FOLLOWUP`, `PHD_DIRECTIVE_CLOSED`
- `PHD_VIVA_SCHEDULED_CASE_CLOSED`, `PHD_VIVA_RESCHEDULED` (`PBD-03`)
