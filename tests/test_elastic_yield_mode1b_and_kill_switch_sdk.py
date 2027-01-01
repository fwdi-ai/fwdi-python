"""SDK unit tests for Elastic Yield Mode 1B scheduled idle windows & one-click kill switch."""

from __future__ import annotations

import inspect
import json
from typing import Any

import httpx
import pytest

from fwdi import (
    CONTRACT_SHA256,
    OPERATIONS,
    AsyncForwardClient,
    CreateScheduledIdleWindowRequest,
    ElasticYieldClusterPolicy,
    ElasticYieldKillSwitchReceipt,
    ElasticYieldReclaimReceipt,
    ForwardClient,
    ListScheduledIdleWindowsResponse,
    ScheduledIdleWindow,
    UpdateElasticYieldPolicyRequest,
)
from fwdi._generated.catalog import OPERATIONS_BY_SNAKE_ID

_MODE1B_AND_KILL_SWITCH_OPS: dict[str, tuple[str, str]] = {
    "list_elastic_yield_scheduled_windows": (
        "GET",
        "/v1/exchange/elastic-yield/clusters/{cluster_id}/windows",
    ),
    "create_elastic_yield_scheduled_window": (
        "POST",
        "/v1/exchange/elastic-yield/clusters/{cluster_id}/windows",
    ),
    "cancel_elastic_yield_scheduled_window": (
        "DELETE",
        "/v1/exchange/elastic-yield/clusters/{cluster_id}/windows/{window_id}",
    ),
    "trigger_elastic_yield_cluster_kill_switch": (
        "POST",
        "/v1/exchange/elastic-yield/clusters/{cluster_id}/kill-switch",
    ),
}


def _sample_window(*, window_id: str = "eyw_01demo", status: str = "scheduled") -> dict[str, Any]:
    return {
        "windowId": window_id,
        "clusterId": "clu_p0a_01",
        "tenantId": "org_demo",
        "clusterTier": "p0a_dedicated",
        "lendingMode": "mode_1b_scheduled_window",
        "startAt": "2027-01-03T00:00:00Z",
        "endAt": "2027-01-04T00:00:00Z",
        "preReturnDrainAt": "2027-01-03T23:00:00Z",
        "preReturnBufferSeconds": 3600,
        "gpuCount": 16,
        "skuId": "b200",
        "nodeIds": ["node-001", "node-002"],
        "clearingRateMultiplier": 2.0,
        "admittedWorkloadIds": [],
        "status": status,
        "scrubAttested": status in {"returned", "cancelled"},
        "notes": "weekend idle window",
        "createdAt": "2026-12-31T12:00:00Z",
        "updatedAt": "2026-12-31T12:00:00Z",
    }


def _sample_kill_switch_receipt() -> dict[str, Any]:
    return {
        "clusterId": "clu_p0a_01",
        "tenantId": "org_demo",
        "elasticYieldDisabled": True,
        "lendingLimitSetTo": 0,
        "cancelledWindowIds": ["eyw_01demo"],
        "cooldownAppliedNodes": ["node-001", "node-002"],
        "killSwitchActivatedAt": "2026-12-31T15:00:00Z",
        "reclaimReceipt": {
            "reclaimId": "rec_01ks",
            "clusterId": "clu_p0a_01",
            "evictedP3Pods": 4,
            "reclaimDurationMs": 1820,
            "slaMet": True,
            "hbmZeroed": True,
            "localNvmeScrubbed": True,
            "lendingMode": "mode_1b_scheduled_window",
            "minOwnerCooldownSeconds": 900,
            "cooldownAppliedNodes": ["node-001", "node-002"],
            "completedAt": "2026-12-31T15:00:02Z",
        },
    }


def _sample_policy() -> dict[str, Any]:
    return {
        "clusterId": "clu_p0a_01",
        "tenantId": "org_demo",
        "clusterTier": "p0a_dedicated",
        "defaultLendingMode": "mode_1a_dynamic",
        "elasticYieldEnabled": True,
        "lendingLimit": 16,
        "floorRateUsdPerGpuHour": 2.25,
        "minOwnerCooldownSeconds": 1800,
        "killSwitchActive": False,
        "ownerRevenueShare": 0.85,
        "reclaimSlaSeconds": 5,
        "updatedAt": "2026-12-31T12:00:00Z",
    }


def _build_mock_handler(
    captured: list[tuple[str, str, dict[str, Any] | None, str | None]],
) -> Any:
    def _handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        idem = request.headers.get("Idempotency-Key")
        captured.append((request.method, request.url.path, body, idem))

        if request.method == "GET" and request.url.path == "/v1/exchange/elastic-yield/clusters/clu_p0a_01/windows":
            return httpx.Response(200, json={"windows": [_sample_window()]})
        if request.method == "POST" and request.url.path == "/v1/exchange/elastic-yield/clusters/clu_p0a_01/windows":
            return httpx.Response(200, json=_sample_window())
        if (
            request.method == "DELETE"
            and request.url.path == "/v1/exchange/elastic-yield/clusters/clu_p0a_01/windows/eyw_01demo"
        ):
            return httpx.Response(200, json=_sample_window(status="cancelled"))
        if (
            request.method == "POST"
            and request.url.path == "/v1/exchange/elastic-yield/clusters/clu_p0a_01/kill-switch"
        ):
            return httpx.Response(200, json=_sample_kill_switch_receipt())
        if request.method == "PUT" and request.url.path == "/v1/exchange/elastic-yield/clusters/clu_p0a_01":
            return httpx.Response(200, json=_sample_policy())
        if request.method == "POST" and request.url.path == "/v1/exchange/elastic-yield/clusters/clu_p0a_01/reclaim":
            return httpx.Response(200, json=_sample_kill_switch_receipt()["reclaimReceipt"])
        raise AssertionError(f"Unexpected request: {request.method} {request.url}")

    return _handler


def test_catalog_and_client_exposure_for_596_operations_and_mode1b_methods() -> None:
    assert len(OPERATIONS) == 596
    assert CONTRACT_SHA256.startswith("a220a65b3b25aede")

    for snake_id, (expected_method, expected_path) in _MODE1B_AND_KILL_SWITCH_OPS.items():
        op = OPERATIONS_BY_SNAKE_ID[snake_id]
        assert op["method"] == expected_method
        assert op["path"] == expected_path
        assert op["hostKind"] == "grid"

        # Generated op_* methods exist on both sync and async clients.
        gen_name = f"op_{snake_id}"
        assert callable(getattr(ForwardClient, gen_name))
        assert inspect.iscoroutinefunction(getattr(AsyncForwardClient, gen_name))

        # High-level client wrappers exist on both sync and async clients with matching signatures.
        sync_fn = getattr(ForwardClient, snake_id)
        async_fn = getattr(AsyncForwardClient, snake_id)
        assert callable(sync_fn)
        assert inspect.iscoroutinefunction(async_fn)
        assert list(inspect.signature(sync_fn).parameters) == list(inspect.signature(async_fn).parameters)


def test_sync_elastic_yield_mode1b_and_kill_switch_serialization_and_dispatch() -> None:
    captured: list[tuple[str, str, dict[str, Any] | None, str | None]] = []
    transport = httpx.MockTransport(_build_mock_handler(captured))

    with ForwardClient(
        api_key="fwdi_test_key",
        grid_base_url="https://bff.test.fwdi.ai",
        grid_transport=transport,
    ) as client:
        # 1. Create scheduled idle window using typed Pydantic model (serializes cleanly to camelCase wire JSON)
        req_model = CreateScheduledIdleWindowRequest(
            startAt="2027-01-03T00:00:00Z",
            endAt="2027-01-04T00:00:00Z",
            gpuCount=16,
            skuId="b200",
            clusterTier="p0a_dedicated",
            explicitContractualOptIn=True,
            nodeIds=["node-001", "node-002"],
            preReturnBufferSeconds=3600,
            notes="weekend idle window",
        )
        # Also verify snake_case population works via populate_by_name=True.
        req_from_snake = CreateScheduledIdleWindowRequest.model_validate(
            {
                "start_at": "2027-01-03T00:00:00Z",
                "end_at": "2027-01-04T00:00:00Z",
                "gpu_count": 16,
                "sku_id": "b200",
                "cluster_tier": "p0a_dedicated",
                "explicit_contractual_opt_in": True,
                "node_ids": ["node-001", "node-002"],
                "pre_return_buffer_seconds": 3600,
                "notes": "weekend idle window",
            }
        )
        assert req_from_snake.model_dump(by_alias=True, exclude_none=True) == req_model.model_dump(
            by_alias=True, exclude_none=True
        )
        created_raw = client.create_elastic_yield_scheduled_window(
            "clu_p0a_01",
            req_model,
            idempotency_key="idem-win-create-1",
        )
        created = ScheduledIdleWindow.model_validate(created_raw)
        assert created.window_id == "eyw_01demo"
        assert created.lending_mode == "mode_1b_scheduled_window"
        assert created.clearing_rate_multiplier == 2.0
        assert created.pre_return_buffer_seconds == 3600
        assert created.status == "scheduled"

        # 2. List scheduled idle windows
        listed_raw = client.list_elastic_yield_scheduled_windows("clu_p0a_01")
        listed = ListScheduledIdleWindowsResponse.model_validate(listed_raw)
        assert listed.windows is not None and len(listed.windows) == 1
        assert ScheduledIdleWindow.model_validate(listed.windows[0]).window_id == "eyw_01demo"

        # 3. Cancel scheduled idle window
        cancelled_raw = client.cancel_elastic_yield_scheduled_window(
            "clu_p0a_01",
            "eyw_01demo",
            idempotency_key="idem-win-cancel-1",
        )
        cancelled = ScheduledIdleWindow.model_validate(cancelled_raw)
        assert cancelled.status == "cancelled"
        assert cancelled.scrub_attested is True

        # 4. Trigger one-click cluster kill switch
        ks_raw = client.trigger_elastic_yield_cluster_kill_switch(
            "clu_p0a_01",
            idempotency_key="idem-ks-1",
        )
        ks = ElasticYieldKillSwitchReceipt.model_validate(ks_raw)
        assert ks.cluster_id == "clu_p0a_01"
        assert ks.elastic_yield_disabled is True
        assert ks.lending_limit_set_to == 0
        assert ks.cancelled_window_ids == ["eyw_01demo"]
        assert ks.cooldown_applied_nodes == ["node-001", "node-002"]
        reclaim = ElasticYieldReclaimReceipt.model_validate(ks.reclaim_receipt)
        assert reclaim.reclaim_id == "rec_01ks"
        assert reclaim.min_owner_cooldown_seconds == 900
        assert reclaim.sla_met is True

        # 5. Update policy with typed model (including min_owner_cooldown_seconds) & reclaim with idempotency_key
        pol_raw = client.update_elastic_yield_policy(
            "clu_p0a_01",
            UpdateElasticYieldPolicyRequest(
                elasticYieldEnabled=True,
                lendingLimit=16,
                floorRateUsdPerGpuHour=2.25,
                minOwnerCooldownSeconds=1800,
                explicitContractualOptIn=True,
            ),
        )
        pol = ElasticYieldClusterPolicy.model_validate(pol_raw)
        assert pol.min_owner_cooldown_seconds == 1800
        assert pol.kill_switch_active is False
        assert pol.default_lending_mode == "mode_1a_dynamic"

        reclaim_direct = ElasticYieldReclaimReceipt.model_validate(
            client.reclaim_elastic_yield_cluster("clu_p0a_01", idempotency_key="idem-reclaim-1")
        )
        assert reclaim_direct.evicted_p3_pods == 4

        # 6. Generated op_* methods dispatch identically
        op_created = client.op_create_elastic_yield_scheduled_window(
            "clu_p0a_01",
            body=req_model.model_dump(by_alias=True, exclude_none=True),
            idempotency_key="idem-op-create",
        )
        assert op_created["windowId"] == "eyw_01demo"
        assert len(client.op_list_elastic_yield_scheduled_windows("clu_p0a_01")["windows"]) == 1
        assert client.op_cancel_elastic_yield_scheduled_window("clu_p0a_01", "eyw_01demo")["status"] == "cancelled"
        assert (
            client.op_trigger_elastic_yield_cluster_kill_switch(
                "clu_p0a_01",
                idempotency_key="idem-op-ks",
            )["elasticYieldDisabled"]
            is True
        )

        # 7. Fail-closed path validation rejects traversal
        with pytest.raises(ValueError, match="INVALID_CLUSTER_ID"):
            client.list_elastic_yield_scheduled_windows("../escape")
        with pytest.raises(ValueError, match="INVALID_WINDOW_ID"):
            client.cancel_elastic_yield_scheduled_window("clu_p0a_01", "bad/window")

    # Verify serialized camelCase payload and Idempotency-Key forwarding
    create_call = captured[0]
    assert create_call[0] == "POST"
    assert create_call[1] == "/v1/exchange/elastic-yield/clusters/clu_p0a_01/windows"
    assert create_call[2] == {
        "clusterTier": "p0a_dedicated",
        "endAt": "2027-01-04T00:00:00Z",
        "explicitContractualOptIn": True,
        "gpuCount": 16,
        "nodeIds": ["node-001", "node-002"],
        "notes": "weekend idle window",
        "preReturnBufferSeconds": 3600,
        "skuId": "b200",
        "startAt": "2027-01-03T00:00:00Z",
    }
    assert create_call[3] == "idem-win-create-1"
    assert captured[2][3] == "idem-win-cancel-1"
    assert captured[3][3] == "idem-ks-1"
    assert captured[4][2] == {
        "elasticYieldEnabled": True,
        "explicitContractualOptIn": True,
        "floorRateUsdPerGpuHour": 2.25,
        "lendingLimit": 16,
        "minOwnerCooldownSeconds": 1800,
    }
    assert captured[5][3] == "idem-reclaim-1"


@pytest.mark.asyncio
async def test_async_elastic_yield_mode1b_and_kill_switch_serialization_and_dispatch() -> None:
    captured: list[tuple[str, str, dict[str, Any] | None, str | None]] = []
    transport = httpx.MockTransport(_build_mock_handler(captured))

    async with AsyncForwardClient(
        api_key="fwdi_test_key",
        grid_base_url="https://bff.test.fwdi.ai",
        grid_transport=transport,
    ) as client:
        req_model = CreateScheduledIdleWindowRequest(
            startAt="2027-01-03T00:00:00Z",
            endAt="2027-01-04T00:00:00Z",
            gpuCount=16,
            explicitContractualOptIn=True,
            preReturnBufferSeconds=3600,
        )
        created = ScheduledIdleWindow.model_validate(
            await client.create_elastic_yield_scheduled_window(
                "clu_p0a_01",
                req_model,
                idempotency_key="idem-async-create",
            )
        )
        assert created.window_id == "eyw_01demo"

        # Verify raw dict payload path also works cleanly on high-level wrapper
        created_dict = ScheduledIdleWindow.model_validate(
            await client.create_elastic_yield_scheduled_window(
                "clu_p0a_01",
                {"startAt": "2027-01-03T00:00:00Z", "endAt": "2027-01-04T00:00:00Z", "gpuCount": 16},
            )
        )
        assert created_dict.window_id == "eyw_01demo"

        listed = ListScheduledIdleWindowsResponse.model_validate(
            await client.list_elastic_yield_scheduled_windows("clu_p0a_01")
        )
        assert listed.windows is not None and len(listed.windows) == 1

        cancelled = ScheduledIdleWindow.model_validate(
            await client.cancel_elastic_yield_scheduled_window(
                "clu_p0a_01",
                "eyw_01demo",
                idempotency_key="idem-async-cancel",
            )
        )
        assert cancelled.status == "cancelled"

        ks = ElasticYieldKillSwitchReceipt.model_validate(
            await client.trigger_elastic_yield_cluster_kill_switch(
                "clu_p0a_01",
                idempotency_key="idem-async-ks",
            )
        )
        assert ks.elastic_yield_disabled is True
        assert ks.cancelled_window_ids == ["eyw_01demo"]

        pol_dict = ElasticYieldClusterPolicy.model_validate(
            await client.update_elastic_yield_policy(
                "clu_p0a_01",
                {"elasticYieldEnabled": True, "lendingLimit": 16, "minOwnerCooldownSeconds": 1800},
            )
        )
        assert pol_dict.min_owner_cooldown_seconds == 1800

        # Generated async op_* methods
        assert (
            await client.op_create_elastic_yield_scheduled_window(
                "clu_p0a_01",
                body={"startAt": "2027-01-03T00:00:00Z", "endAt": "2027-01-04T00:00:00Z", "gpuCount": 16},
                idempotency_key="idem-async-op-create",
            )
        )["windowId"] == "eyw_01demo"
        assert len((await client.op_list_elastic_yield_scheduled_windows("clu_p0a_01"))["windows"]) == 1
        assert (await client.op_cancel_elastic_yield_scheduled_window("clu_p0a_01", "eyw_01demo"))[
            "status"
        ] == "cancelled"
        assert (
            await client.op_trigger_elastic_yield_cluster_kill_switch("clu_p0a_01", idempotency_key="idem-async-op-ks")
        )["lendingLimitSetTo"] == 0

    assert [(m, p) for m, p, _, _ in captured[:5]] == [
        ("POST", "/v1/exchange/elastic-yield/clusters/clu_p0a_01/windows"),
        ("POST", "/v1/exchange/elastic-yield/clusters/clu_p0a_01/windows"),
        ("GET", "/v1/exchange/elastic-yield/clusters/clu_p0a_01/windows"),
        ("DELETE", "/v1/exchange/elastic-yield/clusters/clu_p0a_01/windows/eyw_01demo"),
        ("POST", "/v1/exchange/elastic-yield/clusters/clu_p0a_01/kill-switch"),
    ]
    assert captured[0][3] == "idem-async-create"
    assert captured[3][3] == "idem-async-cancel"
    assert captured[4][3] == "idem-async-ks"
