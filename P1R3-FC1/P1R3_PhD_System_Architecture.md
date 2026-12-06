# P1R3-FC1 — VYASAⁿ SAMIKSHA Ph.D. Process Management: System Architecture

**Document:** `P1R3_PhD_System_Architecture.md`  
**Revision:** `R3-FC1` (Updated from P1R3 for `FC1-02` removal of redundant override reverse FK & `FC1-01`/`FC1-03`/`FC1-04` alignment)  
**Phase:** Design-Only Specification (Zero Implementation)  
**Reference Verification Audit:** [P0_PhD_Architecture_Verification_Report.md](file:///c:/Projects/VYASA/P0_PhD_Architecture_Verification_Report.md)  
**Date:** 2026-12-03 (IST)

> **Focused Correction Summary (`P1R3 → P1R3-FC1`):**
> - **FC1-02:** Updated relational integrity notes cleanly to reflect elimination of circular override FK (single directional composite FK from `sama_phd_viva_schedules.override_request_id` -> `sama_phd_viva_date_override_requests(candidate_id, id)` + partial unique single-consumption index).
> - Preserved existing FastAPI + SQLAlchemy + PostgreSQL + SAMIKSHA + NIVARAN + `storage_service` + `NotificationEngine`/`EmailOutbox` architecture unchanged.

---

## 1. Preserved Architectural Foundation

- **Backend:** `backend/app/modules/sama_veda/phd/` mounted on [sama_veda/router.py](file:///c:/Projects/VYASA/backend/app/modules/sama_veda/router.py) (`/api/modules/sama-veda/phd/*`).
- **Frontend:** `frontend/src/modules/sama-veda/phd/` inside `PersistentWorkspaceOrGuestOutlet` + `<AuthorityScopedRoute>`, strictly outside `DualModeOutletLayout`.
- **Reused VYASA Core Services:** `get_current_user`, `nivaran_subjects`/`nivaran_subject_clusters`/`nivaran_authorities` wrapped by `PhdRoutingAdapter` (`User.is_active == True`, `not User.is_deleted`, deterministic multi-Dean query), `storage_service` (`ACL="private"`), `NotificationEngine` (`SAMIKSHA_PHD` pillar, strictly post-commit), `EmailOutbox` + `EmailOutboxWorker`, and `CentralAuditService`.

---

## 2. System Architecture Diagram

```mermaid
flowchart TB
    subgraph Client["Frontend: WorkspaceShell + UnifiedSidebar + @vyasa/ui"]
        Guard["AuthorityScopedRoute (Outside DualModeOutletLayout)"]
        UI["PhdDashboard | Directory | Detail | DeanQueue | VC e-Office | Overdue & Reminders | VIVA | Directives"]
        Guard --> UI
    end

    subgraph Backend["FastAPI Ph.D. Module (/api/modules/sama-veda/phd/*)"]
        Router["phd/router.py + phd/dependencies.py (Dynamic Cluster Scope)"]
        Svc1["candidate_service + subject_correction_service (P1-C)"]
        Svc2["step1_service (Dean Rounds + Immutable VC e-Office Rounds)"]
        Svc3["step2_service (Dispatch, 3 Experts, Reports, Late Archive P1-D, VIVA + Override PBD-08)"]
        Svc4["directive_service + document_service (Single-Current Partial Index)"]
        Svc5["reminder_service (Advisory Lock + Same-Day Event Recovery + Outbox Monitor)"]
        Router --> Svc1 & Svc2 & Svc3 & Svc4
    end

    subgraph Reused["Reused VYASA Core Services"]
        Route["PhdRoutingAdapter -> DynamicRoutingEngine + User.is_active"]
        Notif["NotificationEngine (SAMIKSHA_PHD, Post-Commit)"]
        Outbox["EmailOutbox + EmailOutboxWorker (Brevo v3)"]
        Store["storage_service (ACL='private')"]
        Audit["CentralAuditService"]
    end

    subgraph DB["PostgreSQL (Session TZ: Asia/Kolkata)"]
        Existing["Reused: users, roles, nivaran_authorities, nivaran_subject_clusters, nivaran_subjects, applicant_profiles"]
        New["sama_phd_* (16 core tables + optional sama_phd_viva_date_override_requests; acyclic except candidate<->document use_alter)"]
    end

    UI -->|REST JSON + Multipart + Auth Blob| Router
    Svc1 & Svc2 & Svc3 & Svc5 --> Route --> Existing
    Svc1 & Svc2 & Svc3 & Svc4 & Svc5 --> New
    Svc1 & Svc2 & Svc3 & Svc4 & Svc5 --> Audit
    Svc4 --> Store
    Svc1 & Svc2 & Svc3 & Svc4 & Svc5 -->|Post-Commit Dispatch| Notif --> Outbox
```

---

## 3. End-to-End Architectural Sequence

```mermaid
sequenceDiagram
    autonumber
    actor Mgr as Manager
    actor Dean as Dean
    actor AD as Assistant Dean
    participant Svc as Ph.D. Backend Services
    participant Job as IST Reminder Scanner + OutboxWorker

    Mgr->>Svc: Create Candidate (P1-E Option A or B)
    Mgr->>Svc: Upload QC Docs (POST /candidates/{candidate_id}/documents) + Committee Review -> Submit Step 1
    Dean->>Svc: Approve / Return / Reject (PBD-05 Option A locks edits/resubmit vs Option B permits revision)

    Mgr->>Svc: VC e-Office Round (INITIATE_ONLY -> /decision OR INITIATE_WITH_DECISION atomic frozen)
    Mgr->>Svc: Step 2 Dispatch -> Event STEP2_THESIS_DISPATCHED -> Stage REPORTS_PENDING

    loop Daily IST Scan (Advisory Lock + Single-Event Same-Day Recovery)
        Job->>Svc: Scan active PENDING evaluations (today_ist() - baseline > 15)
        alt BLOCKED_UNROUTABLE
            Svc->>Job: Write BLOCKED attempt -> same-day retry reuses existing event row when active AD resolves
        else Active AD Resolved
            Svc->>AD: Dispatch 1 IN_APP + 1 EMAIL (or surface dynamic attempt_count/max_attempts failure)
        end
    end

    Mgr->>Svc: Record 3/3 Current Reports (P1-D governs late replaced reports)
    opt PBD-08 Option C Override Required
        Mgr->>Svc: Request Past VIVA Date Override (INITIAL_SCHEDULE | RESCHEDULE) -> Dean Approves
    end
    Mgr->>Svc: Schedule VIVA (FOR UPDATE verifies 3/3 + 1 of 3 active + consumes override atomically) -> CLOSED
```
