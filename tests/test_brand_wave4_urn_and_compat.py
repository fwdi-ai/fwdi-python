"""Regression tests for Wave 4 canonical brand defaults & legacy compatibility (`P-ENG-144` / `ENG-11420`)."""

from __future__ import annotations

import threading
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import httpx
import pytest

from fwdi._connection import KEY_ENV, api_credential
from fwdi.cli import _INSTALL_GUIDANCE
from fwdi.cluster_ops import (
    LEGACY_OIKOS_CLUSTER_RESOURCE_PREFIX,
    OIKOS_CLUSTER_RESOURCE_PREFIX,
    OIKOS_CLUSTER_RESOURCE_PREFIXES,
    build_oikos_cluster_resource,
    is_oikos_cluster_resource,
    parse_oikos_cluster_resource,
    refresh_oidc_credential,
    run_oidc_pkce_login,
)
from fwdi.helm_preflight import analyze_rendered_helm_manifests
from fwdi.workspace_ops import sanitize_support_text


def test_oikos_cluster_resource_prefix_default_and_legacy_parser_acceptance() -> None:
    assert OIKOS_CLUSTER_RESOURCE_PREFIX == "urn:fwdi:cluster:"
    assert LEGACY_OIKOS_CLUSTER_RESOURCE_PREFIX == "urn:forlex:cluster:"
    assert OIKOS_CLUSTER_RESOURCE_PREFIXES == ("urn:fwdi:cluster:", "urn:forlex:cluster:")

    assert build_oikos_cluster_resource("cls_prod_01") == "urn:fwdi:cluster:cls_prod_01"
    with pytest.raises(ValueError, match="non-empty"):
        build_oikos_cluster_resource("   ")

    # Canonical URN accepted
    assert is_oikos_cluster_resource("urn:fwdi:cluster:cls_prod_01") is True
    assert parse_oikos_cluster_resource("urn:fwdi:cluster:cls_prod_01") == "cls_prod_01"

    # Legacy URN remains accepted for backwards compatibility
    assert is_oikos_cluster_resource("urn:forlex:cluster:cls_legacy_02") is True
    assert parse_oikos_cluster_resource("urn:forlex:cluster:cls_legacy_02") == "cls_legacy_02"

    # Invalid / empty / unrelated URNs rejected
    assert is_oikos_cluster_resource("urn:fwdi:cluster:") is False
    assert is_oikos_cluster_resource("urn:forlex:cluster:   ") is False
    assert is_oikos_cluster_resource("urn:other:cluster:cls_01") is False
    assert parse_oikos_cluster_resource("") is None


@pytest.mark.parametrize(
    ("explicit_resource", "expected_resource"),
    [
        (None, "urn:fwdi:cluster:cls_canonical"),
        ("urn:forlex:cluster:cls_canonical", "urn:forlex:cluster:cls_canonical"),
        ("urn:fwdi:cluster:cls_override", "urn:fwdi:cluster:cls_override"),
    ],
)
def test_oidc_pkce_login_uses_canonical_urn_default_and_accepts_legacy_urn(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    explicit_resource: str | None,
    expected_resource: str,
) -> None:
    captured_auth_params: dict[str, list[str]] = {}
    captured_token_forms: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/.well-known/openid-configuration":
            return httpx.Response(
                200,
                json={
                    "authorization_endpoint": "https://auth.fwdi.ai/oauth/authorize",
                    "token_endpoint": "https://auth.fwdi.ai/oauth/token",
                },
            )
        if request.url.path == "/oauth/token":
            parsed = dict(urllib.parse.parse_qsl(request.content.decode("utf-8")))
            captured_token_forms.append(parsed)
            return httpx.Response(
                200,
                json={
                    "access_token": "tok_access_123",
                    "refresh_token": "rt_456",
                    "expires_in": 3600,
                },
            )
        return httpx.Response(404)

    def fake_browser_open(url: str) -> bool:
        parsed = urllib.parse.urlparse(url)
        qs = urllib.parse.parse_qs(parsed.query)
        captured_auth_params.update(qs)
        redirect_uri = qs["redirect_uri"][0]
        state = qs["state"][0]
        callback_url = f"{redirect_uri}?{urllib.parse.urlencode({'code': 'auth_code_1', 'state': state})}"

        def _hit_callback() -> None:
            with urllib.request.urlopen(callback_url, timeout=5.0) as resp:
                resp.read()

        threading.Thread(target=_hit_callback, daemon=True).start()
        return True

    monkeypatch.setattr("fwdi.cluster_ops.webbrowser.open", fake_browser_open)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = run_oidc_pkce_login(
            "cls_canonical",
            issuer="https://auth.fwdi.ai",
            client_id="fwdi-cli",
            resource=explicit_resource,
            open_browser=True,
            timeout_seconds=10.0,
            base_dir=tmp_path,
            http_client=client,
        )
        assert result["resource"] == expected_resource
        assert captured_auth_params["resource"] == [expected_resource]
        assert captured_token_forms[0]["resource"] == expected_resource

        # Refresh preserves whichever resource URI (canonical or legacy) was bound at login
        refreshed = refresh_oidc_credential(
            issuer="https://auth.fwdi.ai",
            client_id="fwdi-cli",
            refresh_token="rt_456",
            resource=expected_resource,
            token_endpoint="https://auth.fwdi.ai/oauth/token",
            http_client=client,
        )
        assert refreshed["resource"] == expected_resource
        assert captured_token_forms[1]["resource"] == expected_resource


def test_api_key_precedence_and_silent_forlex_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    assert KEY_ENV == ("FWDI_API_KEY", "FORWARD_API_KEY", "FORLEX_API_KEY")
    for var in KEY_ENV:
        monkeypatch.delenv(var, raising=False)

    assert api_credential(None) == ""

    # Silent legacy FORLEX_API_KEY fallback works when canonical vars are unset
    monkeypatch.setenv("FORLEX_API_KEY", "legacy_forlex_key")
    assert api_credential(None) == "legacy_forlex_key"

    # FORWARD_API_KEY takes priority over FORLEX_API_KEY
    monkeypatch.setenv("FORWARD_API_KEY", "forward_key")
    assert api_credential(None) == "forward_key"

    # Canonical FWDI_API_KEY takes highest priority
    monkeypatch.setenv("FWDI_API_KEY", "canonical_fwdi_key")
    assert api_credential(None) == "canonical_fwdi_key"

    # CLI guidance documents canonical env var and URN without advertising legacy FORLEX_API_KEY
    assert "FWDI_API_KEY" in _INSTALL_GUIDANCE
    assert "urn:fwdi:cluster:<id>" in _INSTALL_GUIDANCE
    assert "FORLEX_API_KEY" not in _INSTALL_GUIDANCE


def test_sanitize_support_text_redacts_both_fwdi_and_legacy_forlex_session_cookies() -> None:
    raw = "debug: fwdi_session=sec_new_token_123; forlex_session=sec_old_token_456; FWDI_SESSION=upper_789"
    cleaned = sanitize_support_text(raw)
    assert "sec_new_token_123" not in cleaned
    assert "sec_old_token_456" not in cleaned
    assert "upper_789" not in cleaned
    assert "fwdi_session=[REDACTED]" in cleaned
    assert "forlex_session=[REDACTED]" in cleaned
    assert "FWDI_SESSION=[REDACTED]" in cleaned


@pytest.mark.parametrize("suffix", ["fwdi.ai", "forward.ai", "forlex.ai"])
def test_helm_preflight_blocks_reserved_platform_crds_and_webhooks_for_canonical_and_legacy_domains(
    suffix: str,
) -> None:
    manifests: list[dict[str, Any]] = [
        {
            "apiVersion": "apiextensions.k8s.io/v1",
            "kind": "CustomResourceDefinition",
            "metadata": {"name": f"clusters.control.{suffix}"},
        },
        {
            "apiVersion": "admissionregistration.k8s.io/v1",
            "kind": "ValidatingWebhookConfiguration",
            "metadata": {"name": "tenant-webhook"},
            "webhooks": [
                {
                    "name": "check.example.com",
                    "failurePolicy": "Ignore",
                    "namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "workloads"}},
                    "rules": [
                        {
                            "apiGroups": [f"control.{suffix}"],
                            "resources": ["clusters"],
                            "scope": "Namespaced",
                        }
                    ],
                }
            ],
        },
    ]
    report = analyze_rendered_helm_manifests(manifests)
    assert report.verdict == "unsupported"
    policies = {f.policy for f in report.findings}
    assert "forward-private-node-addon-crd-guard" in policies
    assert "forward-private-node-validatingwebhook-guard" in policies
