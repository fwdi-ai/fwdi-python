"""ENG-10329: Python SDK Grid BFF fallback for agent cancel/idempotency & clear regional training 404 error."""

from __future__ import annotations

import httpx
import pytest

from fwdi.client import AsyncForwardClient, ForwardClient
from fwdi.training.client import ServiceClient
from fwdi.training.types import ForwardSessionNotFoundError


def test_sync_agent_cancel_and_idempotency_fall_back_to_grid_bff() -> None:
    calls: list[tuple[str, str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.host, request.url.path))
        if request.url.host == "api.test.fwdi.ai":
            return httpx.Response(404, json={"detail": "Not Found"})
        if request.method == "GET" and request.url.path == "/v1/agents/runs/by-idempotency/idem-123":
            return httpx.Response(200, json={"run_id": "run_1", "status": "interrupted"})
        if request.method == "POST" and request.url.path == "/v1/agents/runs/run_1/cancel":
            return httpx.Response(200, json={"run_id": "run_1", "status": "failed", "error": "cancelled"})
        return httpx.Response(404, json={"detail": "Not Found"})

    transport = httpx.MockTransport(handler)
    client = ForwardClient(
        api_key="axk_test_key",
        base_url="https://api.test.fwdi.ai",
        grid_base_url="https://bff.test.fwdi.ai",
    )
    client._client = httpx.Client(base_url="https://api.test.fwdi.ai", transport=transport)
    client._grid_client = httpx.Client(base_url="https://bff.test.fwdi.ai", transport=transport)
    try:
        looked_up = client.get_agent_run_by_idempotency_key("idem-123")
        assert looked_up["run_id"] == "run_1"
        cancelled = client.cancel_agent_run("run_1")
        assert cancelled["status"] == "failed"
        assert cancelled["error"] == "cancelled"
    finally:
        client.close()

    assert ("GET", "bff.test.fwdi.ai", "/v1/agents/runs/by-idempotency/idem-123") in calls
    assert ("POST", "bff.test.fwdi.ai", "/v1/agents/runs/run_1/cancel") in calls


@pytest.mark.asyncio
async def test_async_agent_cancel_and_idempotency_fall_back_to_grid_bff() -> None:
    calls: list[tuple[str, str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.host, request.url.path))
        if request.url.host == "api.test.fwdi.ai":
            return httpx.Response(404, json={"detail": "Not Found"})
        if request.method == "GET" and request.url.path == "/v1/agents/runs/by-idempotency/idem-async":
            return httpx.Response(200, json={"run_id": "run_2", "status": "running"})
        if request.method == "POST" and request.url.path == "/v1/agents/runs/run_2/cancel":
            return httpx.Response(200, json={"run_id": "run_2", "status": "failed", "error": "cancelled"})
        return httpx.Response(404, json={"detail": "Not Found"})

    transport = httpx.MockTransport(handler)
    client = AsyncForwardClient(
        api_key="axk_test_key",
        base_url="https://api.test.fwdi.ai",
        grid_base_url="https://bff.test.fwdi.ai",
    )
    client._client = httpx.AsyncClient(base_url="https://api.test.fwdi.ai", transport=transport)
    client._grid_client = httpx.AsyncClient(base_url="https://bff.test.fwdi.ai", transport=transport)
    try:
        looked_up = await client.get_agent_run_by_idempotency_key("idem-async")
        assert looked_up["run_id"] == "run_2"
        cancelled = await client.cancel_agent_run("run_2")
        assert cancelled["error"] == "cancelled"
    finally:
        await client.aclose()

    assert ("GET", "bff.test.fwdi.ai", "/v1/agents/runs/by-idempotency/idem-async") in calls
    assert ("POST", "bff.test.fwdi.ai", "/v1/agents/runs/run_2/cancel") in calls


def test_interactive_training_404_surfaces_clear_regional_endpoint_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"detail": "Not Found"}, request=request)

    svc = ServiceClient(
        base_url="https://api.test.fwdi.ai",
        api_key="axk_test_key",
        transport=httpx.MockTransport(handler),
    )
    try:
        with pytest.raises(ForwardSessionNotFoundError) as exc_info:
            svc.get_server_capabilities()
        assert exc_info.value.code == "regional_endpoint_unavailable"
        assert "regional endpoints" in str(exc_info.value).lower()
    finally:
        svc.close()
