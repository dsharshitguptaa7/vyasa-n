# P1 — VYASAᴺ SAMIKSHA Ph.D. Process Management: Workflow State Machine

**Document:** `P1_PhD_Workflow_State_Machine.md`  
**Phase:** P1 — Complete Technical & Functional Design (Design-Only)  
**Target Module:** VYASAᴺ SAMIKSHA (`sama_veda/phd`)  
**Date:** 2026-12-03 (IST)

---

## 1. Master State Machine Overview

The system models one authoritative **Candidate Workflow Stage (`workflow_stage`)** backed by fine-grained sub-states for Step 1 (`step1_status`), Step 2 (`step2_status`), Individual Expert Evaluations (`report_status`), and Directives (`sama_phd_directives.status`). Separating candidate lifecycle stage from per-slot report tracking and orthogonal Dean–Assistant Dean directives guarantees Step 2's three independent experts and ongoing directives remain crystal clear.

### Master Candidate State Diagram

```mermaid
stateDiagram-v2
    [*] --> QC_DRAFT : Manager creates candidate

    QC_DRAFT --> SUBMITTED_TO_DEAN : Manager submits Step 1 dossier
    QC_DRAFT --> CANCELLED : Manager cancels (reason required)

    SUBMITTED_TO_DEAN --> DEAN_APPROVED : Dean approves Step 1
    SUBMITTED_TO_DEAN --> RETURNED_BY_DEAN : Dean returns for correction
    SUBMITTED_TO_DEAN --> REJECTED_BY_DEAN : Dean rejects Step 1

    RETURNED_BY_DEAN --> SUBMITTED_TO_DEAN : Manager revises and resubmits
    RETURNED_BY_DEAN --> CANCELLED : Manager cancels (reason required)

    REJECTED_BY_DEAN --> SUBMITTED_TO_DEAN : Manager initiates fresh Step 1 cycle (optional policy)
    REJECTED_BY_DEAN --> CANCELLED : Manager closes rejected case

    DEAN_APPROVED --> VC_EOFFICE_PENDING : Manager or Dean marks Sent to VC
    VC_EOFFICE_PENDING --> VC_APPROVED : Manager or Dean records VC Approved + Proof
    VC_EOFFICE_PENDING --> RETURNED_BY_DEAN : VC returns e-Office file
    VC_EOFFICE_PENDING --> REJECTED_BY_VC : VC rejects e-Office file

    VC_APPROVED --> THESIS_DISPATCHED : Manager records Thesis Sent Date + Doc + 3 Experts
    VC_APPROVED --> CANCELLED : Dean-approved cancellation (reason required)

    THESIS_DISPATCHED --> REPORTS_PENDING : Automatic on 3/3 active experts assigned
    REPORTS_PENDING --> READY_FOR_VIVA : 3rd active expert report marked RECEIVED
    READY_FOR_VIVA --> CLOSED : Manager schedules VIVA (1 of 3 experts + VIVA date)

    CLOSED --> [*]
    CANCELLED --> [*]
```

---

## 2. Primary Candidate `workflow_stage` Specifications

| State | Entry Condition | Responsible Role | Permitted Actions | Validation Rules | Required Documents | Next Possible States | Audit / History Events |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`QC_DRAFT`** | Manager creates candidate | `MANAGER` | Edit metadata, upload QC docs, record/update Committee Review, submit to Dean, cancel | Unique `registration_number`; active `subject_id` resolving to active Assistant Dean (`User.is_active=True`); committee review saved for current cycle | `QUALITY_CHECK_DOSSIER`, `COMMITTEE_REVIEW_MINUTES` (or `committee_review.supporting_document_id`) | `SUBMITTED_TO_DEAN`, `CANCELLED` | `CANDIDATE_CREATED`, `CANDIDATE_UPDATED`, `COMMITTEE_REVIEW_SAVED`, `CASE_CANCELLED` |
| **`SUBMITTED_TO_DEAN`** | Manager submits complete Step 1 dossier | `DEAN` | Dean reviews & chooses `Approve`, `Return for Correction`, or `Reject` | Candidate metadata & committee fields locked for Manager edits while pending Dean; remarks mandatory (`>= 5` chars) for all Dean decisions | Same Step 1 docs (read-only view); optional `DEAN_SUPPORTING` | `DEAN_APPROVED`, `RETURNED_BY_DEAN`, `REJECTED_BY_DEAN` | `STEP1_SUBMITTED_TO_DEAN`, `STEP1_DEAN_APPROVED`, `STEP1_DEAN_RETURNED`, `STEP1_DEAN_REJECTED` |
| **`RETURNED_BY_DEAN`** | Dean returns case with remarks | `MANAGER` | Edit metadata (except `case_code`), upload revised QC docs, create new `committee_review` cycle, resubmit to Dean, or cancel | Resubmission increments `round_number` & checks Step 1 completeness again; prior round preserved unchanged | Revised QC / committee doc if updated | `SUBMITTED_TO_DEAN`, `CANCELLED` | `COMMITTEE_REVIEW_SAVED`, `STEP1_RESUBMITTED_TO_DEAN`, `CASE_CANCELLED` |
| **`REJECTED_BY_DEAN`** | Dean rejects Step 1 with remarks | `MANAGER` | Cancel rejected record (or initiate formal new Step 1 review cycle if permitted by university policy—see Pending Policy) | Rejection reason persisted on `sama_phd_step1_approvals` | None new unless new cycle | `CANCELLED` *(or `SUBMITTED_TO_DEAN` if re-submission policy enabled)* | `STEP1_DEAN_REJECTED`, `CASE_CANCELLED` |
| **`DEAN_APPROVED`** | Dean approves Step 1 (`decision='APPROVED'`) | `MANAGER` or `DEAN` | Record VC e-Office initiation (`eoffice_file_number`, `sent_to_vc_date`) or directly record VC decision | `sama_phd_step1_approvals` has latest `APPROVED` round; cannot initiate Step 2 yet | Optional forwarding memo | `VC_EOFFICE_PENDING`, `VC_APPROVED`, `CANCELLED` *(Dean-approved)* | `STEP1_VC_SENT` |
| **`VC_EOFFICE_PENDING`** | e-Office submission recorded (`SENT_TO_VC`) | `MANAGER` or `DEAN` *(VC read/optional write)* | Update VC e-Office status (`VC_APPROVED`, `VC_RETURNED`, `VC_REJECTED`), upload proof doc | `VC_APPROVED` strictly requires `eoffice_file_number`, `vc_decision_date >= sent_to_vc_date`, and uploaded `VC_EOFFICE_PROOF` document | `VC_EOFFICE_PROOF` (mandatory for `VC_APPROVED`) | `VC_APPROVED`, `RETURNED_BY_DEAN` *(on VC return)*, `REJECTED_BY_VC`, `CANCELLED` | `STEP1_VC_APPROVED`, `STEP1_VC_RETURNED`, `STEP1_VC_REJECTED` |
| **`REJECTED_BY_VC`** | VC rejects in e-Office | `MANAGER` | View terminal rejection or cancel dossier | Remarks required | Proof upload optional/recommended | `CANCELLED` | `STEP1_VC_REJECTED`, `CASE_CANCELLED` |
| **`VC_APPROVED`** | VC approval proof recorded | `MANAGER` | Record Step 2 Thesis Dispatch (`thesis_sent_date`, dispatch ref, doc) AND assign 3 manual experts (Slots 1, 2, 3) | Step 1 must have `step1_status == 'VC_APPROVED'` & `VC_EOFFICE_PROOF` present; `thesis_sent_date` valid; 3 distinct active experts entered | `THESIS_DISPATCH_PROOF` (mandatory) | `THESIS_DISPATCHED` -> `REPORTS_PENDING` | `STEP2_THESIS_DISPATCHED`, `EXPERTS_ASSIGNED` |
| **`THESIS_DISPATCHED`** | Dispatch + 3 experts saved | System / `MANAGER` | Immediately transitions atomically to `REPORTS_PENDING` once all 3 slots have active assignments (`PENDING` evaluations) | 3 active experts present (`count == 3`) | `THESIS_DISPATCH_PROOF` | `REPORTS_PENDING` | `STEP2_EVALUATION_STARTED` |
| **`REPORTS_PENDING`** | Active Step 2 tracking (`1..3` current reports still `PENDING`) | `MANAGER` *(and Reminder Job)* | Record individual expert report (`RECEIVED` + doc), update/upload new version of a report, replace an active expert in Slot 1/2/3; `AD` responds to directives | Replacement requires reason + date; marks old assignment `is_current=False` & old eval `SUPERSEDED_BY_REPLACEMENT`; 3/3 `RECEIVED` automatically promotes stage to `READY_FOR_VIVA` | `EXPERT_REPORT` per received slot; optional `EXPERT_DISPATCH_PROOF` on replacement | `READY_FOR_VIVA`, `CANCELLED` *(Dean-approved exception)* | `EXPERT_REPLACED`, `EXPERT_REPORT_RECORDED`, `DAY16_REMINDER_SENT` |
| **`READY_FOR_VIVA`** | All 3 active expert slots (`1, 2, 3`) have `report_status == 'RECEIVED'` | `MANAGER` *(or `DEAN` if co-authorized)* | Select 1 of the 3 current experts as VIVA Expert + set `viva_date` & venue/remarks -> closes case; *(if a current expert must be replaced before VIVA, slot reverts to `PENDING` -> stage returns to `REPORTS_PENDING`)* | DB check + `FOR UPDATE`: exact 3 active experts with `report_status == 'RECEIVED'` & non-null `report_document_id`; `selected_expert_assignment_id` MUST have `candidate_id == candidate.id` and `is_current == True` | Optional `VIVA_SUPPORTING` | `CLOSED`, `REPORTS_PENDING` *(only if an active expert is replaced before VIVA closure)* | `READY_FOR_VIVA`, `VIVA_SCHEDULED`, `CASE_CLOSED` |
| **`CLOSED`** | VIVA scheduled successfully | `READ-ONLY` *(except Directive closure)* | View complete immutable dossier, download vault documents, close any remaining open Dean directives | All operational mutations (`Step 1`, `Step 2`, expert replacement, VIVA change, new overdue reminders) are **permanently blocked** (pending review if post-closure VIVA date amendment is required) | All historical vault files retained | *(Terminal)* | `CASE_CLOSED` |
| **`CANCELLED`** | Authorized pre-closure cancellation | `READ-ONLY` | View historical cancelled record and reason | `cancellation_reason` mandatory; stops all reminders immediately | Optional cancellation order | *(Terminal)* | `CASE_CANCELLED` |

---

## 3. Sub-State Machines

### 3A. Independent Expert Evaluation Sub-State (Per Slot `1`, `2`, `3`)
```mermaid
stateDiagram-v2
    [*] --> PENDING : Expert assigned to slot (initial or replacement)
    PENDING --> RECEIVED : Manager uploads report + received_date + recommendation
    PENDING --> SUPERSEDED_BY_REPLACEMENT : Manager replaces expert before report received
    RECEIVED --> RECEIVED : Manager uploads corrected report version (v2+)
    RECEIVED --> SUPERSEDED_BY_REPLACEMENT : Rare exception replacement (audited) -> candidate reverts to REPORTS_PENDING
    SUPERSEDED_BY_REPLACEMENT --> [*]
```

### 3B. Dean ↔ Assistant Dean Directive Sub-State
```mermaid
stateDiagram-v2
    [*] --> OPEN : Dean issues formal directive on candidate
    OPEN --> RESPONDED : Scoped Assistant Dean submits response (+ optional doc)
    RESPONDED --> UNDER_REVIEW : Dean adds follow-up remark requesting clarification
    UNDER_REVIEW --> RESPONDED : Scoped Assistant Dean submits follow-up response
    OPEN --> CLOSED : Dean closes directive directly with remarks
    RESPONDED --> CLOSED : Dean reviews and closes directive with remarks
    UNDER_REVIEW --> CLOSED : Dean closes directive with remarks
    CLOSED --> [*]
```

---

## 4. Invalid Transitions & Enforcement Guards

Every invalid transition MUST return **`HTTP 409 Conflict`** (state-transition guard) or **`HTTP 422 Unprocessable Entity`** (missing mandatory prerequisites/documents) using PostgreSQL `SELECT ... FOR UPDATE` row locking and optimistic `version` checks:

| Attempted Invalid Action | Current State / Condition | Guard & HTTP Response |
| :--- | :--- | :--- |
| Submit Step 1 to Dean | Missing `committee_review` or required QC document | `422`: `"Pre-PhD committee review and QC document are required before submission."` |
| Submit Step 1 while already `SUBMITTED_TO_DEAN` | Partial unique index `WHERE decision = 'PENDING'` | `409`: `"Case is already awaiting Dean review."` |
| Manager edits candidate metadata / deletes QC docs | `workflow_stage == 'SUBMITTED_TO_DEAN'` or `'CLOSED'` | `409`: `"Dossier is locked while under Dean review or after closure."` |
| Dean approves/returns/rejects non-submitted case | `workflow_stage != 'SUBMITTED_TO_DEAN'` | `409`: `"Only cases in SUBMITTED_TO_DEAN stage can be reviewed by Dean."` |
| Record VC e-Office `VC_APPROVED` without proof file | `proof_document_id is None` | `422`: `"VC e-Office approval proof document is mandatory."` |
| Initiate Step 2 (`Thesis Sent Date`) before VC approval | `step1_status != 'VC_APPROVED'` | `409`: `"Step 2 cannot start until Dean and VC (e-Office) approvals are recorded."` |
| Start Step 2 with fewer or more than 3 experts | `len(experts) != 3` or duplicate slots | `422`: `"Exactly three experts (Slots 1, 2, 3) are required to initiate Step 2."` |
| Assign replacement expert without reason | `replacement_reason.strip() == ""` | `422`: `"Replacement reason is mandatory."` |
| Upload expert report on a replaced (`is_current=False`) expert | `assignment.is_current == False` | `409`: `"Cannot record report on a historical replaced expert assignment."` |
| Schedule VIVA with only 1 or 2 reports received | `received_count < 3` | `409`: `"VIVA scheduling blocked: only X of 3 current expert reports are received."` |
| Select a replaced/other-candidate expert for VIVA | `expert.is_current == False` or `expert.candidate_id != candidate.id` | `422` / `409`: `"VIVA expert must be one of the candidate's three current active experts."` |
| Modify closed case or re-open `CLOSED` / `CANCELLED` | `workflow_stage IN ('CLOSED', 'CANCELLED')` | `409`: `"Case is closed/cancelled and immutable."` |
| Assistant Dean replies to a `CLOSED` directive | `directive.status == 'CLOSED'` | `409`: `"Directive is closed; formal responses are locked."` |
