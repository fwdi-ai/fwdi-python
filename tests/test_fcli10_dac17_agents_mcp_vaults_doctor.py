"""Targeted tests for FCLI-10 (agents, MCP connections, vaults) and DAC-17 (clusters doctor/disconnect/helm check)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from fwdi import ForwardClient, run_cli


def test_fcli10_agent_catalog_runs_input_cancel_hitl_mcp_and_vaults(tmp_path: Path) -> None:
    """FCLI-10: Agent catalog/runs/input/deadline/max-acu merge/cancel/HITL pause, redacted MCP & TUS Vault ops."""
    api_calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def grid_handler(request: httpx.Request) -> httpx.Response:
        path = str(request.url.path)
        body = (
            json.loads(request.content.decode("utf-8"))
            if request.content and request.headers.get("content-type", "").startswith("application/json")
            else None
        )
        api_calls.append((request.method, path, body))
        if request.method == "GET" and path == "/v1/agents/catalog":
            return httpx.Response(200, json={"agents": [{"id": "forward_triage"}]})
        if request.method == "POST" and path == "/v1/agent/delegate":
            assert body is not None
            assert body["goal"] == "Audit quarterly filings"
            # Explicit CLI flags override structured --input values
            assert body["agent_id"] == "forward_triage"
            assert body["grounding"] == "strict"
            # Matches real agent-api Budget schema (max_wall_clock_s + merged CLI --max-acu)
            assert body["budget"]["max_wall_clock_s"] == 180
            assert body["budget"]["max_acu"] == 2.5
            assert "maxDurationSeconds" not in body["budget"]
            return httpx.Response(202, json={"runId": "run_hitl_1", "status": "awaiting_approval"})
        if request.method == "GET" and path == "/v1/agents/runs":
            return httpx.Response(200, json={"runs": [{"runId": "run_hitl_1", "status": "awaiting_approval"}]})
        if request.method == "GET" and path == "/v1/agent/runs/by-idempotency/idem-k1":
            return httpx.Response(200, json={"runId": "run_hitl_1", "status": "awaiting_approval"})
        if request.method == "POST" and path == "/v1/agent/runs/run_hitl_1/cancel":
            return httpx.Response(200, json={"runId": "run_hitl_1", "status": "cancelled"})
        if request.method == "GET" and path == "/v1/agents/mcp-servers":
            return httpx.Response(
                200,
                json={
                    "servers": [
                        {
                            "id": "mcp_1",
                            "name": "Linear",
                            "apiKey": "secret-should-not-leak",
                            "headers": {"Authorization": "Bearer raw"},
                        }
                    ]
                },
            )
        if request.method == "POST" and path == "/v1/agents/mcp-servers/mcp_1:verify":
            return httpx.Response(200, json={"id": "mcp_1", "verified": True, "toolsCount": 5})
        if request.method == "DELETE" and path == "/v1/agents/mcp-servers/mcp_1":
            return httpx.Response(200, json={"id": "mcp_1", "deleted": True})
        if request.method == "GET" and path == "/v1/agents/vaults":
            return httpx.Response(
                200,
                json={
                    "vaults": [
                        {
                            "id": "vlt_1",
                            "name": "Legal Docs",
                            "connectionString": "s3://secret-cred@bucket/prefix",
                        }
                    ]
                },
            )
        if request.method == "GET" and path == "/v1/agents/vaults/vlt_1":
            return httpx.Response(200, json={"id": "vlt_1", "name": "Legal Docs", "readOnly": False})
        if request.method == "GET" and path == "/v1/agents/vaults/vlt_1/files":
            return httpx.Response(200, json={"files": [{"id": "vf_1", "name": "brief.txt"}]})
        if request.method == "POST" and path == "/v1/agents/vaults/vlt_1/tus":
            assert body is not None
            assert body["filename"] == "brief.txt"
            return httpx.Response(
                201,
                headers={"X-Vault-File-Id": "vf_tus_01"},
                json={
                    "uploadId": "tus_01",
                    "vaultId": "vlt_1",
                    "completed": True,
                    "offset": body["sizeBytes"],
                    "file": {
                        "fileId": "vf_tus_01",
                        "s3Key": "tenant/brief.txt",
                        "s3Uri": "s3://fwdi-vaults/tenant/brief.txt",
                    },
                },
            )
        if request.method == "POST" and path == "/v1/agents/vaults/vlt_denied/tus":
            return httpx.Response(
                403,
                text="denied: https://signed.example.test/secret?X-Amz-Signature=supersecret",
            )
        if request.method == "DELETE" and path == "/v1/agents/vaults/vlt_1/files/vf_tus_01":
            return httpx.Response(200, json={"id": "vf_tus_01", "deleted": True})
        return httpx.Response(200, json={"ok": True, "path": path})

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_" + "fcli10_test",
        transport=httpx.MockTransport(grid_handler),
    )
    try:
        cat = run_cli(["agent", "catalog"], client_override=client)
        assert cat["agents"][0]["id"] == "forward_triage"

        # Structured --input with agentId/grounding/budget + explicit CLI overrides merge cleanly
        inp = tmp_path / "goal.json"
        inp.write_text(
            json.dumps(
                {
                    "goal": "Audit quarterly filings",
                    "agentId": "forward_research",
                    "grounding": "assisted",
                    "tools": ["mcp:linear"],
                    "budget": {"max_wall_clock_s": 60, "max_acu": 99.0},
                }
            ),
            encoding="utf-8",
        )
        run_res = run_cli(
            [
                "--idempotency-key",
                "idem-k1",
                "agent",
                "run",
                "--input",
                str(inp),
                "--agent-id",
                "forward_triage",
                "--grounding",
                "strict",
                "--max-acu",
                "2.5",
                "--deadline-seconds",
                "180",
                "--follow",
            ],
            client_override=client,
        )
        assert run_res["approvalRequired"] is True
        assert "forward agent resume run_hitl_1" in run_res["resumeCommand"]

        assert (
            run_cli(["agent", "runs", "list", "--limit", "5"], client_override=client)["runs"][0]["runId"]
            == "run_hitl_1"
        )
        assert run_cli(["agent", "runs", "lookup", "idem-k1"], client_override=client)["runId"] == "run_hitl_1"
        assert run_cli(["agent", "cancel", "run_hitl_1"], client_override=client)["status"] == "cancelled"

        # MCP responses redact credentials/headers
        mcp_ls = run_cli(["mcp", "list"], client_override=client)
        assert mcp_ls["servers"][0]["apiKey"] == "[REDACTED]"
        assert mcp_ls["servers"][0]["headers"] == "[REDACTED]"
        assert run_cli(["mcp", "verify", "mcp_1"], client_override=client)["verified"] is True
        assert run_cli(["mcp", "disconnect", "mcp_1"], client_override=client)["deleted"] is True

        # Vault metadata redacts connection strings; TUS upload registers fileId and sanitizes storage errors
        vlt_ls = run_cli(["vault", "list"], client_override=client)
        assert vlt_ls["vaults"][0]["connectionString"] == "[REDACTED]"
        assert run_cli(["vault", "get", "vlt_1"], client_override=client)["id"] == "vlt_1"
        assert run_cli(["vault", "files", "vlt_1"], client_override=client)["files"][0]["id"] == "vf_1"

        small_doc = tmp_path / "brief.txt"
        small_doc.write_text("redacted summary", encoding="utf-8")
        up_res = run_cli(
            ["vault", "upload", "vlt_1", str(small_doc), "--content-type", "text/plain", "--max-mb", "1"],
            client_override=client,
        )
        assert up_res["status"] == "uploaded"
        assert up_res["fileId"] == "vf_tus_01"
        assert up_res["objectKey"] == "tenant/brief.txt"
        assert up_res["uri"] == "s3://fwdi-vaults/tenant/brief.txt"
        assert "uploadUrl" not in up_res

        with pytest.raises(RuntimeError) as err_info:
            client.upload_vault_file("vlt_denied", small_doc)
        assert "VAULT_UPLOAD_FAILED" in str(err_info.value)
        assert "supersecret" not in str(err_info.value)
        assert "X-Amz-Signature" not in str(err_info.value)

        big_doc = tmp_path / "huge.bin"
        big_doc.write_bytes(b"x" * 2048)
        with pytest.raises(ValueError, match="VAULT_UPLOAD_TOO_LARGE"):
            client.upload_vault_file("vlt_1", big_doc, max_bytes=1024)

        assert run_cli(["vault", "delete-file", "vlt_1", "vf_tus_01"], client_override=client)["deleted"] is True
    finally:
        client.close()


def test_dac17_clusters_helm_check_doctor_and_safe_disconnect(tmp_path: Path) -> None:
    """DAC-17: Offline `helm check`, redacted `clusters doctor` (with real workosOidc check), and safe `disconnect`."""
    kc_dir = tmp_path / "kubeconfigs"
    kc_dir.mkdir()
    managed_kc = kc_dir / "clu-semi-01.yaml"
    managed_kc.write_text("apiVersion: v1\nkind: Config\n", encoding="utf-8")
    unrelated_kc = kc_dir / "other-cluster.yaml"
    unrelated_kc.write_text("apiVersion: v1\nkind: Config\n", encoding="utf-8")

    # Offline `clusters helm check --require-approved-shape`
    dep_yaml = tmp_path / "dep.yaml"
    dep_yaml.write_text(
        """
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: tenant-app
spec:
  template:
    spec:
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
      containers:
        - name: web
          image: nginx:1.27
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
""",
        encoding="utf-8",
    )
    chk = run_cli(["clusters", "helm", "check", str(dep_yaml), "--require-approved-shape"])
    assert chk["verdict"] == "scoped_profile_available"
    assert any("approved-shape" in f["detail"] for f in chk["findings"])

    def handler(request: httpx.Request) -> httpx.Response:
        path = str(request.url.path)
        if path == "/v1/clusters/clu-semi-01":
            return httpx.Response(200, json={"id": "clu-semi-01", "status": "active"})
        if path == "/v1/clusters/clu-semi-01/vcluster":
            return httpx.Response(
                200,
                json={"apiEndpoint": "https://api.clu-semi-01.fwdi.ai", "workosOidc": {"enabled": True}},
            )
        if path == "/v1/clusters/clu-no-oidc":
            return httpx.Response(200, json={"id": "clu-no-oidc", "status": "active"})
        if path == "/v1/clusters/clu-no-oidc/vcluster":
            return httpx.Response(
                200,
                json={"apiEndpoint": "https://api.clu-no-oidc.fwdi.ai", "workosOidc": {"enabled": False}},
            )
        return httpx.Response(404, json={"detail": "not found"})

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_" + "dac17_test",
        transport=httpx.MockTransport(handler),
    )
    try:
        doc = run_cli(
            ["clusters", "doctor", "clu-semi-01", "--kubeconfig-dir", str(kc_dir)],
            client_override=client,
        )
        assert doc["healthy"] is True
        assert doc["redacted"] is True
        assert doc["tailscaleRequired"] is False
        assert doc["referenceId"].startswith("diag-")
        assert all(c["status"] == "pass" for c in doc["checks"])

        # Disabled WorkOS OIDC must warn instead of falsely reporting pass
        doc_no_oidc = run_cli(
            ["clusters", "doctor", "clu-no-oidc", "--kubeconfig-dir", str(kc_dir)],
            client_override=client,
        )
        oidc_chk = next(c for c in doc_no_oidc["checks"] if c["check"] == "tenant_api_and_oidc")
        assert oidc_chk["status"] == "warn"
        assert "oidc_enabled=False" in oidc_chk["detail"]
        assert "WorkOS OIDC SSO is disabled" in oidc_chk["remediation"]
    finally:
        client.close()

    # Offline `clusters disconnect` deletes ONLY the target FWDI-managed kubeconfig, preserving others
    disc = run_cli(["clusters", "disconnect", "clu-semi-01", "--kubeconfig-dir", str(kc_dir)])
    assert disc["localKubeconfigRemoved"] is True
    assert disc["unrelatedContextsPreserved"] is True
    assert not managed_kc.exists()
    assert unrelated_kc.exists()
