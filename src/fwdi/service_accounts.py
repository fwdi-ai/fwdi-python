"""Scoped Service Account authentication, OAuth 2.1 / RFC 8693 token exchange, and Phase B contract primitives."""

from __future__ import annotations

import asyncio
import json
import os
import threading
import time
import urllib.parse
import uuid
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from fwdi.contracts import CLIExitCode, redact_text

DEFAULT_AUTH_URL = "https://auth.fwdi.ai"
DEFAULT_TEST_AUTH_URL = "https://auth.test.fwdi.ai"
OAUTH_TOKEN_EXCHANGE_GRANT = "urn:ietf:params:oauth:grant-type:token-exchange"
JWT_TOKEN_TYPE_URI = "urn:ietf:params:oauth:token-type:jwt"
DEFAULT_K8S_SA_TOKEN_PATH = "/var/run/secrets/kubernetes.io/serviceaccount/token"


def default_auth_url(base_url: str | None = None) -> str:
    """Resolve the Forward Identity / OAuth 2.1 token host for a given API base URL."""
    explicit = (os.getenv("FWDI_AUTH_URL") or os.getenv("FORWARD_AUTH_URL") or "").strip().rstrip("/")
    if explicit:
        return explicit
    if base_url and "test." in base_url:
        return DEFAULT_TEST_AUTH_URL
    return DEFAULT_AUTH_URL


@dataclass(frozen=True)
class ForwardApiError(RuntimeError):
    """Typed Phase B Forward API error honoring the canonical `ErrorResponse` envelope."""

    status_code: int
    code: str
    message: str
    request_id: str | None = None
    retryable: bool = False
    missing_scope: str | None = None
    retry_after_seconds: float | None = None

    def __str__(self) -> str:
        return redact_text(self.message)

    @property
    def cli_exit_code(self) -> CLIExitCode:
        if self.status_code == 401:
            return CLIExitCode.AUTH
        if self.status_code == 403:
            return CLIExitCode.ENTITLEMENT
        if self.status_code == 404:
            return CLIExitCode.NOT_FOUND
        if self.status_code in {409, 412}:
            return CLIExitCode.CONFLICT
        if self.status_code == 429:
            return CLIExitCode.RATE_LIMITED
        if self.status_code >= 500:
            return CLIExitCode.TRANSIENT
        if self.status_code in {400, 422}:
            return CLIExitCode.USAGE
        return CLIExitCode.ERROR


def parse_api_error(response: httpx.Response) -> ForwardApiError:
    """Parse an HTTP error response into `ForwardApiError` using the canonical Phase B envelope."""
    status = int(response.status_code)
    request_id = response.headers.get("X-Request-Id") or None
    retry_after: float | None = None
    raw_ra = response.headers.get("Retry-After")
    if raw_ra:
        try:
            retry_after = float(raw_ra)
        except ValueError:
            retry_after = None

    code = ""
    message = ""
    retryable = status in {429, 502, 503, 504}
    missing_scope: str | None = None
    try:
        body = response.json()
    except ValueError:
        body = None

    if isinstance(body, Mapping):
        if isinstance(body.get("code"), str) and body["code"].strip():
            code = body["code"].strip()
        if isinstance(body.get("message"), str) and body["message"].strip():
            message = body["message"].strip()
        elif isinstance(body.get("detail"), str) and body["detail"].strip():
            message = body["detail"].strip()
        elif isinstance(body.get("detail"), Mapping):
            nested = body["detail"]
            if not code and isinstance(nested.get("code"), str):
                code = nested["code"].strip()
            if isinstance(nested.get("message"), str):
                message = nested["message"].strip()
        if isinstance(body.get("requestId"), str) and body["requestId"].strip():
            request_id = body["requestId"].strip()
        if isinstance(body.get("retryable"), bool):
            retryable = body["retryable"]
        if isinstance(body.get("missingScope"), str) and body["missingScope"].strip():
            missing_scope = body["missingScope"].strip()
        if retry_after is None and isinstance(body.get("retryAfterSeconds"), (int, float)):
            retry_after = float(body["retryAfterSeconds"])

    if not code:
        code = {
            400: "INVALID_REQUEST",
            401: "AUTH_REQUIRED",
            403: "INSUFFICIENT_ROLE",
            404: "NOT_FOUND",
            409: "CONFLICT",
            412: "PRECONDITION_FAILED",
            422: "VALIDATION_ERROR",
            429: "RATE_LIMITED",
            503: "SERVICE_UNAVAILABLE",
        }.get(status, "INTERNAL_ERROR" if status >= 500 else "HTTP_ERROR")
    if not message:
        message = response.text[:300] or f"HTTP {status}"

    return ForwardApiError(
        status_code=status,
        code=code,
        message=redact_text(message),
        request_id=request_id,
        retryable=retryable,
        missing_scope=missing_scope,
        retry_after_seconds=retry_after,
    )


def fetch_github_actions_oidc_token(
    *,
    audience: str = DEFAULT_AUTH_URL,
    client: httpx.Client | None = None,
) -> str:
    """Request a short-lived workload OIDC JWT from the GitHub Actions runtime."""
    request_url = (os.getenv("ACTIONS_ID_TOKEN_REQUEST_URL") or "").strip()
    request_token = (os.getenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN") or "").strip()
    if not request_url or not request_token:
        raise ValueError(
            "GitHub Actions OIDC environment not detected (missing ACTIONS_ID_TOKEN_REQUEST_URL / "
            "ACTIONS_ID_TOKEN_REQUEST_TOKEN; ensure workflow has `permissions: { id-token: write }`)."
        )
    sep = "&" if "?" in request_url else "?"
    full_url = f"{request_url}{sep}audience={urllib.parse.quote(audience, safe='')}"
    http = client or httpx.Client(timeout=15.0)
    try:
        resp = http.get(full_url, headers={"Authorization": f"Bearer {request_token}", "Accept": "application/json"})
        resp.raise_for_status()
        data = resp.json()
        token = str(data.get("value") or "").strip() if isinstance(data, Mapping) else ""
        if not token:
            raise ValueError("GitHub Actions OIDC endpoint returned an empty token.")
        return token
    finally:
        if client is None:
            http.close()


def read_kubernetes_sa_token(path: str | Path = DEFAULT_K8S_SA_TOKEN_PATH) -> str:
    """Read a projected Kubernetes ServiceAccount JWT from disk."""
    token_path = Path(path)
    if not token_path.is_file():
        raise FileNotFoundError(f"Kubernetes ServiceAccount token file not found: {token_path}")
    token = token_path.read_text(encoding="utf-8").strip()
    if not token:
        raise ValueError(f"Kubernetes ServiceAccount token file is empty: {token_path}")
    return token


class ServiceAccountTokenProvider:
    """Audience-aware OAuth 2.1 token provider supporting `client_credentials` and keyless OIDC federation.

    Maintains an in-memory cache keyed by target RFC 8707 audience (`https://bff.fwdi.ai` vs
    `https://api.fwdi.ai`) and transparently refreshes tokens before expiry.
    """

    def __init__(
        self,
        *,
        client_id: str,
        client_secret: str | None = None,
        oidc_provider: str | None = None,
        subject_token: str | None = None,
        subject_token_path: str | Path | None = None,
        auth_url: str | None = None,
        scopes: Sequence[str] | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        cleaned_id = client_id.strip()
        if not cleaned_id:
            raise ValueError("client_id is required for service-account authentication.")
        self.client_id = cleaned_id
        self._client_secret = client_secret.strip() if client_secret else None
        self.oidc_provider = oidc_provider.strip().lower() if oidc_provider else None
        self._subject_token = subject_token.strip() if subject_token else None
        self._subject_token_path = Path(subject_token_path) if subject_token_path else None
        self.auth_url = (auth_url or default_auth_url()).rstrip("/")
        self.scopes = tuple(s.strip() for s in (scopes or ()) if s.strip())
        self._transport = transport
        self._lock = threading.Lock()
        self._audience_locks: dict[str, threading.Lock] = {}
        self._cache: dict[str, tuple[str, float]] = {}

    def _audience_lock(self, aud: str) -> threading.Lock:
        with self._lock:
            lock = self._audience_locks.get(aud)
            if lock is None:
                lock = threading.Lock()
                self._audience_locks[aud] = lock
            return lock

    def __repr__(self) -> str:
        mode = self.oidc_provider or ("client_credentials" if self._client_secret else "oidc")
        return f"ServiceAccountTokenProvider(client_id={self.client_id!r}, mode={mode!r}, auth_url={self.auth_url!r})"

    def _resolve_subject_token(self, http: httpx.Client) -> str:
        if self._subject_token:
            return self._subject_token
        if self._subject_token_path is not None:
            return read_kubernetes_sa_token(self._subject_token_path)
        if self.oidc_provider == "github_actions":
            return fetch_github_actions_oidc_token(audience=self.auth_url, client=http)
        if self.oidc_provider == "kubernetes":
            return read_kubernetes_sa_token()
        raise ValueError("No client_secret or OIDC subject_token/provider configured for service account.")

    def get_token(self, *, audience: str, force_refresh: bool = False) -> str:
        """Return a valid short-lived RS256 JWT scoped to `audience`, minting or refreshing on demand."""
        aud = audience.strip().rstrip("/")
        if not force_refresh:
            with self._lock:
                cached = self._cache.get(aud)
                if cached is not None and cached[1] > time.monotonic() + 30.0:
                    return cached[0]

        aud_lock = self._audience_lock(aud)
        with aud_lock:
            if not force_refresh:
                with self._lock:
                    cached = self._cache.get(aud)
                    if cached is not None and cached[1] > time.monotonic() + 30.0:
                        return cached[0]

            with httpx.Client(base_url=self.auth_url, timeout=30.0, transport=self._transport) as http:
                payload: dict[str, Any]
                if self._client_secret:
                    payload = {
                        "grant_type": "client_credentials",
                        "client_id": self.client_id,
                        "client_secret": self._client_secret,
                        "resource": aud,
                    }
                else:
                    subj = self._resolve_subject_token(http)
                    payload = {
                        "grant_type": OAUTH_TOKEN_EXCHANGE_GRANT,
                        "client_id": self.client_id,
                        "subject_token": subj,
                        "subject_token_type": JWT_TOKEN_TYPE_URI,
                        "resource": aud,
                    }
                if self.scopes:
                    payload["scope"] = " ".join(self.scopes)

                resp = http.post("/v1/oauth/token", json=payload)
                if resp.status_code >= 400:
                    raise parse_api_error(resp)
                data = resp.json()
                if not isinstance(data, Mapping) or not isinstance(data.get("access_token"), str):
                    raise ForwardApiError(
                        status_code=502,
                        code="INTERNAL_ERROR",
                        message="Token endpoint returned invalid response payload.",
                        retryable=True,
                    )
                token = data["access_token"].strip()
                expires_in = float(data.get("expires_in") or 900)
                with self._lock:
                    self._cache[aud] = (token, time.monotonic() + max(expires_in, 60.0))
                return token


def request_with_contract_retry(
    client: httpx.Client,
    method: str,
    path: str,
    *,
    json_body: Any = None,
    params: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
    idempotent: bool = False,
    idempotency_key: str | None = None,
    max_attempts: int = 3,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> httpx.Response:
    """Execute an HTTP request obeying Phase B retry, `Retry-After`, and `Idempotency-Key` rules (`FCLI-29n`)."""
    req_headers = dict(headers or {})
    m = method.upper()
    can_retry = m in {"GET", "HEAD", "OPTIONS", "PUT", "DELETE"} or idempotent
    if idempotent:
        existing_key = next((v for k, v in req_headers.items() if k.lower() == "idempotency-key"), None)
        if not existing_key:
            req_headers["Idempotency-Key"] = idempotency_key or f"fwdi-{uuid.uuid4().hex}"
    if json_body is None and m in {"POST", "PUT", "PATCH"}:
        if not any(k.lower() == "content-length" for k in req_headers):
            req_headers["Content-Length"] = "0"

    attempts = 0
    while True:
        attempts += 1
        req_kwargs: dict[str, Any] = {"params": params, "headers": req_headers}
        if json_body is not None:
            req_kwargs["json"] = json_body
        elif m in {"POST", "PUT", "PATCH"}:
            req_kwargs["content"] = b""
        resp = client.request(m, path, **req_kwargs)
        if resp.status_code < 400:
            return resp
        err = parse_api_error(resp)
        if can_retry and err.retryable and resp.status_code in {429, 502, 503, 504} and attempts < max_attempts:
            delay = (
                err.retry_after_seconds
                if err.retry_after_seconds is not None
                else min(0.5 * (2 ** (attempts - 1)), 10.0)
            )
            sleep_fn(max(delay, 0.0))
            continue
        raise err


def paginate_cursor(
    client: httpx.Client,
    path: str,
    *,
    items_key: str,
    limit: int = 50,
    params: Mapping[str, Any] | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> tuple[list[dict[str, Any]], int]:
    """Walk opaque signed cursor pages to exhaustion (`FCLI-29j`/`FCLI-29n`)."""
    collected: list[dict[str, Any]] = []
    cursor: str | None = None
    pages = 0
    while True:
        query = dict(params or {})
        query["limit"] = limit
        if cursor is not None:
            query["after"] = cursor
        resp = request_with_contract_retry(client, "GET", path, params=query, sleep_fn=sleep_fn)
        body = resp.json()
        pages += 1
        raw_items = body.get(items_key) if isinstance(body, Mapping) else None
        if isinstance(raw_items, list):
            collected.extend(item for item in raw_items if isinstance(item, dict))
        has_more = bool(body.get("hasMore")) if isinstance(body, Mapping) else False
        next_cursor = body.get("nextCursor") if isinstance(body, Mapping) else None
        if not has_more or not isinstance(next_cursor, str) or not next_cursor:
            break
        cursor = next_cursor
    return collected, pages


def wait_for_lifecycle(
    client: httpx.Client,
    path: str,
    *,
    terminal_states: Sequence[str] = ("running", "succeeded", "completed", "failed", "cancelled", "deleted"),
    awaiting_human_states: Sequence[str] = ("awaiting_approval", "interrupted", "waiting_for_approval"),
    max_polls: int = 60,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> tuple[dict[str, Any], int]:
    """Poll a lifecycle resource honoring `X-Poll-After` until it reaches a terminal or awaiting-human state."""
    terminal = {s.lower() for s in terminal_states}
    awaiting_human = {s.lower() for s in awaiting_human_states}
    polls = 0
    last_body: dict[str, Any] = {}
    while polls < max_polls:
        polls += 1
        resp = request_with_contract_retry(client, "GET", path, sleep_fn=sleep_fn)
        body = resp.json()
        last_body = dict(body) if isinstance(body, Mapping) else {}
        status_val = str(last_body.get("status") or last_body.get("observedState") or "").strip().lower()
        if status_val in terminal or status_val in awaiting_human:
            return last_body, polls
        raw_poll = resp.headers.get("X-Poll-After")
        delay = 1.0
        if raw_poll:
            try:
                delay = max(float(raw_poll), 0.0)
            except ValueError:
                delay = 1.0
        sleep_fn(delay)
    raise TimeoutError(f"Resource {path} did not reach terminal state after {max_polls} polls")


class ServiceAccountsClient:
    """Client for managing organization-owned Forward Service Accounts (`auth.fwdi.ai`)."""

    def __init__(
        self,
        *,
        auth_url: str,
        bearer_token: str,
        org_id: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.auth_url = auth_url.rstrip("/")
        self._org_id = org_id
        headers: dict[str, str] = {}
        if bearer_token.strip():
            headers["Authorization"] = f"Bearer {bearer_token.strip()}"
        if org_id:
            headers["X-Organization-Id"] = org_id
        self._http = httpx.Client(base_url=self.auth_url, headers=headers, timeout=30.0, transport=transport)

    def _org(self, org_id: str | None) -> str:
        resolved = (org_id or self._org_id or "").strip()
        if not resolved:
            raise ValueError("org_id is required for service-account management (pass --org-id or configure profile).")
        return urllib.parse.quote(resolved, safe="")

    def list(self, *, org_id: str | None = None) -> dict[str, Any]:
        resp = request_with_contract_retry(self._http, "GET", f"/v1/organizations/{self._org(org_id)}/service-accounts")
        return dict(resp.json())

    def get(self, service_account_id: str, *, org_id: str | None = None) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        resp = request_with_contract_retry(
            self._http, "GET", f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}"
        )
        return dict(resp.json())

    def create(
        self,
        *,
        name: str,
        owner_contact: str,
        scopes: Sequence[str],
        description: str | None = None,
        issue_initial_credential: bool = False,
        credential_name: str | None = None,
        expires_in_days: int = 90,
        org_id: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "name": name,
            "owner_contact": owner_contact,
            "scopes": list(scopes),
            "issue_initial_credential": issue_initial_credential,
            "expires_in_days": expires_in_days,
        }
        if description is not None:
            payload["description"] = description
        if credential_name is not None:
            payload["credential_name"] = credential_name
        resp = request_with_contract_retry(
            self._http,
            "POST",
            f"/v1/organizations/{self._org(org_id)}/service-accounts",
            json_body=payload,
        )
        return dict(resp.json())

    def update(
        self,
        service_account_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        owner_contact: str | None = None,
        scopes: Sequence[str] | None = None,
        org_id: str | None = None,
    ) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        payload: dict[str, Any] = {}
        if name is not None:
            payload["name"] = name
        if description is not None:
            payload["description"] = description
        if owner_contact is not None:
            payload["owner_contact"] = owner_contact
        if scopes is not None:
            payload["scopes"] = list(scopes)
        resp = request_with_contract_retry(
            self._http,
            "PATCH",
            f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}",
            json_body=payload,
        )
        return dict(resp.json())

    def disable(self, service_account_id: str, *, org_id: str | None = None) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        resp = request_with_contract_retry(
            self._http, "POST", f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}/disable"
        )
        return dict(resp.json())

    def enable(self, service_account_id: str, *, org_id: str | None = None) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        resp = request_with_contract_retry(
            self._http, "POST", f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}/enable"
        )
        return dict(resp.json())

    def delete(self, service_account_id: str, *, org_id: str | None = None) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        resp = request_with_contract_retry(
            self._http, "DELETE", f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}"
        )
        return dict(resp.json())

    def create_credential(
        self,
        service_account_id: str,
        *,
        name: str = "primary",
        expires_in_days: int = 90,
        revoke_credential_id: str | None = None,
        org_id: str | None = None,
    ) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        payload: dict[str, Any] = {"name": name, "expires_in_days": expires_in_days}
        if revoke_credential_id:
            payload["revoke_credential_id"] = revoke_credential_id
        resp = request_with_contract_retry(
            self._http,
            "POST",
            f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}/credentials",
            json_body=payload,
        )
        return dict(resp.json())

    def revoke_credential(
        self,
        service_account_id: str,
        credential_id: str,
        *,
        org_id: str | None = None,
    ) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        cid = urllib.parse.quote(credential_id.strip(), safe="")
        resp = request_with_contract_retry(
            self._http,
            "DELETE",
            f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}/credentials/{cid}",
        )
        return dict(resp.json())

    def list_federation_rules(self, service_account_id: str, *, org_id: str | None = None) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        resp = request_with_contract_retry(
            self._http,
            "GET",
            f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}/federation-rules",
        )
        return dict(resp.json())

    def add_federation_rule(
        self,
        service_account_id: str,
        *,
        name: str,
        provider: str,
        issuer: str,
        audience: str,
        subject_match: Mapping[str, Any],
        pinned_jwks_json: Mapping[str, Any] | None = None,
        org_id: str | None = None,
    ) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        payload: dict[str, Any] = {
            "name": name,
            "provider": provider,
            "issuer": issuer,
            "audience": audience,
            "subject_match": dict(subject_match),
        }
        if pinned_jwks_json is not None:
            payload["pinned_jwks_json"] = dict(pinned_jwks_json)
        resp = request_with_contract_retry(
            self._http,
            "POST",
            f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}/federation-rules",
            json_body=payload,
        )
        return dict(resp.json())

    def delete_federation_rule(
        self,
        service_account_id: str,
        rule_id: str,
        *,
        org_id: str | None = None,
    ) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        rid = urllib.parse.quote(rule_id.strip(), safe="")
        resp = request_with_contract_retry(
            self._http,
            "DELETE",
            f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}/federation-rules/{rid}",
        )
        return dict(resp.json())

    def close(self) -> None:
        self._http.close()


async def async_fetch_github_actions_oidc_token(
    *,
    audience: str = DEFAULT_AUTH_URL,
    client: httpx.AsyncClient | None = None,
) -> str:
    """Asynchronously request a short-lived workload OIDC JWT from the GitHub Actions runtime."""
    request_url = (os.getenv("ACTIONS_ID_TOKEN_REQUEST_URL") or "").strip()
    request_token = (os.getenv("ACTIONS_ID_TOKEN_REQUEST_TOKEN") or "").strip()
    if not request_url or not request_token:
        raise ValueError(
            "GitHub Actions OIDC environment not detected (missing ACTIONS_ID_TOKEN_REQUEST_URL / "
            "ACTIONS_ID_TOKEN_REQUEST_TOKEN; ensure workflow has `permissions: { id-token: write }`)."
        )
    sep = "&" if "?" in request_url else "?"
    full_url = f"{request_url}{sep}audience={urllib.parse.quote(audience, safe='')}"
    http = client or httpx.AsyncClient(timeout=15.0)
    try:
        resp = await http.get(
            full_url,
            headers={"Authorization": f"Bearer {request_token}", "Accept": "application/json"},
        )
        resp.raise_for_status()
        data = resp.json()
        token = str(data.get("value") or "").strip() if isinstance(data, Mapping) else ""
        if not token:
            raise ValueError("GitHub Actions OIDC endpoint returned an empty token.")
        return token
    finally:
        if client is None:
            await http.aclose()


class AsyncServiceAccountTokenProvider:
    """Async audience-aware OAuth 2.1 token provider for `client_credentials` and keyless OIDC federation."""

    def __init__(
        self,
        *,
        client_id: str,
        client_secret: str | None = None,
        oidc_provider: str | None = None,
        subject_token: str | None = None,
        subject_token_path: str | Path | None = None,
        auth_url: str | None = None,
        scopes: Sequence[str] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        cleaned_id = client_id.strip()
        if not cleaned_id:
            raise ValueError("client_id is required for service-account authentication.")
        self.client_id = cleaned_id
        self._client_secret = client_secret.strip() if client_secret else None
        self.oidc_provider = oidc_provider.strip().lower() if oidc_provider else None
        self._subject_token = subject_token.strip() if subject_token else None
        self._subject_token_path = Path(subject_token_path) if subject_token_path else None
        self.auth_url = (auth_url or default_auth_url()).rstrip("/")
        self.scopes = tuple(s.strip() for s in (scopes or ()) if s.strip())
        self._transport = transport
        self._lock = asyncio.Lock()
        self._audience_locks: dict[str, asyncio.Lock] = {}
        self._cache: dict[str, tuple[str, float]] = {}

    async def _audience_lock(self, aud: str) -> asyncio.Lock:
        async with self._lock:
            lock = self._audience_locks.get(aud)
            if lock is None:
                lock = asyncio.Lock()
                self._audience_locks[aud] = lock
            return lock

    def __repr__(self) -> str:
        mode = self.oidc_provider or ("client_credentials" if self._client_secret else "oidc")
        return (
            f"AsyncServiceAccountTokenProvider(client_id={self.client_id!r}, mode={mode!r}, auth_url={self.auth_url!r})"
        )

    async def _resolve_subject_token(self, http: httpx.AsyncClient) -> str:
        if self._subject_token:
            return self._subject_token
        if self._subject_token_path is not None:
            return await asyncio.to_thread(read_kubernetes_sa_token, self._subject_token_path)
        if self.oidc_provider == "github_actions":
            return await async_fetch_github_actions_oidc_token(audience=self.auth_url, client=http)
        if self.oidc_provider == "kubernetes":
            return await asyncio.to_thread(read_kubernetes_sa_token)
        raise ValueError("No client_secret or OIDC subject_token/provider configured for service account.")

    async def aget_token(self, *, audience: str, force_refresh: bool = False) -> str:
        """Return a valid short-lived RS256 JWT scoped to `audience`, minting or refreshing on demand."""
        aud = audience.strip().rstrip("/")
        if not force_refresh:
            async with self._lock:
                cached = self._cache.get(aud)
                if cached is not None and cached[1] > time.monotonic() + 30.0:
                    return cached[0]

        aud_lock = await self._audience_lock(aud)
        async with aud_lock:
            if not force_refresh:
                async with self._lock:
                    cached = self._cache.get(aud)
                    if cached is not None and cached[1] > time.monotonic() + 30.0:
                        return cached[0]

            async with httpx.AsyncClient(base_url=self.auth_url, timeout=30.0, transport=self._transport) as http:
                payload: dict[str, Any]
                if self._client_secret:
                    payload = {
                        "grant_type": "client_credentials",
                        "client_id": self.client_id,
                        "client_secret": self._client_secret,
                        "resource": aud,
                    }
                else:
                    subj = await self._resolve_subject_token(http)
                    payload = {
                        "grant_type": OAUTH_TOKEN_EXCHANGE_GRANT,
                        "client_id": self.client_id,
                        "subject_token": subj,
                        "subject_token_type": JWT_TOKEN_TYPE_URI,
                        "resource": aud,
                    }
                if self.scopes:
                    payload["scope"] = " ".join(self.scopes)

                resp = await http.post("/v1/oauth/token", json=payload)
                if resp.status_code >= 400:
                    raise parse_api_error(resp)
                data = resp.json()
                if not isinstance(data, Mapping) or not isinstance(data.get("access_token"), str):
                    raise ForwardApiError(
                        status_code=502,
                        code="INTERNAL_ERROR",
                        message="Token endpoint returned invalid response payload.",
                        retryable=True,
                    )
                token = data["access_token"].strip()
                expires_in = float(data.get("expires_in") or 900)
                async with self._lock:
                    self._cache[aud] = (token, time.monotonic() + max(expires_in, 60.0))
                return token


async def async_request_with_contract_retry(
    client: httpx.AsyncClient,
    method: str,
    path: str,
    *,
    json_body: Any = None,
    params: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
    idempotent: bool = False,
    idempotency_key: str | None = None,
    max_attempts: int = 3,
    sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> httpx.Response:
    """Asynchronously execute an HTTP request obeying retry, `Retry-After`, and `Idempotency-Key` rules."""
    req_headers = dict(headers or {})
    m = method.upper()
    can_retry = m in {"GET", "HEAD", "OPTIONS", "PUT", "DELETE"} or idempotent
    if idempotent:
        existing_key = next((v for k, v in req_headers.items() if k.lower() == "idempotency-key"), None)
        if not existing_key:
            req_headers["Idempotency-Key"] = idempotency_key or f"fwdi-{uuid.uuid4().hex}"
    if json_body is None and m in {"POST", "PUT", "PATCH"}:
        if not any(k.lower() == "content-length" for k in req_headers):
            req_headers["Content-Length"] = "0"

    attempts = 0
    while True:
        attempts += 1
        req_kwargs: dict[str, Any] = {"params": params, "headers": req_headers}
        if json_body is not None:
            req_kwargs["json"] = json_body
        elif m in {"POST", "PUT", "PATCH"}:
            req_kwargs["content"] = b""
        resp = await client.request(m, path, **req_kwargs)
        if resp.status_code < 400:
            return resp
        err = parse_api_error(resp)
        if can_retry and err.retryable and resp.status_code in {429, 502, 503, 504} and attempts < max_attempts:
            delay = (
                err.retry_after_seconds
                if err.retry_after_seconds is not None
                else min(0.5 * (2 ** (attempts - 1)), 10.0)
            )
            await sleep_fn(max(delay, 0.0))
            continue
        raise err


async def async_paginate_cursor(
    client: httpx.AsyncClient,
    path: str,
    *,
    items_key: str,
    limit: int = 50,
    params: Mapping[str, Any] | None = None,
    sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> tuple[list[dict[str, Any]], int]:
    """Asynchronously walk opaque signed cursor pages to exhaustion."""
    collected: list[dict[str, Any]] = []
    cursor: str | None = None
    pages = 0
    while True:
        query = dict(params or {})
        query["limit"] = limit
        if cursor is not None:
            query["after"] = cursor
        resp = await async_request_with_contract_retry(client, "GET", path, params=query, sleep_fn=sleep_fn)
        body = resp.json()
        pages += 1
        raw_items = body.get(items_key) if isinstance(body, Mapping) else None
        if isinstance(raw_items, list):
            collected.extend(item for item in raw_items if isinstance(item, dict))
        has_more = bool(body.get("hasMore")) if isinstance(body, Mapping) else False
        next_cursor = body.get("nextCursor") if isinstance(body, Mapping) else None
        if not has_more or not isinstance(next_cursor, str) or not next_cursor:
            break
        cursor = next_cursor
    return collected, pages


async def async_wait_for_lifecycle(
    client: httpx.AsyncClient,
    path: str,
    *,
    terminal_states: Sequence[str] = ("running", "succeeded", "completed", "failed", "cancelled", "deleted"),
    awaiting_human_states: Sequence[str] = ("awaiting_approval", "interrupted", "waiting_for_approval"),
    max_polls: int = 60,
    sleep_fn: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> tuple[dict[str, Any], int]:
    """Asynchronously poll a lifecycle resource honoring `X-Poll-After` until terminal or awaiting-human state."""
    terminal = {s.lower() for s in terminal_states}
    awaiting_human = {s.lower() for s in awaiting_human_states}
    polls = 0
    last_body: dict[str, Any] = {}
    while polls < max_polls:
        polls += 1
        resp = await async_request_with_contract_retry(client, "GET", path, sleep_fn=sleep_fn)
        body = resp.json()
        last_body = dict(body) if isinstance(body, Mapping) else {}
        status_val = str(last_body.get("status") or last_body.get("observedState") or "").strip().lower()
        if status_val in terminal or status_val in awaiting_human:
            return last_body, polls
        raw_poll = resp.headers.get("X-Poll-After")
        delay = 1.0
        if raw_poll:
            try:
                delay = max(float(raw_poll), 0.0)
            except ValueError:
                delay = 1.0
        await sleep_fn(delay)
    raise TimeoutError(f"Resource {path} did not reach terminal state after {max_polls} polls")


class AsyncServiceAccountsClient:
    """Asynchronous client for managing organization-owned Forward Service Accounts."""

    def __init__(
        self,
        *,
        auth_url: str,
        bearer_token: str,
        org_id: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.auth_url = auth_url.rstrip("/")
        self._org_id = org_id
        headers: dict[str, str] = {}
        if bearer_token.strip():
            headers["Authorization"] = f"Bearer {bearer_token.strip()}"
        if org_id:
            headers["X-Organization-Id"] = org_id
        self._http = httpx.AsyncClient(base_url=self.auth_url, headers=headers, timeout=30.0, transport=transport)

    async def __aenter__(self) -> AsyncServiceAccountsClient:
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.aclose()

    def _org(self, org_id: str | None) -> str:
        resolved = (org_id or self._org_id or "").strip()
        if not resolved:
            raise ValueError("org_id is required for service-account management (pass --org-id or configure profile).")
        return urllib.parse.quote(resolved, safe="")

    async def list(self, *, org_id: str | None = None) -> dict[str, Any]:
        resp = await async_request_with_contract_retry(
            self._http, "GET", f"/v1/organizations/{self._org(org_id)}/service-accounts"
        )
        return dict(resp.json())

    async def get(self, service_account_id: str, *, org_id: str | None = None) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        resp = await async_request_with_contract_retry(
            self._http, "GET", f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}"
        )
        return dict(resp.json())

    async def create(
        self,
        *,
        name: str,
        owner_contact: str,
        scopes: Sequence[str],
        description: str | None = None,
        issue_initial_credential: bool = False,
        credential_name: str | None = None,
        expires_in_days: int = 90,
        org_id: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "name": name,
            "owner_contact": owner_contact,
            "scopes": list(scopes),
            "issue_initial_credential": issue_initial_credential,
            "expires_in_days": expires_in_days,
        }
        if description is not None:
            payload["description"] = description
        if credential_name is not None:
            payload["credential_name"] = credential_name
        resp = await async_request_with_contract_retry(
            self._http,
            "POST",
            f"/v1/organizations/{self._org(org_id)}/service-accounts",
            json_body=payload,
        )
        return dict(resp.json())

    async def update(
        self,
        service_account_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        owner_contact: str | None = None,
        scopes: Sequence[str] | None = None,
        org_id: str | None = None,
    ) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        payload: dict[str, Any] = {}
        if name is not None:
            payload["name"] = name
        if description is not None:
            payload["description"] = description
        if owner_contact is not None:
            payload["owner_contact"] = owner_contact
        if scopes is not None:
            payload["scopes"] = list(scopes)
        resp = await async_request_with_contract_retry(
            self._http,
            "PATCH",
            f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}",
            json_body=payload,
        )
        return dict(resp.json())

    async def disable(self, service_account_id: str, *, org_id: str | None = None) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        resp = await async_request_with_contract_retry(
            self._http, "POST", f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}/disable"
        )
        return dict(resp.json())

    async def enable(self, service_account_id: str, *, org_id: str | None = None) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        resp = await async_request_with_contract_retry(
            self._http, "POST", f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}/enable"
        )
        return dict(resp.json())

    async def delete(self, service_account_id: str, *, org_id: str | None = None) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        resp = await async_request_with_contract_retry(
            self._http, "DELETE", f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}"
        )
        return dict(resp.json())

    async def create_credential(
        self,
        service_account_id: str,
        *,
        name: str = "primary",
        expires_in_days: int = 90,
        revoke_credential_id: str | None = None,
        org_id: str | None = None,
    ) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        payload: dict[str, Any] = {"name": name, "expires_in_days": expires_in_days}
        if revoke_credential_id:
            payload["revoke_credential_id"] = revoke_credential_id
        resp = await async_request_with_contract_retry(
            self._http,
            "POST",
            f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}/credentials",
            json_body=payload,
        )
        return dict(resp.json())

    async def revoke_credential(
        self,
        service_account_id: str,
        credential_id: str,
        *,
        org_id: str | None = None,
    ) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        cid = urllib.parse.quote(credential_id.strip(), safe="")
        resp = await async_request_with_contract_retry(
            self._http,
            "DELETE",
            f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}/credentials/{cid}",
        )
        return dict(resp.json())

    async def list_federation_rules(self, service_account_id: str, *, org_id: str | None = None) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        resp = await async_request_with_contract_retry(
            self._http,
            "GET",
            f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}/federation-rules",
        )
        return dict(resp.json())

    async def add_federation_rule(
        self,
        service_account_id: str,
        *,
        name: str,
        provider: str,
        issuer: str,
        audience: str,
        subject_match: Mapping[str, Any],
        pinned_jwks_json: Mapping[str, Any] | None = None,
        org_id: str | None = None,
    ) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        payload: dict[str, Any] = {
            "name": name,
            "provider": provider,
            "issuer": issuer,
            "audience": audience,
            "subject_match": dict(subject_match),
        }
        if pinned_jwks_json is not None:
            payload["pinned_jwks_json"] = dict(pinned_jwks_json)
        resp = await async_request_with_contract_retry(
            self._http,
            "POST",
            f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}/federation-rules",
            json_body=payload,
        )
        return dict(resp.json())

    async def delete_federation_rule(
        self,
        service_account_id: str,
        rule_id: str,
        *,
        org_id: str | None = None,
    ) -> dict[str, Any]:
        sa = urllib.parse.quote(service_account_id.strip(), safe="")
        rid = urllib.parse.quote(rule_id.strip(), safe="")
        resp = await async_request_with_contract_retry(
            self._http,
            "DELETE",
            f"/v1/organizations/{self._org(org_id)}/service-accounts/{sa}/federation-rules/{rid}",
        )
        return dict(resp.json())

    async def aclose(self) -> None:
        await self._http.aclose()


def stream_sse(
    client: httpx.Client,
    method: str,
    path: str,
    *,
    json_body: Any = None,
    params: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
) -> Any:
    """Stream Server-Sent Events (`text/event-stream`) yielding parsed JSON frames and raising on mid-stream errors."""
    req_headers = {"Accept": "text/event-stream", **dict(headers or {})}
    with client.stream(method.upper(), path, json=json_body, params=params, headers=req_headers) as resp:
        if resp.status_code >= 400:
            resp.read()
            raise parse_api_error(resp)
        for raw_line in resp.iter_lines():
            line = raw_line.strip()
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if not payload:
                continue
            if payload == "[DONE]":
                break
            parsed = json.loads(payload)
            if isinstance(parsed, Mapping) and parsed.get("error"):
                err_obj = parsed["error"]
                msg = err_obj if isinstance(err_obj, str) else str(err_obj.get("message", "Mid-stream error"))
                raise ForwardApiError(status_code=500, code="STREAM_ERROR", message=msg, retryable=False)
            yield parsed


async def astream_sse(
    client: httpx.AsyncClient,
    method: str,
    path: str,
    *,
    json_body: Any = None,
    params: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
) -> Any:
    """Asynchronously stream Server-Sent Events (`text/event-stream`) yielding parsed JSON frames."""
    req_headers = {"Accept": "text/event-stream", **dict(headers or {})}
    async with client.stream(method.upper(), path, json=json_body, params=params, headers=req_headers) as resp:
        if resp.status_code >= 400:
            await resp.aread()
            raise parse_api_error(resp)
        async for raw_line in resp.aiter_lines():
            line = raw_line.strip()
            if not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if not payload:
                continue
            if payload == "[DONE]":
                break
            parsed = json.loads(payload)
            if isinstance(parsed, Mapping) and parsed.get("error"):
                err_obj = parsed["error"]
                msg = err_obj if isinstance(err_obj, str) else str(err_obj.get("message", "Mid-stream error"))
                raise ForwardApiError(status_code=500, code="STREAM_ERROR", message=msg, retryable=False)
            yield parsed


def download_stream(
    client: httpx.Client,
    path: str,
    *,
    params: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
    chunk_size: int = 65536,
) -> Any:
    """Stream binary download chunks without buffering the entire file in memory."""
    req_headers = {"Accept": "*/*", **dict(headers or {})}
    with client.stream("GET", path, params=params, headers=req_headers) as resp:
        if resp.status_code >= 400:
            resp.read()
            raise parse_api_error(resp)
        yield from resp.iter_bytes(chunk_size=chunk_size)


async def adownload_stream(
    client: httpx.AsyncClient,
    path: str,
    *,
    params: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
    chunk_size: int = 65536,
) -> Any:
    """Asynchronously stream binary download chunks without buffering the entire file in memory."""
    req_headers = {"Accept": "*/*", **dict(headers or {})}
    async with client.stream("GET", path, params=params, headers=req_headers) as resp:
        if resp.status_code >= 400:
            await resp.aread()
            raise parse_api_error(resp)
        async for chunk in resp.aiter_bytes(chunk_size=chunk_size):
            yield chunk


__all__ = [
    "DEFAULT_AUTH_URL",
    "DEFAULT_TEST_AUTH_URL",
    "AsyncServiceAccountTokenProvider",
    "AsyncServiceAccountsClient",
    "ForwardApiError",
    "ServiceAccountTokenProvider",
    "ServiceAccountsClient",
    "adownload_stream",
    "astream_sse",
    "async_fetch_github_actions_oidc_token",
    "async_paginate_cursor",
    "async_request_with_contract_retry",
    "async_wait_for_lifecycle",
    "default_auth_url",
    "download_stream",
    "fetch_github_actions_oidc_token",
    "stream_sse",
    "paginate_cursor",
    "parse_api_error",
    "read_kubernetes_sa_token",
    "request_with_contract_retry",
    "wait_for_lifecycle",
]
