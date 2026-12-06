"""
Elsevier / Scopus REST API Client for ANVESHAN (Backend Only).

Handles authenticated requests (`X-ELS-APIKey` and optional `X-ELS-Insttoken`),
rate-limit header telemetry, bounded transient retries, and explicit entitlement
detection across:
- Author Retrieval API (`/content/author/author_id/{id}`, `STANDARD` and `METRICS`)
- Scopus Search API (`/content/search/scopus`, `COMPLETE` with `STANDARD` fallback)
- Abstract Retrieval API (`/content/abstract/scopus_id/{id}`)
- Citation Overview API (`/content/abstract/citations`)

Never logs or exposes API keys or institutional tokens.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
import time
from typing import Any, Callable, Dict, List, Optional
import httpx

from app.core.config import settings

logger = logging.getLogger("vyasa.anveshan.scopus")


class ScopusClientError(Exception):
    """Base error for Elsevier Scopus API operations (secret-safe)."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "SCOPUS_API_ERROR",
        http_status: Optional[int] = None,
        elsevier_error_code: Optional[str] = None,
        elsevier_error_detail: Optional[str] = None,
        rate_limit_limit: Optional[int] = None,
        rate_limit_remaining: Optional[int] = None,
        rate_limit_reset_at: Optional[datetime] = None,
    ):
        super().__init__(message)
        self.message = message
        self.code = code
        self.http_status = http_status
        self.elsevier_error_code = elsevier_error_code
        self.elsevier_error_detail = elsevier_error_detail
        self.rate_limit_limit = rate_limit_limit
        self.rate_limit_remaining = rate_limit_remaining
        self.rate_limit_reset_at = rate_limit_reset_at


class ScopusConfigurationError(ScopusClientError):
    """Raised when live Scopus API access is requested without configured credentials."""


class ScopusAuthError(ScopusClientError):
    """Raised when Elsevier rejects credentials (invalid/revoked API key, HTTP 401 AUTHENTICATION_ERROR)."""


class ScopusEntitlementError(ScopusClientError):
    """Raised when an endpoint or view returns 401 AUTHORIZATION_ERROR / 403 due to subscription entitlements."""


class ScopusRateLimitError(ScopusClientError):
    """Raised when Elsevier returns 429 or weekly safety quota is exhausted."""


class ScopusNotFoundError(ScopusClientError):
    """Raised when a Scopus Author ID or publication is not found (404)."""


@dataclass
class ScopusRateLimitInfo:
    limit: Optional[int] = None
    remaining: Optional[int] = None
    reset_at: Optional[datetime] = None


@dataclass
class ScopusAuthorLookupResult:
    scopus_author_id: str
    scopus_author_eid: Optional[str] = None
    full_name: Optional[str] = None
    affiliation_name: Optional[str] = None
    affiliation_id: Optional[str] = None
    subject_areas: List[str] = field(default_factory=list)
    profile_url: Optional[str] = None
    orcid: Optional[str] = None
    total_publications: Optional[int] = None
    total_citations: Optional[int] = None
    h_index: Optional[int] = None
    metrics_entitlement_status: str = "UNKNOWN"
    author_retrieval_entitlement_status: str = "AVAILABLE"
    publication_derived_metrics: bool = False
    http_status: Optional[int] = None
    elsevier_error_code: Optional[str] = None
    elsevier_error_detail: Optional[str] = None
    entitlement_note: Optional[str] = None
    api_requests_made: int = 0
    retries_attempted: int = 0
    rate_limit: ScopusRateLimitInfo = field(default_factory=ScopusRateLimitInfo)
    recent_publications: List[Dict[str, Any]] = field(default_factory=list)
    co_authors: List[str] = field(default_factory=list)


@dataclass
class ScopusPublicationPayload:
    scopus_eid: Optional[str]
    scopus_pub_id: Optional[str]
    doi: Optional[str]
    title: str
    source_title: Optional[str]
    issn: Optional[str]
    publication_date: Optional[str]
    publication_year: Optional[int]
    document_type: Optional[str]
    cited_by_count: int
    co_authors: List[Dict[str, Any]]
    scopus_link_url: Optional[str]
    open_access_flag: Optional[bool]


@dataclass
class ScopusPublicationsFetchResult:
    publications: List[ScopusPublicationPayload]
    search_view_used: str = "COMPLETE"
    total_results_reported: int = 0
    api_requests_made: int = 0
    retries_attempted: int = 0
    entitlement_note: Optional[str] = None
    rate_limit: ScopusRateLimitInfo = field(default_factory=ScopusRateLimitInfo)


@dataclass
class ScopusCitationOverviewResult:
    yearly_citations: Dict[str, int]
    citations_entitlement_status: str = "AVAILABLE"
    entitlement_note: Optional[str] = None
    api_requests_made: int = 0
    retries_attempted: int = 0
    rate_limit: ScopusRateLimitInfo = field(default_factory=ScopusRateLimitInfo)
    recent_publications: List[Dict[str, Any]] = field(default_factory=list)
    co_authors: List[str] = field(default_factory=list)


def _parse_int(val: Any) -> Optional[int]:
    if isinstance(val, dict):
        val = val.get("$")
    if val is None or val == "":
        return None
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def _parse_rate_limit(headers: httpx.Headers) -> ScopusRateLimitInfo:
    limit = _parse_int(headers.get("X-RateLimit-Limit") or headers.get("x-ratelimit-limit"))
    remaining = _parse_int(
        headers.get("X-RateLimit-Remaining") or headers.get("x-ratelimit-remaining")
    )
    reset_raw = _parse_int(headers.get("X-RateLimit-Reset") or headers.get("x-ratelimit-reset"))
    reset_at: Optional[datetime] = None
    if reset_raw is not None:
        # Elsevier reset epoch may be seconds or milliseconds
        epoch_sec = reset_raw / 1000.0 if reset_raw > 10_000_000_000 else float(reset_raw)
        try:
            reset_at = datetime.fromtimestamp(epoch_sec, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            reset_at = None
    return ScopusRateLimitInfo(limit=limit, remaining=remaining, reset_at=reset_at)


def _extract_scopus_link(links: Any, fallback_url: Optional[str] = None) -> Optional[str]:
    if isinstance(links, list):
        for item in links:
            if isinstance(item, dict) and item.get("@ref") in {"scopus", "author-profile", "self"}:
                href = item.get("@href")
                if href and "scopus.com" in str(href):
                    return str(href)
    return fallback_url


def _extract_elsevier_error(resp: httpx.Response) -> tuple[Optional[str], str]:
    """Extracts sanitized Elsevier error code & text without leaking secrets."""
    header_status = (resp.headers.get("X-ELS-Status") or resp.headers.get("x-els-status") or "").strip()
    els_code: Optional[str] = None
    els_text: Optional[str] = None

    try:
        payload = resp.json()
        if isinstance(payload, dict):
            svc_status = (payload.get("service-error") or {}).get("status") or {}
            if isinstance(svc_status, dict):
                els_code = str(svc_status.get("statusCode") or "").strip() or None
                els_text = str(svc_status.get("statusText") or "").strip() or None
            if not els_text and payload.get("error"):
                els_text = str(payload.get("error")).strip()
            if not els_code and payload.get("error-response"):
                err_resp = payload.get("error-response") or {}
                if isinstance(err_resp, dict):
                    els_code = str(err_resp.get("error-code") or "").strip() or None
                    els_text = str(err_resp.get("error-message") or "").strip() or els_text
    except Exception:
        raw_txt = (resp.text or "").strip()
        if raw_txt:
            els_text = raw_txt[:240]

    detail = els_text or header_status or f"HTTP {resp.status_code}"
    if els_code and els_code not in detail:
        summary = f"{els_code}: {detail}"
    else:
        summary = detail
    return els_code, summary[:320]


class ElsevierScopusClient:
    """HTTP client encapsulating Elsevier/Scopus REST requests, retries, and quota headers."""

    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        inst_token: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
        max_retries: Optional[int] = None,
        transport: Optional[httpx.BaseTransport] = None,
        sleep_fn: Callable[[float], None] = time.sleep,
    ):
        self._api_key = (api_key if api_key is not None else settings.ELSEVIER_API_KEY or "").strip()
        self._inst_token = (
            inst_token if inst_token is not None else settings.ELSEVIER_INST_TOKEN or ""
        ).strip()
        self.base_url = (base_url or settings.ELSEVIER_API_BASE_URL).rstrip("/")
        self.timeout_seconds = (
            timeout_seconds if timeout_seconds is not None else settings.SCOPUS_REQUEST_TIMEOUT_SECONDS
        )
        self.max_retries = (
            max_retries if max_retries is not None else settings.SCOPUS_MAX_RETRY_ATTEMPTS
        )
        self._transport = transport
        self._sleep = sleep_fn

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key)

    @property
    def has_inst_token(self) -> bool:
        return bool(self._inst_token)

    def _headers(self) -> Dict[str, str]:
        if not self._api_key:
            raise ScopusConfigurationError(
                "Elsevier Scopus API key is not configured on the backend (ELSEVIER_API_KEY).",
                code="SCOPUS_NOT_CONFIGURED",
            )
        hdrs = {
            "X-ELS-APIKey": self._api_key,
            "Accept": "application/json",
            "User-Agent": "VYASA-ANVESHAN-CSJMU/1.0",
        }
        if self._inst_token:
            hdrs["X-ELS-Insttoken"] = self._inst_token
        return hdrs

    def _get_json(
        self, path: str, *, params: Optional[Dict[str, Any]] = None
    ) -> tuple[Dict[str, Any], ScopusRateLimitInfo, int]:
        headers = self._headers()
        url = f"{self.base_url}{path}"
        retries = 0
        last_rate_limit = ScopusRateLimitInfo()

        with httpx.Client(timeout=self.timeout_seconds, transport=self._transport) as client:
            for attempt in range(self.max_retries):
                try:
                    resp = client.get(url, params=params, headers=headers)
                    last_rate_limit = _parse_rate_limit(resp.headers)

                    if resp.status_code == 200:
                        return resp.json(), last_rate_limit, retries

                    if resp.status_code == 404:
                        els_code, els_detail = _extract_elsevier_error(resp)
                        raise ScopusNotFoundError(
                            "Requested Scopus author or publication record was not found.",
                            code="SCOPUS_NOT_FOUND",
                            http_status=404,
                            elsevier_error_code=els_code,
                            elsevier_error_detail=els_detail,
                            rate_limit_limit=last_rate_limit.limit,
                            rate_limit_remaining=last_rate_limit.remaining,
                            rate_limit_reset_at=last_rate_limit.reset_at,
                        )

                    if resp.status_code in (401, 403):
                        els_code, els_detail = _extract_elsevier_error(resp)
                        upper_detail = els_detail.upper()
                        # Distinguish credential/API key failure (401 AUTHENTICATION_ERROR / INVALID_APIKEY)
                        # from endpoint/view entitlement restriction (AUTHORIZATION_ERROR / 403 insufficient tier)
                        is_cred_failure = resp.status_code == 401 and (
                            (els_code == "AUTHENTICATION_ERROR" and "insufficient" not in els_detail.lower())
                            or "INVALID_APIKEY" in upper_detail
                            or "APIKEY" in upper_detail
                        )
                        if is_cred_failure:
                            logger.warning(
                                "Elsevier Scopus API authentication failure on %s: HTTP %s (%s)",
                                path,
                                resp.status_code,
                                els_detail,
                            )
                            raise ScopusAuthError(
                                f"Elsevier API authentication failed (HTTP 401). Verify backend ELSEVIER_API_KEY ({els_detail}).",
                                code="SCOPUS_AUTH_FAILED",
                                http_status=401,
                                elsevier_error_code=els_code,
                                elsevier_error_detail=els_detail,
                                rate_limit_limit=last_rate_limit.limit,
                                rate_limit_remaining=last_rate_limit.remaining,
                                rate_limit_reset_at=last_rate_limit.reset_at,
                            )
                        logger.info(
                            "Elsevier Scopus endpoint/view entitlement restriction on %s: HTTP %s (%s)",
                            path,
                            resp.status_code,
                            els_detail,
                        )
                        raise ScopusEntitlementError(
                            f"Elsevier API access denied for {path} (HTTP {resp.status_code}: {els_detail}). Institutional Token or higher entitlement required.",
                            code="SCOPUS_ENTITLEMENT_RESTRICTED",
                            http_status=resp.status_code,
                            elsevier_error_code=els_code,
                            elsevier_error_detail=els_detail,
                            rate_limit_limit=last_rate_limit.limit,
                            rate_limit_remaining=last_rate_limit.remaining,
                            rate_limit_reset_at=last_rate_limit.reset_at,
                        )

                    if resp.status_code == 429:
                        els_code, els_detail = _extract_elsevier_error(resp)
                        raise ScopusRateLimitError(
                            f"Elsevier API rate limit or weekly quota exceeded (HTTP 429: {els_detail}).",
                            code="SCOPUS_RATE_LIMITED",
                            http_status=429,
                            elsevier_error_code=els_code,
                            elsevier_error_detail=els_detail,
                            rate_limit_limit=last_rate_limit.limit,
                            rate_limit_remaining=last_rate_limit.remaining,
                            rate_limit_reset_at=last_rate_limit.reset_at,
                        )

                    if resp.status_code >= 500 and attempt + 1 < self.max_retries:
                        retries += 1
                        self._sleep(min(2.0 ** attempt, 4.0))
                        continue

                    els_code, els_detail = _extract_elsevier_error(resp)
                    raise ScopusClientError(
                        f"Elsevier API returned HTTP {resp.status_code} ({els_detail}).",
                        code="SCOPUS_HTTP_ERROR",
                        http_status=resp.status_code,
                        elsevier_error_code=els_code,
                        elsevier_error_detail=els_detail,
                        rate_limit_limit=last_rate_limit.limit,
                        rate_limit_remaining=last_rate_limit.remaining,
                        rate_limit_reset_at=last_rate_limit.reset_at,
                    )
                except httpx.TimeoutException as exc:
                    if attempt + 1 < self.max_retries:
                        retries += 1
                        self._sleep(min(2.0 ** attempt, 4.0))
                        continue
                    raise ScopusClientError(
                        "Timed out while waiting for Elsevier Scopus API.",
                        code="SCOPUS_TIMEOUT",
                    ) from exc
                except httpx.RequestError as exc:
                    if attempt + 1 < self.max_retries:
                        retries += 1
                        self._sleep(min(2.0 ** attempt, 4.0))
                        continue
                    raise ScopusClientError(
                        "Network error while contacting Elsevier Scopus API.",
                        code="SCOPUS_NETWORK_ERROR",
                    ) from exc

        raise ScopusClientError("Exhausted Scopus API retries.", code="SCOPUS_RETRY_EXHAUSTED")

    def _lookup_author_identity_from_abstracts(
        self,
        clean_id: str,
        pubs: List[ScopusPublicationPayload],
        *,
        max_probes: int = 8,
    ) -> tuple[Optional[str], Optional[str], Optional[str], int, int]:
        """
        Inspects accessible Abstract Retrieval (`view=META`) responses to resolve the author's
        canonical name and affiliation ONLY when Elsevier explicitly returns an author entry
        matching `@auid == clean_id` (no guessing or fabrication).
        """
        reqs = 0
        rets = 0
        probed_creators: set[str] = set()
        probes = 0
        best_name: Optional[str] = None
        best_aff_id: Optional[str] = None
        matched_creator: Optional[str] = None
        for p in pubs:
            if not p.scopus_pub_id or probes >= max_probes:
                continue
            first_creator = p.co_authors[0].get("authname", "") if p.co_authors else ""
            if first_creator and first_creator in probed_creators and first_creator != matched_creator:
                continue
            if matched_creator and first_creator and first_creator != matched_creator:
                continue
            if first_creator:
                probed_creators.add(first_creator)
            probes += 1
            try:
                abs_data, _, r = self._get_json(
                    f"/content/abstract/scopus_id/{p.scopus_pub_id}",
                    params={"view": "META"},
                )
                reqs += 1
                rets += r
            except ScopusClientError:
                reqs += 1
                continue

            root = abs_data.get("abstracts-retrieval-response") or {}
            core = root.get("coredata") or {}
            dc_creator = core.get("dc:creator") or {}
            authors = dc_creator.get("author") if isinstance(dc_creator, dict) else []
            if isinstance(authors, dict):
                authors = [authors]
            if not isinstance(authors, list):
                continue

            raw_affs = root.get("affiliation") or []
            if isinstance(raw_affs, dict):
                raw_affs = [raw_affs]
            aff_by_id: Dict[str, str] = {}
            fallback_aff: Optional[str] = None
            for aff_item in raw_affs:
                if isinstance(aff_item, dict):
                    nm = aff_item.get("affilname")
                    if nm and not fallback_aff:
                        fallback_aff = str(nm)
                    if nm and aff_item.get("@id"):
                        aff_by_id[str(aff_item.get("@id"))] = str(nm)

            for auth in authors:
                if not isinstance(auth, dict):
                    continue
                if str(auth.get("@auid") or "").strip() != clean_id:
                    continue
                pref = auth.get("preferred-name") or {}
                given = auth.get("ce:given-name") or pref.get("ce:given-name") or ""
                surname = auth.get("ce:surname") or pref.get("ce:surname") or ""
                indexed = auth.get("ce:indexed-name") or pref.get("ce:indexed-name") or ""
                full_name = f"{given} {surname}".strip() or indexed or None

                auth_aff = auth.get("affiliation") or {}
                if isinstance(auth_aff, list):
                    auth_aff = auth_aff[0] if auth_aff else {}
                auth_aff_id = (
                    str(auth_aff.get("@id") or "").strip()
                    if isinstance(auth_aff, dict)
                    else ""
                )
                aff_name = aff_by_id.get(auth_aff_id) or (
                    fallback_aff if len(raw_affs) == 1 else None
                )
                best_name = best_name or full_name
                best_aff_id = best_aff_id or (auth_aff_id or None)
                matched_creator = first_creator or matched_creator
                if aff_name:
                    return best_name, aff_name, best_aff_id, reqs, rets
        return best_name, None, best_aff_id, reqs, rets

    def fetch_author_profile(self, scopus_author_id: str) -> ScopusAuthorLookupResult:
        """
        Queries Author Retrieval API (`STANDARD` view + `METRICS` view probe).
        If Author Retrieval returns HTTP 401/403 entitlement restriction, transparently
        records the exact missing entitlement and retrieves available summary fields solely
        from accessible Scopus Search (`STANDARD`) and Abstract (`META`) endpoints without
        fabricating restricted metrics.
        """
        clean_id = scopus_author_id.strip()
        requests_made = 0
        retries = 0

        try:
            std_data, rl_std, r1 = self._get_json(
                f"/content/author/author_id/{clean_id}",
                params={"view": "STANDARD"},
            )
            requests_made += 1
            retries += r1
        except ScopusEntitlementError as author_exc:
            requests_made += 1
            # Do NOT fabricate Author Retrieval data; check accessible Scopus Search API (STANDARD)
            search_res = self.search_author_publications(clean_id, max_records=200)
            requests_made += search_res.api_requests_made
            retries += search_res.retries_attempted
            if search_res.total_results_reported == 0 and not search_res.publications:
                raise ScopusNotFoundError(
                    f"Author Retrieval API is restricted ({author_exc.http_status} {author_exc.elsevier_error_code or 'AUTHORIZATION_ERROR'}) and Scopus Search found 0 indexed documents for Author ID {clean_id}.",
                    code="SCOPUS_NOT_FOUND",
                    http_status=404,
                    elsevier_error_code=author_exc.elsevier_error_code,
                    elsevier_error_detail=author_exc.elsevier_error_detail,
                ) from author_exc

            resolved_name, resolved_aff, resolved_aff_id, m_reqs, m_rets = (
                self._lookup_author_identity_from_abstracts(clean_id, search_res.publications)
            )
            requests_made += m_reqs
            retries += m_rets
            all_docs_fetched = (
                len(search_res.publications) >= search_res.total_results_reported
                and search_res.total_results_reported > 0
            )
            computed_cites = (
                sum(p.cited_by_count for p in search_res.publications)
                if all_docs_fetched
                else None
            )
            note_parts = [
                f"Author Retrieval API (/content/author/author_id, views STANDARD & METRICS) returned HTTP {author_exc.http_status} ({author_exc.elsevier_error_detail or 'AUTHORIZATION_ERROR'} — requires Institutional Token or subscriber Author Retrieval entitlement).",
                f"Retrieved {search_res.total_results_reported} publication(s) from accessible Scopus Search API (view={search_res.search_view_used}).",
            ]
            if not resolved_name:
                note_parts.append(
                    "Author name/affiliation could not be verified from accessible first-author Abstract META records."
                )
            note_parts.append(
                "Author h-index remains unavailable until Author Retrieval METRICS entitlement is enabled."
            )
            recent_pubs = [
                {
                    "title": p.title,
                    "source_title": p.source_title,
                    "publication_year": p.publication_year,
                    "cited_by_count": p.cited_by_count,
                    "doi": p.doi,
                    "scopus_eid": p.scopus_eid,
                }
                for p in search_res.publications[:5]
                if p.title
            ]
            co_auths: List[str] = []
            seen_co: set[str] = set()
            for p in search_res.publications[:25]:
                for au in p.co_authors or []:
                    name = (
                        (au.get("authname") or au.get("name") or "").strip()
                        if isinstance(au, dict)
                        else ""
                    )
                    if name and name != resolved_name and name.lower() not in seen_co:
                        seen_co.add(name.lower())
                        co_auths.append(name)
                        if len(co_auths) >= 12:
                            break
                if len(co_auths) >= 12:
                    break
            return ScopusAuthorLookupResult(
                scopus_author_id=clean_id,
                full_name=resolved_name,
                affiliation_name=resolved_aff,
                affiliation_id=resolved_aff_id,
                profile_url=f"https://www.scopus.com/authid/detail.uri?authorId={clean_id}",
                total_publications=search_res.total_results_reported,
                total_citations=computed_cites,
                h_index=None,
                metrics_entitlement_status="ENTITLEMENT_RESTRICTED",
                author_retrieval_entitlement_status="ENTITLEMENT_RESTRICTED",
                publication_derived_metrics=True,
                http_status=author_exc.http_status,
                elsevier_error_code=author_exc.elsevier_error_code,
                elsevier_error_detail=author_exc.elsevier_error_detail,
                entitlement_note=" ".join(note_parts),
                api_requests_made=requests_made,
                retries_attempted=retries,
                rate_limit=search_res.rate_limit,
                recent_publications=recent_pubs,
                co_authors=co_auths,
            )

        root = std_data.get("author-retrieval-response")
        entry = root[0] if isinstance(root, list) and root else (root if isinstance(root, dict) else {})
        core = entry.get("coredata") or {}
        profile = entry.get("author-profile") or {}
        pref_name = profile.get("preferred-name") or {}

        given = pref_name.get("given-name") or ""
        surname = pref_name.get("surname") or ""
        indexed = pref_name.get("indexed-name") or ""
        full_name = f"{given} {surname}".strip() or indexed or None

        aff_current = profile.get("affiliation-current") or {}
        aff_node = aff_current.get("affiliation") if isinstance(aff_current, dict) else None
        if isinstance(aff_node, list):
            aff_node = aff_node[0] if aff_node else {}
        elif not isinstance(aff_node, dict):
            aff_node = aff_current if isinstance(aff_current, dict) else {}
        ip_doc = (aff_node.get("ip-doc") or {}) if isinstance(aff_node, dict) else {}
        aff_name = ip_doc.get("afdispname") or ip_doc.get("preferred-name")
        if isinstance(aff_name, dict):
            aff_name = aff_name.get("$")
        aff_id = aff_node.get("@affiliation-id") or aff_node.get("@id")

        raw_subjects = entry.get("subject-areas", {}).get("subject-area") or []
        if isinstance(raw_subjects, dict):
            raw_subjects = [raw_subjects]
        subject_areas = [
            str(s.get("$") or s.get("@abbrev") or "").strip()
            for s in raw_subjects
            if isinstance(s, dict) and (s.get("$") or s.get("@abbrev"))
        ]

        total_docs = _parse_int(core.get("document-count"))
        total_cites = _parse_int(core.get("citation-count"))
        if total_cites is None:
            total_cites = _parse_int(core.get("cited-by-count"))
        h_index: Optional[int] = None
        metrics_status = "UNKNOWN"
        entitlement_note: Optional[str] = None
        metrics_http_status: Optional[int] = None
        metrics_error_code: Optional[str] = None
        metrics_error_detail: Optional[str] = None
        latest_rl = rl_std

        # Explicitly verify METRICS entitlement (h-index & citation totals)
        try:
            met_data, rl_met, r2 = self._get_json(
                f"/content/author/author_id/{clean_id}",
                params={"view": "METRICS"},
            )
            requests_made += 1
            retries += r2
            latest_rl = rl_met
            m_root = met_data.get("author-retrieval-response")
            m_entry = m_root[0] if isinstance(m_root, list) and m_root else (m_root if isinstance(m_root, dict) else {})
            m_core = m_entry.get("coredata") or {}
            h_index = _parse_int(m_entry.get("h-index"))
            if h_index is None:
                h_index = _parse_int(m_core.get("h-index"))
            m_docs = _parse_int(m_core.get("document-count"))
            if m_docs is not None:
                total_docs = m_docs
            m_cites = _parse_int(m_core.get("citation-count"))
            if m_cites is None:
                m_cites = _parse_int(m_core.get("cited-by-count"))
            if m_cites is not None:
                total_cites = m_cites
            metrics_status = "AVAILABLE"
            if h_index is None:
                entitlement_note = "Author Retrieval METRICS response did not include an h-index value."
        except ScopusEntitlementError as exc:
            requests_made += 1
            metrics_status = "ENTITLEMENT_RESTRICTED"
            metrics_http_status = exc.http_status
            metrics_error_code = exc.elsevier_error_code
            metrics_error_detail = exc.elsevier_error_detail
            entitlement_note = exc.message
        except ScopusClientError as exc:
            requests_made += 1
            metrics_http_status = exc.http_status
            metrics_error_code = exc.elsevier_error_code
            metrics_error_detail = exc.elsevier_error_detail
            entitlement_note = exc.message

        return ScopusAuthorLookupResult(
            scopus_author_id=clean_id,
            scopus_author_eid=core.get("eid"),
            full_name=full_name,
            affiliation_name=str(aff_name) if aff_name else None,
            affiliation_id=str(aff_id) if aff_id else None,
            subject_areas=subject_areas,
            profile_url=_extract_scopus_link(
                core.get("link"),
                fallback_url=f"https://www.scopus.com/authid/detail.uri?authorId={clean_id}",
            ),
            orcid=core.get("orcid"),
            total_publications=total_docs,
            total_citations=total_cites,
            h_index=h_index,
            metrics_entitlement_status=metrics_status,
            http_status=metrics_http_status,
            elsevier_error_code=metrics_error_code,
            elsevier_error_detail=metrics_error_detail,
            entitlement_note=entitlement_note,
            api_requests_made=requests_made,
            retries_attempted=retries,
            rate_limit=latest_rl,
        )

    def search_author_publications(
        self, scopus_author_id: str, *, max_records: int = 200
    ) -> ScopusPublicationsFetchResult:
        """
        Retrieves publications for an author via Scopus Search API (`AU-ID(...)`).
        Uses `view=COMPLETE` (25/page, includes co-authors) and falls back cleanly
        to `view=STANDARD` when `COMPLETE` returns an entitlement error.
        """
        clean_id = scopus_author_id.strip()
        view_mode = "COMPLETE"
        count_per_page = 25
        start = 0
        requests_made = 0
        retries = 0
        total_reported = 0
        entitlement_note: Optional[str] = None
        last_rl = ScopusRateLimitInfo()
        items: List[ScopusPublicationPayload] = []

        while len(items) < max_records:
            try:
                data, rl, r = self._get_json(
                    "/content/search/scopus",
                    params={
                        "query": f"AU-ID({clean_id})",
                        "view": view_mode,
                        "count": count_per_page,
                        "start": start,
                        "sort": "-coverDate",
                    },
                )
                requests_made += 1
                retries += r
                last_rl = rl
            except ScopusEntitlementError as exc:
                requests_made += 1
                if view_mode == "COMPLETE":
                    view_mode = "STANDARD"
                    entitlement_note = (
                        "Scopus Search COMPLETE view restricted under current entitlement; using STANDARD view."
                    )
                    continue
                raise exc

            sr = data.get("search-results") or {}
            if total_reported == 0:
                total_reported = _parse_int(sr.get("opensearch:totalResults")) or 0
            entries = sr.get("entry") or []
            if not entries:
                break

            # Scopus returns a single placeholder error entry when zero matches exist
            if len(entries) == 1 and entries[0].get("error"):
                break

            for entry in entries:
                dc_id = str(entry.get("dc:identifier") or "")
                pub_id = dc_id.replace("SCOPUS_ID:", "").strip() or None
                cover_date = entry.get("prism:coverDate")
                pub_year: Optional[int] = None
                if isinstance(cover_date, str) and len(cover_date) >= 4 and cover_date[:4].isdigit():
                    pub_year = int(cover_date[:4])

                raw_authors = entry.get("author") or []
                co_authors: List[Dict[str, Any]] = []
                if isinstance(raw_authors, list):
                    for a in raw_authors:
                        if isinstance(a, dict):
                            co_authors.append(
                                {
                                    "authid": a.get("authid"),
                                    "authname": a.get("authname"),
                                    "surname": a.get("surname"),
                                    "given_name": a.get("given-name"),
                                }
                            )
                elif entry.get("dc:creator"):
                    co_authors.append({"authname": str(entry.get("dc:creator"))})

                oa_raw = entry.get("openaccessFlag")
                oa_flag: Optional[bool] = (
                    oa_raw if isinstance(oa_raw, bool) else (str(oa_raw).lower() == "true" if oa_raw is not None else None)
                )

                items.append(
                    ScopusPublicationPayload(
                        scopus_eid=entry.get("eid"),
                        scopus_pub_id=pub_id,
                        doi=entry.get("prism:doi"),
                        title=str(entry.get("dc:title") or "Untitled Publication").strip(),
                        source_title=entry.get("prism:publicationName"),
                        issn=entry.get("prism:issn") or entry.get("prism:eIssn"),
                        publication_date=cover_date if isinstance(cover_date, str) and len(cover_date) == 10 else None,
                        publication_year=pub_year,
                        document_type=entry.get("subtypeDescription") or entry.get("prism:aggregationType"),
                        cited_by_count=_parse_int(entry.get("citedby-count")) or 0,
                        co_authors=co_authors,
                        scopus_link_url=_extract_scopus_link(
                            entry.get("link"),
                            fallback_url=(
                                f"https://www.scopus.com/record/display.uri?eid={entry.get('eid')}&origin=resultslist"
                                if entry.get("eid")
                                else None
                            ),
                        ),
                        open_access_flag=oa_flag,
                    )
                )

            start += len(entries)
            if start >= total_reported or start >= 5000:
                break

        return ScopusPublicationsFetchResult(
            publications=items,
            search_view_used=view_mode,
            total_results_reported=total_reported,
            api_requests_made=requests_made,
            retries_attempted=retries,
            entitlement_note=entitlement_note,
            rate_limit=last_rl,
        )

    def fetch_citation_overview(
        self,
        scopus_pub_ids: List[str],
        *,
        start_year: int,
        end_year: int,
    ) -> ScopusCitationOverviewResult:
        """
        Queries Abstract Citation Overview API (`/content/abstract/citations`)
        in batches of 25 Scopus IDs for year-by-year citation counts.
        Degrades cleanly if HTTP 401/403 entitlement restriction occurs.
        """
        clean_ids = [sid.strip() for sid in scopus_pub_ids if sid and sid.strip()]
        if not clean_ids:
            return ScopusCitationOverviewResult(
                yearly_citations={},
                citations_entitlement_status="AVAILABLE",
            )

        yearly: Dict[str, int] = {}
        requests_made = 0
        retries = 0
        last_rl = ScopusRateLimitInfo()

        for idx in range(0, len(clean_ids), 25):
            batch = clean_ids[idx : idx + 25]
            try:
                data, rl, r = self._get_json(
                    "/content/abstract/citations",
                    params={
                        "scopus_id": ",".join(batch),
                        "date": f"{start_year}-{end_year}",
                    },
                )
                requests_made += 1
                retries += r
                last_rl = rl
            except ScopusEntitlementError as exc:
                requests_made += 1
                return ScopusCitationOverviewResult(
                    yearly_citations={},
                    citations_entitlement_status="ENTITLEMENT_RESTRICTED",
                    entitlement_note=exc.message,
                    api_requests_made=requests_made,
                    retries_attempted=retries,
                    rate_limit=last_rl,
                )

            root = data.get("abstract-citations-response") or {}
            cte = root.get("citeColumnTotalXML", {}).get("citeCountHeader", {})
            col_heads = cte.get("columnHeading") or []
            col_totals = cte.get("columnTotal") or []
            if isinstance(col_heads, list) and isinstance(col_totals, list):
                for yr_node, tot_node in zip(col_heads, col_totals):
                    yr = str(yr_node.get("$") if isinstance(yr_node, dict) else yr_node).strip()
                    cnt = _parse_int(tot_node.get("$") if isinstance(tot_node, dict) else tot_node)
                    if yr.isdigit() and cnt is not None:
                        yearly[yr] = yearly.get(yr, 0) + cnt

        return ScopusCitationOverviewResult(
            yearly_citations=yearly,
            citations_entitlement_status="AVAILABLE",
            api_requests_made=requests_made,
            retries_attempted=retries,
            rate_limit=last_rl,
        )

    def check_entitlements(self, probe_author_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Explicitly verifies what Elsevier Scopus endpoints & views work with current
        backend credentials without assuming capabilities.
        """
        if not self.is_configured:
            return {
                "configured": False,
                "has_inst_token": False,
                "verified_at": datetime.now(timezone.utc).isoformat(),
                "endpoints": {
                    "author_retrieval_standard": "UNCONFIGURED",
                    "author_retrieval_metrics": "UNCONFIGURED",
                    "scopus_search_complete": "UNCONFIGURED",
                    "scopus_search_standard": "UNCONFIGURED",
                    "abstract_retrieval": "UNCONFIGURED",
                    "citation_overview": "UNCONFIGURED",
                },
                "message": "ELSEVIER_API_KEY is not configured on backend.",
            }

        test_id = (probe_author_id or "57194700845").strip()
        results: Dict[str, str] = {}
        endpoint_details: Dict[str, Dict[str, Any]] = {}
        rl_summary: Dict[str, Any] = {}

        def _probe(name: str, path: str, params: Dict[str, Any]):
            try:
                _, rl, _ = self._get_json(path, params=params)
                results[name] = "AVAILABLE"
                endpoint_details[name] = {
                    "status": "AVAILABLE",
                    "http_status": 200,
                    "elsevier_error_code": None,
                    "detail": "OK",
                }
                if rl.limit is not None:
                    rl_summary[name] = {
                        "limit": rl.limit,
                        "remaining": rl.remaining,
                        "reset_at": rl.reset_at.isoformat() if rl.reset_at else None,
                    }
            except ScopusAuthError as exc:
                results[name] = "AUTH_FAILED"
                endpoint_details[name] = {
                    "status": "AUTH_FAILED",
                    "http_status": exc.http_status,
                    "elsevier_error_code": exc.elsevier_error_code,
                    "detail": exc.elsevier_error_detail or exc.message,
                }
            except ScopusEntitlementError as exc:
                results[name] = "ENTITLEMENT_RESTRICTED"
                endpoint_details[name] = {
                    "status": "ENTITLEMENT_RESTRICTED",
                    "http_status": exc.http_status,
                    "elsevier_error_code": exc.elsevier_error_code,
                    "detail": exc.elsevier_error_detail or exc.message,
                }
            except ScopusRateLimitError as exc:
                results[name] = "RATE_LIMITED"
                endpoint_details[name] = {
                    "status": "RATE_LIMITED",
                    "http_status": exc.http_status,
                    "elsevier_error_code": exc.elsevier_error_code,
                    "detail": exc.elsevier_error_detail or exc.message,
                }
            except ScopusNotFoundError as exc:
                # 404 still proves endpoint auth succeeded cleanly
                results[name] = "AVAILABLE"
                endpoint_details[name] = {
                    "status": "AVAILABLE",
                    "http_status": 404,
                    "elsevier_error_code": exc.elsevier_error_code,
                    "detail": "Endpoint accessible (probe ID returned 404)",
                }
            except ScopusClientError as exc:
                results[name] = "ERROR"
                endpoint_details[name] = {
                    "status": "ERROR",
                    "http_status": exc.http_status,
                    "elsevier_error_code": exc.elsevier_error_code,
                    "detail": exc.elsevier_error_detail or exc.message,
                }

        _probe("author_retrieval_standard", f"/content/author/author_id/{test_id}", {"view": "STANDARD"})
        _probe("author_retrieval_metrics", f"/content/author/author_id/{test_id}", {"view": "METRICS"})
        _probe("scopus_search_complete", "/content/search/scopus", {"query": f"AU-ID({test_id})", "view": "COMPLETE", "count": 1})
        _probe("scopus_search_standard", "/content/search/scopus", {"query": f"AU-ID({test_id})", "view": "STANDARD", "count": 1})
        _probe("abstract_retrieval", "/content/abstract/scopus_id/105050461446", {"view": "META"})
        _probe("citation_overview", "/content/abstract/citations", {"scopus_id": "105050461446", "date": "2020-2026"})

        return {
            "configured": True,
            "has_inst_token": self.has_inst_token,
            "verified_at": datetime.now(timezone.utc).isoformat(),
            "endpoints": results,
            "endpoint_details": endpoint_details,
            "rate_limits": rl_summary,
        }
