# P1R1 — VYASAᴺ SAMIKSHA Ph.D. Process Management: Workflow State Machine

**Document:** `P1R1_PhD_Workflow_State_Machine.md`  
**Revision:** `R1` (Adds distinct `VC_EOFFICE_PENDING`, `VC_RETURNED`, `VC_REJECTED`; post-dispatch subject lock; post-closure directive rules; past VIVA date prohibition; explicit report correction & late report states)  
**Phase:** P1 — Design-Only Specification (Zero Implementation)  
**Date:** 2026-12-03 (IST)

---

## 1. Master Candidate `workflow_stage` State Machine

Canonical enum (`14` states, identical across DB `CHECK`, API schemas, Dashboard counts, and UI badges):
`QC_DRAFT`, `SUBMITTED_TO_DEAN`, `RETURNED_BY_DEAN`, `REJECTED_BY_DEAN`, `DEAN_APPROVED`, `VC_EOFFICE_PENDING`, `VC_RETURNED`, `VC_REJECTED`, `VC_APPROVED`, `THESIS_DISPATCHED`, `REPORTS_PENDING`, `READY_FOR_VIVA`, `CLOSED`, `CANCELLED`.

```mermaid
stateDiagram-v2
    [*] --> QC_DRAFT : Manager creates candidate

    QC_DRAFT --> SUBMITTED_TO_DEAN : Manager submits Step 1 dossier
    QC_DRAFT --> CANCELLED : Manager cancels (reason required)

    SUBMITTED_TO_DEAN --> DEAN_APPROVED : Dean approves Step 1
    SUBMITTED_TO_DEAN --> RETURNED_BY_DEAN : Dean returns for correction
    SUBMITTED_TO_DEAN --> REJECTED_BY_DEAN : Dean rejects Step 1

    RETURNED_BY_DEAN --> SUBMITTED_TO_DEAN : Manager revises and resubmits (Round N+1)
    RETURNED_BY_DEAN --> CANCELLED : Manager cancels (reason required)

    REJECTED_BY_DEAN --> SUBMITTED_TO_DEAN : Re-submission if permitted by PBD-05
    REJECTED_BY_DEAN --> CANCELLED : Terminal closure of rejected case

    DEAN_APPROVED --> VC_EOFFICE_PENDING : Manager or Dean marks Sent to VC (e-Office Round N)
    DEAN_APPROVED --> VC_APPROVED : Direct VC approval proof entry (creates completed e-Office Round)
    DEAN_APPROVED --> CANCELLED : Cancellation per PBD-04

    VC_EOFFICE_PENDING --> VC_APPROVED : VC Approved + e-Office File No + Proof Doc
    VC_EOFFICE_PENDING --> VC_RETURNED : VC returns file in e-Office (Distinct from RETURNED_BY_DEAN)
    VC_EOFFICE_PENDING --> VC_REJECTED : VC rejects file in e-Office

    VC_RETURNED --> VC_EOFFICE_PENDING : Clarify & forward new e-Office Round (Round N+1)
    VC_RETURNED --> SUBMITTED_TO_DEAN : Substantial revision resubmitted to Dean
    VC_RETURNED --> CANCELLED : Cancellation per PBD-04

    VC_REJECTED --> CANCELLED : Terminal closure of VC-rejected case

    VC_APPROVED --> THESIS_DISPATCHED : Manager records Thesis Sent Date + Doc + 3 Experts
    VC_APPROVED --> CANCELLED : Cancellation per PBD-04

    THESIS_DISPATCHED --> REPORTS_PENDING : Atomic transition with 3 PENDING active evaluations
    REPORTS_PENDING --> READY_FOR_VIVA : 3rd current active expert report marked RECEIVED
    READY_FOR_VIVA --> REPORTS_PENDING : Active expert replaced before VIVA scheduled
    READY_FOR_VIVA --> CLOSED : Select 1 of 3 current experts + VIVA Date (>= today_ist)

    CLOSED --> [*]
    CANCELLED --> [*]
```

---

## 2. State Transition & Action Matrix

| State (`workflow_stage`) | `step1_status` / `step2_status` | Entry Condition | Responsible Role | Permitted Actions & Same-Stage Events | Validation & Document Rules | Next Possible States |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`QC_DRAFT`** | `NOT_SUBMITTED` / `NOT_STARTED` | Manager creates candidate | `MANAGER` | Edit metadata & `subject_id` (audited), upload QC/committee docs, save Committee Review, submit to Dean, cancel | Unique `registration_number`; active `subject_id` (onboarding behavior if AD inactive governed by **`P1-E`**); committee minutes upload rule per **`P1-A`**; `QUALITY_CHECK_DOSSIER` mandatory | `SUBMITTED_TO_DEAN`, `CANCELLED` |
| **`SUBMITTED_TO_DEAN`** | `SUBMITTED_TO_DEAN` / `NOT_STARTED` | Manager submits Step 1 | `DEAN` | Dean reviews & chooses `Approve`, `Return for Correction`, or `Reject`; Dean may issue directive | Dossier locked against Manager edits; mandatory Dean remarks (`>= 5` chars) | `DEAN_APPROVED`, `RETURNED_BY_DEAN`, `REJECTED_BY_DEAN` |
| **`RETURNED_BY_DEAN`** | `RETURNED_BY_DEAN` / `NOT_STARTED` | Dean returns Step 1 | `MANAGER` | Edit metadata/`subject_id`, upload new document versions (`v2+`), create new Committee Review cycle, resubmit (`round+1`), cancel | Prior approval round preserved immutable | `SUBMITTED_TO_DEAN`, `CANCELLED` |
| **`REJECTED_BY_DEAN`** | `REJECTED_BY_DEAN` / `NOT_STARTED` | Dean rejects Step 1 | `MANAGER` | View remarks; cancel (`CANCELLED`) or start new submission cycle per **`PBD-05`** | Remarks preserved | `CANCELLED` *(or `SUBMITTED_TO_DEAN` per **`PBD-05`**)* |
| **`DEAN_APPROVED`** | `DEAN_APPROVED` / `NOT_STARTED` | Dean approves Step 1 | `MANAGER`, `DEAN` *(VC per **`PBD-02`**)* | Initiate VC e-Office round (`VC_EOFFICE_PENDING`) or record immediate `VC_APPROVED` with proof; cancel per **`PBD-04`** | Latest `step1_approvals` row must be `APPROVED`; cannot start Step 2 yet | `VC_EOFFICE_PENDING`, `VC_APPROVED`, `CANCELLED` |
| **`VC_EOFFICE_PENDING`** | `VC_EOFFICE_PENDING` / `NOT_STARTED` | e-Office round initiated | `MANAGER`, `DEAN` *(VC per **`PBD-02`**)* | Record VC outcome (`VC_APPROVED`, `VC_RETURNED`, `VC_REJECTED`) | `eoffice_file_number`, `sent_to_vc_date`, `vc_decision_date >= sent_to_vc_date`; `VC_EOFFICE_PROOF` mandatory for `VC_APPROVED` | `VC_APPROVED`, `VC_RETURNED`, `VC_REJECTED`, `CANCELLED` |
| **`VC_RETURNED`** | `VC_RETURNED` / `NOT_STARTED` | VC returns e-Office file | `MANAGER`, `DEAN` | Edit dossier & resubmit to Dean (`SUBMITTED_TO_DEAN`) OR clarify & re-submit new e-Office round (`eoffice_round_number + 1 -> VC_EOFFICE_PENDING`), or cancel | Previous e-Office round archived (`is_current=False`), never overwritten! | `VC_EOFFICE_PENDING`, `SUBMITTED_TO_DEAN`, `CANCELLED` |
| **`VC_REJECTED`** | `VC_REJECTED` / `NOT_STARTED` | VC rejects e-Office file | `MANAGER` | View proof/remarks; cancel dossier | Previous e-Office round preserved (`VC_REJECTED`) | `CANCELLED` |
| **`VC_APPROVED`** | `VC_APPROVED` / `NOT_STARTED` | `VC_APPROVED` recorded with proof | `MANAGER` | Initiate Step 2: record `thesis_sent_date`, `THESIS_DISPATCH_PROOF`, and assign 3 experts (Slots 1, 2, 3) | Step 1 `VC_APPROVED` & `VC_EOFFICE_PROOF` verified; `thesis_sent_date >= vc_decision_date`; exactly 3 experts | `THESIS_DISPATCHED` -> `REPORTS_PENDING`, `CANCELLED` |
| **`THESIS_DISPATCHED`** | `VC_APPROVED` / `THESIS_DISPATCHED` | Step 2 dispatch saved | System | Atomic intermediate state immediately transitioning to `REPORTS_PENDING` in same transaction | 3 current experts + 3 `PENDING` evaluations created | `REPORTS_PENDING` |
| **`REPORTS_PENDING`** | `VC_APPROVED` / `REPORTS_IN_PROGRESS` | Step 2 active (`1..3` current reports `PENDING`) | `MANAGER`, `DEAN`, `AD` *(directives)* | Record/correct expert reports (versioned), replace active expert in Slot 1/2/3, archive late report on superseded slot (`P1-D`), post-dispatch subject correction (`P1-C`), directives, daily reminders | Ordinary `PATCH /candidates` blocks `subject_id` changes! `report_received_date >= dispatch_date` & `<= today_ist()`; `EXPERT_REPORT` mandatory | `READY_FOR_VIVA`, `CANCELLED` *(per `PBD-04`)* |
| **`READY_FOR_VIVA`** | `VC_APPROVED` / `READY_FOR_VIVA` | All 3 active experts have `report_status='RECEIVED'` | `MANAGER` *(or `DEAN` per **`PBD-06`**)* | Schedule VIVA (`selected_expert` from 3 current + `viva_date >= today_ist()`) -> closes case; update/correct report; replace expert if required -> returns to `REPORTS_PENDING` | `FOR UPDATE` verifies exact 3/3 active `RECEIVED` reports + valid `EXPERT_REPORT` docs | `CLOSED`, `REPORTS_PENDING` |
| **`CLOSED`** | `VC_APPROVED` / `VIVA_SCHEDULED` | VIVA scheduled (`sama_phd_viva_schedules` saved) | `READ-ONLY` *(except **`P1-B`** / **`PBD-03`**)* | View dossier, download private vault files; **optional per `P1-B`:** continue/close *already-open* directives; **optional per `PBD-03`:** reschedule VIVA date (keeps `CLOSED`). **New Step 2 actions & NEW directives strictly blocked!** | `closed_at` recorded; reminders stopped | *(Terminal)* |
| **`CANCELLED`** | Preserved at cancel / Preserved | Authorized pre-closure cancellation | `READ-ONLY` | View cancelled dossier & audit logs; reminders stopped; new actions blocked | `cancellation_reason` mandatory | *(Terminal)* |

---

## 3. Sub-State Machines

### 3A. Independent Expert Evaluation Sub-State (Per Slot `1`, `2`, `3`)
```mermaid
stateDiagram-v2
    [*] --> PENDING : Expert assigned (initial or replacement)
    PENDING --> RECEIVED : Record report + received_date + recommendation + doc (v1)
    PENDING --> SUPERSEDED_BY_REPLACEMENT : Expert replaced before report received
    RECEIVED --> RECEIVED : Report correction (v2+ doc + correction_reason; old file retained)
    RECEIVED --> SUPERSEDED_BY_REPLACEMENT : Exception replacement -> candidate reverts to REPORTS_PENDING
    SUPERSEDED_BY_REPLACEMENT --> SUPERSEDED_BY_REPLACEMENT : Archive late report (P1-D; never counts toward 3/3)
```

### 3B. VC e-Office Multi-Round Lifecycle (`sama_phd_vc_eoffice_records`)
```mermaid
stateDiagram-v2
    [*] --> VC_EOFFICE_PENDING : Round N created (eoffice_file_number + sent_to_vc_date)
    VC_EOFFICE_PENDING --> VC_APPROVED : Approval proof uploaded -> Candidate VC_APPROVED
    VC_EOFFICE_PENDING --> VC_RETURNED : Returned by VC -> Candidate VC_RETURNED (Round N preserved)
    VC_EOFFICE_PENDING --> VC_REJECTED : Rejected by VC -> Candidate VC_REJECTED
```

### 3C. Dean ↔ Assistant Dean Directives (`sama_phd_directives`)
```mermaid
stateDiagram-v2
    [*] --> OPEN : Dean issues formal directive on non-closed candidate
    OPEN --> RESPONDED : Scoped Assistant Dean submits response (+ optional doc)
    RESPONDED --> UNDER_REVIEW : Dean requests clarification / adds follow-up
    UNDER_REVIEW --> RESPONDED : Scoped Assistant Dean responds
    OPEN --> CLOSED : Dean closes directly with remarks
    RESPONDED --> CLOSED : Dean closes after reviewing response
    UNDER_REVIEW --> CLOSED : Dean closes after follow-up
    CLOSED --> [*]
```

---

## 4. Invalid Transitions & Enforcement Guards

Every state-changing endpoint locks the `sama_phd_candidates` row via `SELECT ... FOR UPDATE` and checks `expected_version` (`409 CONCURRENT_MODIFICATION`).

| Invalid Action | Detection Condition | Response |
| :--- | :--- | :--- |
| Ordinary `PATCH /candidates` changing `subject_id` after dispatch | `workflow_stage IN ('REPORTS_PENDING','READY_FOR_VIVA','CLOSED','CANCELLED')` | `409 PHD_SUBJECT_LOCKED_AFTER_DISPATCH` |
| Recording `VC_RETURNED` directly as `RETURNED_BY_DEAN` | Never permitted — VC returns always transition to `VC_RETURNED` | Distinct enum invariant |
| Starting new VC e-Office round while `VC_EOFFICE_PENDING` already `is_current=True` | `uq_sama_phd_vce_one_current` | `409 PHD_INVALID_STAGE_TRANSITION` |
| Scheduling VIVA with past date (`viva_date < today_ist()`) or `< max(report_received_dates)` | Service date validation | `422 PHD_INVALID_VIVA_DATE` |
| Scheduling VIVA with `< 3` current `RECEIVED` reports | `FOR UPDATE` evaluation count `< 3` | `409 PHD_ALL_REPORTS_NOT_RECEIVED` |
| Scheduling VIVA selecting a replaced (`is_current=False`) or foreign candidate expert | Service check + DB composite FK `(candidate_id, selected_expert_assignment_id)` | `422 PHD_INVALID_VIVA_EXPERT` |
| Evaluating replaced expert via active report endpoint | `assignment.is_current == False` | `409` *(directs to archive-late-report endpoint if `P1-D`)* |
| Correcting `RECEIVED` report without `correction_reason` | Empty `correction_reason` when `report_version >= 1` | `422` |
| Creating **new** directive or Step 2 mutation on `CLOSED` / `CANCELLED` candidate | `workflow_stage IN ('CLOSED','CANCELLED')` | `409` |
