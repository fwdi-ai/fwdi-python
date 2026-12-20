"""Unit tests for Forward SecOps (`pack:secops`) sync/async SDK (`client.secops`) and `fwdi secops` CLI."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from fwdi import AsyncForwardClient, AsyncSecOpsClient, ForwardClient, SecOpsClient, run_cli
from fwdi.secops import CHILD_DELEGATION_ENVELOPE_HEADER, PACK_GRANT_ENVELOPE_HEADER


def _build_secops_mock_transport(captured: list[tuple[str, str, dict[str, str], Any]]) -> httpx.MockTransport:
    def _handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        query = dict(request.url.params)
        raw_body = request.content.decode("utf-8") if request.content else ""
        body = json.loads(raw_body) if raw_body else None
        captured.append((request.method, path, dict(request.headers), {"query": query, "body": body}))

        if path.endswith("/cogs.csv"):
            return httpx.Response(
                200,
                text="partner_org_id,client_org_id,monthly_wholesale_cogs_usd,query_fee_usd,export_fee_usd\n"
                "org_partner_01,org_client_01,424.00,0.00,0.00\n",
                headers={"content-type": "text/csv; charset=utf-8"},
            )
        if path == "/v1/secops/ingest/ocsf":
            return httpx.Response(200, json={"ingested": len((body or {}).get("events", [])), "mode": "lake_ingest"})
        if path == "/v1/secops/ingest/ai-fleet":
            return httpx.Response(200, json={"ingested": len((body or {}).get("events", [])), "atlas_alerts": 1})
        if path == "/v1/secops/lake/query":
            return httpx.Response(
                200, json={"rows": [{"class_uid": 6003, "src_ip": "198.51.100.25"}], "query_fee_usd": "0.00"}
            )
        if path == "/v1/secops/lake/export":
            return httpx.Response(200, json={"format": "jsonl", "export_fee_usd": "0.00", "count": 1})
        if path == "/v1/secops/lake/crypto-shred":
            return httpx.Response(
                200, json={"shredded": True, "organization_id": (body or {}).get("confirm_organization_id")}
            )
        if path == "/v1/secops/ai-fleet/quarantine":
            return httpx.Response(
                200, json={"status": "quarantined", "deployment_id": (body or {}).get("deployment_id")}
            )
        if path == "/v1/secops/ai-fleet/unquarantine":
            return httpx.Response(200, json={"status": "active", "deployment_id": (body or {}).get("deployment_id")})
        if path == "/v1/secops/rl/qualify":
            return httpx.Response(
                200, json={"qualification": {"qualified_for_promotion": True, "fp_reduction_pct": "12.30"}}
            )
        if path == "/v1/secops/purple-team/validate":
            return httpx.Response(
                200, json={"dora_tlpt_ready": True, "bacen_4893_ready": True, "detection_recall_pct": "100.00"}
            )
        if path.endswith("/overview"):
            return httpx.Response(
                200, json={"partnerOrgId": "org_partner_01", "decision": "promote_next_wave", "totalClients": 2}
            )
        if path.endswith("/clients"):
            return httpx.Response(201, json={"clientOrgId": (body or {}).get("client_org_id"), "isolationValid": True})
        if path.endswith(":upgrade"):
            return httpx.Response(200, json={"status": "fleet_batch_promoted", "upgradedClients": ["org_client_01"]})
        if path.endswith(":rollback"):
            return httpx.Response(200, json={"rolledBackClients": ["org_client_01"]})
        if path.endswith("/white-label-dossier"):
            return httpx.Response(
                200,
                json={
                    "brandHeader": query.get("brand_name", "Forward MSSP"),
                    "isolationAttestation": {"allInvariantsValid": True},
                },
            )
        if path.endswith("/templates:publish-private"):
            return httpx.Response(
                201,
                json={
                    "templateId": f"org-partner-01/{(body or {}).get('partner_template_slug')}",
                    "version": (body or {}).get("version"),
                    "visibility": "partner_private",
                },
            )
        return httpx.Response(404, json={"detail": f"Unhandled mock path: {path}"})

    return httpx.MockTransport(_handler)


def test_sync_secops_sdk_covers_all_phase2_and_phase3_endpoints() -> None:
    captured: list[tuple[str, str, dict[str, str], Any]] = []
    transport = _build_secops_mock_transport(captured)
    client = ForwardClient(
        base_url="https://api.test.fwdi.ai",
        grid_base_url="https://bff.test.fwdi.ai",
        api_key="fwdi_test_key",
        org_id="org_partner_01",
        transport=transport,
        grid_transport=transport,
    )
    assert isinstance(client.secops, SecOpsClient)

    r_ing = client.secops.ingest_ocsf(
        [{"class_uid": 6003, "src_ip": "198.51.100.25"}],
        idempotency_key="idem_secops_01",
        pack_grant_envelope="env_lake_01",
    )
    assert r_ing["ingested"] == 1
    assert captured[-1][2][PACK_GRANT_ENVELOPE_HEADER.lower()] == "env_lake_01"
    assert captured[-1][2]["idempotency-key"] == "idem_secops_01"

    assert client.secops.ingest_ai_fleet([{"stream_kind": "mcp_fga", "tool_name": "search"}])["atlas_alerts"] == 1
    assert client.secops.query_lake("SELECT class_uid FROM secops_ocsf_events LIMIT 5")["query_fee_usd"] == "0.00"
    assert client.secops.export_lake()["export_fee_usd"] == "0.00"
    assert (
        client.secops.crypto_shred_tenant(confirm_organization_id="org_partner_01", reason="offboard")["shredded"]
        is True
    )
    assert (
        client.secops.quarantine_agent("agdep_01", reason="atlas_probe", roe_attestation_id="roe_01")["status"]
        == "quarantined"
    )
    assert client.secops.unquarantine_agent("agdep_01", reason="verified_safe")["status"] == "active"
    assert (
        client.secops.qualify_soc_rl({"raw_traces": [{"id": "t1"}]})["qualification"]["qualified_for_promotion"] is True
    )
    assert (
        client.secops.validate_purple_team(protected_asset_tags=["tier0:domain_controller"])["dora_tlpt_ready"] is True
    )

    assert client.secops.mssp_overview("org_partner_01", target_version="1.1.0")["decision"] == "promote_next_wave"
    reg = client.secops.mssp_register_client(
        "org_partner_01",
        {"client_org_id": "org_client_01"},
        pack_grant_envelope="env_mssp_01",
        child_delegation_envelope="env_child_01",
    )
    assert reg["isolationValid"] is True
    assert captured[-1][2][CHILD_DELEGATION_ENVELOPE_HEADER.lower()] == "env_child_01"

    assert (
        client.secops.mssp_upgrade("org_partner_01", target_version="1.1.0", child_org_ids=["org_client_01"])["status"]
        == "fleet_batch_promoted"
    )
    assert client.secops.mssp_rollback("org_partner_01", reason="canary_alert")["rolledBackClients"] == [
        "org_client_01"
    ]
    csv_text = client.secops.mssp_cogs_csv("org_partner_01")
    assert "424.00,0.00,0.00" in csv_text
    dossier = client.secops.mssp_white_label_dossier("org_partner_01", "org_client_01", brand_name="ShieldSOC")
    assert dossier["brandHeader"] == "ShieldSOC"
    pub = client.secops.mssp_publish_private_template(
        "org_partner_01",
        base_template_id="fwdi/ai-siem-agent-fleet-sentinel",
        partner_template_slug="shield-ai-siem",
        version="1.0.0",
        display_name="Shield AI-SIEM",
        summary="Partner-private SecOps template.",
    )
    assert pub["visibility"] == "partner_private"

    with pytest.raises(ValueError, match="non-empty"):
        client.secops.query_lake("   ")


@pytest.mark.asyncio
async def test_async_secops_sdk_parity() -> None:
    captured: list[tuple[str, str, dict[str, str], Any]] = []
    transport = _build_secops_mock_transport(captured)
    async with AsyncForwardClient(
        base_url="https://api.test.fwdi.ai",
        grid_base_url="https://bff.test.fwdi.ai",
        api_key="fwdi_test_key",
        org_id="org_partner_01",
        transport=transport,
        grid_transport=transport,
    ) as client:
        assert isinstance(client.secops, AsyncSecOpsClient)
        assert (await client.secops.ingest_ocsf([{"class_uid": 6003}]))["ingested"] == 1
        assert (await client.secops.ingest_ai_fleet([{"stream_kind": "mcp_fga"}]))["atlas_alerts"] == 1
        assert (await client.secops.query_lake("SELECT 1"))["query_fee_usd"] == "0.00"
        assert (await client.secops.quarantine_agent("agdep_01", reason="probe"))["status"] == "quarantined"
        assert (await client.secops.unquarantine_agent("agdep_01", reason="clear"))["status"] == "active"
        assert (await client.secops.qualify_soc_rl({"raw_traces": []}))["qualification"][
            "qualified_for_promotion"
        ] is True
        assert (await client.secops.validate_purple_team())["bacen_4893_ready"] is True
        assert (await client.secops.mssp_overview("org_partner_01"))["totalClients"] == 2
        assert "424.00" in (await client.secops.mssp_cogs_csv("org_partner_01"))
        assert (await client.secops.mssp_white_label_dossier("org_partner_01", "org_client_01", brand_name="AsyncSOC"))[
            "brandHeader"
        ] == "AsyncSOC"
        pub = await client.secops.mssp_publish_private_template(
            "org_partner_01",
            base_template_id="fwdi/secops-breach-notification-orchestrator",
            partner_template_slug="shield-breach-bridge",
            version="1.0.0",
            display_name="Shield Breach Bridge",
            summary="Regulated partner breach bridge.",
        )
        assert pub["visibility"] == "partner_private"


def test_fwdi_secops_cli_commands_end_to_end(tmp_path: Path) -> None:
    captured: list[tuple[str, str, dict[str, str], Any]] = []
    transport = _build_secops_mock_transport(captured)
    real_client = ForwardClient(
        base_url="https://api.test.fwdi.ai",
        grid_base_url="https://bff.test.fwdi.ai",
        api_key="fwdi_test_key",
        org_id="org_partner_01",
        transport=transport,
        grid_transport=transport,
    )

    events_file = tmp_path / "events.json"
    events_file.write_text(json.dumps([{"class_uid": 6003, "src_ip": "198.51.100.25"}]), encoding="utf-8")
    rl_file = tmp_path / "rl.json"
    rl_file.write_text(json.dumps({"raw_traces": [{"trace_id": "t1"}]}), encoding="utf-8")
    csv_out = tmp_path / "cogs.csv"

    def _run(*argv: str) -> dict[str, Any]:
        res = run_cli(list(argv), client_override=real_client)
        assert isinstance(res, dict)
        return res

    assert _run("secops", "ingest", "--file", str(events_file))["ingested"] == 1
    assert (
        _run("secops", "query", "--sql", "SELECT class_uid FROM secops_ocsf_events LIMIT 5")["query_fee_usd"] == "0.00"
    )
    assert _run("secops", "ai-fleet", "ingest", "--file", str(events_file))["atlas_alerts"] == 1
    assert _run("secops", "ai-fleet", "quarantine", "agdep_01", "--reason", "probe")["status"] == "quarantined"
    assert _run("secops", "ai-fleet", "unquarantine", "agdep_01", "--reason", "safe")["status"] == "active"
    assert _run("secops", "rl", "qualify", "--file", str(rl_file))["qualification"]["qualified_for_promotion"] is True
    assert (
        _run("secops", "purple-team", "validate", "--protected-tag", "tier0:domain_controller")["dora_tlpt_ready"]
        is True
    )
    assert _run("secops", "mssp", "overview", "org_partner_01")["decision"] == "promote_next_wave"
    assert (
        _run("secops", "mssp", "upgrade", "org_partner_01", "--target-version", "1.1.0")["status"]
        == "fleet_batch_promoted"
    )
    assert _run("secops", "mssp", "rollback", "org_partner_01", "--reason", "alert")["rolledBackClients"] == [
        "org_client_01"
    ]
    csv_res = _run("secops", "mssp", "cogs-csv", "org_partner_01", "--out", str(csv_out))
    assert csv_res["written_path"] == str(csv_out)
    assert "424.00,0.00,0.00" in csv_out.read_text(encoding="utf-8")
    assert (
        _run("secops", "mssp", "dossier", "org_partner_01", "org_client_01", "--brand-name", "CliSOC")["brandHeader"]
        == "CliSOC"
    )
    assert (
        _run(
            "secops",
            "mssp",
            "publish-private",
            "org_partner_01",
            "--base-template",
            "fwdi/ai-siem-agent-fleet-sentinel",
            "--slug",
            "cli-custom-siem",
            "--version",
            "1.0.0",
            "--name",
            "CLI Custom SIEM",
            "--summary",
            "Custom partner-private SecOps template via CLI.",
        )["visibility"]
        == "partner_private"
    )
