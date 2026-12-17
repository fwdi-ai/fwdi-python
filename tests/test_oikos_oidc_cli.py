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

from fwdi.cli import _run_parsed_args, build_parser, run_cli
from fwdi.client import ForwardClient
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


@pytest.fixture
def loopback_browser(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Drive the real loopback listener locally, even on hosts with an HTTP proxy."""
    captured_auth_urls: list[str] = []
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _fake_browser_open(url: str) -> bool:
        captured_auth_urls.append(url)
        parsed = urllib.parse.urlparse(url)
        qs = urllib.parse.parse_qs(parsed.query)
        redirect_uri = qs["redirect_uri"][0]
        state = qs["state"][0]
        callback = f"{redirect_uri}?code=auth_code_123&state={urllib.parse.quote(state)}"
        assert urllib.parse.urlparse(redirect_uri).hostname in {"localhost", "127.0.0.1"}
        with opener.open(callback, timeout=5) as reply:
            assert reply.status == 200
            reply.read()
        return True

    monkeypatch.setattr("fwdi.cluster_ops.webbrowser.open", _fake_browser_open)
    return captured_auth_urls


def test_oikos_oidc_pkce_uses_localhost_callback_and_rfc8707_resource(
    loopback_browser: list[str], tmp_path: Path
) -> None:
    """Oikos PKCE uses `http://localhost:<port>/callback` and RFC 8707 `resource`."""
    captured_token_forms: list[dict[str, str]] = []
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
    assert len(loopback_browser) == 1
    auth_qs = urllib.parse.parse_qs(urllib.parse.urlparse(loopback_browser[0]).query)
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


def test_google_pkce_keeps_registered_ip_redirect_and_id_token(loopback_browser: list[str], tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "authorization_endpoint": "https://id.example/auth",
                    "token_endpoint": "https://id.example/token",
                },
            )
        form = urllib.parse.parse_qs(request.content.decode())
        auth = urllib.parse.parse_qs(urllib.parse.urlparse(loopback_browser[0]).query)
        assert form["redirect_uri"] == auth["redirect_uri"]
        assert auth["redirect_uri"][0].startswith("http://127.0.0.1:")
        assert "resource" not in form and "resource" not in auth
        return httpx.Response(200, json={"id_token": "legacy-id", "access_token": "other"})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        run_oidc_pkce_login(
            "google", issuer=DEFAULT_GOOGLE_OIDC_ISSUER, client_id="legacy", base_dir=tmp_path, http_client=client
        )
    assert load_cluster_credential("google", base_dir=tmp_path)["token"] == "legacy-id"


def test_scoped_login_and_refresh_reject_id_only_responses(loopback_browser: list[str], tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "authorization_endpoint": "https://id.example/auth",
                    "token_endpoint": "https://id.example/token",
                },
            )
        return httpx.Response(200, json={"id_token": "client-audience-only"})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(ValueError, match="access_token"):
            run_oidc_pkce_login(
                "scoped", issuer=DEFAULT_OIKOS_OIDC_ISSUER, client_id="client", base_dir=tmp_path, http_client=client
            )
        assert len(loopback_browser) == 1
        assert load_cluster_credential("scoped", base_dir=tmp_path) == {}
        with pytest.raises(ValueError, match="access_token"):
            refresh_oidc_credential(
                issuer="https://id.example",
                client_id="client",
                refresh_token="previous",
                resource="urn:forlex:cluster:scoped",
                http_client=client,
            )


def test_resource_free_refresh_does_not_inherit_new_connection_audience(tmp_path: Path) -> None:
    save_cluster_metadata("legacy", {"oidcResource": "urn:forlex:cluster:new"}, base_dir=tmp_path)
    save_cluster_credential(
        "legacy",
        {
            "refresh_token": "original",
            "issuer": DEFAULT_GOOGLE_OIDC_ISSUER,
            "client_id": "legacy",
            "token_endpoint": "https://id.example/token",
        },
        base_dir=tmp_path,
    )

    def handler(request: httpx.Request) -> httpx.Response:
        assert "resource" not in urllib.parse.parse_qs(request.content.decode())
        return httpx.Response(200, json={"id_token": "renewed", "access_token": "other"})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = resolve_exec_credential("legacy", base_dir=tmp_path, http_client=client)
    assert result["status"]["token"] == "renewed"
    assert "resource" not in load_cluster_credential("legacy", base_dir=tmp_path)


def test_oikos_oidc_exec_credential_refresh_forwards_resource(tmp_path: Path) -> None:
    """`resolve_exec_credential` forwards RFC 8707 `resource` on refresh_token rotation and prefers access_token."""
    expired_jwt = _unsigned_jwt(int((datetime.now(UTC) - timedelta(minutes=5)).timestamp()))
    fresh_access = _unsigned_jwt(int((datetime.now(UTC) + timedelta(minutes=15)).timestamp()))
    fresh_id = _unsigned_jwt(int((datetime.now(UTC) + timedelta(minutes=16)).timestamp()))
    save_cluster_metadata("cls-oikos-02", {"oidcResource": "urn:forlex:cluster:changed"}, base_dir=tmp_path)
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


@pytest.mark.parametrize("auth_mode", ["forward_oidc", "oikos_oidc"])
def test_cli_clusters_connect_oikos_oidc_defaults(tmp_path: Path, auth_mode: str) -> None:
    """Both spellings must resolve the same issuer, audience and saved cluster credential."""
    parser = build_parser()
    args = parser.parse_args(
        [
            "clusters",
            "connect",
            "cls-oikos-03",
            "--auth-mode",
            auth_mode,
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


def test_managed_oikos_connect_rejects_an_unsupported_resource_override(tmp_path: Path) -> None:
    client = Mock(spec=ForwardClient)
    client.get_cluster_kubeconfig.return_value = {"kubeconfig": "apiVersion: v1\nkind: Config\n"}
    args = ["clusters", "connect", "managed", "--auth-mode", "oikos_oidc", "--state-dir", str(tmp_path)]
    with pytest.raises(ValueError, match="--oidc-resource.*--api-server"):
        run_cli([*args, "--oidc-resource", "urn:forlex:cluster:override"], client_override=client)
    client.get_cluster_kubeconfig.assert_not_called()
    assert run_cli(args, client_override=client)["status"] == "connected"
    client.get_cluster_kubeconfig.assert_called_once_with("managed", auth_mode="oikos_oidc")


@pytest.mark.parametrize("relative", [False, True])
def test_direct_oidc_next_command_uses_original_state_and_resource(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, relative: bool
) -> None:
    monkeypatch.chdir(tmp_path)
    state = tmp_path.resolve() / "operator's workspace"
    resource = "urn:forlex:cluster:alternate"
    result = run_cli(
        [
            "clusters",
            "connect",
            "direct",
            "--auth-mode",
            "oikos_oidc",
            "--api-server",
            "https://cluster.example",
            "--state-dir",
            state.name if relative else str(state),
            "--oidc-resource",
            resource,
        ]
    )
    login = Mock(return_value={"status": "authenticated"})
    monkeypatch.setattr("fwdi.cli.run_oidc_pkce_login", login)
    elsewhere = tmp_path / "empty-home"
    elsewhere.mkdir()
    monkeypatch.setenv("HOME", str(elsewhere))
    monkeypatch.chdir(elsewhere)
    command = shlex.split(result["nextCommand"])
    assert command[:3] == ["forward", "clusters", "auth-oidc"]
    run_cli(command[1:])
    login.assert_called_once()
    assert login.call_args.kwargs["base_dir"] == state
    assert login.call_args.kwargs["resource"] == resource
    assert login.call_args.kwargs["issuer"] == DEFAULT_OIKOS_OIDC_ISSUER
    kubeconfig = yaml.safe_load(Path(result["kubeconfigPath"]).read_text(encoding="utf-8"))
    exec_args = kubeconfig["users"][0]["user"]["exec"]["args"]
    assert Path(exec_args[exec_args.index("--state-dir") + 1]) == state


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
