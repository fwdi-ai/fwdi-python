"""Unit tests for Oikos OAuth 2.1 / OIDC cluster login in `fwdi` CLI."""

from __future__ import annotations

import base64
import json
import shlex
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import httpx
import pytest
import yaml

from fwdi.cli import _run_parsed_args, build_parser
from fwdi.cluster_ops import (
    DEFAULT_GOOGLE_OIDC_ISSUER,
    DEFAULT_OIKOS_OIDC_CLIENT_ID,
    DEFAULT_OIKOS_OIDC_ISSUER,
    load_cluster_credential,
    load_cluster_metadata,
    refresh_oidc_credential,
    resolve_exec_credential,
    run_oidc_pkce_login,
    save_cluster_credential,
    save_cluster_metadata,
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


def _complete_loopback(url: str) -> bool:
    qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    redirect_uri = qs["redirect_uri"][0]
    assert urllib.parse.urlparse(redirect_uri).hostname in {"localhost", "127.0.0.1"}
    callback = f"{redirect_uri}?code=auth_code_123&state={urllib.parse.quote(qs['state'][0])}"
    # The real listener already runs on its own thread. Keep the synthetic
    # callback local even on developer machines with a global HTTP proxy.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(callback, timeout=5) as response:
        assert response.status == 200
    return True


def test_oikos_oidc_pkce_uses_localhost_callback_and_rfc8707_resource(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Oikos PKCE uses `http://localhost:<port>/callback` (Cloud Armor-safe) and RFC 8707 `resource`."""
    captured_auth_urls: list[str] = []
    captured_token_forms: list[dict[str, str]] = []

    def _fake_browser_open(url: str) -> bool:
        captured_auth_urls.append(url)
        return _complete_loopback(url)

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


def test_cli_clusters_connect_oikos_oidc_defaults(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """`forward clusters connect --auth-mode oikos_oidc` defaults to Oikos issuer, fwdi-cli, and cluster resource."""
    parser = build_parser()
    tmp_path = tmp_path / "state with spaces"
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
    login = Mock(return_value={"status": "authenticated"})
    monkeypatch.setattr("fwdi.cli.run_oidc_pkce_login", login)
    monkeypatch.setenv("HOME", str(tmp_path.parent / "empty"))
    _run_parsed_args(parser.parse_args(shlex.split(res["nextCommand"])[1:]))
    assert login.call_args.kwargs["base_dir"] == tmp_path
    assert login.call_args.kwargs["resource"] == meta["oidcResource"]


def test_managed_connect_rejects_an_unusable_audience_before_requesting_kubeconfig(tmp_path: Path) -> None:
    client = Mock()
    args = build_parser().parse_args(
        [
            "clusters",
            "connect",
            "cls-managed",
            "--auth-mode",
            "oikos_oidc",
            "--state-dir",
            str(tmp_path),
            "--oidc-resource",
            "urn:forlex:cluster:another",
        ]
    )
    with pytest.raises(ValueError, match="--oidc-resource.*--api-server"):
        _run_parsed_args(args, client_override=client)
    client.get_cluster_kubeconfig.assert_not_called()


@pytest.mark.parametrize("issuer", [DEFAULT_GOOGLE_OIDC_ISSUER, DEFAULT_OIKOS_OIDC_ISSUER])
def test_id_token_only_exchange_preserves_registered_redirect_and_never_substitutes_audience(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, issuer: str
) -> None:
    monkeypatch.setattr("fwdi.cluster_ops.webbrowser.open", _complete_loopback)
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:1")
    monkeypatch.setenv("no_proxy", "")
    forms: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(
                200, json={"authorization_endpoint": f"{issuer}/authorize", "token_endpoint": f"{issuer}/token"}
            )
        forms.append(dict(urllib.parse.parse_qsl(request.content.decode())))
        return httpx.Response(200, json={"id_token": _unsigned_jwt(int(datetime.now(UTC).timestamp()) + 900)})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        if issuer == DEFAULT_OIKOS_OIDC_ISSUER:
            with pytest.raises(ValueError, match="access_token"):
                run_oidc_pkce_login("cls-test", issuer=issuer, client_id="cli", base_dir=tmp_path, http_client=client)
            assert not load_cluster_credential("cls-test", base_dir=tmp_path)
            assert forms[0]["resource"] == "urn:forlex:cluster:cls-test"
        else:
            run_oidc_pkce_login("cls-test", issuer=issuer, client_id="cli", base_dir=tmp_path, http_client=client)
            assert forms[0]["redirect_uri"].startswith("http://127.0.0.1:")
            assert "resource" not in forms[0]
            assert load_cluster_credential("cls-test", base_dir=tmp_path)["token_type"] == "id_token"


def test_resource_free_grant_does_not_pick_up_reconfigured_resource(tmp_path: Path) -> None:
    cluster_id = "cls-legacy"
    save_cluster_credential(
        cluster_id,
        {
            "issuer": DEFAULT_GOOGLE_OIDC_ISSUER,
            "client_id": "cli",
            "token_endpoint": "https://issuer.example/token",
            "refresh_token": "synthetic",
        },
        base_dir=tmp_path,
    )
    save_cluster_metadata(cluster_id, {"oidcResource": "urn:forlex:cluster:new"}, base_dir=tmp_path)
    seen: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(dict(urllib.parse.parse_qsl(request.content.decode())))
        return httpx.Response(200, json={"id_token": "legacy-id", "access_token": "other"})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = resolve_exec_credential(cluster_id, base_dir=tmp_path, http_client=client)
    assert "resource" not in seen[0]
    assert result["status"]["token"] == "legacy-id"
    assert "resource" not in load_cluster_credential(cluster_id, base_dir=tmp_path)


@pytest.mark.parametrize("access_token", [None, " ", 123])
def test_resource_scoped_refresh_requires_an_access_token(access_token: object) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"id_token": "client-only", "access_token": access_token})

    with (
        httpx.Client(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(ValueError, match="access_token"),
    ):
        refresh_oidc_credential(
            issuer=DEFAULT_OIKOS_OIDC_ISSUER,
            client_id="cli",
            refresh_token="synthetic",
            resource="urn:forlex:cluster:demo",
            token_endpoint="https://issuer.example/token",
            http_client=client,
        )


@pytest.mark.parametrize(("access", "expected"), [("legacy-access", "legacy-access"), (None, "legacy-id")])
def test_unscoped_oikos_refresh_keeps_legacy_preference(access: str | None, expected: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert "resource" not in urllib.parse.parse_qs(request.content.decode())
        return httpx.Response(200, json={"id_token": "legacy-id", "access_token": access})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        refreshed = refresh_oidc_credential(
            issuer=DEFAULT_OIKOS_OIDC_ISSUER,
            client_id="cli",
            refresh_token="synthetic",
            token_endpoint="https://issuer.example/token",
            http_client=client,
        )
    assert refreshed["token"] == expected
    assert "resource" not in refreshed
