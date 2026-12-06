# P1R2 — VYASAⁿ SAMIKSHA Ph.D. Process Management: System Architecture

**Document:** `P1R2_PhD_System_Architecture.md`  
**Revision:** `R2` (Supersedes P1 & P1R1; P1 and P1R1 preserved untouched)  
**Phase:** Design-Only Specification (Zero Implementation)  
**Reference Verification Audit:** [P0_PhD_Architecture_Verification_Report.md](file:///c:/Projects/VYASA/P0_PhD_Architecture_Verification_Report.md)  
**Date:** 2026-12-03 (IST)

> **Revision Summary (Changes from P1R1):**
> - Updated schema scope to **16 `sama_phd_*` tables** (adding `sama_phd_subject_correction_requests` for two-step post-dispatch subject correction `P1-C`).
> - Aligned canonical persisted stages (`13` resting states), placing `THESIS_DISPATCHED` explicitly as a recorded milestone event (`STEP2_THESIS_DISPATCHED`) into resting `REPORTS_PENDING`.
> - Reflected `P1-E` neutral onboarding branch, `PBD-08` past VIVA date policy boundary, VC e-Office immutable-round boundary, and `EmailOutbox` permanent failure monitoring + audit reconciliation.

---

## 1. Architectural Boundaries & Verified Baseline

- **Backend Module Path:** `backend/app/modules/sama_veda/phd/` mounted onto [sama_veda/router.py](file:///c:/Projects/VYASA/backend/app/modules/sama_veda/router.py) at `/phd` → `/api/modules/sama-veda/phd/*`.
- **Frontend Module Path:** `frontend/src/modules/sama-veda/phd/` registered in [App.tsx](file:///c:/Projects/VYASA/frontend/src/App.tsx) inside `PersistentWorkspaceOrGuestOutlet` + `<AuthorityScopedRoute>`, strictly **outside** guest-capable `DualModeOutletLayout`.
- **Reused VYASA Core Infrastructure:**
  - Auth: `get_current_user` ([dependencies.py](file:///c:/Projects/VYASA/backend/app/api/dependencies.py)).
  - Subject Routing: `nivaran_subjects` + `nivaran_subject_clusters` wrapped by `PhdRoutingAdapter` enforcing `User.is_active == True`, `not User.is_deleted`, and deterministic multi-Dean lookup.
  - Authority Guards: Dedicated `sama_veda/phd/dependencies.py` checking `NivaranAuthority.role` / `vice_chancellor` (never using `require_sama_veda_access` or `require_permission`).
  - Storage: `storage_service` (`ACL="private"`, `verify_magic_bytes()`, SHA-256, `FileResponse` positive-allowlist downloads).
  - Notifications & Outbox: `NotificationEngine` (`SAMIKSHA_PHD` pillar, called strictly **post-commit** because `process_event()` executes `db.commit()`), `EmailOutbox`, `EmailOutboxWorker` (`run_email_worker.py`). *(Production worker/Spaces/DB readiness remains `BLOCKED` pending production access as documented in P0.)*
  - Audit: `CentralAuditService` (`audit_logs` in `module="sama_veda"`).

---

## 2. High-Level Architecture Diagram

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
        Svc3["step2_service (Dispatch, 3 Experts, Reports, Late Archive P1-D, VIVA Closure)"]
        Svc4["directive_service + document_service (Single-Current Partial Index)"]
        Svc5["reminder_service (Advisory Lock + Event/Attempt + Outbox Monitor)"]
        Router --> Svc1 & Svc2 & Svc3 & Svc4
    end

    subgraph Reused["Reused VYASA Core"]
        Route["PhdRoutingAdapter -> DynamicRoutingEngine + User.is_active"]
        Notif["NotificationEngine (SAMIKSHA_PHD, Post-Commit)"]
        Outbox["EmailOutbox + EmailOutboxWorker (Brevo v3)"]
        Store["storage_service (Private ACL)"]
        Audit["CentralAuditService"]
    end

    subgraph DB["PostgreSQL (Asia/Kolkata)"]
        Existing["Reused: users, roles, nivaran_authorities, nivaran_subject_clusters, nivaran_subjects, applicant_profiles"]
        New["New Namespace: sama_phd_* (16 tables + Composite Same-Candidate FKs)"]
    end

    UI -->|REST JSON + Multipart + Auth Blob| Router
    Svc1 & Svc2 & Svc3 & Svc5 --> Route --> Existing
    Svc1 & Svc2 & Svc3 & Svc4 & Svc5 --> New
    Svc1 & Svc2 & Svc3 & Svc4 & Svc5 --> Audit
    Svc4 --> Store
    Svc1 & Svc2 & Svc3 & Svc4 & Svc5 -->|After Domain Commit| Notif --> Outbox
```

---

## 3. End-to-End Flow & Architectural Safeguards

```mermaid
sequenceDiagram
    autonumber
    actor Mgr as Manager
    actor Dean as Dean
    actor AD as Assistant Dean
    participant Svc as Ph.D. Services
    participant Job as IST Reminder Scanner + OutboxWorker

    Mgr->>Svc: Create Candidate (P1-E governs inactive/unassigned AD handling)
    Mgr->>Svc: Upload QC Docs + Save Committee Review -> Submit Step 1
    Svc->>Dean: Notify Step 1 Pending (post-commit)

    Dean->>Svc: Approve / Return (RETURNED_BY_DEAN) / Reject (REJECTED_BY_DEAN - terminal lock if PBD-05=A)
    Mgr->>Svc: Initiate VC e-Office Round (VC_EOFFICE_PENDING) -> Finalize Outcome (VC_APPROVED | VC_RETURNED | VC_REJECTED)
    Note over Mgr,Svc: Initiated & decided VC e-Office rounds are immutable; VC_RETURNED distinct from RETURNED_BY_DEAN

    Mgr->>Svc: Record Thesis Sent Date + Proof + 3 Experts -> Event STEP2_THESIS_DISPATCHED -> Stage REPORTS_PENDING
    opt Post-Dispatch Subject Correction (P1-C)
        Mgr->>Svc: Submit Subject Correction Request (PENDING_DEAN_APPROVAL)
        Dean->>Svc: Approve Request -> New Subject Effective; Original Preserved in Snapshots
    end

    loop Daily IST Scan (Advisory Lock + Event/Attempt Dedupe)
        Job->>Svc: Evaluate pending reports (Initial: thesis_sent_date; Replacement: PBD-01)
        Svc->>AD: Send In-App + Email (respects PBD-07) or record BLOCKED_UNROUTABLE / retry
        Note over Job,Svc: Permanent EmailOutbox FAILED logged & visible; tomorrow generates next daily event
    end

    Mgr->>Svc: Record 3/3 Current Reports (or archive replaced late report per P1-D)
    Mgr->>Svc: Select 1 of 3 Current Experts + VIVA Date (PBD-08) -> Transaction FOR UPDATE -> CLOSED
```
