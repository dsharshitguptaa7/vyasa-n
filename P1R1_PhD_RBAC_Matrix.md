# P1R1 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Role-Based Access Control (RBAC) Matrix

**Document:** `P1R1_PhD_RBAC_Matrix.md`  
**Revision:** `R1` (Reconciles Dean Queue read access, VC e-Office tracking consistency, post-dispatch subject correction, late report archive, post-closure directive continuation, VIVA rescheduling, and Super Admin isolation)  
**Phase:** P1 — Design-Only Specification (Zero Implementation)  
**Date:** 2026-12-03 (IST)

---

## 1. Identity Resolution & Architectural Isolation

1. **Operational Roles (`sama_veda/phd/dependencies.py`):**
   - `MANAGER`: Active `User` (`is_active == True`, `is_deleted == False`) + active `NivaranAuthority(role=NivaranRole.MANAGER)`. Global operational access across all candidates.
   - `ASSISTANT_DEAN`: Active `User` + active `NivaranAuthority(role=NivaranRole.ASSISTANT_DEAN)`. Dynamically scoped to active `SubjectCluster`s where `SubjectCluster.assistant_dean_id == authority.id`.
   - `DEAN`: Active `User` + active `NivaranAuthority(role=NivaranRole.DEAN)`. Institutional scope across all candidates (handles multiple active `DEAN` rows deterministically without unordered `.first()`).
   - `VICE_CHANCELLOR`: Active `User` holding `'vice_chancellor'` in `User.roles`. Institutional oversight across all candidates.
2. **Configuration-Only Exclusion (`Super Admin` & Content Roles):**
   - `super_admin` and `administrator` govern Subject, Cluster, and Authority mappings strictly in `/admin/atharva/*` ([atharva_admin_router.py](file:///c:/Projects/VYASA/backend/app/admin/atharva_admin_router.py)).
   - Having `super_admin`, `sama_content_admin`, `sama_content_editor`, `anudaan_*`, or `applicant` grants **zero** access (`403 Forbidden`) to `/api/modules/sama-veda/phd/*` or `/modules/sama-veda/phd/*`.
   - `require_sama_veda_access` and `require_permission` MUST NOT be used on Ph.D. endpoints (`require_permission` bypasses to `super_admin`).

---

## 2. Synchronized Capability Matrix (Consistent Across API & Frontend)

Legend: **C** = Create, **R** = Read/View, **U** = Update, **A** = Approve/Return/Reject, **X** = Close, **D** = Upload/Download, **Scoped** = Assigned Subject Cluster(s) only, **—** = Denied (`403 Forbidden`).

| Capability Area / Action | Manager | Assistant Dean | Dean | Vice Chancellor | Super Admin (No Authority Role) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Subject / Cluster / Authority Mapping (`/admin/atharva/*`)** | — | — | — | — | **C / R / U** |
| **Research Centres & Supervisors Directory (View)** | **R** | **R** | **R** | **R** | — |
| **Research Centres & Supervisors Directory (Create/Update)** | **C / U** | — | — | — | — |
| **Candidate Directory & Full Dossiers** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Create Candidate Record** | **C** | — | — | — | — |
| **Edit Candidate Non-Subject Metadata (Pre-Closure)** | **U** *(locked in Dean Review / Closed / Cancelled)* | — | — | — | — |
| **Correct Candidate `subject_id` (Pre-Dispatch)** | **U** *(reason required)* | — | — | — | — |
| **Correct Candidate `subject_id` (Post-Dispatch — `P1-C`)** | **C** *(request/record per `P1-C`)* | — | **A** *(approval per `P1-C`)* | — | — |
| **Cancel / Void Candidate (`PBD-04`)** | **U** *(pre-Dean; Dean concurrence post-Dean per `PBD-04`)* | — | **A / U** *(per `PBD-04`)* | — | — |
| **Step 1: Upload QC Docs & Save Committee Review** | **C / U** *(in `QC_DRAFT`/`RETURNED_BY_DEAN`/`VC_RETURNED`)* | — | — | — | — |
| **Step 1: Submit / Resubmit Case to Dean** | **C / U** | — | — | — | — |
| **Step 1: View Dean Approval Queue (`GET /step1/dean-queue`)** | **R (All — Read-Only)** | — | **R (All)** | **R (All — Read-Only)** | — |
| **Step 1: Decide Dean Approval (`Approve`/`Return`/`Reject`)** | — | — | **A** *(any active `DEAN`)* | — | — |
| **Step 1: View VC e-Office Rounds & Proofs** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Step 1: Record / Update VC e-Office Tracking & Upload Proof (`PBD-02`)** | **C / U** | — | **C / U** | **R** *(or **C/U** per `PBD-02`)* | — |
| **Step 2: Record Thesis Sent Date, Dispatch Proof & 3 Experts** | **C** | — | — | — | — |
| **Step 2: Replace Active Expert (`Slot 1/2/3`)** | **U** | — | — | — | — |
| **Step 2: Record / Correct Current Expert Report & Upload Doc** | **C / U** | — *(view only)* | — | — | — |
| **Step 2: Archive Late Report on Replaced Expert (`P1-D`)** | **C** *(archival only per `P1-D`)* | — | — | — | — |
| **Step 2: View Overdue Reports & Reminder Events/Attempts** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Step 2: Select VIVA Expert (1 of 3 Current) & Schedule VIVA (`PBD-06`)** | **C / X** | — | **R** *(or **C/X** per `PBD-06`)* | — | — |
| **Post-Closure: Reschedule VIVA Date (`PBD-03`)** | **U** *(if enabled by `PBD-03`)* | — | **U / A** *(if enabled by `PBD-03`)* | — | — |
| **Directives: Issue New Formal Directive (Pre-Closure)** | — | — | **C** | — | — |
| **Directives: View Candidate Directives & Chronological Thread** | **R (All — Read-Only)** | **R (Scoped)** | **R (All)** | **R (All — Read-Only)** | — |
| **Directives: Submit Formal Response (+ Attachment)** | — | **C (Scoped)** *(on open/under-review; post-closure per `P1-B`)* | — | — | — |
| **Directives: Add Follow-up & Close Directive** | — | — | **U / X** *(post-closure continuation per `P1-B`)* | — | — |
| **Private Vault: Download Ph.D. Documents** | **D (All)** | **D (Scoped)** | **D (All)** | **D (All)** | — |
| **Dashboard KPIs & Stage Funnel** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |

---

## 3. Reconciled Cross-Layer Role Guarantees

1. **Dynamic Cluster Re-Scoping:** Every Assistant Dean read, download, directive, overdue query, and reminder resolves `Candidate.subject_id -> Subject.subject_cluster_id -> SubjectCluster.assistant_dean_id` dynamically, requiring `NivaranAuthority.is_active == True` and `User.is_active == True`. Transfers immediately shift live access & document download privileges to the incoming Assistant Dean while keeping historical actor snapshots intact.
2. **Closed-Case Hard Stop:** Once `candidate.workflow_stage == 'CLOSED'` (or `'CANCELLED'`), Manager operational edits, expert replacements, report uploads, and **new** directive creation return `409 Conflict` (exceptions strictly limited to `P1-B` for already-open directives and `PBD-03` for audited VIVA date rescheduling).
