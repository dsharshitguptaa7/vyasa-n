# P1R2 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Notifications, Storage & Audit Design

**Document:** `P1R2_PhD_Notifications_Audit_Design.md`  
**Revision:** `R2` (Adds complete `EmailOutbox` permanent failure lifecycle & optional `P1-F` manual email retry, clarifies `P1-C` reminder/directive transition impact, `P1-D` archival notification rules, `report_received_date` & `PBD-01` reminder baselines, and post-commit `NotificationEngine` rule)  
**Phase:** Design-Only Specification (Zero Implementation)  
**Date:** 2026-12-03 (IST)

---

## 1. Notification Pillar (`SAMIKSHA_PHD`) & Event Catalogue

Uses `NotificationPillarRegistry` ([registry.py](file:///c:/Projects/VYASA/backend/app/services/notifications/registry.py)) with exact `NotificationPriority` values (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`) from [contracts.py](file:///c:/Projects/VYASA/backend/app/services/notifications/contracts.py). All `NotificationEngine.process_event()` calls execute **after** the business database transaction commits cleanly.

| Event Type | Trigger | Active Recipients (`User.is_active == True`) | Priority | Channels |
| :--- | :--- | :--- | :--- | :--- |
| `phd.step1_submitted` | Step 1 submitted | All active `DEAN`s | `HIGH` | `IN_APP`, `EMAIL` |
| `phd.step1_dean_approved` / `_returned` / `_rejected` | Dean Step 1 decision | Active `MANAGER`s | `MEDIUM` / `HIGH` | `IN_APP`, `EMAIL` |
| `phd.vc_eoffice_updated` | VC e-Office round finalized | Active `MANAGER`s & `DEAN`s | `MEDIUM` (`HIGH` on Return/Reject) | `IN_APP`, `EMAIL` |
| `phd.subject_correction_requested` (`P1-C`) | Manager requests post-dispatch correction | All active `DEAN`s | `HIGH` | `IN_APP`, `EMAIL` |
| `phd.subject_correction_decided` (`P1-C`) | Dean approves/rejects correction | `MANAGER`s + old & new `ASSISTANT_DEAN` (if approved) | `HIGH` | `IN_APP`, `EMAIL` |
| `phd.step2_expert_overdue` | Daily IST scan (`days_pending > 15`) | Dynamically resolved `ASSISTANT_DEAN` | `CRITICAL` | `IN_APP`, `EMAIL` *(preferences per `PBD-07`)* |
| `phd.routing_block_alert` | Overdue candidate unroutable (`P1-E`) | Active `DEAN`s & `MANAGER`s | `HIGH` | `IN_APP`, `EMAIL` |
| `phd.reminder_delivery_failed` | Outbox permanent failure reconciled (`H`) | Active `MANAGER`s & `DEAN`s | `HIGH` | `IN_APP` *(no email loop!)* |
| `phd.step2_all_reports_received` | 3rd current report received | Active `MANAGER`s & `DEAN`s | `HIGH` | `IN_APP`, `EMAIL` |
| `phd.replaced_expert_late_report_archived` (`P1-D`) | Late replaced report archived (optional notice) | Active `DEAN`s | `LOW` | `IN_APP` *(no Step 2 trigger)* |
| `phd.viva_scheduled_closed` / `phd.viva_rescheduled` | VIVA scheduled (`CLOSED`) / rescheduled (`PBD-03`) | `MANAGER`s, `DEAN`s, scoped `ASSISTANT_DEAN` | `MEDIUM` / `HIGH` | `IN_APP`, `EMAIL` |
| `phd.directive_issued` / `_responded` / `_followup` / `_closed` | Directive lifecycle | Target `ASSISTANT_DEAN` or `DEAN`s | `HIGH` (`LOW` on close) | `IN_APP`, `EMAIL` (`IN_APP` on close) |

---

## 2. Reminder Engine, `PBD-01` Baseline & Subject-Correction Interactions

- **Initial 3 Experts (`assignment_sequence == 1`):** Reminder calculation **always** uses `candidate.thesis_sent_date` (`days_pending = (today_ist() - thesis_sent_date).days`). Triggers on Day 16+ (`days_pending > 15`).
- **Replacement Experts (`assignment_sequence >= 2`):** Uses **`PBD-01` (`PENDING SIGN-OFF`)**: `candidate.thesis_sent_date` vs replacement `assignment.dispatch_date`.
- **Effect of Approved Post-Dispatch Subject Correction (`P1-C`):**
  - Already-`DISPATCHED` `sama_phd_reminder_events` for `today_ist()` stay untouched on their snapshot recipient.
  - Any `PENDING_DISPATCH` / `FAILED_NEEDS_RETRY` / `BLOCKED_UNROUTABLE` events for `today_ist()` and all future IST dates resolve against the **new** `candidate.subject_id` -> new `Assistant Dean`.

---

## 3. `EmailOutbox` Permanent Failure Lifecycle (Issue H & `P1-F`)

Per verified [email_outbox.py](file:///c:/Projects/VYASA/backend/app/models/email_outbox.py) and [email_worker.py](file:///c:/Projects/VYASA/backend/app/workers/email_worker.py):
1. **Retry Ownership:** `EmailOutboxWorker` owns automatic transport retries (`attempt_count < max_attempts`, default `3`, exponential backoff + jitter). Neither the Ph.D. scanner nor fast-API handlers auto-requeue exhausted rows.
2. **Permanent Failure State:** Once `is_permanent_error == True` or `attempt_count >= max_attempts`, `EmailOutboxWorker` sets `EmailOutbox.status = 'FAILED'` and `NotificationDelivery(channel='EMAIL').status = 'FAILED'` (`error_message` scrubbed/truncated). **`IN_APP` delivery remains `SENT` and unaffected.**
3. **Operational Visibility & Audit Trail:** `GET /candidates/{id}/reminders` and `OverdueRemindersPage` display `EMAIL_FAILED` (`attempt_count/max_attempts`, scrubbed reason). During each daily scan tick (or status check), newly `FAILED` Ph.D. reminder outbox rows are reconciled to emit `PHD_REMINDER_EMAIL_PERMANENT_FAILURE` into `CentralAuditService` (once per `email_outbox_id`) and an `IN_APP`-only `phd.reminder_delivery_failed` alert to `MANAGER`/`DEAN`.
4. **Next-Day Generation:** **YES** — `(evaluation_id, reminder_date_ist)` scopes uniqueness per IST day. When `today_ist() + 1` arrives and the report is still `PENDING`, a brand-new `sama_phd_reminder_events` row and fresh `Notification` + `EmailOutbox` attempt are generated automatically.
5. **Same-Day Duplicate Prevention & Manual Retry (`P1-F` — `PENDING SIGN-OFF`):** Today's `sama_phd_reminder_events` stays `DISPATCHED`, preventing automated duplicate `IN_APP` or email sends on the same day. Allowing `MANAGER`/`DEAN` to trigger a manual `"Retry Email"` (`P1-F` Option A -> creates one new `EmailOutbox` row linked to the existing `Notification` + `MANUAL_EMAIL_RETRY_QUEUED` audit) vs waiting for tomorrow (`Option B`) remains `PENDING SIGN-OFF`.
6. **User Notification Preferences (`PBD-07` — `PENDING SIGN-OFF`):** Existing `NotificationPreference.email_enabled` behavior (`SKIPPED` when opted out) is NEVER silently bypassed.

---

## 4. Document Storage & Comprehensive Audit Events

- **Single-Current Private Vault:** `uq_sama_phd_doc_one_current_per_group` (`WHERE is_current = TRUE`) + `storage_service.save_file()` (`ACL="private"`, magic bytes, SHA-256) + `FileResponse` positive allowlist.
- **Audit Catalogue (`CentralAuditService`, `module="sama_veda"`):** Every state transition, same-stage action (`STEP2_THESIS_DISPATCHED`, `PHD_POST_DISPATCH_SUBJECT_CORRECTED`, `PHD_EXPERT_REPORT_CORRECTED`, `PHD_REPLACED_EXPERT_LATE_REPORT_ARCHIVED`, `PHD_VIVA_RESCHEDULED`, `PHD_REMINDER_EMAIL_PERMANENT_FAILURE`), and document upload/download writes an immutable audit row.
