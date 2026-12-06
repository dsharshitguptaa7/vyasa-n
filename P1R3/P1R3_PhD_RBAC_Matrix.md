# P1R3 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Role-Based Access Control (RBAC) Matrix

**Document:** `P1R3_PhD_RBAC_Matrix.md`  
**Revision:** `R3` (Adds full 13-stage × field-group Candidate Metadata Matrix [`R3-07`], `PBD-08` Option C override permissions [`R3-03`], `P1-C` withdrawal/cancellation permissions [`R3-06`], `P1-D` Option B `OTHER` upload rule [`R3-05`], and two-mode VC e-Office RBAC [`R3-02`])  
**Phase:** Design-Only Specification (Zero Implementation)  
**Date:** 2026-12-03 (IST)

---

## 1. Identity & Architectural Isolation

- **Operational Roles (`sama_veda/phd/dependencies.py`):** `MANAGER`, `ASSISTANT_DEAN` (cluster-scoped via `Candidate.subject_id -> Subject.subject_cluster_id -> SubjectCluster.assistant_dean_id`), `DEAN`, `VICE_CHANCELLOR` (`User.is_active == True`, `not User.is_deleted`).
- **Configuration Only (`super_admin`):** Configures Subject/Cluster/Authority mappings solely via `/admin/atharva/*`. Zero operational Ph.D. access (`403 Forbidden`); `require_sama_veda_access` and `require_permission` MUST NOT be used on Ph.D. routes.

---

## 2. Synchronized Capability Matrix (Consistent With API & Frontend)

Legend: **C** = Create, **R** = Read/View, **U** = Update, **A** = Approve/Reject, **X** = Close/Cancel, **D** = Upload/Download, **Scoped** = Assigned Subject Cluster(s) only, **—** = Denied (`403` / `409`).

| Capability Area / Action | Manager | Assistant Dean | Dean | Vice Chancellor | Super Admin (Config Only) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Subject / Cluster / Authority Config (`/admin/atharva/*`)** | — | — | — | — | **C / R / U** |
| **Research Centres & Supervisors (View / Manage)** | **C / R / U** | **R** | **R** | **R** | — |
| **Candidate Directory & Dossiers** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Create Candidate (`P1-E` A vs B)** | **C** | — | — | — | — |
| **Edit Candidate Metadata (`PATCH /candidates/{id}`)** | **U** *(See Section 3 Field Matrix!)* | — | — | — | — |
| **Post-Dispatch Subject Correction: Request (`P1-C`)** | **C** | — | — | — | — |
| **Post-Dispatch Subject Correction: Decide (`P1-C`)** | **R** | — | **A** *(Approve/Reject)* | **R** | — |
| **Post-Dispatch Subject Correction: Cancel/Withdraw Pending (`R3-06`)** | **X** *(Withdraw own pending per `P1-C`)* | — | **X** *(Admin cancel pending per `P1-C`)* | — | — |
| **Cancel Candidate (`PBD-04`)** | **U** *(pre-Dean; per `PBD-04` post-Dean)* | — | **A / U** *(per `PBD-04`)* | — | — |
| **Step 1: QC Docs & Committee Review (`P1-A`)** | **C / U** *(blocked in `REJECTED_BY_DEAN` if `PBD-05`=A)* | — | — | — | — |
| **Step 1: Submit / Resubmit to Dean (`P1-E` B1 vs B2)** | **C / U** | — | — | — | — |
| **Step 1: View Dean Approval Queue (`GET /step1/dean-queue`)** | **R (All)** | — | **R (All)** | **R (All)** | — |
| **Step 1: Decide Dean Approval (`Approve`/`Return`/`Reject`)** | — | — | **A** *(any active `DEAN`)* | — | — |
| **Step 1: View Multi-Round VC e-Office History & Proofs** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Step 1: Initiate Round / Direct Outcome / Finalize Active Outcome (`PBD-02`)** | **C** *(write-once per step)* | — | **C** *(write-once per step)* | **R** *(or **C** per `PBD-02`)* | — |
| **Step 2: Record Thesis Dispatch + 3 Experts** | **C** *(active AD routing required)* | — | — | — | — |
| **Step 2: Replace Expert (`Slots 1..3`)** | **U** | — | — | — | — |
| **Step 2: Record / Correct Current Expert Report** | **C / U** *(pre-closure)* | — | — | — | — |
| **Step 2: Archive Late Report (`P1-D` A1/A2 structured OR `P1-D` B `OTHER` pre-closure)** | **C** *(Manager only)* | — *(R scoped view)* | — *(R all view)* | — *(R all view)* | — |
| **Step 2: View Overdue Reports & Reminder Events/Attempts** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Step 2: Manual Retry Failed Reminder Email (`P1-F`)** | **C** *(if `P1-F`=A)* | — | **C** *(if `P1-F`=A)* | — | — |
| **Past VIVA Date Override Request / Withdraw (`PBD-08` Option C)** | **C / X** | — | — | — | — |
| **Past VIVA Date Override Decision (`PBD-08` Option C)** | **R** | — | **A** *(Approve/Reject)* | **R** | — |
| **Schedule VIVA (`PBD-06`, `PBD-08`) -> `CLOSED`** | **C / X** | — | **R** *(or **C/X** per `PBD-06`)* | — | — |
| **Post-Closure Reschedule VIVA (`PBD-03`, `PBD-08`)** | **U** *(if `PBD-03`=B)* | — | **U / A** *(if `PBD-03`=B)* | — | — |
| **Directives: Issue New Directive (Pre-Closure Only)** | — | — | **C** | — | — |
| **Directives: View Directives & Chronological Thread** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Directives: Respond (+ Attachment) (`P1-B` post-closure)** | — | **C (Scoped)** | — | — | — |
| **Directives: Follow-up & Close (`P1-B` post-closure)** | — | — | **U / X** | — | — |
| **Private Vault: Download Ph.D. Documents** | **D (All)** | **D (Scoped)** | **D (All)** | **D (All)** | — |
| **Dashboard KPIs & 13-Stage Counts** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |

---

## 3. Candidate Field-Level Metadata Editing Matrix Across All `13` Stages (`R3-07`)

Field Groups:
- **G1 — Immutable System Identity:** `id`, `case_code`, `created_by_user_id`, `created_at`, optional `vyasa_user_id` / `applicant_profile_id`.
- **G2 — Registration Number:** `registration_number` (uniqueness checked).
- **G3 — Academic Dossier Identity:** `candidate_name`, `enrollment_number`, `research_centre_id` / `_snapshot`, `supervisor_id` / `_snapshot`, `admission_batch`, `admission_date`, `research_mode`.
- **G4 — Pre-Dispatch Thesis Details:** `co_supervisor_name`, `thesis_title`.
- **G5 — Administrative Contact Details:** `candidate_email`, `candidate_phone`.
- **G6 — Subject & Jurisdiction:** `subject_id` (and resulting snapshots).

| Candidate `workflow_stage` | G1 (System ID) | G2 (`registration_number`) | G3 (Academic Identity) | G4 (Thesis/Co-Sup) | G5 (Contact Email/Phone) | G6 (`subject_id`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **`QC_DRAFT`** | Locked | `MANAGER` | `MANAGER` | `MANAGER` | `MANAGER` | `MANAGER` *(via `PATCH`, reason + `P1-E`)* |
| **`SUBMITTED_TO_DEAN`** | Locked | Locked (`409`) | Locked (`409`) | Locked (`409`) | Locked (`409`) | Locked (`409`) |
| **`RETURNED_BY_DEAN`** | Locked | `MANAGER` | `MANAGER` | `MANAGER` | `MANAGER` | `MANAGER` *(via `PATCH`, reason + `P1-E`)* |
| **`REJECTED_BY_DEAN` (`PBD-05` Option A)** | Locked | **Locked (`409`)** | **Locked (`409`)** | **Locked (`409`)** | **Locked (`409`)** | **Locked (`409`)** *(Terminal!)* |
| **`REJECTED_BY_DEAN` (`PBD-05` Option B)** | Locked | `MANAGER` | `MANAGER` | `MANAGER` | `MANAGER` | `MANAGER` *(same as Returned)* |
| **`DEAN_APPROVED`** | Locked | Locked (`409`) | Locked (`409`) | `MANAGER` *(reason)* | `MANAGER` *(reason)* | `MANAGER` *(pre-dispatch `PATCH`, reason)* |
| **`VC_EOFFICE_PENDING`** | Locked | Locked (`409`) | Locked (`409`) | `MANAGER` *(reason)* | `MANAGER` *(reason)* | `MANAGER` *(pre-dispatch `PATCH`, reason)* |
| **`VC_RETURNED`** | Locked | `MANAGER` | `MANAGER` | `MANAGER` | `MANAGER` | `MANAGER` *(pre-dispatch `PATCH`, reason)* |
| **`VC_REJECTED`** | Locked | **Locked (`409`)** | **Locked (`409`)** | **Locked (`409`)** | **Locked (`409`)** | **Locked (`409`)** *(Terminal!)* |
| **`VC_APPROVED`** | Locked | Locked (`409`) | Locked (`409`) | `MANAGER` *(reason)* | `MANAGER` *(reason)* | `MANAGER` *(pre-dispatch `PATCH`, reason)* |
| **`REPORTS_PENDING`** | Locked | **Locked (`409`)** | **Locked (`409`)** | **Locked (`409`)** | **`MANAGER` (`reason` req.)** | **`P1-C` Only** (`POST /subject-correction-requests` -> `DEAN` Approval; `PATCH` returns `409`) |
| **`READY_FOR_VIVA`** | Locked | **Locked (`409`)** | **Locked (`409`)** | **Locked (`409`)** | **`MANAGER` (`reason` req.)** | **`P1-C` Only** (`POST /subject-correction-requests` -> `DEAN` Approval; `PATCH` returns `409`) |
| **`CLOSED`** | Locked | Locked (`409`) | Locked (`409`) | Locked (`409`) | Locked (`409`) | Locked (`409`) |
| **`CANCELLED`** | Locked | Locked (`409`) | Locked (`409`) | Locked (`409`) | Locked (`409`) | Locked (`409`) |
