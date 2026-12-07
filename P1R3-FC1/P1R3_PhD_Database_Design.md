# P1R3-FC1 — VYASAᴺ SAMIKSHA Ph.D. Process Management: Relational Database Design

**Document:** `P1R3_PhD_Database_Design.md` *(Revised in Package `P1R3-FC1`)*  
**Phase:** Design-Only Specification (Zero Migrations/Tables Created)  
**Database Engine:** PostgreSQL (SQLAlchemy 2.x + Alembic; session timezone `Asia/Kolkata`)  
**Namespace:** `sama_phd_*` (`16` core tables + `1` conditional table for `PBD-08` Option C; zero collisions against `103` existing tables at head `8b29c54e1039`)  
**Date:** 2026-12-03 (IST)

> **Focused Correction Summary (`P1R3 → P1R3-FC1`):**
> - **FC1-02 (`FAIL-02`):** Removed the unnecessary reverse FK column `consumed_by_viva_schedule_id` from `sama_phd_viva_date_override_requests` (eliminating circular override FKs entirely!). Added partial unique index **`uq_sama_phd_viva_one_schedule_per_override ON sama_phd_viva_schedules (override_request_id) WHERE override_request_id IS NOT NULL`** plus authoritative forward lookup documentation.
> - **FC1-05:** Added the complete **Compact Foreign-Key & Integrity Verification Matrix** covering every conditional, circular, and candidate-linked composite FK, plus the explicit **PostgreSQL / Alembic DDL creation & drop order**.

---

## 1. Resolution of `PBD-08` Override Reverse Pointer (`FC1-02`)

### Design Evaluation: Remove Redundant `consumed_by_viva_schedule_id`
In `P1R3`, `sama_phd_viva_date_override_requests` had `consumed_by_viva_schedule_id -> sama_phd_viva_schedules.id` (a simple 1-column FK) while `sama_phd_viva_schedules` ALSO had `(candidate_id, override_request_id) -> sama_phd_viva_date_override_requests(candidate_id, id)`. Having mutual FKs between two tables creates an unnecessary circular DDL cycle and risked cross-candidate pointer mismatch without composite constraints.

**Resolution Applied in `P1R3-FC1`:**
1. **`consumed_by_viva_schedule_id` is REMOVED** from `sama_phd_viva_date_override_requests` (retaining `consumed_at TIMESTAMPTZ NULL` and `status = 'CONSUMED'`).
2. **One-Directional Authoritative Ownership on `sama_phd_viva_schedules`:**
   - `sama_phd_viva_date_override_requests` defines `uq_sama_phd_viva_ovr_cand_id UNIQUE (candidate_id, id)`.
   - `sama_phd_viva_schedules` defines `override_request_id UUID NULL`, enforced by:
     - **Composite FK:** `FOREIGN KEY (candidate_id, override_request_id) REFERENCES sama_phd_viva_date_override_requests (candidate_id, id) ON DELETE RESTRICT` (both columns `UUID`, identical order `(candidate_id, id)`; PostgreSQL `MATCH SIMPLE` skips check when `override_request_id IS NULL` and enforces same-candidate integrity strictly whenever `override_request_id IS NOT NULL`).
     - **Single-Consumption Partial Unique Index:** **`uq_sama_phd_viva_one_schedule_per_override ON sama_phd_viva_schedules (override_request_id) WHERE override_request_id IS NOT NULL`** — enforces at the PostgreSQL engine level that **at most ONE VIVA schedule row can EVER consume a given override request**!
3. **Authoritative Reverse Lookup Strategy:** Query the consuming schedule directly in O(1) via the partial unique index:
   ```sql
   SELECT id, candidate_id, reschedule_sequence, viva_date, scheduled_at
   FROM sama_phd_viva_schedules
   WHERE override_request_id = :override_request_id;
   ```
4. **Result:** Acyclic DDL creation order (`override_requests` created before `viva_schedules`), zero `use_alter=True` needed for overrides, and 100% DB-guaranteed same-candidate + single-consumption integrity!

---

## 2. Compact Verification Matrix: All Composite, Conditional & Circular FKs (`FC1-05`)

| Relationship | FK Columns (`referencing`) | Referenced Columns (`parent`) | Matching Unique / PK Target | Nullable Behavior (`PostgreSQL MATCH SIMPLE`) | Enforcement & Creation Ordering |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Candidate → Dispatch Doc *(Circular)* | `sama_phd_candidates(id, thesis_dispatch_document_id)` | `sama_phd_documents(candidate_id, id)` | `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` | `id` NOT NULL; doc FK nullable (`NULL` pre-Step 2); enforced iff doc FK non-null | **DB (`ON DELETE RESTRICT`)**; explicit post-table `op.create_foreign_key` after `sama_phd_documents` created! |
| Document → Candidate | `sama_phd_documents(candidate_id)` | `sama_phd_candidates(id)` | `PK (id)` on `sama_phd_candidates` | Both NOT NULL | **DB (`ON DELETE RESTRICT`)**; created with `sama_phd_documents` |
| Document → Prior Version | `sama_phd_documents(candidate_id, replaces_document_id)` | `sama_phd_documents(candidate_id, id)` | `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` | Nullable; `CHECK` binds `version_number=1 <=> NULL` | **DB (`ON DELETE RESTRICT`)**; self-FK |
| Committee Review → Doc | `sama_phd_committee_reviews(candidate_id, supporting_document_id)` | `sama_phd_documents(candidate_id, id)` | `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` | Nullable (`NULL` allowed if `P1-A`=B; checked iff non-null) | **DB (`ON DELETE RESTRICT`)** + **Service** (`P1-A`) |
| Step 1 Approval → Committee Review | `sama_phd_step1_approvals(candidate_id, committee_review_id)` | `sama_phd_committee_reviews(candidate_id, id)` | `uq_sama_phd_comm_cand_id UNIQUE (candidate_id, id)` | Both NOT NULL -> unconditionally enforced | **DB (`ON DELETE RESTRICT`)** |
| VC e-Office → Step 1 Approval | `sama_phd_vc_eoffice_records(candidate_id, step1_approval_id)` | `sama_phd_step1_approvals(candidate_id, id)` | `uq_sama_phd_step1_cand_id UNIQUE (candidate_id, id)` | Both NOT NULL -> unconditionally enforced | **DB (`ON DELETE RESTRICT`)** |
| VC e-Office → Proof Doc | `sama_phd_vc_eoffice_records(candidate_id, proof_document_id)` | `sama_phd_documents(candidate_id, id)` | `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` | Nullable when `VC_EOFFICE_PENDING`; `CHECK` mandates NOT NULL when `VC_APPROVED` | **DB (`ON DELETE RESTRICT` + `CHECK`)** |
| Expert → Dispatch Doc | `sama_phd_expert_assignments(candidate_id, dispatch_document_id)` | `sama_phd_documents(candidate_id, id)` | `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` | Nullable -> checked iff non-null | **DB (`ON DELETE RESTRICT`)** |
| Expert → Replacement Expert | `sama_phd_expert_assignments(candidate_id, replaced_by_assignment_id)` | `sama_phd_expert_assignments(candidate_id, id)` | `uq_sama_phd_exp_cand_id UNIQUE (candidate_id, id)` | Nullable; `CHECK` binds `is_current=TRUE => NULL` | **DB (`ON DELETE RESTRICT`)**; self-FK |
| Evaluation → Expert Assignment | `sama_phd_expert_evaluations(candidate_id, expert_assignment_id)` | `sama_phd_expert_assignments(candidate_id, id)` | `uq_sama_phd_exp_cand_id UNIQUE (candidate_id, id)` | Both NOT NULL + `UNIQUE(expert_assignment_id)` -> strict 1:1 | **DB (`ON DELETE RESTRICT`)** |
| Evaluation → Report Doc | `sama_phd_expert_evaluations(candidate_id, report_document_id)` | `sama_phd_documents(candidate_id, id)` | `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` | Nullable while `PENDING`; enforced iff non-null | **DB (`ON DELETE RESTRICT`)** + **Service** |
| Evaluation → Late Report Doc (`P1-D`) | `sama_phd_expert_evaluations(candidate_id, late_report_document_id)` | `sama_phd_documents(candidate_id, id)` | `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` | Nullable (`NULL` under `P1-D` Option B); enforced iff non-null | **DB (`ON DELETE RESTRICT`)** |
| Reminder Event → Expert & Eval | `sama_phd_reminder_events(candidate_id, expert_assignment_id)` & `(candidate_id, evaluation_id)` | `sama_phd_expert_assignments(candidate_id, id)` & `sama_phd_expert_evaluations(candidate_id, id)` | `uq_sama_phd_exp_cand_id` & `uq_sama_phd_eval_cand_id` | All NOT NULL -> unconditionally enforced | **DB (`ON DELETE RESTRICT`)** |
| Directive Msg → Directive & Doc | `sama_phd_directive_messages(candidate_id, directive_id)` & `(candidate_id, attachment_document_id)` | `sama_phd_directives(candidate_id, id)` & `sama_phd_documents(candidate_id, id)` | `uq_sama_phd_dir_cand_id` & `uq_sama_phd_doc_cand_id` | `directive_id` NOT NULL; `attachment_document_id` nullable (checked iff non-null) | **DB (`ON DELETE RESTRICT`)** |
| VIVA Schedule → Selected Expert | `sama_phd_viva_schedules(candidate_id, selected_expert_assignment_id)` | `sama_phd_expert_assignments(candidate_id, id)` | `uq_sama_phd_exp_cand_id UNIQUE (candidate_id, id)` | Both NOT NULL -> unconditionally enforced | **DB (`ON DELETE RESTRICT`)** + **Service** (`is_current=True`) |
| VIVA Schedule → Supporting Doc | `sama_phd_viva_schedules(candidate_id, supporting_document_id)` | `sama_phd_documents(candidate_id, id)` | `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` | Nullable -> checked iff non-null | **DB (`ON DELETE RESTRICT`)** |
| VIVA Schedule → Previous Schedule | `sama_phd_viva_schedules(candidate_id, previous_schedule_id)` | `sama_phd_viva_schedules(candidate_id, id)` | **`uq_sama_phd_viva_cand_id UNIQUE (candidate_id, id)`** | Nullable when `reschedule_sequence=1`; `CHECK` mandates NOT NULL when `>1` | **DB (`ON DELETE RESTRICT` + `CHECK`)**; self-FK |
| **VIVA Schedule → Override Req (`PBD-08` Option C)** | `sama_phd_viva_schedules(candidate_id, override_request_id)` | `sama_phd_viva_date_override_requests(candidate_id, id)` | `uq_sama_phd_viva_ovr_cand_id UNIQUE (candidate_id, id)` | Nullable (`NULL` for forward dates); **Single-consumption partial unique index** on `(override_request_id) WHERE override_request_id IS NOT NULL` | **DB (`ON DELETE RESTRICT` + Partial Index)** + **Service** (`status=='APPROVED'`, matching `proposed_viva_date` & `request_context`) |

---

## 3. PostgreSQL & Alembic Migration DDL Ordering (`FC1-05`)

> Reliance on SQLAlchemy `use_alter=True` alone is insufficient for deterministic PostgreSQL migrations and `downgrade()` safety. Alembic `upgrade()` MUST execute in this explicit DDL sequence:

1. **Create Master & Candidate Base Tables:** `sama_phd_research_centres`, `sama_phd_supervisors`, then `sama_phd_candidates` (**omitting** the `fk_sama_phd_cand_dispatch_doc` FK at initial `op.create_table`).
2. **Create Vault & Stage History:** `sama_phd_candidate_stage_history`, then `sama_phd_documents` (creates `uq_sama_phd_doc_cand_id UNIQUE (candidate_id, id)` and partial unique index `uq_sama_phd_doc_one_current_per_group`).
3. **Add Circular Candidate→Document FK:** `op.create_foreign_key("fk_sama_phd_cand_dispatch_doc", "sama_phd_candidates", "sama_phd_documents", ["id", "thesis_dispatch_document_id"], ["candidate_id", "id"], ondelete="RESTRICT")`.
4. **Create Step 1 & Subject Correction Tables:** `sama_phd_committee_reviews` -> `sama_phd_step1_approvals` -> `sama_phd_vc_eoffice_records` (with **`uq_sama_phd_vce_round UNIQUE (candidate_id, eoffice_round_number)`** and `uq_sama_phd_vce_one_current`) -> `sama_phd_subject_correction_requests`.
5. **Create Step 2 & Directive Tables:** `sama_phd_expert_assignments` -> `sama_phd_expert_evaluations` -> `sama_phd_reminder_events` -> `sama_phd_reminder_attempts` -> `sama_phd_directives` -> `sama_phd_directive_messages`.
6. **Create Override Before VIVA Schedules (Acyclic Order):** *(If `PBD-08` Option C approved)* create `sama_phd_viva_date_override_requests` (**without** any `consumed_by_viva_schedule_id` FK!) -> then create `sama_phd_viva_schedules` referencing `sama_phd_viva_date_override_requests (candidate_id, id)` and `uq_sama_phd_viva_one_schedule_per_override`.
7. **Deterministic `downgrade()`:** Explicitly runs `op.drop_constraint("fk_sama_phd_cand_dispatch_doc", "sama_phd_candidates", type_="foreignkey")` first, drops `sama_phd_viva_schedules`, then `sama_phd_viva_date_override_requests`, then all dependent Step 2/Step 1/Directive/Document/Candidate/Registry tables in strict reverse dependency order.

---

## 4. Revised Table 17 (`sama_phd_viva_date_override_requests`) & Partial Unique Indexes Summary

- **Table 17 (`sama_phd_viva_date_override_requests`, Conditional on `PBD-08` Option C):** Same columns as `P1R3`, **except `consumed_by_viva_schedule_id` is REMOVED** (retaining `consumed_at TIMESTAMPTZ NULL`).
- **Key Partial Unique Indexes Verified Consistent Across All Docs:**
  - `uq_sama_phd_doc_one_current_per_group ON sama_phd_documents (candidate_id, document_group_key) WHERE is_current = TRUE`
  - `uq_sama_phd_step1_one_pending ON sama_phd_step1_approvals (candidate_id) WHERE decision = 'PENDING'`
  - `uq_sama_phd_vce_one_current ON sama_phd_vc_eoffice_records (candidate_id) WHERE is_current = TRUE` *(paired with `uq_sama_phd_vce_round UNIQUE (candidate_id, eoffice_round_number)`)*
  - `uq_sama_phd_subj_corr_one_pending ON sama_phd_subject_correction_requests (candidate_id) WHERE status = 'PENDING_DEAN_APPROVAL'`
  - `uq_sama_phd_exp_one_current_per_slot ON sama_phd_expert_assignments (candidate_id, slot_number) WHERE is_current = TRUE`
  - `uq_sama_phd_viva_one_current ON sama_phd_viva_schedules (candidate_id) WHERE is_current = TRUE`
  - **`uq_sama_phd_viva_one_schedule_per_override ON sama_phd_viva_schedules (override_request_id) WHERE override_request_id IS NOT NULL`** *(new in `FC1-02`)*
  - `uq_sama_phd_viva_ovr_one_pending ON sama_phd_viva_date_override_requests (candidate_id) WHERE status = 'PENDING_DEAN_APPROVAL'`
