# P1R3 — VYASAⁿ SAMIKSHA Ph.D. Process Management: Risks, Edge Cases & Open Policy Register

**Document:** `P1R3_PhD_Risks_Open_Decisions.md`  
**Revision:** `R3` (Ensures every unresolved policy item across all 14 decisions stays strictly `PENDING SIGN-OFF` with full option analysis: `PBD-08` Option C workflow, `P1-E` Option B Step 1 sub-options, `P1-D` Option B, `P1-C` request withdrawal, `BLOCKED_UNROUTABLE` same-day recovery, dynamic outbox attempts, and production blockers separated clearly)  
**Phase:** Design-Only Specification (Zero Implementation)  
**Date:** 2026-12-03 (IST)

---

## 1. Open Policy Register (`14` Decisions — All Strictly `PENDING SIGN-OFF`)

> **Strict Governance Rule:** Every item below is **`PENDING SIGN-OFF`**. Recommendations are labeled *Recommendation Only* and are non-binding until approved by university governance.

| ID | Decision Topic | Options Summary | Status |
| :--- | :--- | :--- | :---: |
| **`PBD-01`** | **Replacement expert reminder baseline** *(Initial 3 experts locked to `thesis_sent_date`)* | Option A: `candidate.thesis_sent_date` \| Option B: Replacement `expert_assignment.dispatch_date` *(Non-binding Rec: Option B)* | **`PENDING SIGN-OFF`** |
| **`PBD-02`** | **VC e-Office write permissions** | Option A: `MANAGER` & `DEAN` write, `VC` read-only \| Option B: `MANAGER`, `DEAN`, and `VC` write *(Non-binding Rec: Option A)* | **`PENDING SIGN-OFF`** |
| **`PBD-03`** | **VIVA rescheduling after closure (`CLOSED`)** | Option A: Strictly prohibited \| Option B: Audited date reschedule via `PATCH /viva-schedule` keeping `CLOSED` *(Non-binding Rec: Option B; obeys same `PBD-08` rule)* | **`PENDING SIGN-OFF`** |
| **`PBD-04`** | **Candidate cancellation post-Dean & `registration_number` reuse** | Authority: `MANAGER` anytime vs `DEAN` required post-`DEAN_APPROVED`; Uniqueness: Global vs conditional `WHERE is_cancelled = FALSE` *(Non-binding Rec: Dean concurrence + global reserve)* | **`PENDING SIGN-OFF`** |
| **`PBD-05`** | **`REJECTED_BY_DEAN` terminality & metadata editing** | Option A: Strictly terminal (`409` on `PATCH`/uploads/committee/submit) \| Option B: Allows Manager revision & new Step 1 round *(Non-binding Rec: Option A)* | **`PENDING SIGN-OFF`** |
| **`PBD-06`** | **VIVA scheduling authority** | Option A: `MANAGER` only \| Option B: `MANAGER` or `DEAN` *(Non-binding Rec: Option A)* | **`PENDING SIGN-OFF`** |
| **`PBD-07`** | **Mandatory overdue email vs `NotificationPreference.email_enabled`** | Option A: Bypass `email_enabled = False` for `phd.step2_expert_overdue` \| Option B: Respect preference + surface `DISPATCHED_IN_APP_EMAIL_SKIPPED_PREF` *(Non-binding Rec: Option A)* | **`PENDING SIGN-OFF`** |
| **`PBD-08`** | **Past VIVA date policy (`R3-03`)** | **Option A:** Prohibit `< today_ist()` \| **Option B:** Allow `>= max_report_dates` with mandatory `backdate_reason` \| **Option C:** Manager requests override -> Dean approves/rejects before VIVA scheduling consumes it *(same rule on `PBD-03` reschedule; Non-binding Rec: Option B or C depending on audit strictness)* | **`PENDING SIGN-OFF`** |
| **`P1-A`** | **Committee minutes mandatory separate upload** | Option A: Separate `COMMITTEE_REVIEW_MINUTES` mandatory \| Option B: Optional separate upload alongside `QUALITY_CHECK_DOSSIER` *(Non-binding Rec: Option A)* | **`PENDING SIGN-OFF`** |
| **`P1-B`** | **Already-open directives after candidate `CLOSED`** | Option A: Continue responses/attachments/closure on *already-open* directives (new directives blocked) \| Option B: Freeze directives at closure / require directive closure first *(Non-binding Rec: Option A)* | **`PENDING SIGN-OFF`** |
| **`P1-C`** | **Post-dispatch subject correction & pending request withdrawal (`R3-06`)** | **Approval Model:** Option A (`MANAGER` Request + `DEAN` Approve/Reject via `sama_phd_subject_correction_requests`) \| Option B (`DEAN`-only direct) \| Option C (Prohibited post-dispatch). **Cancellation (`R3-06`):** If Option A, may `MANAGER` withdraw and/or `DEAN` cancel a `PENDING_DEAN_APPROVAL` request with mandatory reason (`CANCELLED`)? *(Non-binding Rec: Option A + Manager withdrawal before decision)* | **`PENDING SIGN-OFF`** |
| **`P1-D`** | **Replaced expert late report archival (`R3-05`)** | **Option A1:** Structured `archive-late-report` (`REPLACED_EXPERT_LATE_REPORT` + `late_report_*`) allowed pre- & post-`CLOSED` \| **Option A2:** Structured archival pre-`CLOSED` only \| **Option B:** `MANAGER` uploads general vault `OTHER` pre-`CLOSED` only (no expert link, no notification, `PHD_DOCUMENT_UPLOADED` only, forbidden post-`CLOSED`) *(Non-binding Rec: Option A1)* | **`PENDING SIGN-OFF`** |
| **`P1-E`** | **Inactive or unassigned Assistant Dean handling (`R3-04`)** | **Option A:** Block `POST /candidates` (`422`) \| **Option B:** Allow `QC_DRAFT` with warning + block Step 2 & Directives, with explicit Step 1 sub-choice: **B1** (Allow Step 1 Submit/Dean/VC with warning) vs **B2** (Block Step 1 Submit until active AD exists) *(No option preselected!)* | **`PENDING SIGN-OFF`** |
| **`P1-F`** | **Manual retry for permanently `FAILED` reminder emails (`R3-10`)** | Option A: `MANAGER`/`DEAN` manual `EMAIL`-only retry (`POST /reminders/events/{id}/retry-email`, no duplicate `IN_APP`) \| Option B: Wait for next day's scheduled reminder *(Non-binding Rec: Option A)* | **`PENDING SIGN-OFF`** |

---

## 2. Production Infrastructure Blockers (Separate Gate From Design)

1. **`DIGITALOCEAN_PROD` Verification (`BLOCKED` in P0):** Production DB `alembic current` (`8b29c54e1039` expected), live `EmailOutboxWorker` daemon (`run_email_worker.py` — `NEON_DEV` showed `45 PENDING / 0 SENT`), `STORAGE_PROVIDER=spaces` (`ACL="private"`), `BREVO_API_KEY`, and active `User` accounts for all 10 Subject Cluster Assistant Deans remain unverified without production access.
2. **Pre-Implementation Gate:** Coding MUST NOT start until (a) all 14 `PENDING SIGN-OFF` policy items above receive explicit approval, and (b) DevOps confirms production worker/Spaces/authority readiness prior to staging/prod deployment.
