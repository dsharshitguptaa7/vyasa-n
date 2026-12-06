# P1 — VYASAⁿ SAMIKSHA Ph.D. Process Management: System Architecture

**Document:** `P1_PhD_System_Architecture.md`  
**Phase:** P1 — Complete Technical & Functional Design (Design-Only; Zero Implementation)  
**Target Module:** `sama_veda` (SAMIKSHA) — Internal Ph.D. Process Management Subsystem  
**Reference Verification Audit:** [P0_PhD_Architecture_Verification_Report.md](file:///c:/Projects/VYASA/P0_PhD_Architecture_Verification_Report.md)  
**Date:** 2026-12-03 (IST)

---

## 1. Architectural Vision & Boundaries

The **SAMIKSHA Ph.D. Process Management System** is an **internal university administration platform** embedded inside VYASAⁿ's **Sama Veda (SAMIKSHA)** pillar. Unlike existing public-facing SAMIKSHA features (research publications, bulletins, public certificate verification), this subsystem handles strictly internal post-registration Ph.D. quality-check governance, thesis evaluation tracking, overdue reminders, Dean–Assistant Dean directives, and VIVA scheduling.

### Core Architectural Tenets
1. **Strict Internal Boundary (Zero Candidate Surface):** No candidate login, candidate self-registration, candidate portal, or public tracking links. Access is restricted to appointed institutional authorities (`MANAGER`, `ASSISTANT_DEAN`, `DEAN`) and `VICE_CHANCELLOR`. Platform `super_admin` configures subject/cluster/authority mappings in Atharva Admin, without automatic operational access to Ph.D. workflows.
2. **Zero Infrastructure Duplication:** Reuse VYASAⁿ's existing JWT/2FA authentication (`get_current_user`), institutional authority directory (`nivaran_authorities`), subject/cluster mapping (`nivaran_subjects`, `nivaran_subject_clusters`), private object storage proxy (`storage_service`), unified notifications (`NotificationEngine`, `NotificationPillarRegistry`, `EmailOutbox`, `EmailOutboxWorker`), and audit trail (`CentralAuditService`).
3. **Clean Separation from Guest Shell:** Existing `/modules/sama-veda` routes render inside `<DualModeOutletLayout />` ([App.tsx](file:///c:/Projects/VYASA/frontend/src/App.tsx#L364-L374)), which allows unauthenticated browsing. All `/modules/sama-veda/phd/*` routes MUST sit inside `PersistentWorkspaceOrGuestOutlet` wrapped in `<AuthorityScopedRoute>` ([AuthorityScopedRoute.tsx](file:///c:/Projects/VYASA/frontend/src/components/auth/AuthorityScopedRoute.tsx)), sharing `WorkspaceShell` and `UnifiedSidebar`.
4. **Dynamic Jurisdiction + Historical Immutability:** Assistant Dean jurisdiction is resolved dynamically at read/action/reminder time through `Subject → SubjectCluster → Assistant Dean` (augmented with `User.is_active` and `not User.is_deleted` checks), while historical approvals, expert assignments, document versions, directive threads, and reminder dispatches capture immutable snapshots and use `ondelete="RESTRICT"` foreign keys.

---

## 2. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend: VYASA Web App (React + TypeScript + @vyasa/ui)"]
        UI_Shell["WorkspaceShell + UnifiedSidebar (getSamikshaNavItems)"]
        UI_Guard["AuthorityScopedRoute (MANAGER | ASSISTANT_DEAN | DEAN | VICE_CHANCELLOR)"]
        UI_Mgr["Manager Workspace (Candidates, Step 1, Dispatch, Experts, Reports, VIVA)"]
        UI_AD["Assistant Dean Workspace (Assigned Subjects, Overdue Reports, Directives)"]
        UI_Dean["Dean Workspace (Step 1 Approvals, Monitoring, Directives)"]
        UI_VC["VC Workspace (Approval Overview, e-Office Tracking)"]
        UI_Shell --> UI_Guard
        UI_Guard --> UI_Mgr
        UI_Guard --> UI_AD
        UI_Guard --> UI_Dean
        UI_Guard --> UI_VC
    end

    subgraph API["Backend: FastAPI (/api/modules/sama-veda/phd/*)"]
        Router["sama_veda/phd/router.py (mounted on sama_veda/router.py)"]
        AuthDep["sama_veda/phd/dependencies.py (NivaranAuthority + VC + Cluster Scope)"]
        Svc_Cand["Candidate & Master Registry Service"]
        Svc_Step1["Step 1 Quality Check & VC e-Office Service"]
        Svc_Step2["Step 2 Dispatch, Experts, Reports & VIVA Service"]
        Svc_Dir["Dean-Assistant Dean Directive Service"]
        Svc_Doc["Ph.D. Private Document Vault Service"]
        Svc_Rem["Daily IST Reminder Scanner (Advisory Lock + Dedupe)"]

        Router --> AuthDep
        AuthDep --> Svc_Cand
        AuthDep --> Svc_Step1
        AuthDep --> Svc_Step2
        AuthDep --> Svc_Dir
        AuthDep --> Svc_Doc
    end

    subgraph Shared["Reused VYASA Core Infrastructure"]
        Routing["PhD Subject Route Wrapper + DynamicRoutingEngine"]
        Notify["NotificationEngine (Pillar: SAMIKSHA_PHD)"]
        Outbox["EmailOutbox + EmailOutboxWorker (run_email_worker.py)"]
        Brevo["BrevoEmailProvider (HTTPS v3 API)"]
        Storage["storage_service (Spaces ACL='private' / Local Cache)"]
        Audit["CentralAuditService (audit_logs)"]
    end

    subgraph DB["PostgreSQL (Asia/Kolkata session timezone)"]
        Existing["Reused Tables: users, roles, nivaran_authorities, nivaran_subject_clusters, nivaran_subjects, applicant_profiles"]
        NewTables["New Namespace: sama_phd_* (14 tables)"]
    end

    UI_Mgr -->|REST JSON + Multipart| Router
    UI_AD -->|REST JSON + Multipart| Router
    UI_Dean -->|REST JSON + Multipart| Router
    UI_VC -->|REST JSON| Router

    Svc_Cand --> Routing
    Svc_Step1 --> Notify
    Svc_Step2 --> Notify
    Svc_Dir --> Notify
    Svc_Rem --> Routing
    Svc_Rem --> Notify
    Notify --> Outbox
    Outbox --> Brevo
    Svc_Doc --> Storage
    Svc_Cand --> Audit
    Svc_Step1 --> Audit
    Svc_Step2 --> Audit
    Svc_Dir --> Audit

    Routing --> Existing
    Svc_Cand --> NewTables
    Svc_Step1 --> NewTables
    Svc_Step2 --> NewTables
    Svc_Dir --> NewTables
    Svc_Doc --> NewTables
    Svc_Rem --> NewTables
```

---

## 3. Target Repository Layout (Proposed Blueprint — Not Yet Created)

### Backend (`backend/app/modules/sama_veda/phd/`)
Compatible with [sama_veda/README.md](file:///c:/Projects/VYASA/backend/app/modules/sama_veda/README.md) and mounted inside [sama_veda/router.py](file:///c:/Projects/VYASA/backend/app/modules/sama_veda/router.py) under `prefix="/modules/sama-veda"` + sub-router `prefix="/phd"`:

```text
backend/app/modules/sama_veda/phd/
├── __init__.py
├── dependencies.py           # Ph.D. role, active User, and cluster jurisdiction dependencies
├── router.py                 # FastAPI APIRouter(prefix="/phd") aggregating sub-routers or endpoints
├── models/
│   ├── __init__.py           # Exported into app/models/__init__.py for Alembic discovery
│   ├── enums.py              # Workflow stage, Step 1/2/e-Office/Report/Directive/Document enums
│   ├── registry.py           # ResearchCentre, PhdSupervisor
│   ├── candidate.py          # PhdCandidate, PhdCandidateStageHistory, PhdDocument
│   ├── step1.py              # PhdCommitteeReview, PhdStep1Approval, PhdVcEofficeRecord
│   ├── evaluation.py         # PhdExpertAssignment, PhdExpertEvaluation, PhdReminderLog, PhdVivaSchedule
│   └── directive.py          # PhdDirective, PhdDirectiveMessage
├── schemas/
│   ├── __init__.py
│   ├── common.py
│   ├── registry.py
│   ├── candidate.py
│   ├── step1.py
│   ├── step2.py
│   ├── directive.py
│   └── dashboard.py
└── services/
    ├── __init__.py
    ├── routing_adapter.py    # Wrapper over DynamicRoutingEngine validating User.is_active & multi-Dean rules
    ├── candidate_service.py  # Candidate CRUD, uniqueness, stage guards, KPI aggregation
    ├── step1_service.py      # Committee reviews, Manager->Dean approval rounds, VC e-Office tracking
    ├── step2_service.py      # Thesis dispatch, 3-slot expert assignment/replacement, reports, VIVA closure
    ├── directive_service.py  # Dean <-> Assistant Dean formal directives and responses
    ├── document_service.py   # storage_service integration, versioning, positive-allowlist streaming
    └── reminder_service.py   # Daily IST overdue scanner + NotificationEngine/EmailOutbox dispatch
```

### Frontend (`frontend/src/modules/sama-veda/phd/`)
Compatible with [frontend/src/modules/sama-veda/routes.tsx](file:///c:/Projects/VYASA/frontend/src/modules/sama-veda/routes.tsx) and registered inside `PersistentWorkspaceOrGuestOutlet` in [App.tsx](file:///c:/Projects/VYASA/frontend/src/App.tsx#L376-L535):

```text
frontend/src/modules/sama-veda/phd/
├── routes.tsx                # Role-scoped nested <Route> definitions wrapped in AuthorityScopedRoute
├── types/
│   └── phd.ts                # TypeScript interfaces mirroring backend Pydantic schemas
├── services/
│   └── phdApi.ts             # Authenticated HTTP client + multipart upload + blob download helpers
├── hooks/
│   └── usePhdRoleContext.ts  # Resolves Manager / Assistant Dean / Dean / VC operational capabilities
├── components/
│   ├── PhdStageBadge.tsx
│   ├── SubjectAuthorityPreview.tsx
│   ├── Step1TimelineCard.tsx
│   ├── VcEofficeModal.tsx
│   ├── ExpertSlotCard.tsx
│   ├── ExpertReplacementModal.tsx
│   ├── ReportUploadModal.tsx
│   ├── VivaScheduleModal.tsx
│   ├── DocumentVaultPanel.tsx
│   └── DirectiveThreadPanel.tsx
└── pages/
    ├── PhdDashboardPage.tsx          # Role-adaptive overview dashboard
    ├── CandidateDirectoryPage.tsx    # Searchable/filterable ledger (scoped for Assistant Dean)
    ├── CandidateCreatePage.tsx       # Manager candidate onboarding + live Subject->AD resolution preview
    ├── CandidateDetailPage.tsx       # Tabbed dossier (Overview, Step 1, Step 2/Experts, Directives, Documents, History)
    ├── DeanApprovalQueuePage.tsx     # Dean Step 1 queue + VC e-Office overview
    ├── AssistantDeanOverduePage.tsx  # Assistant Dean overdue (>15d) reports & reminder log view
    ├── DirectivesConsolePage.tsx     # Dean & Assistant Dean formal directives console
    └── VcEofficeOverviewPage.tsx     # VC read-only/e-Office tracking view
```

---

## 4. Infrastructure Reuse & Integration Boundaries

| Capability | Existing VYASAⁿ Component | Verified Behaviour (P0) | Ph.D. Integration Strategy |
| :--- | :--- | :--- | :--- |
| **Authentication & Sessions** | [dependencies.py](file:///c:/Projects/VYASA/backend/app/api/dependencies.py) (`get_current_user`) | JWT + token_version + 2FA/password-reset gateway; rejects inactive/deleted users | Reuse directly for all API endpoints; never bypass or build separate auth |
| **Subject & Cluster Mapping** | `nivaran_subjects`, `nivaran_subject_clusters`, [routing_service.py](file:///c:/Projects/VYASA/backend/app/modules/atharva_veda/nivaran/services/routing_service.py) | N:1 subject->cluster; 1:1 cluster->`assistant_dean_id`; `resolve_subject_route()` ignores `User.is_active`; `resolve_dean_route()` lacks `ORDER BY` | Store mandatory `subject_id` FK on candidate; build `PhdRoutingAdapter` that wraps `resolve_subject_route()`, additionally asserts `User.is_active == True` and `not User.is_deleted`, and queries all active `DEAN`s deterministically |
| **Authority Roles** | `NivaranAuthority.role` (`MANAGER`, `ASSISTANT_DEAN`, `DEAN`), `User.roles` (`vice_chancellor`) | Protected by `require_atharva_*` dependencies; `require_sama_veda_access` is only a placeholder | Create `sama_veda/phd/dependencies.py` using `NivaranAuthority` + `User.is_active` + `vice_chancellor` checks; exclude `super_admin` & `sama_content_*` from operational Ph.D. endpoints |
| **File Storage** | [storage/__init__.py](file:///c:/Projects/VYASA/backend/app/core/storage/__init__.py) (`storage_service`) | Supports Spaces (`ACL="private"`, 300s presigned) and local disk; enforces magic-byte check, 120-char filename sanitization, SHA-256 | Store all files under `subfolder=f"sama_veda/phd/{candidate_id}"`; serve exclusively via authenticated `FileResponse` endpoints with strict positive allowlists |
| **Notifications & Email** | [engine.py](file:///c:/Projects/VYASA/backend/app/services/notifications/engine.py), [email_worker.py](file:///c:/Projects/VYASA/backend/app/workers/email_worker.py) | `NotificationPillarRegistry` supports new pillars; `EmailOutbox` tracks async Brevo jobs; worker not auto-started in `Dockerfile`/`render.yaml` | Register `"SAMIKSHA_PHD"` pillar; enqueue reminders through `NotificationEngine`; require production verification of `run_email_worker.py` + advisory lock + `sama_phd_reminder_logs` unique constraint |
| **Audit Logging** | [audit_service.py](file:///c:/Projects/VYASA/backend/app/services/audit_service.py) (`CentralAuditService`) | Atomic in-transaction or standalone `audit_logs` rows with secret redaction and `module="sama_veda"` | Record `CentralAuditService.log(..., module="sama_veda", ...)` on every state mutation, upload/download, directive, reminder, and cancellation |
| **Frontend Layout & Kit** | `WorkspaceShell`, `UnifiedSidebar`, `@vyasa/ui`, `WorkflowActionModal` | Authenticated sidebar (`getSamikshaNavItems`), `AuthorityScopedRoute` guard | Register Ph.D. items in `getSamikshaNavItems(auth)` visible strictly to `MANAGER`, `ASSISTANT_DEAN`, `DEAN`, `VICE_CHANCELLOR` |

---

## 5. End-to-End Cross-Role Interaction Flow

```mermaid
sequenceDiagram
    autonumber
    actor Mgr as Manager
    actor Dean as Dean
    actor VC as VC / e-Office (Tracked)
    actor AD as Assistant Dean (Subject Cluster)
    participant Sys as SAMIKSHA PhD Backend
    participant Job as Daily IST Scanner + OutboxWorker

    Mgr->>Sys: Create Candidate (subject_id, registration_number, supervisor, centre)
    Sys-->>Sys: Resolve Subject -> Cluster -> Assistant Dean (Preview/Verify)
    Mgr->>Sys: Upload QC Docs + Record Committee Review
    Mgr->>Sys: Submit Step 1 Case to Dean
    Sys->>Dean: Notify Step 1 Pending Approval (SAMIKSHA_PHD)

    alt Dean Returns or Rejects
        Dean->>Sys: Return for Correction / Reject + Remarks
        Sys->>Mgr: Notify Return/Rejection
    else Dean Approves Step 1
        Dean->>Sys: Approve Step 1 + Remarks
        Sys->>Mgr: Notify Dean Approved (Ready for e-Office Tracking)
        Mgr->>Sys: Record VC e-Office Status + Ref + Proof Document (Manual Tracking)
        Note over Mgr,VC: No external e-Office API assumed
    end

    Note over Mgr,Sys: Step 2 Begins on Thesis Sent Date
    Mgr->>Sys: Record Thesis Sent Date + Dispatch Doc + 3 Experts (Slots 1..3)
    opt Dean Oversight Directive
        Dean->>Sys: Issue Directive on Candidate
        Sys->>AD: Route Dynamically via Subject -> Cluster -> Assistant Dean
        AD->>Sys: Submit Response + Remarks + Optional Attachment
        Dean->>Sys: Review & Close Directive
    end

    loop Daily at 09:00 IST (Advisory Lock + Date Dedupe)
        Job->>Sys: Scan Pending Evaluations where today_ist() - baseline_date > 15
        Sys->>AD: Send In-App + Brevo Email Reminder (Day 16+)
    end

    Mgr->>Sys: Record Individual Expert Reports (Slots 1, 2, 3) / Replace Expert if needed
    Note over Mgr,Sys: When All 3 Current Experts Have Received Reports
    Mgr->>Sys: Select 1 of the 3 Current Experts + Record VIVA Date
    Sys-->>Sys: Verify 3/3 Reports Received + Expert in Candidate Panel -> Close Case (CLOSED)
```

---

## 6. Key Design Constraints Carried Forward from P0 Audit

1. **`User.is_active` Enforcement:** Because `NEON_DEV` showed 6 of 10 Subject Cluster Assistant Deans linked to inactive `users` rows (`is_active = False`) while `NivaranAuthority.is_active = True`, all Ph.D. routing queries MUST join `User` and enforce `User.is_active.is_(True)` and `User.is_deleted.is_(False)`.
2. **Multi-Dean Deterministic Handling:** Because `NEON_DEV` has 4 active `DEAN` authority records, Step 1 Dean endpoints must accept **any** active `DEAN` (never hardcoding `resolve_dean_route().first()`), and Step 1 approval notifications must target **all** active `DEAN`s whose `User.is_active == True`.
3. **Unresolved Replacement Timer Baseline:** Replaced-expert reminder timer baseline (`Original Thesis Sent Date` vs `Replacement Expert Dispatch Date`) remains an explicit **Pending Business Decision**. Both options are cleanly designed into the schema and reminder service contracts without choosing either silently.
