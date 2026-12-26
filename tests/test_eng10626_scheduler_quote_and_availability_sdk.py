"""SDK tests for Decision 2A (`ENG-10626`): `scheduler_quote` & `compute_availability` with `--zone` defaults."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from fwdi.client import AsyncForwardClient, ForwardClient


def test_sync_scheduler_quote_and_compute_availability_default_global() -> None:
    captured: list[tuple[str, str, dict[str, Any]]] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path == "/v1/scheduler/quote":
            body = json.loads(request.content.decode("utf-8"))
            captured.append((request.method, request.url.path, body))
            return httpx.Response(
                200,
                json={
                    "placed": True,
                    "placement_zone": body["placement"]["zone"],
                    "applied_objective": body["objective"],
                    "schedulerCapabilitySummary": {
                        "effectiveScope": body["placement"]["zone"],
                        "appliedObjective": body["objective"],
                        "availabilityState": "available",
                    },
                },
            )
        if request.method == "GET" and request.url.path == "/v1/compute/availability":
            params = dict(request.url.params)
            captured.append((request.method, request.url.path, params))
            return httpx.Response(
                200,
                json={
                    "sku_id": params["sku_id"],
                    "placement_zone": params["placement_zone"],
                    "reserves_hardware": False,
                    "available": True,
                },
            )
        raise AssertionError(f"Unexpected request: {request.method} {request.url}")

    transport = httpx.MockTransport(_handler)
    client = ForwardClient(api_key="fwdi_test_key", grid_base_url="https://grid.example.test")
    client._grid_client = httpx.Client(base_url="https://grid.example.test", transport=transport)

    q = client.scheduler_quote(sku_id="h100")
    assert q["placed"] is True
    assert captured[0][2]["placement"] == {"zone": "global", "cloud": "any"}
    assert captured[0][2]["objective"] == "lowest_cost_to_finish"

    q_eu = client.scheduler_quote(
        sku_id="h100",
        zone="eu",
        regions=["europe-west4"],
        cloud="gcp",
        objective="fastest_start",
        max_rtt_ms=25.0,
    )
    assert q_eu["placement_zone"] == "eu"
    assert captured[1][2]["placement"] == {"zone": "eu", "cloud": "gcp", "regions": ["europe-west4"]}
    assert captured[1][2]["max_rtt_ms"] == 25.0

    avail = client.compute_availability(sku_id="h100", zone="us", regions=["us-east-2"], max_rtt_ms=30.0)
    assert avail["available"] is True and avail["reserves_hardware"] is False
    assert captured[2][2]["placement_zone"] == "us"
    assert captured[2][2]["regions"] == "us-east-2"
    assert captured[2][2]["max_rtt_ms"] == "30.0"


@pytest.mark.asyncio
async def test_async_scheduler_quote_and_compute_availability_parity() -> None:
    def _handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/scheduler/quote":
            body = json.loads(request.content.decode("utf-8"))
            return httpx.Response(200, json={"placed": True, "placement_zone": body["placement"]["zone"]})
        if request.url.path == "/v1/compute/availability":
            return httpx.Response(200, json={"available": True, "reserves_hardware": False})
        raise AssertionError(f"Unexpected request: {request.method} {request.url}")

    transport = httpx.MockTransport(_handler)
    client = AsyncForwardClient(api_key="fwdi_test_key", grid_base_url="https://grid.example.test")
    client._grid_client = httpx.AsyncClient(base_url="https://grid.example.test", transport=transport)
    try:
        q = await client.scheduler_quote(sku_id="h100", objective="lowest_hourly_rate")
        assert q["placed"] is True and q["placement_zone"] == "global"
        a = await client.compute_availability(sku_id="h100")
        assert a["available"] is True and a["reserves_hardware"] is False
    finally:
        await client._grid_client.aclose()
