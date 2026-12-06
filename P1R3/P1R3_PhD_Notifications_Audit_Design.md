# P1R3 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Notifications, Storage & Audit Design

**Document:** `P1R3_PhD_Notifications_Audit_Design.md`  
**Revision:** `R3` (Details exact same-day `BLOCKED_UNROUTABLE` recovery + multi-transfer safeguards [`R3-08`], dynamic `{attempt_count}/{max_attempts}` permanent email failure handling [`R3-10`], `PBD-08` Option C notifications/audit [`R3-03`], `P1-D` Option B zero-notification vault rule [`R3-05`], and `P1-C` cancellation audit [`R3-06`])  
**Phase:** Design-Only Specification (Zero Implementation)  
**Date:** 2026-12-03 (IST)

---

## 1. Notification Pillar (`SAMIKSHA_PHD`)

Registered via `NotificationPillarRegistry._bootstrap_builtin_pillars()` ([registry.py](file:///c:/Projects/VYASA/backend/app/services/notifications/registry.py)), using `NotificationPriority` (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`), and strictly dispatched **post-commit** ([engine.py](file:///c:/Projects/VYASA/backend/app/services/notifications/engine.py#L236)).

*(Includes R2 events plus R3 additions: `phd.viva_override_requested` & `phd.viva_override_decided` for `PBD-08` Option C; clarifies `P1-D` Option B uploads in `OTHER` generate ZERO notifications; clarifies `P1-C` cancellation writes audit without mandatory alert or optional Manager/Dean notice.)*

---

## 2. `BLOCKED_UNROUTABLE` Same-Day Recovery Algorithm (`R3-08`)

Guarantees **at most one `sama_phd_reminder_events` row per `(evaluation_id, reminder_date_ist)`** while supporting same-day recovery without duplicate sends:

1. **Initial Blocked Scan (`t1` on `today_ist()`):**
   - Inserts or selects existing event row for `(evaluation_id, today_ist())`.
   - `PhdRoutingAdapter` finds unassigned cluster, inactive `NivaranAuthority`, or `User.is_active == False`.
   - Appends Attempt #1 in `sama_phd_reminder_attempts` (`attempt_outcome = 'BLOCKED_INACTIVE_USER' | 'BLOCKED_INACTIVE_AUTHORITY' | 'BLOCKED_UNASSIGNED_CLUSTER'`, nullable `resolved_authority_id` / `resolved_user_id` — zero fabricated recipients!), sets `event_status = 'BLOCKED_UNROUTABLE'`, `attempt_count = 1`, and notifies `DEAN`/`MANAGER` (`phd.routing_block_alert`).
2. **Same-Day Resolution & Retry (`t2` on `today_ist()`):**
   - After Super Admin activates/assigns an Assistant Dean, the periodic retry/catch-up scanner queries `sama_phd_reminder_events` for `today_ist()` where **`event_status IN ('PENDING_DISPATCH', 'FAILED_NEEDS_RETRY', 'BLOCKED_UNROUTABLE')`** under `SELECT ... FOR UPDATE SKIP LOCKED` — **strictly reusing the existing `reminder_event.id`** (never creating a second event!).
   - Dynamically resolves current active `Assistant Dean` (`User.is_active == True and not is_deleted`).
   - Calls `NotificationEngine.process_event()` with deterministic `event_id = f"phd_overdue:{evaluation_id}:{reminder_date_ist.isoformat()}"`. Since no `Notification` existed yet for today, `NotificationEngine` creates **1 `IN_APP`** + **1 `EMAIL`** (respecting `PBD-07` / `NotificationPreference`), sets `event_status = 'DISPATCHED'`, captures `resolved_recipient_authority_id` / `resolved_recipient_user_id`, and appends **Attempt #2** (`DISPATCHED_IN_APP_AND_EMAIL` or `DISPATCHED_IN_APP_EMAIL_SKIPPED_PREF`).
3. **Twice-Changed Routing Same Day (`AD1 -> AD2`):**
   - *If changed before dispatch occurred:* Retry resolves `AD2`; only `AD2` receives today's reminder; Attempt #1 (`BLOCKED_*`) and Attempt #2 (`DISPATCHED` to `AD2`) are both preserved in audit history.
   - *If changed AFTER already `DISPATCHED` to `AD1` earlier today:* `event_status` is already `'DISPATCHED'`. Today's event stays **untouched** (zero duplicate same-day alerts!), preserving `AD1`'s snapshot on `sama_phd_reminder_events` & Attempt #2, while `AD2` immediately gains live overdue queue visibility and receives tomorrow's (`today_ist() + 1`) scheduled reminder!

---

## 3. Dynamic `EmailOutbox` Permanent Failure Handling (`R3-10`)

- **Retry Ownership:** `EmailOutboxWorker` (`run_email_worker.py`) retries transient errors up to `email_outbox.max_attempts` (configured on outbox job, never assumed fixed at 3). Permanent provider errors (e.g., invalid recipient `4xx`) immediately mark `EmailOutbox.status = 'FAILED'` even at `attempt_count = 1` (`1/max_attempts`).
- **Dynamic Telemetry:** API & UI report exact `(email_attempt_count, email_max_attempts, email_error_message)` -> badge `EMAIL_FAILED ({attempt_count}/{max_attempts} Attempts)`.
- **Audit & Next-Day Continuity:** Reconciliation logs `PHD_REMINDER_EMAIL_PERMANENT_FAILURE` to `CentralAuditService` and emits an `IN_APP`-only `phd.reminder_delivery_failed` alert to `MANAGER`/`DEAN`. Tomorrow generates a fresh daily event automatically; same-day manual `EMAIL`-only retry (`POST /reminders/events/{id}/retry-email`) remains governed by **`P1-F` (`PENDING SIGN-OFF`)**.

---

## 4. Document Storage & Audit Events (`R3-02`, `R3-03`, `R3-05`, `R3-06`)

- Private storage via `storage_service` (`ACL="private"`), `uq_sama_phd_doc_one_current_per_group` (`WHERE is_current = TRUE`), `FileResponse` positive allowlist downloads.
- Audit events added/verified in `CentralAuditService` (`module="sama_veda"`):
  - `PHD_VC_EOFFICE_ROUND_INITIATED` (captures immutable submission + `initiation_remarks`) & `PHD_VC_EOFFICE_DECISION_RECORDED` (`decision_remarks` + proof)
  - `PHD_SUBJECT_CORRECTION_CANCELLED` (`R3-06`)
  - `PHD_VIVA_DATE_OVERRIDE_REQUESTED`, `PHD_VIVA_DATE_OVERRIDE_APPROVED`, `PHD_VIVA_DATE_OVERRIDE_REJECTED`, `PHD_VIVA_DATE_OVERRIDE_WITHDRAWN`, `PHD_VIVA_DATE_OVERRIDE_CONSUMED` (`R3-03`)
  - `PHD_DOCUMENT_UPLOADED` (`category="OTHER"` under `P1-D` Option B) vs `PHD_REPLACED_EXPERT_LATE_REPORT_ARCHIVED` (`P1-D` A1/A2)
