# VYASAᴺ — VC Executive Command Centre
## Phase 1: Deep Codebase Audit & Technical Implementation Blueprint

**Document Status:** Phase 1 Complete; Phase 2A Implemented & Verified
**Target Role:** Vice Chancellor (`vice_chancellor`) — Supreme Executive Authority  
**Codebase Audited:** `c:\Projects\VYASA` (`backend/`, `frontend/`, `packages/ui/`)  
**Audit Date:** 2026-12-02

---

## Executive Summary

VYASAᴺ is a modular monolith built on **FastAPI + SQLAlchemy 2.x + PostgreSQL (Alembic)** on the backend and **React 19 + TypeScript + Vite 8 + `@vyasa/ui`** on the frontend.

A thorough inspection of the repository reveals that **significant foundational infrastructure already exists** and can be reused safely without rebuilding modules or introducing parallel systems:
- **Multi-Pillar Executive Reporting (`CentralExecutiveReportService`)** with ReportLab PDF synthesis, vector charts, SHA-256 archival, and 4 operational providers (`atharva_veda_nivaran`, `sama_veda_samiksha`, `yajur_veda_anudaan`, `knowledge_centre`) plus `PlannedPillarNotice` handling for `rig_veda` is already implemented in `backend/app/services/reporting/` and backed by `vyasa_executive_reports`.
- **Single-Process WebSocket Chat (`CommitteeChatConnectionManager`)** with 60-second single-use tickets, `Sec-WebSocket-Protocol` fallback, sliding-window rate limiting, and room isolation is already proven in `backend/app/modules/atharva_veda/nivaran/services/committee_chat_ws.py`.
- **Centralized Storage (`storage_service`)** with magic-byte validation, filename sanitization, path-traversal protection, local atomic writes, and DigitalOcean Spaces (`boto3` S3v4) support is already implemented in `backend/app/core/storage/`.
- **Unified Notification & Durable Email Outbox (`NotificationEngine` + `EmailOutboxWorker`)** is already implemented across `notifications`, `notification_preferences`, `notification_deliveries`, and `email_outbox`.
- **Preliminary VC Hooks Already Exist in Partial Form**: `require_executive_dean` (`backend/app/api/dependencies.py:267`), SAMA certificate dual-signing (`backend/app/admin/sama_admin_router.py:2136-2144`), `AuthoritySecurityEmailService.AUTHORITY_ROLES` (`backend/app/services/notifications/security_email_service.py:46`), and frontend labels (`UnifiedSidebar.tsx:77`, `navigation.ts:253,577`, `language.ts:79`) already check for `"vice_chancellor"` / `"vc"`, even though no `vice_chancellor` role is seeded in `seed_service.py` yet.

**Critical Gaps Identified:**
1. **No `login_id` field on `users`** (`User` only has `email`, and `POST /api/auth/login` only queries `User.email`).
2. **No `vice_chancellor` role or VC permission set seeded** in `INITIAL_ROLES` / `INITIAL_PERMISSIONS`, and no Super Admin UI/API to create, disable, reactivate, or reset VC credentials.
3. **No JWT session revocation (`token_version`)** to immediately invalidate active sessions upon credential reset or suspension.
4. **No direct VC-to-authority two-way messaging/directive subsystem** (`vc_directive_conversations`, `vc_directive_messages`, `vc_directive_attachments`).
5. **No cross-pillar Global Search API**, no cross-pillar **Authority Directory** endpoint/UI for executive/non-admin users, no unified **Document Centre** index (and no download endpoint for `yajur_anudaan_documents`), and no VC-scoped **Audit Log** or **Performance Analytics** endpoints.
6. **Super Admin User/Role/Permission management UI** is missing in `frontend/src/admin/` despite backend `/api/users`, `/api/roles`, `/api/permissions` existing.

---

## 1. Existing Architecture Overview

### 1.1 High-Level Stack & Deployment Topology

| Layer | Technology / Implementation | Verified Source Files |
| :--- | :--- | :--- |
| **Backend Framework** | FastAPI (`>=0.115.0`), Uvicorn (`>=0.30.0`), Pydantic v2 | `backend/app/main.py`, `backend/pyproject.toml`, `backend/requirements.txt` |
| **ORM & Database** | SQLAlchemy 2.x (`psycopg` v3), PostgreSQL, Alembic (38 migrations) | `backend/app/core/database.py`, `backend/alembic/versions/` |
| **Background Workers** | Standalone `EmailOutboxWorker` (`SELECT ... FOR UPDATE SKIP LOCKED`); lifespan 60s `asyncio` task for SAMA certificates; FastAPI `BackgroundTasks` for Knowledge Centre RAG ingestion | `backend/app/workers/email_worker.py`, `backend/app/main.py:59-87`, `backend/app/modules/knowledge_centre/router.py` |
| **Storage Backend** | Pluggable `StorageServiceProxy` (`local` atomic FS or `spaces` via `boto3` S3v4) | `backend/app/core/storage/__init__.py`, `local.py`, `spaces.py`, `base.py` |
| **PDF & Charts (Backend)** | ReportLab `5.0.1` (`SimpleDocTemplate` + custom two-pass `canvas.Canvas` + vector `Drawing` charts) | `backend/requirements.txt:76`, `backend/app/services/reporting/pdf_builder.py`, `chart_renderer.py` |
| **Frontend Stack** | React `19.2.8`, React Router DOM `7.18.4`, TypeScript `5.7.3`, Vite `8.3.0` | `frontend/package.json`, `frontend/vite.config.ts`, `frontend/src/App.tsx` |
| **UI & Design System** | Internal workspace package `@vyasa/ui` (`packages/ui/src`), custom inline SVG icons (`AppIcon`), custom SVG charts, native `<iframe>` PDF preview (zero external UI/chart/icon libraries) | `packages/ui/src/tokens/`, `packages/ui/src/components/`, `packages/ui/src/branding/` |
| **Container / Hosting** | Single-process `uvicorn app.main:app` Docker container + Render blueprint (`vyasa-backend` web service + `vyasa-frontend` static site) | `Dockerfile`, `render.yaml` |

```mermaid
flowchart TB
    FE["Frontend SPA (React 19 + @vyasa/ui)<br/>REST fetch + WebSocket (Committee Chat)"]
    API["FastAPI Modular Monolith (/api)<br/>backend/app/main.py"]
    AUTH["Core Auth, RBAC & 2FA<br/>/api/auth, /api/users, /api/roles"]
    MODS["Veda Modules<br/>Rig | Yajur (ANUDAAN) | Sama (SAMIKSHA) | Atharva (NIVARAN)"]
    KC["AI Knowledge Centre & PhD RAG<br/>/api/v1/assistant, /api/public/phd-admission"]
    RPT["Central Executive Reporting<br/>/api/dean/reports (4 Pillar Providers)"]
    NOTIF["NotificationEngine + EmailOutbox"]
    DB[(PostgreSQL + Alembic)]
    STG["StorageServiceProxy<br/>(Local FS / DO Spaces S3)"]
    WRK["Standalone EmailOutboxWorker"]

    FE -->|"HTTPS JSON / FileResponse / WSS"| API
    API --> AUTH & MODS & KC & RPT & NOTIF
    AUTH & MODS & KC & RPT & NOTIF --> DB
    MODS & KC & RPT --> STG
    WRK -->|"SKIP LOCKED poll"| DB
```

### 1.2 API Mounting Structure (`backend/app/main.py` & `backend/app/api/router.py`)
`app.main` mounts `api_router` at `settings.API_PREFIX` (`/api`, `backend/app/core/config.py:18`):
- `/api/auth/*` (`backend/app/api/routes/auth.py`)
- `/api/applicant/*` (`backend/app/api/routes/applicant.py`)
- `/api/users/*`, `/api/roles/*`, `/api/permissions/*` (`users.py`, `roles.py`, `permissions.py`)
- `/api/pillars/*` (`pillars.py`)
- `/api/notifications/*` (`notifications.py`)
- `/api/dean/reports/*` (`executive_reports.py`)
- `/api/health`, `/api/public/visitor-*`, `/api/public/phd-admission/*`
- `/api/modules/rig-veda/*`, `/api/modules/yajur-veda/*`, `/api/modules/sama-veda/*`, `/api/modules/atharva-veda/nivaran/*` (`backend/app/modules/__init__.py`)
- `/api/admin/*` (`backend/app/admin/router.py`, mounting `/atharva`, `/sama`, `/anudaan`, `/knowledge-centre`, `/audit-logs`)
- `/api/v1/admin/knowledge-centre/*` and `/api/v1/assistant/*`
- `/api/watchdog/metrics` (`backend/app/watchdog/router.py`)

---

## 2. Existing Authentication and RBAC Analysis

### 2.1 Identity Model & Two-Layer Role Separation
VYASA enforces a strict separation between **Platform Identity (`users`, `roles`, `permissions`)** and **Pillar Domain Authority (`nivaran_authorities`)**:
- **`users` (`backend/app/models/user.py:17-140`)**: `id` (UUID PK), `email` (unique, indexed — **no `login_id` or `username` column exists**), `password_hash`, `first_name`, `last_name`, `phone`, `is_active`, `is_verified`, `must_change_password`, `is_deleted`, `deleted_at`, `deleted_by_user_id`, `deletion_reason`, `suspended_at`, `suspended_by_user_id`, `suspension_reason`, `created_at`, `updated_at`.
- **`roles` & `user_roles` (`backend/app/models/role.py`)**: `id`, `name` (unique, indexed), `description`, `is_system`.
- **`permissions` & `role_permissions` (`backend/app/models/permission.py`)**: `id`, `name` (`resource:action`), `description`, `resource`, `action`.
- **`nivaran_authorities` (`backend/app/modules/atharva_veda/nivaran/models/authority.py:11-71`)**: `id`, `vyasa_user_id` (unique FK `users.id`), `role` (`NivaranRole`: `APPLICANT`, `MANAGER`, `ASSISTANT_DEAN`, `ASSOCIATE_DEAN`, `DEAN`, `GUEST_MEMBER`), `name_snapshot`, `email_snapshot`, `designation`, `department`, `is_active`.

### 2.2 Seeded Roles & Permissions (`backend/app/services/seed_service.py:11-153`)
`seed_all(db)` runs idempotently on FastAPI startup (`main.py:32-37`), seeding **9 system roles** and **23 permissions**:
- **`super_admin`**: All 23 permissions.
- **`administrator`**: All permissions except `sama:certificate:revoke`.
- **`authority`**: `pillars:read`, `governance:access`, `governance:review`, `applications:read`, `notifications:read`. *(Assigned automatically when provisioning any `NivaranAuthority` via `AdminConfigService._ensure_user_platform_authority_roles`, plus `"manager"` for `NivaranRole.MANAGER`.)*
- **`sama_content_admin`** / **`sama_content_editor`**: Granular `sama:*` permissions.
- **`anudaan_admin`** / **`anudaan_finance_officer`** / **`anudaan_gallery_editor`**: Granular `anudaan:*` permissions.
- **`applicant`**: `pillars:read`, `applications:submit`, `applications:read`, `notifications:read`.

> **Important Observation:** `vice_chancellor` is **not** currently in `INITIAL_ROLES`, yet `require_executive_dean` (`dependencies.py:267`), `sama_admin_router.py:2137`, `AuthoritySecurityEmailService.AUTHORITY_ROLES` (`security_email_service.py:46`), and frontend components (`UnifiedSidebar.tsx:77`, `PageHeader.tsx:51`, `navigation.ts:253,577`) already check for `"vice_chancellor"` / `"vc"`.

### 2.3 Password Hashing, JWT, Session Handling & Rate Limiting
- **Password Hashing (`backend/app/core/security.py:48-85`)**: PBKDF2-HMAC-SHA256 (`100_000` iterations, 16-byte random hex salt), constant-time verification via `hmac.compare_digest`. Temporary passwords generated via `generate_temporary_password(16)` using `secrets`.
- **JWT Sessions (`security.py:88-129`, `config.py:62-67`)**: HS256 JWT with `sub`, `email`, `roles`, `authority_role`, `exp` (60 min default), `iat`, `iss` (`vyasa-core-backend`).
  - **Gap:** There is **no `/logout` endpoint**, **no `jti` blacklist**, and **no `token_version` claim**. `get_current_user` (`dependencies.py:87-159`) re-queries `users` on every request and rejects `is_active=False`, `is_deleted=True`, or `must_change_password=True`, which blocks deactivated users—but resetting a user's password alone does **not** invalidate already-issued JWTs until their 60-minute `exp` elapses.
- **2FA / TOTP (`backend/app/api/routes/auth.py:327-393`, `backend/app/services/two_factor_service.py:32-55`)**:
  - `TwoFactorService.is_2fa_mandatory_for_user(user, db)` returns `True` if `user.roles` contains `"super_admin"` or `"authority"`, OR if `nivaran_authorities` has an active row for `user.id`.
  - Secrets are encrypted at rest with `Fernet` / `MultiFernet` (`TOTP_ENCRYPTION_KEY`, `TOTP_FALLBACK_ENCRYPTION_KEYS`). Replay protection tracks monotonic timestep + SHA-256 hash.
  - **Crucial for VC Requirement:** `vice_chancellor` is **not** in `is_2fa_mandatory_for_user()`. As long as the VC user does NOT hold `"authority"`, `"super_admin"`, or an active `NivaranAuthority` row—and we add an explicit `vice_chancellor` exemption guard—VC login will naturally bypass TOTP.
- **Login Rate Limiting (`TwoFactorService.is_rate_limited`, `two_factor_service.py:568-599`)**: DB-backed via `two_factor_attempts`; locks out `user_identifier` for `FAILED_LOGIN_LOCKOUT_MINUTES` (15m) after `MAX_FAILED_LOGIN_ATTEMPTS` (5) consecutive failures.

### 2.4 Super Admin Account Management
- Super Admin (`sadmin@csjmu.ac.in`) is provisioned and reset exclusively via CLI scripts (`backend/scripts/setup_super_admin.py`, `promote_super_admin.py`, `reset_super_admin_password.py`) with database-name confirmation and mandatory `AuditLog` entries (`module="governance_identity"`).
- Super Admin manages `User` accounts via `GET/POST /api/users` (`backend/app/api/routes/users.py` — note: **no `PATCH /api/users/{id}` or credential-reset endpoint exists on `/api/users`**), `NivaranAuthority` accounts via `/api/admin/atharva/authorities/*` (`atharva_admin_router.py`), and `Applicant` accounts via `/api/admin/atharva/applicants/*`.

### 2.5 Frontend Route Guards & `AuthContext`
- **`AuthContext` (`frontend/src/context/AuthContext.tsx`)**: Stores `vyasa_access_token` in `localStorage`, hydrates via `/auth/me`, exposes `isSuperAdmin`, `isAdmin` (strictly `isSuperAdmin`), `isAuthority`, `authorityRole`, `isDean`, `isAssociateDean`, `isAssistantDean`, `isManager`, `isApplicant`. (**No `isViceChancellor` boolean exists yet.**)
- **Guards (`frontend/src/components/auth/`)**: `AuthenticatedRoute`, `ApplicantRoute`, `AuthorityRoute`, `ManagerRoute`, `AuthorityScopedRoute`, `AdminRoute`.

---

## 3. Existing Dean Routing Architecture & Governance Boundary

### 3.1 Complete Inventory of Routing, Transfer, Escalation & Forwarding Entry Points

Every live case-routing and configuration-transfer entry point across the entire backend was audited:

| # | Flow / Action | Exact Endpoint(s) | Guard / Auth Check | Service & Engine | DB Tables Mutated |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | **Stage-1 Manager Triage & Assignment** | `POST /api/modules/atharva-veda/nivaran/manager/grievances/{grievance_id}/review` (`nivaran/router.py:795`) | `require_atharva_manager` (`NivaranAuthority.role == MANAGER`) | `ManagerReviewService.review_and_assign_grievance` -> `DynamicRoutingEngine.resolve_subject_route` (`routing_service.py:28`) | `nivaran_grievances`, `nivaran_assignments`, `nivaran_grievance_status_history`, `audit_logs`, `notifications` |
| 2 | **Manager Routing Preview** | `GET /api/modules/atharva-veda/nivaran/manager/grievances/{grievance_id}/preview-routing` (`nivaran/router.py:773`) | `require_atharva_manager` | `ManagerReviewService.preview_routing` -> `resolve_subject_route` | None (read-only) |
| 3 | **Stage-2 Assistant Dean Forwarding** | `POST .../assistant-dean/grievances/{id}/forward` (`:1124`)<br/>`POST .../assignments/{id}` (`:1166`)<br/>`POST .../grievances/{id}/escalate` (when `ASSISTANT_DEAN`, `:2575`) | `require_atharva_assistant_dean` or `ASSISTANT_DEAN` + active `Assignment` check (`assistant_dean_service.py:438`) | `AssistantDeanService.forward_grievance` -> `DynamicRoutingEngine.resolve_category_route` (`routing_service.py:65`) | `nivaran_assignments`, `nivaran_forwarding_confirmations`, `nivaran_grievances`, `nivaran_grievance_status_history`, `audit_logs`, `notifications` |
| 4 | **Stage-3 Associate Dean Escalation to Dean** | `POST .../associate-dean/grievances/{id}/forward` (`:2421`)<br/>`POST .../associate-dean/grievances/{id}/escalate` (`:2463`)<br/>`POST .../grievances/{id}/escalate` (when `ASSOCIATE_DEAN`, `:2575`) | `require_atharva_associate_dean` or `ASSOCIATE_DEAN` + active `Assignment` check (`associate_dean_service.py:514`) | `AssociateDeanService.forward_grievance` -> `DynamicRoutingEngine.resolve_dean_route` (`routing_service.py:133`) | `nivaran_assignments`, `nivaran_forwarding_confirmations`, `nivaran_grievances` (`status=ESCALATED`), `nivaran_grievance_status_history`, `audit_logs`, `notifications` |
| 5 | **Committee Formation Requests** | `POST .../assistant-dean/grievances/{id}/committee-requests` (`:1363`)<br/>`POST .../associate-dean/grievances/{id}/request-committee` (`:2532`)<br/>`POST .../committees/requests/{id}` (`:1407`) | Active `ASSISTANT_DEAN` or `ASSOCIATE_DEAN` (`DEAN` explicitly forbidden from requesting) | `CommitteeService.submit_request` (`committee_service.py:156`) | `nivaran_committee_creation_requests`, `audit_logs`, `notifications` |
| 6 | **Committee Review & Direct Formation** | `POST .../committees/requests/{request_id}/review` (`:1466`)<br/>`POST .../committees/direct` (`:1510`) | `require_can_review_committee_request` / `require_can_form_committee` (`ASSOCIATE_DEAN` or `DEAN`) | `CommitteeService.review_request`, `form_committee_direct` (`committee_service.py:350,471`) | `nivaran_committee_creation_requests`, `nivaran_grievance_committees`, `nivaran_committee_members`, `audit_logs`, `notifications` |
| 7 | **Admin Cluster/Category Mapping Transfer** | `POST /api/admin/atharva/authorities/{authority_id}/transfer` (`atharva_admin_router.py:269`) | `require_super_admin_user` | `AdminConfigService.transfer_authority_assignments` (`admin_config_service.py:566`) | `nivaran_subject_clusters`, `nivaran_grievance_clusters`, `nivaran_categories`, `audit_logs` *(does NOT touch live grievances)* |
| 8 | **Admin Routing Rule Updates & Simulation** | `PATCH /api/admin/atharva/subject-clusters/{id}/assistant-dean`<br/>`PATCH .../subjects/{id}/cluster`<br/>`PATCH .../grievance-clusters/{id}/associate-dean`<br/>`PATCH .../categories/{id}/routing`<br/>`POST .../routing/simulate` | `require_super_admin_user` | `AdminConfigService` | Taxonomy tables + `audit_logs` *(does NOT touch live grievances)* |
| 9 | **SAMA Certificate Dual-Authority Forwarding** | `POST /api/admin/sama/certificates/bulk-submit-dean` (`:2220`)<br/>`POST .../bulk-forward-vc` (`:2252`)<br/>`POST .../certificates/{id}/approve` (`:1673`)<br/>`POST .../bulk-approve` (`:2284`) | `require_super_admin_user` (for submit/forward); `_check_authority_permission` (`DEAN_RD` vs `VICE_CHANCELLOR`) for approve | `SamaCmsService` | `sama_felicitation_certificates`, `sama_certificate_approvals`, `audit_logs` |

**Dormant / Unwired Tables:** `nivaran_escalations`, `nivaran_dean_reopen_reviews`, `nivaran_approval_requests`, and `nivaran_approval_actions` exist as SQLAlchemy models (`nivaran/models/routing.py`, `dean_reopen.py`, `approval.py`) with **no active router endpoints or services**.

### 3.2 Dean Privileges & Ensuring Dean-Exclusive Routing
- `require_atharva_dean` (`backend/app/modules/atharva_veda/nivaran/dependencies.py:208-272`) strictly requires an active `NivaranAuthority` row with `role == NivaranRole.DEAN`. It rejects `super_admin`, `authority`, and `vice_chancellor` roles if they do not hold an active `DEAN` appointment.
- **Note on Missing Live Dean Reassignment Endpoint:** Currently, `require_atharva_dean` gates `/dean/dashboard`, `/dean/dashboard/cases`, `/dean/cases`, and `/dean/reports/*`, plus committee dissolution/direct formation and institution-wide read access. Neither Dean nor any role currently has a direct ad-hoc "reassign live grievance across authorities" endpoint (`POST /grievances/{id}/resolve` rejects roles other than `ASSISTANT_DEAN` and `ASSOCIATE_DEAN`). If Dean-exclusive ad-hoc live case routing/transfer is implemented in the future, it **must** be guarded exclusively by `require_atharva_dean` (never `require_vice_chancellor` or `require_executive_dean`).
- **Governance Guarantee for VC:**
  1. VC must **never** be assigned a `NivaranAuthority` record or the generic `authority` / `super_admin` roles.
  2. VC endpoints must never import or invoke `DynamicRoutingEngine`, `ManagerReviewService`, `AssistantDeanService`, `AssociateDeanService`, `AdminConfigService.transfer_authority_assignments`, or write to `nivaran_grievances` / `nivaran_assignments` / `nivaran_forwarding_confirmations`.
  3. VC Directives (`vc_directive_conversations`, `vc_directive_messages`) remain strictly communication/directive records with **zero foreign keys or automated state triggers** on `nivaran_grievances`, `nivaran_assignments`, or `yajur_anudaan_applications`.
  4. `require_executive_dean` (`app/api/dependencies.py:235`) currently allows `vice_chancellor` for `/api/dean/reports*` (reporting only). We must **never** reuse `require_executive_dean` for any Dean routing or case-mutation endpoint.

---

## 4. Pillar-Wise Data and API Inventory

| Pillar / Subsystem | Status | Backend Files | DB Tables | Primary API Prefixes & Endpoints |
| :--- | :--- | :--- | :--- | :--- |
| **Core Platform** | **Implemented** | `app/api/routes/{auth,users,roles,permissions,applicant,pillars,notifications,visitor,executive_reports}.py`, `app/admin/router.py`, `app/watchdog/` | `users`, `roles`, `permissions`, `user_roles`, `role_permissions`, `applicant_profiles`, `module_registry`, `audit_logs`, `system_settings`, `user_two_factor_auth`, `two_factor_recovery_codes`, `authentication_challenges`, `two_factor_attempts`, `notifications`, `notification_preferences`, `notification_templates`, `notification_deliveries`, `email_outbox`, `public_visitors`, `public_daily_visits`, `vyasa_executive_reports` (**21 tables**) | `/api/auth/*`, `/api/users/*`, `/api/roles/*`, `/api/permissions/*`, `/api/applicant/profile`, `/api/pillars/*`, `/api/notifications/*`, `/api/dean/reports/*`, `/api/admin/{status,modules,audit-logs}`, `/api/public/visitor-*`, `/api/watchdog/metrics` |
| **Rig Veda** | **Placeholder / Planned** | `app/modules/rig_veda/{router,dependencies}.py`, `{models,schemas,services}/__init__.py`; `frontend/src/modules/rig-veda/` | **0 tables** (`rig_*` reserved) | `GET /api/modules/rig-veda/status` (returns `status="planned"`, `is_enabled=False`) |
| **Sama Veda (SAMIKSHA)** | **Fully Implemented** *(except `FellowshipScheme` lacks admin CRUD UI/routes; `README.md` stub text)* | `app/modules/sama_veda/{router,dependencies}.py`, `models/*`, `services/{cms,analytics,researcher_discovery,legacy_recovery,certificate_pdf,certificate_download,import,directory_sync}_service.py`, `app/admin/sama_admin_router.py` | `sama_research_authors`, `sama_research_bulletins`, `sama_research_publications`, `sama_publication_authors`, `sama_cam_ai_projects`, `sama_fellowship_schemes`, `sama_researcher_spotlights`, `sama_certificate_templates`, `sama_certificate_signatories`, `sama_felicitation_certificates`, `sama_certificate_authors`, `sama_certificate_approvals`, `sama_certificate_verification_events`, `sama_legacy_certificate_registry`, `sama_import_batches` (**15 tables**) | Public/Module: `/api/modules/sama-veda/{status,analytics/overview,publications,bulletins,cam-projects,spotlights,fellowships,authors,certificates/*}`<br/>Admin: `/api/admin/sama/{publications,authors,bulletins,cam-projects,certificates,templates,signatories,spotlights,import}/*` |
| **Yajur Veda (ANUDAAN)** | **Partial** *(Intake, tracking, Fernet bank encryption, disbursements & showcase live; authority application adjudication endpoints & `AnudaanAnnualLimitPolicy` not yet wired; `core/registry` still marks `yajur_veda` planned)* | `app/modules/yajur_veda/{router,dependencies}.py`, `models/{anudaan,showcase,encryption}.py`, `services/{anudaan,showcase}_service.py`, `app/admin/anudaan_admin_router.py` | `yajur_anudaan_applications`, `yajur_anudaan_people`, `yajur_anudaan_publications`, `yajur_anudaan_bank_accounts`, `yajur_anudaan_bank_account_holders`, `yajur_anudaan_publication_authors`, `yajur_anudaan_documents`, `yajur_anudaan_declarations`, `yajur_anudaan_annual_limit_policies`, `yajur_anudaan_verifications`, `yajur_anudaan_disbursements`, `yajur_anudaan_gallery_items`, `yajur_anudaan_gallery_images`, `yajur_anudaan_public_config`, `yajur_anudaan_sanction_entries`, `yajur_anudaan_felicitation_cycles` (**16 tables**) | Module/Public: `/api/modules/yajur-veda/{status,anudaan/applications/*,anudaan/track,anudaan/public/*}`<br/>Admin: `/api/admin/anudaan/{impact/stats,sanctions,felicitations,disbursements,gallery,config}/*` |
| **Atharva Veda (NIVARAN)** | **Fully Implemented** *(4 dormant tables unwired)* | `app/modules/atharva_veda/nivaran/{router,dependencies}.py`, `models/*`, `services/*` (incl. `dean_dashboard_service.py`, `applicant_directory_service.py`, `committee_service.py`, `committee_chat_ws.py`, `efile_service.py`, `reports/*`), `app/admin/atharva_admin_router.py` | **39 tables** (`nivaran_authorities`, `nivaran_*` clusters/subjects/categories, `nivaran_student_master_records`, `nivaran_grievances`, `nivaran_assignments`, `nivaran_forwarding_confirmations`, `nivaran_documents`, `nivaran_e_files`, 14 `nivaran_committee_*` tables, `nivaran_signing_*` / `nivaran_digital_signatures`, `nivaran_ai_*`, plus 4 dormant tables) | Module: `/api/modules/atharva-veda/nivaran/{grievances,documents,manager,assistant-dean,associate-dean,dean,committees,e-files,student-records,applicants,public}/*`<br/>Admin: `/api/admin/atharva/{summary,authorities,applicants,subject-clusters,subjects,grievance-clusters,categories,routing/simulate,audit-logs}` |
| **AI Knowledge Centre & Ph.D. RAG** | **Fully Implemented** | `app/modules/knowledge_centre/{router,assistant_router,service,retrieval_service,synthesis_service,conversation_service,rate_limiter}.py`, `app/modules/phd_rag/*` | `ai_knowledge_documents`, `ai_knowledge_document_versions`, `ai_knowledge_chunks`, `ai_assistant_conversations`, `ai_assistant_messages`, `ai_assistant_rate_limits`, `phd_admission_documents`, `phd_admission_chunks` (**8 tables**) | Admin: `/api/v1/admin/knowledge-centre/*` & `/api/admin/knowledge-centre/*`<br/>Scholar: `/api/v1/assistant/*`<br/>Public: `/api/public/phd-admission/*` |

*(Verified bug note discovered during audit: `AnudaanShowcaseService.lookup_applications_for_sanction` in `backend/app/modules/yajur_veda/services/showcase_service.py:469-477` references `pub.title`, `pub.journal_quartile`, and `a.is_payable` instead of `paper_title` and `applicant_declared_quartile`/`verified_quartile`.)*

---

## 5. Existing Real-Time Communication & Notification Infrastructure

### 5.1 WebSocket Infrastructure (`committee_chat_ws.py` & `nivaran/router.py`)
- **Dependencies (`backend/requirements.txt:93`, `pyproject.toml:22-23`)**: `uvicorn[standard]`, `fastapi`, `websockets==16.1.1`. **No Redis, Celery, Arq, or Socket.IO** is installed.
- **Backend Manager (`backend/app/modules/atharva_veda/nivaran/services/committee_chat_ws.py`)**:
  - `CommitteeChatConnectionManager` (`committee_chat_manager`) manages in-memory `_rooms: Dict[uuid.UUID, Dict[WebSocket, ConnectionMetadata]]` and `_tickets: Dict[str, ChatTicket]` protected by `asyncio.Lock`.
  - **Ticket Handshake (`POST /committees/{id}/ws-ticket`)**: Issues a 60-second single-use `secrets.token_urlsafe(32)` ticket so long-lived JWTs do not appear in query URLs.
  - **WebSocket Endpoint (`@router.websocket("/committees/{committee_id}/ws")` at `nivaran/router.py:1741-1936`)**: Authenticates via `?ticket=` -> `Sec-WebSocket-Protocol` (`vyasa-ticket.`, `bearer.`, `vyasa-auth.`) -> cookies, validates room authorization, handles `"ping"` -> `"pong"`, enforces per-connection sliding-window rate limit (`10` messages / `3.0s`), persists to `nivaran_committee_messages` before broadcasting, and emits `message_ack` / `error` frames.
- **Frontend Client (`CommitteeWorkspacePage.tsx:147-260`, `committeeService.ts:109-124`)**: Fetches ticket, connects `ws://`/`wss://`, handles `chat_message`/`message_ack`/`error`, reconnects with exponential backoff (`1500ms * 1.5^n`, capped at `30s`, skipping on `1008/4401/4403`), and falls back to REST `POST` when disconnected.
- **Scaling Constraint:** Because `Dockerfile` and `render.yaml` run a single `uvicorn` process, in-memory WebSocket rooms work cleanly today. Multi-worker horizontal scaling would require Redis Pub/Sub.

### 5.2 Notification & Email Infrastructure
- **Models (`backend/app/models/notification.py`, `email_outbox.py`)**: `notifications`, `notification_preferences`, `notification_templates`, `notification_deliveries`, `email_outbox`.
- **Engine (`backend/app/services/notifications/engine.py`)**: `notification_engine.process_event(db, event)` resolves pillar (`NIVARAN`, `VYASA_AI`, `VYASA_CORE`), deduplicates by `(user_id, event_id)`, respects `notification_preferences`, inserts `Notification`, queues `EmailOutbox` (`EMAIL_ASYNC_DISPATCH=True`), and logs `NotificationDelivery`.
- **Frontend Delivery**: `NotificationBellMenu.tsx` polls `GET /api/notifications/summary` + `GET /api/notifications?limit=5` every **30 seconds** (`setInterval`). **No WebSocket/SSE push exists for global notifications.**
- **Access Control Gap Found in `notifications.py` (`backend/app/api/routes/notifications.py:32-94,169-226`)**: `GET /api/notifications` uses `get_optional_auth_payload` and allows an explicit `?user_id=` query param to override `auth_payload["sub"]` (or returns unfiltered system notifications if unauthenticated), and `POST /api/notifications` / `/events` lack strict auth dependencies. VC-sensitive notifications must enforce strict user-scoped auth!

---

## 6. Existing Document Storage Architecture

- **Abstraction (`backend/app/core/storage/`)**: `StorageServiceProxy` (`storage_service`) delegates to `LocalStorageProvider` (`local.py`) or `SpacesStorageProvider` (`spaces.py`, `ACL="private"`, S3v4 via `boto3`).
- **Validation (`base.py`)**: `sanitize_filename()`, `verify_magic_bytes()` (PDF, PNG, JPEG, WebP, DOCX, PPTX, UTF-8 TXT), 0-byte rejection, size limits (`DEFAULT_MAX_UPLOAD_BYTES = 25 MB`, `DEFAULT_KNOWLEDGE_MAX_UPLOAD_BYTES = 100 MB`), SHA-256 checksums, and strict path-traversal containment.
- **Download Pattern**: Although `generate_presigned_url()` exists on providers, **zero routes expose `/api/v1/storage/download`**. Every module authenticates the caller in FastAPI, fetches the local or cached-from-Spaces file path via `storage_service.get_file_path(key)`, and streams a `FileResponse` with appropriate `Cache-Control` and `Content-Disposition` headers.
- **Current Document Tables & Gaps**:
  - `nivaran_documents` (`GET /nivaran/documents/{id}/download` — auth checked)
  - `nivaran_efiles` (`GET /nivaran/e-files/{id}/download` — applicant/authority jurisdiction checked)
  - `vyasa_executive_reports` (`GET /dean/reports/{id}/download` — `require_executive_dean`)
  - `sama_research_bulletins` (`GET /sama-veda/bulletins/{id}/download` — published & active)
  - `sama_felicitation_certificates` (`GET /sama-veda/certificates/verify/{token}/download` & admin download — SHA-256 re-verified before streaming)
  - `yajur_anudaan_documents` (**GAP: no download endpoint exists**; `AnudaanBankAccount` must stay strictly excluded)
  - `ai_knowledge_documents` (`GET /admin/knowledge-centre/documents/{id}/download` — `require_sadmin` only)

---

## 7. Executive Reporting Architecture

### 7.1 Centralized Engine (`app/api/routes/executive_reports.py`, `app/services/reporting/`, `app/models/executive_report.py`)
- **Table:** `vyasa_executive_reports` (immutable point-in-time archive storing `report_code`, `scope_type` [`ECOSYSTEM|PILLAR|SECTION`], `pillar_key`, `report_type`, `section_type`, `section_id`, `period_preset`, `period_start`, `period_end`, `filters_snapshot`, `selected_components`, `generated_by_user_id`, `generated_by_authority_id`, `storage_key`, `content_hash`, `page_count`, `summary_metrics_snapshot`).
- **Providers (`app/services/reporting/registry.py`)**:
  1. `NivaranReportProvider` (`atharva_veda_nivaran`, `NVR`): Uses `report_data_loader.py`, `report_analytics.py`, `section_aggregator.py`, `authority_performance.py`, `findings_engine.py`. Includes per-authority deduplicated workload, efficiency %, handling hours, pending ageing, and long-pending (>30d) tracking.
  2. `SamikshaReportProvider` (`sama_veda_samiksha`, `SMK`): Unique `ResearchAuthor` vs `PublicationAuthor` deduplication, department/bulletin/category sections, DOI coverage, CAM-AI projects, fellowships, certificates.
  3. `AnudaanReportProvider` (`yajur_veda_anudaan`, `AND`): Applications, quartile verifications, sanctions (INR), verified disbursements (INR), felicitation cycles; strictly excludes bank/PAN PII.
  4. `KnowledgeCentreReportProvider` (`knowledge_centre`, `KNC`): Policy docs, chunk verification, assistant conversation evidence sufficiency, PhD RAG inventory.
- **Aggregator (`ecosystem_aggregator.py`)**: `ECOSYSTEM_CONSOLIDATED` combines all 4 providers without commingling incompatible domain units, and lists `rig_veda` as a `PlannedPillarNotice`.
- **Time Presets (`time_utils.py:18-59`)**: `LAST_7_DAYS`, `LAST_30_DAYS`, `LAST_90_DAYS`, `CURRENT_MONTH`, `CURRENT_QUARTER`, `CURRENT_YEAR`, `ALL_TIME`, `CUSTOM`.
- **PDF Engine (`pdf_builder.py` + `chart_renderer.py`)**: ReportLab A4 PDF with CSJMU cover page, running headers/footers, "Page X of Y", vector bar charts, tables, and verified data-limitation disclosures.
- **Frontend (`DeanExecutiveReportsPage.tsx` + `executiveReportService.ts`)**: Currently mounted ONLY at `/atharva-veda/dean/reports` gated by `AuthorityScopedRoute(allowedRoles=['DEAN'])`.

### 7.2 Gaps Against VC Reporting Requirements
1. **Access Routing**: `require_executive_dean` already permits `vice_chancellor` on `/api/dean/reports/*`, but the frontend route `/atharva-veda/dean/reports` blocks any user without `authority_role === 'DEAN'`. VC needs `/vc/reports` (and clean `/api/vc/reports/*` routes reusing `CentralExecutiveReportService`).
2. **Historical Month / Quarter / Year Presets**: `time_utils.py` only has `CURRENT_MONTH`, `CURRENT_QUARTER`, `CURRENT_YEAR` (plus `CUSTOM`). Adding `PREVIOUS_MONTH`, `PREVIOUS_QUARTER`, `PREVIOUS_YEAR`, or parameterized `MONTHLY` / `QUARTERLY` / `ANNUAL` selectors improves executive UX without inventing metrics.
3. **Comparative Performance Reports**: `nivaran/services/reports/report_analytics.py` computes prior-period deltas for NIVARAN, but `CentralExecutiveReportService` lacks a dedicated **Comparative Performance (`COMPARATIVE_PERIOD`)** mode comparing Period A vs Period B (e.g., Q2 vs Q1 or YoY) across all 4 pillars.
4. **Dedicated Authority Performance & Applicant Statistics Views**: `authority_performance.py` is embedded inside NIVARAN `OVERALL` reports; VC needs a first-class `AUTHORITY_PERFORMANCE` report type/view (covering NIVARAN authorities + SAMA/ANUDAAN admin actions if logged) and explicit **Applicant Statistics** (`ApplicantDirectoryService` + `ApplicantProfile` subject/department breakdown) included in Ecosystem/VC reports.

---

## 8. Reusable Components & Services Classification Matrix

| Capability | Classification | Existing Asset to Reuse / Modify | What Must Be Built New |
| :--- | :--- | :--- | :--- |
| **VC Role & Permissions** | **Modify Existing + New Seed** | `backend/app/models/{role,permission}.py`, `seed_service.py` | Add `vice_chancellor` role + `vc:*` permissions to `INITIAL_ROLES`/`INITIAL_PERMISSIONS` |
| **VC Login ID & No-TOTP Auth** | **Modify Existing** | `User` (`models/user.py`), `auth.py`, `LoginRequest`, `TwoFactorService`, `AuthorityLoginPage.tsx` | Add `users.login_id` + `users.token_version`; support `login_id` in `/auth/login`; explicit TOTP bypass for `vice_chancellor` |
| **Super Admin VC Management** | **New (reusing patterns)** | `AdminConfigService` password generation (`generate_temporary_password`), `hash_password`, `AuditLog` | `/api/admin/vc/*` endpoints + Super Admin UI panel to create, disable, reactivate, and reset VC credentials |
| **VC RBAC Guards & Context** | **Modify Existing + New** | `app/api/dependencies.py`, `AuthContext.tsx`, `UnifiedSidebar.tsx`, `navigation.ts` | `require_vice_chancellor` backend guard; `VcRoute` frontend guard + `isViceChancellor` in `AuthContext` |
| **Executive Overview & Pillar Intelligence** | **Reuse + Thin Aggregation** | `PillarReportRegistry` (4 providers), `DeanDashboardService`, `SamaAnalyticsService`, `AnudaanShowcaseService`, `ApplicantDirectoryService` | Read-only `VcIntelligenceService` + `/api/vc/overview`, `/api/vc/pillars/{key}` + `VcOverviewPage` / `VcPillarIntelligencePage` |
| **Authority Directory** | **Modify / Extend + New UI** | `NivaranAuthority`, `SubjectCluster`, `GrievanceCluster`, `authority_performance.py`, `AuthoritiesPage.tsx` patterns | Read-only `/api/vc/authorities` (cross-pillar: `users` + `roles` + `nivaran_authorities` + workload stats) + `VcAuthorityDirectoryPage` |
| **VC Directives & Real-Time Comms** | **New (reusing WS & Notif patterns)** | `CommitteeChatConnectionManager` pattern, `storage_service`, `NotificationEngine`, `EmailOutbox` | `vc_directive_conversations`, `vc_directive_messages`, `vc_directive_attachments`, `VcDirectivesWsManager`, `/api/vc/directives/*`, `/api/directives/*` (authority side), WS endpoint, `VcDirectivesPage` + `AuthorityDirectivesPage` |
| **Executive Reports** | **Reuse + Extend** | `CentralExecutiveReportService`, `vyasa_executive_reports`, `pdf_builder.py`, `chart_renderer.py`, `DeanExecutiveReportsPage.tsx` | `/api/vc/reports/*` wrapper, `COMPARATIVE_PERIOD` / `AUTHORITY_PERFORMANCE` / `APPLICANT_STATISTICS` report builders, `/vc/reports` route |
| **Performance Analytics** | **Reuse + New Endpoints/UI** | `DeanDashboardService`, `authority_performance.py`, `SamaAnalyticsService`, `AnudaanReportProvider`, `DeanTrendChart`/`DeanCategoryChart` SVG pattern | `/api/vc/analytics/*` read-only endpoints + `VcAnalyticsPage` |
| **Activity & Audit Logs** | **Reuse + Extend** | `AuditLog`, `CentralAuditService`, `atharva_admin_router.list_audit_logs`, `AuditLogsPage.tsx` | Cross-module read-only `/api/vc/audit-logs` + `VcAuditLogsPage` |
| **Document Centre** | **Reuse + New Unified Index** | `storage_service`, `nivaran_documents`, `nivaran_efiles`, `vyasa_executive_reports`, `sama_*`, `ai_knowledge_documents`, `yajur_anudaan_documents` | Unified read-only `/api/vc/documents` index + secure `FileResponse` download proxy (`/api/vc/documents/{source}/{id}/download`) + `VcDocumentCentrePage` |
| **Global Search** | **Completely New** | Existing per-module SQLAlchemy models (`Grievance`, `EFile`, `User`, `ApplicantProfile`, `ResearchPublication`, `ResearchAuthor`, `AnudaanApplication`, `AiKnowledgeDocument`, `ExecutiveReport`, `VcDirectiveConversation`) | `/api/vc/search` cross-pillar search service + `VcGlobalSearchPage` / topbar search modal |
| **Notifications** | **Reuse + Harden** | `NotificationEngine`, `NotificationBellMenu.tsx`, `NotificationCenterPage.tsx` | Register `vc.directive_*` events in `NotificationPillarRegistry`; harden `notifications.py` strict user auth |

---

## 9. Identified Gaps & Missing Capabilities

1. **Authentication & Identity Gaps**:
   - `users` lacks `login_id` (username/executive ID) and `token_version` (instant session invalidation on credential reset/suspension).
   - `POST /api/auth/login` only checks `User.email`; no `login_id` lookup exists.
   - `AuthorityLoginPage.tsx` enforces email validation/labels and routes all authorities through mandatory 2FA UI; needs clean support for Login ID + Password without TOTP for VC.
   - `notifications.py` accepts unauthenticated `user_id` override on `GET /api/notifications` and lacks auth guards on `POST /api/notifications` & `/events` — must be hardened before sensitive VC directive notifications flow through it.
2. **Governance & Routing Protection Gaps**:
   - `require_executive_dean` (`app/api/dependencies.py:267`) bundles `dean`, `dean_rd`, and `vice_chancellor` together. While currently only used on `executive_reports.py`, future developers might mistakenly reuse it on Dean mutation endpoints. A dedicated `require_vice_chancellor` dependency is required.
   - `frontend/src/utils/personaRouting.ts` and `config/navigation.ts` have no `vice_chancellor` workspace destination (and `navigation.ts:590` currently points applicants to non-existent `/applicant/dashboard`).
3. **Functional Gaps for VC Command Centre**:
   - No `vice_chancellor` role or `vc:*` permissions seeded in `seed_service.py`.
   - No Super Admin UI or API for VC account creation, disabling, reactivation, or credential reset (note: `frontend/src/admin/` lacks a general Users/Roles UI altogether).
   - No two-way real-time VC-to-authority messaging/directive tables, WebSocket manager, or inbox UI for recipient authorities.
   - No cross-pillar Global Search, cross-pillar Authority Directory (non-admin), unified Document Centre (including missing `yajur_anudaan_documents` download path), or Comparative Period (`QoQ` / `YoY`) executive reporting.
   - `AnudaanApplication` lacks authority review/adjudication endpoints (still tracked by status only) and `rig_veda` has 0 tables/data (must be surfaced transparently as `Planned`, never fabricated).

---

## 10. Proposed Database Schema Changes

All new/modified tables will be introduced via a single additive Alembic migration after Phase 1 approval (no existing tables dropped or altered destructively).

### 10.1 Modifications to Existing Tables
1. **`users` (`backend/app/models/user.py`)**:
   - `login_id`: `VARCHAR(100)`, `UNIQUE`, `INDEX`, `NULLABLE=True` *(nullable so existing applicant/authority/super_admin rows remain valid; populated for VC and optionally future staff)*.
   - `token_version`: `INTEGER`, `NOT NULL`, `DEFAULT 1`, `SERVER_DEFAULT='1'` *(incremented on password reset, suspension, or deactivation to invalidate active JWTs immediately)*.
2. **`vyasa_executive_reports` (`backend/app/models/executive_report.py`)**:
   - Optional additive column `comparison_period_start` (`TIMESTAMPTZ`, nullable) and `comparison_period_end` (`TIMESTAMPTZ`, nullable) for comparative (`QoQ`/`YoY`) reports, or store in `filters_snapshot` JSONB to avoid schema churn if preferred. *(Storing `comparison_start`/`comparison_end` in `filters_snapshot` requires zero schema change on `vyasa_executive_reports`.)*

### 10.2 New Tables for VC Directives & Communications

1. **`vc_directive_conversations`**
   - `id`: `UUID` PK (`default=uuid.uuid4`)
   - `directive_code`: `VARCHAR(40)` UNIQUE NOT NULL *(e.g. `VC/DIR/2026/000001`)*
   - `vc_user_id`: `UUID` FK `users.id` (`ON DELETE RESTRICT`) NOT NULL, indexed
   - `participant_user_id`: `UUID` FK `users.id` (`ON DELETE RESTRICT`) NOT NULL, indexed *(supports any authority: Nivaran `NivaranAuthority` or Sama/Anudaan/Platform authority)*
   - `participant_authority_id`: `UUID` FK `nivaran_authorities.id` (`ON DELETE SET NULL`) NULLABLE
   - `participant_role_snapshot`: `VARCHAR(100)` NOT NULL *(e.g. `DEAN`, `ASSOCIATE_DEAN`, `ASSISTANT_DEAN`, `MANAGER`, `SAMA_CONTENT_ADMIN`, `ANUDAAN_ADMIN`)*
   - `participant_name_snapshot`: `VARCHAR(150)` NOT NULL
   - `participant_designation_snapshot`: `VARCHAR(150)` NULLABLE
   - `subject`: `VARCHAR(255)` NOT NULL
   - `directive_category`: `VARCHAR(64)` NOT NULL DEFAULT `'GENERAL_DIRECTIVE'` *(`GENERAL_DIRECTIVE`, `REVIEW_REQUEST`, `POLICY_COMPLIANCE`, `URGENT_CLARIFICATION`, `PERFORMANCE_REVIEW`)*
   - `priority`: `VARCHAR(20)` NOT NULL DEFAULT `'NORMAL'` *(`NORMAL`, `HIGH`, `URGENT`)*
   - `status`: `VARCHAR(32)` NOT NULL DEFAULT `'ACTIVE'` *(`ACTIVE`, `ACKNOWLEDGED`, `ACTION_IN_PROGRESS`, `TERMINATED`)* — indexed
   - `is_terminated`: `BOOLEAN` NOT NULL DEFAULT `false`, indexed
   - `terminated_at`: `TIMESTAMPTZ` NULLABLE
   - `terminated_by_user_id`: `UUID` FK `users.id` (`ON DELETE SET NULL`) NULLABLE
   - `termination_reason`: `TEXT` NULLABLE
   - `last_message_at`: `TIMESTAMPTZ` NULLABLE, indexed
   - `created_at`: `TIMESTAMPTZ` NOT NULL `server_default=func.now()`
   - `updated_at`: `TIMESTAMPTZ` NOT NULL `server_default=func.now()`
   - *Indexes*: `(vc_user_id, status, last_message_at DESC)`, `(participant_user_id, status, last_message_at DESC)`.

2. **`vc_directive_messages`**
   - `id`: `UUID` PK (`default=uuid.uuid4`)
   - `conversation_id`: `UUID` FK `vc_directive_conversations.id` (`ON DELETE RESTRICT`) NOT NULL *(NEVER cascade-delete historical directives)*
   - `sender_user_id`: `UUID` FK `users.id` (`ON DELETE RESTRICT`) NOT NULL, indexed
   - `sender_role_label`: `VARCHAR(64)` NOT NULL *(`VICE_CHANCELLOR` or authority role snapshot)*
   - `message_text`: `TEXT` NOT NULL
   - `message_type`: `VARCHAR(32)` NOT NULL DEFAULT `'MESSAGE'` *(`DIRECTIVE`, `MESSAGE`, `STATUS_UPDATE`, `SYSTEM_TERMINATION`)*
   - `delivery_status`: `VARCHAR(20)` NOT NULL DEFAULT `'SENT'` *(`SENT`, `DELIVERED`, `READ`)*
   - `delivered_at`: `TIMESTAMPTZ` NULLABLE
   - `read_at`: `TIMESTAMPTZ` NULLABLE
   - `created_at`: `TIMESTAMPTZ` NOT NULL `server_default=func.now()`
   - *Index*: `ix_vc_dir_msg_conv_created (conversation_id, created_at ASC)`.

3. **`vc_directive_attachments`**
   - `id`: `UUID` PK (`default=uuid.uuid4`)
   - `conversation_id`: `UUID` FK `vc_directive_conversations.id` (`ON DELETE RESTRICT`) NOT NULL, indexed
   - `message_id`: `UUID` FK `vc_directive_messages.id` (`ON DELETE RESTRICT`) NOT NULL, indexed
   - `uploaded_by_user_id`: `UUID` FK `users.id` (`ON DELETE RESTRICT`) NOT NULL
   - `original_filename`: `VARCHAR(255)` NOT NULL
   - `storage_key`: `VARCHAR(500)` NOT NULL *(stored via `storage_service` under `vc-directives/{conversation_id}/`)*
   - `mime_type`: `VARCHAR(120)` NOT NULL
   - `file_size_bytes`: `INTEGER` NOT NULL
   - `content_hash`: `VARCHAR(64)` NOT NULL *(SHA-256)*
   - `created_at`: `TIMESTAMPTZ` NOT NULL `server_default=func.now()`

---

## 11. Proposed Backend API Endpoints

### 11.1 Authentication Modification (`backend/app/api/routes/auth.py` — Modify Existing)
- `POST /api/auth/login`: Extend `LoginRequest` (`email: Optional[str]`, `login_id: Optional[str]`, `password: str`) so VC logs in with `login_id` + `password` while existing callers passing `email` remain 100% compatible. Bypass `TwoFactorService` when user has `vice_chancellor` role (and no `super_admin`/`authority`/`NivaranAuthority`). Include `tv` (`token_version`) in JWT claims.
- `POST /api/auth/logout` *(optional additive)*: Audit-logs explicit sign-out (and optionally increments `token_version` if single-session logout is desired).

### 11.2 Super Admin VC Account Lifecycle (`backend/app/admin/vc_admin_router.py` — New, mounted under `/api/admin/vc`, guarded by `require_super_admin_user`)
- `GET /api/admin/vc/accounts` — List VC account(s) (never returns hashes/credentials).
- `POST /api/admin/vc/accounts` — Create VC account (`login_id`, `email`, `first_name`, `last_name`, `phone`, `password` or auto-generated temporary password + `must_change_password`), assigns ONLY `vice_chancellor` role, writes `AuditLog(module="governance_identity", action="CREATE_VC_ACCOUNT")`.
- `PATCH /api/admin/vc/accounts/{user_id}/disable` — Sets `is_active=False`, `suspended_at`, `suspended_by_user_id`, `suspension_reason`, increments `token_version`, logs `DISABLE_VC_ACCOUNT`.
- `PATCH /api/admin/vc/accounts/{user_id}/reactivate` — Sets `is_active=True`, clears suspension metadata, logs `REACTIVATE_VC_ACCOUNT`.
- `POST /api/admin/vc/accounts/{user_id}/reset-credentials` — Resets password (generated or explicit), optionally updates `login_id`, sets `must_change_password`, increments `token_version` to revoke existing sessions, logs `RESET_VC_CREDENTIALS`.

### 11.3 VC Executive Command Centre (`backend/app/api/routes/vc.py` — New, prefix `/api/vc`, guarded by `require_vice_chancellor`)
- **Executive Overview & Pillar Intelligence (Read-Only)**:
  - `GET /api/vc/overview` — Live ecosystem-wide KPIs aggregated from `Nivaran`, `Samiksha`, `Anudaan`, `KnowledgeCentre`, `ApplicantDirectoryService`, `NivaranAuthority`, and `VcDirectiveConversation` (surfaces `rig_veda` status = `planned`).
  - `GET /api/vc/pillars` — Lists all pillars (active + planned) with live health & record counts.
  - `GET /api/vc/pillars/{pillar_key}` — Deep pillar breakdown (NIVARAN dashboard data, SAMIKSHA analytics, ANUDAAN impact/sanctions/disbursements without bank PII, Knowledge Centre stats, or Rig Veda planned notice).
- **Authority Directory & Performance (Read-Only)**:
  - `GET /api/vc/authorities` — Searchable/filterable directory of all institutional authorities (`NivaranAuthority` + delegated pillar admins/officers), showing role, designation, department, cluster mappings, active status, and verified workload/efficiency stats (`authority_performance.py`).
  - `GET /api/vc/authorities/{user_id}` — Detailed authority profile, cluster/category jurisdiction, performance metrics, and recent directive history.
- **Performance Analytics (Read-Only)**:
  - `GET /api/vc/analytics` — Cross-pillar performance time series, grievance turnaround/ageing/bottlenecks, research publication trends, incentive sanction-vs-disbursement ratios, and applicant registration demographics (`ApplicantProfile`).
- **Executive Reports (Reusing `CentralExecutiveReportService`)**:
  - `GET /api/vc/reports/pillars` — Discovery (including new `AUTHORITY_PERFORMANCE`, `APPLICANT_STATISTICS`, and `COMPARATIVE_PERIOD` capabilities).
  - `POST /api/vc/reports/generate` — Generates `ECOSYSTEM`, `PILLAR`, `SECTION`, `AUTHORITY_PERFORMANCE`, or `COMPARATIVE_PERIOD` PDF via ReportLab + `vyasa_executive_reports`.
  - `GET /api/vc/reports`, `GET /api/vc/reports/{report_id}`, `GET /api/vc/reports/{report_id}/download`.
- **Activity & Audit Logs (Read-Only)**:
  - `GET /api/vc/audit-logs` — Cross-module audit trail explorer across `auth`, `governance_identity`, `atharva_veda`, `sama_veda`, `anudaan`, `knowledge_centre`, `vc_directives`, `executive_reports` (filterable by `module`, `action`, `user_id`, `entity_name`, date range, search).
- **Document Centre (Read-Only)**:
  - `GET /api/vc/documents` — Unified paginated index across `vyasa_executive_reports`, `nivaran_efiles`, `nivaran_documents`, `sama_research_bulletins`, `sama_felicitation_certificates`, `yajur_anudaan_documents`, `ai_knowledge_documents`, and `vc_directive_attachments` (filterable by pillar, doc type, date, search).
  - `GET /api/vc/documents/{source_type}/{document_id}/download` — Authenticated `FileResponse` stream via `storage_service.get_file_path()` (with audit logging on download; strictly excludes sensitive banking/TOTP/key artifacts).
- **Global Search (Read-Only)**:
  - `GET /api/vc/search?q=...&scope=...` — Cross-pillar search returning grouped verified results across Authorities, Applicants/Scholars, Grievances (read-only), E-Files, Publications, Researchers, ANUDAAN Applications (non-banking), Policy Documents, Executive Reports, and VC Directives.

### 11.4 VC Directives & Communications (`backend/app/api/routes/vc_directives.py` — New)
- **VC Endpoints (`require_vice_chancellor`)**:
  - `GET /api/vc/directives/authorities` — List all eligible active registered authorities VC can message.
  - `POST /api/vc/directives/conversations` — Create conversation + initial directive message (optional attachment upload) -> persists DB + triggers `NotificationEngine` (`IN_APP` + `EMAIL` outbox).
  - `GET /api/vc/directives/conversations` — List conversations (`ACTIVE`, `ACKNOWLEDGED`, `ACTION_IN_PROGRESS`, `TERMINATED`, search, authority filter).
  - `GET /api/vc/directives/conversations/{conversation_id}` — Full immutable message & attachment history (marks incoming authority replies as `READ`).
  - `POST /api/vc/directives/conversations/{conversation_id}/messages` — Multipart/JSON message send (rejects with `409 Conflict` if `is_terminated == True`), broadcasts over WS + triggers notification.
  - `POST /api/vc/directives/conversations/{conversation_id}/terminate` — Sets `is_terminated=True`, `status='TERMINATED'`, `terminated_at`, `termination_reason`, appends immutable `SYSTEM_TERMINATION` message, broadcasts termination event over WS, logs `AuditLog(action="vc_directive.terminated")`.
  - `PATCH /api/vc/directives/conversations/{conversation_id}/status` — Update directive tracking status (`ACTIVE` / `ACKNOWLEDGED` / `ACTION_IN_PROGRESS`).
- **Shared Participant Endpoints (`get_current_user` + strict participant isolation: `user.id in {conv.vc_user_id, conv.participant_user_id}`)**:
  - `GET /api/directives/conversations` — Authority inbox of VC directives addressed to `current_user.id`.
  - `GET /api/directives/conversations/{conversation_id}` — Read-only or active thread view (marks incoming VC messages `READ` and broadcasts read-receipt over WS).
  - `POST /api/directives/conversations/{conversation_id}/messages` — Authority reply (strictly blocked if `is_terminated == True` or caller is not `participant_user_id` / `vc_user_id`).
  - `PATCH /api/directives/conversations/{conversation_id}/acknowledge` — Authority marks directive `ACKNOWLEDGED` or `ACTION_IN_PROGRESS`.
  - `GET /api/directives/attachments/{attachment_id}/download` — Authenticated `FileResponse` enforcing conversation membership (`vc_user_id` or `participant_user_id`).
  - `POST /api/directives/conversations/{conversation_id}/ws-ticket` — Issues 60s single-use WebSocket ticket.
  - `WS /api/directives/conversations/{conversation_id}/ws` — Real-time two-way WebSocket using generalized `VcDirectivesWsManager` (mirrors `CommitteeChatConnectionManager` security: single-use ticket / subprotocol auth, `TERMINATED` rejection, message persistence before broadcast, `delivery_ack`, `read_receipt`, `conversation_terminated` frames).

---

## 12. Proposed Frontend Pages and Components

All frontend additions reuse `@vyasa/ui` tokens (`#0f2b48` Navy, `#c85602` Saffron, `#b2811a` Gold, `#0d766e` Teal, `#faf7f2` Ivory), `WorkspaceShell`, `UnifiedSidebar`, `InstitutionalHeader`, and custom SVG charts (no new external npm packages required).

### 12.1 Modified Frontend Files
- `frontend/src/context/AuthContext.tsx` — Add `isViceChancellor` (`roles.includes('vice_chancellor')`) and `login_id` handling; ensure VC does not redirect into `NivaranAuthority` onboarding.
- `frontend/src/features/auth/AuthorityLoginPage.tsx` — Support Login ID / Institutional Email input cleanly (without forcing email `@` regex when entering a VC `login_id`), and handle direct JWT response cleanly when `requires_two_factor === false`.
- `frontend/src/components/auth/VcRoute.tsx` *(New)* & `frontend/src/components/auth/index.ts` — Route guard allowing only `isViceChancellor`.
- `frontend/src/config/navigation.ts` & `frontend/src/utils/personaRouting.ts` — Add VC Command Centre navigation section (`Overview`, `Pillar Intelligence`, `Authority Directory`, `Directives & Comms`, `Executive Reports`, `Performance Analytics`, `Audit & Activity Logs`, `Document Centre`, `Global Search`, `Notifications`) and `getRoleDashboardDestination` route `/vc/overview` for `isViceChancellor`; add `"VC Directives"` inbox link for institutional authorities (`isAuthority` / pillar admins).
- `frontend/src/components/layout/UnifiedSidebar.tsx` — Display `"Vice Chancellor"` badge & VC navigation items.
- `frontend/src/admin/components/AdminSidebar.tsx` & `frontend/src/App.tsx` — Add Super Admin `"VC Account Governance"` link (`/admin/vc`) and mount `/vc/*` + `/directives` routes.

### 12.2 New Frontend Pages & Components
- **Super Admin VC Management (`frontend/src/admin/pages/vc/VcAccountManagementPage.tsx`)**: Create VC account (Login ID + initial credential display), disable/reactivate toggle with reason modal, reset credentials modal, and VC audit activity table.
- **VC Executive Command Centre (`frontend/src/features/vc/`)**:
  - `pages/VcOverviewPage.tsx` — Cross-pillar executive command KPIs, active directives alert strip, pillar health cards, recent audit events, quick-report launcher.
  - `pages/VcPillarIntelligencePage.tsx` — Tabbed deep-dive across NIVARAN, SAMIKSHA, ANUDAAN, Knowledge Centre, and Rig Veda (transparently showing Planned status).
  - `pages/VcAuthorityDirectoryPage.tsx` — Searchable directory of all institutional authorities with role/pillar filters, cluster assignments, workload & resolution efficiency drawer.
  - `pages/VcDirectivesPage.tsx` — Split-pane real-time directive console: authority picker, new directive modal (priority/category/attachment), live WebSocket message stream with read/delivery ticks, attachment upload/download, status tracking, and **Terminate Conversation** confirmation modal (switches UI cleanly to immutable read-only mode).
  - `pages/VcExecutiveReportsPage.tsx` — Reuses `DeanExecutiveReportsPage` UI/service patterns against `/api/vc/reports/*`, adding Comparative Period (`QoQ`/`YoY`), Authority Performance, and Applicant Statistics report options + inline PDF preview.
  - `pages/VcAnalyticsPage.tsx` — Custom SVG trend, bar, and distribution charts across grievance turnaround, research output, grant disbursements, and applicant demographics.
  - `pages/VcAuditLogsPage.tsx` — Cross-module immutable audit log viewer with module/action/actor/date filters.
  - `pages/VcDocumentCentrePage.tsx` — Unified searchable document index across all pillars + directives with inline PDF/image preview & download.
  - `pages/VcGlobalSearchPage.tsx` + `components/VcGlobalSearchBar.tsx` — Instant cross-pillar search bar in VC workspace header + categorized results page.
- **Authority Directive Inbox (`frontend/src/features/directives/AuthorityDirectivesPage.tsx`)**: Shared two-way real-time directive inbox at `/directives` for any authority contacted by the VC, honoring read-only state on terminated conversations.

---

## 13. Proposed Permission Matrix

| Capability / Action | `applicant` | `authority` (`MANAGER`/`ASST`/`ASSOC`) | `NivaranRole.DEAN` | `super_admin` | `vice_chancellor` (VC) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Create / Disable / Reactivate / Reset VC Account** | Deny | Deny | Deny | **Allow** | Deny |
| **Access VC Executive Command Centre (`/api/vc/*`)** | Deny | Deny | Deny | Deny *(uses `/admin`)* | **Allow** |
| **View Cross-Pillar Overview, Analytics, Directory, Audit, Docs, Search** | Deny | Deny | Partial *(NIVARAN + Central Reports)* | Admin Console Only | **Allow (Read-Only)** |
| **Generate / Download Central Executive PDF Reports** | Deny | Deny | **Allow** (`/api/dean/reports`) | Deny *(unless granted)* | **Allow** (`/api/vc/reports`) |
| **Initiate / Terminate VC Directive Conversations** | Deny | Deny | Deny | Deny | **Allow** |
| **Reply in Active VC Directive Thread (when recipient)** | Deny | **Allow (own threads)** | **Allow (own threads)** | Deny *(unless targeted)* | **Allow** |
| **Post in Terminated VC Directive Thread** | Deny | **Deny (409 Read-Only)** | **Deny (409 Read-Only)** | **Deny** | **Deny (409 Read-Only)** |
| **Live Case Triage / Forwarding / Escalation / Routing Transfer** | Deny | **Allow (scoped stage)** | **Allow (Dean stage)** | Config mapping only | **STRICTLY DENIED (403)** |
| **Grievance Resolution / Closure / E-File Sealing** | Deny | **Allow (scoped)** | Oversight / Committees | Deny | **STRICTLY DENIED (403)** |
| **SAMA Certificate VC Final Approval** | Deny | Deny | `DEAN_RD` stage only | Bulk forward only | **Allow** (if `sama:vc:approve`) |

**Proposed New Seeded Permissions (`seed_service.py`):**
`vc:command:access`, `vc:overview:read`, `vc:directory:read`, `vc:analytics:read`, `vc:audit:read`, `vc:documents:read`, `vc:search:global`, `vc:reports:read`, `vc:reports:generate`, `vc:directives:create`, `vc:directives:manage`, `vc:directives:terminate`, `sama:vc:approve` (all assigned to `vice_chancellor`; `vc:accounts:manage` assigned exclusively to `super_admin`).

---

## 14. Security and Governance Considerations

1. **Independent VC Role Authorization**: Enforce `require_vice_chancellor` checking `"vice_chancellor"` in `user.roles` AND verifying `user.is_active`, `not user.is_deleted`, `not user.must_change_password`, and `token_version` match. Never couple VC access to `NivaranAuthority` or `super_admin`.
2. **Dean-Exclusive Routing Enforcement**: Backend RBAC (`require_atharva_manager`, `require_atharva_assistant_dean`, `require_atharva_associate_dean`, `require_atharva_dean`, `require_super_admin_user` on config transfers) already rejects `vice_chancellor`. Add automated negative RBAC integration tests proving VC receives `403 Forbidden` on every routing/transfer/resolution endpoint listed in Section 3.1.
3. **No-TOTP Without Weakening Existing Authority Security**: Explicitly exempt `vice_chancellor` in `TwoFactorService.is_2fa_mandatory_for_user()` while keeping mandatory TOTP intact for `super_admin`, `authority`, and all `NivaranAuthority` users. Retain `AuthoritySecurityEmailService` unusual-login alerts (`new User-Agent` detection) for VC logins.
4. **Password Hashing, Lockout & Credential Hygiene**: Reuse PBKDF2-HMAC-SHA256 (`100_000` iterations), `generate_temporary_password(16)`, `TwoFactorService.is_rate_limited` (5 attempts / 15-min lockout keyed by normalized login identifier), and `must_change_password` if Super Admin issues a temporary credential.
5. **Immediate Session Revocation (`token_version`)**: Embed `tv` in JWT payload and validate `payload.get("tv") == user.token_version` inside `get_current_user` and WebSocket ticket/JWT checks. Incrementing `token_version` on Super Admin VC disable or credential reset immediately kills active REST and WebSocket sessions.
6. **Conversation & Attachment Isolation**: Every directive REST, WS, and attachment download endpoint must assert `current_user.id in (conv.vc_user_id, conv.participant_user_id)`. Attachments must pass `verify_magic_bytes()`, `sanitize_filename()`, size limit checks, and private `storage_service` paths (`vc-directives/{conversation_id}/`), streamed via authenticated `FileResponse`.
7. **Permanent Historical Preservation**: Use `ON DELETE RESTRICT` on `vc_directive_conversations`, `vc_directive_messages`, and `vc_directive_attachments`; never provide a `DELETE` endpoint for conversations or messages; enforce immutability once `is_terminated=True` at both service and DB-check levels.
8. **Sensitive Executive Audit Trails**: Log every Super Admin VC lifecycle action (`CREATE_VC_ACCOUNT`, `DISABLE_VC_ACCOUNT`, `REACTIVATE_VC_ACCOUNT`, `RESET_VC_CREDENTIALS`) and every VC action (`vc.login`, `vc.directive_created`, `vc.directive_terminated`, `vc.report_generated`, `vc.document_downloaded`) via `CentralAuditService.log_from_request()` (automatically redacting sensitive keys).
9. **Harden Existing Notification Scoping**: Fix `backend/app/api/routes/notifications.py` so `GET /api/notifications` and `summary` require `get_current_user` (preventing cross-user notification reading via `?user_id=`) before sending confidential VC directive notifications through `NotificationEngine`.

---

## 15. File-by-File Implementation Plan

### Backend — Modify Existing
- `backend/app/models/user.py`: Add `login_id` and `token_version` columns.
- `backend/app/core/security.py` & `backend/app/api/dependencies.py`: Include/verify `tv` (`token_version`) in `get_current_user`; add `require_vice_chancellor` dependency (and keep `require_executive_dean` strictly for reporting).
- `backend/app/schemas/auth.py` & `backend/app/api/routes/auth.py`: Support `login_id` alongside `email` in `LoginRequest` and `/auth/login`; pass `tv` in `_issue_authenticated_token`.
- `backend/app/services/two_factor_service.py`: Add explicit `vice_chancellor` TOTP exemption guard in `is_2fa_mandatory_for_user` (while keeping `is_rate_limited` active for `login_id`).
- `backend/app/services/seed_service.py`: Seed `vice_chancellor` role and `vc:*` / `vc:accounts:manage` permissions idempotently.
- `backend/app/services/notifications/registry.py` & `email_templates.py`: Register `VYASA_CORE` / `VC_OFFICE` directive notification events (`vc.directive_received`, `vc.directive_reply`, `vc.conversation_terminated`).
- `backend/app/api/routes/notifications.py`: Enforce authenticated `get_current_user` scoping on user notification endpoints.
- `backend/app/services/reporting/{time_utils,ecosystem_aggregator,central_report_service}.py`: Add comparative period support, `AUTHORITY_PERFORMANCE` report type, and applicant stats rollup.
- `backend/app/admin/router.py` & `backend/app/api/router.py`: Mount `vc_admin_router`, `vc_router`, and `vc_directives_router`.

### Backend — New Files
- `backend/alembic/versions/<rev>_add_vc_auth_and_directives.py`: Additive schema migration (`users.login_id`, `users.token_version`, `vc_directive_conversations`, `vc_directive_messages`, `vc_directive_attachments`).
- `backend/app/models/vc_directive.py` & `backend/app/models/__init__.py` export.
- `backend/app/schemas/{vc_admin,vc_command,vc_directive}.py`.
- `backend/app/admin/vc_admin_router.py` & `backend/app/services/vc_admin_service.py`.
- `backend/app/services/vc_intelligence_service.py` (overview, pillar intelligence, authority directory, analytics, unified document centre, global search).
- `backend/app/services/vc_directives_service.py` & `backend/app/services/vc_directives_ws.py`.
- `backend/app/api/routes/vc.py` & `backend/app/api/routes/vc_directives.py`.

### Frontend — Modify Existing
- `frontend/src/types/auth.ts`, `frontend/src/services/authService.ts`, `frontend/src/context/AuthContext.tsx`
- `frontend/src/features/auth/AuthorityLoginPage.tsx`
- `frontend/src/components/auth/index.ts`, `frontend/src/components/layout/UnifiedSidebar.tsx`, `frontend/src/config/navigation.ts`, `frontend/src/utils/personaRouting.ts`
- `frontend/src/admin/components/AdminSidebar.tsx`, `frontend/src/App.tsx`

### Frontend — New Files
- `frontend/src/components/auth/VcRoute.tsx`
- `frontend/src/admin/pages/vc/VcAccountManagementPage.tsx` & `frontend/src/admin/services/vcAdminService.ts`
- `frontend/src/features/vc/services/{vcService,vcDirectiveService}.ts` & `types/vc.ts`
- `frontend/src/features/vc/pages/{VcOverviewPage,VcPillarIntelligencePage,VcAuthorityDirectoryPage,VcDirectivesPage,VcExecutiveReportsPage,VcAnalyticsPage,VcAuditLogsPage,VcDocumentCentrePage,VcGlobalSearchPage}.tsx`
- `frontend/src/features/vc/components/{VcGlobalSearchBar,VcDirectiveThread}.tsx`
- `frontend/src/features/directives/AuthorityDirectivesPage.tsx`

---

## 16. Dependency and Migration Considerations

- **Zero New Third-Party Dependencies Required**: Backend already includes FastAPI, SQLAlchemy, PyJWT, ReportLab `5.0.1`, `websockets==16.1.1`, `boto3`, and `cryptography`. Frontend already includes React 19, React Router 7, and `@vyasa/ui`.
- **Single-Worker WebSocket Constraint**: Current `Dockerfile` and `render.yaml` run a single `uvicorn` worker. `VcDirectivesWsManager` works out of the box in single-worker mode (just like `CommitteeChatConnectionManager`). If multi-worker scaling is adopted later, introduce Redis Pub/Sub for both WS managers.
- **Database Migration Safety**:
  - `users.login_id` must be **nullable** with a unique index (PostgreSQL permits multiple `NULL`s on unique indexes) so all existing users migrate with zero downtime.
  - `users.token_version` uses `server_default='1'`, `NOT NULL`.
  - No changes to `nivaran_*`, `sama_*`, `yajur_anudaan_*`, or `ai_knowledge_*` tables.
  - Seed script (`seed_roles_and_permissions`) runs idempotently on startup without touching existing roles.
  - Do **not** auto-create a VC user in migrations or `seed_all()` — VC accounts must be created exclusively by Super Admin via `/api/admin/vc/accounts`.

---

## 17. Testing Strategy

1. **Backend Unit & Integration Tests (`backend/tests/` with PostgreSQL test isolation per `POSTGRES_TEST_ISOLATION_GUIDE.md`)**:
   - **Auth & Session Tests**: VC login via `login_id` + `password` succeeds with zero TOTP challenge; invalid `login_id`/password triggers 5-attempt / 15-minute lockout; disabled VC returns 403; credential reset/disable increments `token_version` and invalidates prior JWTs; public `/auth/register` cannot assign `vice_chancellor`.
   - **Super Admin VC Lifecycle Tests**: Only `super_admin` can create, disable, reactivate, and reset VC credentials (`authority`, `dean`, `applicant`, and `vice_chancellor` itself receive 403).
   - **Dean-Exclusive Routing Negative Matrix**: Automated parameterized test calling every endpoint in Section 3.1 (Manager review, Assistant Dean forward, Associate Dean escalate, Committee submit/review/direct, Admin authority transfer/routing update) with a VC JWT -> all must return `403 Forbidden`.
   - **Directives & WebSocket Tests**: Conversation creation, two-way REST + WebSocket messaging, single-use ticket consumption/expiry, participant isolation (third-party authority receives 403 / WS `1008`), attachment magic-byte validation & download isolation, VC termination locking thread to read-only (`409` on further sends), historical preservation.
   - **Reporting & Data Integrity Tests**: Verify VC reports reuse real DB counts without inventing Rig Veda or missing SLA/citation figures, and exclude ANUDAAN banking PII.
2. **Frontend Tests (`Vitest` + `Playwright`)**:
   - Guard tests (`VcRoute` rejects non-VC personas; `AuthorityScopedRoute` / `AdminRoute` remain isolated).
   - Component tests for `AuthorityLoginPage` (Login ID + Password flow without 2FA modal), `VcDirectivesPage` (live thread + read-only terminated state), and `VcAccountManagementPage`.
   - End-to-end Playwright smoke test covering Super Admin creates VC -> VC logs in -> issues directive -> Authority replies -> VC terminates thread -> VC generates Ecosystem PDF report.

---

## 18. Phased Implementation Roadmap

1. **Phase 2A — Identity, Security & Super Admin VC Lifecycle**:
   - Alembic migration (`users.login_id`, `users.token_version`, `vc_directive_*` tables).
   - Seed `vice_chancellor` role + `vc:*` permissions; implement `require_vice_chancellor`, `token_version` enforcement, `login_id` login, and explicit no-TOTP guard.
   - Build `/api/admin/vc/*` endpoints and Super Admin `VcAccountManagementPage`; harden `notifications.py` auth scoping.
2. **Phase 2B — VC Directives & Real-Time Communications**:
   - Implement `VcDirectivesService`, `VcDirectivesWsManager`, `/api/vc/directives/*`, `/api/directives/*`, attachment storage/download proxy, and `NotificationEngine` event templates.
   - Build `VcDirectivesPage` and `AuthorityDirectivesPage`.
3. **Phase 2C — Executive Command Centre & Analytics**:
   - Implement `VcIntelligenceService` and `/api/vc/{overview,pillars,authorities,analytics,audit-logs,documents,search}` endpoints.
   - Extend `CentralExecutiveReportService` (`AUTHORITY_PERFORMANCE`, `APPLICANT_STATISTICS`, `COMPARATIVE_PERIOD`) and expose `/api/vc/reports/*`.
   - Build the VC Command Centre frontend (`VcOverviewPage`, `VcPillarIntelligencePage`, `VcAuthorityDirectoryPage`, `VcExecutiveReportsPage`, `VcAnalyticsPage`, `VcAuditLogsPage`, `VcDocumentCentrePage`, `VcGlobalSearchPage`).
4. **Phase 2D — Verification, Security Audit & Governance Sign-Off**:
   - Run full negative RBAC / Dean-exclusive routing matrix, WebSocket isolation tests, storage security checks, and E2E Playwright verification.

---

## 19. Phase 2A Implementation Status (Completed — 2026-12-02)

Phase 2A (**VC Identity, Authentication & Super Admin Account Governance**) has been implemented and verified without disrupting existing authentication, 2FA, or Dean routing workflows:

- **Database Schema & Alembic Migration (`8b29c54e1037`)**:
  - `backend/alembic/versions/8b29c54e1037_add_vc_identity_login_id_and_token_version.py` (`down_revision = "8b29c54e1036"`) applied via `alembic upgrade head` (`8b29c54e1035 -> 8b29c54e1036 -> 8b29c54e1037 (head)`).
  - Added nullable, unique, indexed `users.login_id` (`VARCHAR(100)`) and non-null `users.token_version` (`INTEGER`, `server_default=1`) on `backend/app/models/user.py`.
- **Roles & Permissions (`backend/app/services/seed_service.py`)**:
  - Idempotently seeded `vice_chancellor` system role and 14 permissions (`vc:accounts:manage`, `vc:command:access`, `vc:overview:read`, `vc:directory:read`, `vc:analytics:read`, `vc:audit:read`, `vc:documents:read`, `vc:search:global`, `vc:reports:read`, `vc:reports:generate`, `vc:directives:create`, `vc:directives:manage`, `vc:directives:terminate`, `sama:vc:approve`).
  - Verified `vc:accounts:manage` is assigned exclusively to `super_admin`, all VC operational permissions (`VC_ONLY_PERMISSIONS`) are assigned exclusively to `vice_chancellor`, and zero VC accounts are auto-created during seeding (`vc_users = 0`).
- **Authentication, Session Revocation & WebSocket Compatibility**:
  - Extended `LoginRequest` (`backend/app/schemas/auth.py`) and `POST /api/auth/login` (`backend/app/api/routes/auth.py`) to authenticate via either institutional `email` or `login_id` with full backward compatibility and existing rate limiting.
  - Added explicit VC TOTP exemption in `TwoFactorService.is_2fa_mandatory_for_user` (`backend/app/services/two_factor_service.py`) without weakening `super_admin` or `authority` 2FA enforcement.
  - Embedded `tv` (`token_version`) in JWT claims (`_issue_authenticated_token`) and enforced `is_token_version_valid` across `get_current_user`, `get_optional_current_user` (`backend/app/api/dependencies.py`), `POST /api/auth/verify`, and NIVARAN WebSocket authentication (`committee_chat_websocket` in `backend/app/modules/atharva_veda/nivaran/router.py`).
  - Added strict `require_vice_chancellor` dependency in `backend/app/api/dependencies.py`.
- **Super Admin VC Account Governance API (`/api/admin/vc/accounts`)**:
  - Implemented `backend/app/schemas/vc_admin.py`, `backend/app/services/vc_admin_service.py`, and `backend/app/admin/vc_admin_router.py` (mounted in `backend/app/admin/router.py`), exposing `GET /accounts`, `POST /accounts`, `PATCH /accounts/{user_id}/disable`, `PATCH /accounts/{user_id}/reactivate`, and `POST /accounts/{user_id}/reset-credentials`—all strictly guarded by `require_super_admin_user`, incrementing `token_version` on disable/reset, and logging immutable `governance_identity` audit entries without exposing credentials.
- **Super Admin Frontend & Login Integration**:
  - Created `frontend/src/admin/types/vc.ts`, `frontend/src/admin/services/vcAdminService.ts`, and `frontend/src/admin/pages/vc/VcAccountManagementPage.tsx` (mounted at `/admin/vc` via `AdminRoute allowedRoles={['super_admin']}` in `frontend/src/App.tsx`, linked in `AdminSidebar.tsx` and `AdminDashboardPage.tsx`).
  - Updated `frontend/src/types/auth.ts`, `frontend/src/services/authService.ts`, `frontend/src/context/AuthContext.tsx` (`isViceChancellor`), `frontend/src/features/auth/AuthorityLoginPage.tsx` (Login ID + Password support), and `frontend/src/features/dashboard/VyasaDashboardPage.tsx`.
- **Deferred to Phases 2B–2D**:
  - Directive tables (`vc_directive_*`), live chat WebSocket manager, VC Executive Command Centre pages (`/vc/*`), reporting extensions, global search, and `notifications.py` strict auth hardening remain untouched and scheduled for Phases 2B–2C.

---

## 20. Phase 2B Implementation Status (Completed — 2026-12-02)

Phase 2B (**VC Directives & Real-Time Communications**) has been implemented and verified across database schema, backend APIs/WebSockets, notification security hardening, and frontend workspaces without affecting existing case-routing or Dean privileges:

- **Database Schema & Alembic Migration (`8b29c54e1038`)**:
  - Created `backend/app/models/vc_directive.py` (`VcDirectiveConversation`, `VcDirectiveMessage`, `VcDirectiveAttachment`, and status/category/priority/message/delivery enums) and exported all entities in `backend/app/models/__init__.py`.
  - Applied additive migration `backend/alembic/versions/8b29c54e1038_add_vc_directives_and_communications.py` (`down_revision = "8b29c54e1037"`) to PostgreSQL (`8b29c54e1038 (head)`), creating `vc_directive_conversations`, `vc_directive_messages`, and `vc_directive_attachments` with strict `CheckConstraint`, participant `ForeignKey`, and composite timeline indexes.
- **Notifications Auth Hardening & VC Directive Event Templates**:
  - Hardened `backend/app/api/routes/notifications.py` with mandatory `get_current_user` + strict `_resolve_strict_user_id` scoping (`403 Forbidden` on cross-user queries) on `GET /api/notifications`, `GET /api/notifications/summary`, `PATCH /{notification_id}/read`, `POST /mark-all-read`, and `GET/PUT /preferences`, plus `require_super_admin_user` on `POST /api/notifications` and `POST /api/notifications/events`.
  - Registered the `VC_DIRECTIVES` pillar in `backend/app/services/notifications/registry.py` with event definitions and templates for `vc_directive.created`, `vc_directive.message_sent`, `vc_directive.authority_replied`, `vc_directive.acknowledged`, and `vc_directive.terminated`, dispatched through `NotificationEngine` + `EmailOutbox`.
- **VC Directives Service, Storage & Real-Time WebSocket Infrastructure**:
  - Implemented `backend/app/services/vc_directives_ws.py` (`VcDirectivesWsManager`) mirroring `CommitteeChatConnectionManager` with single-use 60-second tickets (no JWT in WS query strings), `Sec-WebSocket-Protocol` / cookie fallback, `token_version` validation, participant isolation, sliding-window rate limiting, and dead-socket pruning.
  - Implemented `backend/app/schemas/vc_directive.py`, `backend/app/services/vc_directives_service.py` (`VcDirectivesService`), and `backend/app/api/routes/vc_directives.py` (mounted in `backend/app/api/router.py`), exposing `/api/vc/directives/*` (`require_vice_chancellor`), `/api/directives/*` (participant-isolated), attachment upload/download via `storage_service` (`vc-directives/{conversation_id}/` private keys, magic-byte validation, filename sanitization, 25 MB cap, SHA-256 checksums, `FileResponse`), delivery/read receipts (`SENT` -> `DELIVERED` -> `READ`), VC-only termination (`TERMINATED` read-only archival lock, `SYSTEM_TERMINATION` event, zero `DELETE` endpoints), and zero imports from grievance routing (`DynamicRoutingEngine`).
- **Frontend UI, Guards & Navigation**:
  - Created `frontend/src/types/vcDirective.ts`, `frontend/src/services/vcDirectiveService.ts`, `frontend/src/components/auth/VcRoute.tsx`, `frontend/src/features/directives/useDirectiveWebSocket.ts`, `frontend/src/features/directives/DirectiveThreadPane.tsx`, `frontend/src/features/vc/pages/VcDirectivesPage.tsx` (`/vc/directives`), and `frontend/src/features/directives/AuthorityDirectivesPage.tsx` (`/directives`).
  - Wired routes in `frontend/src/App.tsx` and navigation items in `frontend/src/config/navigation.ts` (`getVcNavItems`, `getRoleDashboardDestination`) and `frontend/src/components/layout/UnifiedSidebar.tsx` (`VC Directives & Communications` for VC; `VC Directives` for eligible authorities).
- **Deferred to Phase 2C–2D**:
  - VC Executive Overview, Pillar Intelligence, Authority Directory Hub, Performance Analytics, Audit Log Explorer, Document Centre, Global Search, and `CentralExecutiveReportService` VC extensions remain untouched and scheduled for Phase 2C.
