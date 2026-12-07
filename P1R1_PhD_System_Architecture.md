# P1R1 — VYASAᴺ SAMIKSHA Ph.D. Process Management: System Architecture

**Document:** `P1R1_PhD_System_Architecture.md`  
**Revision:** `R1` (Cross-document consistency & reliability corrections)  
**Phase:** P1 — Design-Only Specification (Zero Implementation)  
**Reference Verification Audit:** [P0_PhD_Architecture_Verification_Report.md](file:///c:/Projects/VYASA/P0_PhD_Architecture_Verification_Report.md)  
**Date:** 2026-12-03 (IST)

---

## 1. Architectural Overview & Core Boundaries

The **SAMIKSHA Ph.D. Process Management System** operates inside VYASAᴺ's `sama_veda` pillar (`backend/app/modules/sama_veda/phd/` and `frontend/src/modules/sama-veda/phd/`).

### Fact vs. Design Proposal vs. Pending Assumption Separation
- **Verified Repository Facts (from P0 & Code Inspection):**
  - `DynamicRoutingEngine.resolve_subject_route()` maps `Subject` → `SubjectCluster` (`N:1`) → `NivaranAuthority(ASSISTANT_DEAN)` (`1:1 unique`) without checking `User.is_active`, and `resolve_dean_route()` lacks `ORDER BY` across multiple active Deans.
  - `require_sama_veda_access` only calls `get_current_user`; `require_permission` grants `super_admin` automatic bypass; `DualModeOutletLayout` allows guest access.
  - `NotificationEngine.process_event()` calls `db.commit()` directly inside execution ([engine.py](file:///c:/Projects/VYASA/backend/app/services/notifications/engine.py#L236)), checks `target_user.is_active`, and lets `EmailDeliveryAdapter` mark emails `SKIPPED` if `NotificationPreference.email_enabled == False`.
  - `EmailOutboxWorker` (`run_email_worker.py`) is not launched by `Dockerfile` or `render.yaml`; `NEON_DEV` showed `45 PENDING / 0 SENT` emails. Live `DIGITALOCEAN_PROD` DB/Spaces/worker configuration remains **BLOCKED** pending production access.
- **Design Proposals (This P1R1 Package):** 15 `sama_phd_*` PostgreSQL tables, `PhdRoutingAdapter`, `sama_veda/phd/dependencies.py`, advisory-locked two-stage reminder event/attempt architecture, private vault versioning with partial unique index, and authenticated `WorkspaceShell` screens.
- **Pending Policy Sign-Offs:** `PBD-01`–`PBD-07` and `P1-A`–`P1-E` (tracked in [P1R1_PhD_Risks_Open_Decisions.md](file:///c:/Projects/VYASA/P1R1_PhD_Risks_Open_Decisions.md)).

---

## 2. High-Level System Architecture Diagram

```mermaid
flowchart TB
    subgraph Client["Frontend: React + TypeScript + WorkspaceShell + @vyasa/ui"]
        Shell["WorkspaceShell + UnifiedSidebar (getSamikshaNavItems)"]
        Guard["AuthorityScopedRoute (Outside DualModeOutletLayout)"]
        Screens["PhdDashboard | Directory | Detail (Tabs 1-7) | DeanQueue | VC e-Office | Reports & Reminders | VIVA | Directives"]
        Shell --> Guard --> Screens
    end

    subgraph Backend["Backend: FastAPI (/api/modules/sama-veda/phd/*)"]
        Router["sama_veda/phd/router.py (mounted on sama_veda/router.py)"]
        Deps["sama_veda/phd/dependencies.py (NivaranAuthority + VC + Dynamic Cluster Scope)"]
        Svc_Core["candidate_service + step1_service (Multi-Round Dean & VC e-Office)"]
        Svc_Eval["step2_service (Dispatch, 3 Experts, Reports, Late Archive, VIVA Closure)"]
        Svc_Dir["directive_service (Dean <-> Assistant Dean Directives)"]
        Svc_Doc["document_service (Versioned Private Vault + Positive-Allowlist Stream)"]
        Svc_Rem["reminder_service (IST Daily Scanner: Advisory Lock + Event/Attempt Split)"]
        Router --> Deps --> Svc_Core & Svc_Eval & Svc_Dir & Svc_Doc
    end

    subgraph Reused["Reused VYASA Core Services"]
        RouteAdp["PhdRoutingAdapter -> DynamicRoutingEngine + User.is_active + All Active Deans"]
        Notify["NotificationEngine (Pillar: SAMIKSHA_PHD — post-commit dispatch)"]
        Outbox["EmailOutbox + EmailOutboxWorker (run_email_worker.py -> Brevo v3)"]
        Store["storage_service (ACL='private', Magic Bytes, SHA-256)"]
        Audit["CentralAuditService (audit_logs, in-tx atomic)"]
    end

    subgraph DB["PostgreSQL (Session TZ: Asia/Kolkata)"]
        Existing["Reused: users, roles, nivaran_authorities, nivaran_subject_clusters, nivaran_subjects, applicant_profiles"]
        PhdDB["New Namespace: sama_phd_* (15 tables)"]
    end

    Screens -->|Authenticated JSON + Multipart + Blob Stream| Router
    Svc_Core & Svc_Eval & Svc_Dir & Svc_Rem --> RouteAdp --> Existing
    Svc_Core & Svc_Eval & Svc_Dir & Svc_Doc & Svc_Rem --> PhdDB
    Svc_Core & Svc_Eval & Svc_Dir & Svc_Doc & Svc_Rem --> Audit
    Svc_Doc --> Store
    Svc_Core & Svc_Eval & Svc_Dir & Svc_Rem -->|After Domain Commit| Notify --> Outbox
```

---

## 3. Target Module Blueprint (Proposed Structure)

- **Backend:** `backend/app/modules/sama_veda/phd/` (`__init__.py`, `dependencies.py`, `router.py`, `models/{enums,registry,candidate,step1,evaluation,directive}.py`, `schemas/*`, `services/{routing_adapter,candidate_service,step1_service,step2_service,directive_service,document_service,reminder_service}.py`).
- **Frontend:** `frontend/src/modules/sama-veda/phd/` (`routes.tsx`, `types/phd.ts`, `services/phdApi.ts`, `hooks/usePhdRoleContext.ts`, `components/*`, `pages/*`).

### Critical Architectural Safeguards (P1R1 Additions)
1. **Post-Commit Notification Boundary:** Because `NotificationEngine.process_event()` invokes `db.commit()`, domain services MUST commit the business state transition (`sama_phd_*` + `CentralAuditService` rows) *first*, and invoke notification dispatch cleanly afterward (with reminder event status updated atomically) so failed notification dispatch never rolls back or partially commits candidate state.
2. **Reminder Obligation vs. Attempt Split:** Daily overdue scans create one `sama_phd_reminder_events` obligation per `(evaluation_id, reminder_date_ist)` and append `sama_phd_reminder_attempts` rows for each dispatch/block outcome, enabling safe same-day retry after transient outages or Assistant Dean activation without creating duplicate reminders.
3. **Multi-Round Preservation Everywhere:** Step 1 Dean rounds (`sama_phd_step1_approvals`), VC e-Office rounds (`sama_phd_vc_eoffice_records`), document versions (`sama_phd_documents`), expert slot assignments (`sama_phd_expert_assignments`), and optional VIVA reschedules (`sama_phd_viva_schedules`) all use partial unique indexes (`WHERE is_current = TRUE` / `WHERE decision = 'PENDING'`) so historical records are never overwritten.
4. **Post-Dispatch Subject Lock:** Ordinary candidate metadata updates block changing `subject_id` once thesis dispatch begins; subject corrections post-dispatch use a dedicated approved flow (**P1-C**), cleanly separated from Super Admin cluster transfers.

---

## 4. End-to-End Cross-Role Interaction Flow

```mermaid
sequenceDiagram
    autonumber
    actor Mgr as Manager
    actor Dean as Dean
    actor VC as VC / e-Office (Tracked)
    actor AD as Assistant Dean (Subject Cluster)
    participant API as SAMIKSHA Ph.D. Services
    participant Rem as IST Reminder Scanner + OutboxWorker

    Mgr->>API: Create Candidate (subject_id, reg_no, supervisor, centre)
    API-->>API: Validate Subject -> Cluster -> Assistant Dean (User.is_active)
    Mgr->>API: Upload QC Docs + Save Committee Review -> Submit Step 1
    API->>Dean: Notify Step 1 Pending Approval (SAMIKSHA_PHD)

    alt Dean Returns / Rejects
        Dean->>API: Return for Correction (RETURNED_BY_DEAN) or Reject
        API->>Mgr: Notify Return/Rejection
    else Dean Approves Step 1
        Dean->>API: Approve Step 1 (DEAN_APPROVED)
        Mgr->>API: Record VC e-Office Round (VC_EOFFICE_PENDING -> VC_APPROVED + Proof | VC_RETURNED)
        Note over Mgr,VC: VC_RETURNED stays distinct from RETURNED_BY_DEAN; multi-round history preserved
    end

    Mgr->>API: Record Thesis Sent Date + Dispatch Proof + 3 Experts (Slots 1..3)
    Note over API: Reports timer starts from Thesis Sent Date (initial 3 experts); Subject locked on ordinary edits

    opt Dean Oversight Directive
        Dean->>API: Issue Candidate Directive
        API->>AD: Route Dynamically to Current Cluster Assistant Dean
        AD->>API: Formal Response + Optional Attachment
        Dean->>API: Review & Close Directive
    end

    loop Daily IST Scan (Advisory Lock + Event/Attempt Dedupe)
        Rem->>API: Scan PENDING evaluations where days_pending > 15 (Day 16+)
        alt Mapped Assistant Dean Active
            Rem->>AD: Send In-App + Brevo Email (Attempt -> DISPATCHED)
        else Inactive / Unassigned / Transient Error
            Rem->>Dean: Alert Configuration Block / Mark Attempt FAILED_NEEDS_RETRY for same-day retry
        end
    end

    Mgr->>API: Record Reports (Slots 1, 2, 3) / Replace Expert / Archive Late Report on Superseded Slot
    Note over API: 3/3 Current Experts RECEIVED -> READY_FOR_VIVA
    Mgr->>API: Select 1 of 3 Current Experts + Future/Today VIVA Date
    API-->>API: DB + FOR UPDATE Verify 3/3 Received -> Set Candidate CLOSED
```
