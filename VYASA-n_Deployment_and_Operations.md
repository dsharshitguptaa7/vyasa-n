# VYASA-n Deployment, Infrastructure, and Operations Guide

**Institution:** Chhatrapati Shahu Ji Maharaj University (CSJMU), Kanpur  
**Prepared By:** VYASA-n Development Team  
**Scope:** DigitalOcean Deployment Audit, External Integrations, Background Processing, Monitoring, Backup, and Operations

---

## 1. DigitalOcean Infrastructure Audit (Evidence vs. Confirmation)

The project owner has confirmed that **frontend, backend, and database are hosted on DigitalOcean**. The table below strictly separates what is **verified in repository code/config** from what **requires live deployment confirmation**.

| Component | Repository Evidence | Hosting / Service Mapping | Verification Status |
| :--- | :--- | :--- | :--- |
| **Provider Confirmation** | Project owner confirmation + `safety_guard.py` + `spaces.py` | DigitalOcean | **Confirmed** |
| **PostgreSQL Database (Prod)** | `backend/tests/safety_guard.py:80-83` references `*.db.ondigitalocean.com` (`blr1` region, DB `vyasa_n_db`) | DigitalOcean Managed PostgreSQL (`blr1`) | **Configured in Code Guard** (Live connectivity/backups/PITR: **Requires Confirmation**) |
| **PostgreSQL Database (Dev)** | `backend/tests/safety_guard.py:85-88`, `backend/.env.example:16` | Neon PostgreSQL (`ap-southeast-1`) | **Configured in Code Guard / Template** |
| **Object Storage** | `backend/app/core/storage/spaces.py`, `backend/app/core/config.py:27-50`, `backend/.env.example:83-91` | DigitalOcean Spaces (`sgp1`, `https://sgp1.digitaloceanspaces.com`, bucket `vyasa-n-documents`) | **Implemented in Code** (Default `STORAGE_PROVIDER` in code is `"local"`; whether live prod sets `STORAGE_PROVIDER=spaces`: **Requires Confirmation**) |
| **Backend Compute** | `Dockerfile` (`python:3.12-slim`, `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`), `rate_limiter.py:5` comments `"DigitalOcean App Platform"` | DigitalOcean App Platform OR Droplet with Docker | **Requires Confirmation** (No `.do/app.yaml` or Droplet provisioning scripts exist in repo) |
| **Frontend Hosting** | `frontend/nginx.conf` (port `8080`, `try_files $uri $uri/ /index.html`), `frontend/public/_redirects`, `frontend/vite.config.ts` (`spaFallbackPlugin`) | DigitalOcean App Platform Static Site OR Container/Nginx on Droplet | **Requires Confirmation** |
| **Background Email Worker** | `backend/app/workers/email_worker.py`, `backend/scripts/run_email_worker.py` | Separate worker process / DO App Platform worker component | **Requires Confirmation** (Whether worker process is running in live prod is unverified in repo) |
| **CI/CD Pipeline** | No `.github/workflows/` or `.gitlab-ci.yml` found in repository | DigitalOcean App Platform auto-deploy or manual deployment | **Not Found in Repo / Requires Confirmation** |
| **Legacy / Unused PaaS Manifest** | `render.yaml` (root) defines `vyasa-backend` + `vyasa-frontend` on Render (`PYTHON_VERSION=3.11.9`) | Render (Legacy/Template) | **Template Only** (Superseded by DigitalOcean hosting) |
| **Domain & SSL/TLS** | `backend/.env.example:57` (`PORTAL_BASE_URL=https://vyasa.csjmu.ac.in`), `google_meet_service.py:61` | DNS + TLS termination | **Requires Confirmation** (No DNS/Certbot/Ingress manifests in repo) |
| **Cross-Border Residency** | `blr1` (Bangalore, India) for Managed PG vs `sgp1` (Singapore) default for Spaces | Multi-region DO deployment | **Verified in Config Defaults** (Requires Confirmation of live bucket region) |

### Documentation Discrepancy Notice
`docs/FINAL_DEPLOYMENT_ARCHITECTURE.md` (existing repo doc) contains several statements that **conflict with actual source code**:
- Claims `asyncpg` driver — **actual code uses synchronous `psycopg` v3** (`postgresql+psycopg://` in `backend/app/core/config.py`).
- Claims `frontend/vercel.json` exists — **not found in repository**.
- Claims `DO_SPACES_KEY`, `DO_SPACES_SECRET`, `ALLOWED_HOSTS`, `TrustedHostMiddleware`, and `GET /ready` — **actual code uses `SPACES_ACCESS_KEY_ID`, `SPACES_SECRET_ACCESS_KEY`, `CORS_ORIGIN`, `GET /api/health`, and `GET /api/health/db`**, with **no `TrustedHostMiddleware`**.
- Claims `CommitteeWorkspacePage.tsx` WebSocket URL has a `/api/v1` prefix mismatch — **already resolved in current code** (`committeeService.ts:120-124`).

---

## 2. Environment Configuration Catalog (Sanitized)

Defined in `backend/app/core/config.py` (`Settings`) and `frontend/src/config/env.ts`:

### Backend Environment Variables
| Variable | Default | Purpose | Production Requirement |
| :--- | :--- | :--- | :--- |
| `PORT` | `5000` (`Dockerfile`: `8000`) | HTTP listen port | Set by platform |
| `NODE_ENV` | `"development"` | Mode (`production` enables strict validators) | `production` |
| `API_PREFIX` | `"/api"` | Base FastAPI prefix | `/api` |
| `CORS_ORIGIN` | `"http://localhost:5173"` | Comma-separated allowed origins | Set to portal origin(s) |
| `DATABASE_URL` | Required | PostgreSQL URI | DO Managed PG URI (`sslmode=require`) |
| `SECRET_KEY` | Dev string | JWT HS256 signing key | **Mandatory non-default secret** |
| `TOTP_ENCRYPTION_KEY` | `""` | Fernet 32-byte URL-safe base64 key (also fallback for ANUDAAN bank encryption) | **Mandatory in production** |
| `TOTP_FALLBACK_ENCRYPTION_KEYS` | `""` | Comma-separated old keys for key rotation | Optional |
| `STORAGE_PROVIDER` | `"local"` | `"local"` or `"spaces"` | `"spaces"` recommended for containers |
| `SPACES_BUCKET`, `SPACES_REGION`, `SPACES_ENDPOINT_URL`, `SPACES_ACCESS_KEY_ID`, `SPACES_SECRET_ACCESS_KEY` | `None` / `"sgp1"` | DigitalOcean Spaces S3 credentials | Mandatory if `STORAGE_PROVIDER=spaces` |
| `EMAIL_ENABLED`, `EMAIL_PROVIDER` | `False` / `"brevo"` | Email dispatch toggle and transport (`brevo`, `smtp`, `simulation`) | `True` + `BREVO_API_KEY` or `SMTP_*` |
| `EMAIL_ASYNC_DISPATCH` | `True` | Queues notification emails to `email_outbox` | `True` |
| `GEMINI_API_KEY` | `None` | Google Gemini API key (OCR, embeddings, RAG synthesis) | Mandatory for AI/OCR features |
| `GEMINI_MODEL` | `"gemini-2.0-flash-lite"` | Gemini generation/OCR model | Configured |
| `GEMINI_EMBEDDING_MODEL` | `"gemini-embedding-001"` | Centralized vector embedding model | `gemini-embedding-001` |
| `GEMINI_EMBEDDING_DIMENSIONS` | `768` | Vector output dimensionality | `768` |
| `ALLOW_OFFLINE_EMBEDDINGS` | `False` | Dev/test fallback hash embeddings (forbidden in prod) | `False` |
| `GOOGLE_MEET_CLIENT_ID` / `_SECRET` / `_REFRESH_TOKEN` / `GOOGLE_SERVICE_ACCOUNT_JSON` | `None` | Optional Google Meet generation for NIVARAN committees | Optional |
| `TRUSTED_PROXIES` | `"127.0.0.1,::1"` | Upstream proxy IPs trusted for `X-Forwarded-For` in PhD RAG limiter | Update to DO ingress IPs (`Requires Confirmation`) |

### Frontend Environment Variables
- `VITE_API_BASE_URL` (normalized in `frontend/src/config/env.ts` to end with `/api`)
- `VITE_APP_NAME` (default `VYASA`)
- `VITE_APP_TAGLINE` (default `Research & Governance Ecosystem`)
- `VITE_NIVARAN_APP_URL` (legacy handoff config, default `http://localhost:5174`; `nivaran` now runs inside the same SPA)

---

## 3. External Integrations Audit

| Integration | Provider | Integration Method | Modules | Auth Method | Operational Status | Error Handling |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Transactional Email (Primary)** | Brevo | `httpx.Client` POST to `https://api.brevo.com/v3/smtp/email` | Core Notifications, Email Worker, Security Emails, ANUDAAN | `api-key` header (`BREVO_API_KEY`) | **Implemented & Verified** (Active when `EMAIL_ENABLED=True`) | ConnectError retry (2x); no retry on timeout to avoid duplicates; sanitized error strings |
| **Institutional SMTP (Fallback)** | CSJMU SMTP (`smtp.csjmu.ac.in`) | Python `smtplib` STARTTLS/SSL | Core Email Service | `SMTP_USERNAME` / `SMTP_PASSWORD` | **Implemented & Verified** (Alternative to Brevo) | `tenacity` 3x exponential backoff |
| **AI Generation, OCR & Embeddings** | Google Gemini | `google-genai==2.27.0` SDK | Knowledge Centre, Ph.D. RAG, NIVARAN OCR | `GEMINI_API_KEY` | **Implemented & Verified** | Bounded exponential backoff (`resilience.py`), offline fallback in dev/test, abstention in prod |
| **Object Storage** | DigitalOcean Spaces | `boto3==1.43.123` S3v4 API | Core Storage Proxy (all uploads/PDFs) | `SPACES_ACCESS_KEY_ID` / `SPACES_SECRET_ACCESS_KEY` | **Implemented in Code** (Live prod config **Requires Confirmation**) | Fail-closed config validation; atomic temp-file caching |
| **Video Conferencing** | Google Calendar / Meet | `httpx.Client` OAuth2 refresh + Calendar API v3 | NIVARAN Committee Meetings | OAuth2 (`GOOGLE_MEET_*`) | **Partially Implemented / Credentials Optional** | Returns `None` and surfaces setup instructions when unconfigured; never invents links |
| **Scopus / Web of Science** | Elsevier / Clarivate | **None** | ANUDAAN, SAMIKSHA | None | **Not Found (No External API Integration)** | Scopus IDs & WoS flags are entered manually or via CSV/JSON/XLSX CMS import and matched against local `sama_research_authors` |
| **Firebase** | Google Firebase | `firebase_admin==7.5.0` in `requirements.txt` | None | None | **Unused Dependency** (Zero imports in `backend/app`) | N/A |
| **SMS / OTP Provider** | None | None | SAMIKSHA Researcher Discovery | None | **Not Found** (Email OTP in `researcher_discovery_service.py` is in-memory and logs OTP without dispatching email!) | N/A |

---

## 4. Background Processing, Monitoring, Logging, and Backups

1. **In-Process Lifespan Background Task (`backend/app/main.py:59-88`):**
   - Runs `_scheduled_activation_worker()` every 60 seconds inside the FastAPI asyncio loop via `asyncio.to_thread(...)` to call `SamaCmsService.activate_due_certificates(db)`.
2. **FastAPI `BackgroundTasks` (`knowledge_centre/router.py:311`):**
   - Runs `knowledge_service.extract_and_index_document(...)` in background thread after document upload/retry, with `job_id` ownership and `heartbeat_at` updates. Stale jobs can be reclaimed by SADMIN via `POST /api/v1/admin/knowledge-centre/documents/recover-stale`.
3. **Standalone Email Outbox Worker (`backend/app/workers/email_worker.py`):**
   - Claims `email_outbox` rows using PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED`, exponential backoff retries, abandoned job recovery (`300s`), and SIGINT/SIGTERM graceful shutdown. Must be launched separately (`python -m app.workers.email_worker`).
4. **Monitoring & Telemetry:**
   - `GET /api/health` (process uptime), `GET /api/health/db` (`SELECT 1` latency), `GET /api/watchdog/metrics` (SQLAlchemy pool size/checkedin/checkedout/overflow, SADMIN only), `GET /api/v1/assistant/diagnostics` (in-memory observability counters, SADMIN only). Note: `opentelemetry-api==1.45.0` is in `requirements.txt`, let's note its usage is minimal/observability-local (`assistant_observability`).
5. **Logging:**
   - Structured application loggers (`vyasa.*`) to stdout (`PYTHONUNBUFFERED=1`), plus persistent DB `audit_logs` via `CentralAuditService` with sensitive-key redaction.
6. **Backups & Disaster Recovery:**
   - No automated backup scripts or pg_dump cron jobs exist in the repository. Relies on DigitalOcean Managed PostgreSQL automated backups and DigitalOcean Spaces durability — **Requires Deployment Verification**.
