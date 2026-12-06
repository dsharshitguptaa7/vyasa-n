# P2 — Database Foundation & Backend Core Implementation Report
## VYASAⁿ SAMIKSHA — Ph.D. Process Management Subsystem

**Date:** 2026-12-03  
**Phase:** P2 — Database Foundation & Backend Core  
**Status:** Core Foundation Implemented & DB-Free Verified (Live PostgreSQL Execution Blocked on Isolated `TEST_DATABASE_URL` Credentials; Production/Staging Untouched)

---

## 1. Executive Summary

This report documents the implementation of **P2 — Database Foundation & Backend Core** for the internal **Ph.D. Process Management** subsystem inside VYASAⁿ **SAMIKSHA**, strictly grounded in the `P1R3-FC1` architecture and preserving all 14 `PENDING SIGN-OFF` institutional policy decisions without silently preselecting unapproved behaviors.

Key outcomes delivered:
- **Normalized Schema (`15` Core `sama_phd_*` Tables):** Implemented SQLAlchemy 2.x ORM models under `backend/app/modules/sama_veda/phd/models/` and wired them cleanly into `backend/app/models/__init__.py` so Alembic manages all tables through `Base.metadata`.
- **Policy Boundary Preserved:** The `2` policy-conditional tables (`sama_phd_subject_correction_requests` gated on `P1-C`, and `sama_phd_viva_date_override_requests` gated on `PBD-08` Option C) are intentionally deferred to future additive migrations once institutional sign-off is granted.
- **Declarative Registry Collision Resolved:** Renamed the SAMIKSHA Ph.D. vault ORM class from `PhdDocument` to `PhdCandidateDocument` (still mapped to physical table `sama_phd_documents`) to avoid colliding with the pre-existing `app.modules.phd_rag.models.PhdDocument` (`phd_admission_documents`) in `Base`'s shared declarative class registry.
- **Incremental Alembic Migration:** Created `backend/alembic/versions/8b29c54e1040_sama_veda_phd_foundation.py` (`down_revision = "8b29c54e1039"`), closing the circular candidate-dispatch document FK safely via post-table `op.create_foreign_key(...)` in `upgrade()` and tearing it down prior to table drops in `downgrade()`.
- **Backend Core & SAMIKSHA Integration:** Built `exceptions.py`, `dependencies.py` (strict RBAC + cluster-scoped isolation + `super_admin` exclusion), `services/routing_adapter.py` (wrapping `DynamicRoutingEngine.resolve_subject_route`), `services/candidate_service.py` (Research Centres, Supervisors, Candidate Dossiers, 13-stage `G1`–`G6` editability matrix, optimistic locking), `services/document_service.py` (`storage_service` private vault + single-current versioning + compensating rollback), `schemas/`, and `router.py`, mounted under `/api/modules/sama-veda/phd/*` via `backend/app/modules/sama_veda/router.py` and handled cleanly by `backend/app/main.py`.
- **Verification Scope:** `11 passed` new Ph.D. DB-free model, PostgreSQL DDL compilation, Alembic script/contract, FastAPI `TestClient`, RBAC, routing, optimistic locking, vault, and rollback tests, plus `129 passed` across the 5 core VYASA DB-free regression suites (`0` failures, `0` skipped) and `12 passed, 1 pre-existing failure` in `test_dynamic_dean_authority_assignment.py`. Live PostgreSQL `alembic upgrade` / `downgrade` against an isolated database was **NOT RUN / BLOCKED** because neither `vyasa_test_db` nor local PostgreSQL test credentials (`TEST_DATABASE_URL`) are provisioned in this environment, and `safety_guard.py` / project policy strictly prohibit destructive tests on `NEON_DEV` or `DIGITALOCEAN_PROD`.

---

## 2. Files Created & Modified

### Created Backend Module Files (`backend/app/modules/sama_veda/phd/`)
| File | Purpose |
| :--- | :--- |
| `backend/app/modules/sama_veda/phd/__init__.py` | Subsystem package initialization |
| `backend/app/modules/sama_veda/phd/models/__init__.py` | Exports all 19 enums & 15 Ph.D. ORM models |
| `backend/app/modules/sama_veda/phd/models/enums.py` | 19 canonical string enums synchronized with PostgreSQL `CHECK` constraints |
| `backend/app/modules/sama_veda/phd/models/registry.py` | `PhdResearchCentre` (`sama_phd_research_centres`), `PhdSupervisor` (`sama_phd_supervisors`) |
| `backend/app/modules/sama_veda/phd/models/candidate.py` | `PhdCandidate` (`sama_phd_candidates`), `PhdCandidateStageHistory` (`sama_phd_candidate_stage_history`), `PhdCandidateDocument` (`sama_phd_documents`) |
| `backend/app/modules/sama_veda/phd/models/step1.py` | `PhdCommitteeReview` (`sama_phd_committee_reviews`), `PhdStep1Approval` (`sama_phd_step1_approvals`), `PhdVcEofficeRecord` (`sama_phd_vc_eoffice_records`) |
| `backend/app/modules/sama_veda/phd/models/evaluation.py` | `PhdExpertAssignment` (`sama_phd_expert_assignments`), `PhdExpertEvaluation` (`sama_phd_expert_evaluations`), `PhdReminderEvent` (`sama_phd_reminder_events`), `PhdReminderAttempt` (`sama_phd_reminder_attempts`), `PhdVivaSchedule` (`sama_phd_viva_schedules`) |
| `backend/app/modules/sama_veda/phd/models/directive.py` | `PhdDirective` (`sama_phd_directives`), `PhdDirectiveMessage` (`sama_phd_directive_messages`) |
| `backend/app/modules/sama_veda/phd/exceptions.py` | `PhdDomainError` exception hierarchy (`400`/`403`/`404`/`409`/`413`/`415`/`422`) |
| `backend/app/modules/sama_veda/phd/dependencies.py` | `PhdActorContext`, `get_phd_actor`, role guards, live cluster-scope enforcement (`assert_candidate_scope`), request audit metadata helper |
| `backend/app/modules/sama_veda/phd/schemas/__init__.py` | Exports all Pydantic v2 request/response DTOs |
| `backend/app/modules/sama_veda/phd/schemas/common.py` | `PhdPaginatedResponse`, `PhdRoutingSubjectOut` |
| `backend/app/modules/sama_veda/phd/schemas/registry.py` | `PhdResearchCentreCreate/Update/Out`, `PhdSupervisorCreate/Update/Out` |
| `backend/app/modules/sama_veda/phd/schemas/candidate.py` | `PhdCandidateCreate/Update/SummaryOut/DetailOut`, `PhdStageHistoryOut` |
| `backend/app/modules/sama_veda/phd/schemas/document.py` | `PhdDocumentOut` (excludes internal `storage_key`) |
| `backend/app/modules/sama_veda/phd/services/__init__.py` | Services package marker |
| `backend/app/modules/sama_veda/phd/services/routing_adapter.py` | `PhdRoutingAdapter` wrapping `DynamicRoutingEngine.resolve_subject_route` + batched routing list + deterministic active `DEAN` resolver |
| `backend/app/modules/sama_veda/phd/services/candidate_service.py` | `PhdRegistryService` & `PhdCandidateService` (registries, onboarding, stage matrix `G1`–`G6`, optimistic locking, history & `CentralAuditService`) |
| `backend/app/modules/sama_veda/phd/services/document_service.py` | `PhdDocumentService` (private vault uploads via `storage_service`, 20 MB cap, magic bytes, single-current versioning, compensating cleanup, audited downloads) |
| `backend/app/modules/sama_veda/phd/router.py` | 15 HTTP operations (10 URL patterns) under `/phd` |

### Created Alembic Migration & Automated Test Files
| File | Purpose |
| :--- | :--- |
| `backend/alembic/versions/8b29c54e1040_sama_veda_phd_foundation.py` | Incremental idempotent migration (`8b29c54e1039` -> `8b29c54e1040`) creating all 15 `sama_phd_*` tables, partial unique indexes, composite FKs, and circular FK teardown |
| `backend/tests/test_sama_phd_models_and_migration_db_free.py` | 7 tests verifying table counts, deferred policy tables, `phd_rag` coexistence, PostgreSQL DDL compilation, constraints/FKs, single Alembic head, and `upgrade()`/`downgrade()` contract order |
| `backend/tests/test_sama_phd_core_api_and_rbac_db_free.py` | 4 end-to-end FastAPI `TestClient` suites verifying RBAC/persona isolation, NIVARAN routing & registry uniqueness, candidate onboarding/cluster scoping/optimistic locking/stage guards, and private vault versioning/magic bytes/downloads/rollback |

### Modified Existing Files (Minimal & Scoped)
| File | Exact Change |
| :--- | :--- |
| `backend/app/models/__init__.py` | Imports and `__all__` exports of the Ph.D. ORM models and enums so Alembic `Base.metadata` discovers `sama_phd_*` |
| `backend/app/modules/sama_veda/router.py` | Imports and mounts `phd_router` via `router.include_router(phd_router)` under `/api/modules/sama-veda/phd` |
| `backend/app/main.py` | Registers `phd_domain_exception_handler` for `PhdDomainError` returning standardized CORS-aware `ApiResponse` JSON envelopes |
| `backend/tests/test_sama_veda_models_db_free.py` | Adjusted `test_sama_veda_table_count()` filter (`t.startswith("sama_") and not t.startswith("sama_phd_")`) so SAMA CMS's 15-table assertion remains scoped to CMS tables |

---

## 3. Existing Infrastructure Reused vs. New P2 Components

| Institutional Capability | Existing VYASA Component Reused | New P2 Ph.D. Adapter / Component |
| :--- | :--- | :--- |
| Authentication & JWT Session Verification | `app.api.dependencies.get_current_user` (`token_version`, `is_active`, `is_deleted`, issuer validation) | `phd/dependencies.py` (`get_phd_actor`) |
| Institutional Role & Authority Records | `NivaranAuthority`, `NivaranRole` (`MANAGER`, `ASSISTANT_DEAN`, `DEAN`), `User` role `vice_chancellor` | `PhdActorContext` + `assert_candidate_scope` (explicitly excludes `super_admin`, applicants, `ASSOCIATE_DEAN`, `GUEST_MEMBER`) |
| Subject -> Cluster -> Assistant Dean Mapping | `nivaran_subjects`, `nivaran_subject_clusters`, `DynamicRoutingEngine.resolve_subject_route()` | `PhdRoutingAdapter` (read-only wrapper adding `is_deleted` / `is_active` user check & diagnostic issue codes) |
| Private Binary Vault & File Security | `app.core.storage.storage_service`, `sanitize_filename`, `verify_magic_bytes` | `PhdDocumentService` (`private/sama_phd/{candidate_id}`, 20 MB cap, PDF/PNG/JPEG/DOCX allowlist, compensating delete) |
| Centralized Institutional Audit Logging | `app.services.audit_service.CentralAuditService.log()` | Lazily invoked `_log_phd_audit` / `_log_doc_audit` (avoids circular `app.services` <-> `app.models` import cycle) |
| API Response & Validation Envelopes | `app.schemas.response.ApiResponse`, `ApiErrorDetail`, `app.main._get_cors_headers` | `PhdDomainError` + `phd_domain_exception_handler` |
| Timezone Anchors | `app.core.timezone.now_ist()` | Server-generated `PHD-{YYYY}-{HEX8}` `case_code` |
| Research Centres & Supervisors | *None reused* (`sama_research_authors` kept strictly decoupled for CMS publications) | `PhdResearchCentre`, `PhdSupervisor` + `PhdRegistryService` |

---

## 4. Database Schema, Normalization & Policy Deferrals

All 15 tables follow strict PostgreSQL normalization, `RESTRICT` delete discipline on governance entities, `DateTime(timezone=True)` timestamps, and explicit SQL `CHECK` constraints matching Python string enums:

1. `sama_phd_research_centres`: Normalized directory with functional unique indexes on `(lower(trim(name)), centre_type)` and partial unique `lower(trim(centre_code))`.
2. `sama_phd_supervisors`: Normalized supervisor directory with optional FK to `nivaran_subjects` / `sama_phd_research_centres` and partial unique functional index on `lower(trim(employee_or_faculty_code))`.
3. `sama_phd_candidates`: Internal-only dossier root (`vyasa_user_id` & `applicant_profile_id` nullable and unpopulated in P2; no login account provisioned), `case_code` UNIQUE, `lower(trim(registration_number))` UNIQUE (`uq_sama_phd_cand_reg_no_norm`), controlled snapshots (`subject_name_snapshot`, `subject_cluster_id_snapshot`, centre & supervisor snapshots), integer `version` (`>= 1`) for optimistic locking, and circular FK `fk_sama_phd_cand_dispatch_doc` (`use_alter=True`).
4. `sama_phd_candidate_stage_history`: Append-only event log with `ck_sama_phd_hist_stage_diff` enforcing `from_stage IS DISTINCT FROM to_stage` for `STAGE_TRANSITION`.
5. `sama_phd_documents`: Private vault metadata with composite unique `(candidate_id, id)` (`uq_sama_phd_doc_cand_id`), version chain check (`ck_sama_phd_doc_ver_chain`), self-referential composite FK (`fk_sama_phd_doc_replaces`), and partial unique index `uq_sama_phd_doc_one_current_per_group` guaranteeing at most one `is_current=True` document per `(candidate_id, document_group_key)`.
6–8. Step 1 Tables (`sama_phd_committee_reviews`, `sama_phd_step1_approvals`, `sama_phd_vc_eoffice_records`): Cross-candidate composite FKs, single-pending Step 1 partial unique index (`uq_sama_phd_step1_one_pending`), immutable vs write-once VC e-Office checks (`ck_sama_phd_vce_outcome_consistency`, `ck_sama_phd_vce_approved_proof`), and single-current VC round index (`uq_sama_phd_vce_one_current`).
9–13. Step 2 & VIVA Tables (`sama_phd_expert_assignments`, `sama_phd_expert_evaluations`, `sama_phd_reminder_events`, `sama_phd_reminder_attempts`, `sama_phd_viva_schedules`): 3-slot assignment uniqueness with replacement chain (`uq_sama_phd_exp_one_current_per_slot`), 1:1 evaluation tracking with optional nullable late-report archival columns (pending `P1-D`), `>15` day reminder obligation uniqueness (`uq_sama_phd_rem_evt_eval_date`), append-only delivery attempts, and VIVA 3-report + reschedule chain constraints.
14–15. Directive Tables (`sama_phd_directives`, `sama_phd_directive_messages`): Candidate-scoped Dean <-> Assistant Dean directives with cross-candidate composite FKs and ordered immutable message sequences.

### Policy Decisions Respecting `PENDING SIGN-OFF`
- **`P1-C` (`PENDING SIGN-OFF`):** `sama_phd_subject_correction_requests` is **not** created in P2; `PhdCandidateUpdate` rejects `subject_id` reassignment outside `QC_DRAFT` (`409 PHD_STAGE_GUARD_VIOLATION` with `details.policy_gate = "P1-C"`).
- **`PBD-08` (`PENDING SIGN-OFF`):** `sama_phd_viva_date_override_requests` is **not** created in P2; no Option C override columns/constraints are added to `sama_phd_viva_schedules`.
- **`P1-E` (`PENDING SIGN-OFF`):** Candidate onboarding currently requires active NIVARAN routing (`PhdRoutingAdapter.require_routable_subject`); routing preview (`GET /routing/subjects`) separately exposes granular diagnostic codes (`UNASSIGNED_CLUSTER`, `INACTIVE_AUTHORITY`, `INACTIVE_USER`, `CLUSTER_INACTIVE`, `SUBJECT_INACTIVE`) so switching between Option A and Option B after sign-off requires only a single isolated service rule update.
- **Step 1 / Step 2 / Reminder / Directive / VIVA Execution Workflows:** Deferred to post-sign-off implementation phases (`PBD-01`..`PBD-07`, `P1-A`, `P1-B`, `P1-D`, `P1-F`).

---

## 5. Implemented API Endpoints (`/api/modules/sama-veda/phd/*`)

All JSON endpoints return VYASA's standard `ApiResponse` envelope; binary download streams with `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff`.

| Method | Path | Authorized Roles | Responsibility |
| :--- | :--- | :--- | :--- |
| `GET` | `/routing/subjects` | Manager, Asst Dean (cluster-filtered), Dean, VC | Lists canonical NIVARAN subjects with live cluster, Assistant Dean & routability diagnostics |
| `GET` | `/routing/subjects/{subject_id}` | Manager, Asst Dean (cluster-scoped), Dean, VC | Resolves single-subject live NIVARAN routing chain |
| `GET` | `/research-centres` | Manager, Asst Dean, Dean, VC | Paginated, searchable Research Centre directory |
| `POST` | `/research-centres` | Manager only | Register normalized Research Centre (`409` on duplicate name+type or code) |
| `PATCH` | `/research-centres/{centre_id}` | Manager only | Update Research Centre metadata / active flag |
| `GET` | `/supervisors` | Manager, Asst Dean, Dean, VC | Paginated Supervisor directory with subject/centre/search filters |
| `POST` | `/supervisors` | Manager only | Register Supervisor (`409` on duplicate employee/faculty code) |
| `PATCH` | `/supervisors/{supervisor_id}` | Manager only | Update Supervisor metadata / active flag |
| `GET` | `/candidates` | Manager, Asst Dean (cluster-filtered), Dean, VC | Paginated candidate listing filtered by live cluster scope & workflow facets |
| `POST` | `/candidates` | Manager only | Register internal Ph.D. candidate in `QC_DRAFT` (validates unique normalized `registration_number` & live NIVARAN routing; logs stage history + audit) |
| `GET` | `/candidates/{candidate_id}` | Manager, Asst Dean (cluster-scoped), Dean, VC | Detailed dossier with `stage_history`, `documents`, and `live_routing` |
| `PATCH` | `/candidates/{candidate_id}` | Manager only | Optimistically locked (`expected_version`) metadata update enforcing the 13-stage `G1`–`G6` matrix |
| `GET` | `/candidates/{candidate_id}/documents` | Manager, Asst Dean (cluster-scoped), Dean, VC | Lists document metadata & version lineage (never exposes internal `storage_key`) |
| `POST` | `/candidates/{candidate_id}/documents` | Manager, Asst Dean (cluster-scoped) | Uploads private vault file (20 MB max, PDF/JPEG/PNG/DOCX + magic bytes), bumps version atomically, compensating physical delete on DB failure |
| `GET` | `/candidates/{candidate_id}/documents/{document_id}/download` | Manager, Asst Dean (cluster-scoped), Dean, VC | Streams binary attachment cleanly & writes `DOCUMENT_DOWNLOADED` `AuditLog` entry |

---

## 6. Test & Verification Matrix

| Check / Suite | Command Executed | Outcome | Scope & Notes |
| :--- | :--- | :--- | :--- |
| New Ph.D. Model, DDL & Migration Contract Tests | `python -m pytest tests/test_sama_phd_models_and_migration_db_free.py tests/test_sama_phd_core_api_and_rbac_db_free.py -v` | **PASSED (11 / 11)** | 7 schema/DDL/Alembic tests + 4 full FastAPI `TestClient` suites (in-memory `_FakePhdDb`, real JWTs, `LocalStorageProvider`, `tmp_path`) |
| Existing VYASA Regression Suite (SAMA Models, SAMA Permissions, Isolation Guards, VC Directives, ANUDAAN) | `python -m pytest tests/test_sama_veda_models_db_free.py tests/test_sama_permissions_db_free.py tests/test_isolation_guards.py tests/test_vc_directives_and_comms_db_free.py tests/test_anudaan_models_db_free.py -q` | **PASSED (129 / 129)** | Confirms zero regressions across SAMA CMS, RBAC, DB isolation safety guards, VC directives, and ANUDAAN |
| Dynamic Dean Authority & Routing Regression Tests | `python -m pytest tests/test_dynamic_dean_authority_assignment.py -q` | **12 PASSED, 1 FAILED (pre-existing)** | Pre-existing `test_13_password_change_required_authentication_barrier` fails on `detail='User account has been deleted.'` (MagicMock/unflushed `is_deleted` in untouched test file `test_dynamic_dean_authority_assignment.py` line 391); all 12 routing/authority tests pass |
| Alembic Head Topology | `python -m alembic heads` | **PASSED (`8b29c54e1040 (head)`)** | Single linear head on top of `8b29c54e1039` |
| Live PostgreSQL `alembic upgrade` / `downgrade` & DB-backed Pytest (`test_models.py`) | `python -m pytest tests/test_models.py -q` | **BLOCKED / NOT RUN against live PostgreSQL (4 fixture setup errors)** | Local `postgresql-x64-18` lacks local test credentials (`TEST_DATABASE_URL` unset), and `safety_guard.py` strictly blocks running tests or destructive migrations against shared `NEON_DEV` (`DATABASE_URL`). |

---

## 7. Known Gaps & Recommended Next Steps (Once Policy Sign-Off Completes)

1. **Provision Isolated Local Test PostgreSQL (`vyasa_test_db`):** Configure `TEST_DATABASE_URL` in local developer environments and run `alembic upgrade head` -> `alembic downgrade 8b29c54e1039` -> `alembic upgrade head` against the empty isolated PostgreSQL instance to exercise live trigger/constraint/index creation outside SQLAlchemy mock sessions.
2. **Collect Sign-Off on the 14 Pending Decisions:** Particularly `P1-E` (strict block vs `QC_DRAFT` warning on missing Assistant Dean routing), `P1-C` (`sama_phd_subject_correction_requests`), `PBD-01`–`PBD-07` (Step 1/Step 2/Reminder baselines), and `PBD-08` (`sama_phd_viva_date_override_requests`).
3. **Implement P3 Workflow & Scheduling Layer:** Add additive migrations for approved policy-conditional tables, Step 1 Committee/Dean/VC e-Office services, Step 2 Dispatch/Expert 3-slot/Evaluation/15-day reminder engine, Directives messaging, VIVA scheduling, and SAMIKSHA Admin UI views.
