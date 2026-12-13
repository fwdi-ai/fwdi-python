"""Comprehensive M2 tests for ENG-9105 (FCLI-06..14) and DAC-15/18 CLI workflows."""

from __future__ import annotations

import json
import shlex
import subprocess
from pathlib import Path
from typing import Any

import httpx
import pytest
from fwdi import (
    ForwardClient,
    analyze_rendered_helm_text,
    compute_coverage_scorecard,
    run_cli,
)
from fwdi.cli import build_parser

_RECIPES_DIR = Path(__file__).resolve().parents[1] / "recipes"


def test_fcli06_files_batches_and_deployments_lifecycle(tmp_path: Path) -> None:
    """FCLI-06: Upload file, submit/follow/cancel batch, download output, and manage deployments."""
    calls: list[tuple[str, str, dict[str, Any] | None]] = []
    batch_polls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal batch_polls
        path = str(request.url.path)
        body = None
        if request.content and request.headers.get("content-type", "").startswith("application/json"):
            body = json.loads(request.content.decode("utf-8"))
        calls.append((request.method, path, body))

        if request.method == "POST" and path == "/v1/files":
            return httpx.Response(200, json={"id": "file_in_01", "purpose": "batch", "bytes": 42})
        if request.method == "GET" and path == "/v1/files/file_out_01/content":
            return httpx.Response(200, content=b'{"custom_id":"row-1","status":200}\n')
        if request.method == "POST" and path == "/v1/batches":
            return httpx.Response(200, json={"id": "batch_01", "status": "in_progress"})
        if request.method == "GET" and path == "/v1/batches/batch_01":
            batch_polls += 1
            st = "in_progress" if batch_polls < 2 else "completed"
            return httpx.Response(200, json={"id": "batch_01", "status": st, "output_file_id": "file_out_01"})
        if request.method == "POST" and path == "/v1/batches/batch_02/cancel":
            return httpx.Response(200, json={"id": "batch_02", "status": "cancelled"})
        if request.method == "POST" and path == "/v1/deployments":
            return httpx.Response(200, json={"id": "dep_01", "status": "ready"})
        return httpx.Response(200, json={"ok": True, "path": path})

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_" + "m2_batch_test",
        transport=httpx.MockTransport(handler),
    )
    try:
        req_file = tmp_path / "requests.jsonl"
        req_file.write_text('{"custom_id":"row-1","body":{}}\n', encoding="utf-8")
        up = run_cli(["files", "upload", str(req_file), "--purpose", "batch"], client_override=client)
        assert up["id"] == "file_in_01"
        assert "localSha256" in up

        b_res = run_cli(
            ["--idempotency-key", "idem-b1", "batch", "submit", "--input-file", "file_in_01", "--follow"],
            client_override=client,
            sleep_fn=lambda _s: None,
        )
        assert b_res["status"] == "completed"
        assert batch_polls == 2

        out_path = tmp_path / "out.jsonl"
        dl = run_cli(["files", "download", "file_out_01", "--out", str(out_path)], client_override=client)
        assert dl["status"] == "downloaded"
        assert out_path.read_text(encoding="utf-8").startswith('{"custom_id":"row-1"')

        assert run_cli(["batch", "cancel", "batch_02"], client_override=client)["status"] == "cancelled"
        assert (
            run_cli(
                ["deployments", "create", "--name", "legal-prod", "--model", "forlex/glm-5.3", "--replicas", "2"],
                client_override=client,
            )["id"]
            == "dep_01"
        )
        run_cli(["deployments", "reconcile", "dep_01"], client_override=client)
        run_cli(["deployments", "delete", "dep_01"], client_override=client)
    finally:
        client.close()


def test_fcli07_08_09_11_12_training_eval_gate_templates_apps_and_sandboxes() -> None:
    """FCLI-07/08/09/11/12: Training lifecycle, sessions, eval --min-score gate, templates, apps, sandbox listings."""
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = str(request.url.path)
        calls.append((request.method, path))
        if request.method == "POST" and path == "/v1/evaluations/hosted":
            return httpx.Response(200, json={"id": "eval_gate_01", "status": "completed", "score": 0.72})
        return httpx.Response(200, json={"ok": True, "path": path})

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_" + "m2_train_test",
        transport=httpx.MockTransport(handler),
    )
    try:
        # FCLI-07: Training jobs, datasets, Auto-Training plans
        run_cli(["train", "list"], client_override=client)
        run_cli(["train", "cancel", "job_1"], client_override=client)
        run_cli(["train", "report", "job_1"], client_override=client)
        run_cli(["train", "events", "job_1"], client_override=client)
        run_cli(["train", "checkpoints", "job_1"], client_override=client)
        run_cli(["train", "datasets", "list"], client_override=client)
        run_cli(["train", "datasets", "get", "ds_01"], client_override=client)
        run_cli(["train", "plans", "list"], client_override=client)
        run_cli(["train", "plans", "approve", "plan_01"], client_override=client)
        run_cli(["train", "plans", "submit", "plan_01"], client_override=client)

        # FCLI-08: Native training primitive sessions
        run_cli(["train", "sessions", "capabilities"], client_override=client)
        run_cli(["train", "sessions", "list"], client_override=client)
        run_cli(["train", "sessions", "futures", "ses_01"], client_override=client)
        run_cli(["train", "sessions", "checkpoints", "ses_01"], client_override=client)
        run_cli(["train", "sessions", "park", "ses_01"], client_override=client)
        run_cli(["train", "sessions", "resume", "ses_01"], client_override=client)
        run_cli(["train", "sessions", "close", "ses_01"], client_override=client)

        # FCLI-09: Eval gate fails closed when score < --min-score, passes when >=
        with pytest.raises(ValueError, match="EVAL_GATE_FAILED"):
            run_cli(
                ["eval", "run", "org/bench@1.0.0", "--model", "forlex/glm-5.3", "--min-score", "0.85"],
                client_override=client,
            )
        ok_eval = run_cli(
            ["eval", "run", "org/bench@1.0.0", "--model", "forlex/glm-5.3", "--min-score", "0.70"],
            client_override=client,
        )
        assert ok_eval["score"] == 0.72
        run_cli(
            ["traces", "ingest", "--source", "ci", "--prompt", "p", "--completion", "c", "--reward", "0.9"],
            client_override=client,
        )

        # FCLI-11 & FCLI-12: Templates, hosted apps, sandbox network/tunnel listing
        run_cli(["templates", "list"], client_override=client)
        run_cli(["templates", "dry-run", "legal/intake-v1"], client_override=client)
        run_cli(["apps", "list"], client_override=client)
        run_cli(["apps", "approvals", "claims-app"], client_override=client)
        run_cli(["apps", "decide", "claims-app", "apr_1", "--decision", "approve"], client_override=client)
        run_cli(["sandbox", "network", "list"], client_override=client)
        run_cli(["tunnel", "list", "--sandbox", "sbx_1"], client_override=client)
    finally:
        client.close()

    call_set = set(calls)
    assert ("GET", "/v1/training/primitives/capabilities") in call_set
    assert ("POST", "/v1/training/plans/plan_01:approve") in call_set
    assert ("POST", "/v1/templates/legal/intake-v1:dry-run") in call_set
    assert ("POST", "/v1/agents/apps/claims-app/approvals/apr_1/decide") in call_set
    assert ("GET", "/v1/sandboxes/networks") in call_set
    assert ("GET", "/v1/sandboxes/sbx_1/tunnels") in call_set


def test_fcli13_dac15_offline_helm_preflight_and_addons_catalog(tmp_path: Path) -> None:
    """FCLI-13 / DAC-15 / DAC-18: Offline helm preflight and addons list require zero credentials."""
    addons = run_cli(["clusters", "addons", "list"])
    assert {"kuberay-crds", "jobset", "kueue", "external-secrets"} <= {a["addonId"] for a in addons["addons"]}

    safe_file = tmp_path / "safe.yaml"
    safe_file.write_text(
        """
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inference-proxy
  namespace: tenant-app
spec:
  template:
    spec:
      securityContext:
        runAsNonRoot: true
      containers:
        - name: proxy
          image: nginx:1.27
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
""",
        encoding="utf-8",
    )
    ok_rep = run_cli(["clusters", "helm", "preflight", str(safe_file), "--strict"])
    assert ok_rep["verdict"] == "compatible"
    assert ok_rep["findingCount"] == 0

    bad_file = tmp_path / "tailscale.yaml"
    bad_file.write_text(
        """
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: tailscale-operator
rules:
  - apiGroups: ["admissionregistration.k8s.io"]
    resources: ["validatingadmissionpolicies"]
    verbs: ["create", "update"]
""",
        encoding="utf-8",
    )
    bad_rep = run_cli(["clusters", "helm", "preflight", str(bad_file)])
    assert bad_rep["verdict"] == "unsupported"
    assert any("DAC-19" in f["remediation"] for f in bad_rep["findings"])
    with pytest.raises(ValueError, match="HELM_PREFLIGHT_FAILED"):
        run_cli(["clusters", "helm", "preflight", str(bad_file), "--strict"])

    # JSON input also supported directly
    json_rep = analyze_rendered_helm_text(
        json.dumps(
            {
                "apiVersion": "rbac.authorization.k8s.io/v1",
                "kind": "ClusterRole",
                "metadata": {"name": "kuberay-operator"},
                "rules": [{"apiGroups": [""], "resources": ["secrets"], "verbs": ["get", "list"]}],
            }
        )
    )
    assert json_rep.verdict == "scoped_profile_available"

    # Explicit runAsUser: 0 rejected even when runAsNonRoot=true and allowPrivilegeEscalation=false
    root_uid_rep = analyze_rendered_helm_text(
        json.dumps(
            {
                "apiVersion": "apps/v1",
                "kind": "Deployment",
                "metadata": {"name": "sneaky-root", "namespace": "tenant-app"},
                "spec": {
                    "template": {
                        "spec": {
                            "securityContext": {"runAsNonRoot": True, "runAsUser": 0},
                            "containers": [
                                {
                                    "name": "app",
                                    "image": "python:3.13",
                                    "securityContext": {"runAsNonRoot": True, "allowPrivilegeEscalation": False},
                                }
                            ],
                        }
                    }
                },
            }
        )
    )
    assert root_uid_rep.verdict == "unsupported"
    assert any("runAsUser=0" in f.detail for f in root_uid_rep.findings)


def test_fcli14_full_30_of_30_scorecard_and_valid_ci_recipes() -> None:
    """FCLI-14: Scorecard reaches 30/30 (100% across all 6 scopes) and all 5 CI recipes pass bash -n & CLI parsing."""
    score = compute_coverage_scorecard()
    assert score["totalWorkflows"] == 30
    assert score["implementedWorkflows"] == 30
    assert score["overallCoveragePct"] == 100.0
    assert score["criticalCoveragePct"] == 100.0
    assert score["meetsCriticalTarget"] is True
    assert score["meetsOverallTarget"] is True
    assert score["meetsAllScopeTargets"] is True

    recipes = sorted(_RECIPES_DIR.glob("*.sh"))
    assert len(recipes) == 5
    parser = build_parser()
    parsed_cmd_count = 0
    for script in recipes:
        res = subprocess.run(["/bin/bash", "-n", str(script)], capture_output=True, text=True, check=False)
        assert res.returncode == 0, f"{script.name}: {res.stderr}"
        for raw_line in script.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            # Extract `forward ...` invocations including inside $() or trap quotes
            for segment in line.split("|"):
                seg = segment.strip()
                if "forward " not in seg:
                    continue
                idx = seg.find("forward ")
                cmd_part = seg[idx:].split(">")[0].strip()
                if cmd_part.endswith(')"'):
                    cmd_part = cmd_part[:-2].strip()
                elif cmd_part.endswith(")"):
                    cmd_part = cmd_part[:-1].strip()
                if cmd_part.count("'") % 2 == 1 and cmd_part.endswith("'"):
                    cmd_part = cmd_part[:-1].strip()
                if cmd_part.count('"') % 2 == 1 and cmd_part.endswith('"'):
                    cmd_part = cmd_part[:-1].strip()
                tokens = shlex.split(cmd_part)
                if tokens and tokens[0] == "forward":
                    subs = {"$MIN_SCORE": "0.85", "$MAX_ACU": "10"}
                    resolved_tokens = [subs.get(t, t) for t in tokens[1:]]
                    parsed = parser.parse_args(resolved_tokens)
                    assert parsed.command
                    parsed_cmd_count += 1
    assert parsed_cmd_count >= 18
