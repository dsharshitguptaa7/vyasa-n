# P1R2 — VYASAᴺ SAMIKSHA Ph.D. Process Management: Role-Based Access Control (RBAC) Matrix

**Document:** `P1R2_PhD_RBAC_Matrix.md`  
**Revision:** `R2` (Reconciles `P1-C` two-step subject correction, `PBD-05` terminal rejection lock, VC e-Office immutable round endpoints, `P1-D` late report archival before/after `CLOSED`, and `P1-F` manual failed-email retry)  
**Phase:** Design-Only Specification (Zero Implementation)  
**Date:** 2026-12-03 (IST)

> **Revision Summary (Changes from P1R1):**
> - Split post-dispatch Subject Correction (`P1-C`) cleanly into `MANAGER` Request + `DEAN` Approval/Rejection.
> - Aligned `REJECTED_BY_DEAN` under `PBD-05` Option A so `MANAGER` metadata edits, uploads, and resubmissions are strictly denied (`409`).
> - Added VC e-Office two-action split (`Initiate Round` + `Finalize Outcome`), `P1-D` post-closure late archival access, and `P1-F` failed-email retry authorization.

---

## 1. Identity & Isolation Rules

- **Operational Roles (`sama_veda/phd/dependencies.py`):** `MANAGER`, `ASSISTANT_DEAN` (cluster-scoped via `Candidate.subject_id -> Subject.subject_cluster_id -> SubjectCluster.assistant_dean_id`), `DEAN`, `VICE_CHANCELLOR` (`User.is_active == True`, `not User.is_deleted`).
- **Configuration Only (`super_admin`):** Configures Subject/Cluster/Authority mappings in `/admin/atharva/*` only. Operational Ph.D. endpoints & screens deny `super_admin` without an operational authority row (`403 Forbidden`), as well as `applicant`, `sama_content_admin`, `sama_content_editor`, `administrator`, and `anudaan_*`. Do NOT use `require_sama_veda_access` or `require_permission`.

---

## 2. Synchronized Capability Matrix (Consistent Across API, State Machine & UI)

Legend: **C** = Create, **R** = Read/View, **U** = Update, **A** = Approve/Return/Reject, **X** = Close, **D** = Upload/Download, **Scoped** = Assigned Cluster(s) only, **—** = Denied (`403` / `409`).

| Capability Area / Action | Manager | Assistant Dean | Dean | Vice Chancellor | Super Admin (Config Only) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Subject / Cluster / Authority Mapping (`/admin/atharva/*`)** | — | — | — | — | **C / R / U** |
| **Research Centres & Supervisors (View)** | **R** | **R** | **R** | **R** | — |
| **Research Centres & Supervisors (Create/Update)** | **C / U** | — | — | — | — |
| **Candidate Directory & Dossiers** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Create Candidate (`P1-E` governs inactive AD)** | **C** | — | — | — | — |
| **Edit Metadata (`QC_DRAFT` / `RETURNED_BY_DEAN` / `VC_RETURNED` / `DEAN_APPROVED`..`REPORTS_PENDING`)** | **U** *(strictly blocked in `SUBMITTED_TO_DEAN`, `REJECTED_BY_DEAN` [if `PBD-05`=A], `VC_REJECTED`, `CLOSED`, `CANCELLED`)* | — | — | — | — |
| **Edit `subject_id` Directly via `PATCH /candidates`** | **U** *(pre-dispatch only!)* | — | — | — | — |
| **Post-Dispatch Subject Correction: Submit Request (`P1-C`)** | **C** | — | — | — | — |
| **Post-Dispatch Subject Correction: Decide Request (`P1-C`)** | **R** | — | **A** *(Approve/Reject)* | **R** | — |
| **Cancel Candidate (`PBD-04`)** | **U** *(pre-Dean; Dean concurrence post-Dean per `PBD-04`)* | — | **A / U** *(per `PBD-04`)* | — | — |
| **Step 1: QC Docs & Committee Review (`P1-A`)** | **C / U** *(blocked in `REJECTED_BY_DEAN` if `PBD-05`=A)* | — | — | — | — |
| **Step 1: Submit / Resubmit to Dean** | **C / U** | — | — | — | — |
| **Step 1: View Dean Approval Queue (`GET /step1/dean-queue`)** | **R (All)** | — | **R (All)** | **R (All)** | — |
| **Step 1: Decide Dean Approval (`Approve`/`Return`/`Reject`)** | — | — | **A** *(any active `DEAN`)* | — | — |
| **Step 1: View Multi-Round VC e-Office History & Proofs** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Step 1: Initiate VC e-Office Round / Record Once-Only Outcome (`PBD-02`)** | **C** | — | **C** | **R** *(or **C** per `PBD-02`)* | — |
| **Step 2: Record Thesis Sent Date, Dispatch Proof & 3 Experts** | **C** | — | — | — | — |
| **Step 2: Replace Active Expert (`Slots 1..3`)** | **U** | — | — | — | — |
| **Step 2: Record / Correct Current Expert Report** | **C / U** *(pre-closure)* | — | — | — | — |
| **Step 2: Archive Late Report on Replaced Expert (`P1-D`)** | **C** *(including post-`CLOSED` if `P1-D`=A1)* | — *(view only)* | — *(view only)* | — *(view only)* | — |
| **Step 2: View Overdue Reports & Reminder Events/Attempts** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Step 2: Manual Retry of Failed Outbox Email (`P1-F`)** | **C** *(if `P1-F`=A)* | — | **C** *(if `P1-F`=A)* | — | — |
| **Step 2: Schedule VIVA (`PBD-06`, `PBD-08`) -> `CLOSED`** | **C / X** | — | **R** *(or **C/X** per `PBD-06`)* | — | — |
| **Post-Closure: Reschedule VIVA (`PBD-03`)** | **U** *(if `PBD-03`=B)* | — | **U / A** *(if `PBD-03`=B)* | — | — |
| **Directives: Issue New Directive (Pre-Closure Only)** | — | — | **C** | — | — |
| **Directives: View Thread & Candidate Directives** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Directives: Formal Response (+ Attachment) (`P1-B` post-closure)** | — | **C (Scoped)** | — | — | — |
| **Directives: Follow-up & Close Directive (`P1-B` post-closure)** | — | — | **U / X** | — | — |
| **Private Vault: Download Ph.D. Documents** | **D (All)** | **D (Scoped)** | **D (All)** | **D (All)** | — |
| **Dashboard KPIs & 13-Stage Counts** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
