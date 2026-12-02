# VYASA-n Official Architecture & Workflow Diagrams

**Institution:** Chhatrapati Shahu Ji Maharaj University (CSJMU), Kanpur  
**Prepared By:** VYASA-n Development Team  
**Verification Standard:** Every diagram below is derived from verified source files in `c:\Projects\VYASA`. Unverified live runtime components are explicitly marked **`Requires Confirmation`**.

---

## 1. Overall System Architecture

```mermaid
flowchart TB
    Users["Users (Applicants, Scholars, Faculty, Authorities, Super Admin)"]
    FE["Frontend SPA<br/>React 19.2.8 + Vite 8.3.0 + @vyasa/ui<br/>(frontend/src/)"]
    BE["Backend Modular Monolith<br/>FastAPI 0.142.2 + Uvicorn 0.54.0 (Python)<br/>(backend/app/main.py)"]
    Worker["Background Email Worker<br/>backend/app/workers/email_worker.py<br/>(SELECT FOR UPDATE SKIP LOCKED)"]
    DB[("PostgreSQL Database<br/>98 SQLAlchemy Tables, psycopg v3<br/>DO Managed PG blr1 / Neon Dev")]
    Spaces[("Object Storage<br/>Local FS (dev) or DO Spaces S3 sgp1<br/>(storage_service proxy)")]
    Gemini["Google Gemini API<br/>google-genai 2.27.0<br/>gemini-2.0-flash-lite / gemini-embedding-001"]
    EmailExt["External Email Providers<br/>Brevo REST API v3 / SMTP Relay"]
    MeetExt["Google Calendar & Meet API<br/>(Credentials Required if Unconfigured)"]

    Users -->|"HTTPS / WSS"| FE
    FE -->|"REST JSON / Multipart (/api/*)<br/>WebSocket (Sec-WebSocket-Protocol)"| BE
    BE -->|"SQLAlchemy 2.1.1 ORM"| DB
    Worker -->|"Claims email_outbox rows"| DB
    Worker -->|"HTTPS / SMTP"| EmailExt
    BE -->|"Direct / Security Emails"| EmailExt
    BE -->|"boto3 S3 / Local Disk"| Spaces
    BE -->|"OCR, Embeddings, RAG Synthesis"| Gemini
    BE -->|"OAuth2 Conference Creation"| MeetExt
```

---

## 2. Four-Pillar (Veda-Based) Architecture

```mermaid
flowchart LR
    Core["VYASA Core Platform<br/>Auth, PBKDF2, TOTP 2FA, RBAC (9 roles, 23 perms),<br/>Notifications, Email Outbox, Audit Logs, Storage, Watchdog"]

    A["Atharva Veda — NIVARAN<br/>Status: Implemented & Verified<br/>39 tables | Grievance intake, TF-IDF AI,<br/>4-tier routing, Committees, WS Chat, E-Files"]
    Y["Yajur Veda — ANUDAAN<br/>Status: Partially Implemented<br/>16 tables | Draft-to-Submit Wizard, Bank Fernet,<br/>Sanction/Disbursement/Gallery CMS<br/>(Scrutiny & Approval workflows Pending)"]
    S["Sama Veda — SAMIKSHA<br/>Status: Implemented & Verified<br/>15 tables | Publications, Bulletins, Authors,<br/>Certificates (Dual-approval + PDF/QR), Legacy Registry"]
    R["Rig Veda — Knowledge Creation<br/>Status: Planned (Stub Only)<br/>0 tables | /status endpoint + UI Placeholder only"]
    AI["VYASA AI Knowledge Centre & Ph.D. RAG<br/>Status: Implemented & Verified<br/>8 tables | CMS Approval, Hybrid RAG, Scholar Gateway"]

    Core --> A
    Core --> Y
    Core --> S
    Core --> R
    Core --> AI
```

---

## 3. Frontend–Backend Communication Flow

```mermaid
sequenceDiagram
    participant Browser as Browser (React 19 SPA)
    participant ApiClient as frontend/src/services/apiClient.ts
    participant FastAPI as FastAPI (/api/*)
    participant DB as PostgreSQL
    participant Storage as Local FS / DO Spaces

    Browser->>ApiClient: Action (e.g., load grievances, submit form)
    Note over ApiClient: Reads JWT from localStorage ('vyasa_access_token')<br/>or X-Anudaan-Draft-Key for ANUDAAN drafts
    ApiClient->>FastAPI: HTTP Request (Authorization: Bearer <JWT>, credentials: include)
    FastAPI->>FastAPI: CORSMiddleware + Pydantic Validation + RBAC Dependency
    FastAPI->>DB: SQLAlchemy Session (get_db)
    DB-->>FastAPI: Query Result
    FastAPI-->>ApiClient: ApiResponse { success, message, data, error }
    ApiClient-->>Browser: Typed JSON or ApiError (handles HTML 404/502/503 safely)

    Note over Browser,FastAPI: Real-Time Committee Chat (NIVARAN)
    Browser->>FastAPI: POST /api/modules/atharva-veda/nivaran/committees/{id}/ws-ticket
    FastAPI-->>Browser: Single-use 60s ticket
    Browser->>FastAPI: WS /api/modules/atharva-veda/nivaran/committees/{id}/ws<br/>(Sec-WebSocket-Protocol: vyasa-auth.<ticket>)

    Note over Browser,Storage: Document Streaming
    Browser->>FastAPI: GET /documents/{id}/download or /certificates/verify/{token}/download
    FastAPI->>Storage: storage_service.get_file_path(storage_key)
    Storage-->>FastAPI: Cached/Local File Path
    FastAPI-->>Browser: FileResponse stream (PDF / Image)
```

---

## 4. Database Entity-Relationship Diagram

*(See `VYASA-n_Database_Documentation.md` for the complete 98-table column and constraint catalog.)*

```mermaid
erDiagram
    users ||--o{ user_roles : has
    roles ||--o{ user_roles : assigned_to
    roles ||--o{ role_permissions : grants
    permissions ||--o{ role_permissions : included_in
    users ||--o| applicant_profiles : owns
    users ||--o| user_two_factor_auth : enforces_2fa
    users ||--o{ notifications : receives
    notification_deliveries ||--o| email_outbox : queues

    users ||--o{ nivaran_authorities : appointed_as
    nivaran_subject_clusters ||--o{ nivaran_subjects : contains
    nivaran_grievance_clusters ||--o{ nivaran_categories : contains
    users ||--o{ nivaran_grievances : submits
    nivaran_grievances ||--o{ nivaran_assignments : assigned
    nivaran_grievances ||--o{ nivaran_escalations : escalated
    nivaran_grievances ||--o{ nivaran_committees : reviewed_by
    nivaran_grievances ||--o| nivaran_efiles : sealed_in

    yajur_anudaan_applications ||--o{ yajur_anudaan_publications : lists
    yajur_anudaan_publications ||--o{ yajur_anudaan_publication_authors : credits
    yajur_anudaan_bank_accounts ||--o{ yajur_anudaan_publication_authors : payout
    yajur_anudaan_applications ||--o{ yajur_anudaan_disbursements : disburses
    yajur_anudaan_felicitation_cycles ||--o{ yajur_anudaan_sanction_entries : groups

    sama_research_bulletins ||--o{ sama_research_publications : publishes
    sama_research_authors ||--o{ sama_publication_authors : authors
    sama_felicitation_certificates ||--o{ sama_certificate_authors : awards
    sama_felicitation_certificates ||--o{ sama_certificate_approvals : signs

    ai_knowledge_documents ||--o{ ai_knowledge_document_versions : versions
    ai_knowledge_document_versions ||--o{ ai_knowledge_chunks : indexes
    users ||--o{ ai_assistant_conversations : owns
    ai_assistant_conversations ||--o{ ai_assistant_messages : stores
```

---

## 5. Authentication & Authorization Flow

```mermaid
flowchart TD
    Start["POST /api/auth/login (email + password)"] --> RateCheck{"TwoFactorService.is_rate_limited<br/>(>=5 failures in 15m)?"}
    RateCheck -->|Yes| Lockout["429 Too Many Requests + AuditLog"]
    RateCheck -->|No| PwdCheck{"PBKDF2-HMAC-SHA256<br/>verify_password + is_active?"}
    PwdCheck -->|Fail| FailLog["Record TwoFactorAttempt(False)<br/>401 Unauthorized"]
    PwdCheck -->|Pass| MustChange{"must_change_password == True?"}

    MustChange -->|Yes| PwdChallenge["Issue PASSWORD_CHANGE_REQUIRED challenge<br/>POST /api/auth/first-login/set-password"]
    PwdChallenge --> Mandatory2FA
    MustChange -->|No| Mandatory2FA{"is_2fa_mandatory_for_user?<br/>(super_admin / authority / active NivaranAuthority)"}

    Mandatory2FA -->|No - Applicant| IssueJWT["Issue HS256 JWT (60 min TTL)<br/>sub, email, roles, authority_role"]
    Mandatory2FA -->|Yes| Has2FA{"UserTwoFactorAuth<br/>is_enabled == True?"}

    Has2FA -->|No| Setup2FA["Issue TWO_FACTOR_SETUP challenge<br/>POST /2fa/setup -> QR + Base32 Secret<br/>POST /2fa/confirm-setup -> 10 Recovery Codes"]
    Setup2FA --> IssueJWT

    Has2FA -->|Yes| Verify2FA["Issue TWO_FACTOR_LOGIN challenge<br/>POST /2fa/verify (TOTP + replay check)<br/>OR POST /2fa/recovery (single-use code)"]
    Verify2FA --> IssueJWT
```

---

## 6. NIVARAN Grievance Lifecycle

```mermaid
stateDiagram-v2
    [*] --> SUBMITTED: Applicant submits (quota 5/day, TF-IDF duplicate guard)
    SUBMITTED --> AI_PROCESSING: AIProcessingService (TF-IDF + LogisticRegression)
    AI_PROCESSING --> PENDING_REVIEW: Predicted category + confidence saved
    PENDING_REVIEW --> ASSIGNED: Manager confirms/overrides category & routes to Stage 1 Asst Dean
    ASSIGNED --> IN_PROGRESS: Authority accepts / reviews / requests docs / forms committee
    IN_PROGRESS --> AWAITING_INFORMATION: Document request issued to applicant
    AWAITING_INFORMATION --> IN_PROGRESS: Applicant uploads requested document
    IN_PROGRESS --> ESCALATED: Forwarded to Assoc Dean (Stage 2) or Dean (Stage 3)
    ESCALATED --> IN_PROGRESS: Higher authority reviews case
    IN_PROGRESS --> RESOLVED: Authority records resolution summary
    ESCALATED --> RESOLVED: Dean / Assoc Dean resolves case
    RESOLVED --> CLOSED: Applicant submits feedback -> Manager finalizes closure + E-File PDF
    RESOLVED --> REOPENED: Applicant reopens within window -> DeanReopenReview
    REOPENED --> IN_PROGRESS: Dean forwards for fresh resolution
    REOPENED --> RESOLVED: Dean upholds previous resolution
```

---

## 7. ANUDAAN Incentive Application Workflow

```mermaid
flowchart LR
    subgraph Implemented["Implemented & Verified"]
        D["DRAFT<br/>POST /anudaan/applications<br/>(ANU-YYYY-XXXXX + X-Anudaan-Draft-Key)"]
        P["Add Publications & DOI Check<br/>(>= 2026-01-01, Article/Review,<br/>Scopus/WoS self-declared)"]
        A["Add Authors & Encrypted Bank<br/>(Fernet AES, max 1 First, 1 Nom. Corr.)"]
        Doc["Upload Documents<br/>(PDF/PNG/JPEG, magic bytes, 10MB)"]
        Sub["SUBMITTED<br/>8 Statutory Declarations +<br/>2 Pending AnudaanVerification rows"]
        Track["Public Tracking<br/>POST /anudaan/track (10/min rate limit)"]
        AdminCMS["Admin Showcase & Finance CMS<br/>Sanction Register (manual), Felicitation Cycles,<br/>Disbursements (RECORDED->VERIFIED/REVERSED), Gallery"]
        D --> P --> A --> Doc --> Sub --> Track
    end

    subgraph Pending["Defined in Enums / Models — Backend Workflow Missing"]
        Rev["UNDER_REVIEW / NEEDS_CLARIFICATION<br/>(No admin scrutiny endpoints found)"]
        App["ACCEPTED / APPROVED_FOR_RELEASE<br/>(No Dean/VC approval endpoints found)"]
        AutoCalc["Automated Scopus/WoS Verification &<br/>Incentive Amount Calculation (Not Implemented)"]
        Sub -.->|"Gap: No transition endpoints"| Rev -.-> App -.-> AutoCalc
    end
```

---

## 8. SAMIKSHA Certificate Lifecycle

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Admin creates certificate or bulk preview/confirm
    DRAFT --> PENDING_DEAN_APPROVAL: Submit for dual-authority approval
    PENDING_DEAN_APPROVAL --> PENDING_VC_APPROVAL: Dean R&D approves
    PENDING_VC_APPROVAL --> SCHEDULED: VC approves with future scheduled_issue_date
    PENDING_VC_APPROVAL --> ISSUED: VC approves with immediate date -> ReportLab A4 PDF + QR + SHA-256
    DRAFT --> ISSUED: Direct issuance (requires >=10 char justification)
    SCHEDULED --> ISSUED: Lifespan 60s worker or POST /activate-due
    ISSUED --> SUPERSEDED: Reissue with corrections (creates replacement cert)
    ISSUED --> REVOKED: Super Admin revokes (sama:certificate:revoke)
    ISSUED --> ARCHIVED: Super Admin soft-deletes (reversible via restore)
    ISSUED --> PublicVerify: GET /certificates/verify/{number_or_token} (+ Legacy Registry fallback)
```

---

## 9. VYASA AI Retrieval Pipeline (Knowledge Centre & Ph.D. RAG)

```mermaid
flowchart TB
    subgraph Ingestion["SADMIN Document Ingestion (knowledge_centre/router.py)"]
        Up["Upload PDF/DOCX/PPTX/TXT (<=100MB)<br/>SHA-256 deduplication -> Storage (vyasa-knowledge/)"]
        Parse["BackgroundTask: DocumentParser<br/>Extract pages/slides/clauses + Chunk (900 chars, 150 overlap)"]
        Embed["EmbeddingService (gemini-embedding-001, 768 dims)<br/>L2-normalized + heartbeat & CAS job_id"]
        Approve["SADMIN Approval Gate<br/>draft -> processing -> pending_approval -> active"]
        Up --> Parse --> Embed --> Approve
    end

    subgraph Retrieval["Scholar Retrieval & Grounded Synthesis (/api/v1/assistant/chat)"]
        Q["Scholar Query (JWT + Distributed PG Rate Limit 20/min)"]
        QEmb["Embed Query (768d)"]
        SQLFilter["Strict SQL Eligibility Filter<br/>status='active', current_version, approved, indexed/verified"]
        Score["In-Python NumPy Cosine (70%) + Lexical Overlap (30%)<br/>min_score >= 0.25 + SHA-256 dedup"]
        Abstain{"Has sufficient<br/>evidence?"}
        AbstOut["Deterministic Abstention Response (is_grounded=False)"]
        LLM["Gemini Synthesis (temperature=0.0)<br/>[SOURCE k] citation check + Claim grounding + Sanitization"]
        Persist["Persist to ai_assistant_conversations / messages"]

        Q --> QEmb --> SQLFilter --> Score --> Abstain
        Abstain -->|No| AbstOut --> Persist
        Abstain -->|Yes| LLM --> Persist
    end

    Approve -.->|"Published chunks"| SQLFilter
```

---

## 10. PARTH AI Interaction Lifecycle (Audit Verification Result)

```mermaid
flowchart LR
    DocClaim["Historical Docs Reference:<br/>PARTH Conversational FAQ Assistant (api/routes/parth.py)"]
    CodeAudit["Actual Repository Verification:<br/>0 conversational PARTH routes/services/UI found"]
    OCR["Actual Implemented Component:<br/>GrievanceOCRExtractor (nivaran/services/ocr_service.py)<br/>Reads GEMINI_API_KEY / GOOGLE_API_KEY / fallback PARTH_LLM_API_KEY"]
    GeminiOCR["Google Gemini Multimodal (gemini-2.0-flash-lite)<br/>POST /api/modules/atharva-veda/nivaran/grievances/ocr/extract<br/>Returns { title, description } for applicant review (no DB write)"]

    DocClaim -.->|"Status: Not Found / Deprecated"| CodeAudit
    CodeAudit --> OCR --> GeminiOCR
```

---

## 11. DigitalOcean Deployment Topology

```mermaid
flowchart TB
    User["University Users / Public Visitors"]
    DO_Ingress["DigitalOcean Ingress / TLS / Reverse Proxy<br/>(Requires Confirmation: App Platform vs Droplet/Nginx)"]

    subgraph DO_Compute["DigitalOcean Compute (Confirmed Provider; Exact Service Requires Confirmation)"]
        FE_Host["Frontend Static / Nginx Container<br/>frontend/nginx.conf (port 8080) or DO Static Site"]
        BE_Host["Backend Container / Web Service<br/>Dockerfile (python:3.12-slim, uvicorn port 8000)"]
        Worker_Host["Background Email Worker Process<br/>python -m app.workers.email_worker<br/>(Requires Confirmation: Running as separate worker?)"]
    end

    subgraph DO_Data["DigitalOcean Data & Object Storage"]
        DO_PG[("DigitalOcean Managed PostgreSQL (blr1)<br/>Confirmed host pattern in backend/tests/safety_guard.py<br/>DB: vyasa_n_db | SSL Required")]
        DO_Spaces[("DigitalOcean Spaces (sgp1)<br/>S3-Compatible Object Store<br/>Bucket: vyasa-n-documents (Requires Confirmation if active in prod)")]
    end

    subgraph External["External SaaS APIs"]
        Gemini["Google Gemini API"]
        Brevo["Brevo Transactional Email API v3"]
        GMeet["Google Calendar/Meet API (Optional)"]
    end

    User --> DO_Ingress
    DO_Ingress --> FE_Host
    DO_Ingress --> BE_Host
    BE_Host --> DO_PG
    Worker_Host --> DO_PG
    BE_Host --> DO_Spaces
    BE_Host --> Gemini
    BE_Host --> GMeet
    Worker_Host --> Brevo
```

---

## 12. CI/CD Workflow Status

```mermaid
flowchart LR
    Repo["Git Repository (c:/Projects/VYASA)<br/>.github/workflows: NOT FOUND"]
    Manual["Deployment Templates Present:<br/>1. Dockerfile (Backend Python 3.12)<br/>2. render.yaml (Legacy/Template Render blueprint)<br/>3. frontend/nginx.conf & public/_redirects"]
    Unknown["Automated CI/CD Pipeline:<br/>Not Found in Repo — Requires Confirmation<br/>(e.g., DigitalOcean App Platform GitHub auto-deploy or manual SSH)"]

    Repo --> Manual --> Unknown
```
