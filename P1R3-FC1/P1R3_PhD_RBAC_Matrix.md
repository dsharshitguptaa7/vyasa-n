# P1R3-FC1 — VYASAᴺ SAMIKSHA Ph.D. Process Management: Role-Based Access Control (RBAC) Matrix

**Document:** `P1R3_PhD_RBAC_Matrix.md` *(Revised in Package `P1R3-FC1`)*  
**Phase:** Design-Only Specification (Zero Implementation)  
**Date:** 2026-12-03 (IST)

> **Focused Correction Summary (`P1R3 → P1R3-FC1`):**
> - **FC1-01:** Expanded `REJECTED_BY_DEAN` (`PBD-05` Option A vs Option B) across candidate fields (`G1`–`G6`), `POST /candidates/{candidate_id}/documents`, committee reviews, and Step 1 resubmission to match `FR-02.5`, API Contracts, Workflow State Machine, and UI 1:1.
> - **FC1-03:** Used canonical `POST /candidates/{candidate_id}/documents` (`category="OTHER"`) for `P1-D` Option B.
> - **FC1-04:** Verified `PBD-08` Option C override RBAC (`MANAGER` requests/withdraws -> `DEAN` approves/rejects prior to `POST/PATCH /viva-schedule`).

---

## 1. Identity & Architectural Isolation

- **Operational Roles (`sama_veda/phd/dependencies.py`):** `MANAGER`, `ASSISTANT_DEAN` (cluster-scoped via `Candidate.subject_id -> Subject.subject_cluster_id -> SubjectCluster.assistant_dean_id`), `DEAN`, `VICE_CHANCELLOR` (`User.is_active == True`, `not User.is_deleted`).
- **Configuration Only (`super_admin`):** Configures Subject/Cluster/Authority mappings solely via `/admin/atharva/*`. Zero operational Ph.D. access (`403 Forbidden`); `require_sama_veda_access` and `require_permission` MUST NOT be used on Ph.D. routes.

---

## 2. Synchronized Capability Matrix

Legend: **C** = Create, **R** = Read/View, **U** = Update, **A** = Approve/Reject, **X** = Close/Cancel, **D** = Upload/Download, **Scoped** = Assigned Cluster(s) only, **—** = Denied (`403` / `409`).

| Capability Area / Action | Manager | Assistant Dean | Dean | Vice Chancellor | Super Admin (Config Only) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Subject / Cluster / Authority Config (`/admin/atharva/*`)** | — | — | — | — | **C / R / U** |
| **Research Centres & Supervisors (View / Manage)** | **C / R / U** | **R** | **R** | **R** | — |
| **Candidate Directory & Dossiers** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Create Candidate (`P1-E` A vs B)** | **C** | — | — | — | — |
| **Edit Candidate Metadata (`PATCH /candidates/{candidate_id}`)** | **U** *(See Section 3 Field Matrix!)* | — | — | — | — |
| **Post-Dispatch Subject Correction: Request / Cancel Pending (`P1-C`)** | **C / X** | — | **X** *(Admin cancel per `P1-C`)* | — | — |
| **Post-Dispatch Subject Correction: Decide (`P1-C`)** | **R** | — | **A** *(Approve/Reject)* | **R** | — |
| **Cancel Candidate (`PBD-04`)** | **U** *(pre-Dean; per `PBD-04` post-Dean)* | — | **A / U** *(per `PBD-04`)* | — | — |
| **Step 1: QC Docs (`POST /candidates/{candidate_id}/documents`) & Committee Reviews** | **C / U** *(In `QC_DRAFT`, `RETURNED_BY_DEAN`, `VC_RETURNED`; ALSO `REJECTED_BY_DEAN` iff `PBD-05`=B; blocked `409` if `PBD-05`=A)* | — | — | — | — |
| **Step 1: Submit / Resubmit to Dean (`P1-E` B1/B2; `PBD-05` A/B)** | **C / U** | — | — | — | — |
| **Step 1: View Dean Approval Queue (`GET /step1/dean-queue`)** | **R (All)** | — | **R (All)** | **R (All)** | — |
| **Step 1: Decide Dean Approval (`Approve`/`Return`/`Reject`)** | — | — | **A** *(any active `DEAN`)* | — | — |
| **Step 1: View Multi-Round VC e-Office History & Proofs** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Step 1: Initiate Round / Direct Outcome / Finalize Active Outcome (`PBD-02`)** | **C** *(write-once per step)* | — | **C** *(write-once per step)* | **R** *(or **C** per `PBD-02`)* | — |
| **Step 2: Record Thesis Dispatch + 3 Experts** | **C** *(active AD required)* | — | — | — | — |
| **Step 2: Replace Expert (`Slots 1..3`) & Record/Correct Report** | **C / U** *(pre-closure)* | — | — | — | — |
| **Step 2: Late Report (`P1-D`) — Option A1/A2 (`archive-late-report`) OR Option B (`POST /candidates/{candidate_id}/documents`, `category="OTHER"`, pre-closure only)** | **C** *(Manager only)* | — *(R scoped view)* | — *(R all view)* | — *(R all view)* | — |
| **Step 2: Overdue Reports & Reminder Events/Attempts** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Step 2: Manual Retry Failed Reminder Email (`P1-F`)** | **C** *(if `P1-F`=A)* | — | **C** *(if `P1-F`=A)* | — | — |
| **Past VIVA Date Override Request / Withdraw (`PBD-08` Option C)** | **C / X** | — | — | — | — |
| **Past VIVA Date Override Decision (`PBD-08` Option C)** | **R** | — | **A** *(Approve/Reject)* | **R** | — |
| **Schedule VIVA (`PBD-06`, `PBD-08`) -> `CLOSED`** | **C / X** | — | **R** *(or **C/X** per `PBD-06`)* | — | — |
| **Post-Closure Reschedule VIVA (`PBD-03`, `PBD-08`)** | **U** *(if `PBD-03`=B)* | — | **U / A** *(if `PBD-03`=B)* | — | — |
| **Directives: Issue New Directive (Pre-Closure Only)** | — | — | **C** | — | — |
| **Directives: View Directives & Thread** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Directives: Respond (+ Attachment) (`P1-B` post-closure)** | — | **C (Scoped)** | — | — | — |
| **Directives: Follow-up & Close (`P1-B` post-closure)** | — | — | **U / X** | — | — |
| **Private Vault: Download Ph.D. Documents** | **D (All)** | **D (Scoped)** | **D (All)** | **D (All)** | — |
| **Dashboard KPIs & 13-Stage Counts** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |

---

## 3. Candidate Field-Level Metadata Editing Matrix Across All `13` Stages (`FC1-01`)

Field Groups: **G1** (System ID), **G2** (`registration_number`), **G3** (Academic Identity), **G4** (`thesis_title`/`co_supervisor_name`), **G5** (`candidate_email`/`candidate_phone`), **G6** (`subject_id`).

| Candidate `workflow_stage` | G1 | G2 (`reg_no`) | G3 (Academic) | G4 (Thesis) | G5 (Contact) | G6 (`subject_id`) | Docs / Committee / Step 1 Submit |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- | :--- |
| **`QC_DRAFT`** | Locked | `MANAGER` | `MANAGER` | `MANAGER` | `MANAGER` | `MANAGER` *(reason + `P1-E`)* | `MANAGER` |
| **`SUBMITTED_TO_DEAN`** | Locked | Locked | Locked | Locked | Locked | Locked (`409`) | Locked (`409`) |
| **`RETURNED_BY_DEAN`** | Locked | `MANAGER` | `MANAGER` | `MANAGER` | `MANAGER` | `MANAGER` *(reason + `P1-E`)* | `MANAGER` (`v2+`, `cycle+1`, `round+1`) |
| **`REJECTED_BY_DEAN` (`PBD-05` Option A — Terminal)** | Locked | **Locked** | **Locked** | **Locked** | **Locked** | **Locked (`409`)** | **Locked (`409 PHD_CASE_TERMINAL_REJECTED`)** |
| **`REJECTED_BY_DEAN` (`PBD-05` Option B — Resubmit)** | Locked | `MANAGER` *(reason + unique check)* | `MANAGER` | `MANAGER` | `MANAGER` | `MANAGER` *(mandatory `change_reason` + `P1-E`)* | `MANAGER` (`v2+`, `cycle+1`, `round+1`) |
| **`DEAN_APPROVED`** | Locked | Locked | Locked | `MANAGER` *(reason)* | `MANAGER` *(reason)* | `MANAGER` *(reason)* | `VC e-Office` only |
| **`VC_EOFFICE_PENDING`** | Locked | Locked | Locked | `MANAGER` *(reason)* | `MANAGER` *(reason)* | `MANAGER` *(reason)* | `VC e-Office` outcome only |
| **`VC_RETURNED`** | Locked | `MANAGER` *(reason)* | `MANAGER` | `MANAGER` | `MANAGER` | `MANAGER` *(reason)* | `MANAGER` (e-Office Round `N+1` or Step 1 resubmit) |
| **`VC_REJECTED`** | Locked | Locked | Locked | Locked | Locked | Locked (`409`) | Locked (`409`) |
| **`VC_APPROVED`** | Locked | Locked | Locked | `MANAGER` *(reason)* | `MANAGER` *(reason)* | `MANAGER` *(reason)* | Step 2 Dispatch (`MANAGER`) |
| **`REPORTS_PENDING`** | Locked | Locked | Locked | Locked | `MANAGER` *(reason)* | **`P1-C` Request Only** (`PATCH` `409`) | Step 2 Reports/Replace/`P1-D` |
| **`READY_FOR_VIVA`** | Locked | Locked | Locked | Locked | `MANAGER` *(reason)* | **`P1-C` Request Only** (`PATCH` `409`) | VIVA Schedule (`PBD-08`) / `P1-D` |
| **`CLOSED`** | Locked | Locked | Locked | Locked | Locked | Locked (`409`) | `P1-B` / `PBD-03` / `P1-D` A1 only (`P1-D` B blocked `409`) |
| **`CANCELLED`** | Locked | Locked | Locked | Locked | Locked | Locked (`409`) | Read-only |
