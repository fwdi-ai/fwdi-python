"""Unit tests for unified fwdi.training.ServiceClient default host/auth contract (ENG-9288 / MF-10)."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from fwdi.cli import _resolve_credentials_info, build_parser, run_cli
from fwdi.client import AsyncForwardClient, ForwardClient
from fwdi.training import AsyncServiceClient, ServiceClient


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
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
        "FWDI_GRID_URL",
        "FORWARD_GRID_URL",
        "FWDI_GRID_TOKEN",
        "FORWARD_GRID_TOKEN",
    ):
        monkeypatch.delenv(var, raising=False)


def record_requests(requests: list[httpx.Request]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"default_backend": "test"})

    return httpx.MockTransport(handler)


@pytest.mark.parametrize("configured", [True, False])
async def test_sync_and_async_sdk_share_gateway_auth_and_route_jobs_to_the_right_bff(
    monkeypatch: pytest.MonkeyPatch, configured: bool
) -> None:
    requests: list[httpx.Request] = []
    transport = record_requests(requests)
    if configured:
        monkeypatch.setenv("FWDI_BASE_URL", "https://api.test.fwdi.ai/v1/")
        monkeypatch.setenv("FWDI_API_KEY", "test-credential")
        monkeypatch.setenv("FORWARD_API_KEY", "lower-priority")
        monkeypatch.setenv("FORWARD_ORG_ID", "org_example")
        monkeypatch.setenv("FORWARD_GRID_TOKEN", "console-credential")
    with ForwardClient(transport=transport) as client, ServiceClient(transport=transport) as service:
        client.health()
        client.training.get_server_capabilities()
        client.list_training_jobs()
        service.get_server_capabilities()
    async with (
        AsyncForwardClient(transport=transport) as async_client,
        AsyncServiceClient(transport=transport) as async_service,
    ):
        await async_client.health()
        await async_client.training.get_server_capabilities()
        await async_client.list_training_jobs()
        await async_service.get_server_capabilities()
    assert [r.url.path for r in requests] == [
        "/health",
        "/v1/training/capabilities",
        "/v1/training/jobs",
        "/v1/training/capabilities",
    ] * 2
    for req in requests:
        is_grid = req.url.path.endswith("/jobs")
        host = "bff" if is_grid else "api"
        assert req.url.host == f"{host}.{'test.' if configured else ''}fwdi.ai"
        if configured:
            assert req.headers["Authorization"] == (
                "Bearer console-credential" if is_grid else "Bearer test-credential"
            )
            assert req.headers["X-Organization-Id"] == req.headers["X-Forward-Org-Id"] == "org_example"
        else:
            assert "Authorization" not in req.headers
            assert "X-Organization-Id" not in req.headers


def test_training_legacy_auth_is_origin_bound_and_explicit_empty_disables_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    requests: list[httpx.Request] = []
    transport = record_requests(requests)
    monkeypatch.setenv("TINKER_API_KEY", "legacy")
    with ServiceClient(transport=transport) as service:
        service.get_server_capabilities()
    monkeypatch.setenv("TINKER_API_BASE", "https://legacy.example.test")
    monkeypatch.setenv("FWDI_API_KEY", "forward")
    monkeypatch.setenv("FWDI_ORG_ID", "org_example")
    with ServiceClient(transport=transport) as service:
        service.get_server_capabilities()
    with ServiceClient(base_url="https://api.fwdi.ai", api_key="", org_id="", transport=transport) as service:
        service.get_server_capabilities()
    assert [(r.url.host, r.headers.get("Authorization")) for r in requests] == [
        ("api.fwdi.ai", None),
        ("legacy.example.test", "Bearer legacy"),
        ("api.fwdi.ai", None),
    ]
    assert all("X-Organization-Id" not in req.headers for req in requests)


def test_cli_uses_same_host_and_avoids_leaking_profile_credentials_to_another_origin(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    config = tmp_path / "cli.json"
    monkeypatch.setenv("FWDI_BASE_URL", "https://api.test.fwdi.ai/v1/")
    monkeypatch.setenv("FWDI_API_KEY", "test-credential")
    result = run_cli(["auth", "login", "--grid-token", "test-grid"], config_path=config)
    assert result["baseUrl"] == "https://api.test.fwdi.ai"
    assert result["gridBaseUrl"] == "https://bff.test.fwdi.ai"
    monkeypatch.delenv("FWDI_API_KEY")
    args = build_parser().parse_args(["--base-url", "https://other.example.org", "models", "list"])
    info = _resolve_credentials_info(args, config_path=config)
    assert info["grid_base_url"] == "https://other.example.org"
    assert not info["api_key"] and not info["grid_token"]
