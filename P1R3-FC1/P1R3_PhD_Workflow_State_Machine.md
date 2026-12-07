# P1R3-FC1 — VYASAᴺ SAMIKSHA Ph.D. Process Management: Workflow State Machine

**Document:** `P1R3_PhD_Workflow_State_Machine.md` *(Revised in Package `P1R3-FC1`)*  
**Phase:** Design-Only Specification (Zero Implementation)  
**Date:** 2026-12-03 (IST)

> **Focused Correction Summary (`P1R3 → P1R3-FC1`):**
> - **FC1-01:** Explicitly contrasts `PBD-05` Option A (terminal `409` lock on all edits/uploads/committee/resubmit in `REJECTED_BY_DEAN`) vs Option B (symmetry with `RETURNED_BY_DEAN`, allowing `G2`–`G6` edits, `v2+` docs, `cycle+1` committee reviews, and `round+1` submission).
> - **FC1-03:** Uses canonical `POST /candidates/{candidate_id}/documents` for `P1-D` Option B (`OTHER` upload strictly pre-closure).
> - **FC1-04:** Explicit 12-invariant enforcement table for `PBD-08` Option C override lifecycle (`INITIAL_SCHEDULE` vs `RESCHEDULE`, pre-approval, rollback recovery, single consumption).

---

## 1. Canonical Persisted Stages (`13` Resting States)

`QC_DRAFT`, `SUBMITTED_TO_DEAN`, `RETURNED_BY_DEAN`, `REJECTED_BY_DEAN`, `DEAN_APPROVED`, `VC_EOFFICE_PENDING`, `VC_RETURNED`, `VC_REJECTED`, `VC_APPROVED`, `REPORTS_PENDING`, `READY_FOR_VIVA`, `CLOSED`, `CANCELLED`.  
*(Note: `THESIS_DISPATCHED` is strictly a milestone event `STEP2_THESIS_DISPATCHED` in `sama_phd_candidate_stage_history`.)*

```mermaid
stateDiagram-v2
    [*] --> QC_DRAFT : Manager creates candidate (P1-E Option A or B)

    QC_DRAFT --> SUBMITTED_TO_DEAN : Step 1 Submit (P1-E Option B1 allows; B2 blocks if unrouted)
    QC_DRAFT --> CANCELLED : Manager cancels

    SUBMITTED_TO_DEAN --> DEAN_APPROVED : Dean approves
    SUBMITTED_TO_DEAN --> RETURNED_BY_DEAN : Dean returns for correction
    SUBMITTED_TO_DEAN --> REJECTED_BY_DEAN : Dean rejects

    RETURNED_BY_DEAN --> SUBMITTED_TO_DEAN : Revise & resubmit (Round N+1)
    RETURNED_BY_DEAN --> CANCELLED : Cancel

    REJECTED_BY_DEAN --> SUBMITTED_TO_DEAN : ONLY if PBD-05 Option B approved (New cycle + Round N+1)
    REJECTED_BY_DEAN --> CANCELLED : Terminal archive under PBD-05 Option A (All edits locked 409)

    DEAN_APPROVED --> VC_EOFFICE_PENDING : INITIATE_ONLY Round N (submission + initiation_remarks immutable)
    DEAN_APPROVED --> VC_APPROVED : INITIATE_WITH_DECISION Round N + Proof (frozen on INSERT)
    DEAN_APPROVED --> VC_RETURNED : INITIATE_WITH_DECISION Round N returned (frozen on INSERT)
    DEAN_APPROVED --> VC_REJECTED : INITIATE_WITH_DECISION Round N rejected (frozen on INSERT)
    DEAN_APPROVED --> CANCELLED : Cancel per PBD-04

    VC_EOFFICE_PENDING --> VC_APPROVED : Finalize Round N -> VC_APPROVED + Proof (frozen)
    VC_EOFFICE_PENDING --> VC_RETURNED : Finalize Round N -> VC_RETURNED (distinct from RETURNED_BY_DEAN)
    VC_EOFFICE_PENDING --> VC_REJECTED : Finalize Round N -> VC_REJECTED (frozen)

    VC_RETURNED --> VC_EOFFICE_PENDING : Round N+1 (row locked MAX+1; Round N is_current=False)
    VC_RETURNED --> VC_APPROVED : Direct Round N+1 + Proof
    VC_RETURNED --> SUBMITTED_TO_DEAN : Revise QC and resubmit to Dean
    VC_RETURNED --> CANCELLED : Cancel per PBD-04

    VC_REJECTED --> CANCELLED : Terminal archive / close

    VC_APPROVED --> REPORTS_PENDING : Event STEP2_THESIS_DISPATCHED (Active AD required under all P1-E options)
    VC_APPROVED --> CANCELLED : Cancel per PBD-04

    REPORTS_PENDING --> READY_FOR_VIVA : 3rd current expert report RECEIVED
    READY_FOR_VIVA --> REPORTS_PENDING : Active expert replaced before VIVA scheduled
    READY_FOR_VIVA --> CLOSED : Schedule VIVA (3/3 FOR UPDATE + PBD-08 date rule + Consume Override if C)

    CLOSED --> [*]
    CANCELLED --> [*]
```

---

## 2. `PBD-05` Stage-Transition & Guard Matrix (`REJECTED_BY_DEAN` — `FC1-01`)

| Policy Branch (`PENDING SIGN-OFF`) | Candidate Edits (`PATCH /candidates/{candidate_id}`) | Document Upload (`POST /candidates/{candidate_id}/documents`) | Committee Review (`POST .../committee-reviews`) | Step 1 Resubmit (`POST .../step1/submit`) | Permitted Next States |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`PBD-05` Option A (`Terminal Rejection`)** | **BLOCKED (`409 PHD_CASE_TERMINAL_REJECTED`)** across `G1`–`G6` | **BLOCKED (`409`)** | **BLOCKED (`409`)** | **BLOCKED (`409`)** | `CANCELLED` *(read/cancel only)* |
| **`PBD-05` Option B (`Revision Permitted`)** | `MANAGER` may edit `G2` (`registration_number`, reason + unique check), `G3`, `G4`, `G5`, and `G6` (`subject_id`, reason + `P1-E` routing check) | `MANAGER` uploads `v2+` QC/committee docs (prior versions retained) | `MANAGER` records new cycle `review_cycle_number + 1` (prior cycle kept) | `MANAGER` submits `round_number + 1` (`SUBMITTED_TO_DEAN`) | `SUBMITTED_TO_DEAN`, `CANCELLED` |

---

## 3. Complete `PBD-08` Option C Override Lifecycle & Invariants Matrix (`FC1-04`)

| # | Lifecycle Invariant (`PBD-08` Option C — `PENDING SIGN-OFF`) | Enforcement Mechanism (`DB` / `Service` / `RBAC` / `Audit`) |
| :--- | :--- | :--- |
| **1** | Only matching candidate's override request can be consumed | **DB:** Composite FK `sama_phd_viva_schedules(candidate_id, override_request_id) -> sama_phd_viva_date_override_requests(candidate_id, id)` + **Service (`FOR UPDATE`):** `override.candidate_id == candidate.id` |
| **2** | Proposed VIVA date matches scheduled VIVA date | **Service (`FOR UPDATE`):** `override.proposed_viva_date == payload.viva_date` (`422` otherwise) |
| **3** | Override `request_context` matches initial schedule vs reschedule | **Service (`FOR UPDATE`):** `POST /viva-schedule` requires `INITIAL_SCHEDULE`; `PATCH /viva-schedule` requires `RESCHEDULE` (`422 PHD_VIVA_OVERRIDE_CONTEXT_MISMATCH`) |
| **4** | Override request cannot be consumed twice | **DB:** `uq_sama_phd_viva_one_schedule_per_override UNIQUE (override_request_id) WHERE override_request_id IS NOT NULL` + **Service:** `status == 'APPROVED'` |
| **5** | Rejected or withdrawn request cannot be consumed | **Service (`FOR UPDATE`):** Requires `override.status == 'APPROVED'` (`409`/`422` on `REJECTED`, `WITHDRAWN`, `PENDING_DEAN_APPROVAL`) |
| **6** | Already-consumed request cannot be reused | **Service:** Immediately flips `APPROVED -> CONSUMED` (`consumed_at = now()`) + **DB:** unique index rejects reuse |
| **7** | Approval MUST precede scheduling | **Workflow + Service + RBAC:** `DEAN` (`POST /viva-date-override-requests/{id}/decision`) must set `APPROVED` before `MANAGER` executes `POST/PATCH /viva-schedule` |
| **8** | Concurrent scheduling attempts cannot double-consume | **DB + Service:** `SELECT ... FOR UPDATE` on `sama_phd_candidates` & `override_requests` + `uq_sama_phd_viva_one_schedule_per_override` & `uq_sama_phd_viva_one_current` |
| **9** | Reschedule cannot reuse an `INITIAL_SCHEDULE` override | **Service:** `PATCH /viva-schedule` strictly checks `override.request_context == 'RESCHEDULE'` AND `status == 'APPROVED'` |
| **10** | Initial schedule cannot use a `RESCHEDULE` override | **Service:** `POST /viva-schedule` strictly checks `override.request_context == 'INITIAL_SCHEDULE'` |
| **11** | If override `APPROVED`, but scheduling fails, state stays recoverable | **Atomic Transaction + Audit:** Failed `POST/PATCH /viva-schedule` rolls back so `override.status` stays `APPROVED` and `consumed_at` stays `NULL`; prior `PHD_VIVA_DATE_OVERRIDE_APPROVED` audit log remains intact |
| **12** | `CLOSED` stage & schedule revision history remain consistent | Initial `POST /viva-schedule` sets `CLOSED` + `reschedule_sequence=1`; `PATCH /viva-schedule` (`PBD-03`=B) appends `reschedule_sequence+1` (prior `is_current=False` + prior override preserved on `seq=1`), keeping `workflow_stage == 'CLOSED'` |

*(Also preserved from R3: **`P1-D` Option B** general `OTHER` uploads via `POST /candidates/{candidate_id}/documents` strictly blocked `409` after `CLOSED` or `CANCELLED`; zero effect on 3/3 counts or `viva_schedule`.)*
