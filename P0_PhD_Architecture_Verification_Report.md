# P0 — Ph.D. Process Management: Architecture Verification & Implementation Readiness Audit

**Document:** `P0_PhD_Architecture_Verification_Report.md`  
**Target Module:** VYASAᴺ — SAMIKSHA (`backend/app/modules/sama_veda/phd/` & `frontend/src/modules/sama-veda/phd/`)  
**Audit Mode:** Strictly Read-Only Verification (No code, migrations, database tables, or configurations modified)  
**Audit Date:** 2026-12-03 (IST)  

---

## 1. Executive Summary

This P0 verification audit validates the architectural assumptions, runtime configuration, database state, deployment topology, and security boundaries for building an internal **Ph.D. Process Management System** inside VYASAᴺ **SAMIKSHA**.

### Key Outcomes
1. **Subject → Cluster → Assistant Dean Mapping is Reusable Without Duplication:** `nivaran_subjects`, `nivaran_subject_clusters`, and `nivaran_authorities` already power university-wide subject registration and cluster routing. In the accessible `NEON_DEV` database, all `56` active subjects map cleanly through `10` active subject clusters to `10` active `ASSISTANT_DEAN` authority records. However, **6 of those 10 Assistant Dean authorities currently have `users.is_active = False`** in `NEON_DEV`, and `DynamicRoutingEngine.resolve_subject_route()` does **not** check `User.is_active`, whereas `NotificationEngine.process_event()` silently skips inactive users.
2. **Multi-Dean Ambiguity in `resolve_dean_route()`:** `DynamicRoutingEngine.resolve_dean_route()` executes `.scalars().first()` without an `ORDER BY`, while `NEON_DEV` currently contains **4 active `DEAN` authority rows**. Step 1 approvals (`Manager → Dean → VC`) and Dean directives must not rely on an unordered `.first()` query.
3. **Email Worker Is Not Running in the Accessible Environment (Critical Readiness Gap):** Although `EMAIL_ENABLED=True`, `EMAIL_PROVIDER=brevo`, `BREVO_API_KEY` is present, and `EMAIL_ASYNC_DISPATCH=True`, the accessible `email_outbox` table currently contains **`45` `PENDING` rows and `0` `SENT` rows**. Neither `Dockerfile` nor `render.yaml` starts `run_email_worker.py`, and no DigitalOcean App Platform manifest (`.do/app.yaml`) exists in the repository. Leaving `EMAIL_ASYNC_DISPATCH=True` without a verified running worker process will leave Day-16 Assistant Dean reminders undelivered.
4. **Object Storage & Production Environment Require Production Access:** The storage proxy (`storage_service`) enforces private ACL (`ACL="private"`), magic-byte validation, SHA-256 hashing, and path-traversal guards in code. However, the accessible environment uses `STORAGE_PROVIDER=local` (`SPACES_BUCKET` and `SPACES_*` keys unset), and DigitalOcean Production (`DIGITALOCEAN_PROD`) credentials are not accessible from this workspace (**BLOCKED**).
5. **Candidate, Supervisor, and Research Centre Master Tables Do Not Exist:** No `research_centre`, `supervisor`, `phd_candidate`, `thesis`, `expert`, or `expert_report` tables exist in the repository (`AnudaanApplication.supervisor_name` is a plain string). Because the Ph.D. Process Management system is internal-only (no candidate login) and Manager creates new candidate records manually, new `sama_phd_*` tables are required with optional/nullable linkage to `users.id` / `applicant_profiles.id`.
6. **Final Classification:** **READY WITH CONDITIONS** — Architectural integration into SAMIKSHA is clean and well-aligned, but implementation and go-live depend on resolving concrete routing/inactive-user safeguards, confirming production worker + DigitalOcean Spaces operation, and finalizing the unresolved policy for replacement-expert reminder timer baselines.

---

## 2. Verification Matrix

| # | Audit Area | Status | Key Finding |
| :--- | :--- | :--- | :--- |
| **1** | **Subject Routing & Authority Resolution** | **VERIFIED (with code/data caveats)** | `Subject -> SubjectCluster -> Assistant Dean` works 1:1 per cluster (`56/56` active subjects routable in `NEON_DEV`), but `resolve_subject_route()` ignores `User.is_active` (6/10 inactive users in `NEON_DEV`), and `resolve_dean_route()` lacks `ORDER BY` across 4 active `DEAN`s. |
| **2** | **Production Roles & Authority Availability** | **PARTIALLY VERIFIED (Dev DB verified; Prod DB BLOCKED)** | `NivaranAuthority.role` (`MANAGER`, `ASSISTANT_DEAN`, `DEAN`) + `User/Role` (`vice_chancellor`, `super_admin`) dependencies are verified in code and present in `NEON_DEV`. Live `DIGITALOCEAN_PROD` counts are **BLOCKED**. |
| **3** | **Email & Reminder Infrastructure** | **PARTIALLY VERIFIED (Worker gap confirmed)** | Brevo v3 provider, `EmailSenderService`, `EmailOutbox`, `EmailOutboxWorker`, and `run_email_worker.py` exist in code. In `NEON_DEV`, `45` emails are stuck `PENDING` (`0` `SENT`), proving the worker is not running; multi-worker scheduler lock is not yet implemented for a daily reminder job. |
| **4** | **File Storage & Document Security** | **PARTIALLY VERIFIED (Code verified; Prod Spaces BLOCKED)** | `storage_service` implements magic-byte check, filename sanitization, SHA-256, and `ACL="private"` for Spaces. Accessible config is `STORAGE_PROVIDER=local`; live Spaces config & bucket ACLs are **BLOCKED**. |
| **5** | **Database & Migration Safety** | **PARTIALLY VERIFIED (Dev DB verified; Prod DB BLOCKED)** | `NEON_DEV` `alembic_version` is `8b29c54e1039`, matching `alembic heads` (`8b29c54e1039 (head)`). Safety guard (`tests/safety_guard.py`) and `production-migrate.ps1` verified. Live `DIGITALOCEAN_PROD` revision is **BLOCKED**. `sama_phd_*` prefix has zero table collisions. |
| **6** | **SAMIKSHA Integration Points** | **VERIFIED** | `backend/app/modules/sama_veda/phd/` and `frontend/src/modules/sama-veda/phd/` match module registry, `WorkspaceShell`, `UnifiedSidebar`, and `AuthorityScopedRoute` patterns cleanly. |
| **7** | **Candidate, Supervisor & Research Centre Data** | **VERIFIED** | Zero existing master tables for Ph.D. candidates, supervisors, or research centres. Existing `ApplicantProfile` / `StudentMasterRecord` / `ResearchAuthor` assume VYASA registration or grievances/publications and should not be forced as mandatory parents. |
| **8** | **Audit & Notification Infrastructure** | **VERIFIED** | `CentralAuditService`, `NotificationEngine`, `NotificationPillarRegistry`, `NotificationDelivery`, and `EmailOutbox` work cleanly; a new `SAMIKSHA_PHD` pillar can register without altering existing pillars, and in-app vs email deliveries track independently. |

---

## 3. Subject Routing and Authority Findings

**Subsystem Verdict:** **VERIFIED (with critical code & data caveats)**

### Verified Implementation & Signatures

1. **`DynamicRoutingEngine.resolve_subject_route()`**  
   - **Location:** [routing_service.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/services/routing_service.py#L27-L62)  
   - **Signature:** `DynamicRoutingEngine.resolve_subject_route(db: Session, subject_id: uuid.UUID) -> NivaranAuthority`  
   - **Resolution Path:**
     1. Queries `Subject` where `Subject.id == subject_id` (requires `subject.is_active == True`).
     2. Queries `SubjectCluster` where `SubjectCluster.id == subject.subject_cluster_id` (requires `cluster.is_active == True` and `cluster.assistant_dean_id is not None`).
     3. Queries `NivaranAuthority` where `NivaranAuthority.id == cluster.assistant_dean_id` (requires `authority.is_active == True`).
   - **Return Value:** `NivaranAuthority` ORM object (exposes `id`, `vyasa_user_id`, `role`, `name_snapshot`, `email_snapshot`, `designation`, `department`, `is_active`).
   - **Exceptions:** Raises `RoutingConfigurationError(ValueError)` ([routing_service.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/services/routing_service.py#L21-L23)) if the subject, cluster, or authority is missing, inactive, or unassigned.

2. **`Subject → SubjectCluster → Assistant Dean` Relationship & Multiplicity**  
   - **Location:** [taxonomy.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/models/taxonomy.py#L11-L112), migration [8b29c54e1002_atharva_authorities_and_taxonomy.py](file:///c:/Projects/VYASA/backend/alembic/versions/8b29c54e1002_atharva_authorities_and_taxonomy.py#L64-L95).
   - `Subject.subject_cluster_id` → `nivaran_subject_clusters.id` (`nullable=False`, `ondelete="RESTRICT"`): **Many-to-One** (each subject belongs to 1 cluster; each cluster holds many subjects).
   - `SubjectCluster.assistant_dean_id` → `nivaran_authorities.id` (`nullable=True`, **`unique=True`**, `ondelete="RESTRICT"`): **One-to-One** (each cluster has at most 1 Assistant Dean, and 1 Assistant Dean can be assigned to at most 1 cluster).
   - `AdminConfigService.update_subject_cluster_assistant_dean()` ([admin_config_service.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/services/admin_config_service.py#L753-L795)) enforces that the target authority exists, `is_active == True`, and `role == NivaranRole.ASSISTANT_DEAN`.
   - **Accessible DB Check (`NEON_DEV`):** `11` subject clusters total (`10` active, `1` inactive cluster `#91`). All `10` active clusters have `assistant_dean_id` mapped to an active `NivaranAuthority` with `role = ASSISTANT_DEAN`. All `56` active subjects (`57` total, `1` inactive) resolve through those `10` active clusters.
   - **CRITICAL FINDING (`User.is_active` Drift):** In `NEON_DEV`, **6 of the 10 active clusters (clusters 3, 4, 5, 6, 7, 9)** point to `NivaranAuthority` rows whose linked `users.is_active` is **`False`**. Because `resolve_subject_route()` checks only `NivaranAuthority.is_active` and never joins `User`, it returns authorities whose underlying `User` cannot log in (`get_current_user` rejects `not user.is_active` in [dependencies.py](file:///c:/Projects/VYASA/backend/app/api/dependencies.py#L167-L172)) and whom `NotificationEngine.process_event()` skips ([engine.py](file:///c:/Projects/VYASA/backend/app/services/notifications/engine.py#L125-L128)).

3. **`DynamicRoutingEngine.resolve_dean_route()`**  
   - **Location:** [routing_service.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/services/routing_service.py#L133-L147)  
   - **Signature:** `DynamicRoutingEngine.resolve_dean_route(db: Session) -> NivaranAuthority`  
   - **Behaviour:** Queries `select(NivaranAuthority).where(NivaranAuthority.role == NivaranRole.DEAN, NivaranAuthority.is_active.is_(True)).scalars().first()` without an `ORDER BY`. Raises `RoutingConfigurationError` if none found.
   - **CRITICAL FINDING (Multiple Active Deans):** `NEON_DEV` has **`4` active `DEAN` authority records** (`3` inactive). Calling `resolve_dean_route()` without deterministic ordering or targeting all active Deans yields arbitrary selection. In contrast, `require_executive_dean` ([dependencies.py](file:///c:/Projects/VYASA/backend/app/api/dependencies.py#L295-L307)) and `require_atharva_dean` ([nivaran/dependencies.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/dependencies.py#L224-L232)) query by the *authenticated caller's* `vyasa_user_id`, allowing any active `DEAN` to act when logged in.

4. **Handling of Inactive, Unassigned, Duplicate, and Reassigned Mappings**  
   - **Inactive/Unassigned:** `resolve_subject_route()` fails fast with `RoutingConfigurationError`. `AdminConfigService.simulate_routing()` ([admin_config_service.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/services/admin_config_service.py#L1633-L1785)) treats inactive/unassigned clusters or authorities as `UNRESOLVED` / `FALLBACK`.
   - **Duplicate Assistant Dean Assignment:** Prevented at DB level by the unique index `ix_nivaran_subject_clusters_assistant_dean_id` ([8b29c54e1002_atharva_authorities_and_taxonomy.py](file:///c:/Projects/VYASA/backend/alembic/versions/8b29c54e1002_atharva_authorities_and_taxonomy.py#L79)).
   - **Dynamic Impact of Reassignment:**
     - `AdminConfigService.transfer_authority_assignments()` ([admin_config_service.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/services/admin_config_service.py#L566-L641)) and `update_subject_cluster_assistant_dean()` mutate `SubjectCluster.assistant_dean_id` and log to `audit_logs`.
     - **Cluster-scoped jurisdiction** (used by `StudentMasterRecordService.get_record_detail` and `search_records` in [student_master_record_service.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/services/student_master_record_service.py#L174-L228), and `GrievanceService.get_grievance_detail` in [grievance_service.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/services/grievance_service.py#L732-L750)) resolves **dynamically** at read/action time via `SubjectCluster.assistant_dean_id == authority.id` and `Subject.subject_cluster_id == cluster.id`, so the new Assistant Dean immediately inherits jurisdiction.
     - Conversely, NIVARAN `Assignment` rows pin to `authority_id` and are *not* rewritten on transfer. For Ph.D. Process Management, **dynamic resolution** for Assistant Dean jurisdiction, directive targeting, and Day-16 reminders—paired with **immutable snapshots** on submitted/decided actions and sent reminders—is strictly required so authority turnover never strands candidates or breaks reminders.

5. **Reuse Without Duplicate Subject Mapping:**  
   - **Confirmed Reusable:** `nivaran_subjects` and `nivaran_subject_clusters` are already exposed globally via `GET /api/auth/subjects` and `POST /api/auth/register` ([auth.py](file:///c:/Projects/VYASA/backend/app/api/routes/auth.py#L1243-L1333)) and managed by Super Admin UI ([SubjectsPage.tsx](file:///c:/Projects/VYASA/frontend/src/admin/pages/atharva/SubjectsPage.tsx), [SubjectClustersPage.tsx](file:///c:/Projects/VYASA/frontend/src/admin/pages/atharva/SubjectClustersPage.tsx)). Creating a second subject table is unnecessary and prohibited.

### Remaining Uncertainty
- Production (`DIGITALOCEAN_PROD`) `SubjectCluster.assistant_dean_id`, `NivaranAuthority.is_active`, and linked `User.is_active` states cannot be inspected without production credentials.

### Required Action Before Implementation
1. Add a Ph.D.-layer resolver helper (or wrapper around `DynamicRoutingEngine.resolve_subject_route()`) that **also verifies `User.is_active == True` and `User.is_deleted == False`**, returning a clear diagnostic error rather than silently targeting a deactivated user.
2. For Step 1 Dean approvals and Dean oversight, authorize *any* active `DEAN` (`NivaranAuthority(role=DEAN, is_active=True)` with `User.is_active=True`), and when notifying Deans, notify all active Deans (or confirm with university governance that production maintains a single active Dean).
3. Verify `users.is_active` alignment for all 10 Assistant Deans in `DIGITALOCEAN_PROD` before enabling Day-16 reminders.

---

## 4. Production Role Availability

**Subsystem Verdict:** **PARTIALLY VERIFIED (Dev DB & Code Verified; Prod DB BLOCKED)**

### Verified Code Definitions & Seeding
- **Core Platform Roles (`roles` table):** Seeded idempotently by `seed_roles_and_permissions()` ([seed_service.py](file:///c:/Projects/VYASA/backend/app/services/seed_service.py#L66-L196)): `super_admin`, `administrator`, `authority`, `sama_content_admin`, `sama_content_editor`, `anudaan_admin`, `anudaan_finance_officer`, `anudaan_gallery_editor`, `vice_chancellor`, `applicant`.
  - **Note on `"manager"` role:** `"manager"` is **not** in `INITIAL_ROLES` in `seed_service.py`, yet `AdminConfigService._ensure_user_platform_authority_roles()` ([admin_config_service.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/services/admin_config_service.py#L39-L45)) appends `"manager"` from `roles` if present.
- **Institutional Governance Roles (`nivaran_authorities.role`):** Defined by `NivaranRole` enum ([enums.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/models/enums.py#L4-L10)): `APPLICANT`, `MANAGER`, `ASSISTANT_DEAN`, `ASSOCIATE_DEAN`, `DEAN`, `GUEST_MEMBER`.
- **Authority Provisioning Mechanisms:**
  1. `seed_institutional_authorities()` ([authority_seed_service.py](file:///c:/Projects/VYASA/backend/app/services/authority_seed_service.py#L10-L19)) seeds `users` with strictly the generic `'authority'` core role, never NIVARAN domain roles.
  2. Super Admin provisions/edits/transfers authorities via `POST /api/admin/atharva/authorities` ([atharva_admin_router.py](file:///c:/Projects/VYASA/backend/app/admin/atharva_admin_router.py#L198-L290)) -> `AdminConfigService.create_authority()` ([admin_config_service.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/services/admin_config_service.py#L145-L257)), creating both `User` (with `must_change_password=True` and generic `authority` role) and `NivaranAuthority`.
- **Which Layer Dependencies Actually Check:**
  - `require_atharva_manager` ([nivaran/dependencies.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/dependencies.py#L144-L163)): checks **`NivaranAuthority.role == NivaranRole.MANAGER`** & `is_active == True` (after `get_current_user`).
  - `require_atharva_assistant_dean` ([nivaran/dependencies.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/dependencies.py#L166-L184)): checks **`NivaranAuthority.role == NivaranRole.ASSISTANT_DEAN`** & `is_active == True`.
  - `require_atharva_dean` ([nivaran/dependencies.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/dependencies.py#L208-L272)): checks **`NivaranAuthority.role == NivaranRole.DEAN`** & `is_active == True`.
  - `require_vice_chancellor` ([dependencies.py](file:///c:/Projects/VYASA/backend/app/api/dependencies.py#L222-L236)) & `require_atharva_dean_or_vc` ([nivaran/dependencies.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/dependencies.py#L275-L308)): checks **`User.roles` contains `'vice_chancellor'`** (VC intentionally has no `NivaranAuthority` row).
  - `require_sama_veda_access` ([sama_veda/dependencies.py](file:///c:/Projects/VYASA/backend/app/modules/sama_veda/dependencies.py#L10-L15)): only wraps `get_current_user` (placeholder—**NOT safe** to protect Ph.D. routes).
  - **Can existing dependencies protect Ph.D. routes?** Yes: `require_atharva_manager`, `require_atharva_assistant_dean`, `require_atharva_dean`, and `require_vice_chancellor` (or thin wrappers in `sama_veda/phd/dependencies.py` that also return the `NivaranAuthority` record and enforce `SubjectCluster` scope for Assistant Deans) safely enforce role boundaries without duplicating auth infrastructure. Note: **Do NOT** use `require_permission(...)` alone for operational Ph.D. actions because `require_permission` ([dependencies.py](file:///c:/Projects/VYASA/backend/app/api/dependencies.py#L262-L263)) automatically grants access to `super_admin`, violating separation of duties (`test_08_super_admin_without_dean_assignment_denied` in [test_dynamic_dean_authority_assignment.py](file:///c:/Projects/VYASA/backend/tests/test_dynamic_dean_authority_assignment.py#L257-L267)).

### Accessible Database Counts (`NEON_DEV`, Read-Only, Zero PII)
- **Core `roles` user-assignment counts:** `super_admin`: 1, `vice_chancellor`: 1, `authority`: 406, `manager`: 168, `administrator`: 92, `applicant`: 776, `sama_content_admin`: 0, `sama_content_editor`: 0, `anudaan_*`: 0.
- **`nivaran_authorities` counts:**
  - `MANAGER`: `19` active
  - `ASSISTANT_DEAN`: `20` active
  - `DEAN`: `4` active, `3` inactive
  - `ASSOCIATE_DEAN`: `3` active, `5` inactive
  - `GUEST_MEMBER`: `1` active

### Remaining Uncertainty
- **BLOCKED — requires credentials or production access:** Live `DIGITALOCEAN_PROD` (`vyasa_n_db`) role and `NivaranAuthority` counts (and confirming whether `AuthorityReconciliationService` reconciled prod to the 15 canonical authorities in [authority_reconciliation_service.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/services/authority_reconciliation_service.py#L41-L181)) could not be queried.

### Required Action Before Implementation
1. Implement `sama_veda/phd/dependencies.py` wrapping `get_current_user` + `NivaranAuthority` role checks (and `vice_chancellor` role check for VC-only read/tracking views if needed), without letting `super_admin` or `sama_content_*` bypass authority checks.
2. Confirm active `MANAGER`, `ASSISTANT_DEAN` (10 clusters), `DEAN`, and `vice_chancellor` user accounts in `DIGITALOCEAN_PROD` prior to production rollout.

---

## 5. Email and Reminder Readiness

**Subsystem Verdict:** **PARTIALLY VERIFIED (Code Verified; Live Worker Execution NOT RUNNING in `NEON_DEV` & Prod Config BLOCKED)**

### Code vs. Actual Configuration Verification
1. **Brevo Provider & `EmailSenderService`:**
   - Implemented in [email_service.py](file:///c:/Projects/VYASA/backend/app/services/notifications/email_service.py#L105-L348) (`BrevoEmailProvider` using `httpx.Client` POST to `https://api.brevo.com/v3/smtp/email` with `api-key` header) and facade `EmailSenderService` ([L488-L602](file:///c:/Projects/VYASA/backend/app/services/notifications/email_service.py#L488-L602)).
   - Validates RFC 5322 recipient format, scrubs keys/secrets via `sanitize_email_error()`, retries `ConnectError` once, and avoids retrying `TimeoutException` to prevent duplicate emails.
   - Accessible `.env` configuration (non-secret flags): `EMAIL_ENABLED=True`, `EMAIL_PROVIDER=brevo`, `BREVO_API_KEY_SET=True`, `EMAIL_ASYNC_DISPATCH=True`, `APPLICATION_TIMEZONE=Asia/Kolkata`.
2. **`EmailOutbox` & `EmailOutboxWorker`:**
   - `EmailOutbox` ([email_outbox.py](file:///c:/Projects/VYASA/backend/app/models/email_outbox.py#L21-L166)) persists `PENDING`/`PROCESSING`/`SENT`/`FAILED` jobs with `attempt_count`, `max_attempts`, `next_attempt_at`, `locked_at`, `locked_by`, and optional FKs to `notifications.id` and `notification_deliveries.id`.
   - `EmailOutboxWorker` ([email_worker.py](file:///c:/Projects/VYASA/backend/app/workers/email_worker.py#L46-L388)) and CLI entry [run_email_worker.py](file:///c:/Projects/VYASA/backend/scripts/run_email_worker.py) claim batches using `SELECT ... FOR UPDATE SKIP LOCKED`, recover abandoned `PROCESSING` jobs (`300s`), and apply exponential backoff + jitter.
3. **Deployment Configuration & Empirical Worker Evidence:**
   - [Dockerfile](file:///c:/Projects/VYASA/Dockerfile#L24) runs **only** `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}` (no supervisor/multi-process launch of `run_email_worker.py`).
   - [render.yaml](file:///c:/Projects/VYASA/render.yaml#L1-L22) (legacy PaaS template) defines **only** `vyasa-backend` (web) and `vyasa-frontend` (static)—**no background worker or cron service**.
   - As documented in [VYASA-n_Deployment_and_Operations.md](file:///c:/Projects/VYASA/VYASA-n_Deployment_and_Operations.md#L19-L22), production runs on DigitalOcean, but **no `.do/app.yaml`, systemd unit, or cron manifest exists in the repository**.
   - **Empirical Evidence (`NEON_DEV`):** Querying `email_outbox` returned **`{"PENDING": 45}` (`0` `SENT`, `0` `FAILED`)**. This proves `EMAIL_ASYNC_DISPATCH=True` **does leave messages pending indefinitely** when `EmailOutboxWorker` is not actively running as a separate process!
4. **Daily Scheduled Task Safety Across Multiple Workers:**
   - Currently, the only in-app scheduler is `_scheduled_activation_worker()` in [main.py](file:///c:/Projects/VYASA/backend/app/main.py#L60-L87), which runs every 60s inside FastAPI's `lifespan` and relies on `with_for_update(skip_locked=True)` in `SamaCmsService.activate_due_certificates()` ([cms_service.py](file:///c:/Projects/VYASA/backend/app/modules/sama_veda/services/cms_service.py#L2062-L2096)).
   - There is **no** Celery, APScheduler, or platform cron job configured in the codebase.
   - If a daily Day-16 Ph.D. reminder scanner runs inside FastAPI `lifespan` across multiple Uvicorn/container replicas, two workers could scan concurrently unless protected by **both** a PostgreSQL transaction/advisory lock (or `FOR UPDATE SKIP LOCKED`) **and** a database unique constraint `(evaluation_id, reminder_date_ist)` in a dedicated reminder log table (`sama_phd_reminder_logs`) evaluated in `Asia/Kolkata` ([timezone.py](file:///c:/Projects/VYASA/backend/app/core/timezone.py#L31-L80)).

### Remaining Uncertainty
- **BLOCKED — requires credentials or production access:** Whether DigitalOcean App Platform / Droplet in live production has a dedicated worker process running `python -m app.workers.email_worker` (`run_email_worker.py`) and valid `BREVO_API_KEY` (`EMAIL_ENABLED=True`).

### Required Action Before Implementation
1. **Verify/Provision `EmailOutboxWorker` in Production:** Confirm (or provision in DO App Platform / systemd) that `python -m app.workers.email_worker` is running continuously in production, or add a supervised/fallback dispatch mechanism; never ship Day-16 reminders assuming `EMAIL_ASYNC_DISPATCH=True` works without a live worker.
2. **Design Idempotent Multi-Worker Reminder Scanner:** Persist every daily reminder attempt in `sama_phd_reminder_logs` with a DB unique constraint `(evaluation_id, reminder_date_ist)` using `today_ist()` (`Asia/Kolkata`), and guard each scan cycle with PostgreSQL `pg_try_advisory_lock` + `SKIP LOCKED`.
3. **Resolve Policy Before Coding Reminders:** Finalize whether a replacement expert's `> 15` calendar-day timer starts from the **original `Thesis Sent Date`** or the **replacement expert's dispatch date** (currently unresolved).

---

## 6. File Storage and Security Readiness

**Subsystem Verdict:** **PARTIALLY VERIFIED (Code Controls Verified; Live Production Spaces Config BLOCKED)**

### Verified Implementation
- **Central Proxy:** `storage_service` ([__init__.py](file:///c:/Projects/VYASA/backend/app/core/storage/__init__.py#L69-L143)) delegates to `LocalStorageProvider` ([local.py](file:///c:/Projects/VYASA/backend/app/core/storage/local.py)) or `SpacesStorageProvider` ([spaces.py](file:///c:/Projects/VYASA/backend/app/core/storage/spaces.py)) based on `settings.STORAGE_PROVIDER`.
- **Fail-Closed Startup Validation:** `Settings.validate_storage_security()` ([config.py](file:///c:/Projects/VYASA/backend/app/core/config.py#L96-L121)) rejects `STORAGE_PROVIDER=spaces` if `SPACES_BUCKET`, `SPACES_ACCESS_KEY_ID`, or `SPACES_SECRET_ACCESS_KEY` is missing, without falling back to ephemeral local disk.
- **Private ACL:** `SpacesStorageProvider.save_file()` ([spaces.py](file:///c:/Projects/VYASA/backend/app/core/storage/spaces.py#L212-L222)) explicitly uploads with **`ACL="private"`** and `copy_file()` preserves `ACL="private"`. Presigned URLs expire in 300s (`generate_presigned_url`), and `get_file_path()` downloads objects atomically into a bounded temp cache (`_cache_dir`) for authenticated streaming via `FileResponse`.
- **Upload Validation & Integrity (`base.py`):**
  - `sanitize_filename()` ([base.py](file:///c:/Projects/VYASA/backend/app/core/storage/base.py#L76-L93)) strips path separators, whitespace, and special characters, capped at 120 chars; providers prepend a random 12-char hex prefix (`stored_filename`).
  - `verify_magic_bytes()` ([base.py](file:///c:/Projects/VYASA/backend/app/core/storage/base.py#L96-L160)) inspects binary signatures for PDF (`%PDF`), PNG, JPEG, WebP, DOCX (`word/`), PPTX (`ppt/`), and UTF-8 TXT.
  - Size limits: `DEFAULT_MAX_UPLOAD_BYTES = 25 MB` ([base.py](file:///c:/Projects/VYASA/backend/app/core/storage/base.py#L48)); callers can set stricter bounds (e.g., 10 MB in Anudaan, 20 MB in NIVARAN).
  - Path traversal prevention in both `_resolve_safe_subfolder` / `_resolve_safe_path_from_key` (`local.py`) and `_validate_storage_key` (`spaces.py`).
  - SHA-256 checksums computed and returned in `StorageResult.sha256_checksum`.
- **Authenticated Download Patterns & Vulnerability Note:**
  - **Good Pattern:** `VcDirectivesService.get_attachment_for_download()` ([vc_directives_service.py](file:///c:/Projects/VYASA/backend/app/services/vc_directives_service.py#L1289-L1329)) enforces participant authorization (`assert_participant_access`), validates `storage_key` prefix (`vc-directives/{conv.id}/`), resolves via `storage_service.get_file_path()`, and streams via `FileResponse`.
  - **Pattern to Avoid:** `GrievanceService.get_document_file_for_download()` ([grievance_service.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/services/grievance_service.py#L627-L640)) checks `if "applicant" in roles ...` rather than a strict positive allowlist.
- **Accessible Config (`NEON_DEV`):** `STORAGE_PROVIDER=local`, `SPACES_BUCKET_SET=False`, `SPACES_KEYS_SET=False`.

### Remaining Uncertainty
- **BLOCKED — requires credentials or production access:** Whether `DIGITALOCEAN_PROD` compute runs with `STORAGE_PROVIDER=spaces` and properly configured `vyasa-n-documents` bucket credentials/CORS/private bucket policy. If production still runs `STORAGE_PROVIDER=local` inside an ephemeral container, uploaded Ph.D. files would be lost on container redeploy.

### Required Action Before Implementation
1. Ensure all Ph.D. document endpoints (committee reviews, dispatch proofs, expert reports, approval proofs, directive attachments) use `storage_service.save_file(...)` under `subfolder=f"sama_veda/phd/{candidate_id}"`, enforce a strict positive-allowlist download guard (`require_phd_operator` + `assert_candidate_jurisdiction`), and **never** call `get_file_url(..., public=True)`.
2. Confirm with DevOps that `STORAGE_PROVIDER=spaces` is enabled in `DIGITALOCEAN_PROD`.

---

## 7. Database and Migration Readiness

**Subsystem Verdict:** **PARTIALLY VERIFIED (Repo & Dev DB Verified; Prod DB BLOCKED)**

### Verified Evidence
- **Driver & Engine:** Synchronous SQLAlchemy 2.x with `psycopg` v3 (`postgresql+psycopg://`), `pool_pre_ping=True`, and PostgreSQL session option `-c timezone=Asia/Kolkata` ([database.py](file:///c:/Projects/VYASA/backend/app/core/database.py#L6-L34)).
- **Current Migration Head & DB Revision:**
  - Latest repository migration: [8b29c54e1039_add_vc_directive_unread_index.py](file:///c:/Projects/VYASA/backend/alembic/versions/8b29c54e1039_add_vc_directive_unread_index.py) (`revision = "8b29c54e1039"`, `down_revision = "8b29c54e1038"`).
  - `python -m alembic heads` output: `8b29c54e1039 (head)` (single linear head, zero branches).
  - Accessible `NEON_DEV` `alembic_version`: `["8b29c54e1039"]` (`103` total tables; `0` `sama_phd_*` tables; `15` existing `sama_*` tables).
- **Production Safety Guard & Deployment Script:**
  - [env.py](file:///c:/Projects/VYASA/backend/alembic/env.py#L56-L60) executes `validate_alembic_target_url()` from [safety_guard.py](file:///c:/Projects/VYASA/backend/tests/safety_guard.py#L80-L150), blocking any migration against `DIGITALOCEAN_PRODUCTION_TARGET` (`vyasa_n_db`) unless `ALLOW_PRODUCTION_MIGRATIONS=1` is explicitly set.
  - [production-migrate.ps1](file:///c:/Projects/VYASA/backend/production-migrate.ps1#L1-L65) interactively validates the exact production host/port/DB, prints `alembic current` and `alembic heads`, requires typing `APPLY`, and runs `alembic upgrade head`.
- **PostgreSQL Constraints & Conventions:**
  - UUID primary keys (`UUID(as_uuid=True)`), `DateTime(timezone=True)` (`TIMESTAMPTZ`), explicit `CheckConstraint`s, partial indexes (`postgresql_where=...`), and `ondelete="RESTRICT"` on evidentiary/audit/historical FKs (see [8b29c54e1032_protect_legal_certificates_and_research_records.py](file:///c:/Projects/VYASA/backend/alembic/versions/8b29c54e1032_protect_legal_certificates_and_research_records.py)).
  - Idempotent migration guards using `sa.inspect(bind)` (`get_table_names()`, `get_indexes()`), as seen in `8b29c54e1039`.
  - All ORM models must be imported into [models/__init__.py](file:///c:/Projects/VYASA/backend/app/models/__init__.py) so `Base.metadata` registers them for Alembic.
- **Namespace Conflict Check:** No existing table uses the `sama_phd_*` prefix. Adding `sama_phd_*` tables with `ondelete="RESTRICT"` FKs to `nivaran_subjects.id`, `nivaran_authorities.id`, and `users.id` creates zero conflicts with existing tables.

### Remaining Uncertainty
- **BLOCKED — requires credentials or production access:** Actual `alembic_version` currently applied on `DIGITALOCEAN_PROD` (`vyasa_n_db`) could not be checked.

### Required Action Before Implementation
1. Verify `alembic current` on `DIGITALOCEAN_PROD` equals `8b29c54e1039` prior to generating or applying the first `sama_phd_*` migration (`down_revision = "8b29c54e1039"`).
2. Follow repo conventions in new migrations: `sa.inspect(bind)` existence checks, `DO $$ ... IF NOT EXISTS` for PostgreSQL enums, `ondelete="RESTRICT"` on candidate/approval/evaluation/document FKs, and full `downgrade()` support.

---

## 8. SAMIKSHA Integration Readiness

**Subsystem Verdict:** **VERIFIED**

### Verified Integration Points
- **Proposed Backend Path (`backend/app/modules/sama_veda/phd/`):**
  - Compatible with existing `sama_veda` layout ([README.md](file:///c:/Projects/VYASA/backend/app/modules/sama_veda/README.md#L9-L14)) and `modules_router` ([modules/__init__.py](file:///c:/Projects/VYASA/backend/app/modules/__init__.py#L8-L14)), which includes `app.modules.sama_veda.router` (`prefix="/modules/sama-veda"` in [sama_veda/router.py](file:///c:/Projects/VYASA/backend/app/modules/sama_veda/router.py#L49)).
  - Registering a sub-router (`prefix="/phd"`) inside `sama_veda/router.py` cleanly yields `/api/modules/sama-veda/phd/*` without modifying `api/router.py` or `main.py`, and keeps all existing public/CMS SAMIKSHA routes untouched.
- **Proposed Frontend Path (`frontend/src/modules/sama-veda/phd/`):**
  - Compatible with `frontend/src/modules/sama-veda/` ([index.ts](file:///c:/Projects/VYASA/frontend/src/modules/sama-veda/index.ts)) and [App.tsx](file:///c:/Projects/VYASA/frontend/src/App.tsx#L346-L535).
  - **CRITICAL ROUTING GUARD RULE:** Existing `/modules/sama-veda` and `/modules/sama-veda/:tab` sit inside `<Route element={<DualModeOutletLayout />}>` ([App.tsx](file:///c:/Projects/VYASA/frontend/src/App.tsx#L364-L374)), which allows unauthenticated guests! Because Ph.D. Process Management is strictly internal, its routes (e.g., `/modules/sama-veda/phd`, `/modules/sama-veda/phd/candidates/:id`, `/modules/sama-veda/phd/approvals`, etc.) **must NOT** be placed inside `DualModeOutletLayout`. They must sit alongside the authenticated workspace routes inside `PersistentWorkspaceOrGuestOutlet` wrapped in `<AuthorityScopedRoute allowedRoles={['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR']}>` (pattern verified in [App.tsx](file:///c:/Projects/VYASA/frontend/src/App.tsx#L490-L534) and [AuthorityScopedRoute.tsx](file:///c:/Projects/VYASA/frontend/src/components/auth/AuthorityScopedRoute.tsx#L66-L175)).
- **Shell & Navigation (`WorkspaceShell`, `UnifiedSidebar`, `navigation.ts`):**
  - [WorkspaceShell.tsx](file:///c:/Projects/VYASA/frontend/src/components/layout/WorkspaceShell.tsx#L22-L143) provides the persistent authenticated header + `UnifiedSidebar` + scrollable canvas.
  - [UnifiedSidebar.tsx](file:///c:/Projects/VYASA/frontend/src/components/layout/UnifiedSidebar.tsx#L136-L154) already tracks `isInsideSamiksha` (`location.pathname.startsWith('/modules/sama-veda')`) to auto-expand the SAMIKSHA accordion.
  - `getSamikshaNavItems(auth)` in [navigation.ts](file:///c:/Projects/VYASA/frontend/src/config/navigation.ts#L431-L499) builds SAMIKSHA sidebar items dynamically from `auth` flags (`isManager`, `isAssistantDean`, `isDean`, `isViceChancellor` are already exposed by [AuthContext.tsx](file:///c:/Projects/VYASA/frontend/src/context/AuthContext.tsx#L22-L25)).
  - Note: Check [UnifiedSidebar.tsx](file:///c:/Projects/VYASA/frontend/src/components/layout/UnifiedSidebar.tsx#L430-L520) / `getSamikshaNavItems` usage so Ph.D. Process Management items render only for authorized authorities and never leak to applicants or guests.

### Remaining Uncertainty
- None on codebase structure. UI design details for the VC e-Office approval tracking field/step and directive thread layout should mirror [AuthorityDirectivesPage.tsx](file:///c:/Projects/VYASA/frontend/src/features/directives/AuthorityDirectivesPage.tsx) and [WorkflowActionModal.tsx](file:///c:/Projects/VYASA/frontend/src/components/common/WorkflowActionModal.tsx).

### Required Action Before Implementation
1. Place frontend Ph.D. routes outside `DualModeOutletLayout`, wrapped in `AuthorityScopedRoute` inside `PersistentWorkspaceOrGuestOutlet`.
2. Add role-gated Ph.D. Process links in `getSamikshaNavItems(auth)` strictly for `MANAGER`, `ASSISTANT_DEAN`, `DEAN` (and read-only/approvals oversight if needed for `VICE_CHANCELLOR`).

---

## 9. Candidate / Supervisor / Research Centre Data Findings

**Subsystem Verdict:** **VERIFIED**

### Findings Across Repository Models
1. **Ph.D. Candidate Master Records:** **None exist.**
   - `ApplicantProfile` (`applicant_profiles`, [applicant_profile.py](file:///c:/Projects/VYASA/backend/app/models/applicant_profile.py#L14-L53)) has `user_id` (`NOT NULL`, `unique=True`, FK → `users.id`), `phd_registration_number` (`unique=True`, `nullable=True`), `university_roll_number`, `department`, `subject_id` (no DB FK), `subject_name`. It exists **only** for scholars who self-registered on VYASA.
   - `StudentMasterRecord` (`nivaran_student_master_records`, [grievance.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/models/grievance.py#L28-L78)) has `student_vyasa_user_id` (`NOT NULL`, FK → `users.id`) and `registration_number_snapshot` (non-unique), created lazily on NIVARAN grievance/SMR usage.
   - Because Business Rule 1 & 2 state **internal system only (no candidate login)** and **Manager creates new candidate records manually**, candidates **cannot** require a `users.id` or `ApplicantProfile`. Requiring `users.id` would break onboarding for candidates without VYASA accounts.
2. **Research Centre Master Records:** **None exist.**
   - `ApplicantProfile.department`, `AnudaanApplication.department_name`, and `ResearchAuthor.department` are all unnormalized `String` columns. `AnudaanApplication.department_id` ([anudaan.py](file:///c:/Projects/VYASA/backend/app/modules/yajur_veda/models/anudaan.py#L134-L138)) explicitly comments: `"Optional department entity identifier if department registry exists"`.
3. **Supervisor / Faculty Master Records:** **None exist.**
   - `AnudaanApplication.supervisor_name` ([anudaan.py](file:///c:/Projects/VYASA/backend/app/modules/yajur_veda/models/anudaan.py#L144-L148)) is a free-text `String(255)`.
   - `ResearchAuthor` (`sama_research_authors`, [author.py](file:///c:/Projects/VYASA/backend/app/modules/sama_veda/models/author.py#L16-L90)) is a publication/Scopus attribution index (`user_id` nullable), synced from `NivaranAuthority` and `ApplicantProfile` by `InstitutionalDirectorySyncService` ([directory_sync_service.py](file:///c:/Projects/VYASA/backend/app/modules/sama_veda/services/directory_sync_service.py#L59-L199)). It lacks supervisor eligibility/capacity/centre attributes and mixes external co-authors and scholars—so it should **not** be overloaded as the supervisor master table (an optional nullable `research_author_id` FK can link them if desired).
4. **Registration Number Uniqueness Mechanisms:**
   - Only `ApplicantProfile.phd_registration_number` has a `unique=True` constraint, and that applies only to self-registered VYASA users.
   - Therefore, the new `sama_phd_candidates` table **must** enforce its own unique constraint/index on `registration_number` (e.g., `uq_sama_phd_candidate_reg_no` normalized/case-insensitive or trimmed) and `enrollment_number` (if applicable).

### Reuse vs. New Entities Decision
- **Reuse:** `nivaran_subjects.id` (`ondelete="RESTRICT"`), `users.id` (`nullable=True` optional link), `applicant_profiles.id` (`nullable=True` optional link).
- **Create New:** `sama_phd_research_centres`, `sama_phd_supervisors`, `sama_phd_candidates` (with unique registration number and mandatory `subject_id` FK to `nivaran_subjects.id`), plus `sama_phd_experts` (per Business Rule 18: manually entered per candidate or reusable directory linked per candidate).

### Remaining Uncertainty
- None on existing schema. Confirm during design whether Manager should manage supervisors/research centres in dedicated master tables with dropdown selection + quick-add, or allow inline creation while onboarding a candidate.

### Required Action Before Implementation
1. Model `sama_phd_candidates` with `vyasa_user_id` / `applicant_profile_id` strictly **nullable** and `subject_id` strictly **non-null FK → `nivaran_subjects.id` (`RESTRICT`)**.
2. Enforce normalized uniqueness on candidate registration number on `sama_phd_candidates` (e.g., unique functional index on `lower(trim(registration_number))`).

---

## 10. Audit and Notification Readiness

**Subsystem Verdict:** **VERIFIED**

### Verified Infrastructure
1. **`CentralAuditService` (`audit_service`):**
   - **Location:** [audit_service.py](file:///c:/Projects/VYASA/backend/app/services/audit_service.py#L72-L306), model `AuditLog` ([audit.py](file:///c:/Projects/VYASA/backend/app/models/audit.py#L10-L76)).
   - Supports `CentralAuditService.log(...)` and `audit_service.log_from_request(...)` with `module="sama_veda"` (already used across [sama_admin_router.py](file:///c:/Projects/VYASA/backend/app/admin/sama_admin_router.py#L260-L270)), redacting sensitive keys (`password`, `token`, `secret`, etc.) and persisting `JSONB` diffs inside the caller's transaction (`commit=False` default) or standalone.
2. **`NotificationEngine` & `NotificationPillarRegistry`:**
   - **Location:** [engine.py](file:///c:/Projects/VYASA/backend/app/services/notifications/engine.py#L43-L241), [registry.py](file:///c:/Projects/VYASA/backend/app/services/notifications/registry.py#L51-L354), [notification.py](file:///c:/Projects/VYASA/backend/app/models/notification.py#L13-L340).
   - **Built-in Pillars:** `NIVARAN`, `VYASA_AI`, `VYASA_CORE`, `VC_DIRECTIVES`.
   - **Safe Registration of `SAMIKSHA_PHD`:** `NotificationPillarRegistry.register_pillar(...)` ([registry.py](file:///c:/Projects/VYASA/backend/app/services/notifications/registry.py#L65-L88)) and `resolve_pillar_for_event(...)` ([L118-L160](file:///c:/Projects/VYASA/backend/app/services/notifications/registry.py#L118-L160)) explicitly preserve any registered pillar ID (`SAMIKSHA_PHD`) without colliding with `NIVARAN` or falling back to `CORE`. `Notification.__init__` ([notification.py](file:///c:/Projects/VYASA/backend/app/models/notification.py#L128-L151)) also preserves explicit non-core `source_pillar` values.
   - **Idempotency:** `NotificationEngine.process_event()` deduplicates on `(Notification.user_id, Notification.event_id)` ([engine.py](file:///c:/Projects/VYASA/backend/app/services/notifications/engine.py#L112-L122)), which supports deterministic daily keys like `phd_report_reminder:{evaluation_id}:{YYYY-MM-DD}`.
   - **Preferences & Templates:** `NotificationTemplate` allows DB overrides per `(source_pillar, event_type)` and `NotificationPreference` checks per-user `in_app_enabled` / `email_enabled` (`engine.py` lines 135-175). Note: If an Assistant Dean opts out of `email_enabled` via `NotificationPreference`, `EmailDeliveryAdapter` returns `SKIPPED`; critical statutory reminders should either bypass opt-out or keep mandatory `IN_APP` + `EMAIL` channels documented.
3. **Independent In-App vs. Email Delivery Tracking:**
   - **Verified:** `NotificationEngine.process_event()` creates **separate** `NotificationDelivery` rows for `channel="IN_APP"` (`SENT`/`SKIPPED`) and `channel="EMAIL"` (`PENDING` when queued to `EmailOutbox`, or `SENT`/`FAILED`/`SKIPPED` when sync) ([engine.py](file:///c:/Projects/VYASA/backend/app/services/notifications/engine.py#L200-L233)).
   - `EmailOutbox.notification_delivery_id` links directly to `NotificationDelivery.id`, and `EmailOutboxWorker.process_single_job()` updates **both** `EmailOutbox.status` and `NotificationDelivery.status` (`SENT`/`FAILED`/`PENDING`) upon dispatch ([email_worker.py](file:///c:/Projects/VYASA/backend/app/workers/email_worker.py#L265-L325)).
   - Note: Because `EmailDeliveryAdapter._render_email_content()` ([adapters.py](file:///c:/Projects/VYASA/backend/app/services/notifications/adapters.py#L204-L312)) formats rich custom HTML only for specific `event_type`s and uses a generic `render_email_layout()` fallback for all others, adding dedicated Ph.D. reminder/directive builders in `email_templates.py` and wiring them in `_render_email_content()` is clean and straightforward.

### Remaining Uncertainty
- None in code. Note that `Notification.event_id` has a non-unique index (`index=True`, not `unique=True` in [notification.py](file:///c:/Projects/VYASA/backend/app/models/notification.py#L40-L45)), so race-safe deduplication under concurrent workers still requires the DB unique constraint on `sama_phd_reminder_logs`.

### Required Action Before Implementation
1. Register `"SAMIKSHA_PHD"` in `NotificationPillarRegistry._bootstrap_builtin_pillars()` for Step 1 approvals, Dean directives/responses, and Day-16 Assistant Dean overdue reminders.
2. Add dedicated Ph.D. email template builders in `email_templates.py` + `EmailDeliveryAdapter._render_email_content()` so reminder emails display candidate registration number, subject, thesis sent date, days pending, and direct portal link.

---

## 11. Risks and Blockers

| Severity | Risk / Blocker | Evidence | Mitigation / Action Required |
| :--- | :--- | :--- | :--- |
| **BLOCKER (Operational)** | **EmailOutboxWorker not running in accessible env; production worker status unverified** | `NEON_DEV` `email_outbox` has `45` `PENDING` / `0` `SENT`; `Dockerfile` & `render.yaml` do not launch `run_email_worker.py`. | Confirm or deploy `python -m app.workers.email_worker` in DigitalOcean before enabling Day-16 email reminders. |
| **BLOCKER (Policy)** | **Unresolved replacement-expert reminder timer baseline** | Confirmed open policy in requirements. | Obtain decision: does `> 15` calendar days for a replacement expert count from original `Thesis Sent Date` or replacement dispatch date? Do not hardcode either until decided. |
| **HIGH (Data / Auth)** | **Inactive `User` accounts behind active `NivaranAuthority` Assistant Deans** | `NEON_DEV` has 6/10 active Subject Clusters whose Assistant Dean has `users.is_active = False`; `resolve_subject_route()` ignores `User.is_active`. | Update Ph.D. routing/reminder resolution to check `User.is_active == True` and `not User.is_deleted`; verify & activate production authority `User` records. |
| **HIGH (Routing)** | **Multiple active `DEAN` rows + unordered `.first()`** | `NEON_DEV` has `4` active `DEAN`s; `resolve_dean_route()` uses `.scalars().first()` without `ORDER BY`. | Authorize *any* active `DEAN` on endpoints/UI and notify all active Deans (or add deterministic `ORDER BY` + single-Dean governance check). |
| **HIGH (Deployment)** | **Production DB & Spaces credentials inaccessible (`BLOCKED`)** | `NEON_DEV` uses `STORAGE_PROVIDER=local` (`SPACES_*` unset); `DIGITALOCEAN_PROD` DB/App Platform inaccessible. | Verify `alembic current == 8b29c54e1039`, `STORAGE_PROVIDER=spaces`, and active authority counts on `DIGITALOCEAN_PROD` with project owner/DevOps. |
| **MEDIUM (Concurrency)** | **Multi-worker duplicate reminder sends** | `main.py` lifespan `asyncio` loop runs per web process; `Notification.event_id` lacks a DB unique constraint. | Enforce DB unique constraint `(evaluation_id, reminder_date_ist)` in `sama_phd_reminder_logs` + PostgreSQL advisory lock / `SKIP LOCKED`. |
| **MEDIUM (Security)** | **SAMIKSHA dual-mode guest shell & `require_sama_veda_access` placeholder** | `DualModeOutletLayout` allows guests; `require_sama_veda_access` only checks `get_current_user`. | Keep Ph.D. routes strictly outside `DualModeOutletLayout` and build dedicated `NivaranAuthority`-scoped dependencies in `sama_veda/phd/dependencies.py`. |
| **LOW (Schema)** | **One-to-One `SubjectCluster.assistant_dean_id` constraint** | `unique=True` in `nivaran_subject_clusters`. | Keep as-is unless university later needs one Assistant Dean covering multiple clusters. |

---

## 12. Recommended Architecture Decisions

1. **Module Placement:** Implement backend under `backend/app/modules/sama_veda/phd/` (mounted on `sama_veda/router.py` at `/phd` → `/api/modules/sama-veda/phd/*`) and frontend under `frontend/src/modules/sama-veda/phd/` (registered in `App.tsx` under `PersistentWorkspaceOrGuestOutlet` with `AuthorityScopedRoute`, never `DualModeOutletLayout`).
2. **Reuse Super Admin Subject Mapping Dynamically:**
   - Candidate records store a mandatory `subject_id` FK (`nivaran_subjects.id`, `ondelete="RESTRICT"`) + `subject_name_snapshot` and `subject_cluster_id_snapshot`.
   - Relevant **Assistant Dean** is resolved dynamically via `Subject → SubjectCluster.assistant_dean_id → NivaranAuthority` (verifying `Subject.is_active`, `SubjectCluster.is_active`, `NivaranAuthority.is_active`, and `User.is_active`, `not User.is_deleted`).
   - Historical snapshots (`authority_id`, `name_snapshot`, `email_snapshot`) are stored on approval actions, directives, and `sama_phd_reminder_logs`.
3. **Strict Business-Rule State Machine & Roles:**
   - **Internal only:** No `applicant` role access, no candidate login, no candidate dashboard, no Excel migration.
   - **Step 1 (`Manager → Dean → VC`):** Manager creates candidate + uploads Step 1 dossier → submits for Dean review/approval → Dean approves (or returns/rejects) → Manager/Dean records VC e-Office approval status, reference/date, and uploaded approval proof (`e-Office` tracked manually; no external API assumed). Assistant Dean is **not** a mandatory Step 1 approver.
   - **Step 2 (`Thesis Sent Date` → 3 Experts → Reports → VIVA Selection → Closure):**
     - Begins when Manager records `thesis_sent_date` (plus dispatch proof document) and assigns 3 manual experts (`panel_slot` 1..3 + `is_active` / `replaced_at` / `replaced_reason` / `replaced_by_expert_id` so replacement preserves full history).
     - Each expert report is tracked individually (`report_status`, `report_received_at`, `report_recommendation`, `report_document_id`).
     - **Daily Reminder Job (`Asia/Kolkata`):** Runs periodically (and safe across multiple workers via `pg_try_advisory_lock` + unique `(evaluation_id, reminder_date_ist)` in `sama_phd_reminder_logs`). When a pending expert evaluation exceeds strictly `15` calendar days (`today_ist() - baseline_date_ist > 15`, first firing on **Day 16**, then daily until report received), sends notification + Brevo email **strictly to the candidate's dynamically resolved active Assistant Dean** via `NotificationEngine` (`SAMIKSHA_PHD` pillar). *Baseline date field (`thesis_sent_date` vs replacement `dispatched_at`) must be finalized before implementing the Step 2 reminder query.*
     - Once all 3 active expert reports are received, Manager/Authority selects 1 of those 3 experts for VIVA and records the `viva_date`; saving the VIVA schedule transitions the case to `VIVA_SCHEDULED` / `CLOSED` (conducting VIVA is out of scope).
   - **Dean ↔ Assistant Dean Directives:** Dedicated `sama_phd_directives` & `sama_phd_directive_messages` linked to `candidate_id`, allowing Dean to initiate formal directives to the candidate's resolved Assistant Dean, Assistant Dean to respond (with optional attachment), and Dean to review and close the directive.
4. **Private Document Vault:** Store all uploads through `storage_service.save_file(...)` (private ACL, magic-byte validation, SHA-256) with `sama_phd_documents` metadata and version tracking, served exclusively through jurisdiction-checked `FileResponse` endpoints.

---

## 13. Final Implementation Readiness Verdict

### Verdict: **READY WITH CONDITIONS**

The VYASAᴺ codebase provides a verified, cohesive foundation for building the internal Ph.D. Process Management System inside **SAMIKSHA** without duplicating authentication, subject mapping, file storage, audit logging, or notification infrastructure.

**Conditions Required Before / During Implementation:**
1. **Before Step 2 Reminder Coding:** Finalize the unresolved policy on whether a replaced expert's `> 15` calendar-day timer uses the original `Thesis Sent Date` or the replacement expert's dispatch date.
2. **During Step 1/2 Implementation:** Enforce `User.is_active == True` and `not User.is_deleted` when resolving Assistant Deans and Deans (fixing the silent-skip gap observed in `NEON_DEV`), and handle multiple active `DEAN` rows deterministically.
3. **Before Staging / Production Go-Live (DevOps / Prod Access Required):**
   - Confirm `alembic current` on `DIGITALOCEAN_PROD` (`vyasa_n_db`) is at `8b29c54e1039`.
   - Confirm `EmailOutboxWorker` (`python -m app.workers.email_worker`) is running as a live process in production (resolving the `PENDING`-queue blockage observed in `NEON_DEV`).
   - Confirm `STORAGE_PROVIDER=spaces` (`ACL="private"`) and `EMAIL_ENABLED=True` (`BREVO_API_KEY`) are active in `DIGITALOCEAN_PROD`.
   - Confirm all 10 Subject Cluster Assistant Deans, active Manager(s), and Dean have `NivaranAuthority.is_active = True` **and** `User.is_active = True` in `DIGITALOCEAN_PROD`.
