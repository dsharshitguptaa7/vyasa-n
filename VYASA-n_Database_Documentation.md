# VYASA-n Official Database Architecture & Schema Documentation

**Institution:** Chhatrapati Shahu Ji Maharaj University (CSJMU), Kanpur  
**Prepared By:** VYASA-n Development Team  
**Database Engine:** PostgreSQL (`psycopg` v3 driver via `SQLAlchemy 2.1.1`, `Alembic 1.20.0`)  
**Total SQLAlchemy Tables Verified:** 98  
**Total Alembic Migrations Verified:** 35 (Single root `e09046751800` -> Single head `8b29c54e1033`)  
**Verification Source:** Extracted directly from SQLAlchemy `Base.metadata` and `backend/alembic/versions/`.

---

## 1. Database Architecture Overview

VYASA-n uses a **single consolidated PostgreSQL database** following a modular monolith architecture (`ADR-002`, `ADR-009`, `ADR-010`). Table namespaces isolate domain ownership while enabling transactional ACID integrity and foreign-key enforcement to shared Core entities (`users`, `roles`, `applicant_profiles`, `audit_logs`).

- **ORM & Driver:** SQLAlchemy `2.1.1` (Declarative `Mapped` / `mapped_column`) using `psycopg==3.3.6` (`postgresql+psycopg://` normalization in `backend/app/core/config.py`). Note: `docs/FINAL_DEPLOYMENT_ARCHITECTURE.md` erroneously references `asyncpg`; actual implementation is synchronous SQLAlchemy with `psycopg` v3.
- **Connection Pooling (`backend/app/core/database.py`):** `pool_pre_ping=True`, `pool_size=10` (default in `Settings`, `.env.example` sets `5`), `max_overflow=20`, `pool_timeout=30`, `pool_recycle=1800`, and session `timezone=Asia/Kolkata`.
- **Consolidation Status:** Consolidated into a single PostgreSQL schema (`public`) with module prefixes (`nivaran_*`, `sama_*`, `yajur_anudaan_*`, `ai_knowledge_*`, `ai_assistant_*`, `phd_admission_*`). Rig Veda has **0 tables** (planned module).
- **Legacy / Parallel Entity Note:** `phd_admission_documents` and `phd_admission_chunks` coexist with the newer `ai_knowledge_documents`, `ai_knowledge_document_versions`, and `ai_knowledge_chunks`; `PhdRetrievalService` unifies queries across both.

## 2. Module-Wise Table Ownership

| Domain / Module | Table Namespace | Table Count |
| :--- | :--- | :---: |
| AI Knowledge Centre (VYASA AI) | `ai_knowledge_*`, `ai_assistant_*` | 6 |
| Atharva Veda — NIVARAN | `nivaran_*` | 39 |
| Core Platform & Shared Infrastructure | `users`, `roles`, `notifications`, `email_outbox`, `audit_logs`, etc. | 20 |
| Ph.D. Admission RAG (Legacy / Hybrid) | `phd_admission_*` | 2 |
| Sama Veda — SAMIKSHA | `sama_*` | 15 |
| Yajur Veda — ANUDAAN | `yajur_anudaan_*` | 16 |
| **Rig Veda** | *(None — Planned)* | **0** |
| **Total** | | **98** |

## 3. Verified Entity-Relationship Diagram (Core & Four Pillars)

```mermaid
erDiagram
    users ||--o{ user_roles : has
    roles ||--o{ user_roles : assigned_to
    roles ||--o{ role_permissions : grants
    permissions ||--o{ role_permissions : included_in
    users ||--o| applicant_profiles : owns
    users ||--o| user_two_factor_auth : secures
    users ||--o{ two_factor_recovery_codes : holds
    users ||--o{ authentication_challenges : initiates
    users ||--o{ notifications : receives
    notifications ||--o{ notification_deliveries : dispatches
    notification_deliveries ||--o| email_outbox : queues
    users ||--o{ audit_logs : performs

    users ||--o{ nivaran_authorities : appointed_as
    nivaran_subject_clusters ||--o{ nivaran_subjects : groups
    nivaran_authorities ||--o{ nivaran_subject_clusters : heads
    nivaran_grievance_clusters ||--o{ nivaran_categories : groups
    nivaran_authorities ||--o{ nivaran_grievance_clusters : heads
    users ||--o{ nivaran_grievances : files
    nivaran_subjects ||--o{ nivaran_grievances : classifies
    nivaran_categories ||--o{ nivaran_grievances : categorizes
    nivaran_grievances ||--o{ nivaran_assignments : routed_via
    nivaran_grievances ||--o{ nivaran_escalations : escalated_to
    nivaran_grievances ||--o{ nivaran_documents : attaches
    nivaran_grievances ||--o| nivaran_grievance_feedback : rated_by
    nivaran_grievances ||--o| nivaran_efiles : archived_in
    nivaran_grievances ||--o{ nivaran_committees : investigated_by
    nivaran_committees ||--o{ nivaran_committee_members : has_members
    nivaran_committees ||--o{ nivaran_committee_polls : conducts
    nivaran_committees ||--o{ nivaran_committee_meetings : holds
    nivaran_committees ||--o{ nivaran_committee_messages : discusses

    yajur_anudaan_applications ||--o{ yajur_anudaan_publications : includes
    yajur_anudaan_publications ||--o{ yajur_anudaan_publication_authors : credited_to
    yajur_anudaan_people ||--o{ yajur_anudaan_publication_authors : maps_to
    yajur_anudaan_bank_accounts ||--o{ yajur_anudaan_publication_authors : payout_to
    yajur_anudaan_applications ||--o{ yajur_anudaan_documents : attaches
    yajur_anudaan_applications ||--o{ yajur_anudaan_declarations : affirms
    yajur_anudaan_applications ||--o{ yajur_anudaan_disbursements : paid_via
    yajur_anudaan_felicitation_cycles ||--o{ yajur_anudaan_sanction_entries : groups
    yajur_anudaan_gallery_items ||--o{ yajur_anudaan_gallery_images : contains

    sama_research_bulletins ||--o{ sama_research_publications : publishes
    sama_research_publications ||--o{ sama_publication_authors : authored_by
    sama_research_authors ||--o{ sama_publication_authors : writes
    sama_research_authors ||--o{ sama_felicitation_certificates : awarded
    sama_felicitation_certificates ||--o{ sama_certificate_authors : co_recipients
    sama_felicitation_certificates ||--o{ sama_certificate_approvals : signed_by
    sama_felicitation_certificates ||--o{ sama_certificate_verification_events : verified_via

    ai_knowledge_documents ||--o{ ai_knowledge_document_versions : versions
    ai_knowledge_document_versions ||--o{ ai_knowledge_chunks : chunked_into
    users ||--o{ ai_assistant_conversations : owns
    ai_assistant_conversations ||--o{ ai_assistant_messages : contains
    phd_admission_documents ||--o{ phd_admission_chunks : chunked_into
```

## 4. Complete Table Inventory (98 Tables)

| # | Table Name | Owner Module | Primary Key | Foreign Keys | Key Indexed / Unique Columns |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | `ai_assistant_conversations` | AI Knowledge Centre (VYASA AI) | `id` | `user_id` -> `users.id` | `is_deleted`, `updated_at`, `user_id`, `user_id, updated_at` |
| 2 | `ai_assistant_messages` | AI Knowledge Centre (VYASA AI) | `id` | `conversation_id` -> `ai_assistant_conversations.id` | `conversation_id`, `created_at` |
| 3 | `ai_assistant_rate_limits` | AI Knowledge Centre (VYASA AI) | `id` | `user_id` -> `users.id` | `request_timestamp`, `user_id`, `user_id, request_timestamp` |
| 4 | `ai_knowledge_chunks` | AI Knowledge Centre (VYASA AI) | `id` | `document_id` -> `ai_knowledge_documents.id`, `version_id` -> `ai_knowledge_document_versions.id` | `document_id`, `page_number`, `verification_status`, `version_id` |
| 5 | `ai_knowledge_document_versions` | AI Knowledge Centre (VYASA AI) | `id` | `document_id` -> `ai_knowledge_documents.id`, `approved_by_id` -> `users.id` | `approval_status`, `approved_by_id`, `checksum_sha256`, `document_id`, `extraction_status`, `heartbeat_at` |
| 6 | `ai_knowledge_documents` | AI Knowledge Centre (VYASA AI) | `id` | `current_version_id` -> `ai_knowledge_document_versions.id`, `uploaded_by_id` -> `users.id`, `approved_by_id` -> `users.id` | `approved_by_id`, `current_version_id`, `document_type`, `domain`, `status`, `subdomain` |
| 7 | `applicant_profiles` | Core Platform & Shared Infrastructure | `id` | `user_id` -> `users.id` | `phd_registration_number` (UNIQUE), `subject_id`, `university_roll_number`, `user_id` (UNIQUE) |
| 8 | `audit_logs` | Core Platform & Shared Infrastructure | `id` | `user_id` -> `users.id` | `action`, `created_at`, `entity_id`, `entity_name`, `module`, `module, created_at` |
| 9 | `authentication_challenges` | Core Platform & Shared Infrastructure | `id` | `user_id` -> `users.id` | `expires_at`, `purpose`, `user_id` |
| 10 | `email_outbox` | Core Platform & Shared Infrastructure | `id` | `notification_id` -> `notifications.id`, `notification_delivery_id` -> `notification_deliveries.id` | `status, locked_at`, `status, next_attempt_at`, `next_attempt_at`, `notification_delivery_id`, `notification_id`, `recipient_email` |
| 11 | `module_registry` | Core Platform & Shared Infrastructure | `id` | - | `module_key` (UNIQUE) |
| 12 | `nivaran_ai_clusters` | Atharva Veda — NIVARAN | `id` | - | - |
| 13 | `nivaran_ai_processing_records` | Atharva Veda — NIVARAN | `id` | `grievance_id` -> `nivaran_grievances.id`, `predicted_category_id` -> `nivaran_categories.id` | `grievance_id` |
| 14 | `nivaran_approval_actions` | Atharva Veda — NIVARAN | `id` | `approval_request_id` -> `nivaran_approval_requests.id`, `action_by_authority_id` -> `nivaran_authorities.id` | `approval_request_id` |
| 15 | `nivaran_approval_requests` | Atharva Veda — NIVARAN | `id` | `grievance_id` -> `nivaran_grievances.id`, `requested_by_id` -> `nivaran_authorities.id`, `target_authority_id` -> `nivaran_authorities.id` | `grievance_id`, `requested_by_id`, `target_authority_id` |
| 16 | `nivaran_assignments` | Atharva Veda — NIVARAN | `id` | `grievance_id` -> `nivaran_grievances.id`, `authority_id` -> `nivaran_authorities.id`, `assigned_by_id` -> `nivaran_authorities.id` | `authority_id`, `grievance_id` |
| 17 | `nivaran_authorities` | Atharva Veda — NIVARAN | `id` | `vyasa_user_id` -> `users.id` | `vyasa_user_id` (UNIQUE) |
| 18 | `nivaran_categories` | Atharva Veda — NIVARAN | `id` | `grievance_cluster_id` -> `nivaran_grievance_clusters.id`, `fixed_authority_id` -> `nivaran_authorities.id` | `name` (UNIQUE) |
| 19 | `nivaran_comments` | Atharva Veda — NIVARAN | `id` | `grievance_id` -> `nivaran_grievances.id`, `author_user_id` -> `users.id`, `author_authority_id` -> `nivaran_authorities.id` | `grievance_id` |
| 20 | `nivaran_committee_creation_requests` | Atharva Veda — NIVARAN | `id` | `grievance_id` -> `nivaran_grievances.id`, `requested_by_id` -> `nivaran_authorities.id`, `reviewed_by_id` -> `nivaran_authorities.id`, `target_authority_id` -> `nivaran_authorities.id` | `grievance_id`, `requested_by_id`, `target_authority_id` |
| 21 | `nivaran_committee_decision_records` | Atharva Veda — NIVARAN | `id` | `poll_id` -> `nivaran_committee_polls.id`, `winning_option_id` -> `nivaran_committee_poll_options.id`, `certified_by_chairperson_id` -> `nivaran_authorities.id` | `poll_id` (UNIQUE) |
| 22 | `nivaran_committee_final_recommendations` | Atharva Veda — NIVARAN | `id` | `committee_id` -> `nivaran_committees.id`, `chairperson_id` -> `nivaran_authorities.id` | `committee_id` (UNIQUE) |
| 23 | `nivaran_committee_formal_decisions` | Atharva Veda — NIVARAN | `id` | `committee_id` -> `nivaran_committees.id`, `meeting_id` -> `nivaran_committee_meetings.id`, `poll_id` -> `nivaran_committee_polls.id`, `recorded_by_authority_id` -> `nivaran_authorities.id` | `committee_id`, `meeting_id`, `poll_id`, `recorded_by_authority_id` |
| 24 | `nivaran_committee_meeting_participants` | Atharva Veda — NIVARAN | `id` | `meeting_id` -> `nivaran_committee_meetings.id`, `user_id` -> `users.id`, `authority_id` -> `nivaran_authorities.id` | `meeting_id` |
| 25 | `nivaran_committee_meetings` | Atharva Veda — NIVARAN | `id` | `committee_id` -> `nivaran_committees.id` | `committee_id` |
| 26 | `nivaran_committee_member_recommendations` | Atharva Veda — NIVARAN | `id` | `committee_id` -> `nivaran_committees.id`, `member_id` -> `nivaran_committee_members.id` | `committee_id`, `member_id` |
| 27 | `nivaran_committee_members` | Atharva Veda — NIVARAN | `id` | `committee_id` -> `nivaran_committees.id`, `authority_id` -> `nivaran_authorities.id` | `authority_id`, `committee_id` |
| 28 | `nivaran_committee_messages` | Atharva Veda — NIVARAN | `id` | `committee_id` -> `nivaran_committees.id`, `sender_authority_id` -> `nivaran_authorities.id` | `committee_id`, `sender_authority_id` |
| 29 | `nivaran_committee_poll_options` | Atharva Veda — NIVARAN | `id` | `poll_id` -> `nivaran_committee_polls.id` | `poll_id` |
| 30 | `nivaran_committee_poll_voters` | Atharva Veda — NIVARAN | `id` | `poll_id` -> `nivaran_committee_polls.id`, `member_id` -> `nivaran_committee_members.id` | `member_id`, `poll_id` |
| 31 | `nivaran_committee_poll_votes` | Atharva Veda — NIVARAN | `id` | `poll_id` -> `nivaran_committee_polls.id`, `option_id` -> `nivaran_committee_poll_options.id`, `voter_member_id` -> `nivaran_committee_members.id` | `poll_id` |
| 32 | `nivaran_committee_polls` | Atharva Veda — NIVARAN | `id` | `committee_id` -> `nivaran_committees.id` | `committee_id` |
| 33 | `nivaran_committees` | Atharva Veda — NIVARAN | `id` | `grievance_id` -> `nivaran_grievances.id`, `creation_request_id` -> `nivaran_committee_creation_requests.id`, `chairperson_id` -> `nivaran_authorities.id`, `dissolved_by_id` -> `nivaran_authorities.id` | `chairperson_id`, `creation_request_id`, `grievance_id` |
| 34 | `nivaran_dean_reopen_reviews` | Atharva Veda — NIVARAN | `id` | `grievance_id` -> `nivaran_grievances.id`, `requested_by_user_id` -> `users.id`, `dean_authority_id` -> `nivaran_authorities.id` | `grievance_id` |
| 35 | `nivaran_digital_signatures` | Atharva Veda — NIVARAN | `id` | `key_version_id` -> `nivaran_signing_key_versions.id`, `signer_user_id` -> `users.id`, `signer_authority_id` -> `nivaran_authorities.id` | `entity_id` |
| 36 | `nivaran_document_requests` | Atharva Veda — NIVARAN | `id` | `grievance_id` -> `nivaran_grievances.id`, `requested_by_id` -> `nivaran_authorities.id` | `grievance_id`, `requested_by_id` |
| 37 | `nivaran_documents` | Atharva Veda — NIVARAN | `id` | `grievance_id` -> `nivaran_grievances.id`, `uploaded_by_vyasa_user_id` -> `users.id` | `content_hash`, `grievance_id`, `uploaded_by_vyasa_user_id` |
| 38 | `nivaran_efile_documents` | Atharva Veda — NIVARAN | `id` | `efile_id` -> `nivaran_efiles.id`, `document_id` -> `nivaran_documents.id` | `efile_id` |
| 39 | `nivaran_efiles` | Atharva Veda — NIVARAN | `id` | `grievance_id` -> `nivaran_grievances.id`, `applicant_vyasa_user_id` -> `users.id`, `student_record_id` -> `nivaran_student_master_records.id`, `sealed_by_authority_id` -> `nivaran_authorities.id` | `applicant_vyasa_user_id`, `e_file_number` (UNIQUE), `grievance_id` (UNIQUE), `student_record_id` |
| 40 | `nivaran_escalations` | Atharva Veda — NIVARAN | `id` | `grievance_id` -> `nivaran_grievances.id`, `escalated_by_id` -> `nivaran_authorities.id` | `grievance_id` |
| 41 | `nivaran_forwarding_confirmations` | Atharva Veda — NIVARAN | `id` | `grievance_id` -> `nivaran_grievances.id`, `forwarded_by_authority_id` -> `nivaran_authorities.id`, `forwarded_to_authority_id` -> `nivaran_authorities.id` | `grievance_id` |
| 42 | `nivaran_grievance_clusters` | Atharva Veda — NIVARAN | `id` | `associate_dean_id` -> `nivaran_authorities.id` | `cluster_number` (UNIQUE), `associate_dean_id` (UNIQUE) |
| 43 | `nivaran_grievance_feedback` | Atharva Veda — NIVARAN | `id` | `grievance_id` -> `nivaran_grievances.id` | `grievance_id` (UNIQUE) |
| 44 | `nivaran_grievance_status_history` | Atharva Veda — NIVARAN | `id` | `grievance_id` -> `nivaran_grievances.id`, `actor_user_id` -> `users.id`, `actor_authority_id` -> `nivaran_authorities.id` | `grievance_id` |
| 45 | `nivaran_grievances` | Atharva Veda — NIVARAN | `id` | `applicant_vyasa_user_id` -> `users.id`, `student_record_id` -> `nivaran_student_master_records.id`, `subject_id` -> `nivaran_subjects.id`, `category_id` -> `nivaran_categories.id`, `final_category_id` -> `nivaran_categories.id`, `assigned_authority_id` -> `nivaran_authorities.id`, `resolved_by_authority_id` -> `nivaran_authorities.id`, `closed_by_authority_id` -> `nivaran_authorities.id` ... | `applicant_vyasa_user_id`, `assigned_authority_id`, `grievance_id` (UNIQUE), `applicant_vyasa_user_id, status, created_at`, `assigned_authority_id, status, priority, created_at` |
| 46 | `nivaran_signing_challenges` | Atharva Veda — NIVARAN | `id` | `authority_id` -> `nivaran_authorities.id` | `authority_id`, `challenge_nonce` (UNIQUE) |
| 47 | `nivaran_signing_key_versions` | Atharva Veda — NIVARAN | `id` | - | `fingerprint`, `key_id` (UNIQUE) |
| 48 | `nivaran_student_master_records` | Atharva Veda — NIVARAN | `id` | `student_vyasa_user_id` -> `users.id`, `subject_id` -> `nivaran_subjects.id` | `enrollment_number_snapshot`, `record_number` (UNIQUE), `registration_number_snapshot`, `student_vyasa_user_id` |
| 49 | `nivaran_subject_clusters` | Atharva Veda — NIVARAN | `id` | `assistant_dean_id` -> `nivaran_authorities.id` | `cluster_number` (UNIQUE), `assistant_dean_id` (UNIQUE) |
| 50 | `nivaran_subjects` | Atharva Veda — NIVARAN | `id` | `subject_cluster_id` -> `nivaran_subject_clusters.id` | `name` (UNIQUE) |
| 51 | `notification_deliveries` | Core Platform & Shared Infrastructure | `id` | `notification_id` -> `notifications.id` | `notification_id` |
| 52 | `notification_preferences` | Core Platform & Shared Infrastructure | `id` | `user_id` -> `users.id` | `user_id` |
| 53 | `notification_templates` | Core Platform & Shared Infrastructure | `id` | - | `event_type`, `source_pillar` |
| 54 | `notifications` | Core Platform & Shared Infrastructure | `id` | `user_id` -> `users.id` | `event_id`, `event_type`, `source_pillar`, `user_id` |
| 55 | `permissions` | Core Platform & Shared Infrastructure | `id` | - | `name` (UNIQUE), `resource` |
| 56 | `phd_admission_chunks` | Ph.D. Admission RAG (Legacy / Hybrid) | `id` | `document_id` -> `phd_admission_documents.id` | `doc_type`, `document_id`, `page_number`, `slide_number` |
| 57 | `phd_admission_documents` | Ph.D. Admission RAG (Legacy / Hybrid) | `id` | - | `checksum_sha256`, `doc_type`, `filename` (UNIQUE) |
| 58 | `public_daily_visits` | Core Platform & Shared Infrastructure | `id` | `visitor_id` -> `public_visitors.id` | `visit_date`, `visitor_id` |
| 59 | `public_visitors` | Core Platform & Shared Infrastructure | `id` | - | `visitor_token` (UNIQUE) |
| 60 | `role_permissions` | Core Platform & Shared Infrastructure | `role_id, permission_id` | `role_id` -> `roles.id`, `permission_id` -> `permissions.id` | - |
| 61 | `roles` | Core Platform & Shared Infrastructure | `id` | - | `name` (UNIQUE) |
| 62 | `sama_cam_ai_projects` | Sama Veda — SAMIKSHA | `id` | - | `category`, `domain`, `legacy_project_id` (UNIQUE) |
| 63 | `sama_certificate_approvals` | Sama Veda — SAMIKSHA | `id` | `certificate_id` -> `sama_felicitation_certificates.id`, `signatory_id` -> `sama_certificate_signatories.id`, `decided_by_user_id` -> `users.id` | `certificate_id, authority_type, status`, `certificate_id` |
| 64 | `sama_certificate_authors` | Sama Veda — SAMIKSHA | `id` | `certificate_id` -> `sama_felicitation_certificates.id`, `researcher_id` -> `sama_research_authors.id` | `certificate_id, author_order`, `researcher_id`, `certificate_id` |
| 65 | `sama_certificate_signatories` | Sama Veda — SAMIKSHA | `id` | - | `is_active`, `authority_type` |
| 66 | `sama_certificate_templates` | Sama Veda — SAMIKSHA | `id` | `created_by_user_id` -> `users.id` | `code` (UNIQUE), `certificate_type`, `is_active` |
| 67 | `sama_certificate_verification_events` | Sama Veda — SAMIKSHA | `id` | `certificate_id` -> `sama_felicitation_certificates.id` | `certificate_id, verified_at`, `certificate_id`, `verified_at` |
| 68 | `sama_felicitation_certificates` | Sama Veda — SAMIKSHA | `id` | `template_id` -> `sama_certificate_templates.id`, `bulletin_id` -> `sama_research_bulletins.id`, `author_id` -> `sama_research_authors.id`, `publication_id` -> `sama_research_publications.id`, `created_by_user_id` -> `users.id`, `reissued_from_id` -> `sama_felicitation_certificates.id` | `author_id, bulletin_id`, `certificate_number` (UNIQUE), `scheduled_issue_date, status`, `status`, `verification_token` (UNIQUE), `author_id` |
| 69 | `sama_fellowship_schemes` | Sama Veda — SAMIKSHA | `id` | - | `scheme_code` (UNIQUE) |
| 70 | `sama_import_batches` | Sama Veda — SAMIKSHA | `id` | `imported_by_id` -> `users.id` | `entity_type, status`, `batch_number` (UNIQUE), `entity_type`, `status` |
| 71 | `sama_legacy_certificate_registry` | Sama Veda — SAMIKSHA | `id` | - | `is_legacy`, `certificate_number`, `certificate_type`, `verification_token` (UNIQUE) |
| 72 | `sama_publication_authors` | Sama Veda — SAMIKSHA | `id` | `publication_id` -> `sama_research_publications.id`, `author_id` -> `sama_research_authors.id` | `publication_id, author_id`, `author_id`, `publication_id` |
| 73 | `sama_research_authors` | Sama Veda — SAMIKSHA | `id` | `user_id` -> `users.id` | `full_name`, `scopus_id`, `user_id`, `scopus_id` (UNIQUE) |
| 74 | `sama_research_bulletins` | Sama Veda — SAMIKSHA | `id` | - | `status` |
| 75 | `sama_research_publications` | Sama Veda — SAMIKSHA | `id` | `bulletin_id` -> `sama_research_bulletins.id` | `bulletin_id, serial_no`, `category`, `bulletin_id`, `is_featured`, `slug` (UNIQUE), `status` |
| 76 | `sama_researcher_spotlights` | Sama Veda — SAMIKSHA | `id` | `author_id` -> `sama_research_authors.id` | `author_id`, `is_active`, `is_active, display_order` |
| 77 | `system_settings` | Core Platform & Shared Infrastructure | `key` | `updated_by` -> `users.id` | - |
| 78 | `two_factor_attempts` | Core Platform & Shared Infrastructure | `id` | - | `attempted_at`, `success`, `user_identifier` |
| 79 | `two_factor_recovery_codes` | Core Platform & Shared Infrastructure | `id` | `user_id` -> `users.id` | `code_hash`, `user_id` |
| 80 | `user_roles` | Core Platform & Shared Infrastructure | `user_id, role_id` | `user_id` -> `users.id`, `role_id` -> `roles.id` | - |
| 81 | `user_two_factor_auth` | Core Platform & Shared Infrastructure | `id` | `user_id` -> `users.id` | `is_enabled`, `user_id` (UNIQUE) |
| 82 | `users` | Core Platform & Shared Infrastructure | `id` | - | `email` (UNIQUE) |
| 83 | `yajur_anudaan_annual_limit_policies` | Yajur Veda — ANUDAAN | `id` | - | `is_active`, `academic_or_calendar_year` |
| 84 | `yajur_anudaan_applications` | Yajur Veda — ANUDAAN | `id` | `applicant_user_id` -> `users.id` | `applicant_user_id`, `application_number` (UNIQUE), `scopus_author_id`, `status`, `submitted_at` |
| 85 | `yajur_anudaan_bank_account_holders` | Yajur Veda — ANUDAAN | `id` | `person_id` -> `yajur_anudaan_people.id`, `bank_account_id` -> `yajur_anudaan_bank_accounts.id`, `ownership_verified_by_id` -> `users.id` | `bank_account_id`, `person_id`, `ownership_verification_status` |
| 86 | `yajur_anudaan_bank_accounts` | Yajur Veda — ANUDAAN | `id` | - | `account_holder_name`, `ifsc_code`, `account_number_last4` |
| 87 | `yajur_anudaan_declarations` | Yajur Veda — ANUDAAN | `id` | `application_id` -> `yajur_anudaan_applications.id` | `application_id`, `declaration_type` |
| 88 | `yajur_anudaan_disbursements` | Yajur Veda — ANUDAAN | `id` | `application_id` -> `yajur_anudaan_applications.id`, `author_id` -> `yajur_anudaan_publication_authors.id`, `recorded_by_id` -> `users.id`, `verified_by_id` -> `users.id` | `application_id`, `author_id`, `disbursement_date`, `disbursement_reference` (UNIQUE), `verification_status`, `academic_year` |
| 89 | `yajur_anudaan_documents` | Yajur Veda — ANUDAAN | `id` | `application_id` -> `yajur_anudaan_applications.id`, `publication_id` -> `yajur_anudaan_publications.id`, `person_id` -> `yajur_anudaan_people.id`, `uploaded_by_id` -> `users.id` | `application_id`, `person_id`, `publication_id`, `document_type` |
| 90 | `yajur_anudaan_felicitation_cycles` | Yajur Veda — ANUDAAN | `id` | `created_by_id` -> `users.id`, `updated_by_id` -> `users.id` | `is_archived`, `felicitation_date`, `is_published`, `status`, `academic_year` |
| 91 | `yajur_anudaan_gallery_images` | Yajur Veda — ANUDAAN | `id` | `gallery_item_id` -> `yajur_anudaan_gallery_items.id` | `is_cover`, `gallery_item_id`, `display_order` |
| 92 | `yajur_anudaan_gallery_items` | Yajur Veda — ANUDAAN | `id` | `felicitation_cycle_id` -> `yajur_anudaan_felicitation_cycles.id`, `created_by_id` -> `users.id`, `updated_by_id` -> `users.id` | `event_date`, `is_featured`, `display_order`, `is_published`, `academic_year` |
| 93 | `yajur_anudaan_people` | Yajur Veda — ANUDAAN | `id` | `user_id` -> `users.id` | `employee_or_registration_id`, `full_name`, `scopus_author_id`, `user_id` |
| 94 | `yajur_anudaan_public_config` | Yajur Veda — ANUDAAN | `id` | `updated_by_id` -> `users.id` | `config_key` (UNIQUE) |
| 95 | `yajur_anudaan_publication_authors` | Yajur Veda — ANUDAAN | `id` | `publication_id` -> `yajur_anudaan_publications.id`, `person_id` -> `yajur_anudaan_people.id`, `bank_account_id` -> `yajur_anudaan_bank_accounts.id` | `bank_account_id`, `person_id`, `publication_id`, `publication_id` (UNIQUE) |
| 96 | `yajur_anudaan_publications` | Yajur Veda — ANUDAAN | `id` | `application_id` -> `yajur_anudaan_applications.id`, `quartile_verified_by_id` -> `users.id` | `application_id`, `publication_date`, `normalized_doi`, `applicant_declared_quartile`, `verified_quartile` |
| 97 | `yajur_anudaan_sanction_entries` | Yajur Veda — ANUDAAN | `id` | `felicitation_cycle_id` -> `yajur_anudaan_felicitation_cycles.id`, `application_id` -> `yajur_anudaan_applications.id`, `author_id` -> `yajur_anudaan_publication_authors.id`, `created_by_id` -> `users.id`, `updated_by_id` -> `users.id` | `application_id`, `felicitation_cycle_id`, `department_name`, `is_published`, `quartile`, `researcher_name` |
| 98 | `yajur_anudaan_verifications` | Yajur Veda — ANUDAAN | `id` | `application_id` -> `yajur_anudaan_applications.id`, `publication_id` -> `yajur_anudaan_publications.id`, `verified_by_id` -> `users.id` | `application_id`, `created_at`, `publication_id`, `verification_status`, `verification_type` |

## 5. Complete Column & Constraint Catalog

### `ai_assistant_conversations` (AI Knowledge Centre (VYASA AI))

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `user_id` | `UUID` | No | - | - | `users.id` |
| `title` | `VARCHAR(255)` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |
| `is_archived` | `BOOLEAN` | No | - | - | - |
| `is_deleted` | `BOOLEAN` | No | - | - | - |

### `ai_assistant_messages` (AI Knowledge Centre (VYASA AI))

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `conversation_id` | `UUID` | No | - | - | `ai_assistant_conversations.id` |
| `role` | `VARCHAR(20)` | No | - | - | - |
| `content` | `TEXT` | No | - | - | - |
| `evidence_status` | `VARCHAR(50)` | Yes | - | - | - |
| `has_conflict` | `BOOLEAN` | No | - | - | - |
| `is_grounded` | `BOOLEAN` | No | - | - | - |
| `citations` | `JSON` | Yes | - | - | - |
| `domains_searched` | `JSON` | Yes | - | - | - |
| `model_used` | `VARCHAR(100)` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `ai_assistant_rate_limits` (AI Knowledge Centre (VYASA AI))

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `user_id` | `UUID` | No | - | - | `users.id` |
| `request_timestamp` | `DATETIME` | No | - | - | - |

### `ai_knowledge_chunks` (AI Knowledge Centre (VYASA AI))

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `document_id` | `UUID` | No | - | - | `ai_knowledge_documents.id` |
| `version_id` | `UUID` | No | - | - | `ai_knowledge_document_versions.id` |
| `chunk_index` | `INTEGER` | No | - | - | - |
| `content` | `TEXT` | No | - | - | - |
| `page_number` | `INTEGER` | Yes | - | - | - |
| `metadata` | `JSON` | Yes | - | - | - |
| `embedding` | `JSON` | Yes | - | - | - |
| `verification_status` | `VARCHAR(50)` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `ai_knowledge_document_versions` (AI Knowledge Centre (VYASA AI))

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `document_id` | `UUID` | No | - | - | `ai_knowledge_documents.id` |
| `version_number` | `INTEGER` | No | - | - | - |
| `storage_key` | `VARCHAR(512)` | No | - | Yes | - |
| `checksum_sha256` | `VARCHAR(64)` | No | - | - | - |
| `original_filename` | `VARCHAR(255)` | No | - | - | - |
| `mime_type` | `VARCHAR(100)` | No | - | - | - |
| `size_bytes` | `BIGINT` | No | - | - | - |
| `extraction_status` | `VARCHAR(50)` | No | - | - | - |
| `processing_error` | `TEXT` | Yes | - | - | - |
| `approval_status` | `VARCHAR(50)` | No | - | - | - |
| `approved_by_id` | `UUID` | Yes | - | - | `users.id` |
| `approved_at` | `DATETIME` | Yes | - | - | - |
| `job_id` | `UUID` | Yes | - | - | - |
| `heartbeat_at` | `DATETIME` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `ai_knowledge_documents` (AI Knowledge Centre (VYASA AI))

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `title` | `VARCHAR(255)` | No | - | - | - |
| `description` | `TEXT` | Yes | - | - | - |
| `domain` | `VARCHAR(100)` | No | - | - | - |
| `subdomain` | `VARCHAR(100)` | Yes | - | - | - |
| `document_type` | `VARCHAR(50)` | No | - | - | - |
| `academic_session` | `VARCHAR(50)` | Yes | - | - | - |
| `issuing_authority` | `VARCHAR(255)` | Yes | - | - | - |
| `effective_from` | `DATETIME` | Yes | - | - | - |
| `effective_until` | `DATETIME` | Yes | - | - | - |
| `current_version_id` | `UUID` | Yes | - | - | `ai_knowledge_document_versions.id` |
| `status` | `VARCHAR(50)` | No | - | - | - |
| `uploaded_by_id` | `UUID` | Yes | - | - | `users.id` |
| `approved_by_id` | `UUID` | Yes | - | - | `users.id` |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |
| `published_at` | `DATETIME` | Yes | - | - | - |
| `archived_at` | `DATETIME` | Yes | - | - | - |

### `applicant_profiles` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `user_id` | `UUID` | No | - | Yes | `users.id` |
| `phd_registration_number` | `VARCHAR(100)` | Yes | - | Yes | - |
| `university_roll_number` | `VARCHAR(100)` | Yes | - | - | - |
| `department` | `VARCHAR(150)` | Yes | - | - | - |
| `subject_id` | `UUID` | No | - | - | - |
| `subject_name` | `VARCHAR(150)` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `audit_logs` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `user_id` | `UUID` | Yes | - | - | `users.id` |
| `module` | `VARCHAR(64)` | No | - | - | - |
| `action` | `VARCHAR(128)` | No | - | - | - |
| `entity_name` | `VARCHAR(100)` | No | - | - | - |
| `entity_id` | `VARCHAR(64)` | No | - | - | - |
| `details` | `JSONB` | Yes | - | - | - |
| `ip_address` | `VARCHAR(45)` | Yes | - | - | - |
| `user_agent` | `VARCHAR(500)` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `authentication_challenges` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `user_id` | `UUID` | No | - | - | `users.id` |
| `purpose` | `VARCHAR(50)` | No | - | - | - |
| `expires_at` | `DATETIME` | No | - | - | - |
| `consumed_at` | `DATETIME` | Yes | - | - | - |
| `ip_address` | `VARCHAR(100)` | Yes | - | - | - |
| `user_agent` | `VARCHAR(500)` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `email_outbox` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `notification_id` | `UUID` | Yes | - | - | `notifications.id` |
| `notification_delivery_id` | `UUID` | Yes | - | - | `notification_deliveries.id` |
| `recipient_email` | `VARCHAR(255)` | No | - | - | - |
| `subject` | `VARCHAR(500)` | No | - | - | - |
| `html_content` | `TEXT` | No | - | - | - |
| `text_content` | `TEXT` | No | - | - | - |
| `status` | `VARCHAR(32)` | No | - | - | - |
| `attempt_count` | `INTEGER` | No | - | - | - |
| `max_attempts` | `INTEGER` | No | - | - | - |
| `next_attempt_at` | `DATETIME` | No | - | - | - |
| `last_attempt_at` | `DATETIME` | Yes | - | - | - |
| `locked_at` | `DATETIME` | Yes | - | - | - |
| `locked_by` | `VARCHAR(128)` | Yes | - | - | - |
| `error_message` | `TEXT` | Yes | - | - | - |
| `provider` | `VARCHAR(32)` | No | - | - | - |
| `provider_message_id` | `VARCHAR(255)` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `module_registry` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `module_key` | `VARCHAR(64)` | No | - | Yes | - |
| `name` | `VARCHAR(128)` | No | - | - | - |
| `description` | `TEXT` | Yes | - | - | - |
| `base_url` | `VARCHAR(255)` | Yes | - | - | - |
| `status` | `VARCHAR(32)` | No | - | - | - |
| `version` | `VARCHAR(32)` | Yes | - | - | - |
| `is_enabled` | `BOOLEAN` | No | - | - | - |
| `metadata_json` | `JSONB` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `nivaran_ai_clusters` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `topic_label` | `VARCHAR(150)` | No | - | - | - |
| `keywords_json` | `JSONB` | Yes | - | - | - |
| `algorithm` | `VARCHAR(64)` | No | - | - | - |
| `sample_size` | `INTEGER` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `nivaran_ai_processing_records` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `grievance_id` | `UUID` | No | - | - | `nivaran_grievances.id` |
| `predicted_category_id` | `UUID` | Yes | - | - | `nivaran_categories.id` |
| `confidence_score` | `NUMERIC(5, 4)` | Yes | - | - | - |
| `inference_latency_ms` | `INTEGER` | Yes | - | - | - |
| `model_version` | `VARCHAR(64)` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `nivaran_approval_actions` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `approval_request_id` | `UUID` | No | - | - | `nivaran_approval_requests.id` |
| `action_by_authority_id` | `UUID` | No | - | - | `nivaran_authorities.id` |
| `action_type` | `VARCHAR(21)` | No | - | - | - |
| `decision_note` | `TEXT` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `nivaran_approval_requests` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `grievance_id` | `UUID` | No | - | - | `nivaran_grievances.id` |
| `requested_by_id` | `UUID` | No | - | - | `nivaran_authorities.id` |
| `target_authority_id` | `UUID` | No | - | - | `nivaran_authorities.id` |
| `approval_type` | `VARCHAR(64)` | No | - | - | - |
| `request_note` | `TEXT` | No | - | - | - |
| `status` | `VARCHAR(21)` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `nivaran_assignments` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `grievance_id` | `UUID` | No | - | - | `nivaran_grievances.id` |
| `authority_id` | `UUID` | No | - | - | `nivaran_authorities.id` |
| `assigned_by_id` | `UUID` | Yes | - | - | `nivaran_authorities.id` |
| `assignment_reason` | `TEXT` | Yes | - | - | - |
| `is_active` | `BOOLEAN` | No | - | - | - |
| `assigned_at` | `DATETIME` | No | - | - | - |
| `unassigned_at` | `DATETIME` | Yes | - | - | - |

### `nivaran_authorities` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `vyasa_user_id` | `UUID` | No | - | Yes | `users.id` |
| `role` | `VARCHAR(14)` | No | - | - | - |
| `name_snapshot` | `VARCHAR(150)` | No | - | - | - |
| `email_snapshot` | `VARCHAR(255)` | No | - | - | - |
| `designation` | `VARCHAR(150)` | Yes | - | - | - |
| `department` | `VARCHAR(150)` | Yes | - | - | - |
| `is_active` | `BOOLEAN` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `nivaran_categories` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `name` | `VARCHAR(100)` | No | - | Yes | - |
| `description` | `TEXT` | Yes | - | - | - |
| `routing_type` | `VARCHAR(22)` | No | - | - | - |
| `grievance_cluster_id` | `UUID` | Yes | - | - | `nivaran_grievance_clusters.id` |
| `fixed_authority_id` | `UUID` | Yes | - | - | `nivaran_authorities.id` |
| `is_active` | `BOOLEAN` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `nivaran_comments` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `grievance_id` | `UUID` | No | - | - | `nivaran_grievances.id` |
| `author_user_id` | `UUID` | No | - | - | `users.id` |
| `author_authority_id` | `UUID` | Yes | - | - | `nivaran_authorities.id` |
| `is_internal` | `BOOLEAN` | No | - | - | - |
| `comment_text` | `TEXT` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `nivaran_committee_creation_requests` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `grievance_id` | `UUID` | No | - | - | `nivaran_grievances.id` |
| `requested_by_id` | `UUID` | No | - | - | `nivaran_authorities.id` |
| `request_status` | `VARCHAR(23)` | No | - | - | - |
| `justification` | `TEXT` | No | - | - | - |
| `proposed_members_snapshot` | `JSONB` | Yes | - | - | - |
| `reviewed_by_id` | `UUID` | Yes | - | - | `nivaran_authorities.id` |
| `target_authority_id` | `UUID` | Yes | - | - | `nivaran_authorities.id` |
| `reviewed_at` | `DATETIME` | Yes | - | - | - |
| `review_remarks` | `TEXT` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `nivaran_committee_decision_records` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `poll_id` | `UUID` | No | - | Yes | `nivaran_committee_polls.id` |
| `winning_option_id` | `UUID` | Yes | - | - | `nivaran_committee_poll_options.id` |
| `decision_status` | `VARCHAR(15)` | No | - | - | - |
| `total_eligible` | `INTEGER` | No | - | - | - |
| `total_votes_cast` | `INTEGER` | No | - | - | - |
| `certified_by_chairperson_id` | `UUID` | No | - | - | `nivaran_authorities.id` |
| `certified_at` | `DATETIME` | No | - | - | - |

### `nivaran_committee_final_recommendations` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `committee_id` | `UUID` | No | - | Yes | `nivaran_committees.id` |
| `chairperson_id` | `UUID` | No | - | - | `nivaran_authorities.id` |
| `decision` | `VARCHAR(31)` | No | - | - | - |
| `consolidated_report` | `TEXT` | No | - | - | - |
| `dissent_notes` | `TEXT` | Yes | - | - | - |
| `status` | `VARCHAR(9)` | No | - | - | - |
| `submitted_at` | `DATETIME` | No | - | - | - |

### `nivaran_committee_formal_decisions` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `committee_id` | `UUID` | No | - | - | `nivaran_committees.id` |
| `title` | `VARCHAR(255)` | No | - | - | - |
| `decision_type` | `VARCHAR(50)` | No | - | - | - |
| `outcome` | `VARCHAR(100)` | No | - | - | - |
| `summary` | `TEXT` | No | - | - | - |
| `meeting_id` | `UUID` | Yes | - | - | `nivaran_committee_meetings.id` |
| `poll_id` | `UUID` | Yes | - | - | `nivaran_committee_polls.id` |
| `participating_members_snapshot` | `JSONB` | Yes | - | - | - |
| `supporting_document_url` | `VARCHAR(500)` | Yes | - | - | - |
| `recorded_by_authority_id` | `UUID` | No | - | - | `nivaran_authorities.id` |
| `recorded_at` | `DATETIME` | No | - | - | - |
| `is_final_institutional_order` | `BOOLEAN` | No | - | - | - |
| `institutional_order_ref` | `VARCHAR(100)` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `nivaran_committee_meeting_participants` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `meeting_id` | `UUID` | No | - | - | `nivaran_committee_meetings.id` |
| `user_id` | `UUID` | No | - | - | `users.id` |
| `authority_id` | `UUID` | Yes | - | - | `nivaran_authorities.id` |
| `role` | `VARCHAR(64)` | No | - | - | - |
| `joined_at` | `DATETIME` | Yes | - | - | - |
| `left_at` | `DATETIME` | Yes | - | - | - |
| `attendance_confirmed` | `BOOLEAN` | No | - | - | - |

### `nivaran_committee_meetings` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `committee_id` | `UUID` | No | - | - | `nivaran_committees.id` |
| `title` | `VARCHAR(255)` | No | - | - | - |
| `agenda` | `TEXT` | Yes | - | - | - |
| `meeting_type` | `VARCHAR(18)` | No | - | - | - |
| `scheduled_start` | `DATETIME` | No | - | - | - |
| `scheduled_end` | `DATETIME` | No | - | - | - |
| `meet_link` | `VARCHAR(500)` | Yes | - | - | - |
| `meeting_status` | `VARCHAR(9)` | No | - | - | - |
| `outcome_summary` | `TEXT` | Yes | - | - | - |
| `notes` | `TEXT` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `nivaran_committee_member_recommendations` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `committee_id` | `UUID` | No | - | - | `nivaran_committees.id` |
| `member_id` | `UUID` | No | - | - | `nivaran_committee_members.id` |
| `recommendation_type` | `VARCHAR(27)` | No | - | - | - |
| `findings` | `TEXT` | No | - | - | - |
| `recommendation_text` | `TEXT` | No | - | - | - |
| `submitted_at` | `DATETIME` | No | - | - | - |

### `nivaran_committee_members` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `committee_id` | `UUID` | No | - | - | `nivaran_committees.id` |
| `authority_id` | `UUID` | No | - | - | `nivaran_authorities.id` |
| `member_role` | `VARCHAR(11)` | No | - | - | - |
| `appointed_at` | `DATETIME` | No | - | - | - |
| `is_active` | `BOOLEAN` | No | - | - | - |

### `nivaran_committee_messages` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `committee_id` | `UUID` | No | - | - | `nivaran_committees.id` |
| `sender_authority_id` | `UUID` | No | - | - | `nivaran_authorities.id` |
| `message_text` | `TEXT` | No | - | - | - |
| `message_type` | `VARCHAR(7)` | No | - | - | - |
| `attachment_url` | `VARCHAR(500)` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `nivaran_committee_poll_options` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `poll_id` | `UUID` | No | - | - | `nivaran_committee_polls.id` |
| `option_key` | `VARCHAR(64)` | No | - | - | - |
| `option_text` | `VARCHAR(255)` | No | - | - | - |
| `display_order` | `INTEGER` | No | - | - | - |

### `nivaran_committee_poll_voters` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `poll_id` | `UUID` | No | - | - | `nivaran_committee_polls.id` |
| `member_id` | `UUID` | No | - | - | `nivaran_committee_members.id` |
| `has_voted` | `BOOLEAN` | No | - | - | - |
| `voted_at` | `DATETIME` | Yes | - | - | - |

### `nivaran_committee_poll_votes` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `poll_id` | `UUID` | No | - | - | `nivaran_committee_polls.id` |
| `option_id` | `UUID` | No | - | - | `nivaran_committee_poll_options.id` |
| `voter_member_id` | `UUID` | No | - | - | `nivaran_committee_members.id` |
| `vote_hash` | `VARCHAR(64)` | No | - | - | - |
| `cast_at` | `DATETIME` | No | - | - | - |

### `nivaran_committee_polls` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `committee_id` | `UUID` | No | - | - | `nivaran_committees.id` |
| `title` | `VARCHAR(255)` | No | - | - | - |
| `description` | `TEXT` | No | - | - | - |
| `voting_policy` | `VARCHAR(15)` | No | - | - | - |
| `status` | `VARCHAR(9)` | No | - | - | - |
| `quorum_required` | `INTEGER` | No | - | - | - |
| `closing_time` | `DATETIME` | Yes | - | - | - |
| `results_visibility` | `VARCHAR(50)` | No | - | - | - |
| `launched_at` | `DATETIME` | No | - | - | - |
| `closed_at` | `DATETIME` | Yes | - | - | - |

### `nivaran_committees` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `grievance_id` | `UUID` | No | - | - | `nivaran_grievances.id` |
| `creation_request_id` | `UUID` | Yes | - | - | `nivaran_committee_creation_requests.id` |
| `committee_name` | `VARCHAR(200)` | No | - | - | - |
| `terms_of_reference` | `TEXT` | Yes | - | - | - |
| `chairperson_id` | `UUID` | No | - | - | `nivaran_authorities.id` |
| `status` | `VARCHAR(9)` | No | - | - | - |
| `chartered_at` | `DATETIME` | No | - | - | - |
| `disbanded_at` | `DATETIME` | Yes | - | - | - |
| `dissolution_reason` | `TEXT` | Yes | - | - | - |
| `dissolved_by_id` | `UUID` | Yes | - | - | `nivaran_authorities.id` |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `nivaran_dean_reopen_reviews` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `grievance_id` | `UUID` | No | - | - | `nivaran_grievances.id` |
| `requested_by_user_id` | `UUID` | No | - | - | `users.id` |
| `dean_authority_id` | `UUID` | Yes | - | - | `nivaran_authorities.id` |
| `status` | `VARCHAR(23)` | No | - | - | - |
| `decision_type` | `VARCHAR(28)` | Yes | - | - | - |
| `applicant_justification` | `TEXT` | No | - | - | - |
| `dean_adjudication_text` | `TEXT` | Yes | - | - | - |
| `reviewed_at` | `DATETIME` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `nivaran_digital_signatures` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `key_version_id` | `UUID` | No | - | - | `nivaran_signing_key_versions.id` |
| `signer_user_id` | `UUID` | No | - | - | `users.id` |
| `signer_authority_id` | `UUID` | No | - | - | `nivaran_authorities.id` |
| `entity_type` | `VARCHAR(30)` | No | - | - | - |
| `entity_id` | `UUID` | No | - | - | - |
| `payload_sha256` | `VARCHAR(64)` | No | - | - | - |
| `signature_base64` | `TEXT` | No | - | - | - |
| `signed_at` | `DATETIME` | No | - | - | - |

### `nivaran_document_requests` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `grievance_id` | `UUID` | No | - | - | `nivaran_grievances.id` |
| `requested_by_id` | `UUID` | No | - | - | `nivaran_authorities.id` |
| `request_group_id` | `UUID` | No | - | - | - |
| `document_name` | `VARCHAR(255)` | No | - | - | - |
| `description` | `TEXT` | Yes | - | - | - |
| `due_date` | `DATETIME` | Yes | - | - | - |
| `status` | `VARCHAR(9)` | No | - | - | - |
| `submitted_at` | `DATETIME` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `nivaran_documents` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `grievance_id` | `UUID` | No | - | - | `nivaran_grievances.id` |
| `uploaded_by_vyasa_user_id` | `UUID` | No | - | - | `users.id` |
| `file_name` | `VARCHAR(255)` | No | - | - | - |
| `file_path` | `VARCHAR(1000)` | No | - | - | - |
| `mime_type` | `VARCHAR(100)` | No | - | - | - |
| `file_size` | `BIGINT` | No | - | - | - |
| `document_type` | `VARCHAR(50)` | Yes | - | - | - |
| `storage_key` | `VARCHAR(500)` | Yes | - | - | - |
| `content_hash` | `VARCHAR(64)` | Yes | - | - | - |
| `version` | `INTEGER` | No | - | - | - |
| `ocr_status` | `VARCHAR(32)` | No | - | - | - |
| `extracted_text` | `TEXT` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `nivaran_efile_documents` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `efile_id` | `UUID` | No | - | - | `nivaran_efiles.id` |
| `document_id` | `UUID` | No | - | - | `nivaran_documents.id` |
| `document_sha256_snapshot` | `VARCHAR(64)` | No | - | - | - |
| `section_order` | `INTEGER` | No | - | - | - |

### `nivaran_efiles` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `e_file_number` | `VARCHAR(64)` | No | - | Yes | - |
| `grievance_id` | `UUID` | No | - | Yes | `nivaran_grievances.id` |
| `applicant_vyasa_user_id` | `UUID` | No | - | - | `users.id` |
| `student_record_id` | `UUID` | Yes | - | - | `nivaran_student_master_records.id` |
| `status` | `VARCHAR(9)` | No | - | - | - |
| `file_path` | `VARCHAR(1000)` | Yes | - | - | - |
| `content_hash` | `VARCHAR(64)` | Yes | - | - | - |
| `page_count` | `INTEGER` | No | - | - | - |
| `is_sealed` | `BOOLEAN` | No | - | - | - |
| `sealed_at` | `DATETIME` | Yes | - | - | - |
| `sealed_by_authority_id` | `UUID` | Yes | - | - | `nivaran_authorities.id` |
| `created_at` | `DATETIME` | No | - | - | - |

### `nivaran_escalations` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `grievance_id` | `UUID` | No | - | - | `nivaran_grievances.id` |
| `escalated_by_id` | `UUID` | No | - | - | `nivaran_authorities.id` |
| `target_role` | `VARCHAR(32)` | No | - | - | - |
| `escalation_reason` | `TEXT` | No | - | - | - |
| `is_resolved` | `BOOLEAN` | No | - | - | - |
| `resolved_at` | `DATETIME` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `nivaran_forwarding_confirmations` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `grievance_id` | `UUID` | No | - | - | `nivaran_grievances.id` |
| `forwarded_by_authority_id` | `UUID` | No | - | - | `nivaran_authorities.id` |
| `forwarded_to_authority_id` | `UUID` | No | - | - | `nivaran_authorities.id` |
| `jurisdiction_verified` | `BOOLEAN` | No | - | - | - |
| `evidence_reviewed` | `BOOLEAN` | No | - | - | - |
| `prior_actions_checked` | `BOOLEAN` | No | - | - | - |
| `identity_confirmed` | `BOOLEAN` | No | - | - | - |
| `urgency_assessed` | `BOOLEAN` | No | - | - | - |
| `conflict_of_interest_cleared` | `BOOLEAN` | No | - | - | - |
| `justification_reason` | `TEXT` | No | - | - | - |
| `actions_taken_summary` | `TEXT` | No | - | - | - |
| `expected_outcome` | `TEXT` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `nivaran_grievance_clusters` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `cluster_number` | `INTEGER` | No | - | Yes | - |
| `name` | `VARCHAR(150)` | No | - | - | - |
| `description` | `TEXT` | Yes | - | - | - |
| `associate_dean_id` | `UUID` | Yes | - | Yes | `nivaran_authorities.id` |
| `is_active` | `BOOLEAN` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `nivaran_grievance_feedback` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `grievance_id` | `UUID` | No | - | Yes | `nivaran_grievances.id` |
| `rating` | `INTEGER` | No | - | - | - |
| `timeliness_rating` | `INTEGER` | No | - | - | - |
| `fairness_rating` | `INTEGER` | No | - | - | - |
| `feedback_text` | `TEXT` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `nivaran_grievance_status_history` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `grievance_id` | `UUID` | No | - | - | `nivaran_grievances.id` |
| `from_status` | `VARCHAR(32)` | Yes | - | - | - |
| `to_status` | `VARCHAR(32)` | No | - | - | - |
| `actor_user_id` | `UUID` | Yes | - | - | `users.id` |
| `actor_authority_id` | `UUID` | Yes | - | - | `nivaran_authorities.id` |
| `actor_type` | `VARCHAR(6)` | No | - | - | - |
| `remarks` | `TEXT` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `nivaran_grievances` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `grievance_id` | `VARCHAR(30)` | No | - | Yes | - |
| `applicant_vyasa_user_id` | `UUID` | No | - | - | `users.id` |
| `student_record_id` | `UUID` | No | - | - | `nivaran_student_master_records.id` |
| `subject_id` | `UUID` | No | - | - | `nivaran_subjects.id` |
| `category_id` | `UUID` | No | - | - | `nivaran_categories.id` |
| `final_category_id` | `UUID` | Yes | - | - | `nivaran_categories.id` |
| `status` | `VARCHAR(20)` | No | - | - | - |
| `priority` | `VARCHAR(8)` | No | - | - | - |
| `title` | `VARCHAR(255)` | No | - | - | - |
| `description` | `TEXT` | No | - | - | - |
| `assigned_authority_id` | `UUID` | Yes | - | - | `nivaran_authorities.id` |
| `resolved_by_authority_id` | `UUID` | Yes | - | - | `nivaran_authorities.id` |
| `resolved_at` | `DATETIME` | Yes | - | - | - |
| `resolution_summary` | `TEXT` | Yes | - | - | - |
| `closed_by_authority_id` | `UUID` | Yes | - | - | `nivaran_authorities.id` |
| `closed_at` | `DATETIME` | Yes | - | - | - |
| `reopen_count` | `INTEGER` | No | - | - | - |
| `previous_cycle_status` | `VARCHAR(32)` | Yes | - | - | - |
| `previous_resolution_summary` | `TEXT` | Yes | - | - | - |
| `previous_resolved_by_id` | `UUID` | Yes | - | - | `nivaran_authorities.id` |
| `previous_resolved_at` | `DATETIME` | Yes | - | - | - |
| `previous_closed_by_id` | `UUID` | Yes | - | - | `nivaran_authorities.id` |
| `previous_closed_at` | `DATETIME` | Yes | - | - | - |
| `category_reviewed` | `BOOLEAN` | No | - | - | - |
| `category_overridden` | `BOOLEAN` | No | - | - | - |
| `category_override_reason` | `TEXT` | Yes | - | - | - |
| `ai_suggested_category_id` | `UUID` | Yes | - | - | `nivaran_categories.id` |
| `ai_confidence` | `NUMERIC(5, 4)` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `nivaran_signing_challenges` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `authority_id` | `UUID` | No | - | - | `nivaran_authorities.id` |
| `challenge_nonce` | `VARCHAR(64)` | No | - | Yes | - |
| `purpose` | `VARCHAR(64)` | No | - | - | - |
| `expires_at` | `DATETIME` | No | - | - | - |
| `is_consumed` | `BOOLEAN` | No | - | - | - |
| `consumed_at` | `DATETIME` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `nivaran_signing_key_versions` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `key_id` | `VARCHAR(100)` | No | - | Yes | - |
| `algorithm` | `VARCHAR(50)` | No | - | - | - |
| `public_key_pem` | `TEXT` | No | - | - | - |
| `private_key_reference` | `VARCHAR(255)` | No | - | - | - |
| `fingerprint` | `VARCHAR(64)` | No | - | - | - |
| `status` | `VARCHAR(7)` | No | - | - | - |
| `activated_at` | `DATETIME` | Yes | - | - | - |
| `retired_at` | `DATETIME` | Yes | - | - | - |
| `revoked_at` | `DATETIME` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `nivaran_student_master_records` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `student_vyasa_user_id` | `UUID` | No | - | - | `users.id` |
| `record_number` | `VARCHAR(64)` | No | - | Yes | - |
| `registration_number_snapshot` | `VARCHAR(100)` | Yes | - | - | - |
| `enrollment_number_snapshot` | `VARCHAR(100)` | Yes | - | - | - |
| `full_name_snapshot` | `VARCHAR(150)` | No | - | - | - |
| `email_snapshot` | `VARCHAR(255)` | No | - | - | - |
| `mobile_snapshot` | `VARCHAR(20)` | Yes | - | - | - |
| `subject_id` | `UUID` | No | - | - | `nivaran_subjects.id` |
| `status` | `VARCHAR(8)` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `nivaran_subject_clusters` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `cluster_number` | `INTEGER` | No | - | Yes | - |
| `name` | `VARCHAR(150)` | No | - | - | - |
| `description` | `TEXT` | Yes | - | - | - |
| `assistant_dean_id` | `UUID` | Yes | - | Yes | `nivaran_authorities.id` |
| `is_active` | `BOOLEAN` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `nivaran_subjects` (Atharva Veda — NIVARAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `subject_cluster_id` | `UUID` | No | - | - | `nivaran_subject_clusters.id` |
| `name` | `VARCHAR(150)` | No | - | Yes | - |
| `code` | `VARCHAR(50)` | Yes | - | - | - |
| `is_active` | `BOOLEAN` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `notification_deliveries` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `notification_id` | `UUID` | No | - | - | `notifications.id` |
| `channel` | `VARCHAR(32)` | No | - | - | - |
| `status` | `VARCHAR(32)` | No | - | - | - |
| `attempt_count` | `INTEGER` | No | - | - | - |
| `last_attempt_at` | `DATETIME` | No | - | - | - |
| `error_message` | `TEXT` | Yes | - | - | - |
| `recipient_destination` | `VARCHAR(255)` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `notification_preferences` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `user_id` | `UUID` | No | - | - | `users.id` |
| `source_pillar` | `VARCHAR(64)` | No | - | - | - |
| `event_type` | `VARCHAR(100)` | No | - | - | - |
| `in_app_enabled` | `BOOLEAN` | No | - | - | - |
| `email_enabled` | `BOOLEAN` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `notification_templates` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `source_pillar` | `VARCHAR(64)` | No | - | - | - |
| `event_type` | `VARCHAR(100)` | No | - | - | - |
| `title_template` | `VARCHAR(255)` | No | - | - | - |
| `body_template` | `TEXT` | No | - | - | - |
| `action_route_template` | `VARCHAR(500)` | Yes | - | - | - |
| `default_priority` | `VARCHAR(32)` | No | - | - | - |
| `is_action_required` | `BOOLEAN` | No | - | - | - |
| `is_enabled` | `BOOLEAN` | No | - | - | - |
| `version` | `INTEGER` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `notifications` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `user_id` | `UUID` | No | - | - | `users.id` |
| `source_pillar` | `VARCHAR(64)` | No | - | - | - |
| `event_type` | `VARCHAR(100)` | Yes | - | - | - |
| `event_id` | `VARCHAR(100)` | Yes | - | - | - |
| `title` | `VARCHAR(255)` | No | - | - | - |
| `message` | `TEXT` | No | - | - | - |
| `type` | `VARCHAR(64)` | No | - | - | - |
| `priority` | `VARCHAR(32)` | No | - | - | - |
| `action_route` | `VARCHAR(500)` | Yes | - | - | - |
| `action_required` | `BOOLEAN` | No | - | - | - |
| `entity_type` | `VARCHAR(64)` | Yes | - | - | - |
| `entity_id` | `VARCHAR(100)` | Yes | - | - | - |
| `is_read` | `BOOLEAN` | No | - | - | - |
| `read_at` | `DATETIME` | Yes | - | - | - |
| `expires_at` | `DATETIME` | Yes | - | - | - |
| `metadata_json` | `JSONB` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `permissions` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `name` | `VARCHAR(64)` | No | - | Yes | - |
| `description` | `VARCHAR(255)` | Yes | - | - | - |
| `resource` | `VARCHAR(64)` | No | - | - | - |
| `action` | `VARCHAR(64)` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `phd_admission_chunks` (Ph.D. Admission RAG (Legacy / Hybrid))

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `document_id` | `UUID` | No | - | - | `phd_admission_documents.id` |
| `chunk_index` | `INTEGER` | No | - | - | - |
| `doc_type` | `VARCHAR(50)` | No | - | - | - |
| `document_title` | `VARCHAR(255)` | No | - | - | - |
| `source_filename` | `VARCHAR(255)` | No | - | - | - |
| `academic_session` | `VARCHAR(50)` | Yes | - | - | - |
| `page_number` | `INTEGER` | Yes | - | - | - |
| `slide_number` | `INTEGER` | Yes | - | - | - |
| `section_heading` | `VARCHAR(255)` | Yes | - | - | - |
| `chunk_text` | `TEXT` | No | - | - | - |
| `token_count` | `INTEGER` | No | - | - | - |
| `checksum_sha256` | `VARCHAR(64)` | No | - | - | - |
| `embedding` | `JSON` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `phd_admission_documents` (Ph.D. Admission RAG (Legacy / Hybrid))

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `filename` | `VARCHAR(255)` | No | - | Yes | - |
| `title` | `VARCHAR(255)` | No | - | - | - |
| `doc_type` | `VARCHAR(50)` | No | - | - | - |
| `academic_session` | `VARCHAR(50)` | Yes | - | - | - |
| `file_size_bytes` | `INTEGER` | No | - | - | - |
| `checksum_sha256` | `VARCHAR(64)` | No | - | - | - |
| `total_pages_or_slides` | `INTEGER` | No | - | - | - |
| `processing_status` | `VARCHAR(50)` | No | - | - | - |
| `extraction_notes` | `TEXT` | Yes | - | - | - |
| `is_active` | `BOOLEAN` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `public_daily_visits` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `visitor_id` | `UUID` | No | - | - | `public_visitors.id` |
| `visit_date` | `DATE` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `public_visitors` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `visitor_token` | `VARCHAR(64)` | No | - | Yes | - |
| `first_seen_at` | `DATETIME` | No | - | - | - |
| `last_seen_at` | `DATETIME` | No | - | - | - |
| `total_visits` | `INTEGER` | No | - | - | - |

### `role_permissions` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `role_id` | `UUID` | No | PK | - | `roles.id` |
| `permission_id` | `UUID` | No | PK | - | `permissions.id` |
| `assigned_at` | `DATETIME` | No | - | - | - |

### `roles` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `name` | `VARCHAR(64)` | No | - | Yes | - |
| `description` | `VARCHAR(255)` | Yes | - | - | - |
| `is_system` | `BOOLEAN` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `sama_cam_ai_projects` (Sama Veda — SAMIKSHA)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `legacy_project_id` | `INTEGER` | Yes | - | Yes | - |
| `category` | `VARCHAR(50)` | No | - | - | - |
| `domain` | `VARCHAR(100)` | No | - | - | - |
| `title` | `TEXT` | No | - | - | - |
| `funding_amount_inr` | `NUMERIC(14, 2)` | Yes | - | - | - |
| `funding_display` | `VARCHAR(100)` | Yes | - | - | - |
| `status` | `VARCHAR(50)` | No | - | - | - |
| `principal_investigators` | `JSONB` | No | - | - | - |
| `co_investigators` | `JSONB` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `sama_certificate_approvals` (Sama Veda — SAMIKSHA)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `certificate_id` | `UUID` | No | - | - | `sama_felicitation_certificates.id` |
| `authority_type` | `VARCHAR(50)` | No | - | - | - |
| `signatory_id` | `UUID` | Yes | - | - | `sama_certificate_signatories.id` |
| `signatory_name_snapshot` | `VARCHAR(255)` | No | - | - | - |
| `designation_snapshot` | `VARCHAR(255)` | No | - | - | - |
| `signature_image_path_snapshot` | `VARCHAR(500)` | Yes | - | - | - |
| `signature_asset_version_snapshot` | `INTEGER` | Yes | - | - | - |
| `status` | `VARCHAR(50)` | No | - | - | - |
| `remarks` | `TEXT` | Yes | - | - | - |
| `decided_by_user_id` | `UUID` | Yes | - | - | `users.id` |
| `decided_at` | `DATETIME` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `sama_certificate_authors` (Sama Veda — SAMIKSHA)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `certificate_id` | `UUID` | No | - | - | `sama_felicitation_certificates.id` |
| `researcher_id` | `UUID` | Yes | - | - | `sama_research_authors.id` |
| `author_name_snapshot` | `VARCHAR(255)` | No | - | - | - |
| `academic_title_snapshot` | `VARCHAR(50)` | Yes | - | - | - |
| `scopus_id_snapshot` | `VARCHAR(50)` | Yes | - | - | - |
| `affiliation_snapshot` | `VARCHAR(255)` | Yes | - | - | - |
| `department_snapshot` | `VARCHAR(255)` | Yes | - | - | - |
| `designation_snapshot` | `VARCHAR(255)` | Yes | - | - | - |
| `author_order` | `INTEGER` | No | - | - | - |
| `author_role` | `VARCHAR(50)` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `sama_certificate_signatories` (Sama Veda — SAMIKSHA)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `authority_type` | `VARCHAR(50)` | No | - | - | - |
| `signatory_name` | `VARCHAR(255)` | No | - | - | - |
| `designation` | `VARCHAR(255)` | No | - | - | - |
| `department` | `VARCHAR(255)` | Yes | - | - | - |
| `signature_image_path` | `VARCHAR(500)` | Yes | - | - | - |
| `signature_asset_version` | `INTEGER` | No | - | - | - |
| `is_active` | `BOOLEAN` | No | - | - | - |
| `effective_date` | `DATETIME` | Yes | - | - | - |
| `deleted_at` | `DATETIME` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `sama_certificate_templates` (Sama Veda — SAMIKSHA)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `code` | `VARCHAR(50)` | No | - | Yes | - |
| `name` | `VARCHAR(255)` | No | - | - | - |
| `description` | `TEXT` | Yes | - | - | - |
| `certificate_type` | `VARCHAR(50)` | No | - | - | - |
| `orientation` | `VARCHAR(20)` | No | - | - | - |
| `config` | `JSONB` | No | - | - | - |
| `is_active` | `BOOLEAN` | No | - | - | - |
| `is_default` | `BOOLEAN` | No | - | - | - |
| `version` | `INTEGER` | No | - | - | - |
| `created_by_user_id` | `UUID` | Yes | - | - | `users.id` |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `sama_certificate_verification_events` (Sama Veda — SAMIKSHA)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `certificate_id` | `UUID` | No | - | - | `sama_felicitation_certificates.id` |
| `verification_source` | `VARCHAR(50)` | No | - | - | - |
| `ip_address` | `VARCHAR(45)` | Yes | - | - | - |
| `user_agent` | `VARCHAR(500)` | Yes | - | - | - |
| `verified_at` | `DATETIME` | No | - | - | - |

### `sama_felicitation_certificates` (Sama Veda — SAMIKSHA)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `certificate_number` | `VARCHAR(100)` | No | - | Yes | - |
| `certificate_type` | `VARCHAR(50)` | No | - | - | - |
| `status` | `VARCHAR(50)` | No | - | - | - |
| `template_id` | `UUID` | Yes | - | - | `sama_certificate_templates.id` |
| `template_version` | `INTEGER` | No | - | - | - |
| `title` | `VARCHAR(255)` | No | - | - | - |
| `presentation_statement` | `TEXT` | Yes | - | - | - |
| `research_contribution_statement` | `TEXT` | Yes | - | - | - |
| `research_title` | `TEXT` | Yes | - | - | - |
| `congratulatory_statement` | `TEXT` | Yes | - | - | - |
| `publication_details` | `JSONB` | Yes | - | - | - |
| `verification_token` | `VARCHAR(64)` | No | - | Yes | - |
| `bulletin_id` | `UUID` | Yes | - | - | `sama_research_bulletins.id` |
| `bulletin_volume_snapshot` | `INTEGER` | Yes | - | - | - |
| `bulletin_issue_snapshot` | `INTEGER` | Yes | - | - | - |
| `bulletin_period_snapshot` | `VARCHAR(100)` | Yes | - | - | - |
| `author_id` | `UUID` | Yes | - | - | `sama_research_authors.id` |
| `publication_id` | `UUID` | Yes | - | - | `sama_research_publications.id` |
| `file_storage_path` | `VARCHAR(500)` | Yes | - | - | - |
| `checksum_sha256` | `VARCHAR(64)` | Yes | - | - | - |
| `download_count` | `INTEGER` | No | - | - | - |
| `issued_at` | `DATETIME` | No | - | - | - |
| `approved_at` | `DATETIME` | Yes | - | - | - |
| `scheduled_issue_date` | `DATE` | Yes | - | - | - |
| `activated_at` | `DATETIME` | Yes | - | - | - |
| `created_by_user_id` | `UUID` | Yes | - | - | `users.id` |
| `is_revoked` | `BOOLEAN` | No | - | - | - |
| `revoked_at` | `DATETIME` | Yes | - | - | - |
| `revocation_reason` | `TEXT` | Yes | - | - | - |
| `rejection_reason` | `TEXT` | Yes | - | - | - |
| `reissued_from_id` | `UUID` | Yes | - | - | `sama_felicitation_certificates.id` |
| `reissued_reason` | `TEXT` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `sama_fellowship_schemes` (Sama Veda — SAMIKSHA)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `scheme_code` | `VARCHAR(50)` | No | - | Yes | - |
| `scheme_name` | `VARCHAR(255)` | No | - | - | - |
| `active_scholars_count` | `INTEGER` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `sama_import_batches` (Sama Veda — SAMIKSHA)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `batch_number` | `VARCHAR(100)` | No | - | Yes | - |
| `entity_type` | `VARCHAR(50)` | No | - | - | - |
| `source_filename` | `VARCHAR(255)` | No | - | - | - |
| `file_format` | `VARCHAR(20)` | No | - | - | - |
| `mode` | `VARCHAR(20)` | No | - | - | - |
| `status` | `VARCHAR(32)` | No | - | - | - |
| `total_rows` | `INTEGER` | No | - | - | - |
| `created_count` | `INTEGER` | No | - | - | - |
| `updated_count` | `INTEGER` | No | - | - | - |
| `skipped_count` | `INTEGER` | No | - | - | - |
| `failed_count` | `INTEGER` | No | - | - | - |
| `review_count` | `INTEGER` | No | - | - | - |
| `error_summary` | `JSONB` | Yes | - | - | - |
| `reconciliation_report` | `JSONB` | Yes | - | - | - |
| `imported_by_id` | `UUID` | Yes | - | - | `users.id` |
| `executed_at` | `DATETIME` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `sama_legacy_certificate_registry` (Sama Veda — SAMIKSHA)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `certificate_number` | `VARCHAR(100)` | No | - | - | - |
| `recipient_name` | `VARCHAR(255)` | No | - | - | - |
| `research_title` | `TEXT` | Yes | - | - | - |
| `certificate_type` | `VARCHAR(50)` | No | - | - | - |
| `issue_reference` | `VARCHAR(255)` | Yes | - | - | - |
| `sanction_amount` | `VARCHAR(50)` | Yes | - | - | - |
| `verification_token` | `VARCHAR(100)` | No | - | Yes | - |
| `source_pdf_reference` | `VARCHAR(500)` | Yes | - | - | - |
| `source_sha256` | `VARCHAR(64)` | Yes | - | - | - |
| `is_legacy` | `BOOLEAN` | No | - | - | - |
| `is_revoked` | `BOOLEAN` | No | - | - | - |
| `revoked_at` | `DATETIME` | Yes | - | - | - |
| `revocation_reason` | `TEXT` | Yes | - | - | - |
| `recovery_source` | `VARCHAR(100)` | No | - | - | - |
| `recovery_metadata` | `JSONB` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `sama_publication_authors` (Sama Veda — SAMIKSHA)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `publication_id` | `UUID` | No | - | - | `sama_research_publications.id` |
| `author_id` | `UUID` | No | - | - | `sama_research_authors.id` |
| `author_order` | `INTEGER` | No | - | - | - |
| `is_corresponding` | `BOOLEAN` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `sama_research_authors` (Sama Veda — SAMIKSHA)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `scopus_id` | `VARCHAR(50)` | Yes | - | - | - |
| `full_name` | `VARCHAR(255)` | No | - | - | - |
| `department` | `VARCHAR(255)` | Yes | - | - | - |
| `institutional_affiliation` | `VARCHAR(255)` | No | - | - | - |
| `user_id` | `UUID` | Yes | - | - | `users.id` |
| `is_verified` | `BOOLEAN` | No | - | - | - |
| `verification_notes` | `TEXT` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `sama_research_bulletins` (Sama Veda — SAMIKSHA)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `volume_number` | `INTEGER` | No | - | - | - |
| `issue_number` | `INTEGER` | No | - | - | - |
| `title` | `VARCHAR(255)` | No | - | - | - |
| `publication_period` | `VARCHAR(100)` | No | - | - | - |
| `file_path` | `VARCHAR(500)` | No | - | - | - |
| `file_size_bytes` | `BIGINT` | No | - | - | - |
| `checksum_sha256` | `VARCHAR(64)` | Yes | - | - | - |
| `publication_count` | `INTEGER` | No | - | - | - |
| `is_active` | `BOOLEAN` | No | - | - | - |
| `status` | `VARCHAR(32)` | No | - | - | - |
| `published_at` | `DATETIME` | Yes | - | - | - |
| `archived_at` | `DATETIME` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `sama_research_publications` (Sama Veda — SAMIKSHA)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `bulletin_id` | `UUID` | No | - | - | `sama_research_bulletins.id` |
| `serial_no` | `INTEGER` | No | - | - | - |
| `slug` | `VARCHAR(100)` | No | - | Yes | - |
| `title` | `TEXT` | No | - | - | - |
| `source_journal` | `VARCHAR(500)` | No | - | - | - |
| `category` | `VARCHAR(100)` | No | - | - | - |
| `doi` | `VARCHAR(255)` | Yes | - | - | - |
| `author_display` | `TEXT` | No | - | - | - |
| `authors_complete` | `BOOLEAN` | No | - | - | - |
| `status` | `VARCHAR(32)` | No | - | - | - |
| `abstract` | `TEXT` | Yes | - | - | - |
| `external_url` | `VARCHAR(500)` | Yes | - | - | - |
| `is_featured` | `BOOLEAN` | No | - | - | - |
| `published_at` | `DATETIME` | Yes | - | - | - |
| `archived_at` | `DATETIME` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `sama_researcher_spotlights` (Sama Veda — SAMIKSHA)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `author_id` | `UUID` | Yes | - | - | `sama_research_authors.id` |
| `headline` | `VARCHAR(255)` | No | - | - | - |
| `summary` | `TEXT` | No | - | - | - |
| `media_type` | `VARCHAR(32)` | No | - | - | - |
| `media_url` | `VARCHAR(500)` | No | - | - | - |
| `video_embed_url` | `VARCHAR(500)` | Yes | - | - | - |
| `display_order` | `INTEGER` | No | - | - | - |
| `is_active` | `BOOLEAN` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `system_settings` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `key` | `VARCHAR(100)` | No | PK | - | - |
| `value` | `TEXT` | No | - | - | - |
| `data_type` | `VARCHAR(32)` | No | - | - | - |
| `description` | `VARCHAR(255)` | Yes | - | - | - |
| `is_public` | `BOOLEAN` | No | - | - | - |
| `updated_by` | `UUID` | Yes | - | - | `users.id` |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `two_factor_attempts` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `user_identifier` | `VARCHAR(255)` | No | - | - | - |
| `ip_address` | `VARCHAR(100)` | Yes | - | - | - |
| `success` | `BOOLEAN` | No | - | - | - |
| `attempted_at` | `DATETIME` | No | - | - | - |

### `two_factor_recovery_codes` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `user_id` | `UUID` | No | - | - | `users.id` |
| `code_hash` | `VARCHAR(255)` | No | - | - | - |
| `used_at` | `DATETIME` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `user_roles` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `user_id` | `UUID` | No | PK | - | `users.id` |
| `role_id` | `UUID` | No | PK | - | `roles.id` |
| `assigned_at` | `DATETIME` | No | - | - | - |

### `user_two_factor_auth` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `user_id` | `UUID` | No | - | Yes | `users.id` |
| `totp_secret_encrypted` | `TEXT` | No | - | - | - |
| `is_enabled` | `BOOLEAN` | No | - | - | - |
| `enabled_at` | `DATETIME` | Yes | - | - | - |
| `last_verified_at` | `DATETIME` | Yes | - | - | - |
| `last_verified_code_hash` | `VARCHAR(64)` | Yes | - | - | - |
| `last_verified_timestep` | `BIGINT` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `users` (Core Platform & Shared Infrastructure)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `email` | `VARCHAR(255)` | No | - | Yes | - |
| `password_hash` | `VARCHAR(255)` | Yes | - | - | - |
| `first_name` | `VARCHAR(100)` | No | - | - | - |
| `last_name` | `VARCHAR(100)` | No | - | - | - |
| `phone` | `VARCHAR(20)` | Yes | - | - | - |
| `is_active` | `BOOLEAN` | No | - | - | - |
| `is_verified` | `BOOLEAN` | No | - | - | - |
| `must_change_password` | `BOOLEAN` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `yajur_anudaan_annual_limit_policies` (Yajur Veda — ANUDAAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `academic_or_calendar_year` | `VARCHAR(20)` | No | - | - | - |
| `quartile` | `VARCHAR(10)` | No | - | - | - |
| `maximum_claims` | `INTEGER` | No | - | - | - |
| `counting_basis` | `VARCHAR(50)` | Yes | - | - | - |
| `effective_from` | `DATE` | No | - | - | - |
| `effective_until` | `DATE` | Yes | - | - | - |
| `is_active` | `BOOLEAN` | No | - | - | - |
| `policy_reference` | `VARCHAR(255)` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `yajur_anudaan_applications` (Yajur Veda — ANUDAAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `application_number` | `VARCHAR(32)` | No | - | Yes | - |
| `applicant_user_id` | `UUID` | Yes | - | - | `users.id` |
| `applicant_category` | `VARCHAR(14)` | No | - | - | - |
| `full_name` | `VARCHAR(255)` | No | - | - | - |
| `institutional_id` | `VARCHAR(100)` | No | - | - | - |
| `designation` | `VARCHAR(150)` | No | - | - | - |
| `department_id` | `UUID` | Yes | - | - | - |
| `department_name` | `VARCHAR(255)` | No | - | - | - |
| `supervisor_name` | `VARCHAR(255)` | Yes | - | - | - |
| `mobile_number` | `VARCHAR(20)` | No | - | - | - |
| `scopus_author_id` | `VARCHAR(50)` | Yes | - | - | - |
| `scopus_profile_url` | `VARCHAR(500)` | Yes | - | - | - |
| `status` | `VARCHAR(20)` | No | - | - | - |
| `form_metadata` | `JSONB` | No | - | - | - |
| `submitted_at` | `DATETIME` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `yajur_anudaan_bank_account_holders` (Yajur Veda — ANUDAAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `person_id` | `UUID` | No | - | - | `yajur_anudaan_people.id` |
| `bank_account_id` | `UUID` | No | - | - | `yajur_anudaan_bank_accounts.id` |
| `ownership_verification_status` | `VARCHAR(10)` | No | - | - | - |
| `ownership_verified_by_id` | `UUID` | Yes | - | - | `users.id` |
| `ownership_verified_at` | `DATETIME` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `yajur_anudaan_bank_accounts` (Yajur Veda — ANUDAAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `account_holder_name` | `VARCHAR(255)` | No | - | - | - |
| `bank_name` | `VARCHAR(255)` | No | - | - | - |
| `account_number_encrypted` | `TEXT` | No | - | - | - |
| `account_number_last4` | `VARCHAR(4)` | No | - | - | - |
| `ifsc_code` | `VARCHAR(11)` | No | - | - | - |
| `branch_name` | `VARCHAR(255)` | No | - | - | - |
| `account_type` | `VARCHAR(7)` | No | - | - | - |
| `pan_number_encrypted` | `TEXT` | Yes | - | - | - |
| `bank_mobile_number` | `VARCHAR(20)` | Yes | - | - | - |
| `proof_document_storage_key` | `VARCHAR(500)` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `yajur_anudaan_declarations` (Yajur Veda — ANUDAAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `application_id` | `UUID` | No | - | - | `yajur_anudaan_applications.id` |
| `declaration_type` | `VARCHAR(100)` | No | - | - | - |
| `accepted` | `BOOLEAN` | No | - | - | - |
| `accepted_at` | `DATETIME` | Yes | - | - | - |
| `accepted_by_identifier` | `VARCHAR(255)` | Yes | - | - | - |
| `declaration_version` | `VARCHAR(20)` | No | - | - | - |
| `declaration_text_snapshot` | `TEXT` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `yajur_anudaan_disbursements` (Yajur Veda — ANUDAAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `application_id` | `UUID` | No | - | - | `yajur_anudaan_applications.id` |
| `author_id` | `UUID` | Yes | - | - | `yajur_anudaan_publication_authors.id` |
| `disbursement_reference` | `VARCHAR(100)` | No | - | - | - |
| `amount` | `NUMERIC(12, 2)` | No | - | - | - |
| `disbursement_date` | `DATE` | No | - | - | - |
| `academic_year` | `VARCHAR(20)` | No | - | - | - |
| `payment_method` | `VARCHAR(50)` | No | - | - | - |
| `verification_status` | `VARCHAR(30)` | No | - | - | - |
| `reversal_reason` | `TEXT` | Yes | - | - | - |
| `notes` | `TEXT` | Yes | - | - | - |
| `recorded_by_id` | `UUID` | Yes | - | - | `users.id` |
| `verified_by_id` | `UUID` | Yes | - | - | `users.id` |
| `verified_at` | `DATETIME` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `yajur_anudaan_documents` (Yajur Veda — ANUDAAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `application_id` | `UUID` | No | - | - | `yajur_anudaan_applications.id` |
| `publication_id` | `UUID` | Yes | - | - | `yajur_anudaan_publications.id` |
| `person_id` | `UUID` | Yes | - | - | `yajur_anudaan_people.id` |
| `document_type` | `VARCHAR(16)` | No | - | - | - |
| `original_filename` | `VARCHAR(255)` | No | - | - | - |
| `storage_key` | `VARCHAR(500)` | No | - | - | - |
| `mime_type` | `VARCHAR(100)` | No | - | - | - |
| `file_size_bytes` | `INTEGER` | No | - | - | - |
| `uploaded_by_id` | `UUID` | Yes | - | - | `users.id` |
| `created_at` | `DATETIME` | No | - | - | - |

### `yajur_anudaan_felicitation_cycles` (Yajur Veda — ANUDAAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `volume_number` | `INTEGER` | No | - | - | - |
| `issue_number` | `INTEGER` | No | - | - | - |
| `display_title` | `VARCHAR(255)` | Yes | - | - | - |
| `status` | `VARCHAR(20)` | No | - | - | - |
| `felicitation_date` | `DATE` | Yes | - | - | - |
| `academic_year` | `VARCHAR(20)` | Yes | - | - | - |
| `description` | `TEXT` | Yes | - | - | - |
| `is_published` | `BOOLEAN` | No | - | - | - |
| `is_archived` | `BOOLEAN` | No | - | - | - |
| `created_by_id` | `UUID` | Yes | - | - | `users.id` |
| `updated_by_id` | `UUID` | Yes | - | - | `users.id` |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `yajur_anudaan_gallery_images` (Yajur Veda — ANUDAAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `gallery_item_id` | `UUID` | No | - | - | `yajur_anudaan_gallery_items.id` |
| `storage_key` | `VARCHAR(500)` | No | - | - | - |
| `original_filename` | `VARCHAR(255)` | No | - | - | - |
| `mime_type` | `VARCHAR(100)` | No | - | - | - |
| `file_size_bytes` | `INTEGER` | No | - | - | - |
| `caption` | `VARCHAR(500)` | Yes | - | - | - |
| `is_cover` | `BOOLEAN` | No | - | - | - |
| `display_order` | `INTEGER` | No | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

### `yajur_anudaan_gallery_items` (Yajur Veda — ANUDAAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `title` | `VARCHAR(255)` | No | - | - | - |
| `event_name` | `VARCHAR(255)` | No | - | - | - |
| `event_date` | `DATE` | No | - | - | - |
| `academic_year` | `VARCHAR(20)` | No | - | - | - |
| `description` | `TEXT` | No | - | - | - |
| `researcher_name` | `VARCHAR(255)` | Yes | - | - | - |
| `researcher_designation` | `VARCHAR(150)` | Yes | - | - | - |
| `department_name` | `VARCHAR(255)` | Yes | - | - | - |
| `has_consent` | `BOOLEAN` | No | - | - | - |
| `is_featured` | `BOOLEAN` | No | - | - | - |
| `felicitation_cycle_id` | `UUID` | Yes | - | - | `yajur_anudaan_felicitation_cycles.id` |
| `is_published` | `BOOLEAN` | No | - | - | - |
| `display_order` | `INTEGER` | No | - | - | - |
| `created_by_id` | `UUID` | Yes | - | - | `users.id` |
| `updated_by_id` | `UUID` | Yes | - | - | `users.id` |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `yajur_anudaan_people` (Yajur Veda — ANUDAAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `full_name` | `VARCHAR(255)` | No | - | - | - |
| `scopus_author_id` | `VARCHAR(50)` | Yes | - | - | - |
| `scopus_profile_url` | `VARCHAR(500)` | Yes | - | - | - |
| `mobile_number` | `VARCHAR(20)` | Yes | - | - | - |
| `employee_or_registration_id` | `VARCHAR(100)` | Yes | - | - | - |
| `user_id` | `UUID` | Yes | - | - | `users.id` |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `yajur_anudaan_public_config` (Yajur Veda — ANUDAAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `config_key` | `VARCHAR(50)` | No | - | Yes | - |
| `impact_section_enabled` | `BOOLEAN` | No | - | - | - |
| `gallery_section_enabled` | `BOOLEAN` | No | - | - | - |
| `active_academic_year` | `VARCHAR(20)` | Yes | - | - | - |
| `custom_banner_note` | `TEXT` | Yes | - | - | - |
| `updated_by_id` | `UUID` | Yes | - | - | `users.id` |
| `updated_at` | `DATETIME` | No | - | - | - |

### `yajur_anudaan_publication_authors` (Yajur Veda — ANUDAAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `publication_id` | `UUID` | No | - | - | `yajur_anudaan_publications.id` |
| `person_id` | `UUID` | No | - | - | `yajur_anudaan_people.id` |
| `author_role` | `VARCHAR(13)` | No | - | - | - |
| `author_order` | `INTEGER` | Yes | - | - | - |
| `is_csjmu_affiliated` | `BOOLEAN` | No | - | - | - |
| `has_multiple_corresponding_authors` | `BOOLEAN` | No | - | - | - |
| `is_nominated_corresponding_author` | `BOOLEAN` | No | - | - | - |
| `bank_reuse_selected` | `BOOLEAN` | No | - | - | - |
| `bank_account_id` | `UUID` | Yes | - | - | `yajur_anudaan_bank_accounts.id` |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `yajur_anudaan_publications` (Yajur Veda — ANUDAAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `application_id` | `UUID` | No | - | - | `yajur_anudaan_applications.id` |
| `publication_date` | `DATE` | No | - | - | - |
| `document_type` | `VARCHAR(7)` | No | - | - | - |
| `publication_status` | `VARCHAR(9)` | No | - | - | - |
| `indexing_type` | `VARCHAR(14)` | No | - | - | - |
| `has_csjmu_affiliation` | `BOOLEAN` | No | - | - | - |
| `doi` | `VARCHAR(255)` | Yes | - | - | - |
| `normalized_doi` | `VARCHAR(255)` | Yes | - | - | - |
| `paper_title` | `TEXT` | No | - | - | - |
| `journal_name` | `VARCHAR(500)` | No | - | - | - |
| `issn` | `VARCHAR(50)` | Yes | - | - | - |
| `e_issn` | `VARCHAR(50)` | Yes | - | - | - |
| `publication_year` | `INTEGER` | No | - | - | - |
| `volume` | `VARCHAR(50)` | Yes | - | - | - |
| `issue` | `VARCHAR(50)` | Yes | - | - | - |
| `page_details` | `VARCHAR(100)` | Yes | - | - | - |
| `applicant_declared_quartile` | `VARCHAR(10)` | No | - | - | - |
| `verified_quartile` | `VARCHAR(10)` | Yes | - | - | - |
| `jci_value` | `NUMERIC(6, 3)` | Yes | - | - | - |
| `quartile_verification_source` | `VARCHAR(100)` | Yes | - | - | - |
| `quartile_verification_remarks` | `TEXT` | Yes | - | - | - |
| `quartile_verified_by_id` | `UUID` | Yes | - | - | `users.id` |
| `quartile_verified_at` | `DATETIME` | Yes | - | - | - |
| `paper_document_storage_key` | `VARCHAR(500)` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `yajur_anudaan_sanction_entries` (Yajur Veda — ANUDAAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `researcher_name` | `VARCHAR(255)` | No | - | - | - |
| `department_name` | `VARCHAR(255)` | Yes | - | - | - |
| `project_title` | `VARCHAR(500)` | Yes | - | - | - |
| `publication_title` | `VARCHAR(500)` | No | - | - | - |
| `publication_doi` | `VARCHAR(255)` | Yes | - | - | - |
| `quartile` | `VARCHAR(10)` | No | - | - | - |
| `sanctioned_amount` | `NUMERIC(12, 2)` | No | - | - | - |
| `academic_year` | `VARCHAR(20)` | No | - | - | - |
| `sanction_date` | `DATE` | No | - | - | - |
| `remarks` | `TEXT` | Yes | - | - | - |
| `is_published` | `BOOLEAN` | No | - | - | - |
| `felicitation_cycle_id` | `UUID` | Yes | - | - | `yajur_anudaan_felicitation_cycles.id` |
| `application_id` | `UUID` | Yes | - | - | `yajur_anudaan_applications.id` |
| `author_id` | `UUID` | Yes | - | - | `yajur_anudaan_publication_authors.id` |
| `created_by_id` | `UUID` | Yes | - | - | `users.id` |
| `updated_by_id` | `UUID` | Yes | - | - | `users.id` |
| `created_at` | `DATETIME` | No | - | - | - |
| `updated_at` | `DATETIME` | No | - | - | - |

### `yajur_anudaan_verifications` (Yajur Veda — ANUDAAN)

| Column | Type | Nullable | PK | Unique | Foreign Keys |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `id` | `UUID` | No | PK | - | - |
| `application_id` | `UUID` | No | - | - | `yajur_anudaan_applications.id` |
| `publication_id` | `UUID` | Yes | - | - | `yajur_anudaan_publications.id` |
| `verification_type` | `VARCHAR(25)` | No | - | - | - |
| `verification_status` | `VARCHAR(8)` | No | - | - | - |
| `verification_source` | `VARCHAR(100)` | Yes | - | - | - |
| `remarks` | `TEXT` | Yes | - | - | - |
| `verified_by_id` | `UUID` | Yes | - | - | `users.id` |
| `verified_at` | `DATETIME` | Yes | - | - | - |
| `created_at` | `DATETIME` | No | - | - | - |

## 6. Alembic Migration History (35 Revisions)

Verified linear migration chain with root `e09046751800` and head `8b29c54e1033`. Protected against accidental execution by `backend/tests/safety_guard.py` (`validate_alembic_target_url`).

| # | Revision | Down Revision | File | Description |
| :---: | :--- | :--- | :--- | :--- |
| 1 | `e09046751800` | `None (Root)` | `e09046751800_initial_vyasa_core_schema.py` | initial_vyasa_core_schema |
| 2 | `74bfd3bf7936` | `e09046751800` | `74bfd3bf7936_add_applicant_profiles_table.py` | add_applicant_profiles_table |
| 3 | `8b29c54e1001` | `74bfd3bf7936` | `8b29c54e1001_core_evolution.py` | core_evolution |
| 4 | `8b29c54e1002` | `8b29c54e1001` | `8b29c54e1002_atharva_authorities_and_taxonomy.py` | atharva_authorities_and_taxonomy |
| 5 | `8b29c54e1003` | `8b29c54e1002` | `8b29c54e1003_atharva_case_core.py` | atharva_case_core |
| 6 | `8b29c54e1004` | `8b29c54e1003` | `8b29c54e1004_atharva_documents_and_committees.py` | atharva_documents_and_committees |
| 7 | `8b29c54e1005` | `8b29c54e1004` | `8b29c54e1005_atharva_signatures_efiles_approvals_ai.py` | atharva_signatures_efiles_approvals_ai |
| 8 | `8b29c54e1006` | `8b29c54e1005` | `8b29c54e1006_phd_rag_documents_and_chunks.py` | phd_rag_documents_and_chunks |
| 9 | `8b29c54e1007` | `8b29c54e1006` | `8b29c54e1007_unified_notification_centre.py` | unified_notification_centre |
| 10 | `8b29c54e1008` | `8b29c54e1007` | `8b29c54e1008_backfill_notification_source_branding.py` | backfill_notification_source_branding |
| 11 | `8b29c54e1009` | `8b29c54e1008` | `8b29c54e1009_committee_workflow_permissions.py` | committee_workflow_permissions |
| 12 | `8b29c54e1010` | `8b29c54e1009` | `8b29c54e1010_committee_management_workspace.py` | committee_management_workspace |
| 13 | `8b29c54e1011` | `8b29c54e1010` | `8b29c54e1011_committee_chat_message_indexing.py` | committee_chat_message_indexing |
| 14 | `8b29c54e1012` | `8b29c54e1011` | `8b29c54e1012_create_super_admin_role.py` | create super_admin role |
| 15 | `8b29c54e1013` | `8b29c54e1012` | `8b29c54e1013_authority_two_factor_auth.py` | authority two factor auth tables |
| 16 | `8b29c54e1014` | `8b29c54e1013` | `8b29c54e1014_sama_veda_core.py` | sama veda core tables |
| 17 | `8b29c54e1015` | `8b29c54e1014` | `8b29c54e1015_sama_veda_cms_lifecycle.py` | sama_veda_cms_lifecycle |
| 18 | `8b29c54e1016` | `8b29c54e1015` | `8b29c54e1016_sama_veda_import_batches.py` | sama_veda_import_batches |
| 19 | `8b29c54e1017` | `8b29c54e1016` | `8b29c54e1017_add_must_change_password_to_users.py` | add_must_change_password_to_users |
| 20 | `8b29c54e1018` | `8b29c54e1017` | `8b29c54e1018_sama_veda_modern_certificate_system.py` | sama_veda modern digital certificate system |
| 21 | `8b29c54e1019` | `8b29c54e1018` | `8b29c54e1019_anudaan_database_architecture.py` | anudaan_database_architecture |
| 22 | `8b29c54e1020` | `8b29c54e1019` | `8b29c54e1020_public_visitor_counter.py` | public_visitor_counter |
| 23 | `8b29c54e1021` | `8b29c54e1020` | `8b29c54e1021_anudaan_showcase_and_disbursements.py` | anudaan_showcase_and_disbursements |
| 24 | `8b29c54e1022` | `8b29c54e1021` | `8b29c54e1022_anudaan_sanction_register.py` | anudaan_sanction_register |
| 25 | `8b29c54e1023` | `8b29c54e1022` | `8b29c54e1023_anudaan_felicitation_cycles.py` | anudaan_felicitation_cycles |
| 26 | `8b29c54e1024` | `8b29c54e1023` | `8b29c54e1024_email_outbox_queue.py` | email_outbox_queue |
| 27 | `8b29c54e1025` | `8b29c54e1024` | `8b29c54e1025_sama_certificate_signature_preservation.py` | sama_certificate_signature_preservation |
| 28 | `8b29c54e1026` | `8b29c54e1025` | `8b29c54e1026_sama_certificate_bulletin_and_designation.py` | sama_certificate_bulletin_and_designation |
| 29 | `8b29c54e1027` | `8b29c54e1026` | `8b29c54e1027_sama_certificate_scheduling_and_activation.py` | sama_certificate_scheduling_and_activation |
| 30 | `8b29c54e1028` | `8b29c54e1027` | `8b29c54e1028_ai_knowledge_centre_documents_and_chunks.py` | ai_knowledge_centre_documents_and_chunks |
| 31 | `8b29c54e1029` | `8b29c54e1028` | `8b29c54e1029_ai_assistant_persistent_conversations_and_rate_limits.py` | ai_assistant_persistent_conversations_and_rate_limits |
| 32 | `8b29c54e1030` | `8b29c54e1029` | `8b29c54e1030_add_extraction_job_ownership_and_heartbeat.py` | add_extraction_job_ownership_and_heartbeat |
| 33 | `8b29c54e1031` | `8b29c54e1030` | `8b29c54e1031_sama_legacy_certificate_registry.py` | sama_legacy_certificate_registry |
| 34 | `8b29c54e1032` | `8b29c54e1031` | `8b29c54e1032_protect_legal_certificates_and_research_records.py` | protect_legal_certificates_and_research_records |
| 35 | `8b29c54e1033` | `8b29c54e1032` | `8b29c54e1033_add_university_roll_number_to_applicant_profiles.py` | add_university_roll_number_to_applicant_profiles |
