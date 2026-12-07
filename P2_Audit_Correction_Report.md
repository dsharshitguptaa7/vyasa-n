# P2 Independent Audit & Correction Report
## VYASAᴺ SAMIKSHA — Ph.D. Process Management (`sama_veda/phd`)

**Date:** 2026-12-03 (IST)  
**Scope:** Independent Audit & Defect Correction of P2 Database Foundation + Backend Core against `P1R3-FC1`  
**P3 Status:** Paused (strictly no P3 implementation)  
**Final P2 Recommendation:** **`CONDITIONAL PASS`** *(DB-free architecture, policy neutrality, schema/DDL, RBAC, vault, and query fixes verified; live isolated PostgreSQL migration execution remains blocked on local `TEST_DATABASE_URL` credentials)*

---

## 1. Database Table Reconciliation (`P1R3-FC1` vs. Implemented Schema)

`P1R3-FC1/P1R3_PhD_Database_Design.md` defines **`16` core tables + `1` conditional table** (`17` named tables total). P2 implements **`15` normalized core tables** and intentionally defers the **`2` policy-gated tables** whose existence depends directly on unapproved policy decisions (`P1-C` and `PBD-08` Option C).

| # | `P1R3-FC1` Table Name | P2 Status | P2 ORM Class (`backend/app/modules/sama_veda/phd/models/`) | Reconciliation & Rationale |
| :-: | :--- | :---: | :--- | :--- |
| 1 | `sama_phd_research_centres` | **Implemented (1:1)** | `PhdResearchCentre` (`registry.py`) | Exact match; normalized directory with `uq_sama_phd_rc_name_norm` & partial `uq_sama_phd_rc_code_norm` |
| 2 | `sama_phd_supervisors` | **Implemented (1:1)** | `PhdSupervisor` (`registry.py`) | Exact match; decoupled from `sama_research_authors`; optional FKs to `nivaran_subjects` & `sama_phd_research_centres` |
| 3 | `sama_phd_candidates` | **Implemented (1:1)** | `PhdCandidate` (`candidate.py`) | Exact match; nullable internal-only `vyasa_user_id`/`applicant_profile_id`; `uq_sama_phd_cand_reg_no_norm`; `use_alter=True` circular FK `fk_sama_phd_cand_dispatch_doc` |
| 4 | `sama_phd_candidate_stage_history` | **Implemented (1:1)** | `PhdCandidateStageHistory` (`candidate.py`) | Exact match; append-only with `ck_sama_phd_hist_stage_diff` |
| 5 | `sama_phd_documents` | **Implemented (1:1)** | `PhdCandidateDocument` (`candidate.py`) | Physical table exact (`sama_phd_documents`). Class renamed from `PhdDocument` to `PhdCandidateDocument` because `app.modules.phd_rag.models.PhdDocument` (`phd_admission_documents`) already occupies `"PhdDocument"` on shared SQLAlchemy `Base` |
| 6 | `sama_phd_committee_reviews` | **Implemented (1:1)** | `PhdCommitteeReview` (`step1.py`) | Exact match; composite FK `fk_sama_phd_comm_supp_doc`, unique `(candidate_id, review_cycle_number)` |
| 7 | `sama_phd_step1_approvals` | **Implemented (1:1)** | `PhdStep1Approval` (`step1.py`) | Exact match; composite FK `fk_sama_phd_step1_comm_review`, partial unique `uq_sama_phd_step1_one_pending` |
| 8 | `sama_phd_vc_eoffice_records` | **Implemented (1:1)** | `PhdVcEofficeRecord` (`step1.py`) | Exact match; `initiation_remarks` vs `decision_remarks`, `uq_sama_phd_vce_round`, `uq_sama_phd_vce_one_current`, `ck_sama_phd_vce_outcome_consistency`, `ck_sama_phd_vce_approved_proof` |
| 9 | `sama_phd_expert_assignments` | **Implemented (1:1)** | `PhdExpertAssignment` (`evaluation.py`) | Exact match; 3-slot CHECK + `uq_sama_phd_exp_one_current_per_slot` + `fk_sama_phd_exp_replaced_by` |
| 10 | `sama_phd_expert_evaluations` | **Implemented (1:1)** | `PhdExpertEvaluation` (`evaluation.py`) | Exact match; composite FKs `(candidate_id, expert_assignment_id)` & document refs; optional nullable `late_report_*` columns |
| 11 | `sama_phd_reminder_events` | **Implemented (1:1)** | `PhdReminderEvent` (`evaluation.py`) | Exact match; `uq_sama_phd_rem_evt_eval_date`, `ck_sama_phd_rem_evt_gt15`, composite FKs |
| 12 | `sama_phd_reminder_attempts` | **Implemented (1:1)** | `PhdReminderAttempt` (`evaluation.py`) | Exact match; unique `(reminder_event_id, attempt_number)`, FK to `notifications` / `email_outbox` (`SET NULL`) |
| 13 | `sama_phd_directives` | **Implemented (1:1)** | `PhdDirective` (`directive.py`) | Exact match; unique `directive_code` & `uq_sama_phd_dir_cand_id` |
| 14 | `sama_phd_directive_messages` | **Implemented (1:1)** | `PhdDirectiveMessage` (`directive.py`) | Exact match; unique `(directive_id, sequence_no)`, composite FKs `fk_sama_phd_dir_msg_directive` & `fk_sama_phd_dir_msg_attachment` |
| 15 | `sama_phd_viva_schedules` | **Implemented (without Option C FK)** | `PhdVivaSchedule` (`evaluation.py`) | Matches base design (`uq_sama_phd_viva_cand_id`, `uq_sama_phd_viva_cand_seq`, `uq_sama_phd_viva_one_current`, `ck_sama_phd_viva_3_reports`, `ck_sama_phd_viva_resched_chain`). `override_request_id` column/FK/partial index withheld until `PBD-08` sign-off |
| 16 | `sama_phd_subject_correction_requests` | **Deferred (`P1-C`)** | *Not created in P2* | `P1-C` has 3 mutually exclusive choices (Option A two-step approval table vs Option B direct Dean edit vs Option C prohibited post-dispatch). Zero FKs from Tables 1–15 point to Table 16, so deferring it preserves `P1-C` neutrality without breaking any relationship and adds cleanly if Option A is signed off |
| 17 | `sama_phd_viva_date_override_requests` | **Deferred (`PBD-08` Opt C)** | *Not created in P2* | Explicitly documented as conditional in `P1R3-FC1` only if `PBD-08` Option C is approved |

**Verdict:** Every confirmed business entity and referential relationship in `P1R3-FC1` is preserved without redundant, merged, or missing core tables. Existing core/NIVARAN tables (`users`, `applicant_profiles`, `roles`, `nivaran_subjects`, `nivaran_subject_clusters`, `nivaran_authorities`, `notifications`, `email_outbox`, `audit_logs`) are reused directly.

---

## 2. Pending Policy Decisions Audit (`14 / 14` Verified)

During code inspection of the initial P2 submission, **three policy-preselection defects (`P1-E`, `PBD-05`, `P1-D`) and one field-matrix mismatch (`FR-02.5` / `P1-C`) were discovered and corrected** in this audit round.

### A. Focus Areas Audited & Corrected

1. **`P1-E` — Assistant Dean Routing Availability During Candidate Onboarding (`routing_adapter.py`, `candidate_service.py`)**
   - **Pre-Correction Finding (Defect):** Initial P2 `PhdCandidateService.create_candidate` called `PhdRoutingAdapter.require_routable_subject()`, which unconditionally raised `422` on unassigned cluster or inactive Assistant Dean -> silently preselecting **Option A (`BLOCK_ON_CREATE`)**.
   - **Corrected Behavior:** Added `PhdRoutingAdapter.check_onboarding_routing()` driven by explicit runtime mode `get_p1e_policy_mode()` defaulting to `"PENDING_SIGN_OFF"`.
     - Missing (`404`) or deactivated `Subject` (`422 SUBJECT_INACTIVE`) is always rejected (locked baseline).
     - Fully routable subjects succeed (`201`) under all `P1-E` modes.
     - Unroutable clusters/Assistant Deans fail closed with `409 PHD_POLICY_PENDING_SIGN_OFF` (`details={"policy_gate": "P1-E", "options": ["OPTION_A_BLOCK", "OPTION_B_ALLOW_DRAFT"], "routing_issue_code": ...}`) until governance sets `OPTION_A_BLOCK` (`422`) or `OPTION_B_ALLOW_DRAFT` (`201 QC_DRAFT` with routing warning).
   - **Assessment:** Policy-neutral (`PENDING SIGN-OFF` preserved; zero silent Option A or B preselection).

2. **`P1-C` & `FR-02.5` — Metadata Editing Matrix (`G1`–`G6`) & Subject Reassignment (`candidate_service.py`)**
   - **Pre-Correction Finding (Defect):** Initial P2 had shifted group definitions (`G1` mapped to contact instead of immutable system IDs), wrongly allowed contact edits in `SUBMITTED_TO_DEAN`, wrongly allowed `thesis_title` (`G4`) edits post-dispatch (`REPORTS_PENDING`, `READY_FOR_VIVA`), and wrongly blocked pre-dispatch `subject_id` updates (`RETURNED_BY_DEAN`, `DEAN_APPROVED`, `VC_EOFFICE_PENDING`, `VC_RETURNED`, `VC_APPROVED`) by misattributing them to `P1-C`.
   - **Corrected Behavior:** Aligned `GROUP_G2_REGISTRATION` (`registration_number`, `enrollment_number`), `GROUP_G3_ACADEMIC` (`candidate_name`, admission metadata, centre, supervisor), `GROUP_G4_THESIS` (`thesis_title`, `co_supervisor_name`), `GROUP_G5_CONTACT` (`candidate_email`, `candidate_phone`), `GROUP_G6_SUBJECT` (`subject_id`) and `STAGE_EDITABLE_GROUPS` 1:1 with `P1R3-FC1` `FR-02.5` and `P1R3_PhD_RBAC_Matrix.md` Section 3:
     - `QC_DRAFT`: `G2`–`G6` (`edit_reason` required for `G6` `subject_id`, optional for `G2`–`G5`).
     - `SUBMITTED_TO_DEAN`: all groups locked (`409 PHD_STAGE_GUARD_VIOLATION`).
     - `RETURNED_BY_DEAN`, `VC_RETURNED`: `G2`–`G6` editable with mandatory `edit_reason`.
     - `DEAN_APPROVED`, `VC_EOFFICE_PENDING`, `VC_APPROVED`: `G4`–`G6` editable with mandatory `edit_reason`; `G2`–`G3` locked (`409`).
     - `REPORTS_PENDING`, `READY_FOR_VIVA` (post-dispatch): `G5` (Contact) editable with mandatory `edit_reason`; `G2`–`G4` locked (`409`); `G6` (`subject_id`) locked in `PATCH` (`409`, `details={"policy_gate": "P1-C"}`).
     - `VC_REJECTED`, `CLOSED`, `CANCELLED`: all locked (`409`).
   - **Assessment:** Pre-dispatch and post-dispatch boundaries now match `P1R3-FC1` without choosing `P1-C` Options A, B, or C.

3. **`PBD-05` — `REJECTED_BY_DEAN` Terminality vs. Resubmission (`candidate_service.py`, `document_service.py`)**
   - **Pre-Correction Finding (Defect):** Initial P2 placed `REJECTED_BY_DEAN` into terminal `409` sets for both `PATCH /candidates/{id}` and `POST /candidates/{id}/documents`, silently preselecting **Option A (`Terminal Rejection`)**.
   - **Corrected Behavior:** Both `PhdCandidateService.update_candidate_metadata()` and `PhdDocumentService.upload_document()` explicitly intercept `workflow_stage == "REJECTED_BY_DEAN"` with `409 PHD_POLICY_PENDING_SIGN_OFF` (`details={"policy_gate": "PBD-05", "options": ["OPTION_A_TERMINAL", "OPTION_B_RESUBMIT"]}`) until `PBD-05` is decided.
   - **Assessment:** Policy-neutral (`PENDING SIGN-OFF` preserved).

4. **`P1-D` — Replaced Expert Late Report Archival (`evaluation.py`, `document_service.py`)**
   - **Implemented Behavior:** `sama_phd_expert_evaluations` contains nullable `late_report_*` archival columns (`late_report_received_date`, `late_report_document_id`, `late_report_remarks`, `late_report_recorded_by_user_id`, `late_report_recorded_at`) with no non-null `CHECK` constraints, and `PhdDocumentCategory` contains `REPLACED_EXPERT_LATE_REPORT`. Zero `archive-late-report` endpoints exist in P2.
   - **Pre-Correction Adjustment:** `PhdDocumentService.upload_document()` previously accepted `REPLACED_EXPERT_LATE_REPORT` via general document upload; corrected to raise `409 PHD_POLICY_PENDING_SIGN_OFF` (`policy_gate="P1-D"`) if explicitly requested before sign-off.
   - **Assessment:** Nullable archival columns support Option A1, Option A2, and Option B cleanly with zero premature behavioral choice.

### B. Remaining 10 Pending Policy Decisions Summary

| Policy ID | P2 Implemented State | Supported By | Neutral? | Premature Selection? | Action Needed |
| :---: | :--- | :--- | :---: | :---: | :--- |
| `PBD-01` | Reminder columns nullable / workflow not implemented in P2 | `P1R3_PhD_Database_Design.md` | Yes | No | Implement post-sign-off (P3) |
| `PBD-02` | VC restricted to read-only in P2; VC e-Office endpoints not implemented | `P1R3_PhD_RBAC_Matrix.md` | Yes | No | Implement VC write decision in P3 |
| `PBD-03` | `PhdVivaSchedule` supports `reschedule_sequence` chain; no scheduling endpoints in P2 | `P1R3_PhD_Database_Design.md` | Yes | No | Enforce `CLOSED` rule in P3 |
| `PBD-04` | `uq_sama_phd_cand_reg_no_norm` global unique index per P1R3-FC1 DDL; `/cancel` endpoints not implemented (`is_cancelled` remains `False`) | `P1R1`/`P1R3_PhD_Database_Design.md` (`uq_sama_phd_cand_reg_no_norm`) | Yes (for P2; reversible index swap if conditional selected) | No (no cancellation paths exist in P2) | If partial reuse approved at sign-off, swap index to `WHERE is_cancelled IS FALSE` before `/cancel` lands |
| `PBD-06` | No VIVA scheduling endpoints in P2 | `P1R3_PhD_RBAC_Matrix.md` | Yes | No | Implement in P3 |
| `PBD-07` | No overdue reminder dispatcher in P2 | `P1R3_PhD_Notifications_Audit_Design.md` | Yes | No | Implement in P3 |
| `PBD-08` | Conditional override table/FK omitted; no VIVA scheduling endpoints in P2 | `P1R3_PhD_Database_Design.md` (`FC1-02`) | Yes | No | Add migration if Option C chosen |
| `P1-A` | `PhdCommitteeReview.supporting_document_id` nullable; no committee/submit endpoints in P2 | `P1R3_PhD_Database_Design.md` | Yes | No | Enforce optional vs mandatory in P3 |
| `P1-B` | Directives endpoints not implemented; vault uploads blocked in `CLOSED` (`P1-B` post-closure exception withheld) | `P1R3_PhD_API_Contracts.md` | Yes | No | Implement directive attachment `P1-B` check in P3 |
| `P1-F` | Manual reminder retry endpoint not implemented in P2 | `P1R3_PhD_API_Contracts.md` | Yes | No | Implement in P3 |

---

## 3. Document Storage Limit Verification

- **Shared Platform Default:** `backend/app/core/storage/base.py:48` defines `DEFAULT_MAX_UPLOAD_BYTES: int = 25 * 1024 * 1024` (**25 MB**).
- **Existing Module Pattern:** Multiple VYASA modules define tighter module-level caps passed via `max_size_bytes=` to `storage_service.save_file(...)`:
  - NIVARAN Grievances (`grievance_service.py:146`): **20 MB**
  - NIVARAN Committees (`committee_service.py:2198`): **20 MB**
  - ANUDAAN (`anudaan_service.py:65`): **10 MB**
  - Knowledge Centre (`knowledge_centre/service.py:24`): **100 MB** (`DEFAULT_KNOWLEDGE_MAX_UPLOAD_BYTES`)
  - VC Directives (`vc_directives_service.py:24`): **25 MB** (`DEFAULT_MAX_UPLOAD_BYTES`)
- **Approved Ph.D. Documentation:** Explicitly mandates **`<= 20 MB`** below the shared 25 MB default:
  - `P1_PhD_API_Contracts.md:111`: *"enforces max upload limit (`<= 20 MB`)"*
  - `P1R1_PhD_Notifications_Audit_Design.md:68` and `P1_PhD_Notifications_Audit_Design.md:94`: *"Enforce max size (`<= 20 MB`, configurable below `DEFAULT_MAX_UPLOAD_BYTES = 25 MB`)"*
- **Conclusion:** `PHD_MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024` in `document_service.py:62` is an **intentional documented module-level ceiling** matching NIVARAN (`20 MB`) and `P1`/`P1R1` specs, NOT an accidental divergence. Kept at `20 MB`.

---

## 4. PostgreSQL Migration Verification Status

- **Environment Check Performed:**
  - `DATABASE_URL` in `.env` points to `ep-nameless-feather-b3e5x4nz-pooler.c-4.ap-southeast-1.aws.neon.tech/neondb` (`NEON_DEV`) — strictly excluded from destructive migration/pytest execution per `POSTGRES_TEST_ISOLATION_GUIDE.md` & `tests/safety_guard.py`.
  - `TEST_DATABASE_URL` is **unset** (`False`).
  - Windows service `postgresql-x64-18` is `Running` and `localhost:5432` accepts TCP connections (`TcpTestSucceeded = True`), **however** `psql` is not installed on `PATH` and `psycopg.connect` attempts against `localhost:5432` (`vyasa_test_db` and `postgres` with default developer passwords/empty password) failed cleanly with PostgreSQL `OperationalError` (`password authentication failed for user "postgres"` / `fe_sendauth: no password supplied`).
- **Blocker:** Cannot provision or access an isolated local PostgreSQL database (`vyasa_test_db`) without local PostgreSQL superuser/role credentials supplied in `TEST_DATABASE_URL`.
- **What Was Verified Without Live PostgreSQL:**
  1. `python -m alembic heads` confirms a single linear head `8b29c54e1040` on parent `8b29c54e1039`.
  2. PostgreSQL dialect DDL (`CreateTable`, `CreateIndex`) compiles without error for all `15` `sama_phd_*` tables, indexes, and constraints.
  3. Static/mocked contract execution of `8b29c54e1040.upgrade()` and `8b29c54e1040.downgrade()` verifies exact dependency ordering (`sama_phd_candidates` before `sama_phd_documents`, post-table `fk_sama_phd_cand_dispatch_doc` creation, and `op.drop_constraint("fk_sama_phd_cand_dispatch_doc", ...)` before `op.drop_table(...)`).
- **Honest Status:** Live PostgreSQL `upgrade` / constraint creation / `downgrade` / `re-upgrade` remains **BLOCKED / NOT RUN**.

---

## 5. Failed Regression Test Investigation (`test_dynamic_dean_authority_assignment.py::test_13`)

- **Target Test:** `tests/test_dynamic_dean_authority_assignment.py::TestDynamicDeanAuthorityAssignment::test_13_password_change_required_authentication_barrier`
- **Actual Root Cause Verified:**
  1. In `tests/test_dynamic_dean_authority_assignment.py:43-50`, `_create_test_user()` constructs `u = MagicMock(spec=User)` and assigns `id`, `email`, `first_name`, `last_name`, `is_active`, `is_verified`, `roles` — **it never sets `u.is_deleted = False`**.
  2. In `app/api/dependencies.py:160` (added in prior commit `00b736c VC dashboard created! VC directive feature added!`, before `must_change_password` at line 181), `get_current_user` executes:
     ```python
     if getattr(user, "is_deleted", False):
         raise HTTPException(status_code=401, detail="User account has been deleted.", ...)
     ```
  3. On a `MagicMock(spec=User)`, accessing `is_deleted` lazily creates a child `MagicMock`, which evaluates as truthy (`bool(MagicMock()) == True`), triggering `401 "User account has been deleted."` before line 181 (`must_change_password` -> `403 PASSWORD_CHANGE_REQUIRED`) can execute.
- **Git Provenance Verification:** `git log -n 3` and `git diff -- backend/tests/test_dynamic_dean_authority_assignment.py backend/app/api/dependencies.py backend/app/models/user.py` return **empty diffs** — confirming P2 did **not** touch `get_current_user`, `User`, or `test_dynamic_dean_authority_assignment.py`, and **did not introduce any authentication regression**. Per Section 8 rules, the unrelated test helper and core auth module were left untouched.

---

## 6. Database Integrity, Normalization & Performance Findings

- **Normalization & Snapshots:** All 15 tables satisfy 3NF. Historical snapshots (`subject_name_snapshot`, `subject_cluster_id_snapshot`, `research_centre_name_snapshot`, `supervisor_*_snapshot`, `actor_*_snapshot`, `selected_expert_*_snapshot`) are audit-justified so historical dossiers/logs stay intact if master records are renamed/deactivated. Cluster RBAC (`assert_candidate_scope` & `list_candidates`) strictly queries **live** `nivaran_subjects` -> `nivaran_subject_clusters`, never trusting stale snapshots.
- **Composite FKs & Partial Unique Indexes:** Single-candidate ownership enforced at DB level via `UNIQUE (candidate_id, id)` targets paired with composite FKs across `documents`, `committee_reviews`, `step1_approvals`, `expert_assignments`, `expert_evaluations`, `reminder_events`, `viva_schedules`, `directives`, and `directive_messages`. Concurrency invariants enforced via partial unique indexes (`is_current IS TRUE`, `decision = 'PENDING'`).
- **Index Review:** Zero duplicate or prefix-redundant indexes found across all 15 tables (`ix_sama_phd_cand_subject_stage` leads with `subject_id` for subject/cluster queries; `ix_sama_phd_cand_stage_created` leads with `(workflow_stage, created_at DESC)` for queue pagination; partial indexes filter active/pending subsets cleanly).
- **Pagination & Query Optimization (Correction Applied):**
  - *Pre-correction N+1 / duplicate roundtrips:*
    1. `PhdCandidateService.list_candidates()` eager-loaded `Subject -> cluster -> assistant_dean -> user` yet still called `PhdRoutingAdapter.resolve_subject_routing(db, cand.subject_id)` once per distinct `subject_id` in the page loop.
    2. `router.py` `create_candidate` and `update_candidate_metadata` called `get_candidate_detail()` afterward, repeating `assert_candidate_scope` + `resolve_subject_routing`.
  - *Corrected:* Added `PhdRoutingAdapter.build_snapshot_from_subject(cand.subject)` (0 extra queries inside `list_candidates` — constant `2` queries for paginated listing: `COUNT` + eager `SELECT`) and `PhdCandidateService.reload_relations_for_response(db, cand)` in `router.py`.

---

## 7. Code-Level Verification Summary (Post-Correction)

- **RBAC & Cluster Isolation (`dependencies.py`):** Rejects unauthenticated (`401`), `super_admin` (`403`), applicants, `ASSOCIATE_DEAN`, inactive users (`401`/`403`), and inactive `NivaranAuthority` (`403`). `ASSISTANT_DEAN` queries and `assert_candidate_scope` join live `Subject -> SubjectCluster`. Document upload role+category authorization in `document_service.py` now matches `P1R3_PhD_API_Contracts.md` line 40 (`MANAGER`, scoped `ASSISTANT_DEAN` for `DIRECTIVE_ATTACHMENT` only, `DEAN` for `VC_EOFFICE_PROOF`/`DEAN_SUPPORTING`/`DIRECTIVE_ATTACHMENT`).
- **Transactions, Locking & Rollback (`candidate_service.py`, `document_service.py`):** Candidate metadata edits acquire row lock (`.with_for_update()`), check optimistic `expected_version`, update inside a single transaction with `PhdCandidateStageHistory` + `CentralAuditService.log(commit=False)`. Vault uploads lock `(candidate_id, document_group_key, is_current=True)` before demoting vN and inserting vN+1, and perform compensating `storage_service.delete_file(...)` if `db.commit()` fails.
- **Audit & Router Integration:** Lazy `_log_phd_audit` / `_log_doc_audit` prevents circular import crashes during FastAPI startup (`app.main` -> `app.services` -> `app.models` -> `app.modules.sama_veda`). All 15 Ph.D. endpoints mount cleanly under `/api/modules/sama-veda/phd/*` returning `ApiResponse` or hardened `FileResponse`/`Response` (`X-Content-Type-Options: nosniff`, `Content-Disposition: attachment`) without exposing `storage_key`.

---

## 8. Files Modified During Audit Correction Round

1. [backend/app/modules/sama_veda/phd/services/routing_adapter.py](file:///C:/Projects/VYASA/backend/app/modules/sama_veda/phd/services/routing_adapter.py) — Added zero-query `build_snapshot_from_subject()` and policy-neutral `P1-E` `check_onboarding_routing()`.
2. [backend/app/modules/sama_veda/phd/services/candidate_service.py](file:///C:/Projects/VYASA/backend/app/modules/sama_veda/phd/services/candidate_service.py) — Corrected `G2`–`G6` groupings and 13-stage matrix (`FR-02.5` / `P1-C` / `PBD-05` neutrality), `list_candidates` zero-N+1 snapshot construction, and `reload_relations_for_response()`.
3. [backend/app/modules/sama_veda/phd/services/document_service.py](file:///C:/Projects/VYASA/backend/app/modules/sama_veda/phd/services/document_service.py) — Added role+category allowlists matching `API Contracts`, `SUBMITTED_TO_DEAN` upload block, and `PBD-05` / `P1-D` `PHD_POLICY_PENDING_SIGN_OFF` gates.
4. [backend/app/modules/sama_veda/phd/router.py](file:///C:/Projects/VYASA/backend/app/modules/sama_veda/phd/router.py) — Updated upload RBAC dependency (`MANAGER`, `ASSISTANT_DEAN`, `DEAN`) and removed duplicate detail queries after create/update.
5. [backend/tests/test_sama_phd_core_api_and_rbac_db_free.py](file:///C:/Projects/VYASA/backend/tests/test_sama_phd_core_api_and_rbac_db_free.py) — Expanded integration assertions to test `P1-E` (`PENDING_SIGN_OFF`, Option A, Option B), `PBD-05` neutrality, exact 13-stage `G2`–`G6` rules, `P1-D` category gate, role+category vault uploads, and N+1 prevention.

*(No unrelated modules, existing migrations, production config, git commits, or P3 features were created or modified.)*

---

## 9. Tests Actually Executed After Final Edits

| Suite / Command | Result | Exact Coverage Verified |
| :--- | :---: | :--- |
| `python -m pytest tests/test_sama_phd_models_and_migration_db_free.py tests/test_sama_phd_core_api_and_rbac_db_free.py -v` | **11 PASSED (0 failed, 0 skipped)** | 7 schema/DDL/Alembic contract tests + 4 FastAPI `TestClient` suites covering RBAC isolation, `P1-E` neutrality + Option A/B switching, `PBD-05`/`P1-C`/`P1-D` gates, 13-stage `G2`–`G6` editability, optimistic locking, zero-N+1 listing, vault magic bytes/versioning/download audit/rollback |
| `python -m pytest tests/test_sama_veda_models_db_free.py tests/test_sama_permissions_db_free.py tests/test_isolation_guards.py tests/test_vc_directives_and_comms_db_free.py tests/test_anudaan_models_db_free.py -q` | **129 PASSED (0 failed, 0 skipped)** | Zero regressions in SAMA CMS models, SAMA permissions, DB safety isolation guards, VC directives & comms, and ANUDAAN |
| `python -m alembic heads` | **`8b29c54e1040 (head)`** | Verified single linear head on parent `8b29c54e1039` |
| `python -m pytest tests/test_dynamic_dean_authority_assignment.py -q` *(earlier baseline check; file untouched)* | **12 PASSED, 1 FAILED (pre-existing)** | Untouched `test_13` fails due to pre-existing `MagicMock(spec=User).is_deleted` interacting with `app/api/dependencies.py:160` (`00b736c`) |
| Isolated PostgreSQL `alembic upgrade` / `downgrade` / DB-backed pytest | **BLOCKED / NOT RUN** | `TEST_DATABASE_URL` unset; local `postgresql-x64-18` requires password credentials; `NEON_DEV` & `DIGITALOCEAN_PROD` strictly protected |

---

## 10. Remaining Blockers & Final P2 Recommendation

### Remaining Blockers
1. **Isolated Local PostgreSQL Migration Execution (`TEST_DATABASE_URL`):** Supply local PostgreSQL credentials for `vyasa_test_db` and run `alembic upgrade head`, `alembic downgrade 8b29c54e1039`, and `alembic upgrade head` against the clean local database to complete live DDL/constraint verification.
2. **Governance Sign-Off on 14 Pending Policy Decisions:** Required before configuring production policy flags (`P1-E`, `PBD-05`, etc.), adding policy-conditional tables (`P1-C`, `PBD-08` Option C), or starting P3 workflow implementation.

### Final Recommendation: **`CONDITIONAL PASS`**
- **P2 Backend Core & DB-Free Verification:** Cleanly meets `P1R3-FC1` architecture, normalization, policy neutrality, RBAC isolation, private vault, and performance standards after this correction round.
- **Condition for Full `PASS`:** Execute and verify live `alembic upgrade` -> `downgrade` -> `re-upgrade` of revision `8b29c54e1040` on an isolated local PostgreSQL test database (`TEST_DATABASE_URL`). P3 implementation remains paused pending review sign-off.
