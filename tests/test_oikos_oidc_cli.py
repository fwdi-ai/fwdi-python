"""Unit tests for Oikos OAuth 2.1 / OIDC cluster login in `fwdi` CLI."""

from __future__ import annotations

import base64
import json
import threading
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml

from fwdi.cli import _run_parsed_args, build_parser
from fwdi.cluster_ops import (
    DEFAULT_OIKOS_OIDC_CLIENT_ID,
    DEFAULT_OIKOS_OIDC_ISSUER,
    load_cluster_credential,
    load_cluster_metadata,
    resolve_exec_credential,
    run_oidc_pkce_login,
    save_cluster_credential,
)


def _unsigned_jwt(exp_ts: int) -> str:
    hdr = base64.urlsafe_b64encode(json.dumps({"alg": "RS256", "kid": "forlex-key-1"}).encode()).rstrip(b"=").decode()
    pay = (
        base64.urlsafe_b64encode(
            json.dumps({"sub": "usr_01", "iss": "https://auth.test.forlex.ai", "exp": exp_ts}).encode()
        )
        .rstrip(b"=")
        .decode()
    )
    return f"{hdr}.{pay}.sig"


def test_oikos_oidc_pkce_uses_localhost_callback_and_rfc8707_resource(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Oikos PKCE uses `http://localhost:<port>/callback` (Cloud Armor-safe) and RFC 8707 `resource`."""
    captured_auth_urls: list[str] = []
    captured_token_forms: list[dict[str, str]] = []

    def _fake_browser_open(url: str) -> bool:
        captured_auth_urls.append(url)
        parsed = urllib.parse.urlparse(url)
        qs = urllib.parse.parse_qs(parsed.query)
        redirect_uri = qs["redirect_uri"][0]
        state = qs["state"][0]
        callback = f"{redirect_uri}?code=auth_code_123&state={urllib.parse.quote(state)}"
        threading.Thread(target=lambda: urllib.request.urlopen(callback, timeout=5).read(), daemon=True).start()
        return True

    monkeypatch.setattr("fwdi.cluster_ops.webbrowser.open", _fake_browser_open)
    future_exp = int((datetime.now(UTC) + timedelta(minutes=15)).timestamp())
    minted_access = _unsigned_jwt(future_exp)
    minted_id = _unsigned_jwt(future_exp + 60)

    def _handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/.well-known/openid-configuration"):
            return httpx.Response(
                200,
                json={
                    "issuer": "https://auth.test.forlex.ai",
                    "authorization_endpoint": "https://auth.test.forlex.ai/v1/auth/oauth/authorize",
                    "token_endpoint": "https://auth.test.forlex.ai/v1/auth/token",
                },
            )
        if request.url.path.endswith("/v1/auth/token"):
            parsed_form = dict(urllib.parse.parse_qsl(request.content.decode("utf-8")))
            captured_token_forms.append(parsed_form)
            return httpx.Response(
                200,
                json={
                    "access_token": minted_access,
                    "id_token": minted_id,
                    "refresh_token": "rt_oikos_01",
                    "expires_in": 900,
                    "token_type": "Bearer",
                },
            )
        return httpx.Response(404)

    with httpx.Client(transport=httpx.MockTransport(_handler)) as mock_client:
        result = run_oidc_pkce_login(
            "cls-oikos-01",
            issuer="https://auth.test.forlex.ai",
            client_id=DEFAULT_OIKOS_OIDC_CLIENT_ID,
            open_browser=True,
            timeout_seconds=10.0,
            base_dir=tmp_path,
            http_client=mock_client,
        )

    assert result["status"] == "authenticated"
    assert result["authMode"] == "oikos_oidc"
    assert result["resource"] == "urn:forlex:cluster:cls-oikos-01"
    assert len(captured_auth_urls) == 1
    auth_qs = urllib.parse.parse_qs(urllib.parse.urlparse(captured_auth_urls[0]).query)
    assert auth_qs["redirect_uri"][0].startswith("http://localhost:")
    assert "127.0.0.1" not in auth_qs["redirect_uri"][0]
    assert auth_qs["scope"][0] == "openid email profile cluster:kubectl"
    assert auth_qs["resource"][0] == "urn:forlex:cluster:cls-oikos-01"
    assert "access_type" not in auth_qs
    assert captured_token_forms[0]["resource"] == "urn:forlex:cluster:cls-oikos-01"
    assert captured_token_forms[0]["redirect_uri"].startswith("http://localhost:")

    saved = load_cluster_credential("cls-oikos-01", base_dir=tmp_path)
    assert saved["auth_mode"] == "oikos_oidc"
    assert saved["resource"] == "urn:forlex:cluster:cls-oikos-01"
    assert saved["token"] == minted_access
    assert saved["token_type"] == "access_token"


def test_oikos_oidc_exec_credential_refresh_forwards_resource(tmp_path: Path) -> None:
    """`resolve_exec_credential` forwards RFC 8707 `resource` on refresh_token rotation and prefers access_token."""
    expired_jwt = _unsigned_jwt(int((datetime.now(UTC) - timedelta(minutes=5)).timestamp()))
    fresh_access = _unsigned_jwt(int((datetime.now(UTC) + timedelta(minutes=15)).timestamp()))
    fresh_id = _unsigned_jwt(int((datetime.now(UTC) + timedelta(minutes=16)).timestamp()))
    save_cluster_credential(
        "cls-oikos-02",
        {
            "cluster_id": "cls-oikos-02",
            "auth_mode": "oikos_oidc",
            "token": expired_jwt,
            "refresh_token": "rt_old",
            "issuer": "https://auth.test.forlex.ai",
            "client_id": "fwdi-cli",
            "resource": "urn:forlex:cluster:cls-oikos-02",
            "token_endpoint": "https://auth.test.forlex.ai/v1/auth/token",
        },
        base_dir=tmp_path,
    )
    refresh_forms: list[dict[str, str]] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        refresh_forms.append(dict(urllib.parse.parse_qsl(request.content.decode("utf-8"))))
        return httpx.Response(200, json={"access_token": fresh_access, "id_token": fresh_id, "refresh_token": "rt_new"})

    with httpx.Client(transport=httpx.MockTransport(_handler)) as mock_client:
        exec_cred = resolve_exec_credential("cls-oikos-02", base_dir=tmp_path, http_client=mock_client)

    assert exec_cred["status"]["token"] == fresh_access
    assert refresh_forms[0]["grant_type"] == "refresh_token"
    assert refresh_forms[0]["resource"] == "urn:forlex:cluster:cls-oikos-02"


def test_cli_clusters_connect_oikos_oidc_defaults(tmp_path: Path) -> None:
    """`forward clusters connect --auth-mode oikos_oidc` defaults to Oikos issuer, fwdi-cli, and cluster resource."""
    parser = build_parser()
    args = parser.parse_args(
        [
            "clusters",
            "connect",
            "cls-oikos-03",
            "--auth-mode",
            "oikos_oidc",
            "--api-server",
            "https://198.51.100.10:443",
            "--state-dir",
            str(tmp_path),
        ]
    )
    res: dict[str, Any] = _run_parsed_args(args)
    assert res["status"] == "connected"
    assert res["authMode"] == "oikos_oidc"
    assert res["oidcIssuer"] == DEFAULT_OIKOS_OIDC_ISSUER
    assert res["oidcClientId"] == DEFAULT_OIKOS_OIDC_CLIENT_ID
    assert res["oidcResource"] == "urn:forlex:cluster:cls-oikos-03"
    meta = load_cluster_metadata("cls-oikos-03", base_dir=tmp_path)
    assert meta["authMode"] == "oikos_oidc"
    assert meta["oidcResource"] == "urn:forlex:cluster:cls-oikos-03"
    kc = yaml.safe_load(Path(res["kubeconfigPath"]).read_text(encoding="utf-8"))
    assert "token" not in kc["users"][0]["user"]
    assert "exec" in kc["users"][0]["user"]
