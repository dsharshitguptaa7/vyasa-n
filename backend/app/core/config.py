import os
import base64
from typing import List, Union, Optional
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    PORT: int = Field(default=5000, description="Server port")
    NODE_ENV: str = Field(default="development", description="Environment mode")
    SERVICE_NAME: str = Field(default="vyasa-core-backend", description="Service identity")
    API_PREFIX: str = Field(default="/api", description="Base API route prefix")
    CORS_ORIGIN: str = Field(default="http://localhost:5173", description="Allowed CORS origins")
    APPLICATION_TIMEZONE: str = Field(default="Asia/Kolkata", description="Application institutional business timezone")

    # Storage Foundation
    STORAGE_BASE_DIR: str = Field(
        default="storage",
        description="Base filesystem directory for secure document, certificate, and media storage",
    )
    STORAGE_PROVIDER: str = Field(
        default="local",
        description="Active storage provider ('local' or 'spaces')",
    )
    SPACES_BUCKET: Optional[str] = Field(
        default=None,
        description="DigitalOcean Spaces bucket name (e.g. vyasa-n-documents)",
    )
    SPACES_REGION: str = Field(
        default="sgp1",
        description="DigitalOcean Spaces region (e.g. sgp1)",
    )
    SPACES_ENDPOINT_URL: Optional[str] = Field(
        default=None,
        description="DigitalOcean Spaces S3-compatible endpoint URL (e.g. https://sgp1.digitaloceanspaces.com)",
    )
    SPACES_ACCESS_KEY_ID: Optional[str] = Field(
        default=None,
        description="DigitalOcean Spaces access key ID",
    )
    SPACES_SECRET_ACCESS_KEY: Optional[str] = Field(
        default=None,
        description="DigitalOcean Spaces secret access key",
    )

    # Neon PostgreSQL database URL
    DATABASE_URL: str = Field(..., description="PostgreSQL connection string")

    # Database Pool Settings
    DB_POOL_SIZE: int = Field(default=10, description="Connection pool size")
    DB_MAX_OVERFLOW: int = Field(default=20, description="Max overflow connections")
    DB_POOL_TIMEOUT: int = Field(default=30, description="Pool connection timeout in seconds")
    DB_POOL_RECYCLE: int = Field(default=1800, description="Pool connection recycle in seconds")

    # Security & Identity Foundation (milestone preparation)
    SECRET_KEY: str = Field(
        default="vyasa-core-development-secret-key-csjmu-governance",
        description="Signing secret key for platform tokens",
    )
    ALGORITHM: str = Field(default="HS256", description="JWT signing algorithm")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60, description="Token TTL in minutes")

    # TOTP Two-Factor Authentication Settings
    TOTP_ENCRYPTION_KEY: str = Field(
        default="",
        description="Dedicated Fernet key (32 url-safe base64-encoded bytes) for encrypting TOTP secrets at rest; strictly required in production",
    )
    TOTP_FALLBACK_ENCRYPTION_KEYS: str = Field(
        default="",
        description="Optional comma-separated list of historical Fernet keys or secrets for seamless multi-key decryption and zero-downtime key rotation",
    )
    TOTP_ISSUER: str = Field(
        default="VYASA-N",
        description="Institutional issuer name for authenticator apps",
    )
    TWO_FACTOR_CHALLENGE_EXPIRE_MINUTES: int = Field(
        default=5,
        description="Time-to-live for pre-auth 2FA challenges in minutes",
    )
    MAX_FAILED_LOGIN_ATTEMPTS: int = Field(
        default=5,
        description="Maximum consecutive failed 2FA / login attempts before temporary lockout",
    )
    FAILED_LOGIN_LOCKOUT_MINUTES: int = Field(
        default=15,
        description="Lockout window duration in minutes when failed attempts threshold is exceeded",
    )

    @model_validator(mode="after")
    def validate_storage_security(self) -> "Settings":
        """
        Validate storage subsystem settings.
        If STORAGE_PROVIDER is 'spaces' or 's3', ensures credentials, bucket, and endpoint are configured.
        Fails closed without silently falling back to ephemeral local storage.
        """
        provider = (self.STORAGE_PROVIDER or "local").strip().lower()
        if provider in ("spaces", "s3"):
            missing = []
            if not (self.SPACES_BUCKET and self.SPACES_BUCKET.strip()):
                missing.append("SPACES_BUCKET")
            if not (self.SPACES_ACCESS_KEY_ID and self.SPACES_ACCESS_KEY_ID.strip()):
                missing.append("SPACES_ACCESS_KEY_ID")
            if not (self.SPACES_SECRET_ACCESS_KEY and self.SPACES_SECRET_ACCESS_KEY.strip()):
                missing.append("SPACES_SECRET_ACCESS_KEY")
            if missing:
                raise ValueError(
                    f"Storage configuration error: {', '.join(missing)} must be set when STORAGE_PROVIDER is '{provider}'."
                )
            if not self.SPACES_ENDPOINT_URL:
                self.SPACES_ENDPOINT_URL = f"https://{self.SPACES_REGION}.digitaloceanspaces.com"
        elif provider != "local":
            raise ValueError(
                f"Storage configuration error: Unsupported STORAGE_PROVIDER '{self.STORAGE_PROVIDER}'. Must be 'local' or 'spaces'."
            )
        return self

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        """
        Enforce strict cryptographic configuration in production mode.
        Fails closed if TOTP_ENCRYPTION_KEY or SECRET_KEY are missing, default, or malformed.
        """
        env = (self.NODE_ENV or "development").strip().lower()
        if env in ("production", "prod"):
            # 1. Validate SECRET_KEY is not default
            if (
                not self.SECRET_KEY
                or self.SECRET_KEY == "vyasa-core-development-secret-key-csjmu-governance"
                or "development" in self.SECRET_KEY.lower()
            ):
                raise ValueError(
                    "Production configuration error: SECRET_KEY must be set to a secure, non-default value in production."
                )

            # 2. Validate TOTP_ENCRYPTION_KEY
            raw_totp_key = (self.TOTP_ENCRYPTION_KEY or "").strip()
            if not raw_totp_key:
                raise ValueError(
                    "Production configuration error: TOTP_ENCRYPTION_KEY is strictly required in production mode."
                )
            primary_key = [k.strip() for k in raw_totp_key.split(",") if k.strip()][0]
            if (
                primary_key == "vyasa-core-development-secret-key-csjmu-governance"
                or "development" in primary_key.lower()
                or "default" in primary_key.lower()
            ):
                raise ValueError(
                    "Production configuration error: TOTP_ENCRYPTION_KEY must not use a known development secret."
                )

            # Validate valid Fernet key format (32 url-safe base64-encoded bytes, 44 chars)
            try:
                from cryptography.fernet import Fernet
                raw_bytes = base64.urlsafe_b64decode(primary_key.encode("utf-8"))
                if len(raw_bytes) != 32:
                    raise ValueError("Key decoded length must be 32 bytes")
                Fernet(primary_key.encode("utf-8"))
            except Exception:
                raise ValueError(
                    "Production configuration error: TOTP_ENCRYPTION_KEY is not a valid 32-byte URL-safe base64 Fernet key."
                )

            # 3. Validate Email Provider in Production
            if self.EMAIL_ENABLED:
                provider = (self.EMAIL_PROVIDER or "simulation").strip().lower()
                if provider == "brevo":
                    key = (self.BREVO_API_KEY or "").strip()
                    if not key or any(p in key.lower() for p in ["placeholder", "example", "your_", "todo"]):
                        raise ValueError(
                            "Production configuration error: BREVO_API_KEY must be configured when EMAIL_ENABLED=True and EMAIL_PROVIDER='brevo' in production."
                        )
                elif provider == "smtp":
                    if not self.SMTP_HOST or not self.SMTP_HOST.strip():
                        raise ValueError(
                            "Production configuration error: SMTP_HOST must be configured when EMAIL_ENABLED=True and EMAIL_PROVIDER='smtp' in production."
                        )

        return self

    @model_validator(mode="after")
    def validate_worker_settings(self) -> "Settings":
        """Validate background email queue worker configuration."""
        if self.EMAIL_WORKER_POLL_INTERVAL_SECONDS <= 0:
            raise ValueError("EMAIL_WORKER_POLL_INTERVAL_SECONDS must be greater than 0.")
        if self.EMAIL_WORKER_BATCH_SIZE <= 0:
            raise ValueError("EMAIL_WORKER_BATCH_SIZE must be greater than 0.")
        if self.EMAIL_WORKER_MAX_RETRIES <= 0:
            raise ValueError("EMAIL_WORKER_MAX_RETRIES must be greater than 0.")
        if self.BREVO_TIMEOUT_SECONDS <= 0:
            raise ValueError("BREVO_TIMEOUT_SECONDS must be greater than 0.")
        if self.EMAIL_WORKER_ABANDONED_TIMEOUT_SECONDS <= 0:
            raise ValueError("EMAIL_WORKER_ABANDONED_TIMEOUT_SECONDS must be greater than 0.")
        return self

    # Institutional Authority Seed Configuration
    AUTHORITIES_MANIFEST_PATH: Optional[str] = Field(
        default=None,
        description="Path to institutional authorities manifest JSON file",
    )
    AUTHORITIES_MANIFEST_JSON: Optional[str] = Field(
        default=None,
        description="Inline JSON string containing institutional authorities manifest",
    )

    # Atharva Veda / NIVARAN AI & OCR Settings
    GEMINI_API_KEY: Optional[str] = Field(
        default=None,
        description="Google Gemini API key for OCR extraction and multimodal intake",
    )
    GEMINI_MODEL: str = Field(
        default="gemini-2.0-flash-lite",
        description="Gemini model identifier for institutional OCR extraction",
    )

    # AI Knowledge Centre & Centralized Embedding Settings
    GEMINI_EMBEDDING_MODEL: str = Field(
        default="gemini-embedding-001",
        description="Centralized Gemini embedding model identifier for institutional knowledge indexing and retrieval (e.g., gemini-embedding-001)",
    )
    GEMINI_EMBEDDING_DIMENSIONS: int = Field(
        default=768,
        description="Target vector output dimensionality (e.g., 768 for gemini-embedding-001)",
    )
    ALLOW_OFFLINE_EMBEDDINGS: bool = Field(
        default=False,
        description="Explicit flag allowing deterministic offline embeddings in dev/test; strictly rejected in production",
    )

    # Google Workspace / Google Meet Integration Settings
    GOOGLE_MEET_CLIENT_ID: Optional[str] = Field(
        default=None,
        description="Google OAuth2 Client ID for Meet/Calendar integration",
    )
    GOOGLE_MEET_CLIENT_SECRET: Optional[str] = Field(
        default=None,
        description="Google OAuth2 Client Secret for Meet/Calendar integration",
    )
    GOOGLE_MEET_REFRESH_TOKEN: Optional[str] = Field(
        default=None,
        description="Google OAuth2 Refresh Token for Meet/Calendar integration",
    )
    GOOGLE_SERVICE_ACCOUNT_JSON: Optional[str] = Field(
        default=None,
        description="Google Service Account JSON credentials for Workspace Meet integration",
    )

    # Ph.D. RAG Public Rate Limiting
    PHD_RAG_RATE_LIMIT_ENABLED: bool = Field(
        default=True,
        description="Enable application-level rate limiting on public Ph.D. chat endpoint",
    )
    PHD_RAG_RATE_LIMIT_PER_MINUTE: int = Field(
        default=20,
        description="Maximum requests permitted per minute per client IP",
    )
    PHD_RAG_RATE_LIMIT_WINDOW_SECONDS: int = Field(
        default=60,
        description="Rate limit sliding window duration in seconds",
    )
    TRUSTED_PROXIES: str = Field(
        default="127.0.0.1,::1",
        description="Comma-separated list of trusted upstream proxy IP addresses",
    )

    # Institutional Email & SMTP Settings (VYASA Centralized Email Service)
    EMAIL_PROVIDER: str = Field(default="brevo", description="Active email provider: brevo, smtp, or simulation")
    BREVO_API_KEY: Optional[str] = Field(default=None, description="Brevo API key for transactional email delivery")
    BREVO_API_URL: str = Field(default="https://api.brevo.com/v3/smtp/email", description="Brevo v3 transactional email API endpoint")
    BREVO_TIMEOUT_SECONDS: int = Field(default=5, description="HTTP timeout for Brevo API calls in seconds")
    SMTP_HOST: Optional[str] = Field(default=None, description="SMTP server hostname")
    SMTP_PORT: int = Field(default=587, description="SMTP server port (587 for STARTTLS, 465 for SSL)")
    SMTP_USERNAME: Optional[str] = Field(default=None, description="SMTP authentication username")
    SMTP_PASSWORD: Optional[str] = Field(default=None, description="SMTP authentication password")
    SMTP_USE_TLS: bool = Field(default=True, description="Enable STARTTLS encryption")
    SMTP_USE_SSL: bool = Field(default=False, description="Enable direct SSL encryption")
    SMTP_TIMEOUT_SECONDS: int = Field(default=10, description="SMTP connection timeout in seconds")
    EMAIL_ENABLED: bool = Field(default=False, description="Enable live email delivery; when False, emails are safely simulated/logged")
    EMAIL_FROM_ADDRESS: str = Field(default="noreply@csjmu.ac.in", description="Institutional sender email address")
    EMAIL_FROM_NAME: str = Field(default="VYASAᴺ — CSJMU Kanpur", description="Institutional sender display name")
    PORTAL_BASE_URL: str = Field(default="https://vyasa.csjmu.ac.in", description="Institutional portal base URL for secure deep links")
    SUPPORT_CONTACT_EMAIL: str = Field(default="grievance.support@csjmu.ac.in", description="Institutional support contact email")
    CONTACT_US_NOTIFICATION_EMAIL: Optional[str] = Field(
        default=None,
        description="Comma-separated or single administration recipient email(s) for public Contact Us enquiry notifications; falls back to SUPPORT_CONTACT_EMAIL if unset",
    )
    CONTACT_US_RATE_LIMIT_PER_MINUTE: int = Field(
        default=5,
        description="Maximum public Contact Us enquiry submissions permitted per minute per client IP",
    )
    CONTACT_US_RATE_LIMIT_WINDOW_SECONDS: int = Field(
        default=60,
        description="Sliding window duration in seconds for Contact Us enquiry rate limiting",
    )

    # Asynchronous Email Outbox & Background Worker Settings (Phase 1 Hardening)
    EMAIL_ASYNC_DISPATCH: bool = Field(
        default=True,
        description="When True, emails are queued in durable email_outbox for background worker processing instead of blocking HTTP requests",
    )
    EMAIL_WORKER_POLL_INTERVAL_SECONDS: float = Field(
        default=2.0,
        description="Polling interval in seconds for email outbox background worker",
    )
    EMAIL_WORKER_BATCH_SIZE: int = Field(
        default=10,
        description="Batch size for email outbox processing per poll iteration",
    )
    EMAIL_WORKER_MAX_RETRIES: int = Field(
        default=3,
        description="Maximum retry attempts for transient email dispatch failures",
    )
    EMAIL_WORKER_ABANDONED_TIMEOUT_SECONDS: int = Field(
        default=300,
        description="Seconds before an unfinished PROCESSING job is considered abandoned and recovered",
    )
    EMAIL_WORKER_BACKOFF_BASE_SECONDS: float = Field(
        default=5.0,
        description="Base seconds for exponential backoff retry calculation",
    )
    EMAIL_WORKER_MAX_BACKOFF_SECONDS: float = Field(
        default=300.0,
        description="Maximum backoff ceiling in seconds for retries",
    )

    SCOPUS_SYNC_ENABLED: bool = Field(
        default=False,
        description="Enable scheduled weekly Scopus synchronization worker (requires ELSEVIER_API_KEY)",
    )
    ELSEVIER_API_KEY: Optional[str] = Field(
        default=None,
        description="Backend-only Elsevier / Scopus Developer API key (never exposed to clients or logs)",
    )
    ELSEVIER_INST_TOKEN: Optional[str] = Field(
        default=None,
        description="Optional institutional token (X-ELS-Insttoken) for subscribed off-campus entitlements",
    )
    ELSEVIER_API_BASE_URL: str = Field(
        default="https://api.elsevier.com",
        description="Base URL for Elsevier / Scopus REST APIs",
    )
    SCOPUS_SYNC_INTERVAL_DAYS: int = Field(
        default=7,
        description="Automatic Scopus synchronization interval in days (default: 7 for weekly sync)",
    )
    SCOPUS_SYNC_POLL_INTERVAL_SECONDS: int = Field(
        default=3600,
        description="Scheduler check cadence in seconds for due weekly Scopus synchronizations",
    )
    SCOPUS_WEEKLY_QUOTA_BUDGET: int = Field(
        default=5000,
        description="Conservative weekly API request safety budget per 7-day rolling window",
    )
    SCOPUS_REQUEST_TIMEOUT_SECONDS: float = Field(
        default=15.0,
        description="HTTP timeout in seconds for Elsevier Scopus API calls",
    )
    SCOPUS_MANUAL_REFRESH_COOLDOWN_MINUTES: int = Field(
        default=15,
        description="Minimum cooldown window in minutes between manual refreshes per researcher profile",
    )
    SCOPUS_MAX_RETRY_ATTEMPTS: int = Field(
        default=3,
        description="Maximum transient retry attempts for Scopus API requests",
    )
    SCOPUS_ALLOW_PUBLIC_DISPLAY: bool = Field(
        default=True,
        description="Allow Manager-verified Scopus summary and permitted bibliographic records on public ANVESHAN profiles",
    )
    SCOPUS_PUBLIC_EXPOSE_CITATIONS: bool = Field(
        default=True,
        description="Allow displaying verified total citations and h-index on public ANVESHAN profiles where licensed",
    )

    # SerpApi Google Scholar Author API (backend-only, never exposed to clients or logs)
    SERPAPI_API_KEY: Optional[str] = Field(
        default=None,
        description="Backend-only SerpApi API key for Google Scholar Author API",
    )
    GOOGLE_SCHOLAR_PROVIDER_API_KEY: Optional[str] = Field(
        default=None,
        description="Legacy alias for backend-only SerpApi Google Scholar Author API key",
    )
    GOOGLE_SCHOLAR_PROVIDER_BASE_URL: str = Field(
        default="https://serpapi.com/search.json",
        description="Fixed base URL for SerpApi Google Scholar Author API",
    )
    GOOGLE_SCHOLAR_REQUEST_TIMEOUT_SECONDS: float = Field(
        default=12.0,
        description="HTTP read timeout in seconds for SerpApi Google Scholar Author API requests",
    )
    SERPAPI_FETCH_MAX_PER_MINUTE: int = Field(
        default=5,
        description="Maximum SerpApi Google Scholar fetch requests per supervisor per minute",
    )

    @property
    def is_production(self) -> bool:
        """
        Check whether the current runtime environment is production.
        """
        return (self.NODE_ENV or "").strip().lower() in ("production", "prod")

    @property
    def sync_database_url(self) -> str:
        """
        Normalize standard postgresql:// or postgres:// URI to postgresql+psycopg://
        for modern SQLAlchemy 2.x + psycopg v3 driver.
        """
        url = self.DATABASE_URL
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+psycopg://", 1)
        if url.startswith("postgresql://") and not url.startswith("postgresql+"):
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url

    @property
    def cors_origins(self) -> List[str]:
        if not self.CORS_ORIGIN:
            base = ["http://localhost:5173", "http://127.0.0.1:5173"]
        else:
            base = [origin.strip() for origin in self.CORS_ORIGIN.split(",") if origin.strip()]
        resolved = list(base)
        for origin in base:
            if "localhost" in origin:
                resolved.append(origin.replace("localhost", "127.0.0.1"))
            elif "127.0.0.1" in origin:
                resolved.append(origin.replace("127.0.0.1", "localhost"))
        return list(dict.fromkeys(resolved))


# Cached singleton settings instance
settings = Settings()
