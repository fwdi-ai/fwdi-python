"""Unit tests for unified fwdi.training.ServiceClient default host/auth contract (ENG-9288 / MF-10)."""

from __future__ import annotations

import pytest

from fwdi.training.client import (
    _build_headers,
    _resolve_default_api_key,
    _resolve_default_base_url,
    _resolve_default_org_id,
)


def test_training_service_client_defaults_to_hosted_api_without_placeholder_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for var in (
        "FWDI_BASE_URL",
        "FORWARD_API_BASE",
        "FORWARD_BASE_URL",
        "TINKER_API_BASE",
        "FWDI_API_KEY",
        "FORWARD_API_KEY",
        "FORLEX_API_KEY",
        "TINKER_API_KEY",
        "FWDI_ORG_ID",
        "FORWARD_ORG_ID",
    ):
        monkeypatch.delenv(var, raising=False)

    assert _resolve_default_base_url(None) == "https://api.fwdi.ai"
    assert _resolve_default_api_key(None) == ""
    assert _resolve_default_org_id(None) is None
    assert _build_headers("", None) == {}


def test_training_service_client_honors_fwdi_and_legacy_env_vars(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("FWDI_BASE_URL", "https://api.test.fwdi.ai/v1/")
    monkeypatch.setenv("FWDI_API_KEY", "fwk_live_test_token")
    monkeypatch.setenv("FWDI_ORG_ID", "org_test_123")

    assert _resolve_default_base_url(None) == "https://api.test.fwdi.ai"
    assert _resolve_default_api_key(None) == "fwk_live_test_token"
    assert _resolve_default_org_id(None) == "org_test_123"
    headers = _build_headers("fwk_live_test_token", "org_test_123")
    assert headers["Authorization"] == "Bearer fwk_live_test_token"
    assert headers["X-Organization-Id"] == "org_test_123"
    assert headers["X-Forward-Org-Id"] == "org_test_123"
