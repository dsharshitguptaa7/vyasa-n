# P1R3-FC1 — Focused Correction Revision History (`P1R3 → P1R3-FC1`)

**Document:** `P1R3_FC1_Revision_History.md`  
**Package:** `c:\Projects\VYASA\P1R3-FC1\`  
**Date:** 2026-12-03 (IST)

---

## Document-by-Document Change Manifest

| # | Document Name in `P1R3-FC1/` | Change Status (`P1R3 → P1R3-FC1`) | Exact Changes Made |
| :---: | :--- | :--- | :--- |
| **1** | [P1R3_PhD_Functional_Requirements.md](file:///c:/Projects/VYASA/P1R3-FC1/P1R3_PhD_Functional_Requirements.md) | **UPDATED** | **FC1-01:** Explicit `PBD-05` Option A vs Option B rules (`FR-02.5`, `FR-03.2`); **FC1-03:** Canonical `POST /candidates/{candidate_id}/documents` for `P1-D` Option B (`FR-05`); **FC1-04:** Expanded `FR-08` override lifecycle rollback & context matching. |
| **2** | [P1R3_PhD_System_Architecture.md](file:///c:/Projects/VYASA/P1R3-FC1/P1R3_PhD_System_Architecture.md) | **UPDATED** | **FC1-02:** Updated DB diagram note reflecting removal of circular override FK (`candidate<->document` remains sole `use_alter` cycle); synced sequence diagram with canonical document endpoint & `PBD-05`/`PBD-08` flows. |
| **3** | [P1R3_PhD_Database_Design.md](file:///c:/Projects/VYASA/P1R3-FC1/P1R3_PhD_Database_Design.md) | **UPDATED** | **FC1-02:** Removed redundant `consumed_by_viva_schedule_id` column/FK from Table 17, added **`uq_sama_phd_viva_one_schedule_per_override`** partial unique index & authoritative O(1) lookup SQL; **FC1-05:** Added 18-row Foreign Key Verification Matrix + 7-step PostgreSQL/Alembic `upgrade()`/`downgrade()` DDL sequence. |
| **4** | [P1R3_PhD_Workflow_State_Machine.md](file:///c:/Projects/VYASA/P1R3-FC1/P1R3_PhD_Workflow_State_Machine.md) | **UPDATED** | **FC1-01:** Added explicit `PBD-05` Stage-Transition & Guard table (`Option A` vs `Option B`); **FC1-03:** Used canonical `POST /candidates/{candidate_id}/documents`; **FC1-04:** Added 12-invariant enforcement table for `PBD-08` Option C override lifecycle. |
| **5** | [P1R3_PhD_RBAC_Matrix.md](file:///c:/Projects/VYASA/P1R3-FC1/P1R3_PhD_RBAC_Matrix.md) | **UPDATED** | **FC1-01:** Synchronized `REJECTED_BY_DEAN` (`Option A` vs `Option B`) across `G1`–`G6` plus QC Docs, Committee Reviews & Step 1 submit; **FC1-03:** Explicit canonical `POST /candidates/{candidate_id}/documents` for `P1-D` Option B; **FC1-04:** Synced override RBAC. |
| **6** | [P1R3_PhD_API_Contracts.md](file:///c:/Projects/VYASA/P1R3-FC1/P1R3_PhD_API_Contracts.md) | **UPDATED** | **FC1-01:** Explicit `PBD-05` Option A (`409 PHD_CASE_TERMINAL_REJECTED`) vs Option B guards across `PATCH`, `POST /documents`, `committee-reviews`, `step1/submit`; **FC1-02/04:** Updated override lookup & atomic consumption rules (`PHD_VIVA_OVERRIDE_CONTEXT_MISMATCH`, rollback safety); **FC1-03:** Standardized `POST /candidates/{candidate_id}/documents`. |
| **7** | [P1R3_PhD_Frontend_Screen_Specification.md](file:///c:/Projects/VYASA/P1R3-FC1/P1R3_PhD_Frontend_Screen_Specification.md) | **UPDATED** | **FC1-01:** Explicit `PBD-05` Option A vs Option B UI control rules on `REJECTED_BY_DEAN`; **FC1-03:** Canonical `POST /candidates/{candidate_id}/documents` noted for Vault `OTHER`; **FC1-04:** Context-matching, rejection recovery & retry UX for `PBD-08` Option C. |
| **8** | [P1R3_PhD_Notifications_Audit_Design.md](file:///c:/Projects/VYASA/P1R3-FC1/P1R3_PhD_Notifications_Audit_Design.md) | **UPDATED** | **FC1-01:** Documented `PBD-05` Option B resubmission notification & audit chain; **FC1-03:** Canonical `POST /candidates/{candidate_id}/documents` (`zero notifications`, `PHD_DOCUMENT_UPLOADED` only); **FC1-04:** Documented transactional atomicity & post-commit firing for override consumption. |
| **9** | [P1R3_PhD_Risks_Open_Decisions.md](file:///c:/Projects/VYASA/P1R3-FC1/P1R3_PhD_Risks_Open_Decisions.md) | **UPDATED** | **FC1-01 / FC1-02 / FC1-03 / FC1-04:** Synced `PBD-05`, `PBD-08`, and `P1-D` summaries accurately with zero preselected outcomes; preserved all `14` items as `PENDING SIGN-OFF`. |
| **10** | [P1R3_Cross_Document_Consistency_Report.md](file:///c:/Projects/VYASA/P1R3-FC1/P1R3_Cross_Document_Consistency_Report.md) | **UPDATED** | Updated reconciliation summary linking `P1R3_FC1_Focused_Correction_Report.md`. |
| **11** | [P1R3_FC1_Focused_Correction_Report.md](file:///c:/Projects/VYASA/P1R3-FC1/P1R3_FC1_Focused_Correction_Report.md) | **NEW** | Focused `FC1-01` through `FC1-05` verification table (`Finding \| Original issue \| Correction \| Documents updated \| Verification \| Status`). |
| **12** | `P1R3_FC1_Revision_History.md` | **NEW** | This revision manifest (`P1R3 → P1R3-FC1`). |

> **Prior Packages Status:** All original files in root (`P1_PhD_*.md`, `P1R1_*.md`), `P1R2/`, and `P1R3/` remain 100% unmodified.
