"""Dedicated AI Cluster Day-2 operations for `fwdi` / `forward` CLI (`DAC-15`, `DAC-16`, `DAC-17`, `FCLI-13`).

Covers:
  - Atomic kubeconfig generation with Kubernetes `ExecCredential` plugin & `impersonate` (`as: infra-admin`)
  - Dual OIDC support (WorkOS OIDC via Grid API + Google Workspace OIDC PKCE loopback / refresh for bespoke clusters)
  - PID-tracked bastion SSH tunnel lifecycle (`start` / `status` / `stop`) for private-only cluster APIs
  - Deterministic, explicit-opt-in Helm post-renderer profiles (e.g. `tailscale-operator`, `kuberay-single-namespace`,
    `strip-crds`) with full audit diff reporting and fail-closed Plane 2B preflight re-verification
  - Live `helm upgrade --install` wrapper preserving stock Helm release history
  - 11-check live `clusters doctor` probes (DNS, TCP, TLS, JWT expiry, API discovery, RBAC `can-i`, identity)
  - Plain-English `clusters explain` policy conflict decoder for `forward-private-node-*` admission denials
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import http.server
import ipaddress
import json
import math
import os
import re
import secrets
import shlex
import shutil
import signal
import socket
import ssl
import stat
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import webbrowser
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

import httpx
import yaml

from fwdi.contracts import redact_mapping, redact_text
from fwdi.helm_preflight import NodeAccessLevel, analyze_rendered_helm_text

AdaptationProfile = Literal["tailscale-operator", "kuberay-single-namespace", "strip-crds"]
VALID_ADAPTATION_PROFILES: tuple[AdaptationProfile, ...] = (
    "tailscale-operator",
    "kuberay-single-namespace",
    "strip-crds",
)
RemediationPolicyMode = Literal["notify_only", "quarantine_and_idle_reboot"]
VALID_REMEDIATION_MODES: tuple[RemediationPolicyMode, ...] = (
    "notify_only",
    "quarantine_and_idle_reboot",
)

DEFAULT_GOOGLE_OIDC_ISSUER = "https://accounts.google.com"
DEFAULT_OIKOS_OIDC_ISSUER = "https://auth.fwdi.ai"
DEFAULT_OIKOS_OIDC_TEST_ISSUER = "https://auth.test.fwdi.ai"
DEFAULT_OIKOS_OIDC_CLIENT_ID = "fwdi-cli"
DEFAULT_OIKOS_OIDC_SCOPES: tuple[str, ...] = ("openid", "email", "profile", "cluster:kubectl")
OIKOS_CLUSTER_RESOURCE_PREFIX = "urn:fwdi:cluster:"
LEGACY_OIKOS_CLUSTER_RESOURCE_PREFIX = "urn:forlex:cluster:"
OIKOS_CLUSTER_RESOURCE_PREFIXES: tuple[str, ...] = (
    OIKOS_CLUSTER_RESOURCE_PREFIX,
    LEGACY_OIKOS_CLUSTER_RESOURCE_PREFIX,
)
DEFAULT_TOKEN_EXPIRY_WARN_HOURS = 48.0
DEFAULT_TOKEN_REFRESH_MARGIN_SECONDS = 300.0


def build_oikos_cluster_resource(cluster_id: str) -> str:
    """Build the canonical RFC 8707 Oikos cluster resource URI (``urn:fwdi:cluster:<id>``)."""
    cleaned = cluster_id.strip()
    if not cleaned:
        raise ValueError("cluster_id must be non-empty")
    return f"{OIKOS_CLUSTER_RESOURCE_PREFIX}{cleaned}"


def parse_oikos_cluster_resource(resource: str) -> str | None:
    """Extract the cluster ID from a canonical (``urn:fwdi:cluster:``) or legacy (``urn:forlex:cluster:``) URN."""
    cleaned = resource.strip()
    for prefix in OIKOS_CLUSTER_RESOURCE_PREFIXES:
        if cleaned.startswith(prefix):
            cluster_id = cleaned[len(prefix) :].strip()
            return cluster_id or None
    return None


def is_oikos_cluster_resource(resource: str) -> bool:
    """Return True when ``resource`` matches the canonical or legacy Oikos cluster URN prefix."""
    return parse_oikos_cluster_resource(resource) is not None


def is_oikos_oidc_issuer(issuer: str) -> bool:
    """Return True when ``issuer`` points to an Oikos OAuth 2.1 / OIDC authorization server."""
    host = (urllib.parse.urlparse(issuer.strip()).hostname or "").lower().rstrip(".")
    return (
        host in {"auth.fwdi.ai", "auth.test.fwdi.ai", "auth.forlex.ai", "auth.test.forlex.ai"}
        or host.endswith(".oikos.test.platform.forlex.cloud")
        or host.endswith(".oikos.prod.platform.forlex.cloud")
    )


def _forward_home(base_dir: Path | None = None) -> Path:
    return (base_dir or (Path.home() / ".forward")).expanduser()


def _safe_cluster_slug(cluster_id: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "-", cluster_id.strip())
    if not cleaned or cleaned in {".", ".."}:
        raise ValueError(f"Invalid cluster identifier: {cluster_id!r}")
    return cleaned


def _atomic_write_private(path: Path, content: str) -> Path:
    """Atomically write a private file with mode 0600 (never leaving partial credentials on disk)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(content)
        os.replace(tmp_path, path)
        try:
            path.chmod(0o600)
        except OSError:
            pass
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return path


def decode_jwt_expiry(token: str) -> datetime | None:
    """Decode an unverified JWT `exp` claim strictly for local expiry countdowns (never for trust decisions)."""
    parts = token.strip().split(".")
    if len(parts) != 3:
        return None
    payload_b64 = parts[1]
    padded = payload_b64 + "=" * (-len(payload_b64) % 4)
    try:
        decoded = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
    except Exception:
        return None
    exp = decoded.get("exp") if isinstance(decoded, dict) else None
    if isinstance(exp, (int, float)) and exp > 0:
        return datetime.fromtimestamp(float(exp), tz=UTC)
    return None


def _parse_iso_utc(raw: str | None) -> datetime | None:
    if not raw or not isinstance(raw, str):
        return None
    normalized = raw.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(normalized)
        return dt.astimezone(UTC) if dt.tzinfo is not None else dt.replace(tzinfo=UTC)
    except ValueError:
        return None


def _format_iso_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def cluster_metadata_path(cluster_id: str, *, base_dir: Path | None = None) -> Path:
    return _forward_home(base_dir) / "clusters" / f"{_safe_cluster_slug(cluster_id)}.json"


def cluster_credential_path(cluster_id: str, *, base_dir: Path | None = None) -> Path:
    return _forward_home(base_dir) / "credentials" / f"{_safe_cluster_slug(cluster_id)}.json"


def cluster_kubeconfig_path(
    cluster_id: str,
    *,
    base_dir: Path | None = None,
    kubeconfig_dir: Path | None = None,
) -> Path:
    kc_dir = kubeconfig_dir.expanduser() if kubeconfig_dir is not None else (_forward_home(base_dir) / "kubeconfigs")
    return kc_dir / f"{_safe_cluster_slug(cluster_id)}.yaml"


def cluster_tunnel_state_path(cluster_id: str, *, base_dir: Path | None = None) -> Path:
    return _forward_home(base_dir) / "tunnels" / f"{_safe_cluster_slug(cluster_id)}.json"


def save_cluster_metadata(cluster_id: str, metadata: Mapping[str, Any], *, base_dir: Path | None = None) -> Path:
    path = cluster_metadata_path(cluster_id, base_dir=base_dir)
    return _atomic_write_private(path, json.dumps(dict(metadata), indent=2, sort_keys=True) + "\n")


def load_cluster_metadata(cluster_id: str, *, base_dir: Path | None = None) -> dict[str, Any]:
    path = cluster_metadata_path(cluster_id, base_dir=base_dir)
    if not path.is_file():
        return {}
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
        return parsed if isinstance(parsed, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def save_cluster_credential(cluster_id: str, payload: Mapping[str, Any], *, base_dir: Path | None = None) -> Path:
    path = cluster_credential_path(cluster_id, base_dir=base_dir)
    return _atomic_write_private(path, json.dumps(dict(payload), indent=2, sort_keys=True) + "\n")


def load_cluster_credential(cluster_id: str, *, base_dir: Path | None = None) -> dict[str, Any]:
    path = cluster_credential_path(cluster_id, base_dir=base_dir)
    if not path.is_file():
        return {}
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
        return parsed if isinstance(parsed, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


# ---------------------------------------------------------------------------
# 1. Kubeconfig Builder, Impersonation Injection & Safe Context Merge
# ---------------------------------------------------------------------------


def build_exec_kubeconfig(
    *,
    cluster_id: str,
    api_server: str,
    ca_data: str | None = None,
    ca_file: str | None = None,
    tls_server_name: str | None = None,
    impersonate_user: str | None = None,
    impersonate_groups: Sequence[str] = (),
    namespace: str | None = None,
    exec_command: str | None = None,
    exec_args: Sequence[str] | None = None,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    """Build a secret-free Kubernetes kubeconfig using `fwdi clusters exec-credential`."""
    slug = _safe_cluster_slug(cluster_id)
    context_name = f"fwdi-{slug}"
    cluster_name = f"fwdi-{slug}"
    user_name = f"fwdi-{slug}-user"

    cluster_entry: dict[str, Any] = {"server": api_server.rstrip("/")}
    if ca_data:
        cluster_entry["certificate-authority-data"] = ca_data.strip()
    elif ca_file:
        ca_bytes = Path(ca_file).expanduser().read_bytes()
        cluster_entry["certificate-authority-data"] = base64.b64encode(ca_bytes).decode("ascii")
    if tls_server_name:
        cluster_entry["tls-server-name"] = tls_server_name.strip()

    resolved_cmd = exec_command or shutil.which("fwdi") or shutil.which("forward") or sys.executable
    if exec_args is not None:
        resolved_args = list(exec_args)
    elif Path(resolved_cmd).name.startswith("python"):
        resolved_args = ["-m", "fwdi", "clusters", "exec-credential", cluster_id]
    else:
        resolved_args = ["clusters", "exec-credential", cluster_id]

    if base_dir is not None:
        resolved_args.extend(["--state-dir", str(base_dir.expanduser())])

    user_entry: dict[str, Any] = {
        "exec": {
            "apiVersion": "client.authentication.k8s.io/v1",
            "command": resolved_cmd,
            "args": resolved_args,
            "interactiveMode": "IfAvailable",
            "provideClusterInfo": False,
        }
    }
    if impersonate_user:
        user_entry["as"] = impersonate_user.strip()
    groups = [g.strip() for g in impersonate_groups if g and g.strip()]
    if groups:
        user_entry["as-groups"] = groups

    ctx_spec: dict[str, Any] = {"cluster": cluster_name, "user": user_name}
    if namespace:
        ctx_spec["namespace"] = namespace.strip()

    return {
        "apiVersion": "v1",
        "kind": "Config",
        "preferences": {},
        "clusters": [{"name": cluster_name, "cluster": cluster_entry}],
        "users": [{"name": user_name, "user": user_entry}],
        "contexts": [{"name": context_name, "context": ctx_spec}],
        "current-context": context_name,
    }


def apply_kubeconfig_overrides(
    kubeconfig_yaml: str,
    *,
    impersonate_user: str | None = None,
    impersonate_groups: Sequence[str] = (),
    namespace: str | None = None,
    server_override: str | None = None,
    tls_server_name: str | None = None,
) -> str:
    """Apply optional `as:` impersonation / namespace / tunnel server overrides to a fetched kubeconfig."""
    doc = yaml.safe_load(kubeconfig_yaml)
    if not isinstance(doc, dict):
        return kubeconfig_yaml
    if server_override or tls_server_name:
        for item in doc.get("clusters") or []:
            if isinstance(item, dict) and isinstance(item.get("cluster"), dict):
                if server_override:
                    item["cluster"]["server"] = server_override.rstrip("/")
                if tls_server_name:
                    item["cluster"]["tls-server-name"] = tls_server_name.strip()
    if impersonate_user or impersonate_groups:
        groups = [g.strip() for g in impersonate_groups if g and g.strip()]
        for item in doc.get("users") or []:
            if isinstance(item, dict) and isinstance(item.get("user"), dict):
                if impersonate_user:
                    item["user"]["as"] = impersonate_user.strip()
                if groups:
                    item["user"]["as-groups"] = groups
    if namespace:
        for item in doc.get("contexts") or []:
            if isinstance(item, dict) and isinstance(item.get("context"), dict):
                item["context"]["namespace"] = namespace.strip()
    return yaml.safe_dump(doc, sort_keys=False)


def merge_fwdi_context_into_kubeconfig(
    target_path: Path,
    source_kubeconfig: Mapping[str, Any],
    *,
    set_current_context: bool = False,
) -> dict[str, Any]:
    """Merge FWDI-managed cluster/user/context entries atomically while preserving unrelated contexts."""
    resolved_target = target_path.expanduser()
    existing: dict[str, Any] = {}
    if resolved_target.is_file():
        loaded = yaml.safe_load(resolved_target.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            existing = loaded

    merged: dict[str, Any] = {
        "apiVersion": existing.get("apiVersion", "v1"),
        "kind": existing.get("kind", "Config"),
        "preferences": existing.get("preferences", {}),
        "clusters": list(existing.get("clusters") or []),
        "users": list(existing.get("users") or []),
        "contexts": list(existing.get("contexts") or []),
    }
    if existing.get("current-context"):
        merged["current-context"] = existing["current-context"]

    def _upsert(section: str, items: Sequence[Mapping[str, Any]]) -> list[str]:
        names: list[str] = []
        existing_list: list[dict[str, Any]] = [e for e in merged[section] if isinstance(e, dict)]
        by_name = {str(e.get("name")): idx for idx, e in enumerate(existing_list) if e.get("name")}
        for item in items:
            name = str(item.get("name") or "")
            if not name:
                continue
            names.append(name)
            if name in by_name:
                existing_list[by_name[name]] = dict(item)
            else:
                by_name[name] = len(existing_list)
                existing_list.append(dict(item))
        merged[section] = existing_list
        return names

    _upsert("clusters", source_kubeconfig.get("clusters") or [])
    _upsert("users", source_kubeconfig.get("users") or [])
    context_names = _upsert("contexts", source_kubeconfig.get("contexts") or [])

    new_ctx = str(source_kubeconfig.get("current-context") or (context_names[0] if context_names else ""))
    if set_current_context and new_ctx:
        merged["current-context"] = new_ctx
    elif not merged.get("current-context") and new_ctx:
        # Preserve an existing current-context; only initialize when the file had none.
        merged["current-context"] = new_ctx

    _atomic_write_private(resolved_target, yaml.safe_dump(merged, sort_keys=False))
    return {
        "mergedInto": str(resolved_target),
        "contextName": new_ctx,
        "currentContext": merged.get("current-context"),
        "currentContextChanged": bool(set_current_context and new_ctx),
        "unrelatedContextsPreserved": True,
    }


def remove_fwdi_context_from_kubeconfig(target_path: Path, cluster_id: str) -> bool:
    """Remove only `fwdi-<cluster_id>` entries from a shared kubeconfig, preserving all unrelated contexts."""
    resolved = target_path.expanduser()
    if not resolved.is_file():
        return False
    loaded = yaml.safe_load(resolved.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        return False
    slug = _safe_cluster_slug(cluster_id)
    target_names = {f"fwdi-{slug}", f"fwdi-{slug}-user"}
    changed = False
    for section in ("clusters", "users", "contexts"):
        items = loaded.get(section)
        if isinstance(items, list):
            filtered = [
                item for item in items if not (isinstance(item, dict) and str(item.get("name")) in target_names)
            ]
            if len(filtered) != len(items):
                loaded[section] = filtered
                changed = True
    if str(loaded.get("current-context") or "") in target_names:
        remaining = [
            str(c.get("name")) for c in (loaded.get("contexts") or []) if isinstance(c, dict) and c.get("name")
        ]
        loaded["current-context"] = remaining[0] if remaining else ""
        changed = True
    if changed:
        _atomic_write_private(resolved, yaml.safe_dump(loaded, sort_keys=False))
    return changed


# ---------------------------------------------------------------------------
# 2. OIDC Discovery, PKCE Loopback Login & Kubernetes ExecCredential Plugin
# ---------------------------------------------------------------------------


def discover_oidc_endpoints(issuer: str, *, http_client: httpx.Client | None = None) -> dict[str, str]:
    """Fetch authorization & token endpoints from standard `.well-known/openid-configuration`."""
    well_known = issuer.rstrip("/") + "/.well-known/openid-configuration"
    own_client = http_client is None
    client = http_client or httpx.Client(timeout=15.0)
    try:
        resp = client.get(well_known)
        resp.raise_for_status()
        doc = resp.json()
        if not isinstance(doc, dict):
            raise ValueError(f"Invalid OIDC discovery response from {well_known}")
        auth_ep = str(doc.get("authorization_endpoint") or "").strip()
        token_ep = str(doc.get("token_endpoint") or "").strip()
        if not auth_ep or not token_ep:
            raise ValueError(f"OIDC discovery at {well_known} missing authorization_endpoint or token_endpoint")
        return {"authorization_endpoint": auth_ep, "token_endpoint": token_ep}
    finally:
        if own_client:
            client.close()


def _cluster_token(body: Mapping[str, Any], *, issuer: str, resource: str | None) -> tuple[str, str]:
    """A resource-bound grant must present an access token, never a client-audience ID token."""
    token_types: tuple[str, ...]
    if resource:
        token_types = ("access_token",)
    elif is_oikos_oidc_issuer(issuer):
        token_types = ("access_token", "id_token")
    else:
        token_types = ("id_token", "access_token")
    for token_type in token_types:
        token = body.get(token_type)
        if isinstance(token, str) and token.strip():
            return token.strip(), token_type
    if resource:
        raise ValueError("Resource-scoped OIDC response requires a non-empty access_token")
    raise ValueError("OIDC response returned neither id_token nor access_token")


def refresh_oidc_credential(
    *,
    issuer: str,
    client_id: str,
    refresh_token: str,
    client_secret: str | None = None,
    resource: str | None = None,
    token_endpoint: str | None = None,
    http_client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Refresh an OIDC ID/access token using a stored refresh token."""
    own_client = http_client is None
    client = http_client or httpx.Client(timeout=20.0)
    try:
        ep = token_endpoint or discover_oidc_endpoints(issuer, http_client=client)["token_endpoint"]
        form: dict[str, str] = {
            "grant_type": "refresh_token",
            "client_id": client_id,
            "refresh_token": refresh_token,
        }
        if client_secret:
            form["client_secret"] = client_secret
        if resource:
            form["resource"] = resource
        resp = client.post(ep, data=form)
        resp.raise_for_status()
        body = resp.json()
        if not isinstance(body, dict):
            raise ValueError("Invalid token refresh response from OIDC provider")
        token, token_type = _cluster_token(body, issuer=issuer, resource=resource)
        exp_dt = decode_jwt_expiry(token)
        if exp_dt is None and isinstance(body.get("expires_in"), (int, float)):
            exp_dt = datetime.now(UTC) + timedelta(seconds=float(body["expires_in"]))
        refreshed: dict[str, Any] = {
            "token": token,
            "token_type": token_type,
            "refresh_token": str(body.get("refresh_token") or refresh_token),
            "expires_at": _format_iso_utc(exp_dt) if exp_dt is not None else None,
            "issuer": issuer,
            "client_id": client_id,
            "token_endpoint": ep,
            "updated_at": _format_iso_utc(datetime.now(UTC)),
        }
        if resource:
            refreshed["resource"] = resource
        return refreshed
    finally:
        if own_client:
            client.close()


def run_oidc_pkce_login(
    cluster_id: str,
    *,
    issuer: str,
    client_id: str,
    client_secret: str | None = None,
    scopes: Sequence[str] | None = None,
    resource: str | None = None,
    auth_mode: str | None = None,
    open_browser: bool = True,
    timeout_seconds: float = 180.0,
    base_dir: Path | None = None,
    http_client: httpx.Client | None = None,
) -> dict[str, Any]:
    """Run RFC 7636 PKCE loopback OAuth2 sign-in and store renewable credentials with mode 0600."""
    own_client = http_client is None
    client = http_client or httpx.Client(timeout=20.0)
    oikos_mode = auth_mode == "oikos_oidc" or is_oikos_oidc_issuer(issuer)
    effective_scopes = (
        tuple(scopes)
        if scopes is not None
        else (DEFAULT_OIKOS_OIDC_SCOPES if oikos_mode else ("openid", "email", "profile"))
    )
    effective_resource = (
        resource.strip()
        if resource and resource.strip()
        else (build_oikos_cluster_resource(cluster_id) if oikos_mode else None)
    )
    effective_auth_mode = auth_mode or ("oikos_oidc" if oikos_mode else "google_oidc")
    try:
        endpoints = discover_oidc_endpoints(issuer, http_client=client)
        verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")
        challenge = (
            base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
        )
        state = secrets.token_urlsafe(24)

        received: dict[str, str] = {}
        done_event = threading.Event()

        class _CallbackHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                parsed = urllib.parse.urlparse(self.path)
                qs = urllib.parse.parse_qs(parsed.query)
                received["code"] = (qs.get("code") or [""])[0]
                received["state"] = (qs.get("state") or [""])[0]
                received["error"] = (qs.get("error") or [""])[0]
                body = (
                    b"<html><body><h2>Forward CLI authentication complete.</h2>"
                    b"<p>You may close this tab.</p></body></html>"
                )
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                done_event.set()

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                return

        server = http.server.HTTPServer(("127.0.0.1", 0), _CallbackHandler)
        port = server.server_address[1]
        # Preserve the registered loopback host for existing non-Oikos clients.
        redirect_host = "localhost" if oikos_mode else "127.0.0.1"
        redirect_uri = f"http://{redirect_host}:{port}/callback"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            params: dict[str, str] = {
                "response_type": "code",
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "scope": " ".join(effective_scopes),
                "state": state,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            }
            if effective_resource:
                params["resource"] = effective_resource
            if not oikos_mode:
                params["access_type"] = "offline"
                params["prompt"] = "consent"
            auth_url = f"{endpoints['authorization_endpoint']}?{urllib.parse.urlencode(params)}"
            if open_browser:
                webbrowser.open(auth_url)
            print(f"Open this URL to sign in for cluster {cluster_id}:\n  {auth_url}", file=sys.stderr)
            if not done_event.wait(timeout=timeout_seconds):
                raise TimeoutError(f"OIDC sign-in timed out after {int(timeout_seconds)}s for cluster {cluster_id!r}.")
        finally:
            server.shutdown()
            server.server_close()

        if received.get("error"):
            raise RuntimeError(f"OIDC provider returned error={received['error']!r}.")
        if received.get("state") != state:
            raise RuntimeError("OIDC state mismatch; aborting login.")
        code = received.get("code", "")
        if not code:
            raise RuntimeError("OIDC callback did not contain an authorization code.")

        form: dict[str, str] = {
            "grant_type": "authorization_code",
            "code": code,
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "code_verifier": verifier,
        }
        if client_secret:
            form["client_secret"] = client_secret
        if effective_resource:
            form["resource"] = effective_resource
        token_resp = client.post(endpoints["token_endpoint"], data=form)
        token_resp.raise_for_status()
        body = token_resp.json()
        if not isinstance(body, dict):
            raise ValueError("Invalid token exchange response from OIDC provider")
        token, token_type = _cluster_token(body, issuer=issuer, resource=effective_resource)
        exp_dt = decode_jwt_expiry(token)
        if exp_dt is None and isinstance(body.get("expires_in"), (int, float)):
            exp_dt = datetime.now(UTC) + timedelta(seconds=float(body["expires_in"]))
        cred_record: dict[str, Any] = {
            "cluster_id": cluster_id,
            "auth_mode": effective_auth_mode,
            "token": token,
            "token_type": token_type,
            "refresh_token": str(body.get("refresh_token") or ""),
            "expires_at": _format_iso_utc(exp_dt) if exp_dt is not None else None,
            "issuer": issuer,
            "client_id": client_id,
            "token_endpoint": endpoints["token_endpoint"],
            "updated_at": _format_iso_utc(datetime.now(UTC)),
        }
        if effective_resource:
            cred_record["resource"] = effective_resource
        saved_path = save_cluster_credential(cluster_id, cred_record, base_dir=base_dir)
        return {
            "status": "authenticated",
            "clusterId": cluster_id,
            "authMode": effective_auth_mode,
            "issuer": issuer,
            "resource": effective_resource,
            "credentialPath": str(saved_path),
            "hasRefreshToken": bool(cred_record["refresh_token"]),
            "expiresAt": cred_record["expires_at"],
        }
    finally:
        if own_client:
            client.close()


def resolve_exec_credential(
    cluster_id: str,
    *,
    base_dir: Path | None = None,
    now_fn: Callable[[], datetime] = lambda: datetime.now(UTC),
    http_client: httpx.Client | None = None,
    warn_stream: Any = None,
) -> dict[str, Any]:
    """Produce a Kubernetes `client.authentication.k8s.io/v1` `ExecCredential` payload.

    Automatically refreshes an expired/expiring OIDC credential when a refresh token is stored,
    warns on stderr when a non-refreshable token expires within 48 hours, and fails closed
    with actionable remediation when no valid credential exists.
    """
    stream = warn_stream if warn_stream is not None else sys.stderr
    cred = load_cluster_credential(cluster_id, base_dir=base_dir)
    meta = load_cluster_metadata(cluster_id, base_dir=base_dir)
    now = now_fn()

    token = str(cred.get("token") or "").strip()
    exp_dt = _parse_iso_utc(cred.get("expires_at")) or (decode_jwt_expiry(token) if token else None)
    needs_refresh = not token or (
        exp_dt is not None and (exp_dt - now).total_seconds() <= DEFAULT_TOKEN_REFRESH_MARGIN_SECONDS
    )

    if needs_refresh:
        refresh_token = str(cred.get("refresh_token") or "").strip()
        issuer = str(cred.get("issuer") or meta.get("oidcIssuer") or "").strip()
        client_id = str(cred.get("client_id") or meta.get("oidcClientId") or "").strip()
        secret_env = str(meta.get("oidcClientSecretEnv") or "").strip()
        client_secret = os.getenv(secret_env) if secret_env else None
        # Reconnecting can change metadata, but only a new login can bind a new audience.
        resource = str(cred.get("resource") or "").strip() or None
        token_ep = str(cred.get("token_endpoint") or "").strip() or None
        if refresh_token and issuer and client_id:
            refreshed = refresh_oidc_credential(
                issuer=issuer,
                client_id=client_id,
                refresh_token=refresh_token,
                client_secret=client_secret,
                resource=resource,
                token_endpoint=token_ep,
                http_client=http_client,
            )
            merged = {**cred, **refreshed, "cluster_id": cluster_id}
            save_cluster_credential(cluster_id, merged, base_dir=base_dir)
            token = str(merged["token"])
            exp_dt = _parse_iso_utc(merged.get("expires_at")) or decode_jwt_expiry(token)
        else:
            if exp_dt is not None and exp_dt <= now:
                raise PermissionError(
                    f"Cluster credential for {cluster_id!r} expired at {_format_iso_utc(exp_dt)}. "
                    f"Run `forward clusters auth-oidc {cluster_id}` or `forward clusters connect {cluster_id}` "
                    "to renew access."
                )
            if not token:
                raise PermissionError(
                    f"No cached credential found for cluster {cluster_id!r}. "
                    f"Run `forward clusters auth-oidc {cluster_id}` or `forward clusters connect {cluster_id}` first."
                )

    if exp_dt is not None and not cred.get("refresh_token"):
        hours_left = (exp_dt - now).total_seconds() / 3600.0
        if 0 < hours_left <= DEFAULT_TOKEN_EXPIRY_WARN_HOURS:
            print(
                f"Warning: credential for cluster {cluster_id!r} expires in {hours_left:.1f}h "
                f"({_format_iso_utc(exp_dt)}). Run `forward clusters auth-oidc {cluster_id}` to switch to "
                "auto-refreshing OIDC.",
                file=stream,
            )

    status_obj: dict[str, Any] = {"token": token}
    if exp_dt is not None:
        status_obj["expirationTimestamp"] = _format_iso_utc(exp_dt)
    return {
        "apiVersion": "client.authentication.k8s.io/v1",
        "kind": "ExecCredential",
        "status": status_obj,
    }


def import_cluster_token(
    cluster_id: str,
    *,
    token: str | None = None,
    token_file: Path | None = None,
    kubeconfig_file: Path | None = None,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    """Import an existing bearer/OIDC token (e.g. from a legacy kubeconfig) into the managed 0600 credential store."""
    resolved_token = (token or "").strip()
    if not resolved_token and token_file is not None:
        resolved_token = token_file.expanduser().read_text(encoding="utf-8").strip()
    if not resolved_token and kubeconfig_file is not None:
        kc_doc = yaml.safe_load(kubeconfig_file.expanduser().read_text(encoding="utf-8"))
        if isinstance(kc_doc, dict):
            for u in kc_doc.get("users") or []:
                if isinstance(u, dict) and isinstance(u.get("user"), dict):
                    cand = str(u["user"].get("token") or "").strip()
                    if cand:
                        resolved_token = cand
                        break
    if not resolved_token:
        raise ValueError("No token provided; pass --import-token-file or --import-kubeconfig containing a user token.")
    exp_dt = decode_jwt_expiry(resolved_token)
    saved = save_cluster_credential(
        cluster_id,
        {
            "cluster_id": cluster_id,
            "auth_mode": "imported_token",
            "token": resolved_token,
            "expires_at": _format_iso_utc(exp_dt) if exp_dt is not None else None,
            "updated_at": _format_iso_utc(datetime.now(UTC)),
        },
        base_dir=base_dir,
    )
    return {
        "status": "imported",
        "clusterId": cluster_id,
        "credentialPath": str(saved),
        "expiresAt": _format_iso_utc(exp_dt) if exp_dt is not None else None,
    }


# ---------------------------------------------------------------------------
# 3. Bastion SSH Tunnel Manager (`forward clusters tunnel start|status|stop`)
# ---------------------------------------------------------------------------


def _pid_is_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _tcp_probe(host: str, port: int, *, timeout_seconds: float = 1.5) -> tuple[bool, str]:
    try:
        with socket.create_connection((host, port), timeout=timeout_seconds):
            return True, f"TCP {host}:{port} reachable"
    except OSError as exc:
        return False, f"TCP {host}:{port} unreachable ({exc.__class__.__name__}: {exc})"


def start_cluster_tunnel(
    cluster_id: str,
    *,
    bastion: str | None = None,
    bastion_user: str | None = None,
    target_host: str | None = None,
    target_port: int = 443,
    local_port: int = 16443,
    identity_file: str | None = None,
    base_dir: Path | None = None,
    popen_fn: Callable[..., Any] = subprocess.Popen,
    tcp_probe_fn: Callable[[str, int], tuple[bool, str]] | None = None,
) -> dict[str, Any]:
    """Start a managed local SSH port-forward to a private cluster Kubernetes API VIP."""
    meta = load_cluster_metadata(cluster_id, base_dir=base_dir)
    resolved_bastion = (bastion or str(meta.get("bastion") or "")).strip()
    resolved_user = (bastion_user or str(meta.get("bastionUser") or "")).strip()
    resolved_target = (target_host or str(meta.get("apiVip") or "")).strip()
    if not resolved_bastion:
        raise ValueError("Bastion host is required (pass --bastion or save it via `forward clusters connect`).")
    if not resolved_target:
        raise ValueError(
            "Target API VIP/host is required (pass --target-host or save --api-vip via `clusters connect`)."
        )

    state_file = cluster_tunnel_state_path(cluster_id, base_dir=base_dir)
    if state_file.is_file():
        existing = json.loads(state_file.read_text(encoding="utf-8"))
        if isinstance(existing, dict) and _pid_is_alive(int(existing.get("pid") or 0)):
            return {
                "status": "already_running",
                "clusterId": cluster_id,
                **existing,
            }

    ssh_bin = shutil.which("ssh")
    if not ssh_bin:
        raise FileNotFoundError("`ssh` binary not found in PATH.")
    dest = f"{resolved_user}@{resolved_bastion}" if resolved_user else resolved_bastion
    cmd = [
        ssh_bin,
        "-N",
        "-o",
        "ExitOnForwardFailure=yes",
        "-o",
        "ServerAliveInterval=30",
        "-o",
        "ServerAliveCountMax=3",
        "-o",
        "BatchMode=yes",
        "-L",
        f"127.0.0.1:{local_port}:{resolved_target}:{target_port}",
    ]
    if identity_file:
        cmd.extend(["-i", str(Path(identity_file).expanduser())])
    cmd.append(dest)

    proc = popen_fn(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        start_new_session=True,
    )
    probe = tcp_probe_fn or (lambda h, p: _tcp_probe(h, p, timeout_seconds=0.5))
    ready = False
    deadline = time.monotonic() + 5.0
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            err_raw = proc.stderr.read() if proc.stderr is not None else b""
            err_msg = err_raw.decode("utf-8", errors="replace").strip() if isinstance(err_raw, bytes) else str(err_raw)
            raise RuntimeError(f"SSH bastion tunnel exited early (rc={proc.returncode}): {redact_text(err_msg)}")
        ok, _ = probe("127.0.0.1", local_port)
        if ok:
            ready = True
            break
        time.sleep(0.15)

    state = {
        "pid": int(proc.pid),
        "bastion": dest,
        "localAddress": f"127.0.0.1:{local_port}",
        "targetAddress": f"{resolved_target}:{target_port}",
        "ready": ready,
        "startedAt": _format_iso_utc(datetime.now(UTC)),
    }
    _atomic_write_private(state_file, json.dumps(state, indent=2) + "\n")
    return {"status": "running" if ready else "starting", "clusterId": cluster_id, **state}


def get_cluster_tunnel_status(
    cluster_id: str,
    *,
    base_dir: Path | None = None,
    tcp_probe_fn: Callable[[str, int], tuple[bool, str]] | None = None,
) -> dict[str, Any]:
    state_file = cluster_tunnel_state_path(cluster_id, base_dir=base_dir)
    if not state_file.is_file():
        return {"status": "stopped", "clusterId": cluster_id, "running": False}
    raw = json.loads(state_file.read_text(encoding="utf-8"))
    pid = int(raw.get("pid") or 0)
    alive = _pid_is_alive(pid)
    local_addr = str(raw.get("localAddress") or "")
    tcp_ok = False
    if alive and ":" in local_addr:
        host, port_s = local_addr.rsplit(":", 1)
        probe = tcp_probe_fn or (lambda h, p: _tcp_probe(h, p, timeout_seconds=1.0))
        tcp_ok, _ = probe(host, int(port_s))
    return {
        "status": "running" if (alive and tcp_ok) else ("degraded" if alive else "stale"),
        "clusterId": cluster_id,
        "running": alive,
        "tcpReachable": tcp_ok,
        **raw,
    }


def stop_cluster_tunnel(cluster_id: str, *, base_dir: Path | None = None) -> dict[str, Any]:
    state_file = cluster_tunnel_state_path(cluster_id, base_dir=base_dir)
    if not state_file.is_file():
        return {"status": "stopped", "clusterId": cluster_id, "wasRunning": False}
    raw = json.loads(state_file.read_text(encoding="utf-8"))
    pid = int(raw.get("pid") or 0)
    was_running = _pid_is_alive(pid)
    if was_running:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    state_file.unlink(missing_ok=True)
    return {"status": "stopped", "clusterId": cluster_id, "pid": pid, "wasRunning": was_running}


# ---------------------------------------------------------------------------
# 4. Deterministic Audited Helm Post-Renderer & Live Helm Wrapper
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class HelmAdaptationChange:
    """Single audited mutation performed by a Plane 2B Helm post-renderer profile."""

    kind: str
    name: str
    namespace: str
    action: Literal["removed_document", "removed_rbac_rule", "narrowed_rbac_rule"]
    reason: str
    resources: tuple[str, ...] = ()
    verbs_before: tuple[str, ...] = ()
    verbs_after: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "name": self.name,
            "namespace": self.namespace,
            "action": self.action,
            "reason": self.reason,
            "resources": list(self.resources),
            "verbsBefore": list(self.verbs_before),
            "verbsAfter": list(self.verbs_after),
        }


@dataclass(frozen=True)
class HelmAdaptationResult:
    """Output of an explicit-opt-in Plane 2B Helm post-renderer run."""

    profile: AdaptationProfile
    rendered_yaml: str
    changes: tuple[HelmAdaptationChange, ...]
    recommended_helm_sets: tuple[str, ...] = ()

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "profile": self.profile,
            "changeCount": len(self.changes),
            "changes": [c.to_dict() for c in self.changes],
            "recommendedHelmSets": list(self.recommended_helm_sets),
        }


def detect_suggested_adaptation_profile(raw_text: str) -> AdaptationProfile | None:
    """Heuristically identify a known audited adaptation profile from rendered Helm YAML."""
    lower = raw_text.lower()
    if "tailscale" in lower and (
        "proxygrouppolicies" in lower or "validatingadmissionpolicies" in lower or "tailscale-operator" in lower
    ):
        return "tailscale-operator"
    if "ray.io" in lower and ("kuberay" in lower or "rayclusters" in lower):
        return "kuberay-single-namespace"
    return None


def adapt_rendered_helm_manifests(raw_text: str, *, profile: AdaptationProfile) -> HelmAdaptationResult:
    """Apply a deterministic, audited Plane 2B post-renderer profile to rendered Helm YAML.

    Fail-closed guarantee: never strips arbitrary security violations (e.g. `impersonate`,
    `privileged: true`, or `kube-system` writes) so unsafe chart modes remain rejected by preflight
    and Kubernetes admission.
    """
    if profile not in VALID_ADAPTATION_PROFILES:
        raise ValueError(f"Unsupported adaptation profile {profile!r}; valid: {VALID_ADAPTATION_PROFILES}")

    docs = [d for d in yaml.safe_load_all(raw_text) if isinstance(d, dict)]
    changes: list[HelmAdaptationChange] = []
    out_docs: list[dict[str, Any]] = []
    recommended_sets: tuple[str, ...] = ()

    if profile == "tailscale-operator":
        recommended_sets = (
            "apiServerProxyConfig.mode=false",
            "apiServerProxyConfig.allowImpersonation=false",
        )
        for doc in docs:
            kind = str(doc.get("kind") or "")
            raw_meta = doc.get("metadata")
            meta: dict[str, Any] = raw_meta if isinstance(raw_meta, dict) else {}
            name = str(meta.get("name") or "<unnamed>")
            namespace = str(meta.get("namespace") or "")

            if kind == "ClusterRole" and isinstance(doc.get("rules"), list):
                new_rules: list[dict[str, Any]] = []
                for rule in doc["rules"]:
                    if not isinstance(rule, dict):
                        continue
                    resources = [str(r) for r in (rule.get("resources") or [])]
                    verbs = [str(v) for v in (rule.get("verbs") or [])]
                    # 1. Strip unconditional ValidatingAdmissionPolicy write rules rendered by upstream chart
                    vap_hits = [
                        r
                        for r in resources
                        if r in {"validatingadmissionpolicies", "validatingadmissionpolicybindings"}
                    ]
                    if vap_hits:
                        remaining_res = [
                            r
                            for r in resources
                            if r not in {"validatingadmissionpolicies", "validatingadmissionpolicybindings"}
                        ]
                        changes.append(
                            HelmAdaptationChange(
                                kind=kind,
                                name=name,
                                namespace=namespace,
                                action="removed_rbac_rule",
                                reason=(
                                    "Plane 2B reserves ValidatingAdmissionPolicy writes for the platform control plane "
                                    "(unused when ProxyGroupPolicy is disabled)."
                                ),
                                resources=tuple(vap_hits),
                                verbs_before=tuple(verbs),
                                verbs_after=(),
                            )
                        )
                        if not remaining_res:
                            continue
                        rule = {**rule, "resources": remaining_res}
                        resources = remaining_res

                    # 2. Narrow proxygrouppolicies to read-only (get/list/watch)
                    if any(r == "proxygrouppolicies" or r.startswith("proxygrouppolicies/") for r in resources):
                        ro_verbs = [v for v in verbs if v in {"get", "list", "watch"}]
                        if ro_verbs != verbs:
                            changes.append(
                                HelmAdaptationChange(
                                    kind=kind,
                                    name=name,
                                    namespace=namespace,
                                    action="narrowed_rbac_rule" if ro_verbs else "removed_rbac_rule",
                                    reason="Plane 2B restricts proxygrouppolicies to read-only (get/list/watch).",
                                    resources=tuple(resources),
                                    verbs_before=tuple(verbs),
                                    verbs_after=tuple(ro_verbs),
                                )
                            )
                            if not ro_verbs:
                                continue
                            rule = {**rule, "verbs": ro_verbs}
                    new_rules.append(rule)
                doc = {**doc, "rules": new_rules}
            elif kind == "Role" and isinstance(doc.get("rules"), list):
                new_role_rules: list[dict[str, Any]] = []
                for rule in doc["rules"]:
                    if not isinstance(rule, dict):
                        continue
                    resources = [str(r) for r in (rule.get("resources") or [])]
                    verbs = [str(v) for v in (rule.get("verbs") or [])]
                    if "serviceaccounts/token" in resources:
                        remaining = [r for r in resources if r != "serviceaccounts/token"]
                        changes.append(
                            HelmAdaptationChange(
                                kind=kind,
                                name=name,
                                namespace=namespace,
                                action="removed_rbac_rule",
                                reason=(
                                    "Plane 2B restricts serviceaccounts/token writes "
                                    "(unused for OAuth/Ingress proxies)."
                                ),
                                resources=("serviceaccounts/token",),
                                verbs_before=tuple(verbs),
                                verbs_after=(),
                            )
                        )
                        if not remaining:
                            continue
                        rule = {**rule, "resources": remaining}
                    new_role_rules.append(rule)
                doc = {**doc, "rules": new_role_rules}
            out_docs.append(doc)

    elif profile in {"strip-crds", "kuberay-single-namespace"}:
        if profile == "kuberay-single-namespace":
            recommended_sets = ("singleNamespaceInstall=true", "crds.install=false")
        for doc in docs:
            kind = str(doc.get("kind") or "")
            raw_meta = doc.get("metadata")
            doc_meta: dict[str, Any] = raw_meta if isinstance(raw_meta, dict) else {}
            name = str(doc_meta.get("name") or "<unnamed>")
            namespace = str(doc_meta.get("namespace") or "")
            if kind == "CustomResourceDefinition":
                changes.append(
                    HelmAdaptationChange(
                        kind=kind,
                        name=name,
                        namespace=namespace,
                        action="removed_document",
                        reason="CRDs are managed by the platform-owned CRD prerequisite add-on (DAC-18).",
                    )
                )
                continue
            if profile == "kuberay-single-namespace" and kind in {"ClusterRole", "ClusterRoleBinding"}:
                changes.append(
                    HelmAdaptationChange(
                        kind=kind,
                        name=name,
                        namespace=namespace,
                        action="removed_document",
                        reason="Namespace-scoped KubeRay profile omits cluster-wide RBAC.",
                    )
                )
                continue
            out_docs.append(doc)

    rendered = yaml.safe_dump_all(out_docs, explicit_start=True, sort_keys=False)
    return HelmAdaptationResult(
        profile=profile,
        rendered_yaml=rendered,
        changes=tuple(changes),
        recommended_helm_sets=recommended_sets,
    )


def run_managed_helm_install(
    *,
    release: str,
    chart: str,
    namespace: str | None = None,
    create_namespace: bool = False,
    version: str | None = None,
    values_files: Sequence[str] = (),
    set_values: Sequence[str] = (),
    kubeconfig: str | None = None,
    kube_context: str | None = None,
    kube_as_user: str | None = None,
    node_access_level: NodeAccessLevel = "managed_no_ssh",
    adapt: str | None = None,
    dry_run: bool = False,
    skip_server_dry_run: bool = False,
    wait: bool = False,
    timeout: str | None = None,
    run_cmd: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> dict[str, Any]:
    """Preflight, optionally adapt with explicit consent, server-dry-run, and install a Helm chart cleanly."""
    helm_bin = shutil.which("helm") or "helm"

    def _base_helm_args(*, include_cluster_flags: bool) -> list[str]:
        cmd = [helm_bin]
        if include_cluster_flags:
            if kubeconfig:
                cmd.extend(["--kubeconfig", str(Path(kubeconfig).expanduser())])
            if kube_context:
                cmd.extend(["--kube-context", kube_context])
            if kube_as_user:
                cmd.extend(["--kube-as-user", kube_as_user])
        return cmd

    def _chart_flags() -> list[str]:
        flags: list[str] = []
        if namespace:
            flags.extend(["--namespace", namespace])
        if version:
            flags.extend(["--version", version])
        for vf in values_files:
            flags.extend(["-f", vf])
        for sv in set_values:
            flags.extend(["--set", sv])
        return flags

    # 1. Local `helm template` (zero secrets sent to any remote service)
    tpl_cmd = [
        *_base_helm_args(include_cluster_flags=False),
        "template",
        release,
        chart,
        "--include-crds",
        *_chart_flags(),
    ]
    tpl_proc = run_cmd(tpl_cmd, capture_output=True, text=True, check=False)
    if tpl_proc.returncode != 0:
        raise RuntimeError(f"helm template failed (rc={tpl_proc.returncode}): {redact_text(tpl_proc.stderr.strip())}")

    initial_report = analyze_rendered_helm_text(tpl_proc.stdout, node_access_level=node_access_level)
    suggested_profile = detect_suggested_adaptation_profile(tpl_proc.stdout)

    selected_profile: AdaptationProfile | None = None
    adaptation_summary: dict[str, Any] | None = None
    effective_report = initial_report

    if adapt:
        if adapt == "auto":
            if suggested_profile is None and initial_report.verdict != "compatible":
                raise ValueError(
                    f"HELM_PREFLIGHT_FAILED: verdict={initial_report.verdict!r} with {len(initial_report.findings)} "
                    "finding(s) and no built-in safe adaptation profile matched."
                )
            selected_profile = suggested_profile
        else:
            if adapt not in VALID_ADAPTATION_PROFILES:
                raise ValueError(
                    f"Unknown --adapt profile {adapt!r}; valid: auto, {', '.join(VALID_ADAPTATION_PROFILES)}"
                )
            selected_profile = adapt  # type: ignore[assignment]

    if selected_profile is not None:
        adapted = adapt_rendered_helm_manifests(tpl_proc.stdout, profile=selected_profile)
        adaptation_summary = adapted.to_summary_dict()
        effective_report = analyze_rendered_helm_text(adapted.rendered_yaml, node_access_level=node_access_level)

    if effective_report.verdict != "compatible":
        hint = (
            f" Re-run with `--adapt {suggested_profile}` to preview & apply the audited Plane 2B post-renderer."
            if (suggested_profile and selected_profile is None)
            else ""
        )
        return {
            "status": "blocked_by_preflight",
            "release": release,
            "chart": chart,
            "namespace": namespace,
            "verdict": effective_report.verdict,
            "suggestedProfile": suggested_profile,
            "adaptation": adaptation_summary,
            "preflight": effective_report.to_dict(),
            "remediation": (
                f"Chart has {len(effective_report.findings)} Plane 2B policy finding(s) "
                f"(verdict={effective_report.verdict}).{hint}"
            ),
        }

    # Build temporary POSIX post-renderer wrapper when an adaptation profile is active
    post_renderer_script: Path | None = None
    try:
        pr_flags: list[str] = []
        if selected_profile is not None:
            fd, script_name = tempfile.mkstemp(prefix="fwdi-helm-pr-", suffix=".sh")
            post_renderer_script = Path(script_name)
            script_body = (
                "#!/usr/bin/env bash\n"
                "set -euo pipefail\n"
                f"exec {shlex.quote(sys.executable)} -m fwdi clusters helm post-renderer "
                f"--profile {shlex.quote(selected_profile)}\n"
            )
            os.fchmod(fd, 0o700)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(script_body)
            pr_flags = ["--post-renderer", str(post_renderer_script)]

        upgrade_common = [
            *_base_helm_args(include_cluster_flags=True),
            "upgrade",
            "--install",
            release,
            chart,
            *_chart_flags(),
            *pr_flags,
        ]
        if create_namespace:
            upgrade_common.append("--create-namespace")

        server_dry_run_ok: bool | None = None
        if not skip_server_dry_run:
            dry_cmd = [*upgrade_common, "--dry-run=server"]
            dry_proc = run_cmd(dry_cmd, capture_output=True, text=True, check=False)
            if dry_proc.returncode != 0:
                explained = explain_policy_error(dry_proc.stderr or dry_proc.stdout)
                return {
                    "status": "server_dry_run_failed",
                    "release": release,
                    "chart": chart,
                    "namespace": namespace,
                    "adaptation": adaptation_summary,
                    "preflight": effective_report.to_dict(),
                    "stderr": redact_text((dry_proc.stderr or "").strip()),
                    "explanation": explained,
                }
            server_dry_run_ok = True

        if dry_run:
            return {
                "status": "dry_run_passed",
                "release": release,
                "chart": chart,
                "namespace": namespace,
                "adaptation": adaptation_summary,
                "serverDryRunPassed": server_dry_run_ok,
                "preflight": effective_report.to_dict(),
            }

        apply_cmd = [*upgrade_common]
        if wait:
            apply_cmd.append("--wait")
        if timeout:
            apply_cmd.extend(["--timeout", timeout])
        apply_proc = run_cmd(apply_cmd, capture_output=True, text=True, check=False)
        if apply_proc.returncode != 0:
            explained = explain_policy_error(apply_proc.stderr or apply_proc.stdout)
            return {
                "status": "install_failed",
                "release": release,
                "chart": chart,
                "namespace": namespace,
                "adaptation": adaptation_summary,
                "stderr": redact_text((apply_proc.stderr or "").strip()),
                "explanation": explained,
            }

        return {
            "status": "installed",
            "release": release,
            "chart": chart,
            "namespace": namespace,
            "adaptation": adaptation_summary,
            "serverDryRunPassed": server_dry_run_ok,
            "stdout": redact_text((apply_proc.stdout or "").strip()),
        }
    finally:
        if post_renderer_script is not None:
            post_renderer_script.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# 5. Live 11-Check Cluster Diagnostics (`clusters doctor --live`)
# ---------------------------------------------------------------------------


def _extract_kubeconfig_inspect_fields(kc_path: Path) -> dict[str, Any]:
    raw = yaml.safe_load(kc_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return {}
    clusters = raw.get("clusters") or []
    users = raw.get("users") or []
    server = ""
    ca_pem: str | None = None
    tls_server_name: str | None = None
    if clusters and isinstance(clusters[0], dict) and isinstance(clusters[0].get("cluster"), dict):
        cobj = clusters[0]["cluster"]
        server = str(cobj.get("server") or "")
        tls_server_name = str(cobj.get("tls-server-name") or "") or None
        ca_b64 = cobj.get("certificate-authority-data")
        if isinstance(ca_b64, str) and ca_b64.strip():
            try:
                ca_pem = base64.b64decode(ca_b64).decode("utf-8", errors="ignore")
            except Exception:
                ca_pem = None
        elif isinstance(cobj.get("certificate-authority"), str):
            ca_file = Path(cobj["certificate-authority"]).expanduser()
            if ca_file.is_file():
                ca_pem = ca_file.read_text(encoding="utf-8", errors="ignore")

    impersonate_user: str | None = None
    inline_token: str | None = None
    has_exec = False
    if users and isinstance(users[0], dict) and isinstance(users[0].get("user"), dict):
        uobj = users[0]["user"]
        impersonate_user = str(uobj.get("as") or "") or None
        inline_token = str(uobj.get("token") or "") or None
        has_exec = isinstance(uobj.get("exec"), dict)

    return {
        "server": server,
        "ca_pem": ca_pem,
        "tls_server_name": tls_server_name,
        "impersonate_user": impersonate_user,
        "inline_token": inline_token,
        "has_exec": has_exec,
    }


def run_live_cluster_doctor_checks(
    cluster_id: str,
    *,
    kubeconfig_path: Path,
    base_dir: Path | None = None,
    now_fn: Callable[[], datetime] = lambda: datetime.now(UTC),
    run_cmd: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
    dns_resolver: Callable[[str], str] = socket.gethostbyname,
    tcp_probe_fn: Callable[[str, int], tuple[bool, str]] | None = None,
    tls_probe_fn: Callable[[str, int, str | None, str | None], tuple[bool, str]] | None = None,
) -> list[dict[str, Any]]:
    """Run client-side live diagnostics (tooling, DNS, TCP, TLS, token expiry, API discovery, RBAC, identity)."""
    checks: list[dict[str, Any]] = []

    # 1. Local CLI binaries
    kubectl_bin = shutil.which("kubectl")
    helm_bin = shutil.which("helm")
    checks.append(
        {
            "check": "tooling_binaries",
            "status": "pass" if (kubectl_bin and helm_bin) else "warn",
            "detail": f"kubectl={bool(kubectl_bin)} helm={bool(helm_bin)}",
            "remediation": (
                ""
                if (kubectl_bin and helm_bin)
                else "Install missing `kubectl` and `helm` binaries so standard Kubernetes workflows work."
            ),
        }
    )

    if not kubeconfig_path.is_file():
        return checks

    # Check 0600 permissions
    try:
        mode = stat.S_IMODE(kubeconfig_path.stat().st_mode)
        perms_ok = (mode & 0o077) == 0
    except OSError:
        perms_ok = True

    kc_info = _extract_kubeconfig_inspect_fields(kubeconfig_path)
    server_url = str(kc_info.get("server") or "")
    parsed = urllib.parse.urlparse(server_url)
    host = parsed.hostname or ""
    port = parsed.port or (443 if parsed.scheme == "https" else 80)

    # 2. DNS resolution
    if host:
        try:
            resolved_ip = dns_resolver(host)
            checks.append(
                {
                    "check": "dns_resolution",
                    "status": "pass",
                    "detail": f"{host} -> {resolved_ip} (kubeconfig_mode_safe={perms_ok})",
                    "remediation": (
                        "" if perms_ok else f"Tighten permissions: `chmod 600 {shlex.quote(str(kubeconfig_path))}`."
                    ),
                }
            )
        except OSError as exc:
            checks.append(
                {
                    "check": "dns_resolution",
                    "status": "fail",
                    "detail": f"DNS lookup failed for {host} ({exc.__class__.__name__})",
                    "remediation": "Check private DNS / Tailscale MagicDNS or use a local bastion tunnel.",
                }
            )
    else:
        checks.append(
            {
                "check": "dns_resolution",
                "status": "fail",
                "detail": "Kubeconfig missing cluster server URL",
                "remediation": f"Re-run `forward clusters connect {cluster_id}`.",
            }
        )

    # 3. TCP reachability
    tcp_ok = False
    if host:
        probe = tcp_probe_fn or (lambda h, p: _tcp_probe(h, p, timeout_seconds=2.5))
        tcp_ok, tcp_detail = probe(host, port)
        checks.append(
            {
                "check": "tcp_reachability",
                "status": "pass" if tcp_ok else "fail",
                "detail": tcp_detail,
                "remediation": (
                    ""
                    if tcp_ok
                    else (
                        f"API endpoint {host}:{port} is unreachable. Start your bastion tunnel "
                        f"(`forward clusters tunnel start {cluster_id}`) or verify Tailscale connectivity."
                    )
                ),
            }
        )

    # 4. TLS trust
    if host and tcp_ok and parsed.scheme == "https":
        if tls_probe_fn is not None:
            tls_ok, tls_detail = tls_probe_fn(host, port, kc_info.get("ca_pem"), kc_info.get("tls_server_name"))
        else:
            tls_ok, tls_detail = _default_tls_probe(
                host, port, ca_pem=kc_info.get("ca_pem"), server_name=kc_info.get("tls_server_name")
            )
        checks.append(
            {
                "check": "tls_trust",
                "status": "pass" if tls_ok else "fail",
                "detail": tls_detail,
                "remediation": (
                    ""
                    if tls_ok
                    else "Verify kubeconfig `certificate-authority-data` and `--tls-server-name` match the tenant API."
                ),
            }
        )

    # 5. Auth token expiry check
    cred = load_cluster_credential(cluster_id, base_dir=base_dir)
    raw_token = str(cred.get("token") or kc_info.get("inline_token") or "").strip()
    exp_dt = _parse_iso_utc(cred.get("expires_at")) or (decode_jwt_expiry(raw_token) if raw_token else None)
    has_refresh = bool(cred.get("refresh_token"))
    now = now_fn()
    if exp_dt is not None:
        hours_left = (exp_dt - now).total_seconds() / 3600.0
        if hours_left <= 0 and not has_refresh:
            checks.append(
                {
                    "check": "auth_token_expiry",
                    "status": "fail",
                    "detail": f"Token expired at {_format_iso_utc(exp_dt)}",
                    "remediation": (
                        f"Renew immediately with `forward clusters auth-oidc {cluster_id}` "
                        f"or `forward clusters connect {cluster_id}`."
                    ),
                }
            )
        elif hours_left <= DEFAULT_TOKEN_EXPIRY_WARN_HOURS and not has_refresh:
            checks.append(
                {
                    "check": "auth_token_expiry",
                    "status": "warn",
                    "detail": f"Non-refreshable token expires in {hours_left:.1f}h ({_format_iso_utc(exp_dt)})",
                    "remediation": (
                        f"Switch to auto-refreshing OIDC via `forward clusters auth-oidc {cluster_id}` before expiry."
                    ),
                }
            )
        else:
            checks.append(
                {
                    "check": "auth_token_expiry",
                    "status": "pass",
                    "detail": (
                        f"Valid until {_format_iso_utc(exp_dt)} "
                        f"(auto_refresh={has_refresh}, exec_plugin={bool(kc_info.get('has_exec'))})"
                    ),
                    "remediation": "",
                }
            )
    else:
        checks.append(
            {
                "check": "auth_token_expiry",
                "status": "info" if kc_info.get("has_exec") else "warn",
                "detail": (
                    "Managed via kubeconfig exec credential plugin"
                    if kc_info.get("has_exec")
                    else "No inspectable JWT expiry found in local credential cache"
                ),
                "remediation": (
                    ""
                    if kc_info.get("has_exec")
                    else f"Run `forward clusters connect {cluster_id}` to configure renewable exec credentials."
                ),
            }
        )

    # 6-8. Live kubectl checks (API discovery, Day-2 RBAC, Effective identity / impersonation)
    if kubectl_bin and tcp_ok:
        kc_arg = str(kubeconfig_path)
        ver_proc = run_cmd(
            [kubectl_bin, "--kubeconfig", kc_arg, "version", "--output=json"],
            capture_output=True,
            text=True,
            check=False,
        )
        api_ok = ver_proc.returncode == 0
        server_ver = ""
        if api_ok:
            try:
                vdoc = json.loads(ver_proc.stdout)
                server_ver = str((vdoc.get("serverVersion") or {}).get("gitVersion") or "")
            except json.JSONDecodeError:
                server_ver = "reachable"
        checks.append(
            {
                "check": "api_discovery",
                "status": "pass" if api_ok else "fail",
                "detail": f"serverVersion={server_ver}"
                if api_ok
                else redact_text((ver_proc.stderr or "").strip())[:160],
                "remediation": "" if api_ok else "Check OIDC login / token validity and API firewall allowlist.",
            }
        )

        # Day-2 RBAC probes
        rbac_probes = (
            ("cordon", ["patch", "nodes"]),
            ("drain", ["create", "pods/eviction"]),
            ("helm_secrets", ["create", "secrets", "-n", "default"]),
            ("crds", ["create", "customresourcedefinitions.apiextensions.k8s.io"]),
        )
        allowed: list[str] = []
        denied: list[str] = []
        for label, probe_args in rbac_probes:
            p = run_cmd(
                [kubectl_bin, "--kubeconfig", kc_arg, "auth", "can-i", *probe_args],
                capture_output=True,
                text=True,
                check=False,
            )
            if p.returncode == 0 and (p.stdout or "").strip().lower() == "yes":
                allowed.append(label)
            else:
                denied.append(label)
        checks.append(
            {
                "check": "rbac_day2_permissions",
                "status": "pass" if not denied else "warn",
                "detail": f"allowed={allowed} denied={denied}",
                "remediation": (
                    ""
                    if not denied
                    else (
                        "Some Day-2 verbs were denied. If authenticating via Google Workspace OIDC, ensure "
                        f"`--impersonate-user infra-admin` is configured (`forward clusters connect {cluster_id} "
                        "--impersonate-user infra-admin`)."
                    )
                ),
            }
        )

        # Effective identity & impersonation
        who_proc = run_cmd(
            [kubectl_bin, "--kubeconfig", kc_arg, "auth", "whoami", "-o", "json"],
            capture_output=True,
            text=True,
            check=False,
        )
        effective_user = ""
        if who_proc.returncode == 0:
            try:
                wdoc = json.loads(who_proc.stdout)
                effective_user = str(((wdoc.get("status") or {}).get("userInfo") or {}).get("username") or "")
            except json.JSONDecodeError:
                effective_user = ""
        checks.append(
            {
                "check": "admission_policy_posture",
                "status": "pass" if who_proc.returncode == 0 else "warn",
                "detail": (
                    f"effective_user={effective_user or 'unknown'} "
                    f"configured_impersonation={kc_info.get('impersonate_user') or 'none'}"
                ),
                "remediation": (
                    ""
                    if who_proc.returncode == 0
                    else "Unable to query `kubectl auth whoami`; verify Kubernetes API connectivity and token."
                ),
            }
        )

    return checks


def _default_tls_probe(
    host: str,
    port: int,
    *,
    ca_pem: str | None = None,
    server_name: str | None = None,
) -> tuple[bool, str]:
    try:
        ctx = ssl.create_default_context(cadata=ca_pem) if ca_pem else ssl.create_default_context()
        sni = server_name or host
        with socket.create_connection((host, port), timeout=3.0) as sock:
            with ctx.wrap_socket(sock, server_hostname=sni) as tls_sock:
                cert = tls_sock.getpeercert()
                subject = cert.get("subject") if isinstance(cert, dict) else None
                return True, f"TLS verified (sni={sni}, cert_present={bool(subject)})"
    except Exception as exc:
        return False, f"TLS verification failed ({exc.__class__.__name__}: {exc})"


# ---------------------------------------------------------------------------
# 6. Plain-English Admission Policy Explainer (`forward clusters explain`)
# ---------------------------------------------------------------------------


_POLICY_EXPLANATIONS: tuple[tuple[str, dict[str, Any]], ...] = (
    (
        r"forward-private-node-clusterrole-guard|validatingadmissionpolic|proxygrouppolicies",
        {
            "policy": "forward-private-node-clusterrole-guard",
            "summary": (
                "Chart or manifest requests cluster-wide admission policy or excluded platform CRD write permissions."
            ),
            "whyBlocked": (
                "Plane 2B reserves ValidatingAdmissionPolicy/MutatingAdmissionPolicy writes, impersonation, and "
                "excluded platform CRDs (such as tailscale.com/proxygrouppolicies writes) so Forward's recovery "
                "and security boundary cannot be disabled by a Helm chart."
            ),
            "safeProfileHint": "tailscale-operator",
            "remediationCommands": [
                "forward clusters helm check <rendered-manifests.yaml>",
                (
                    "forward clusters helm install tailscale-operator tailscale/tailscale-operator "
                    "--version 1.106.5 -n tailscale --set apiServerProxyConfig.mode=false "
                    "--set apiServerProxyConfig.allowImpersonation=false --adapt tailscale-operator --wait"
                ),
            ],
        },
    ),
    (
        r"serviceaccounts/token",
        {
            "policy": "forward-private-node-rbac-guard",
            "summary": "Role requests `serviceaccounts/token` creation permissions.",
            "whyBlocked": (
                "Arbitrary TokenRequest grants can mint long-lived or cross-scope ServiceAccount tokens. "
                "Standard OAuth and Service/Ingress proxies do not need this permission."
            ),
            "safeProfileHint": "tailscale-operator",
            "remediationCommands": [
                "forward clusters helm install <release> <chart> -n <namespace> --adapt tailscale-operator"
            ],
        },
    ),
    (
        r"forward-private-node-clusterrolebinding-guard",
        {
            "policy": "forward-private-node-clusterrolebinding-guard",
            "summary": "ClusterRoleBinding references a protected system subject or privileged platform ClusterRole.",
            "whyBlocked": (
                "Plane 2B prevents tenant bindings from targeting `cluster-admin`, Forward platform roles, "
                "or protected `kube-system` service accounts."
            ),
            "safeProfileHint": "kuberay-single-namespace",
            "remediationCommands": [
                "forward clusters helm check <rendered-manifests.yaml>",
                (
                    "Bind tenant workloads to a non-system namespace ServiceAccount or request a "
                    "platform-managed add-on (`forward clusters addons list`)."
                ),
            ],
        },
    ),
    (
        r"forward-private-node-system-namespace-guard",
        {
            "policy": "forward-private-node-system-namespace-guard",
            "summary": (
                "Mutation targets a protected system namespace "
                "(`kube-system`, `kube-public`, `kube-node-lease`, `forward-system`)."
            ),
            "whyBlocked": (
                "System namespaces host CoreDNS, Konnectivity, CSI, and Forward control components. "
                "Customer workloads and Helm releases belong in dedicated tenant namespaces."
            ),
            "safeProfileHint": None,
            "remediationCommands": [
                "Install the Helm release into a tenant namespace (`-n <your-namespace> --create-namespace`).",
                (
                    "For pre-approved custom schedulers (e.g. `vil-scheduler`), update only the allowlisted "
                    "Deployment and `vil-scheduler-*` ConfigMaps."
                ),
            ],
        },
    ),
    (
        r"forward-private-node-mutation-guard|node-restriction\.kubernetes\.io/unattested",
        {
            "policy": "forward-private-node-mutation-guard",
            "summary": "Private Node registration or mutation was blocked by node attestation guard.",
            "whyBlocked": (
                "Joining Private Nodes must register with taint "
                "`node-restriction.kubernetes.io/unattested=true:NoSchedule` so `forward-node-attestor` "
                "can verify GCE identity and run `forward.ai/health-gate` before scheduling."
            ),
            "safeProfileHint": None,
            "remediationCommands": [
                (
                    "Ensure kubelet `--register-with-taints` includes "
                    "`node-restriction.kubernetes.io/unattested=true:NoSchedule`."
                ),
                (
                    "Run `forward clusters doctor <cluster-id>` and share the redacted reference ID with "
                    "Forward Support if a rebooted node stays unattested."
                ),
            ],
        },
    ),
    (
        r"forward-private-node-addon-crd-guard",
        {
            "policy": "forward-private-node-addon-crd-guard",
            "summary": "Attempted to delete or mutate a platform-managed CRD prerequisite.",
            "whyBlocked": (
                "Platform-managed CRDs (e.g. `rayclusters.ray.io`, `jobsets.jobset.x-k8s.io`) are owned by Forward's "
                "managed add-on writer so uninstalling a tenant Helm chart cannot wipe active CRs."
            ),
            "safeProfileHint": "strip-crds",
            "remediationCommands": [
                "Pass `--skip-crds` to Helm or use `--adapt strip-crds` with `forward clusters helm install`."
            ],
        },
    ),
    (
        r"forward-tenant-operator|cannot patch resource \"nodes\"|cannot create resource \"eviction\"",
        {
            "policy": "tenant-rbac-impersonation",
            "summary": "Caller lacks `infra-admin` Day-2 node permissions (`cordon`/`drain`).",
            "whyBlocked": (
                "Base Google Workspace OIDC identities map to least-privilege access unless `impersonate: infra-admin` "
                "is configured in the kubeconfig."
            ),
            "safeProfileHint": None,
            "remediationCommands": [
                "forward clusters connect <cluster-id> --impersonate-user infra-admin --merge-kubeconfig",
                "Or pass `--as=infra-admin` to `kubectl` and `--kube-as-user=infra-admin` to `helm`.",
            ],
        },
    ),
    (
        r"unauthorized|token has expired|must be logged in to the server",
        {
            "policy": "kubernetes-auth-expired",
            "summary": "Kubernetes API rejected the bearer or OIDC token (401 Unauthorized / expired).",
            "whyBlocked": "Short-lived ServiceAccount or OIDC tokens expire and must be refreshed before API calls.",
            "safeProfileHint": None,
            "remediationCommands": [
                "forward clusters auth-oidc <cluster-id>",
                "forward clusters doctor <cluster-id> --live",
            ],
        },
    ),
)


def explain_policy_error(error_text: str) -> dict[str, Any]:
    """Translate raw Kubernetes / Helm admission or RBAC errors into actionable plain-English guidance."""
    cleaned = redact_text(error_text.strip())
    ref = "exp-" + hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:10]
    for pattern, entry in _POLICY_EXPLANATIONS:
        if re.search(pattern, cleaned, re.IGNORECASE):
            return redact_mapping(
                {
                    "matched": True,
                    "referenceId": ref,
                    **entry,
                }
            )
    return redact_mapping(
        {
            "matched": False,
            "referenceId": ref,
            "policy": "unknown",
            "summary": (
                "Unrecognized Kubernetes/Helm error; run `forward clusters doctor <id> --live` "
                "and `forward clusters helm check`."
            ),
            "whyBlocked": cleaned[:300],
            "safeProfileHint": None,
            "remediationCommands": [
                "forward clusters doctor <cluster-id> --live",
                "forward clusters helm check <rendered-manifests.yaml>",
            ],
        }
    )


# ---------------------------------------------------------------------------
# 7. GPU Hardware Fault Incident Ledger & Remediation Policy Guards (DAC-23/25)
# ---------------------------------------------------------------------------

_MAX_CLUSTER_PATH_SEGMENT_LEN = 256

# SHA-256 digests of permanently excluded sovereign identifiers and opt-in-gated
# clusters (stored hashed so no customer identifiers appear in public OSS source).
_EXCLUDED_SOVEREIGN_TOKEN_SHA256: dict[int, frozenset[str]] = {
    8: frozenset({"a45af2f9b6e937287adad3954ff5f05ea6b064627b669a2ace5b2059cbe7ed04"}),
    12: frozenset({"03ff8f7b5949e1ac76343683c501e410d125caf886664aef81d5c2a2a96026d5"}),
}
_OPT_IN_REQUIRED_CLUSTER_SHA256: dict[int, frozenset[str]] = {
    13: frozenset({"19c114de7d291d14f86dbf783289e87463ebf1fe212c4cde206f18e3380c1a63"}),
}


def _has_control_chars(value: str) -> bool:
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in value)


def _matches_hashed_identifier(value: str, digests_by_len: Mapping[int, frozenset[str]]) -> bool:
    """Return True if any normalized substring of ``value`` matches a hashed identifier digest."""
    normalized = value.strip().lower().replace("_", "-")
    decoded = urllib.parse.unquote(normalized).replace("_", "-")
    candidates = (normalized,) if decoded == normalized else (normalized, decoded)
    for candidate in candidates:
        n = len(candidate)
        for width, digests in digests_by_len.items():
            if n < width:
                continue
            for start in range(n - width + 1):
                if hashlib.sha256(candidate[start : start + width].encode("utf-8")).hexdigest() in digests:
                    return True
    return False


def validate_hardware_fault_cluster_id(cluster_id: str) -> str:
    """Validate ``cluster_id`` fail-closed and return its URL-quoted path segment."""
    if not isinstance(cluster_id, str) or not cluster_id.strip():
        raise ValueError("INVALID_CLUSTER_ID: cluster_id must be a non-empty string.")
    if _has_control_chars(cluster_id):
        raise ValueError("INVALID_CLUSTER_ID: cluster_id must not contain control characters.")
    cleaned = cluster_id.strip()
    if len(cleaned) > _MAX_CLUSTER_PATH_SEGMENT_LEN:
        raise ValueError(
            f"INVALID_CLUSTER_ID: cluster_id exceeds maximum length of {_MAX_CLUSTER_PATH_SEGMENT_LEN} characters."
        )
    if cleaned in {".", ".."}:
        raise ValueError("INVALID_CLUSTER_ID: cluster_id cannot be '.' or '..'.")
    if _matches_hashed_identifier(cleaned, _EXCLUDED_SOVEREIGN_TOKEN_SHA256):
        raise ValueError(
            "SOVEREIGN_ACCOUNT_EXCLUDED: automated hardware-fault ledger and remediation policy operations "
            "are permanently excluded for sovereign customer accounts and clusters."
        )
    return urllib.parse.quote(cleaned, safe="")


def validate_hardware_fault_incident_id(incident_id: str) -> str:
    """Validate ``incident_id`` fail-closed and return its URL-quoted path segment."""
    if not isinstance(incident_id, str) or not incident_id.strip():
        raise ValueError("INVALID_INCIDENT_ID: incident_id must be a non-empty string.")
    if _has_control_chars(incident_id):
        raise ValueError("INVALID_INCIDENT_ID: incident_id must not contain control characters.")
    cleaned = incident_id.strip()
    if len(cleaned) > _MAX_CLUSTER_PATH_SEGMENT_LEN:
        raise ValueError(
            f"INVALID_INCIDENT_ID: incident_id exceeds maximum length of {_MAX_CLUSTER_PATH_SEGMENT_LEN} characters."
        )
    if cleaned in {".", ".."}:
        raise ValueError("INVALID_INCIDENT_ID: incident_id cannot be '.' or '..'.")
    return urllib.parse.quote(cleaned, safe="")


def build_list_hardware_faults_params(
    *,
    status: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    """Validate query parameters for `GET /v1/clusters/{cluster_id}/hardware-faults`."""
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
        raise ValueError("INVALID_LIMIT: limit must be an integer >= 1.")
    params: dict[str, Any] = {"limit": int(limit)}
    if status is not None:
        if not isinstance(status, str) or not status.strip():
            raise ValueError("INVALID_HARDWARE_FAULT_STATUS: status must be a non-empty string when provided.")
        if _has_control_chars(status):
            raise ValueError("INVALID_HARDWARE_FAULT_STATUS: status must not contain control characters.")
        params["status"] = status.strip()
    return params


def build_approve_drain_payload(*, boot_id: str, reason: str = "") -> dict[str, Any]:
    """Validate Level-2 drain approval parameters and build the camelCase API request body."""
    if not isinstance(boot_id, str) or not boot_id.strip():
        raise ValueError("INVALID_BOOT_ID: boot_id must be a non-empty string.")
    if _has_control_chars(boot_id):
        raise ValueError("INVALID_BOOT_ID: boot_id must not contain control characters.")
    if not isinstance(reason, str):
        raise ValueError("INVALID_REASON: reason must be a string.")
    if _has_control_chars(reason):
        raise ValueError("INVALID_REASON: reason must not contain control characters.")
    return {
        "bootId": boot_id.strip(),
        "reason": reason.strip(),
    }


def build_remediation_policy_payload(
    cluster_id: str,
    *,
    mode: RemediationPolicyMode,
    fleet_circuit_breaker_pct: float = 20.0,
    repeat_fault_window_hours: int = 72,
    repeat_fault_max_count: int = 2,
    idle_grace_seconds: int = 60,
    customer_opt_in_receipt_id: str | None = None,
) -> tuple[str, dict[str, Any]]:
    """Validate cluster remediation policy inputs fail-closed and return ``(encoded_cluster_id, body)``."""
    encoded_cluster_id = validate_hardware_fault_cluster_id(cluster_id)
    if not isinstance(mode, str) or mode not in VALID_REMEDIATION_MODES:
        raise ValueError(
            f"INVALID_REMEDIATION_MODE: unsupported mode {mode!r}; "
            f"expected one of: {', '.join(VALID_REMEDIATION_MODES)}."
        )
    if (
        isinstance(fleet_circuit_breaker_pct, bool)
        or not isinstance(fleet_circuit_breaker_pct, (int, float))
        or not math.isfinite(float(fleet_circuit_breaker_pct))
        or float(fleet_circuit_breaker_pct) <= 0.0
        or float(fleet_circuit_breaker_pct) > 100.0
    ):
        raise ValueError(
            "INVALID_FLEET_CIRCUIT_BREAKER_PCT: fleet_circuit_breaker_pct must be a finite number in (0, 100]."
        )
    if (
        isinstance(repeat_fault_window_hours, bool)
        or not isinstance(repeat_fault_window_hours, int)
        or repeat_fault_window_hours < 1
    ):
        raise ValueError("INVALID_REPEAT_FAULT_WINDOW_HOURS: repeat_fault_window_hours must be an integer >= 1.")
    if (
        isinstance(repeat_fault_max_count, bool)
        or not isinstance(repeat_fault_max_count, int)
        or repeat_fault_max_count < 1
    ):
        raise ValueError("INVALID_REPEAT_FAULT_MAX_COUNT: repeat_fault_max_count must be an integer >= 1.")
    if isinstance(idle_grace_seconds, bool) or not isinstance(idle_grace_seconds, int) or idle_grace_seconds < 0:
        raise ValueError("INVALID_IDLE_GRACE_SECONDS: idle_grace_seconds must be an integer >= 0.")

    cleaned_receipt_id: str | None = None
    if customer_opt_in_receipt_id is not None:
        if not isinstance(customer_opt_in_receipt_id, str):
            raise ValueError("INVALID_OPT_IN_RECEIPT_ID: customer_opt_in_receipt_id must be a string or None.")
        if _has_control_chars(customer_opt_in_receipt_id):
            raise ValueError(
                "INVALID_OPT_IN_RECEIPT_ID: customer_opt_in_receipt_id must not contain control characters."
            )
        stripped_receipt = customer_opt_in_receipt_id.strip()
        if stripped_receipt:
            cleaned_receipt_id = stripped_receipt

    if mode != "notify_only" and _matches_hashed_identifier(cluster_id, _OPT_IN_REQUIRED_CLUSTER_SHA256):
        if cleaned_receipt_id is None:
            raise ValueError(
                "CUSTOMER_OPT_IN_RECEIPT_REQUIRED: cluster requires a non-empty customer_opt_in_receipt_id "
                "(--opt-in-receipt) before transitioning remediation policy out of 'notify_only'."
            )

    payload: dict[str, Any] = {
        "mode": mode,
        "fleetCircuitBreakerPct": float(fleet_circuit_breaker_pct),
        "repeatFaultWindowHours": int(repeat_fault_window_hours),
        "repeatFaultMaxCount": int(repeat_fault_max_count),
        "idleGraceSeconds": int(idle_grace_seconds),
        "customerOptInReceiptId": cleaned_receipt_id,
    }
    return encoded_cluster_id, payload


# --- Dedicated AI Cluster Day-2 Maintenance & Implementation Validators (FCLI-25 / ENG-9760) ---

VALID_S3_MOUNT_PROVIDERS: tuple[str, ...] = (
    "aws_s3",
    "cloudflare_r2",
    "gcs_s3_hmac",
    "minio_s3",
    "wasabi_s3",
)
VALID_S3_MOUNT_AUTH_MODES: tuple[str, ...] = (
    "aws_iam_role_sts",
    "kms_secret_ref",
)
VALID_PRIVATE_LINK_TYPES: tuple[str, ...] = (
    "aws_privatelink",
    "gcp_psc",
    "aws_gcp_cross_cloud_vpn",
)
VALID_GPU_CONVERGENCE_MODES: tuple[str, ...] = (
    "checkpoint_gated_maintenance_window",
    "hitless_inference_blue_green",
)


def validate_cluster_id(cluster_id: str) -> str:
    """Validate ``cluster_id`` fail-closed (including sovereign exclusion) and return URL-quoted segment."""
    if not isinstance(cluster_id, str) or not cluster_id.strip():
        raise ValueError("INVALID_CLUSTER_ID: cluster_id must be a non-empty string.")
    if _has_control_chars(cluster_id):
        raise ValueError("INVALID_CLUSTER_ID: cluster_id must not contain control characters.")
    cleaned = cluster_id.strip()
    if len(cleaned) > _MAX_CLUSTER_PATH_SEGMENT_LEN:
        raise ValueError(
            f"INVALID_CLUSTER_ID: cluster_id exceeds maximum length of {_MAX_CLUSTER_PATH_SEGMENT_LEN} characters."
        )
    if cleaned in {".", ".."} or "/" in cleaned or "\\" in cleaned:
        raise ValueError("INVALID_CLUSTER_ID: cluster_id must be a single safe path segment.")
    if _matches_hashed_identifier(cleaned, _EXCLUDED_SOVEREIGN_TOKEN_SHA256):
        raise ValueError(
            "SOVEREIGN_ACCOUNT_EXCLUDED: automated Dedicated AI Cluster Day-2 mutations are permanently "
            "excluded for sovereign customer accounts and clusters."
        )
    return urllib.parse.quote(cleaned, safe="")


def validate_cluster_resource_id(resource_id: str, *, field_name: str = "resource_id") -> str:
    """Validate a cluster child resource ID (mount_id, link_id, etc.) fail-closed and return URL-quoted segment."""
    code = f"INVALID_{field_name.upper()}"
    if not isinstance(resource_id, str) or not resource_id.strip():
        raise ValueError(f"{code}: {field_name} must be a non-empty string.")
    if _has_control_chars(resource_id):
        raise ValueError(f"{code}: {field_name} must not contain control characters.")
    cleaned = resource_id.strip()
    if len(cleaned) > _MAX_CLUSTER_PATH_SEGMENT_LEN:
        raise ValueError(f"{code}: {field_name} exceeds maximum length of {_MAX_CLUSTER_PATH_SEGMENT_LEN} characters.")
    if cleaned in {".", ".."} or "/" in cleaned or "\\" in cleaned:
        raise ValueError(f"{code}: {field_name} must be a single safe path segment.")
    return urllib.parse.quote(cleaned, safe="")


_ALLOWED_SSH_KEY_TYPES: frozenset[str] = frozenset(
    {
        "ssh-ed25519",
        "ssh-rsa",
        "ecdsa-sha2-nistp256",
        "ecdsa-sha2-nistp384",
        "ecdsa-sha2-nistp521",
        "sk-ssh-ed25519@openssh.com",
        "sk-ecdsa-sha2-nistp256@openssh.com",
    }
)


def _clean_ssh_public_key(key: str) -> str:
    if not isinstance(key, str) or not key.strip():
        raise ValueError("INVALID_SSH_PUBLIC_KEY: public key must be a non-empty string.")
    if "-----BEGIN" in key.upper() or "PRIVATE KEY" in key.upper():
        raise ValueError(
            "SSH_PRIVATE_KEY_REJECTED: detected PEM/private-key material; provide only OpenSSH public keys (.pub)."
        )
    cleaned = key.strip()
    if _has_control_chars(cleaned) or "\n" in cleaned or "\r" in cleaned:
        raise ValueError("INVALID_SSH_PUBLIC_KEY: public key must be a single line without control characters.")
    if len(cleaned) > 8192:
        raise ValueError("INVALID_SSH_PUBLIC_KEY: public key exceeds maximum length of 8192 characters.")
    parts = cleaned.split()
    if len(parts) < 2 or parts[0] not in _ALLOWED_SSH_KEY_TYPES:
        raise ValueError(
            f"INVALID_SSH_PUBLIC_KEY: expected an OpenSSH public key starting with one of: "
            f"{', '.join(sorted(_ALLOWED_SSH_KEY_TYPES))}."
        )
    try:
        decoded = base64.b64decode(parts[1].encode("ascii"), validate=True)
    except (binascii.Error, UnicodeEncodeError, ValueError) as exc:
        raise ValueError("INVALID_SSH_PUBLIC_KEY: public key payload is not valid base64.") from exc
    if len(decoded) < 16:
        raise ValueError("INVALID_SSH_PUBLIC_KEY: decoded OpenSSH public key blob is too short.")
    return cleaned


def build_ssh_keys_payload(public_keys: Sequence[str]) -> dict[str, Any]:
    """Validate and build the request body for ``PUT /v1/clusters/{cluster_id}/ssh/keys``."""
    if isinstance(public_keys, (str, bytes)):
        raise ValueError("INVALID_SSH_PUBLIC_KEYS: public_keys must be a sequence of SSH public key strings.")
    cleaned = [_clean_ssh_public_key(k) for k in public_keys]
    if len(cleaned) > 50:
        raise ValueError("INVALID_SSH_PUBLIC_KEYS: at most 50 SSH public keys may be configured per cluster.")
    return {"publicKeys": cleaned}


def build_add_ssh_key_payload(public_key: str) -> dict[str, Any]:
    """Validate and build the request body for ``POST /v1/clusters/{cluster_id}/ssh/keys``."""
    return {"publicKey": _clean_ssh_public_key(public_key)}


def build_node_access_payload(
    *,
    node_remote_access_enabled: bool,
    node_admin_enabled: bool = False,
    node_admin_risk_acknowledged: bool = False,
    authorized_cidrs: Sequence[str] | None = None,
    reimage_workflow_requested: bool = False,
) -> dict[str, Any]:
    """Validate and build the request body for ``PUT /v1/clusters/{cluster_id}/node-access``."""
    for name, val in (
        ("node_remote_access_enabled", node_remote_access_enabled),
        ("node_admin_enabled", node_admin_enabled),
        ("node_admin_risk_acknowledged", node_admin_risk_acknowledged),
        ("reimage_workflow_requested", reimage_workflow_requested),
    ):
        if not isinstance(val, bool):
            raise ValueError(f"INVALID_NODE_ACCESS: {name} must be a boolean.")
    if node_admin_enabled and not node_remote_access_enabled:
        raise ValueError(
            "NODE_ADMIN_REQUIRES_REMOTE_ACCESS: node_remote_access_enabled must be True "
            "when enabling Level-2 Node Admin."
        )
    if node_admin_enabled and not node_admin_risk_acknowledged:
        raise ValueError(
            "NODE_ADMIN_RISK_ACK_REQUIRED: enabling Level-2 Node Admin (root/sudo) requires "
            "node_admin_risk_acknowledged=True (--acknowledge-risk)."
        )
    cleaned_cidrs: list[str] | None = None
    if authorized_cidrs is not None:
        if isinstance(authorized_cidrs, (str, bytes)):
            raise ValueError("INVALID_NODE_ACCESS: authorized_cidrs must be a sequence of CIDR strings.")
        cleaned_cidrs = []
        for cidr in authorized_cidrs:
            if not isinstance(cidr, str) or not cidr.strip() or _has_control_chars(cidr):
                raise ValueError(f"INVALID_NODE_ACCESS_CIDR: invalid CIDR entry {cidr!r}.")
            try:
                network = ipaddress.ip_network(cidr.strip(), strict=False)
            except ValueError as exc:
                raise ValueError(f"INVALID_NODE_ACCESS_CIDR: malformed CIDR {cidr!r}: {exc}") from exc
            cleaned_cidrs.append(str(network))
    return {
        "nodeRemoteAccessEnabled": node_remote_access_enabled,
        "nodeAdminEnabled": node_admin_enabled,
        "nodeAdminRiskAcknowledged": node_admin_risk_acknowledged,
        "nodeRemoteAccessAuthorizedCidrs": cleaned_cidrs,
        "reimageWorkflowRequested": reimage_workflow_requested,
    }


def build_node_access_reimage_payload(
    *,
    workflow_id: str,
    hardware_erase_evidence: Mapping[str, Any],
    provider_reimage_evidence: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate and build the request body for ``POST /v1/clusters/{cluster_id}/node-access/reimage-complete``."""
    if not isinstance(workflow_id, str) or not workflow_id.strip() or _has_control_chars(workflow_id):
        raise ValueError("INVALID_WORKFLOW_ID: workflow_id must be a non-empty string without control characters.")
    cleaned_wf = workflow_id.strip()
    if len(cleaned_wf) > 128:
        raise ValueError("INVALID_WORKFLOW_ID: workflow_id exceeds maximum length of 128 characters.")
    if not isinstance(hardware_erase_evidence, Mapping) or not hardware_erase_evidence:
        raise ValueError("INVALID_HARDWARE_ERASE_EVIDENCE: hardware_erase_evidence must be a non-empty object.")
    payload: dict[str, Any] = {
        "workflowId": cleaned_wf,
        "hardwareEraseEvidence": dict(hardware_erase_evidence),
    }
    if provider_reimage_evidence is not None:
        if not isinstance(provider_reimage_evidence, Mapping):
            raise ValueError("INVALID_PROVIDER_REIMAGE_EVIDENCE: provider_reimage_evidence must be a JSON object.")
        payload["providerReimageEvidence"] = dict(provider_reimage_evidence)
    return payload


def build_s3_mount_payload(
    *,
    mount_name: str,
    bucket_name: str,
    provider_type: str = "aws_s3",
    region: str = "us-east-1",
    endpoint_url: str | None = None,
    prefix: str = "",
    read_only: bool = True,
    auth_mode: str = "aws_iam_role_sts",
    iam_role_arn: str | None = None,
    kms_secret_ref: str | None = None,
) -> dict[str, Any]:
    """Validate and build the request body for ``POST /v1/clusters/{cluster_id}/storage/s3-mounts``."""
    if not isinstance(mount_name, str) or len(mount_name.strip()) < 2 or len(mount_name.strip()) > 64:
        raise ValueError("INVALID_MOUNT_NAME: mount_name must be 2..64 characters.")
    if _has_control_chars(mount_name):
        raise ValueError("INVALID_MOUNT_NAME: mount_name must not contain control characters.")
    if not isinstance(bucket_name, str) or len(bucket_name.strip()) < 3 or len(bucket_name.strip()) > 128:
        raise ValueError("INVALID_BUCKET_NAME: bucket_name must be 3..128 characters.")
    if _has_control_chars(bucket_name):
        raise ValueError("INVALID_BUCKET_NAME: bucket_name must not contain control characters.")
    if provider_type not in VALID_S3_MOUNT_PROVIDERS:
        raise ValueError(
            f"INVALID_PROVIDER_TYPE: unsupported provider_type {provider_type!r}; "
            f"expected one of: {', '.join(VALID_S3_MOUNT_PROVIDERS)}."
        )
    if auth_mode not in VALID_S3_MOUNT_AUTH_MODES:
        raise ValueError(
            f"INVALID_AUTH_MODE: unsupported auth_mode {auth_mode!r}; "
            f"expected one of: {', '.join(VALID_S3_MOUNT_AUTH_MODES)}."
        )
    if not isinstance(region, str) or not region.strip() or _has_control_chars(region):
        raise ValueError("INVALID_REGION: region must be a non-empty string.")
    if not isinstance(prefix, str) or _has_control_chars(prefix):
        raise ValueError("INVALID_PREFIX: prefix must be a string without control characters.")
    if not isinstance(read_only, bool):
        raise ValueError("INVALID_READ_ONLY: read_only must be a boolean.")
    cleaned_iam_role = iam_role_arn.strip() if isinstance(iam_role_arn, str) and iam_role_arn.strip() else None
    cleaned_kms_ref = kms_secret_ref.strip() if isinstance(kms_secret_ref, str) and kms_secret_ref.strip() else None
    if auth_mode == "aws_iam_role_sts" and cleaned_kms_ref is not None:
        raise ValueError("S3_MOUNT_AUTH_MISMATCH: kms_secret_ref cannot be used with auth_mode='aws_iam_role_sts'.")
    if auth_mode == "kms_secret_ref":
        if cleaned_iam_role is not None:
            raise ValueError("S3_MOUNT_AUTH_MISMATCH: iam_role_arn cannot be used with auth_mode='kms_secret_ref'.")
        if cleaned_kms_ref is None:
            raise ValueError("S3_MOUNT_KMS_SECRET_REQUIRED: auth_mode='kms_secret_ref' requires --kms-secret-ref.")
    payload: dict[str, Any] = {
        "mountName": mount_name.strip(),
        "providerType": provider_type,
        "bucketName": bucket_name.strip(),
        "region": region.strip(),
        "endpointUrl": endpoint_url.strip() if isinstance(endpoint_url, str) and endpoint_url.strip() else None,
        "prefix": prefix,
        "readOnly": read_only,
        "authMode": auth_mode,
        "iamRoleArn": cleaned_iam_role,
        "kmsSecretRef": cleaned_kms_ref,
    }
    return payload


def build_private_link_payload(
    *,
    connectivity_type: str = "aws_privatelink",
    customer_cloud_account_id: str,
    customer_vpc_or_network: str,
    customer_region: str = "us-east-1",
    allowed_principals: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Validate and build the request body for ``POST /v1/clusters/{cluster_id}/private-links``."""
    if connectivity_type not in VALID_PRIVATE_LINK_TYPES:
        raise ValueError(
            f"INVALID_CONNECTIVITY_TYPE: unsupported connectivity_type {connectivity_type!r}; "
            f"expected one of: {', '.join(VALID_PRIVATE_LINK_TYPES)}."
        )
    if (
        not isinstance(customer_cloud_account_id, str)
        or len(customer_cloud_account_id.strip()) < 3
        or len(customer_cloud_account_id.strip()) > 128
        or _has_control_chars(customer_cloud_account_id)
    ):
        raise ValueError("INVALID_CLOUD_ACCOUNT_ID: customer_cloud_account_id must be 3..128 characters.")
    if _matches_hashed_identifier(customer_cloud_account_id.strip(), _EXCLUDED_SOVEREIGN_TOKEN_SHA256):
        raise ValueError(
            "SOVEREIGN_ACCOUNT_EXCLUDED: PrivateLink/PSC provisioning cannot target an excluded sovereign account."
        )
    if (
        not isinstance(customer_vpc_or_network, str)
        or len(customer_vpc_or_network.strip()) < 3
        or len(customer_vpc_or_network.strip()) > 256
        or _has_control_chars(customer_vpc_or_network)
    ):
        raise ValueError("INVALID_VPC_OR_NETWORK: customer_vpc_or_network must be 3..256 characters.")
    if (
        not isinstance(customer_region, str)
        or len(customer_region.strip()) < 2
        or len(customer_region.strip()) > 64
        or _has_control_chars(customer_region)
    ):
        raise ValueError("INVALID_CUSTOMER_REGION: customer_region must be 2..64 characters.")
    principals: list[str] = []
    if allowed_principals is not None:
        if isinstance(allowed_principals, (str, bytes)):
            raise ValueError("INVALID_ALLOWED_PRINCIPALS: allowed_principals must be a sequence of strings.")
        for item in allowed_principals:
            if not isinstance(item, str) or not item.strip() or _has_control_chars(item):
                raise ValueError(f"INVALID_ALLOWED_PRINCIPALS: invalid principal {item!r}.")
            principals.append(item.strip())
    return {
        "connectivityType": connectivity_type,
        "customerCloudAccountId": customer_cloud_account_id.strip(),
        "customerRegion": customer_region.strip(),
        "customerVpcOrNetwork": customer_vpc_or_network.strip(),
        "allowedPrincipals": principals,
    }


def build_lustre_resize_payload(
    *,
    new_capacity_gib: int,
    requested_tier_mbps_per_tib: int | None = None,
) -> dict[str, Any]:
    """Validate and build the request body for ``POST /v1/clusters/{cluster_id}/lustre/resize``."""
    if isinstance(new_capacity_gib, bool) or not isinstance(new_capacity_gib, int) or new_capacity_gib < 250:
        raise ValueError("INVALID_LUSTRE_CAPACITY_GIB: new_capacity_gib must be an integer >= 250.")
    if requested_tier_mbps_per_tib is not None and (
        isinstance(requested_tier_mbps_per_tib, bool)
        or not isinstance(requested_tier_mbps_per_tib, int)
        or requested_tier_mbps_per_tib <= 0
    ):
        raise ValueError("INVALID_LUSTRE_TIER_MBPS: requested_tier_mbps_per_tib must be a positive integer.")
    payload: dict[str, Any] = {"newCapacityGib": int(new_capacity_gib)}
    if requested_tier_mbps_per_tib is not None:
        payload["requestedTierMbpsPerTib"] = int(requested_tier_mbps_per_tib)
    return payload


def build_converge_gpu_nodes_payload(
    *,
    disruption_mode: str = "checkpoint_gated_maintenance_window",
    soak_duration_seconds: int = 3600,
) -> dict[str, Any]:
    """Validate and build the request body for ``POST /v1/clusters/{cluster_id}/upgrade/converge-gpu-nodes``."""
    if disruption_mode not in VALID_GPU_CONVERGENCE_MODES:
        raise ValueError(
            f"INVALID_DISRUPTION_MODE: unsupported disruption_mode {disruption_mode!r}; "
            f"expected one of: {', '.join(VALID_GPU_CONVERGENCE_MODES)}."
        )
    if (
        isinstance(soak_duration_seconds, bool)
        or not isinstance(soak_duration_seconds, int)
        or soak_duration_seconds < 60
        or soak_duration_seconds > 86400
    ):
        raise ValueError("INVALID_SOAK_DURATION_SECONDS: soak_duration_seconds must be an integer in [60, 86400].")
    return {
        "disruptionMode": disruption_mode,
        "soakDurationSeconds": int(soak_duration_seconds),
    }


def build_self_heal_payload(
    *,
    faulted_unit_id: str | None = None,
    fault_trigger: str = "DCGM_FI_DEV_XID_ERRORS=79",
) -> dict[str, Any]:
    """Validate and build the request body for ``POST /v1/clusters/{cluster_id}/self-heal``."""
    if not isinstance(fault_trigger, str) or not fault_trigger.strip() or _has_control_chars(fault_trigger):
        raise ValueError("INVALID_FAULT_TRIGGER: fault_trigger must be a non-empty string without control characters.")
    cleaned_unit: str | None = None
    if faulted_unit_id is not None:
        if not isinstance(faulted_unit_id, str) or _has_control_chars(faulted_unit_id):
            raise ValueError("INVALID_FAULTED_UNIT_ID: faulted_unit_id must be a string without control characters.")
        if faulted_unit_id.strip():
            cleaned_unit = faulted_unit_id.strip()
    return {
        "faultedUnitId": cleaned_unit,
        "faultTrigger": fault_trigger.strip(),
    }


def build_remittance_advice_payload(
    *,
    bank_wire_reference: str,
    invoice_id: str | None = None,
    remitter_bank_name: str | None = None,
    remitted_amount_usd: float | None = None,
    submitted_by: str | None = None,
) -> dict[str, Any]:
    """Validate and build the request body for ``POST /v1/clusters/{cluster_id}/prepayment/remittance-advice``."""
    if (
        not isinstance(bank_wire_reference, str)
        or len(bank_wire_reference.strip()) < 3
        or len(bank_wire_reference.strip()) > 128
        or _has_control_chars(bank_wire_reference)
    ):
        raise ValueError("INVALID_BANK_WIRE_REFERENCE: bank_wire_reference must be 3..128 characters.")
    if remitted_amount_usd is not None and (
        isinstance(remitted_amount_usd, bool)
        or not isinstance(remitted_amount_usd, (int, float))
        or not math.isfinite(float(remitted_amount_usd))
        or float(remitted_amount_usd) <= 0.0
    ):
        raise ValueError("INVALID_REMITTED_AMOUNT_USD: remitted_amount_usd must be a finite number > 0.")
    payload: dict[str, Any] = {
        "bankWireReference": bank_wire_reference.strip(),
        "invoiceId": invoice_id.strip() if isinstance(invoice_id, str) and invoice_id.strip() else None,
        "remitterBankName": (
            remitter_bank_name.strip() if isinstance(remitter_bank_name, str) and remitter_bank_name.strip() else None
        ),
        "remittedAmountUsd": float(remitted_amount_usd) if remitted_amount_usd is not None else None,
        "submittedBy": submitted_by.strip() if isinstance(submitted_by, str) and submitted_by.strip() else None,
    }
    return payload


def build_swap_generation_payload(
    *,
    target_accelerator: str,
    target_xpu_count: int | None = None,
    elapsed_hours: int | None = None,
) -> dict[str, Any]:
    """Validate and build the request body for ``POST /v1/clusters/{cluster_id}/swap-generation``."""
    if (
        not isinstance(target_accelerator, str)
        or not target_accelerator.strip()
        or _has_control_chars(target_accelerator)
    ):
        raise ValueError("INVALID_TARGET_ACCELERATOR: target_accelerator must be a non-empty string.")
    if target_xpu_count is not None and (
        isinstance(target_xpu_count, bool) or not isinstance(target_xpu_count, int) or target_xpu_count < 4
    ):
        raise ValueError("INVALID_TARGET_XPU_COUNT: target_xpu_count must be an integer >= 4.")
    if elapsed_hours is not None and (
        isinstance(elapsed_hours, bool) or not isinstance(elapsed_hours, int) or elapsed_hours < 0
    ):
        raise ValueError("INVALID_ELAPSED_HOURS: elapsed_hours must be an integer >= 0.")
    payload: dict[str, Any] = {"targetAccelerator": target_accelerator.strip()}
    if target_xpu_count is not None:
        payload["targetXpuCount"] = int(target_xpu_count)
    if elapsed_hours is not None:
        payload["elapsedHours"] = int(elapsed_hours)
    return payload
