# P1R2 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Workflow State Machine

**Document:** `P1R2_PhD_Workflow_State_Machine.md`  
**Revision:** `R2` (Clarifies `THESIS_DISPATCHED` as a milestone event into persisted `REPORTS_PENDING`; aligns `REJECTED_BY_DEAN` terminal metadata lock under `PBD-05`; separates VC e-Office round immutability; integrates `P1-E`, `P1-C`, `P1-D`, and `PBD-08`)  
**Phase:** Design-Only Specification (Zero Implementation)  
**Date:** 2026-12-03 (IST)

---

## 1. Canonical Persisted Stages (`13` Resting States)

`QC_DRAFT`, `SUBMITTED_TO_DEAN`, `RETURNED_BY_DEAN`, `REJECTED_BY_DEAN`, `DEAN_APPROVED`, `VC_EOFFICE_PENDING`, `VC_RETURNED`, `VC_REJECTED`, `VC_APPROVED`, `REPORTS_PENDING`, `READY_FOR_VIVA`, `CLOSED`, `CANCELLED`.

> **Interpretation of `THESIS_DISPATCHED` (Issue E):** `THESIS_DISPATCHED` is an **append-only milestone event** (`action_name = 'STEP2_THESIS_DISPATCHED'`, `from_stage = 'VC_APPROVED'`, `to_stage = 'REPORTS_PENDING'`) in `sama_phd_candidate_stage_history`, executed atomically inside `POST /step2/dispatch` when `thesis_sent_date`, dispatch proof, and all 3 initial experts are saved together. It is **not** a resting persisted `workflow_stage` value on `sama_phd_candidates` or a zero-count dashboard stage bucket.

```mermaid
stateDiagram-v2
    [*] --> QC_DRAFT : Manager creates candidate (P1-E governs AD validation)

    QC_DRAFT --> SUBMITTED_TO_DEAN : Manager submits Step 1 dossier
    QC_DRAFT --> CANCELLED : Manager cancels (reason required)

    SUBMITTED_TO_DEAN --> DEAN_APPROVED : Dean approves Step 1
    SUBMITTED_TO_DEAN --> RETURNED_BY_DEAN : Dean returns for correction
    SUBMITTED_TO_DEAN --> REJECTED_BY_DEAN : Dean rejects Step 1

    RETURNED_BY_DEAN --> SUBMITTED_TO_DEAN : Manager revises and resubmits (Round N+1)
    RETURNED_BY_DEAN --> CANCELLED : Manager cancels (reason required)

    REJECTED_BY_DEAN --> SUBMITTED_TO_DEAN : Resubmission only if PBD-05=B approved
    REJECTED_BY_DEAN --> CANCELLED : Terminal lock under PBD-05=A (Read-only archive/cancel)

    DEAN_APPROVED --> VC_EOFFICE_PENDING : Initiate e-Office Round N (submission fields immutable)
    DEAN_APPROVED --> VC_APPROVED : Direct completed e-Office Round (Proof required)
    DEAN_APPROVED --> CANCELLED : Cancellation per PBD-04

    VC_EOFFICE_PENDING --> VC_APPROVED : Finalize Round N -> VC_APPROVED + Proof (Row frozen)
    VC_EOFFICE_PENDING --> VC_RETURNED : Finalize Round N -> VC_RETURNED (Distinct stage; Row frozen)
    VC_EOFFICE_PENDING --> VC_REJECTED : Finalize Round N -> VC_REJECTED (Row frozen)

    VC_RETURNED --> VC_EOFFICE_PENDING : Initiate new e-Office Round N+1 (Prior round preserved)
    VC_RETURNED --> SUBMITTED_TO_DEAN : Revise and resubmit Step 1 to Dean
    VC_RETURNED --> CANCELLED : Cancellation per PBD-04

    VC_REJECTED --> CANCELLED : Terminal archive / close rejected record

    VC_APPROVED --> REPORTS_PENDING : Event STEP2_THESIS_DISPATCHED (Thesis Sent Date + Proof + 3 Experts)
    VC_APPROVED --> CANCELLED : Cancellation per PBD-04

    REPORTS_PENDING --> READY_FOR_VIVA : 3rd current active expert report marked RECEIVED
    READY_FOR_VIVA --> REPORTS_PENDING : Active expert replaced before VIVA scheduled
    READY_FOR_VIVA --> CLOSED : Schedule VIVA (3/3 locked FOR UPDATE + 1 of 3 current experts + VIVA Date)

    CLOSED --> [*]
    CANCELLED --> [*]
```

---

## 2. Stage-by-Stage Rules & R2 Guard Alignment

| Persisted Stage | `step1_status` / `step2_status` | Responsible Role | Permitted Mutations & Same-Stage Actions | Locked / Prohibited Actions | Next States |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`QC_DRAFT`** | `NOT_SUBMITTED` / `NOT_STARTED` | `MANAGER` | Edit metadata & `subject_id` (reason audited), upload QC/committee docs, save Committee Review, submit to Dean (`SUBMITTED_TO_DEAN`), cancel | Step 2, Directives *(if unroutable under `P1-E`=B)* | `SUBMITTED_TO_DEAN`, `CANCELLED` |
| **`SUBMITTED_TO_DEAN`** | `SUBMITTED_TO_DEAN` / `NOT_STARTED` | `DEAN` | Dean `Approve`/`Return`/`Reject` (remarks mandatory); Dean may issue directive | All Manager dossier, doc, committee, and subject edits locked (`409`) | `DEAN_APPROVED`, `RETURNED_BY_DEAN`, `REJECTED_BY_DEAN` |
| **`RETURNED_BY_DEAN`** | `RETURNED_BY_DEAN` / `NOT_STARTED` | `MANAGER` | Edit metadata/`subject_id`, upload `v2+` docs, record new Committee Review cycle, resubmit (`round+1`), cancel | Direct Step 2 entry (`409`) | `SUBMITTED_TO_DEAN`, `CANCELLED` |
| **`REJECTED_BY_DEAN`** *(Issue G — `PBD-05`)* | `REJECTED_BY_DEAN` / `NOT_STARTED` | **Read-Only** *(if `PBD-05`=A)* / `MANAGER` *(if `PBD-05`=B)* | **Under `PBD-05` Option A (Terminal):** View dossier/vault only (plus optional terminal `CANCELLED` status tag if required). **Under Option B:** Revise and resubmit `round+1`. | **Under `PBD-05` Option A: `PATCH /candidates/{id}`, doc uploads, committee edits, Step 1 submit ALL return `409 PHD_CASE_TERMINAL_REJECTED`!** | `CANCELLED` *(or `SUBMITTED_TO_DEAN` if `PBD-05`=B)* |
| **`DEAN_APPROVED`** | `DEAN_APPROVED` / `NOT_STARTED` | `MANAGER`, `DEAN` *(VC per `PBD-02`)* | Initiate VC e-Office round (`VC_EOFFICE_PENDING`) or combined approval round (`VC_APPROVED` + proof); metadata/subject edits pre-dispatch allowed with audit; cancel per `PBD-04` | Step 2 dispatch (`409`) | `VC_EOFFICE_PENDING`, `VC_APPROVED`, `CANCELLED` |
| **`VC_EOFFICE_PENDING`** | `VC_EOFFICE_PENDING` / `NOT_STARTED` | `MANAGER`, `DEAN` *(VC per `PBD-02`)* | Record once-only VC outcome (`VC_APPROVED`, `VC_RETURNED`, `VC_REJECTED`) on active round | Overwriting submission details (`eoffice_file_number`, `sent_to_vc_date`) or opening duplicate `VC_EOFFICE_PENDING` round (`409`) | `VC_APPROVED`, `VC_RETURNED`, `VC_REJECTED`, `CANCELLED` |
| **`VC_RETURNED`** | `VC_RETURNED` / `NOT_STARTED` | `MANAGER`, `DEAN` | Revise & resubmit to Dean (`SUBMITTED_TO_DEAN`) OR initiate **new** VC e-Office round `N+1` (`VC_EOFFICE_PENDING`), or cancel (`PBD-04`) | Modifying finalized Round `N` (`409`) | `VC_EOFFICE_PENDING`, `SUBMITTED_TO_DEAN`, `CANCELLED` |
| **`VC_REJECTED`** | `VC_REJECTED` / `NOT_STARTED` | **Read-Only** | View dossier/proof; terminal archive / cancel (`CANCELLED`) | All `PATCH /candidates/{id}`, uploads, resubmissions (`409`) | `CANCELLED` |
| **`VC_APPROVED`** | `VC_APPROVED` / `NOT_STARTED` | `MANAGER` | Initiate Step 2 (`thesis_sent_date`, `THESIS_DISPATCH_PROOF`, 3 experts -> event `STEP2_THESIS_DISPATCHED` -> **`REPORTS_PENDING`**) | Scheduling VIVA without Step 2 | `REPORTS_PENDING`, `CANCELLED` |
| **`REPORTS_PENDING`** | `VC_APPROVED` / `REPORTS_IN_PROGRESS` | `MANAGER`, `DEAN`, `AD` *(directives)* | Record/correct current expert reports, replace expert (`Slots 1..3`), archive late replaced report (`P1-D`), submit/decide **`P1-C`** subject correction request, directives, Day-16+ reminders | **Direct `PATCH /candidates` `subject_id` change (`409`)**, evaluating replaced slot via active report endpoint (`409`), VIVA scheduling (`< 3` reports -> `409`) | `READY_FOR_VIVA`, `CANCELLED` *(per `PBD-04`)* |
| **`READY_FOR_VIVA`** | `VC_APPROVED` / `READY_FOR_VIVA` | `MANAGER` *(or `DEAN` per `PBD-06`)* | Select 1 of 3 current experts + `viva_date` (`PBD-08`) -> **`CLOSED`**; report correction; replace expert (reverts to `REPORTS_PENDING`); subject correction (`P1-C`); late report archive (`P1-D`) | Selecting replaced/other expert (`422`), direct `subject_id` edit (`409`) | `CLOSED`, `REPORTS_PENDING` |
| **`CLOSED`** | `VC_APPROVED` / `VIVA_SCHEDULED` | **Read-Only** *(+ guarded `P1-B`/`PBD-03`/`P1-D`)* | View dossier & downloads; **optional `P1-B`:** respond/followup/close *already-open* directives; **optional `PBD-03`:** reschedule VIVA date (keeps `CLOSED`); **optional `P1-D`:** archive late report from previously replaced expert (no stage/count change) | Creating **new** directives, Step 1/2 edits, expert replacement, new Step 2 reminders (`409`) | *(Terminal)* |
| **`CANCELLED`** | Preserved | **Read-Only** | View cancelled dossier & audit logs; reminders stopped | Every mutation (`409`) | *(Terminal)* |

---

## 3. Transactional Locking & Invariants (Issues I, J, K)

- Every state transition locks `sama_phd_candidates` via `SELECT ... FOR UPDATE` + optimistic `expected_version`.
- **VIVA Scheduling Lock (`POST /viva-schedule`):** Locks candidate row + 3 current `sama_phd_expert_assignments` (`FOR UPDATE`) + 3 `sama_phd_expert_evaluations` (`FOR UPDATE`) atomically; asserts `len == 3`, slots `{1, 2, 3}`, all 3 `report_status == 'RECEIVED'` with `report_document_id IS NOT NULL`, `selected_expert_assignment_id` in those 3 active IDs, and `viva_date` valid under **`PBD-08`** (`>= max(3 report_received_dates)`).
- **`report_received_date` Baseline Validation (Issue K):**
  - Initial experts (`assignment_sequence == 1`): `candidate.thesis_sent_date <= report_received_date <= today_ist()` (and `>= assignment.dispatch_date`).
  - Replacement experts (`assignment_sequence >= 2`): `assignment.dispatch_date <= report_received_date <= today_ist()` (pending reminder timer baseline stays governed by **`PBD-01`**).
  - Late reports on replaced experts (`P1-D`): `assignment.dispatch_date <= late_report_received_date <= today_ist()`.
