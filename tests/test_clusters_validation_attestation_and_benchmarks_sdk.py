"""SDK tests for Dedicated AI Cluster validation, attestation, active health checks, and benchmarks."""

from __future__ import annotations

import json

import httpx
import pytest

from fwdi import AsyncForwardClient, ForwardClient


def _mock_transport(seen: list[tuple[str, str, dict[str, object] | None]]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode()) if request.content else None
        seen.append((request.method, str(request.url.path), body))
        if request.url.path.endswith("/export"):
            return httpx.Response(200, content=b"%PDF-1.4\n%%EOF\n", headers={"content-type": "application/pdf"})
        return httpx.Response(200, json={"ok": True, "path": request.url.path})

    return httpx.MockTransport(handler)


def test_sync_client_validation_attestation_health_checks_and_benchmarks() -> None:
    seen: list[tuple[str, str, dict[str, object] | None]] = []
    client = ForwardClient(api_key="fwd_test", grid_base_url="https://bff.fwdi.ai")
    client._grid_client = httpx.Client(base_url="https://bff.fwdi.ai", transport=_mock_transport(seen))

    client.create_cluster_validation_run(
        "clu_1",
        customer_reference="Acme",
        profile="deep",
        baseline_id="fwdi-b200-sxm-8x-ndr-16g-v1",
        idempotency_key="idem-1",
    )
    client.get_cluster_validation_attestation("clu_1", "vr_1")
    client.verify_cluster_validation_attestation(
        "clu_1", "vr_1", {"payloadType": "dsse", "payload": "e30=", "signatures": []}
    )
    client.get_cluster_attestation("clu_1")
    client.get_cluster_health_check_catalog("clu_1")
    client.list_cluster_health_checks("clu_1", limit=10)
    client.create_cluster_health_check("clu_1", check_type="single_node_nccl", node_aliases=["node-001"])
    client.get_cluster_health_check("clu_1", "hc_1")
    client.get_cluster_health_check_node_output("clu_1", "hc_1", "node-001")
    pdf = client.export_cluster_health_check("clu_1", "hc_1", export_format="pdf")
    assert pdf.startswith(b"%PDF-1.4")
    client.cancel_cluster_health_check("clu_1", "hc_1")
    client.list_benchmark_baselines()
    client.verify_benchmark_report({"baselineId": "fwdi-b200-sxm-8x-ndr-16g-v1", "perGpu": []})
    client.create_benchmark_run({"baselineId": "fwdi-b200-sxm-8x-ndr-16g-v1", "perGpu": []}, idempotency_key="b-1")
    client.list_benchmark_runs(cluster_id="clu_1", limit=5)
    client.get_benchmark_run("br_1")
    client.get_benchmark_run_attestation("br_1")
    client.verify_benchmark_run_attestation("br_1", {"payloadType": "dsse", "payload": "e30=", "signatures": []})
    client.list_reservations(status="active", region="us-central1", accelerator_type="B200", limit=10)
    client.get_reservation("cr_1")
    client.check_reservation_capacity("cr_1", gpu_count=8, accelerator_type="B200", region="us-central1")

    paths = [p for _, p, _ in seen]
    assert "/v1/clusters/clu_1/validation-runs/vr_1/attestation" in paths
    assert "/v1/clusters/clu_1/attestation" in paths
    assert "/v1/clusters/clu_1/health-checks" in paths
    assert "/v1/benchmarks/runs/br_1/attestation/verify" in paths
    assert "/v1/reservations/cr_1/check" in paths


@pytest.mark.asyncio
async def test_async_client_validation_attestation_health_checks_and_benchmarks() -> None:
    seen: list[tuple[str, str, dict[str, object] | None]] = []
    client = AsyncForwardClient(api_key="fwd_test", grid_base_url="https://bff.fwdi.ai")
    client._grid_client = httpx.AsyncClient(base_url="https://bff.fwdi.ai", transport=_mock_transport(seen))
    try:
        await client.get_cluster_attestation("clu_2")
        await client.get_cluster_validation_attestation("clu_2", "vr_2")
        await client.create_cluster_health_check("clu_2", check_type="storage_perf")
        pdf = await client.export_cluster_health_check("clu_2", "hc_2", export_format="pdf")
        assert pdf.startswith(b"%PDF-1.4")
        await client.list_benchmark_baselines()
        await client.get_benchmark_run_attestation("br_2")
    finally:
        await client._grid_client.aclose()

    paths = [p for _, p, _ in seen]
    assert "/v1/clusters/clu_2/attestation" in paths
    assert "/v1/clusters/clu_2/health-checks" in paths
    assert "/v1/benchmarks/runs/br_2/attestation" in paths
