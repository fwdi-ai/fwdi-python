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
        if request.method == "GET" and path == "/v1/batches/batch_exp":
            return httpx.Response(200, json={"id": "batch_exp", "status": "expired"})
        if request.method == "POST" and path == "/v1/deployments":
            assert body is not None
            assert body["tier"] == "reserved"
            assert body["minReplicas"] == 2
            assert body["maxReplicas"] == 2
            assert "replicas" not in body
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
            run_cli(["batch", "wait", "batch_exp"], client_override=client, sleep_fn=lambda _s: None)["status"]
            == "expired"
        )
        assert (
            run_cli(
                [
                    "deployments",
                    "create",
                    "--name",
                    "legal-prod",
                    "--model",
                    "forlex/glm-5.3",
                    "--tier",
                    "reserved",
                    "--replicas",
                    "2",
                ],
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
    calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = str(request.url.path)
        body = (
            json.loads(request.content.decode("utf-8"))
            if request.content and request.headers.get("content-type", "").startswith("application/json")
            else None
        )
        calls.append((request.method, path, body))
        if request.method == "POST" and path == "/v1/evaluations/hosted":
            # Matches real HostedEvalRunRecord alias `meanReward`
            return httpx.Response(200, json={"id": "eval_gate_01", "status": "completed", "meanReward": 0.72})
        if request.method == "POST" and path == "/v1/training/plans/plan_01:approve":
            assert isinstance(body, dict), "approve_plan route requires a JSON dict body"
        if request.method == "POST" and path == "/v1/traces":
            assert body is not None
            assert body["episodeId"] == "ep_01"
            assert body["runId"] == "run_01"
            assert body["source"] == "inference"
        if request.method == "POST" and path == "/v1/agents/apps/claims-app/approvals/apr_1/decide":
            assert body is not None
            assert body["notes"] == "verified in CI"
            assert "note" not in body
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

        # FCLI-09: Eval gate fails closed when meanReward < --min-score, passes when >=
        with pytest.raises(ValueError, match="EVAL_GATE_FAILED"):
            run_cli(
                ["eval", "run", "org/bench@1.0.0", "--model", "forlex/glm-5.3", "--min-score", "0.85"],
                client_override=client,
            )
        ok_eval = run_cli(
            ["eval", "run", "org/bench@1.0.0", "--model", "forlex/glm-5.3", "--min-score", "0.70"],
            client_override=client,
        )
        assert ok_eval["meanReward"] == 0.72
        run_cli(
            [
                "traces",
                "ingest",
                "--source",
                "inference",
                "--episode-id",
                "ep_01",
                "--run-id",
                "run_01",
                "--model",
                "forlex/glm-5.3",
                "--prompt",
                "p",
                "--completion",
                "c",
                "--reward",
                "0.9",
            ],
            client_override=client,
        )

        # FCLI-11 & FCLI-12: Templates, hosted apps, sandbox network/tunnel listing
        run_cli(["templates", "list"], client_override=client)
        run_cli(["templates", "dry-run", "legal/intake-v1"], client_override=client)
        run_cli(["apps", "list"], client_override=client)
        run_cli(["apps", "approvals", "claims-app"], client_override=client)
        run_cli(
            ["apps", "decide", "claims-app", "apr_1", "--decision", "approve", "--note", "verified in CI"],
            client_override=client,
        )
        run_cli(["sandbox", "network", "list"], client_override=client)
        run_cli(["sandbox", "create", "--name", "regional"], client_override=client)
        run_cli(["sandbox", "create", "python:3.13-slim"], client_override=client)
        run_cli(["sandbox", "create", "--image", "registry.example/python:1"], client_override=client)
        run_cli(["tunnel", "list", "--sandbox", "sbx_1"], client_override=client)
    finally:
        client.close()

    call_set = {(m, p) for m, p, _ in calls}
    assert ("GET", "/v1/training/primitives/capabilities") in call_set
    assert ("POST", "/v1/training/plans/plan_01:approve") in call_set
    assert ("POST", "/v1/templates/legal/intake-v1:dry-run") in call_set
    assert ("POST", "/v1/agents/apps/claims-app/approvals/apr_1/decide") in call_set
    assert ("GET", "/v1/sandboxes/networks") in call_set
    creates = [body for method, path, body in calls if method == "POST" and path == "/v1/sandboxes" and body]
    regional, positional, flagged = creates
    assert regional["name"] == "regional" and "image" not in regional
    assert positional["image"] == "python:3.13-slim"
    assert flagged["image"] == "registry.example/python:1"
    assert ("GET", "/v1/sandboxes/sbx_1/tunnels") in call_set


def test_fcli13_dac15_offline_helm_preflight_and_addons_catalog(tmp_path: Path) -> None:
    """FCLI-13 / DAC-15 / DAC-18: Offline helm preflight and addons list require zero credentials."""
    addons = run_cli(["clusters", "addons", "list"])
    by_id = {a["addonId"]: a for a in addons["addons"]}
    assert {"kuberay-crds", "jobset", "kueue", "external-secrets", "tailscale-operator"} <= set(by_id)
    assert by_id["kuberay-crds"]["version"] == "1.7.2"
    assert by_id["jobset"]["version"] == "0.13.0"
    assert by_id["kueue"]["version"] == "0.20.5"
    assert by_id["external-secrets"]["version"] == "0.16.1"
    assert by_id["tailscale-operator"]["version"] == "1.106.5"
    for addon_id in ("kuberay-crds", "jobset", "kueue", "external-secrets", "tailscale-operator"):
        assert (
            by_id[addon_id]["chartRef"] == f"oci://us-central1-docker.pkg.dev/fwdi-grid-test/managed-addons/{addon_id}"
        )
        assert by_id[addon_id]["chartSha256"].startswith("sha256:")
        assert len(by_id[addon_id]["chartSha256"]) == 71
        assert by_id[addon_id]["imageDigest"].startswith("sha256:")
        assert len(by_id[addon_id]["imageDigest"]) == 71
        assert by_id[addon_id]["verifiedEnvironments"] == ["test", "prod"]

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


@pytest.mark.parametrize(
    ("status", "exit_code", "snapshot", "expected"),
    [("running", 1, True, 1), ("running", 0, False, 0), ("running", 0, True, 0), ("stopped", 0, False, 1)],
)
def test_fcli14_recipe04_checks_readiness_and_always_cleans_up(
    tmp_path: Path, status: str, exit_code: int, snapshot: bool, expected: int
) -> None:
    """A different running sandbox cannot authorize execution or a snapshot of the new sandbox."""
    log_file = tmp_path / "calls.log"
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    fwd = fake_bin / "forward"
    fwd.write_text(
        f"""#!/usr/bin/env bash
echo "$*" >> "{log_file}"
case "$*" in
  *"sandbox create"*) echo '{{"id":"sbx_recipe_04"}}' ;;
  *"sandbox list"*)
    echo '{{"sandboxes":[{{"id":"other","status":"running"}},{{"id":"sbx_recipe_04","status":"{status}"}}]}}'
    ;;
  *"sandbox exec"*) echo '{{"exitCode":{exit_code}}}' ;;
  *) echo '{{"ok":true}}' ;;
esac
""",
        encoding="utf-8",
    )
    fwd.chmod(0o755)
    import os

    env = dict(os.environ)
    env["PATH"] = f"{fake_bin}:{env.get('PATH', '')}"
    env["FORWARD_API_KEY"] = "fwk_" + "recipe04_test"
    env["FWDI_SANDBOX_SNAPSHOT"] = "1" if snapshot else "0"
    recipe = _RECIPES_DIR / "04_sandbox_exec_cleanup.sh"
    res = subprocess.run(["/bin/bash", str(recipe)], env=env, capture_output=True, text=True, check=False)
    assert res.returncode == expected, res.stderr
    logged = log_file.read_text(encoding="utf-8")
    assert "python:3.12-slim" not in logged
    assert ("sandbox exec sbx_recipe_04" in logged) == (status == "running")
    assert ("sandbox snapshot" in logged) == (snapshot and expected == 0)
    assert "sandbox terminate sbx_recipe_04" in logged


def test_fcli14_recipe01_and_recipe02_fail_on_unsuccessful_batch_or_training(tmp_path: Path) -> None:
    """Recipes 01 and 02 must reject failed batches and failed training jobs instead of continuing."""
    import os

    # Recipe 01: failed batch downloads error_file_id, exits non-zero, and cleans up input file via EXIT trap
    r1_log = tmp_path / "r1.log"
    r1_bin = tmp_path / "bin1"
    r1_bin.mkdir()
    (r1_bin / "forward").write_text(
        f"""#!/usr/bin/env bash
echo "$*" >> "{r1_log}"
case "$*" in
  *"files upload"*) echo '{{"id":"file_in_r1"}}' ;;
  *"batch submit"*) echo '{{"id":"batch_r1","status":"failed","error_file_id":"file_err_r1"}}' ;;
  *) echo '{{"ok":true}}' ;;
esac
""",
        encoding="utf-8",
    )
    (r1_bin / "forward").chmod(0o755)
    req_file = tmp_path / "in.jsonl"
    req_file.write_text('{"custom_id":"1"}\n', encoding="utf-8")
    env1 = {**os.environ, "PATH": f"{r1_bin}:{os.environ.get('PATH', '')}", "FORWARD_API_KEY": "fwk_" + "r1_test"}
    res1 = subprocess.run(
        ["/bin/bash", str(_RECIPES_DIR / "01_file_batch.sh"), str(req_file), str(tmp_path / "out1")],
        env=env1,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res1.returncode == 1
    r1_logged = r1_log.read_text(encoding="utf-8")
    assert "files download file_err_r1" in r1_logged
    assert "files delete file_in_r1" in r1_logged

    # Recipe 02: polls `train status --follow` and aborts before `eval run` when training fails
    r2_log = tmp_path / "r2.log"
    r2_bin = tmp_path / "bin2"
    r2_bin.mkdir()
    (r2_bin / "forward").write_text(
        f"""#!/usr/bin/env bash
echo "$*" >> "{r2_log}"
case "$*" in
  *"train submit"*) echo '{{"id":"job_r2"}}' ;;
  *"train status"*) echo '{{"id":"job_r2","status":"failed"}}' ;;
  *) echo '{{"ok":true}}' ;;
esac
""",
        encoding="utf-8",
    )
    (r2_bin / "forward").chmod(0o755)
    toml_file = tmp_path / "train.toml"
    toml_file.write_text('model = "forlex/glm-5.3"\n', encoding="utf-8")
    env2 = {**os.environ, "PATH": f"{r2_bin}:{os.environ.get('PATH', '')}", "FORWARD_API_KEY": "fwk_" + "r2_test"}
    res2 = subprocess.run(
        ["/bin/bash", str(_RECIPES_DIR / "02_dataset_train_eval_gate.sh"), str(toml_file), "org/bench@1", "m1"],
        env=env2,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res2.returncode == 1
    r2_logged = r2_log.read_text(encoding="utf-8")
    assert "train status job_r2 --follow" in r2_logged
    assert "eval run" not in r2_logged

    # Recipe 03: rejects failed/awaiting_approval agent run and scopes idempotency key per invocation
    r3_log = tmp_path / "r3.log"
    r3_bin = tmp_path / "bin3"
    r3_bin.mkdir()
    (r3_bin / "forward").write_text(
        f"""#!/usr/bin/env bash
echo "$*" >> "{r3_log}"
case "$*" in
  *"agent run"*) echo '{{"runId":"run_r3","status":"failed"}}' ;;
  *) echo '{{"ok":true}}' ;;
esac
""",
        encoding="utf-8",
    )
    (r3_bin / "forward").chmod(0o755)
    env3 = {**os.environ, "PATH": f"{r3_bin}:{os.environ.get('PATH', '')}", "FORWARD_API_KEY": "fwk_" + "r3_test"}
    res3 = subprocess.run(
        ["/bin/bash", str(_RECIPES_DIR / "03_agent_delegate_receipt.sh"), "goal A", "5"],
        env=env3,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res3.returncode == 1
    res3b = subprocess.run(
        ["/bin/bash", str(_RECIPES_DIR / "03_agent_delegate_receipt.sh"), "goal B", "5"],
        env=env3,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res3b.returncode == 1
    r3_run_lines = [ln for ln in r3_log.read_text(encoding="utf-8").splitlines() if "agent run" in ln]
    assert len(r3_run_lines) == 2
    assert r3_run_lines[0] != r3_run_lines[1]

    # YAML flow-style mapping starting with `{` falls back cleanly to YAML parsing
    flow_rep = analyze_rendered_helm_text("{apiVersion: v1, kind: ConfigMap, metadata: {name: settings}}")
    assert flow_rep.verdict == "compatible"
    assert flow_rep.object_count == 1
