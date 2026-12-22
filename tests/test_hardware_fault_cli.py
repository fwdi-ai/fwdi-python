"""Tests for GPU hardware fault ledger, L2 drain approval, and remediation policy SDK/CLI (DAC-23/25 / ENG-9379)."""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
from pathlib import Path
from typing import Any

import httpx
import pytest

import fwdi.cluster_ops as cluster_ops_mod
from fwdi import (
    CUSTOMER_WORKFLOW_INVENTORY,
    AsyncForwardClient,
    CLIExitCode,
    ForwardClient,
    cli_main,
    run_cli,
    verify_docs_parity,
)
from fwdi.cli import _resolve_client, build_parser

# Purely synthetic fixture identifiers; exclusion/opt-in hash maps are monkeypatched per test
# so zero customer or account identifiers exist in OSS source or published sdists.
_EXCLUDED_SOVEREIGN_CLUSTER_ID = "sov-synthetic-cluster-01"
_EXCLUDED_SOVEREIGN_ACCOUNT_ID = "000111222333"
_OPT_IN_GATED_CLUSTER_ID = "optin-synthetic-cluster-01"


def test_sync_client_all_four_hardware_fault_and_remediation_endpoints() -> None:
    api_requests: list[str] = []
    grid_requests: list[tuple[str, bytes, dict[str, Any] | None, str | None]] = []

    def api_handler(request: httpx.Request) -> httpx.Response:
        api_requests.append(request.url.path)
        return httpx.Response(500)

    def grid_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        grid_requests.append((request.method, request.url.raw_path, body, request.headers.get("Idempotency-Key")))
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_gpu_01/hardware-faults":
            return httpx.Response(
                200,
                json={
                    "clusterId": "clu_gpu_01",
                    "incidents": [
                        {
                            "incidentId": "inc_xid79_01",
                            "nodeName": "gpu-node-03",
                            "bootId": "boot-epoch-77",
                            "status": request.url.params.get("status") or "awaiting_drain_approval",
                            "xidCode": 79,
                        }
                    ],
                    "count": 1,
                },
            )
        if (
            request.method == "POST"
            and request.url.path == "/v1/clusters/clu_gpu_01/hardware-faults/inc_xid79_01/approve-drain"
        ):
            return httpx.Response(
                200,
                json={
                    "incidentId": "inc_xid79_01",
                    "status": "drain_approved",
                    "bootId": body["bootId"] if isinstance(body, dict) else None,
                    "reason": body["reason"] if isinstance(body, dict) else None,
                },
            )
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_gpu_01/remediation-policy":
            return httpx.Response(
                200,
                json={
                    "clusterId": "clu_gpu_01",
                    "mode": "notify_only",
                    "fleetCircuitBreakerPct": 20.0,
                    "repeatFaultWindowHours": 72,
                    "repeatFaultMaxCount": 2,
                    "idleGraceSeconds": 60,
                    "customerOptInReceiptId": None,
                },
            )
        if request.method == "PUT" and request.url.path == "/v1/clusters/clu_gpu_01/remediation-policy":
            return httpx.Response(200, json={"clusterId": "clu_gpu_01", **(body or {})})
        return httpx.Response(404, json={"detail": "Cluster not found"})

    with ForwardClient(
        base_url="https://api.fwdi.ai",
        grid_base_url="https://bff.fwdi.ai",
        api_key="unit-test-sync-cred",
        org_id="org_gpu_ops",
        transport=httpx.MockTransport(api_handler),
        grid_transport=httpx.MockTransport(grid_handler),
    ) as client:
        default_list = client.list_hardware_faults("clu_gpu_01")
        assert default_list["count"] == 1
        assert default_list["incidents"][0]["incidentId"] == "inc_xid79_01"

        filtered_list = client.list_hardware_faults("clu_gpu_01", status="quarantined", limit=15)
        assert filtered_list["incidents"][0]["status"] == "quarantined"

        approved = client.approve_hardware_fault_drain(
            "clu_gpu_01",
            "inc_xid79_01",
            boot_id="boot-epoch-77",
            reason="checkpoint flushed safely",
            idempotency_key="idem-drain-01",
        )
        assert approved == {
            "incidentId": "inc_xid79_01",
            "status": "drain_approved",
            "bootId": "boot-epoch-77",
            "reason": "checkpoint flushed safely",
        }

        policy = client.get_remediation_policy("clu_gpu_01")
        assert policy["mode"] == "notify_only"
        assert policy["fleetCircuitBreakerPct"] == 20.0

        updated = client.update_remediation_policy(
            "clu_gpu_01",
            mode="quarantine_and_idle_reboot",
            fleet_circuit_breaker_pct=15.5,
            repeat_fault_window_hours=48,
            repeat_fault_max_count=3,
            idle_grace_seconds=90,
            customer_opt_in_receipt_id="rcpt_optin_2026_01",
            idempotency_key="idem-pol-01",
        )
        assert updated == {
            "clusterId": "clu_gpu_01",
            "mode": "quarantine_and_idle_reboot",
            "fleetCircuitBreakerPct": 15.5,
            "repeatFaultWindowHours": 48,
            "repeatFaultMaxCount": 3,
            "idleGraceSeconds": 90,
            "customerOptInReceiptId": "rcpt_optin_2026_01",
        }

    assert api_requests == []
    assert grid_requests == [
        ("GET", b"/v1/clusters/clu_gpu_01/hardware-faults?limit=50", None, None),
        ("GET", b"/v1/clusters/clu_gpu_01/hardware-faults?limit=15&status=quarantined", None, None),
        (
            "POST",
            b"/v1/clusters/clu_gpu_01/hardware-faults/inc_xid79_01/approve-drain",
            {"bootId": "boot-epoch-77", "reason": "checkpoint flushed safely"},
            "idem-drain-01",
        ),
        ("GET", b"/v1/clusters/clu_gpu_01/remediation-policy", None, None),
        (
            "PUT",
            b"/v1/clusters/clu_gpu_01/remediation-policy",
            {
                "mode": "quarantine_and_idle_reboot",
                "fleetCircuitBreakerPct": 15.5,
                "repeatFaultWindowHours": 48,
                "repeatFaultMaxCount": 3,
                "idleGraceSeconds": 90,
                "customerOptInReceiptId": "rcpt_optin_2026_01",
            },
            "idem-pol-01",
        ),
    ]


def test_async_client_all_four_hardware_fault_and_remediation_endpoints() -> None:
    api_requests: list[str] = []
    grid_requests: list[tuple[str, bytes, dict[str, Any] | None]] = []

    def api_handler(request: httpx.Request) -> httpx.Response:
        api_requests.append(request.url.path)
        return httpx.Response(500)

    def grid_handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        grid_requests.append((request.method, request.url.raw_path, body))
        return httpx.Response(200, json={"ok": True, "method": request.method, "body": body})

    async def _run() -> None:
        async with AsyncForwardClient(
            base_url="https://api.fwdi.ai",
            grid_base_url="https://bff.fwdi.ai",
            api_key="unit-test-async-cred",
            org_id="org_gpu_async",
            transport=httpx.MockTransport(api_handler),
            grid_transport=httpx.MockTransport(grid_handler),
        ) as client:
            r1 = await client.list_hardware_faults("clu_async_01", status="open", limit=25)
            assert r1["ok"] is True
            r2 = await client.approve_hardware_fault_drain("clu_async_01", "inc_a1", boot_id="boot-99")
            assert r2["body"] == {"bootId": "boot-99", "reason": ""}
            r3 = await client.get_remediation_policy("clu_async_01")
            assert r3["ok"] is True
            r4 = await client.update_remediation_policy("clu_async_01", mode="notify_only")
            assert r4["body"] == {
                "mode": "notify_only",
                "fleetCircuitBreakerPct": 20.0,
                "repeatFaultWindowHours": 72,
                "repeatFaultMaxCount": 2,
                "idleGraceSeconds": 60,
                "customerOptInReceiptId": None,
            }

    asyncio.run(_run())
    assert api_requests == []
    assert [raw for _m, raw, _b in grid_requests] == [
        b"/v1/clusters/clu_async_01/hardware-faults?limit=25&status=open",
        b"/v1/clusters/clu_async_01/hardware-faults/inc_a1/approve-drain",
        b"/v1/clusters/clu_async_01/remediation-policy",
        b"/v1/clusters/clu_async_01/remediation-policy",
    ]


def test_url_path_escaping_for_cluster_id_and_incident_id_across_all_endpoints() -> None:
    raw_paths: list[tuple[str, bytes]] = []

    def grid_handler(request: httpx.Request) -> httpx.Response:
        raw_paths.append((request.method, request.url.raw_path))
        return httpx.Response(200, json={"ok": True})

    tricky_cluster = "org/cluster:us-west 01?inject=1#frag"
    tricky_incident = "inc/2026:xid79?force=true#top"
    expected_cluster = "org%2Fcluster%3Aus-west%2001%3Finject%3D1%23frag"
    expected_incident = "inc%2F2026%3Axid79%3Fforce%3Dtrue%23top"

    with ForwardClient(
        base_url="https://api.fwdi.ai",
        grid_base_url="https://bff.fwdi.ai",
        api_key="unit-test-escape-cred",
        grid_transport=httpx.MockTransport(grid_handler),
    ) as client:
        client.list_hardware_faults(tricky_cluster, status="open", limit=10)
        client.approve_hardware_fault_drain(tricky_cluster, tricky_incident, boot_id="boot-01", reason="ok")
        client.get_remediation_policy(tricky_cluster)
        client.update_remediation_policy(tricky_cluster, mode="notify_only")

    assert raw_paths == [
        ("GET", f"/v1/clusters/{expected_cluster}/hardware-faults?limit=10&status=open".encode("ascii")),
        (
            "POST",
            f"/v1/clusters/{expected_cluster}/hardware-faults/{expected_incident}/approve-drain".encode("ascii"),
        ),
        ("GET", f"/v1/clusters/{expected_cluster}/remediation-policy".encode("ascii")),
        ("PUT", f"/v1/clusters/{expected_cluster}/remediation-policy".encode("ascii")),
    ]


@pytest.mark.parametrize(
    "excluded_cluster_id",
    [
        _EXCLUDED_SOVEREIGN_CLUSTER_ID,
        _EXCLUDED_SOVEREIGN_CLUSTER_ID.upper(),
        _EXCLUDED_SOVEREIGN_CLUSTER_ID.replace("-", "_"),
        f"prod-{_EXCLUDED_SOVEREIGN_CLUSTER_ID}-gpu",
        f"{_EXCLUDED_SOVEREIGN_CLUSTER_ID.replace('-', '%2d')}",
        _EXCLUDED_SOVEREIGN_ACCOUNT_ID,
        f"aws:{_EXCLUDED_SOVEREIGN_ACCOUNT_ID}:cluster-01",
        f"arn:aws:eks:us-east-1:{_EXCLUDED_SOVEREIGN_ACCOUNT_ID}:cluster/gpu",
    ],
)
def test_fail_closed_sovereign_cluster_and_account_rejection_sync_async_and_cli(
    excluded_cluster_id: str,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    synthetic_sovereign_hashes: dict[int, frozenset[str]] = {
        len(_EXCLUDED_SOVEREIGN_CLUSTER_ID): frozenset(
            {hashlib.sha256(_EXCLUDED_SOVEREIGN_CLUSTER_ID.encode("utf-8")).hexdigest()}
        ),
        len(_EXCLUDED_SOVEREIGN_ACCOUNT_ID): frozenset(
            {hashlib.sha256(_EXCLUDED_SOVEREIGN_ACCOUNT_ID.encode("utf-8")).hexdigest()}
        ),
    }
    monkeypatch.setattr(cluster_ops_mod, "_EXCLUDED_SOVEREIGN_TOKEN_SHA256", synthetic_sovereign_hashes)
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(f"{request.method} {request.url.path}")
        return httpx.Response(200, json={"ok": True})

    with ForwardClient(
        base_url="https://api.fwdi.ai",
        grid_base_url="https://bff.fwdi.ai",
        api_key="unit-test-sovereign-cred",
        transport=httpx.MockTransport(handler),
    ) as client:
        with pytest.raises(ValueError, match="SOVEREIGN_ACCOUNT_EXCLUDED"):
            client.list_hardware_faults(excluded_cluster_id)
        with pytest.raises(ValueError, match="SOVEREIGN_ACCOUNT_EXCLUDED"):
            client.approve_hardware_fault_drain(excluded_cluster_id, "inc_01", boot_id="boot-1")
        with pytest.raises(ValueError, match="SOVEREIGN_ACCOUNT_EXCLUDED"):
            client.get_remediation_policy(excluded_cluster_id)
        with pytest.raises(ValueError, match="SOVEREIGN_ACCOUNT_EXCLUDED"):
            client.update_remediation_policy(excluded_cluster_id, mode="notify_only")

        for argv in (
            ["clusters", "hardware-faults", excluded_cluster_id, "--output", "json"],
            ["clusters", "approve-drain", excluded_cluster_id, "inc_01", "--boot-id", "boot-1", "--output", "json"],
            ["clusters", "remediation-policy", excluded_cluster_id, "--output", "json"],
            [
                "clusters",
                "remediation-policy",
                excluded_cluster_id,
                "--mode",
                "notify_only",
                "--output",
                "json",
            ],
        ):
            rc = cli_main(argv, client_override=client)
            assert rc == int(CLIExitCode.USAGE)
            captured = capsys.readouterr()
            assert captured.out == ""
            err_doc = json.loads(captured.err)
            assert "SOVEREIGN_ACCOUNT_EXCLUDED" in err_doc["errorDetail"]["message"]

    async def _run_async() -> None:
        async with AsyncForwardClient(
            base_url="https://api.fwdi.ai",
            grid_base_url="https://bff.fwdi.ai",
            api_key="unit-test-sovereign-async",
            transport=httpx.MockTransport(handler),
        ) as async_client:
            with pytest.raises(ValueError, match="SOVEREIGN_ACCOUNT_EXCLUDED"):
                await async_client.list_hardware_faults(excluded_cluster_id)
            with pytest.raises(ValueError, match="SOVEREIGN_ACCOUNT_EXCLUDED"):
                await async_client.approve_hardware_fault_drain(excluded_cluster_id, "inc_01", boot_id="boot-1")
            with pytest.raises(ValueError, match="SOVEREIGN_ACCOUNT_EXCLUDED"):
                await async_client.get_remediation_policy(excluded_cluster_id)
            with pytest.raises(ValueError, match="SOVEREIGN_ACCOUNT_EXCLUDED"):
                await async_client.update_remediation_policy(excluded_cluster_id, mode="notify_only")

    asyncio.run(_run_async())
    assert seen == []


def test_fail_closed_opt_in_gated_cluster_remediation_policy_validation(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    synthetic_opt_in_hashes: dict[int, frozenset[str]] = {
        len(_OPT_IN_GATED_CLUSTER_ID): frozenset(
            {hashlib.sha256(_OPT_IN_GATED_CLUSTER_ID.encode("utf-8")).hexdigest()}
        ),
    }
    monkeypatch.setattr(cluster_ops_mod, "_OPT_IN_REQUIRED_CLUSTER_SHA256", synthetic_opt_in_hashes)
    calls: list[tuple[str, bytes, dict[str, Any] | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        calls.append((request.method, request.url.raw_path, body))
        return httpx.Response(200, json={"clusterId": _OPT_IN_GATED_CLUSTER_ID, **(body or {})})

    gated_variants = (
        _OPT_IN_GATED_CLUSTER_ID,
        _OPT_IN_GATED_CLUSTER_ID.upper(),
        _OPT_IN_GATED_CLUSTER_ID.replace("-", "_"),
        f"{_OPT_IN_GATED_CLUSTER_ID}-us-west",
    )

    with ForwardClient(
        base_url="https://api.fwdi.ai",
        grid_base_url="https://bff.fwdi.ai",
        api_key="unit-test-optin-cred",
        transport=httpx.MockTransport(handler),
    ) as client:
        # Leaving notify_only without an opt-in receipt MUST fail closed with zero HTTP calls.
        for cluster_variant in gated_variants:
            for missing_receipt in (None, "", "   "):
                with pytest.raises(ValueError, match="CUSTOMER_OPT_IN_RECEIPT_REQUIRED"):
                    client.update_remediation_policy(
                        cluster_variant,
                        mode="quarantine_and_idle_reboot",
                        customer_opt_in_receipt_id=missing_receipt,
                    )

        # CLI also fails closed with exit code 2 (USAGE) when --opt-in-receipt is absent.
        rc_denied = cli_main(
            [
                "clusters",
                "remediation-policy",
                _OPT_IN_GATED_CLUSTER_ID,
                "--mode",
                "quarantine_and_idle_reboot",
                "--output",
                "json",
            ],
            client_override=client,
        )
        assert rc_denied == int(CLIExitCode.USAGE)
        err_doc = json.loads(capsys.readouterr().err)
        assert "CUSTOMER_OPT_IN_RECEIPT_REQUIRED" in err_doc["errorDetail"]["message"]
        assert calls == []

        # Staying in notify_only, reading ledger/policy, and approving L2 drain are all allowed.
        client.list_hardware_faults(_OPT_IN_GATED_CLUSTER_ID)
        client.get_remediation_policy(_OPT_IN_GATED_CLUSTER_ID)
        client.approve_hardware_fault_drain(_OPT_IN_GATED_CLUSTER_ID, "inc_01", boot_id="boot-optin-01")
        stay_notify = client.update_remediation_policy(_OPT_IN_GATED_CLUSTER_ID, mode="notify_only")
        assert stay_notify["mode"] == "notify_only"
        assert stay_notify["customerOptInReceiptId"] is None

        # Leaving notify_only WITH a valid customer_opt_in_receipt_id succeeds via SDK and CLI.
        opted_in = client.update_remediation_policy(
            _OPT_IN_GATED_CLUSTER_ID,
            mode="quarantine_and_idle_reboot",
            customer_opt_in_receipt_id="optin_receipt_2026_12",
        )
        assert opted_in["mode"] == "quarantine_and_idle_reboot"
        assert opted_in["customerOptInReceiptId"] == "optin_receipt_2026_12"

        rc_ok = cli_main(
            [
                "clusters",
                "remediation-policy",
                _OPT_IN_GATED_CLUSTER_ID,
                "--mode",
                "quarantine_and_idle_reboot",
                "--opt-in-receipt",
                "optin_cli_receipt_99",
                "--output",
                "json",
            ],
            client_override=client,
        )
        assert rc_ok == int(CLIExitCode.OK)
        cli_out = json.loads(capsys.readouterr().out)
        assert cli_out["customerOptInReceiptId"] == "optin_cli_receipt_99"

    async def _run_async_denied() -> None:
        async with AsyncForwardClient(
            base_url="https://api.fwdi.ai",
            grid_base_url="https://bff.fwdi.ai",
            api_key="unit-test-optin-async",
            transport=httpx.MockTransport(handler),
        ) as async_client:
            with pytest.raises(ValueError, match="CUSTOMER_OPT_IN_RECEIPT_REQUIRED"):
                await async_client.update_remediation_policy(
                    _OPT_IN_GATED_CLUSTER_ID,
                    mode="quarantine_and_idle_reboot",
                )

    calls_before_async_denial = len(calls)
    asyncio.run(_run_async_denied())
    assert len(calls) == calls_before_async_denial


def test_fail_closed_empty_and_invalid_input_validation_emits_zero_http_requests() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(f"{request.method} {request.url.path}")
        return httpx.Response(200, json={"ok": True})

    with ForwardClient(
        base_url="https://api.fwdi.ai",
        grid_base_url="https://bff.fwdi.ai",
        api_key="unit-test-invalid-cred",
        transport=httpx.MockTransport(handler),
    ) as client:
        for bad_cluster in ("", "   ", "\t\n", ".", "..", "clu\r\n1", "clu\x001", "a" * 257):
            with pytest.raises(ValueError, match="INVALID_CLUSTER_ID"):
                client.list_hardware_faults(bad_cluster)
            with pytest.raises(ValueError, match="INVALID_CLUSTER_ID"):
                client.approve_hardware_fault_drain(bad_cluster, "inc_01", boot_id="boot-1")
            with pytest.raises(ValueError, match="INVALID_CLUSTER_ID"):
                client.get_remediation_policy(bad_cluster)
            with pytest.raises(ValueError, match="INVALID_CLUSTER_ID"):
                client.update_remediation_policy(bad_cluster, mode="notify_only")

        for bad_incident in ("", "   ", "\t", ".", "..", "inc\n1", "inc\x001", "b" * 257):
            with pytest.raises(ValueError, match="INVALID_INCIDENT_ID"):
                client.approve_hardware_fault_drain("clu_01", bad_incident, boot_id="boot-1")

        for bad_boot in ("", "   ", "\n", "boot\r\n1", "boot\x001"):
            with pytest.raises(ValueError, match="INVALID_BOOT_ID"):
                client.approve_hardware_fault_drain("clu_01", "inc_01", boot_id=bad_boot)

        with pytest.raises(ValueError, match="INVALID_REASON"):
            client.approve_hardware_fault_drain("clu_01", "inc_01", boot_id="boot-1", reason="bad\nreason")

        for bad_limit in (0, -1, True):
            with pytest.raises(ValueError, match="INVALID_LIMIT"):
                client.list_hardware_faults("clu_01", limit=bad_limit)

        for bad_status in ("", "   ", "open\nclosed"):
            with pytest.raises(ValueError, match="INVALID_HARDWARE_FAULT_STATUS"):
                client.list_hardware_faults("clu_01", status=bad_status)

        with pytest.raises(ValueError, match="INVALID_REMEDIATION_MODE"):
            client.update_remediation_policy("clu_01", mode="auto_reboot")  # type: ignore[arg-type]

        for bad_pct in (0.0, -5.0, 100.1, math.nan, math.inf, True):
            with pytest.raises(ValueError, match="INVALID_FLEET_CIRCUIT_BREAKER_PCT"):
                client.update_remediation_policy("clu_01", mode="notify_only", fleet_circuit_breaker_pct=bad_pct)

        for bad_window in (0, -10, False):
            with pytest.raises(ValueError, match="INVALID_REPEAT_FAULT_WINDOW_HOURS"):
                client.update_remediation_policy("clu_01", mode="notify_only", repeat_fault_window_hours=bad_window)

        for bad_count in (0, -1, True):
            with pytest.raises(ValueError, match="INVALID_REPEAT_FAULT_MAX_COUNT"):
                client.update_remediation_policy("clu_01", mode="notify_only", repeat_fault_max_count=bad_count)

        for bad_grace in (-1, -60, False):
            with pytest.raises(ValueError, match="INVALID_IDLE_GRACE_SECONDS"):
                client.update_remediation_policy("clu_01", mode="notify_only", idle_grace_seconds=bad_grace)

        with pytest.raises(ValueError, match="INVALID_OPT_IN_RECEIPT_ID"):
            client.update_remediation_policy(
                "clu_01",
                mode="notify_only",
                customer_opt_in_receipt_id="rcpt\r\nbad",
            )

    assert seen == []


def test_cli_hardware_faults_approve_drain_and_remediation_policy_outputs(
    capsys: pytest.CaptureFixture[str],
) -> None:
    calls: list[tuple[str, bytes, dict[str, Any] | None, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        calls.append((request.method, request.url.raw_path, body, request.headers.get("Idempotency-Key")))
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_cli_01/hardware-faults":
            return httpx.Response(
                200,
                json={
                    "incidents": [
                        {
                            "incidentId": "inc_gpu_42",
                            "nodeName": "gpu-h200-02",
                            "status": "awaiting_drain_approval",
                            "bootId": "boot-42",
                        }
                    ]
                },
            )
        if (
            request.method == "POST"
            and request.url.path == "/v1/clusters/clu_cli_01/hardware-faults/inc_gpu_42/approve-drain"
        ):
            return httpx.Response(
                200,
                json={"incidentId": "inc_gpu_42", "status": "drain_approved", **(body or {})},
            )
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_cli_01/remediation-policy":
            return httpx.Response(
                200,
                json={
                    "clusterId": "clu_cli_01",
                    "mode": "notify_only",
                    "fleetCircuitBreakerPct": 20.0,
                    "repeatFaultWindowHours": 72,
                    "repeatFaultMaxCount": 2,
                    "idleGraceSeconds": 60,
                    "customerOptInReceiptId": None,
                },
            )
        if request.method == "PUT" and request.url.path == "/v1/clusters/clu_cli_01/remediation-policy":
            return httpx.Response(200, json={"clusterId": "clu_cli_01", **(body or {})})
        return httpx.Response(404, json={"detail": "Cluster not found"})

    with ForwardClient(
        base_url="https://api.fwdi.ai",
        grid_base_url="https://bff.fwdi.ai",
        api_key="unit-test-cli-cred",
        transport=httpx.MockTransport(handler),
    ) as client:
        # 1. hardware-faults JSON & table output
        rc_hf = cli_main(
            [
                "clusters",
                "hardware-faults",
                "clu_cli_01",
                "--status",
                "awaiting_drain_approval",
                "--limit",
                "10",
                "--output",
                "json",
            ],
            client_override=client,
        )
        assert rc_hf == int(CLIExitCode.OK)
        out_hf = capsys.readouterr()
        assert out_hf.err == ""
        parsed_hf = json.loads(out_hf.out)
        assert parsed_hf["incidents"][0]["incidentId"] == "inc_gpu_42"

        rc_tbl = cli_main(
            ["clusters", "hardware-faults", "clu_cli_01", "--output", "table"],
            client_override=client,
        )
        assert rc_tbl == int(CLIExitCode.OK)
        tbl_out = capsys.readouterr().out
        assert "inc_gpu_42" in tbl_out and "gpu-h200-02" in tbl_out

        # 2. approve-drain with --boot-id, --reason, and --idempotency-key
        rc_ad = cli_main(
            [
                "--idempotency-key",
                "idem-cli-drain-42",
                "clusters",
                "approve-drain",
                "clu_cli_01",
                "inc_gpu_42",
                "--boot-id",
                "boot-42",
                "--reason",
                "training job checkpointed",
                "--output",
                "json",
            ],
            client_override=client,
        )
        assert rc_ad == int(CLIExitCode.OK)
        parsed_ad = json.loads(capsys.readouterr().out)
        assert parsed_ad == {
            "incidentId": "inc_gpu_42",
            "status": "drain_approved",
            "bootId": "boot-42",
            "reason": "training job checkpointed",
        }

        # Missing required --boot-id fails with USAGE exit code 2
        rc_missing_boot = cli_main(
            ["clusters", "approve-drain", "clu_cli_01", "inc_gpu_42"],
            client_override=client,
        )
        assert rc_missing_boot == int(CLIExitCode.USAGE)
        capsys.readouterr()

        # 3. remediation-policy GET (when --mode omitted)
        rc_rp_get = cli_main(
            ["clusters", "remediation-policy", "clu_cli_01", "--output", "json"],
            client_override=client,
        )
        assert rc_rp_get == int(CLIExitCode.OK)
        parsed_rp_get = json.loads(capsys.readouterr().out)
        assert parsed_rp_get["mode"] == "notify_only"

        # 4. remediation-policy fails closed if mutation flags are given without --mode
        calls_before_bad_rp = len(calls)
        rc_rp_no_mode = cli_main(
            [
                "clusters",
                "remediation-policy",
                "clu_cli_01",
                "--opt-in-receipt",
                "rcpt_orphan_01",
                "--output",
                "json",
            ],
            client_override=client,
        )
        assert rc_rp_no_mode == int(CLIExitCode.USAGE)
        err_rp = json.loads(capsys.readouterr().err)
        assert "MODE_REQUIRED_FOR_POLICY_UPDATE" in err_rp["errorDetail"]["message"]
        assert len(calls) == calls_before_bad_rp

        # 5. remediation-policy PUT (when --mode supplied)
        rc_rp_put = cli_main(
            [
                "--idempotency-key",
                "idem-cli-pol-42",
                "clusters",
                "remediation-policy",
                "clu_cli_01",
                "--mode",
                "quarantine_and_idle_reboot",
                "--opt-in-receipt",
                "rcpt_42",
                "--fleet-circuit-breaker-pct",
                "10.0",
                "--repeat-fault-window-hours",
                "24",
                "--repeat-fault-max-count",
                "3",
                "--idle-grace-seconds",
                "0",
                "--output",
                "json",
            ],
            client_override=client,
        )
        assert rc_rp_put == int(CLIExitCode.OK)
        parsed_rp_put = json.loads(capsys.readouterr().out)
        assert parsed_rp_put == {
            "clusterId": "clu_cli_01",
            "mode": "quarantine_and_idle_reboot",
            "fleetCircuitBreakerPct": 10.0,
            "repeatFaultWindowHours": 24,
            "repeatFaultMaxCount": 3,
            "idleGraceSeconds": 0,
            "customerOptInReceiptId": "rcpt_42",
        }

        # Direct run_cli helper works seamlessly
        direct = run_cli(["clusters", "remediation-policy", "clu_cli_01"], client_override=client)
        assert direct["mode"] == "notify_only"

    assert calls == [
        ("GET", b"/v1/clusters/clu_cli_01/hardware-faults?limit=10&status=awaiting_drain_approval", None, None),
        ("GET", b"/v1/clusters/clu_cli_01/hardware-faults?limit=50", None, None),
        (
            "POST",
            b"/v1/clusters/clu_cli_01/hardware-faults/inc_gpu_42/approve-drain",
            {"bootId": "boot-42", "reason": "training job checkpointed"},
            "idem-cli-drain-42",
        ),
        ("GET", b"/v1/clusters/clu_cli_01/remediation-policy", None, None),
        (
            "PUT",
            b"/v1/clusters/clu_cli_01/remediation-policy",
            {
                "mode": "quarantine_and_idle_reboot",
                "fleetCircuitBreakerPct": 10.0,
                "repeatFaultWindowHours": 24,
                "repeatFaultMaxCount": 3,
                "idleGraceSeconds": 0,
                "customerOptInReceiptId": "rcpt_42",
            },
            "idem-cli-pol-42",
        ),
        ("GET", b"/v1/clusters/clu_cli_01/remediation-policy", None, None),
    ]


@pytest.mark.parametrize(
    ("status_code", "body", "expected_exit", "expected_code"),
    [
        (
            403,
            {"detail": "Insufficient cluster RBAC scope"},
            CLIExitCode.ENTITLEMENT,
            "ENTITLEMENT_OR_PERMISSION_DENIED",
        ),
        (404, {"detail": "Hardware fault incident not found"}, CLIExitCode.NOT_FOUND, "NOT_FOUND"),
        (409, {"detail": "Boot ID epoch mismatch"}, CLIExitCode.CONFLICT, "CONFLICT"),
        (422, {"detail": "Circuit breaker percentage out of range"}, CLIExitCode.USAGE, "VALIDATION_ERROR"),
    ],
)
def test_http_error_propagation_and_unmatched_404_501_guards(
    status_code: int,
    body: dict[str, Any],
    expected_exit: CLIExitCode,
    expected_code: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.startswith("/v1/clusters/clu_old/"):
            return httpx.Response(404, json={"detail": "Not Found"})
        if request.url.path.startswith("/v1/clusters/clu_501/"):
            return httpx.Response(501, json={"detail": "Not Implemented"})
        return httpx.Response(status_code, json=body)

    with ForwardClient(
        base_url="https://api.fwdi.ai",
        grid_base_url="https://bff.fwdi.ai",
        api_key="unit-test-err-cred",
        transport=httpx.MockTransport(handler),
    ) as client:
        rc = cli_main(
            ["clusters", "approve-drain", "clu_err", "inc_01", "--boot-id", "boot-1", "--output", "json"],
            client_override=client,
        )
        assert rc == int(expected_exit)
        err_doc = json.loads(capsys.readouterr().err)
        assert err_doc["errorDetail"]["code"] == expected_code
        assert err_doc["errorDetail"]["httpStatus"] == status_code

        with pytest.raises(RuntimeError, match="CLUSTER_HARDWARE_FAULTS_ROUTE_UNAVAILABLE"):
            client.list_hardware_faults("clu_old")
        with pytest.raises(RuntimeError, match="CLUSTER_HARDWARE_FAULTS_NOT_IMPLEMENTED"):
            client.approve_hardware_fault_drain("clu_501", "inc_01", boot_id="boot-1")
        with pytest.raises(RuntimeError, match="CLUSTER_REMEDIATION_POLICY_ROUTE_UNAVAILABLE"):
            client.get_remediation_policy("clu_old")
        with pytest.raises(RuntimeError, match="CLUSTER_REMEDIATION_POLICY_NOT_IMPLEMENTED"):
            client.update_remediation_policy("clu_501", mode="notify_only")


def test_cli_profile_flags_docs_parity_and_workflow_inventory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for env_key in (
        "FWDI_API_KEY",
        "FORWARD_API_KEY",
        "FORLEX_API_KEY",
        "FWDI_GRID_TOKEN",
        "FORWARD_GRID_TOKEN",
        "FWDI_ORG_ID",
        "FORWARD_ORG_ID",
        "FWDI_BASE_URL",
        "FORWARD_BASE_URL",
        "FORWARD_API_BASE",
        "FWDI_GRID_URL",
        "FORWARD_GRID_URL",
        "FORWARD_PROFILE",
    ):
        monkeypatch.delenv(env_key, raising=False)

    cfg_path = tmp_path / "config.json"
    cfg_path.write_text(
        json.dumps(
            {
                "active_profile": "default",
                "profiles": {
                    "ops-test": {
                        "api_key": "unit-profile-api-cred",
                        "base_url": "https://api.test.fwdi.ai",
                        "grid_base_url": "https://bff.test.fwdi.ai",
                        "grid_token": "unit-profile-grid-cred",
                        "org_id": "org_ops_profile",
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    parser = build_parser()
    args_after = parser.parse_args(
        [
            "clusters",
            "hardware-faults",
            "clu_01",
            "--status",
            "open",
            "--profile",
            "ops-test",
            "--org-id",
            "org_override",
            "--output",
            "json",
        ]
    )
    resolved = _resolve_client(args_after, config_path=cfg_path)
    try:
        assert resolved.grid_base_url == "https://bff.test.fwdi.ai"
        assert resolved._grid_client.headers["Authorization"] == "Bearer unit-profile-grid-cred"
        assert resolved._grid_client.headers["X-Organization-Id"] == "org_override"
    finally:
        resolved.close()

    doc = tmp_path / "hardware_faults.md"
    doc.write_text(
        "```bash\n"
        "forward clusters hardware-faults clu_01 --status awaiting_drain_approval --limit 25 --output json\n"
        "forward clusters approve-drain clu_01 inc_01 --boot-id boot-7 --reason 'checkpoint flushed' --output json\n"
        "forward clusters remediation-policy clu_01 --output json\n"
        "forward clusters remediation-policy clu_01 --mode quarantine_and_idle_reboot "
        "--opt-in-receipt rcpt_01 --output json\n"
        "fwdi --profile ops-test clusters remediation-policy clu_01 --mode notify_only --output json\n"
        "```\n",
        encoding="utf-8",
    )
    report: dict[str, Any] = verify_docs_parity([doc], parser_factory=build_parser)
    assert report["ok"] is True, report["failures"]
    assert report["commandsChecked"] == 5
    assert report["failedCount"] == 0

    c5 = next(wf for wf in CUSTOMER_WORKFLOW_INVENTORY if wf.workflow_id == "C5")
    assert "hardware-faults" in c5.cli_command
    assert "approve-drain" in c5.cli_command
    assert "remediation-policy" in c5.cli_command
    assert "GET /v1/clusters/{id}/hardware-faults" in c5.api_endpoints
    assert "POST /v1/clusters/{id}/hardware-faults/{incident_id}/approve-drain" in c5.api_endpoints
    assert "GET /v1/clusters/{id}/remediation-policy" in c5.api_endpoints
    assert "PUT /v1/clusters/{id}/remediation-policy" in c5.api_endpoints
