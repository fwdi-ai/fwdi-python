"""Verify 100% contract-generated operation parity across sync & async Python SDK clients."""

from __future__ import annotations

import inspect

import httpx
import pytest

from fwdi import CONTRACT_SHA256, CONTRACT_VERSION, OPERATIONS, AsyncForwardClient, ForwardClient


def test_generated_operations_exposed_identically_on_sync_and_async_clients() -> None:
    assert CONTRACT_VERSION
    assert len(CONTRACT_SHA256) == 64
    assert len(OPERATIONS) >= 500

    for op in OPERATIONS:
        meth_name = f"op_{op['snakeId']}"
        sync_fn = getattr(ForwardClient, meth_name, None)
        async_fn = getattr(AsyncForwardClient, meth_name, None)
        assert callable(sync_fn), f"Missing sync generated method {meth_name}"
        assert inspect.iscoroutinefunction(async_fn), f"Missing async generated method {meth_name}"


@pytest.mark.asyncio
async def test_generated_sync_and_async_operation_dispatch_end_to_end() -> None:
    seen: list[tuple[str, str]] = []

    def _sync_handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path))
        return httpx.Response(200, json={"reservations": [], "count": 0})

    async def _async_handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path))
        return httpx.Response(200, json={"reservations": [], "count": 0})

    sync_client = ForwardClient(api_key="fwk_test", transport=httpx.MockTransport(_sync_handler))
    try:
        res = sync_client.op_list_customer_reservations()
        assert res["count"] == 0
    finally:
        sync_client.close()

    async with AsyncForwardClient(api_key="fwk_test", transport=httpx.MockTransport(_async_handler)) as async_client:
        res_async = await async_client.op_list_customer_reservations()
        assert res_async["count"] == 0

    assert seen == [("GET", "/v1/reservations"), ("GET", "/v1/reservations")]
