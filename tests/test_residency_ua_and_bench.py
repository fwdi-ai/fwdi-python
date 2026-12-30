"""Tests for Python SDK regional residency routing (`ENG-11160`), `User-Agent` (`ENG-10324`),
and optional PyTorch benchmark harness math (`ENG-10856`).
"""

from __future__ import annotations

import httpx
import pytest

from fwdi._connection import (
    EXECUTION_REGION_HEADER,
    RESIDENCY_MODE_HEADER,
    SDK_USER_AGENT,
    TARGET_REGION_HEADER,
    resolve_regional_endpoints,
)
from fwdi.bench import aggregate_slowest_rank_busbw, compute_busbw_factor
from fwdi.client import AsyncForwardClient, ForwardClient


def test_python_sdk_residency_routing_and_user_agent_sync() -> None:
    captured: list[httpx.Request] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(
            200,
            json={"object": "list", "data": [{"id": "nemotron-3.5-lightning"}]},
            headers={
                EXECUTION_REGION_HEADER: "europe-west4",
                RESIDENCY_MODE_HEADER: "strict",
            },
        )

    transport = httpx.MockTransport(_handler)
    client = ForwardClient(
        api_key="fwk_test_python_residency_1234",
        home_region="europe-west4",
        transport=transport,
    )
    assert client.base_url == "https://eu.api.fwdi.ai"
    assert client.grid_base_url == "https://eu.bff.fwdi.ai"
    assert client.target_region is None

    res = client.list_models()
    assert res["data"][0]["id"] == "nemotron-3.5-lightning"
    assert captured[0].headers["User-Agent"] == SDK_USER_AGENT
    assert TARGET_REGION_HEADER not in captured[0].headers
    assert client.last_residency_headers == {
        "execution_region": "europe-west4",
        "residency_mode": "strict",
    }

    # Explicit target_region override routes to US ingress and forwards X-Fwdi-Target-Region
    us_client = ForwardClient(
        api_key="fwk_test_python_residency_1234",
        home_region="europe-west4",
        target_region="us-central1",
        transport=transport,
    )
    assert us_client.base_url == "https://us.api.fwdi.ai"
    assert us_client.grid_base_url == "https://us.bff.fwdi.ai"
    assert us_client.target_region == "us-central1"
    us_client.list_models()
    assert captured[-1].headers[TARGET_REGION_HEADER] == "us-central1"
    assert captured[-1].headers["User-Agent"] == SDK_USER_AGENT

    # Placement zone global keeps EU home ingress while forwarding X-Fwdi-Target-Region: global
    global_client = ForwardClient(
        api_key="fwk_test_python_residency_1234",
        home_region="europe-west4",
        placement_zone="global",
        transport=transport,
    )
    assert global_client.base_url == "https://eu.api.fwdi.ai"
    assert global_client.target_region == "global"


@pytest.mark.asyncio
async def test_python_sdk_residency_routing_and_user_agent_async() -> None:
    captured: list[httpx.Request] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(
            200,
            json={"object": "list", "data": []},
            headers={EXECUTION_REGION_HEADER: "us-central1", RESIDENCY_MODE_HEADER: "flexible"},
        )

    async with AsyncForwardClient(
        api_key="fwk_test_python_async_1234",
        endpoint_region="eu-test",
        target_region="global",
        transport=httpx.MockTransport(_handler),
    ) as client:
        assert client.base_url == "https://eu.api.test.fwdi.ai"
        assert client.grid_base_url == "https://eu.bff.test.fwdi.ai"
        await client.list_models()
        assert captured[0].headers["User-Agent"] == SDK_USER_AGENT
        assert captured[0].headers[TARGET_REGION_HEADER] == "global"
        assert client.last_residency_headers["execution_region"] == "us-central1"


def test_resolve_regional_endpoints_covers_all_four_regions_and_pytorch_bench_math() -> None:
    assert resolve_regional_endpoints("eu") == ("https://eu.api.fwdi.ai", "https://eu.bff.fwdi.ai")
    assert resolve_regional_endpoints("br") == ("https://br.api.fwdi.ai", "https://br.bff.fwdi.ai")
    assert resolve_regional_endpoints("apac") == ("https://apac.api.fwdi.ai", "https://apac.bff.fwdi.ai")
    assert resolve_regional_endpoints("eu-test") == ("https://eu.api.test.fwdi.ai", "https://eu.bff.test.fwdi.ai")
    assert resolve_regional_endpoints("mars") is None

    assert compute_busbw_factor("all_reduce", 8) == pytest.approx(1.75)
    pt = aggregate_slowest_rank_busbw(
        collective="all_reduce",
        size_bytes=1_000_000_000,
        world_size=8,
        per_rank_durations_ms=[4.0, 5.0, 5.0, 4.5],
        verified=True,
    )
    assert pt.algbw_gbps == pytest.approx(200.0)
    assert pt.busbw_gbps == pytest.approx(350.0)
    assert pt.verified is True
