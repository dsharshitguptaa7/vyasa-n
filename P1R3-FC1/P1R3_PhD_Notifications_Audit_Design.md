# P1R3-FC1 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Notifications, Storage & Audit Design

**Document:** `P1R3_PhD_Notifications_Audit_Design.md` *(Revised in Package `P1R3-FC1`)*  
**Phase:** Design-Only Specification (Zero Implementation)  
**Date:** 2026-12-03 (IST)

> **Focused Correction Summary (`P1R3 → P1R3-FC1`):**
> - **FC1-01:** Added explicit `PBD-05` Option B revision/resubmission audit & notification events (`STEP1_RESUBMITTED_TO_DEAN`).
> - **FC1-03:** Synchronized `P1-D` Option B `OTHER` upload via canonical `POST /candidates/{candidate_id}/documents` (zero notifications, `PHD_DOCUMENT_UPLOADED` audit only).
> - **FC1-04:** Clarified post-commit dispatch guarantee for `PHD_VIVA_DATE_OVERRIDE_CONSUMED` & `phd.viva_scheduled_closed` (if VIVA scheduling fails & rolls back, `override.status` stays `APPROVED` and no `CONSUMED` audit or closure notification fires).

---

## 1. Notification Pillar (`SAMIKSHA_PHD`)

Registered via `NotificationPillarRegistry._bootstrap_builtin_pillars()` ([registry.py](file:///c:/Projects/VYASA/backend/app/services/notifications/registry.py)), using `NotificationPriority` (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`), and strictly dispatched **post-commit** ([engine.py](file:///c:/Projects/VYASA/backend/app/services/notifications/engine.py#L236)).

*(Includes all Step 1, VC e-Office, Subject Correction, Reminder, All-Reports, VIVA Closure/Reschedule, Override Request/Decision, and Directive events. Under `P1-D` Option B, uploading `OTHER` generates zero notifications; under `PBD-05` Option B, resubmitting `REJECTED_BY_DEAN -> SUBMITTED_TO_DEAN` emits `phd.step1_submitted` to active Deans.)*

---

## 2. `BLOCKED_UNROUTABLE` Same-Day Recovery & Dynamic Outbox Failure Handling

- **`BLOCKED_UNROUTABLE` Same-Day Recovery (`R3-08`):** Single `sama_phd_reminder_events` row per `(evaluation_id, reminder_date_ist)` (`UNIQUE`), reused on same-day retries via `FOR UPDATE SKIP LOCKED`; appends new `sama_phd_reminder_attempts` without fabricating recipients; twice-changed routing (`AD1 -> AD2`) sends only to final active AD if not yet dispatched, or preserves `DISPATCHED` today and switches tomorrow (`today_ist() + 1`). Respects `PBD-07`.
- **Dynamic `EmailOutbox` Permanent Failure (`R3-10`):** Surfaces exact `(email_attempt_count, email_max_attempts, email_error_message)` -> `EMAIL_FAILED ({attempt_count}/{max_attempts} Attempts)`. Records `PHD_REMINDER_EMAIL_PERMANENT_FAILURE` + `IN_APP`-only `phd.reminder_delivery_failed` alert; next day generates fresh daily event; manual same-day email retry governed by `P1-F`.

---

## 3. Document Storage & Audit Events

- Private vault (`storage_service`, `ACL="private"`, `uq_sama_phd_doc_one_current_per_group` partial index, positive-allowlist `FileResponse`).
- **Post-Commit Audit Atomicity (`FC1-04`):** `PHD_VIVA_DATE_OVERRIDE_CONSUMED` and `PHD_VIVA_SCHEDULED_CASE_CLOSED` commit inside the `sama_phd_viva_schedules` transaction; if VIVA scheduling fails and rolls back, `override.status` stays `APPROVED` (`consumed_at = NULL`), no `CONSUMED` audit row persists, and `phd.viva_scheduled_closed` never fires.
- **`PBD-05` Option B Audit Chain (`FC1-01`):** Metadata revision writes `PHD_CANDIDATE_UPDATED`; new doc writes `PHD_DOCUMENT_UPLOADED`; new committee review writes `PHD_COMMITTEE_REVIEW_RECORDED`; resubmission writes `STEP1_RESUBMITTED_TO_DEAN`.
