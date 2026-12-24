"""Unit tests for Organization Serverless Audit Logs SDK/CLI and cluster query-ingest flag."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import httpx

from fwdi import AsyncForwardClient, ForwardClient
from fwdi.cli import build_parser


def _make_transport(captured: list[tuple[str, str, dict[str, str], Any]]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        body: Any = None
        if request.content:
            try:
                body = json.loads(request.content.decode("utf-8"))
            except json.JSONDecodeError:
                body = request.content.decode("utf-8")
        captured.append((request.method, str(request.url), dict(request.headers), body))
        path = request.url.path
        if path == "/v1/audit/config" and request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "tenantId": "org_demo",
                    "streamingEnabled": False,
                    "writerServiceAccountEmail": "sa-orgal-123456789012@fwdi-grid-test.iam.gserviceaccount.com",
                    "awsExternalId": "fwdi-audit-0123456789abcdef0123",
                },
            )
        if path == "/v1/audit/config" and request.method == "PUT":
            return httpx.Response(200, json={"tenantId": "org_demo", **(body or {})})
        if path == "/v1/audit/sinks" and request.method == "GET":
            return httpx.Response(200, json={"tenantId": "org_demo", "sinks": []})
        if path == "/v1/audit/sinks" and request.method == "POST":
            return httpx.Response(201, json={"id": "osnk_abc123456789", **(body or {})})
        if path == "/v1/audit/sinks/osnk_abc123456789/verify" and request.method == "POST":
            return httpx.Response(200, json={"id": "osnk_abc123456789", "verified": True, "status": "VERIFIED"})
        if path == "/v1/audit/sinks/osnk_abc123456789" and request.method == "DELETE":
            return httpx.Response(200, json={"deleted": True, "id": "osnk_abc123456789"})
        if path == "/v1/audit/sinks/flush" and request.method == "POST":
            return httpx.Response(200, json={"tenantId": "org_demo", "deliveries": [{"delivered": 3}]})
        if path == "/v1/audit/events" and request.method == "GET":
            if request.url.params.get("format") == "ndjson":
                return httpx.Response(200, text='{"id":1,"category":"inference"}\n')
            if request.url.params.get("format") == "csv":
                return httpx.Response(200, text="id,category\n1,inference\n")
            return httpx.Response(200, json={"tenantId": "org_demo", "events": [{"id": 1, "category": "inference"}]})
        if path == "/v1/clusters/clu_01/audit-logs/config" and request.method == "PUT":
            return httpx.Response(200, json={"clusterId": "clu_01", **(body or {})})
        return httpx.Response(404, json={"detail": "not found"})

    return httpx.MockTransport(handler)


def test_sync_and_async_org_audit_logs_sdk_and_cluster_query_ingest() -> None:
    captured: list[tuple[str, str, dict[str, str], Any]] = []
    client = ForwardClient(
        api_key="axk_test",
        base_url="https://api.test.fwdi.ai",
        grid_base_url="https://bff.test.fwdi.ai",
        grid_token="tok_test",
    )
    client._grid_client = httpx.Client(base_url="https://bff.test.fwdi.ai", transport=_make_transport(captured))

    cfg = client.get_org_audit_logs_config()
    assert cfg["awsExternalId"].startswith("fwdi-audit-")

    upd = client.update_org_audit_logs_config(
        streaming_enabled=True,
        include_categories=["inference", "security"],
        flush_interval_seconds=15,
        retention_days=180,
    )
    assert upd["streamingEnabled"] is True
    assert upd["includeCategories"] == ["inference", "security"]

    created = client.create_org_audit_logs_sink(
        name="org-s3",
        sink_type="s3",
        bucket="my-audit-bkt",
        region="us-east-1",
        role_arn="arn:aws:iam::123456789012:role/AuditRole",
        idempotency_key="idem-org-1",
    )
    assert created["id"] == "osnk_abc123456789"
    assert any(h.get("idempotency-key") == "idem-org-1" for _, _, h, _ in captured)

    assert client.list_org_audit_logs_sinks()["sinks"] == []
    assert client.verify_org_audit_logs_sink("osnk_abc123456789")["verified"] is True
    assert client.flush_org_audit_logs_sinks()["deliveries"][0]["delivered"] == 3
    assert client.query_org_audit_logs_events(category="inference", limit=25)["events"][0]["id"] == 1
    assert '"inference"' in client.export_org_audit_logs_events(fmt="ndjson", category="inference")
    assert "id,category" in client.export_org_audit_logs_events(fmt="csv", category="inference")
    assert client.delete_org_audit_logs_sink("osnk_abc123456789")["deleted"] is True

    clu_upd = client.update_cluster_audit_logs_config("clu_01", enabled=True, query_ingest_enabled=False)
    assert clu_upd["queryIngestEnabled"] is False

    async def _run_async() -> None:
        ac = AsyncForwardClient(
            api_key="axk_test",
            base_url="https://api.test.fwdi.ai",
            grid_base_url="https://bff.test.fwdi.ai",
            grid_token="tok_test",
        )
        ac._grid_client = httpx.AsyncClient(base_url="https://bff.test.fwdi.ai", transport=_make_transport(captured))
        try:
            assert (await ac.get_org_audit_logs_config())["tenantId"] == "org_demo"
            assert (await ac.update_org_audit_logs_config(streaming_enabled=True))["streamingEnabled"] is True
            assert (await ac.list_org_audit_logs_sinks())["tenantId"] == "org_demo"
            assert (await ac.create_org_audit_logs_sink(name="a-gcs", sink_type="gcs", bucket="bkt"))[
                "id"
            ] == "osnk_abc123456789"
            assert (await ac.verify_org_audit_logs_sink("osnk_abc123456789"))["verified"] is True
            assert (await ac.flush_org_audit_logs_sinks())["tenantId"] == "org_demo"
            assert (await ac.query_org_audit_logs_events(category="inference"))["events"][0]["id"] == 1
            assert "inference" in (await ac.export_org_audit_logs_events(fmt="ndjson"))
            assert (await ac.delete_org_audit_logs_sink("osnk_abc123456789"))["deleted"] is True
            assert (await ac.update_cluster_audit_logs_config("clu_01", query_ingest_enabled=True))[
                "queryIngestEnabled"
            ] is True
        finally:
            await ac.aclose()

    asyncio.run(_run_async())


def test_cli_parser_supports_org_audit_subcommands_and_cluster_query_ingest(tmp_path: Path) -> None:
    parser = build_parser()
    assert parser.parse_args(["audit", "status"]).action == "status"
    en = parser.parse_args(["audit", "enable", "--categories", "inference,security", "--flush-interval-seconds", "15"])
    assert en.action == "enable" and en.categories == "inference,security" and en.flush_interval_seconds == 15
    assert parser.parse_args(["audit", "disable"]).action == "disable"
    sk = parser.parse_args(
        [
            "audit",
            "sinks",
            "create",
            "--name",
            "org-gcs",
            "--type",
            "gcs",
            "--bucket",
            "my-bkt",
            "--auth-mode",
            "per_org_gsa",
        ]
    )
    assert sk.org_audit_sinks_action == "create" and sk.bucket == "my-bkt"
    assert parser.parse_args(["audit", "sinks", "flush"]).org_audit_sinks_action == "flush"
    ev = parser.parse_args(
        ["audit", "events", "--category", "inference", "--export-format", "csv", "--out", str(tmp_path / "a.csv")]
    )
    assert ev.action == "events" and ev.category == "inference" and ev.export_format == "csv"

    clu_no = parser.parse_args(["clusters", "audit-logs", "enable", "clu_01", "--no-query-ingest"])
    assert clu_no.query_ingest_enabled is False
    clu_yes = parser.parse_args(["clusters", "audit-logs", "enable", "clu_01", "--query-ingest"])
    assert clu_yes.query_ingest_enabled is True
