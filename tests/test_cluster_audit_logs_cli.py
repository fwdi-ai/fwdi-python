"""End-to-end tests for Dedicated AI Cluster Kubernetes audit log CLI, sync/async SDK, and WIF/JWKS export."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest

from fwdi import AsyncForwardClient, ForwardClient, LocalForwardServer, run_cli


def _make_client(srv: LocalForwardServer, *, token: str, org_id: str) -> ForwardClient:
    return ForwardClient(
        base_url=srv.base_url,
        api_key=token,
        grid_base_url=srv.base_url,
        grid_token=token,
        org_id=org_id,
    )


def _make_async_client(srv: LocalForwardServer, *, token: str, org_id: str) -> AsyncForwardClient:
    return AsyncForwardClient(
        base_url=srv.base_url,
        api_key=token,
        grid_base_url=srv.base_url,
        grid_token=token,
        org_id=org_id,
    )


def test_cluster_audit_logs_cli_end_to_end(tmp_path: Path) -> None:
    """Exercise all `fwdi clusters audit-logs` CLI commands against LocalForwardServer."""
    with LocalForwardServer() as srv:
        with _make_client(srv, token=srv.org_a_owner_key, org_id=srv.org_a_id) as owner:
            cid = "clu_local_a_01"

            st0 = run_cli(["clusters", "audit-logs", "status", cid], client_override=owner)
            assert st0["enabled"] is False
            assert st0["policyProfile"] == "cis_default"
            assert st0["deliveryMode"] == "sidecar_webhook"

            en = run_cli(
                ["clusters", "audit-logs", "enable", cid, "--profile", "request_all", "--flush-interval-seconds", "15"],
                client_override=owner,
            )
            assert en["enabled"] is True
            assert en["policyProfile"] == "request_all"
            assert en["flushIntervalSeconds"] == 15

            pol = run_cli(
                ["clusters", "audit-logs", "policy", "set", cid, "--profile", "metadata_all"],
                client_override=owner,
            )
            assert pol["policyProfile"] == "metadata_all"

            jwks_file = tmp_path / "cluster-jwks.json"
            oidc = run_cli(
                ["clusters", "audit-logs", "oidc-identity", cid, "--jwks-out", str(jwks_file)],
                client_override=owner,
            )
            assert oidc["issuer"].startswith("https://")
            assert jwks_file.is_file()
            written_jwks = json.loads(jwks_file.read_text(encoding="utf-8"))
            assert len(written_jwks["keys"]) == 1
            assert "d" not in written_jwks["keys"][0]

            gcs_sink = run_cli(
                [
                    "clusters",
                    "audit-logs",
                    "sinks",
                    "create",
                    cid,
                    "--name",
                    "gcs-wif-sink",
                    "--type",
                    "gcs",
                    "--bucket",
                    "example-audit-bucket",
                    "--prefix",
                    "cluster-audit",
                    "--auth-mode",
                    "customer_wif",
                    "--wif-audience",
                    (
                        "//iam.googleapis.com/projects/123456789012/locations/global/"
                        "workloadIdentityPools/example-pool/providers/k8s-oidc"
                    ),
                    "--wif-service-account",
                    "audit-writer@example-project.iam.gserviceaccount.com",
                ],
                client_override=owner,
            )
            sink_id = gcs_sink["sinkId"]
            assert gcs_sink["sinkType"] == "gcs"
            assert gcs_sink["config"]["authMode"] == "customer_wif"

            listed = run_cli(["clusters", "audit-logs", "sinks", "list", cid], client_override=owner)
            assert listed["count"] == 1
            assert listed["sinks"][0]["sinkId"] == sink_id

            verified = run_cli(["clusters", "audit-logs", "sinks", "verify", cid, sink_id], client_override=owner)
            assert verified["verified"] is True
            assert verified["status"] == "VERIFIED"

            events = run_cli(
                ["clusters", "audit-logs", "events", cid, "--verb", "create", "--namespace", "ml"],
                client_override=owner,
            )
            assert events["count"] == 1
            assert events["events"][0]["auditID"] == "evt-local-a-001"

            ndjson_file = tmp_path / "audit-events.ndjson"
            exported = run_cli(
                ["clusters", "audit-logs", "events", cid, "--out", str(ndjson_file)],
                client_override=owner,
            )
            assert exported["count"] == 2
            assert len(ndjson_file.read_text(encoding="utf-8").strip().splitlines()) == 2

            deleted = run_cli(["clusters", "audit-logs", "sinks", "delete", cid, sink_id], client_override=owner)
            assert deleted["deleted"] is True

            disabled = run_cli(["clusters", "audit-logs", "disable", cid], client_override=owner)
            assert disabled["enabled"] is False


def test_cluster_audit_logs_async_sdk_and_rbac_ssrf_isolation() -> None:
    """Verify AsyncForwardClient parity, Member 403, cross-org 404, Idempotency-Key 409, and SSRF 422."""
    with LocalForwardServer() as srv:

        async def _exercise() -> None:
            cid = "clu_local_a_01"
            async with _make_async_client(srv, token=srv.org_a_owner_key, org_id=srv.org_a_id) as owner:
                cfg = await owner.update_cluster_audit_logs_config(cid, enabled=True, policy_profile="cis_default")
                assert cfg["enabled"] is True

                oidc = await owner.get_cluster_audit_logs_oidc_identity(cid)
                assert oidc["jwksSource"] == "synthesized_local"

                sink = await owner.create_cluster_audit_logs_sink(
                    cid,
                    name="siem-hook",
                    sink_type="webhook",
                    url="https://siem.example.com/v1/audit",
                    secret_ref="siem-bearer",
                    idempotency_key="idem-async-hook-1",
                )
                assert sink["sinkType"] == "webhook"
                assert (await owner.verify_cluster_audit_logs_sink(cid, sink["sinkId"]))["verified"] is True

                # Idempotency conflict returns 409
                with pytest.raises(httpx.HTTPStatusError) as exc_conflict:
                    await owner.create_cluster_audit_logs_sink(
                        cid,
                        name="other-hook",
                        sink_type="webhook",
                        url="https://other.example.com/audit",
                        idempotency_key="idem-async-hook-1",
                    )
                assert exc_conflict.value.response.status_code == 409

                # SSRF URL rejected with 422
                with pytest.raises(httpx.HTTPStatusError) as exc_ssrf:
                    await owner.create_cluster_audit_logs_sink(
                        cid,
                        name="bad-ssrf",
                        sink_type="webhook",
                        url="https://metadata.google.internal/audit",
                    )
                assert exc_ssrf.value.response.status_code == 422

                events = await owner.query_cluster_audit_logs_events(cid, limit=10)
                assert events["count"] == 2
                ndjson = await owner.export_cluster_audit_logs_events_ndjson(cid, limit=10)
                assert "evt-local-a-001" in ndjson
                assert (await owner.delete_cluster_audit_logs_sink(cid, sink["sinkId"]))["deleted"] is True

            # Non-admin member cannot mutate audit config or sinks
            async with _make_async_client(srv, token=srv.org_a_member_key, org_id=srv.org_a_id) as member:
                assert (await member.get_cluster_audit_logs_config(cid))["clusterId"] == cid
                with pytest.raises(httpx.HTTPStatusError) as exc_member:
                    await member.update_cluster_audit_logs_config(cid, enabled=False)
                assert exc_member.value.response.status_code == 403

            # Cross-org caller gets 404 (no existence leak)
            async with _make_async_client(srv, token=srv.org_b_owner_key, org_id=srv.org_b_id) as org_b:
                with pytest.raises(httpx.HTTPStatusError) as exc_xorg:
                    await org_b.get_cluster_audit_logs_config(cid)
                assert exc_xorg.value.response.status_code == 404

        asyncio.run(_exercise())
