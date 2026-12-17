"""
SHODHSETU Google Scholar Metrics Service (SerpApi Google Scholar Author API + Self-Reported Fallback).

Security & compliance invariants:
- Uses official SerpApi Google Scholar Author API (`engine=google_scholar_author`)
  with backend-only `SERPAPI_API_KEY` (never exposed to frontend, responses, or logs).
- Never scrapes Google Scholar directly, never bypasses CAPTCHAs/rate limits,
  and never fetches arbitrary user-provided URLs (SSRF prevention).
- Fixed SerpApi endpoint with `allow_redirects=False` and connect/read timeouts.
- Per-supervisor rate throttling to protect provider quota.
- When `SERPAPI_API_KEY` is unconfigured or SerpApi fails/quota-exhausts,
  provides an honest `SELF_REPORTED` manual entry fallback with explicit Supervisor
  confirmation.
- Strictly separated from Scopus (`SCOPUS` vs `GOOGLE_SCHOLAR`); failed attempts
  never erase previous successful snapshots.
"""
from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
import logging
import re
import threading
import time
from typing import Any, Deque, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse
import uuid

import requests
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.modules.anveshan.profile_extended_models import (
    AnveshanGoogleScholarMetricSnapshot,
    AnveshanSupervisorProfileDetail,
)
from app.modules.anveshan.profile_extended_schemas import (
    GoogleScholarFetchPreviewOut,
    GoogleScholarMetricsOut,
    GoogleScholarSaveMetricsRequest,
)
from app.modules.sama_veda.phd.dependencies import RequestAuditMeta
from app.modules.sama_veda.phd.models.registry import PhdSupervisor
from app.modules.sama_veda.phd.services.candidate_service import PhdValidationError

logger = logging.getLogger(__name__)

_SCHOLAR_HOST_RE = re.compile(r"^scholar\.google\.[a-z]{2,6}(\.[a-z]{2})?$", re.IGNORECASE)
_SCHOLAR_USER_RE = re.compile(r"^[A-Za-z0-9_-]{6,32}$")
_PROVIDER_ALLOWED_HOST_RE = re.compile(r"^([a-z0-9-]+\.)*serpapi\.com$", re.IGNORECASE)

_THROTTLE_LOCK = threading.Lock()
_FETCH_TIMESTAMPS: Dict[str, Deque[float]] = {}


def reset_google_scholar_throttle_for_tests() -> None:
    """Clear per-supervisor fetch rate-limit state during automated tests."""
    with _THROTTLE_LOCK:
        _FETCH_TIMESTAMPS.clear()


def _check_and_record_fetch_throttle(supervisor_id: uuid.UUID) -> None:
    max_per_min = max(1, int(getattr(settings, "SERPAPI_FETCH_MAX_PER_MINUTE", 5) or 5))
    now_mono = time.monotonic()
    key = str(supervisor_id)
    with _THROTTLE_LOCK:
        dq = _FETCH_TIMESTAMPS.setdefault(key, deque())
        while dq and (now_mono - dq[0]) > 60.0:
            dq.popleft()
        if len(dq) >= max_per_min:
            raise PermissionError(
                f"RATE_LIMITED: Maximum {max_per_min} Google Scholar fetch requests per minute reached. Please wait a moment."
            )
        dq.append(now_mono)


def _audit_service():
    from app.services.audit_service import CentralAuditService

    return CentralAuditService


def _get_serpapi_key() -> str:
    return (
        (getattr(settings, "SERPAPI_API_KEY", None) or "").strip()
        or (getattr(settings, "GOOGLE_SCHOLAR_PROVIDER_API_KEY", None) or "").strip()
    )


def _redact_secret(text: str, secret: str) -> str:
    if not secret:
        return text
    return text.replace(secret, "[REDACTED]")


def parse_and_validate_google_scholar_url(raw_url: str) -> Tuple[str, str]:
    """
    Validate a Google Scholar Citations profile URL and extract its `user` ID.
    Prevents SSRF by restricting scheme, host, port, path, and userinfo.
    Returns (canonical_profile_url, google_scholar_user_id).
    """
    cleaned = (raw_url or "").strip()
    if not cleaned:
        raise PhdValidationError("Google Scholar Profile URL is required.")

    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https"):
        raise PhdValidationError("Google Scholar Profile URL must use http:// or https://.")
    if parsed.username or parsed.password or parsed.port is not None:
        raise PhdValidationError("Google Scholar Profile URL contains invalid host or port.")

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname or not _SCHOLAR_HOST_RE.match(hostname):
        raise PhdValidationError(
            "URL must be an official Google Scholar domain (e.g., https://scholar.google.com/citations?user=...)."
        )

    if not parsed.path.startswith("/citations"):
        raise PhdValidationError(
            "URL must point to a Google Scholar citations profile (/citations?user=...)."
        )

    qs = parse_qs(parsed.query)
    user_vals = qs.get("user") or []
    user_id = user_vals[0].strip() if user_vals else ""
    if not user_id or not _SCHOLAR_USER_RE.match(user_id):
        raise PhdValidationError(
            "Google Scholar Profile URL is missing a valid 'user' profile identifier."
        )

    canonical_url = f"https://{hostname}/citations?user={user_id}"
    return canonical_url, user_id


def _to_int_opt(val: Any) -> Optional[int]:
    if val is None or isinstance(val, bool):
        return None
    try:
        num = int(str(val).replace(",", "").strip())
        return num if num >= 0 else None
    except Exception:
        return None


def _serialize_snapshot(row: AnveshanGoogleScholarMetricSnapshot) -> GoogleScholarMetricsOut:
    return GoogleScholarMetricsOut(
        id=row.id,
        google_scholar_user_id=row.google_scholar_user_id,
        profile_url=row.profile_url,
        h_index_all=row.h_index_all,
        h_index_since_2021=row.h_index_since_2021,
        citations_all=row.citations_all,
        citations_since_2021=row.citations_since_2021,
        i10_index_all=row.i10_index_all,
        i10_index_since_2021=row.i10_index_since_2021,
        source=row.source,
        retrieval_method=row.retrieval_method,
        status=row.status,
        error_message=row.error_message,
        confirmed_by_supervisor=row.confirmed_by_supervisor,
        fetched_at=row.fetched_at,
    )


class GoogleScholarMetricsService:
    """Service for SerpApi Google Scholar Author API retrieval, manual fallback, and snapshots."""

    @classmethod
    def get_latest_successful_snapshot(
        cls, db: Session, supervisor_id: uuid.UUID
    ) -> Optional[GoogleScholarMetricsOut]:
        rows = [
            r
            for r in db.scalars(
                select(AnveshanGoogleScholarMetricSnapshot)
                .where(
                    AnveshanGoogleScholarMetricSnapshot.supervisor_id == supervisor_id,
                    AnveshanGoogleScholarMetricSnapshot.status == "SUCCESS",
                )
                .order_by(AnveshanGoogleScholarMetricSnapshot.fetched_at.desc())
                .limit(1)
            ).all()
            if r.supervisor_id == supervisor_id and r.status == "SUCCESS"
        ]
        if not rows:
            return None
        rows.sort(key=lambda r: r.fetched_at, reverse=True)
        return _serialize_snapshot(rows[0])

    @classmethod
    def get_latest_attempt(
        cls, db: Session, supervisor_id: uuid.UUID
    ) -> Optional[GoogleScholarMetricsOut]:
        rows = [
            r
            for r in db.scalars(
                select(AnveshanGoogleScholarMetricSnapshot)
                .where(AnveshanGoogleScholarMetricSnapshot.supervisor_id == supervisor_id)
                .order_by(AnveshanGoogleScholarMetricSnapshot.fetched_at.desc())
                .limit(1)
            ).all()
            if r.supervisor_id == supervisor_id
        ]
        if not rows:
            return None
        rows.sort(key=lambda r: r.fetched_at, reverse=True)
        return _serialize_snapshot(rows[0])

    @classmethod
    def get_history(
        cls, db: Session, supervisor_id: uuid.UUID, limit: int = 20
    ) -> List[GoogleScholarMetricsOut]:
        rows = [
            r
            for r in db.scalars(
                select(AnveshanGoogleScholarMetricSnapshot)
                .where(AnveshanGoogleScholarMetricSnapshot.supervisor_id == supervisor_id)
                .order_by(AnveshanGoogleScholarMetricSnapshot.fetched_at.desc())
                .limit(limit)
            ).all()
            if r.supervisor_id == supervisor_id
        ]
        rows.sort(key=lambda r: r.fetched_at, reverse=True)
        return [_serialize_snapshot(r) for r in rows[:limit]]

    @classmethod
    def _record_failed_attempt(
        cls,
        db: Session,
        *,
        supervisor_id: uuid.UUID,
        user_id: str,
        canonical_url: str,
        status_code: str,
        error_message: str,
        now: datetime,
    ) -> None:
        snap = AnveshanGoogleScholarMetricSnapshot(
            id=uuid.uuid4(),
            supervisor_id=supervisor_id,
            google_scholar_user_id=user_id,
            profile_url=canonical_url,
            source="GOOGLE_SCHOLAR",
            retrieval_method="AUTOMATICALLY_FETCHED",
            status=status_code,
            error_message=error_message,
            confirmed_by_supervisor=False,
            fetched_at=now,
        )
        db.add(snap)
        db.commit()

    @classmethod
    def _call_permitted_provider(cls, user_id: str, api_key: str) -> Dict[str, Any]:
        """
        Call the official SerpApi Google Scholar Author API (`engine=google_scholar_author`).
        Never follows redirects, never fetches user-controlled hosts, and never logs credentials.
        """
        base_url = (
            getattr(settings, "GOOGLE_SCHOLAR_PROVIDER_BASE_URL", None)
            or "https://serpapi.com/search.json"
        ).strip()
        parsed_base = urlparse(base_url)
        if parsed_base.scheme.lower() != "https" or not _PROVIDER_ALLOWED_HOST_RE.match(
            parsed_base.hostname or ""
        ):
            raise RuntimeError("Configured SerpApi base URL is not permitted.")

        read_timeout = float(getattr(settings, "GOOGLE_SCHOLAR_REQUEST_TIMEOUT_SECONDS", 12.0) or 12.0)
        try:
            resp = requests.get(
                base_url,
                params={
                    "engine": "google_scholar_author",
                    "author_id": user_id,
                    "hl": "en",
                    "api_key": api_key,
                },
                timeout=(5.0, read_timeout),
                allow_redirects=False,
            )
        except requests.Timeout as exc:
            raise TimeoutError("SerpApi request timed out.") from exc
        except requests.RequestException as exc:
            raise RuntimeError(_redact_secret(f"SerpApi network error: {exc}", api_key)) from exc

        if resp.status_code == 429:
            raise PermissionError("QUOTA_OR_RATE_LIMIT: SerpApi rate limit or quota reached.")
        if resp.status_code in (401, 403):
            raise PermissionError(
                "AUTH_FAILED: SerpApi authentication failed or access restricted."
            )
        if resp.status_code != 200:
            raise RuntimeError(f"SerpApi returned HTTP {resp.status_code}.")

        try:
            data = resp.json()
        except ValueError as exc:
            raise RuntimeError("SerpApi returned an invalid JSON response.") from exc

        if isinstance(data, dict) and data.get("error"):
            err_txt = _redact_secret(str(data.get("error")), api_key)
            low = err_txt.lower()
            if any(k in low for k in ("run out of searches", "quota", "rate limit", "exceeded", "plan")):
                raise PermissionError(f"QUOTA_EXHAUSTED: {err_txt}")
            if any(k in low for k in ("invalid api key", "unauthorized", "captcha", "blocked")):
                raise PermissionError(f"ACCESS_RESTRICTED: {err_txt}")
            raise RuntimeError(err_txt)

        if not isinstance(data, dict):
            raise RuntimeError("Unexpected SerpApi response payload.")
        return data

    @classmethod
    def _extract_metrics_from_provider_payload(cls, data: Dict[str, Any]) -> Dict[str, Optional[int]]:
        cited_by = data.get("cited_by") if isinstance(data, dict) else None
        table = cited_by.get("table") if isinstance(cited_by, dict) else None
        if not isinstance(table, list):
            return {}

        out: Dict[str, Optional[int]] = {
            "citations_all": None,
            "citations_since_2021": None,
            "h_index_all": None,
            "h_index_since_2021": None,
            "i10_index_all": None,
            "i10_index_since_2021": None,
        }

        def _pick_since(metric_dict: Dict[str, Any]) -> Optional[int]:
            if "since_2021" in metric_dict:
                return _to_int_opt(metric_dict.get("since_2021"))
            since_key = next((k for k in metric_dict.keys() if str(k).startswith("since_")), None)
            return _to_int_opt(metric_dict.get(since_key)) if since_key else None

        for entry in table:
            if not isinstance(entry, dict):
                continue
            if "citations" in entry and isinstance(entry["citations"], dict):
                c = entry["citations"]
                out["citations_all"] = _to_int_opt(c.get("all"))
                out["citations_since_2021"] = _pick_since(c)
            elif "h_index" in entry and isinstance(entry["h_index"], dict):
                h = entry["h_index"]
                out["h_index_all"] = _to_int_opt(h.get("all"))
                out["h_index_since_2021"] = _pick_since(h)
            elif "i10_index" in entry and isinstance(entry["i10_index"], dict):
                i10 = entry["i10_index"]
                out["i10_index_all"] = _to_int_opt(i10.get("all"))
                out["i10_index_since_2021"] = _pick_since(i10)
        return out

    @classmethod
    def fetch_metrics_preview(
        cls,
        db: Session,
        *,
        supervisor: PhdSupervisor,
        google_scholar_url: str,
    ) -> GoogleScholarFetchPreviewOut:
        canonical_url, user_id = parse_and_validate_google_scholar_url(google_scholar_url)
        now = datetime.now(timezone.utc)
        api_key = _get_serpapi_key()

        if not api_key:
            msg = (
                "SERPAPI_API_KEY is not configured on the backend. Please inspect your Google Scholar "
                "profile using the verified link and enter your metrics manually."
            )
            cls._record_failed_attempt(
                db,
                supervisor_id=supervisor.id,
                user_id=user_id,
                canonical_url=canonical_url,
                status_code="PROVIDER_UNAVAILABLE",
                error_message=msg,
                now=now,
            )
            return GoogleScholarFetchPreviewOut(
                status="PROVIDER_UNAVAILABLE",
                retrieval_method="SELF_REPORTED",
                manual_fallback_required=True,
                message=msg,
                google_scholar_user_id=user_id,
                canonical_profile_url=canonical_url,
                fetched_at=now,
            )

        try:
            _check_and_record_fetch_throttle(supervisor.id)
            payload = cls._call_permitted_provider(user_id, api_key)
            metrics = cls._extract_metrics_from_provider_payload(payload)
            if not any(v is not None for v in metrics.values()):
                raise RuntimeError("SerpApi response did not include Google Scholar citation metrics.")
            return GoogleScholarFetchPreviewOut(
                status="SUCCESS",
                retrieval_method="AUTOMATICALLY_FETCHED",
                manual_fallback_required=False,
                message="Google Scholar metrics retrieved via SerpApi. Review the values and confirm to save.",
                google_scholar_user_id=user_id,
                canonical_profile_url=canonical_url,
                h_index_all=metrics.get("h_index_all"),
                h_index_since_2021=metrics.get("h_index_since_2021"),
                citations_all=metrics.get("citations_all"),
                citations_since_2021=metrics.get("citations_since_2021"),
                i10_index_all=metrics.get("i10_index_all"),
                i10_index_since_2021=metrics.get("i10_index_since_2021"),
                fetched_at=now,
            )
        except PermissionError as exc:
            msg = _redact_secret(
                f"SerpApi access or quota restriction ({exc}). Previous saved metrics remain preserved; use manual fallback below if needed.",
                api_key,
            )
            cls._record_failed_attempt(
                db,
                supervisor_id=supervisor.id,
                user_id=user_id,
                canonical_url=canonical_url,
                status_code="ACCESS_RESTRICTED",
                error_message=msg,
                now=now,
            )
            return GoogleScholarFetchPreviewOut(
                status="ACCESS_RESTRICTED",
                retrieval_method="SELF_REPORTED",
                manual_fallback_required=True,
                message=msg,
                google_scholar_user_id=user_id,
                canonical_profile_url=canonical_url,
                fetched_at=now,
            )
        except Exception as exc:
            safe_err = _redact_secret(str(exc), api_key)
            logger.warning("SerpApi Google Scholar retrieval failed for %s: %s", supervisor.id, safe_err)
            msg = f"Automated Google Scholar retrieval unavailable ({safe_err}). Previous saved metrics remain preserved; use manual fallback below if needed."
            cls._record_failed_attempt(
                db,
                supervisor_id=supervisor.id,
                user_id=user_id,
                canonical_url=canonical_url,
                status_code="FAILED",
                error_message=msg,
                now=now,
            )
            return GoogleScholarFetchPreviewOut(
                status="FAILED",
                retrieval_method="SELF_REPORTED",
                manual_fallback_required=True,
                message=msg,
                google_scholar_user_id=user_id,
                canonical_profile_url=canonical_url,
                fetched_at=now,
            )

    @classmethod
    def save_metrics_snapshot(
        cls,
        db: Session,
        *,
        supervisor: PhdSupervisor,
        payload: GoogleScholarSaveMetricsRequest,
        actor_user_id: Optional[uuid.UUID],
        audit_meta: RequestAuditMeta,
    ) -> GoogleScholarMetricsOut:
        canonical_url, user_id = parse_and_validate_google_scholar_url(payload.google_scholar_url)
        now = datetime.now(timezone.utc)

        detail = db.scalar(
            select(AnveshanSupervisorProfileDetail).where(
                AnveshanSupervisorProfileDetail.supervisor_id == supervisor.id
            )
        )
        if detail is None:
            detail = AnveshanSupervisorProfileDetail(
                id=uuid.uuid4(),
                supervisor_id=supervisor.id,
                google_scholar_url=canonical_url,
            )
            db.add(detail)
        else:
            detail.google_scholar_url = canonical_url
            db.add(detail)

        snap = AnveshanGoogleScholarMetricSnapshot(
            id=uuid.uuid4(),
            supervisor_id=supervisor.id,
            google_scholar_user_id=user_id,
            profile_url=canonical_url,
            h_index_all=payload.h_index_all,
            h_index_since_2021=payload.h_index_since_2021,
            citations_all=payload.citations_all,
            citations_since_2021=payload.citations_since_2021,
            i10_index_all=payload.i10_index_all,
            i10_index_since_2021=payload.i10_index_since_2021,
            source="GOOGLE_SCHOLAR",
            retrieval_method=payload.retrieval_method,
            status="SUCCESS",
            confirmed_by_supervisor=True,
            fetched_at=now,
        )
        db.add(snap)
        db.flush()

        _audit_service().log_event(
            db,
            action="SUPERVISOR_GOOGLE_SCHOLAR_METRICS_SAVED",
            module="ANVESHAN_SUPERVISOR_PROFILE",
            entity_name="anveshan_google_scholar_metric_snapshots",
            entity_id=str(snap.id),
            actor_user_id=actor_user_id,
            details={
                "supervisor_id": str(supervisor.id),
                "google_scholar_user_id": user_id,
                "retrieval_method": payload.retrieval_method,
                "h_index_all": payload.h_index_all,
                "citations_all": payload.citations_all,
            },
            ip_address=audit_meta.ip_address,
            user_agent=audit_meta.user_agent,
            commit=False,
        )
        db.commit()
        db.refresh(snap)
        return _serialize_snapshot(snap)
