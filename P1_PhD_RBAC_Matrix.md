# P1 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Role-Based Access Control (RBAC) Matrix

**Document:** `P1_PhD_RBAC_Matrix.md`  
**Phase:** P1 — Complete Technical & Functional Design (Design-Only)  
**Target Module:** VYASAⁿ SAMIKSHA (`sama_veda/phd`)  
**Date:** 2026-12-03 (IST)

---

## 1. Identity, Role Resolution & Separation of Duties

Per the verified findings in [P0_PhD_Architecture_Verification_Report.md](file:///c:/Projects/VYASA/P0_PhD_Architecture_Verification_Report.md), VYASAⁿ uses two complementary authorization layers:
1. **Institutional Authority Layer (`nivaran_authorities.role`):**
   - `MANAGER` → checked against `NivaranAuthority.role == NivaranRole.MANAGER` & `NivaranAuthority.is_active == True`
   - `ASSISTANT_DEAN` → checked against `NivaranAuthority.role == NivaranRole.ASSISTANT_DEAN` & `NivaranAuthority.is_active == True`
   - `DEAN` → checked against `NivaranAuthority.role == NivaranRole.DEAN` & `NivaranAuthority.is_active == True`
2. **Core Platform Role Layer (`users` ↔ `roles`):**
   - `vice_chancellor` → checked against `User.roles` containing `'vice_chancellor'` (VC intentionally has no `NivaranAuthority` row)
   - `super_admin` → configuration-only in Atharva Admin (`/admin/atharva/*`), **never** operational Ph.D. workflow access.

### Critical Security Rules Verified from Codebase
- **Do NOT reuse `require_sama_veda_access`:** Currently ([sama_veda/dependencies.py](file:///c:/Projects/VYASA/backend/app/modules/sama_veda/dependencies.py#L10-L15)) it only calls `get_current_user` and would expose internal Ph.D. APIs to any logged-in applicant.
- **Do NOT use `require_permission(...)` alone:** `require_permission` ([dependencies.py](file:///c:/Projects/VYASA/backend/app/api/dependencies.py#L262-L263)) grants an automatic bypass to `super_admin`, violating university separation of duties.
- **Enforce `User.is_active` & `not User.is_deleted`:** Every Ph.D. dependency (`sama_veda/phd/dependencies.py`) checks `get_current_user` (which checks `user.is_active` and `not user.is_deleted`), PLUS validates the `NivaranAuthority` row and resolves cluster jurisdiction dynamically.
- **Exclusion List (Always `403 Forbidden`):** `applicant`, `sama_content_admin`, `sama_content_editor`, `anudaan_*`, `administrator`, `super_admin` (unless the user *also* holds an active `NivaranAuthority` row—even then, configuration vs operations should remain cleanly separated).

---

## 2. Role Scope Definitions

| Role | Institutional Identity Check | Data Visibility Scope |
| :--- | :--- | :--- |
| **Manager** | Active `User` + active `NivaranAuthority(role=MANAGER)` | **All Ph.D. candidates** across all subjects & research centres |
| **Assistant Dean** | Active `User` + active `NivaranAuthority(role=ASSISTANT_DEAN)` + mapped cluster lookup | **Strictly scoped** to candidates whose current `candidate.subject_id` belongs to a `SubjectCluster` where `SubjectCluster.assistant_dean_id == authority.id` (`is_active == True`) |
| **Dean** | Active `User` + active `NivaranAuthority(role=DEAN)` | **All Ph.D. candidates** across all subjects & research centres (institutional oversight) |
| **Vice Chancellor (VC)** | Active `User` + `'vice_chancellor'` in `User.roles` | **All Ph.D. candidates** (executive read-only tracking + optional VC e-Office oversight; Step 1 Dean approval remains exclusively Dean) |
| **Super Admin** | `'super_admin'` in `User.roles` | **No Ph.D. workflow/dossier access.** Restricted to `/admin/atharva/*` (managing `Subject`, `SubjectCluster`, and `NivaranAuthority`) and optional routing health diagnostic |

> **Important Note on Dynamic Reassignment (`Assistant Dean`):**  
> Because cluster scope is computed via live join (`Candidate.subject_id -> Subject.subject_cluster_id -> SubjectCluster.assistant_dean_id == current_authority.id`), if Super Admin transfers Subject Cluster X from Assistant Dean A to Assistant Dean B:
> - Assistant Dean A **immediately loses** access to candidates, directives, and document downloads in Cluster X.
> - Assistant Dean B **immediately gains** access to all existing candidates, open/historical directives, and document downloads in Cluster X.
> - Prior reminder logs and directive messages authored by Assistant Dean A remain attributed to Assistant Dean A via immutable snapshot columns.

---

## 3. Comprehensive Capability & Permission Matrix

Legend: **C** = Create, **R** = Read/View, **U** = Update, **A** = Approve/Decide, **X** = Close/Terminate, **D** = Upload/Download Document, **Scoped** = Restricted to assigned Subject Cluster(s), **—** = Denied (`403 Forbidden`).

| Capability Area / Action | Manager | Assistant Dean | Dean | Vice Chancellor | Super Admin (No Authority Role) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Subject / Cluster / Authority Mapping (Admin Config)** | — | — | — | — | **C / R / U** *(via `/admin/atharva/*`)* |
| **View Internal Research Centres & Supervisors** | **R** | **R** | **R** | **R** | — |
| **Create / Update Research Centres & Supervisors** | **C / U** | — | — | — | — |
| **View Candidate Directory & Dossiers** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Create Candidate Record** | **C** | — | — | — | — |
| **Update Candidate Metadata (Pre-Closure)** | **U** *(locked rules apply)* | — | — | — | — |
| **Cancel / Void Candidate Record** | **U** *(with mandatory reason; audit-logged; pre-closure only)* | — | **U** *(optional oversight or Dean-concurred — see Note 1)* | — | — |
| **View Step 1 Quality-Check Documents & Committee Review** | **R** | **R (Scoped)** | **R** | **R** | — |
| **Upload Step 1 Quality-Check Docs & Record Committee Review** | **C / U** *(when Draft/Returned)* | — | — | — | — |
| **Submit Case to Dean (`Step 1`)** | **C / U** | — | — | — | — |
| **Approve / Return / Reject Step 1 Case** | — | — | **A** *(any active DEAN)* | — *(Step 1 Dean only)* | — |
| **Record / Update VC e-Office Tracking & Upload Proof** | **C / U** | — | **C / U** *(allowed for Dean oversight)* | **R / U** *(optional; see Note 2)* | — |
| **View VC e-Office Tracking Details & Proof** | **R** | **R (Scoped)** | **R** | **R** | — |
| **Initiate Step 2 (`Thesis Sent Date` + Dispatch Doc)** | **C / U** | — | — | — | — |
| **Assign & Replace 3 Candidate Experts** | **C / U** | — | — | — | — |
| **View Current & Historical Experts** | **R** | **R (Scoped)** | **R** | **R** | — |
| **Record / Update Expert Report & Upload Report Doc** | **C / U** | — *(view only; see Note 3)* | — | — | — |
| **View Overdue Reports Queue & Reminder History** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Trigger Manual Diagnostic / Reminder Inspection** | — | — | — | — | — |
| **Issue New Dean Directive to Assistant Dean** | — | — | **C** | — | — |
| **View Candidate Directives & Chronological Thread** | **R (All)** *(read-only oversight)* | **R (Scoped)** | **R (All)** | **R (All)** | — |
| **Submit Formal Directive Response (+ Attachment)** | — | **C (Scoped)** | — | — | — |
| **Add Dean Follow-up Remarks & Close Directive** | — | — | **U / X** | — | — |
| **Select VIVA Expert (from 3 Current Experts) & Schedule VIVA** | **C / X** | — | **C / X** *(optional Dean co-permission)* | — | — |
| **Download Private Ph.D. Documents (Vault)** | **D (All)** | **D (Scoped)** | **D (All)** | **D (All)** | — |
| **Dashboard KPIs (Aggregated to Scope)** | **R (All)** | **R (Scoped)** | **R (All)** | **R (All)** | — |

### Governance Policy Clarifications (Notes 1–3)
1. **Candidate Cancellation:** Manager initiates administrative cancellation with mandatory reason (e.g., duplicate/withdrawn before closure) only while case is not `CLOSED`; alternatively require Dean approval once Step 1 is Dean-approved (recommended rule documented in [P1_PhD_Workflow_State_Machine.md](file:///c:/Projects/VYASA/P1_PhD_Workflow_State_Machine.md)).
2. **VC e-Office Entry Permission (`Manager` vs `VC`):** Requirement 2C states *"Manager/authorized authority records e-Office reference, date, status and supporting proof."* Our design grants write permission to `MANAGER` and `DEAN` (plus optionally `VICE_CHANCELLOR` if VC office staff or VC themselves update tracking directly—see Pending Decision in [P1_PhD_Risks_Open_Decisions.md](file:///c:/Projects/VYASA/P1_PhD_Risks_Open_Decisions.md)).
3. **Who Enters Expert Reports & Schedules VIVA:** By default, `MANAGER` handles operational Step 2 entry (Thesis Sent Date, Experts, Replacements, Reports, VIVA scheduling); `ASSISTANT_DEAN` monitors overdue reports and responds to Dean directives rather than altering expert records (`Pending Decision` if Assistant Dean should ever upload reports directly—excluded by default to preserve clean segregation).

---

## 4. Backend Dependency Graph (`sama_veda/phd/dependencies.py`)

```python
# Blueprint only (not implemented)
class PhdActorContext(BaseModel):
    user: User
    role: Literal["MANAGER", "ASSISTANT_DEAN", "DEAN", "VICE_CHANCELLOR"]
    authority: Optional[NivaranAuthority] = None   # None for VICE_CHANCELLOR
    scoped_cluster_ids: Optional[list[UUID]] = None # Non-empty list for ASSISTANT_DEAN; None = all

# Dependencies:
# - get_phd_actor()              -> verifies active User & active Role (MANAGER/ASSISTANT_DEAN/DEAN/VICE_CHANCELLOR)
# - require_phd_manager()        -> PhdActorContext(role="MANAGER")
# - require_phd_assistant_dean() -> PhdActorContext(role="ASSISTANT_DEAN", scoped_cluster_ids=...)
# - require_phd_dean()           -> PhdActorContext(role="DEAN")
# - require_phd_manager_or_dean()-> PhdActorContext(role in {"MANAGER", "DEAN"})
# - require_phd_vc_or_higher()   -> PhdActorContext(role in {"MANAGER", "DEAN", "VICE_CHANCELLOR"})
# - assert_candidate_scope(db, actor, candidate) -> raises 403 if actor.role == "ASSISTANT_DEAN" and candidate's current cluster_id not in scoped_cluster_ids
```

### Document Download Positive-Allowlist Pattern
Following the secure pattern verified in [vc_directives_service.py](file:///c:/Projects/VYASA/backend/app/services/vc_directives_service.py#L1289-L1329) (and explicitly avoiding the negative `if "applicant" in roles` pattern noted in NIVARAN):
1. Authenticate via `get_phd_actor()`.
2. Load `PhdDocument` and parent `PhdCandidate`.
3. Call `assert_candidate_scope(db, actor, candidate)`.
4. Validate `document.storage_key.startswith(f"sama_veda/phd/{candidate.id}/")`.
5. Resolve via `storage_service.get_file_path(document.storage_key)`, write audit `DOCUMENT_DOWNLOADED`, and stream `FileResponse`.

---

## 5. Role Interaction Sequence (Directives & Monitoring)

```mermaid
flowchart LR
    SA["Super Admin (/admin/atharva/*)"] -->|"Maps Subjects -> Cluster -> Assistant Dean"| Routing["Subject Cluster Routing Table"]
    Mgr["Manager"] -->|"Creates Candidate, QC Docs, Step 2 Dispatch, Experts, Reports, VIVA"| PhD["SAMIKSHA Ph.D. Workspace"]
    Dean["Dean"] -->|"Reviews Step 1 (Approve/Return/Reject) & Issues Directives"| PhD
    VC["Vice Chancellor"] -->|"Views Executive Overview & e-Office Status"| PhD
    Routing -->|"Dynamic Cluster Jurisdiction + Reminder Recipient"| AD["Assistant Dean"]
    PhD -->|"Day 16+ Daily Overdue Reminders (Email + In-App)"| AD
    AD -->|"Views Scoped Cases & Overdue Queue; Responds to Directives"| PhD
```
