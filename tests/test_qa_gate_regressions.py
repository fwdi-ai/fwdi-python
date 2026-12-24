"""Regression tests for QA Gate fixes (ENG-10267, ENG-10271, ENG-10274 & LocalForwardServer deployments)."""

from __future__ import annotations

import asyncio
import threading
import time

import httpx
import pytest

from fwdi import (
    AsyncServiceAccountTokenProvider,
    ForwardClient,
    LocalForwardServer,
    ServiceAccountTokenProvider,
)
from fwdi.cli import build_parser


def test_python_cli_version_includes_runtime_tag(capsys: pytest.CaptureFixture[str]) -> None:
    parser = build_parser()
    with pytest.raises(SystemExit) as exc:
        parser.parse_args(["--version"])
    assert exc.value.code == 0
    captured = capsys.readouterr()
    assert "(python)" in captured.out


def test_sync_service_account_provider_deduplicates_concurrent_exchanges() -> None:
    calls = 0
    lock = threading.Lock()

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        assert request.url.path == "/v1/oauth/token"
        with lock:
            calls += 1
            n = calls
        time.sleep(0.05)
        return httpx.Response(200, json={"access_token": f"tok_{n}", "expires_in": 900})

    provider = ServiceAccountTokenProvider(
        client_id="svc_sync_sf",
        client_secret="fwsa_secret_12345678",
        auth_url="https://auth.fwdi.ai",
        transport=httpx.MockTransport(handler),
    )
    results: list[str] = []

    def worker() -> None:
        results.append(provider.get_token(audience="https://bff.fwdi.ai"))

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert calls == 1
    assert results == ["tok_1", "tok_1", "tok_1", "tok_1"]


@pytest.mark.asyncio
async def test_async_service_account_provider_deduplicates_concurrent_exchanges() -> None:
    calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        assert request.url.path == "/v1/oauth/token"
        calls += 1
        n = calls
        await asyncio.sleep(0.05)
        return httpx.Response(200, json={"access_token": f"atok_{n}", "expires_in": 900})

    provider = AsyncServiceAccountTokenProvider(
        client_id="svc_async_sf",
        client_secret="fwsa_secret_12345678",
        auth_url="https://auth.fwdi.ai",
        transport=httpx.MockTransport(handler),
    )
    results = await asyncio.gather(
        provider.aget_token(audience="https://bff.fwdi.ai"),
        provider.aget_token(audience="https://bff.fwdi.ai"),
        provider.aget_token(audience="https://bff.fwdi.ai"),
    )
    assert calls == 1
    assert results == ["atok_1", "atok_1", "atok_1"]


def test_local_forward_server_supports_deployments_with_tenant_isolation() -> None:
    srv = LocalForwardServer()
    srv.start()
    try:
        with ForwardClient(
            base_url=srv.base_url,
            grid_base_url=srv.base_url,
            api_key=srv.org_a_owner_key,
            grid_token=srv.org_a_owner_key,
            org_id=srv.org_a_id,
        ) as org_a:
            created = org_a.create_deployment(
                {"name": "local-dep", "modelId": "open/qwen3.8-flash", "tier": "serverless", "gpuCount": 1}
            )
            dep_id = created["id"]
            assert org_a.get_deployment(dep_id)["name"] == "local-dep"
            assert len(org_a.list_deployments()["deployments"]) == 1

            with ForwardClient(
                base_url=srv.base_url,
                grid_base_url=srv.base_url,
                api_key=srv.org_b_owner_key,
                grid_token=srv.org_b_owner_key,
                org_id=srv.org_b_id,
            ) as org_b:
                assert org_b.list_deployments()["deployments"] == []
                with pytest.raises(httpx.HTTPStatusError) as exc:
                    org_b.get_deployment(dep_id)
                assert exc.value.response.status_code == 404

            deleted = org_a.delete_deployment(dep_id)
            assert deleted["status"] == "deleted"
            assert org_a.list_deployments()["deployments"] == []
    finally:
        srv.stop()
