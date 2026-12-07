# P1R3 — VYASAᴺ SAMIKSHA Ph.D. Process Management: Workflow State Machine

**Document:** `P1R3_PhD_Workflow_State_Machine.md`  
**Revision:** `R3` (Aligns VC e-Office two-mode immutability, `P1-E` Option B Step 1 sub-policies B1/B2, `PBD-08` Option C pre-VIVA override loop, `P1-C` request withdrawal `CANCELLED`, `P1-D` Option B vault rules, and explicit 13-stage metadata locking)  
**Phase:** Design-Only Specification (Zero Implementation)  
**Date:** 2026-12-03 (IST)

---

## 1. Canonical Persisted Stages (`13` Resting States)

`QC_DRAFT`, `SUBMITTED_TO_DEAN`, `RETURNED_BY_DEAN`, `REJECTED_BY_DEAN`, `DEAN_APPROVED`, `VC_EOFFICE_PENDING`, `VC_RETURNED`, `VC_REJECTED`, `VC_APPROVED`, `REPORTS_PENDING`, `READY_FOR_VIVA`, `CLOSED`, `CANCELLED`.  
*(Reminder: `THESIS_DISPATCHED` is an append-only milestone event `STEP2_THESIS_DISPATCHED` in `sama_phd_candidate_stage_history`, NEVER a resting `workflow_stage`.)*

```mermaid
stateDiagram-v2
    [*] --> QC_DRAFT : Manager creates candidate (P1-E Option A or B)

    QC_DRAFT --> SUBMITTED_TO_DEAN : Manager submits Step 1 (P1-E Option B1 allows; B2 blocks if unrouted)
    QC_DRAFT --> CANCELLED : Manager cancels (reason required)

    SUBMITTED_TO_DEAN --> DEAN_APPROVED : Dean approves Step 1
    SUBMITTED_TO_DEAN --> RETURNED_BY_DEAN : Dean returns for correction
    SUBMITTED_TO_DEAN --> REJECTED_BY_DEAN : Dean rejects Step 1

    RETURNED_BY_DEAN --> SUBMITTED_TO_DEAN : Manager revises and resubmits (Round N+1)
    RETURNED_BY_DEAN --> CANCELLED : Manager cancels (reason required)

    REJECTED_BY_DEAN --> SUBMITTED_TO_DEAN : Only if PBD-05 Option B approved
    REJECTED_BY_DEAN --> CANCELLED : Under PBD-05 Option A (All edits/resubmissions locked 409)

    DEAN_APPROVED --> VC_EOFFICE_PENDING : Initiate Round N (INITIATE_ONLY; submission + initiation_remarks immutable)
    DEAN_APPROVED --> VC_APPROVED : Direct Round N (INITIATE_WITH_DECISION + Proof; frozen on INSERT)
    DEAN_APPROVED --> VC_RETURNED : Direct Round N returned (INITIATE_WITH_DECISION; frozen on INSERT)
    DEAN_APPROVED --> VC_REJECTED : Direct Round N rejected (INITIATE_WITH_DECISION; frozen on INSERT)
    DEAN_APPROVED --> CANCELLED : Cancellation per PBD-04

    VC_EOFFICE_PENDING --> VC_APPROVED : Write-once Round N Decision + Proof (Row frozen forever)
    VC_EOFFICE_PENDING --> VC_RETURNED : Write-once Round N Decision (Row frozen; distinct from RETURNED_BY_DEAN)
    VC_EOFFICE_PENDING --> VC_REJECTED : Write-once Round N Decision (Row frozen)

    VC_RETURNED --> VC_EOFFICE_PENDING : Initiate Round N+1 (row locked MAX+1; flips Round N is_current=False)
    VC_RETURNED --> VC_APPROVED : Direct Round N+1 completion + Proof
    VC_RETURNED --> SUBMITTED_TO_DEAN : Revise QC and resubmit Step 1 to Dean
    VC_RETURNED --> CANCELLED : Cancellation per PBD-04

    VC_REJECTED --> CANCELLED : Terminal archive / close rejected record

    VC_APPROVED --> REPORTS_PENDING : Event STEP2_THESIS_DISPATCHED (Active AD routing REQUIRED under all P1-E options)
    VC_APPROVED --> CANCELLED : Cancellation per PBD-04

    REPORTS_PENDING --> READY_FOR_VIVA : 3rd current active expert report marked RECEIVED
    READY_FOR_VIVA --> REPORTS_PENDING : Active expert replaced before VIVA scheduled
    READY_FOR_VIVA --> CLOSED : Schedule VIVA (3/3 FOR UPDATE + PBD-08 date rule + Optional Override)

    CLOSED --> [*]
    CANCELLED --> [*]
```

---

## 2. Sub-State Machines (`R3-02`, `R3-03`, `R3-06`)

### 2A. VC e-Office Round State (`sama_phd_vc_eoffice_records`)
- **`INITIATE_ONLY` Path:** Inserted in `VC_EOFFICE_PENDING` (`eoffice_round_number`, `eoffice_file_number`, `sent_to_vc_date`, `initiation_remarks`, initiator snapshots = **immutable forever**). Outcome transitions **once** to `VC_APPROVED | VC_RETURNED | VC_REJECTED` (`decided_recorded_at` set, row permanently frozen).
- **`INITIATE_WITH_DECISION` Path:** Inserted directly in `VC_APPROVED | VC_RETURNED | VC_REJECTED` (`decided_recorded_at = created_at`) — **100% immutable from birth**, zero mutable window!
- When a `VC_RETURNED` round is followed by Round `N+1`, `is_current` on Round `N` flips `TRUE -> FALSE` inside `SELECT ... FOR UPDATE` without touching any evidence column.

### 2B. Post-Dispatch Subject Correction Request (`P1-C`, `R3-06`)
- `PENDING_DEAN_APPROVAL` -> `APPROVED` (Dean decision; immediately updates `candidate.subject_id` + snapshots)
- `PENDING_DEAN_APPROVAL` -> `REJECTED` (Dean decision; original subject unchanged)
- `PENDING_DEAN_APPROVAL` -> `CANCELLED` (Pre-decision withdrawal/cancellation with mandatory reason + audit; frees candidate for new submission)

### 2C. Past VIVA Date Override Request (`PBD-08` Option C, `R3-03`)
- `PENDING_DEAN_APPROVAL` -> `APPROVED` (Dean approves with remarks; **prerequisite** before `POST/PATCH /viva-schedule` accepts `< today_ist()`)
- `APPROVED` -> `CONSUMED` (Atomic transition when Manager schedules/reschedules VIVA on `proposed_viva_date`)
- `PENDING_DEAN_APPROVAL` -> `REJECTED` (Dean rejects with remarks; past-date VIVA blocked; Manager must pick future date or submit new override request)
- `PENDING_DEAN_APPROVAL` -> `WITHDRAWN` (Manager withdraws request before Dean decision)

---

## 3. Authoritative Guard Rules (`R3-04`, `R3-05`, `R3-07`, `R3-09`)

1. **`P1-E` Option B Step 1 Gate:** Under Option B, `POST /step1/submit` is governed by sub-choice **B1** (allowed; Step 2 Dispatch & Directives blocked) vs **B2** (`422 PHD_ROUTING_INACTIVE_OR_UNASSIGNED` until active Assistant Dean exists). Under both B1 and B2, `POST /step2/dispatch` and `POST /directives` **strictly block** unmapped/inactive Assistant Dean routing.
2. **Candidate Field Locking Across 13 Stages (`R3-07`):** Detailed 13-stage × field-group matrix synchronized identically across API and Frontend (see `P1R3_PhD_RBAC_Matrix.md` §3 and `P1R3_PhD_API_Contracts.md` §2.4). Under `PBD-05` Option A, `REJECTED_BY_DEAN` locks 100% of candidate edits, document uploads, committee edits, and Step 1 submissions (`409 PHD_CASE_TERMINAL_REJECTED`).
3. **`report_received_date` Validation (`Issue K`):** Initial slots (`assignment_sequence == 1`): `candidate.thesis_sent_date <= report_received_date <= today_ist()` (and `>= dispatch_date`). Replacement slots (`assignment_sequence >= 2`): `assignment.dispatch_date <= report_received_date <= today_ist()`. Late replaced-expert archival (`P1-D`): `assignment.dispatch_date <= late_report_received_date <= today_ist()`.
4. **Post-Closure (`CLOSED`) Boundaries:** Step 2 edits, expert replacements, new directives, and (under `P1-D` Option B) general `OTHER` uploads are strictly blocked (`409`). Allowed post-closure actions are strictly gated by pending sign-offs **`P1-B`** (continuing already-open directives), **`PBD-03`** (audited VIVA date rescheduling keeping `CLOSED`), and **`P1-D` Option A1** (structured late report archival without changing 3/3 counts or `CLOSED`).
