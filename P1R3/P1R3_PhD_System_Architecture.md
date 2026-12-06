# P1R3 — VYASAⁿ SAMIKSHA Ph.D. Process Management: System Architecture

**Document:** `P1R3_PhD_System_Architecture.md`  
**Revision:** `R3` (Focused Technical Consistency Corrections over P1R2)  
**Phase:** Design-Only Specification (Zero Code, Models, Migrations, or Config Changes)  
**Reference Verification Audit:** [P0_PhD_Architecture_Verification_Report.md](file:///c:/Projects/VYASA/P0_PhD_Architecture_Verification_Report.md)  
**Date:** 2026-12-03 (IST)

> **Revision History (P1R2 → P1R3):**
> - Updated schema inventory to **`16` core tables (`+1` optional table `sama_phd_viva_date_override_requests` if `PBD-08` Option C is approved)**, explicitly preserving existing FastAPI + SQLAlchemy + PostgreSQL + SAMIKSHA + NIVARAN + `storage_service` + `NotificationEngine`/`EmailOutbox` architecture with zero new microservices or duplicate subject routing.
> - Updated sequence diagram & invariants for two-mode immutable VC e-Office rounds (`R3-02`), `PBD-08` Option C override flow (`R3-03`), `BLOCKED_UNROUTABLE` same-day recovery (`R3-08`), and dynamic outbox attempt reporting (`R3-10`).

---

## 1. Preserved Architectural Foundation

- **Backend:** `backend/app/modules/sama_veda/phd/` mounted on [sama_veda/router.py](file:///c:/Projects/VYASA/backend/app/modules/sama_veda/router.py) (`/api/modules/sama-veda/phd/*`).
- **Frontend:** `frontend/src/modules/sama-veda/phd/` inside `PersistentWorkspaceOrGuestOutlet` + `<AuthorityScopedRoute>`, strictly outside `DualModeOutletLayout`.
- **Reused VYASA Core Modules (Zero Duplication):**
  - `get_current_user` ([dependencies.py](file:///c:/Projects/VYASA/backend/app/api/dependencies.py))
  - `nivaran_subjects`, `nivaran_subject_clusters`, `nivaran_authorities` wrapped by `PhdRoutingAdapter` (adding `User.is_active == True`, `not User.is_deleted`, deterministic multi-Dean query)
  - `storage_service` (`ACL="private"`, magic bytes, SHA-256, `FileResponse`)
  - `NotificationEngine` (`SAMIKSHA_PHD` pillar, strictly invoked post-commit because `process_event()` executes `db.commit()`), `EmailOutbox`, `EmailOutboxWorker` (`run_email_worker.py`)
  - `CentralAuditService` (`audit_logs`, `module="sama_veda"`)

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
        New["sama_phd_* (16 core tables + optional sama_phd_viva_date_override_requests + Verified Composite FKs)"]
    end

    UI -->|REST JSON + Multipart + Auth Blob| Router
    Svc1 & Svc2 & Svc3 & Svc5 --> Route --> Existing
    Svc1 & Svc2 & Svc3 & Svc4 & Svc5 --> New
    Svc1 & Svc2 & Svc3 & Svc4 & Svc5 --> Audit
    Svc4 --> Store
    Svc1 & Svc2 & Svc3 & Svc4 & Svc5 -->|Post-Commit Dispatch| Notif --> Outbox
```

---

## 3. End-to-End Flow Highlights (R3 Reconciled)

```mermaid
sequenceDiagram
    autonumber
    actor Mgr as Manager
    actor Dean as Dean
    actor AD as Assistant Dean
    participant Svc as Ph.D. Backend Services
    participant Job as IST Reminder Scanner + OutboxWorker

    Mgr->>Svc: Create Candidate (P1-E A: Block OR B: Allow QC_DRAFT + B1/B2 Step 1 rule)
    Mgr->>Svc: Upload QC Docs + Committee Review -> Submit Step 1
    Dean->>Svc: Approve / Return / Reject (PBD-05=A locks all edits on REJECTED_BY_DEAN)

    Mgr->>Svc: VC e-Office Round (Two-Step INITIATE_ONLY or Single-Step INITIATE_WITH_DECISION)
    Note over Mgr,Svc: Submission fields + initiation_remarks immutable on INSERT; outcome write-once then frozen forever

    Mgr->>Svc: Step 2 Dispatch -> Event STEP2_THESIS_DISPATCHED -> Persisted Stage REPORTS_PENDING
    opt Post-Dispatch Subject Correction (P1-C)
        Mgr->>Svc: Submit Request (or Withdraw/Cancel before decision)
        Dean->>Svc: Approve -> New Subject Effective; Old Snapshots Preserved
    end

    loop Daily IST Scan (Advisory Lock + Event/Attempt Split)
        Job->>Svc: Scan active PENDING evaluations (today_ist() - baseline > 15)
        alt Blocked Unroutable (Inactive/Unassigned AD)
            Svc->>Job: Write BLOCKED_UNROUTABLE attempt (no fabricated recipient) + alert Dean/Manager
            Note over Job,Svc: Same-day retry reuses existing reminder_event row once AD becomes active
        else Active AD Resolved
            Svc->>AD: Dispatch 1 IN_APP + 1 EMAIL (or log Outbox FAILED attempt_count/max_attempts)
        end
    end

    Mgr->>Svc: Record 3/3 Current Reports (or P1-D late archive)
    opt PBD-08 Option C Past VIVA Date Override
        Mgr->>Svc: Request Past VIVA Date Override -> Dean Approves -> Consumed at VIVA Schedule
    end
    Mgr->>Svc: Schedule VIVA (FOR UPDATE verifies 3/3 + 1 of 3 current experts) -> CLOSED
```
