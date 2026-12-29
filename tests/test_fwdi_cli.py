"""Tests for standalone public `fwdi` CLI & SDK (ENG-8848, ENG-8849)."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from fwdi import ForwardClient, __version__, run_cli
from fwdi.cli import _resolve_client, build_parser


def _mock_client(
    recorded: list[tuple[str, str, str, dict[str, object] | None]],
) -> ForwardClient:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        recorded.append((request.method, str(request.url.host), str(request.url.path), body))
        if request.method == "GET" and request.url.path == "/v1/traces":
            return httpx.Response(
                200,
                json={
                    "traces": [
                        {
                            "id": "trc_1",
                            "tenantId": "tnt_demo",
                            "source": "agentic_os",
                            "episodeId": "ep_1",
                            "runId": "run_1",
                            "modelId": "forlex/glm-5.3",
                            "redactedPrompt": "Check Art. 422",
                            "redactedCompletion": "Art. 422 applies.",
                            "reward": 0.2,
                            "familyId": "fam-legal-01",
                            "partition": "test",
                        },
                        {
                            "id": "trc_2",
                            "tenantId": "tnt_demo",
                            "source": "agentic_os",
                            "episodeId": "ep_2",
                            "runId": "run_2",
                            "modelId": "forlex/glm-5.3",
                            "redactedPrompt": "Reconcile INV-402",
                            "redactedCompletion": "Reconciled.",
                            "reward": 0.4,
                            "familyId": "fam-erp-02",
                            "partition": "test",
                        },
                    ]
                },
            )
        if request.method == "GET" and request.url.path == "/v1/sandboxes/sbx_9f2a":
            return httpx.Response(
                200,
                json={"id": "sbx_9f2a", "status": "running", "sshEndpoint": "ssh://sbx_9f2a@ssh.fwdi.ai:2222"},
            )
        return httpx.Response(200, json={"ok": True, "method": request.method, "path": request.url.path})

    return ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_" + "unit_test_key",
        org_id="org_demo",
        transport=httpx.MockTransport(handler),
    )


def test_fwdi_version_and_env_var_compatibility(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    parser = build_parser()
    with pytest.raises(SystemExit) as exc_info:
        parser.parse_args(["--version"])
    assert exc_info.value.code == 0

    monkeypatch.delenv("FORWARD_API_KEY", raising=False)
    monkeypatch.setenv("FORLEX_API_KEY", "fwk_" + "from_forlex_env")
    monkeypatch.setenv("FORWARD_API_BASE", "https://api.fwdi.ai/v1")
    monkeypatch.setenv("FORWARD_ORG_ID", "org_env_42")
    args = parser.parse_args(["models", "list"])
    client = _resolve_client(args, config_path=tmp_path / "missing.json")
    try:
        assert client.base_url == "https://api.fwdi.ai"
        assert client.grid_base_url == "https://bff.fwdi.ai"
        assert client._client.headers["Authorization"] == "Bearer " + "fwk_" + "from_forlex_env"
        assert client._client.headers["X-Organization-Id"] == "org_env_42"
        assert client._grid_client.headers["X-Organization-Id"] == "org_env_42"
        assert client._client.headers["X-Forward-Org-Id"] == "org_env_42"
    finally:
        client.close()
    assert __version__ == "0.10.0"


def test_fwdi_docs_aligned_commands(tmp_path: Path) -> None:
    calls: list[tuple[str, str, str, dict[str, object] | None]] = []
    client = _mock_client(calls)
    try:
        # sandbox ssh + tunnel start
        ssh_res = run_cli(["sandbox", "ssh", "sbx_9f2a"], client_override=client)
        assert ssh_res["sshEndpoint"] == "ssh://sbx_9f2a@ssh.fwdi.ai:2222"
        run_cli(["tunnel", "start", "--sandbox", "sbx_9f2a", "--port", "8000"], client_override=client)

        # env push computes real sha256 directory digest and forwards executable tasks
        env_dir = tmp_path / "contract-verifier"
        env_dir.mkdir()
        (env_dir / "verifier.py").write_text("def score(): return 1.0\n", encoding="utf-8")
        (env_dir / "tasks.jsonl").write_text(
            json.dumps(
                {
                    "task_id": "cv-01",
                    "prompt": "Audit Art. 422 good faith.",
                    "family_id": "legal",
                    "expectedSignals": {"required_citations": ["Art. 422"]},
                }
            )
            + "\n",
            encoding="utf-8",
        )
        (env_dir / "forward-env.json").write_text(
            json.dumps(
                {
                    "slug": "org/contract-verifier",
                    "name": "Contract Verifier",
                    "version": "1.2.0",
                    "verifierPack": "legal_citation",
                }
            ),
            encoding="utf-8",
        )
        run_cli(["env", "push", str(env_dir), "--visibility", "private"], client_override=client)

        # env push fails closed when directory has no executable tasks
        empty_env_dir = tmp_path / "empty-env"
        empty_env_dir.mkdir()
        (empty_env_dir / "README.md").write_text("no tasks\n", encoding="utf-8")
        with pytest.raises(ValueError, match="no executable tasks"):
            run_cli(["env", "push", str(empty_env_dir)], client_override=client)

        # positional eval run with --hosted --follow --baseline --concurrency
        run_cli(
            [
                "eval",
                "run",
                "org/contract-verifier@1.2.0",
                "--model",
                "forlex/glm-5.3",
                "--seeds",
                "3",
                "--concurrency",
                "64",
                "--baseline",
                "eval_71c2",
                "--hosted",
                "--follow",
            ],
            client_override=client,
        )

        # traces export-env reads TraceRecord.redactedPrompt (by_alias=True)
        out_dir = tmp_path / "hard-cases"
        exp = run_cli(
            ["traces", "export-env", "--filter", "reward<0.5", "--out", str(out_dir)],
            client_override=client,
        )
        assert exp["status"] == "exported" and exp["taskCount"] == 2
        assert (out_dir / "tasks.jsonl").is_file()
        assert (out_dir / "forward-env.json").is_file()
        exported_rows = [
            json.loads(line) for line in (out_dir / "tasks.jsonl").read_text(encoding="utf-8").splitlines() if line
        ]
        assert [row["prompt"] for row in exported_rows] == ["Check Art. 422", "Reconcile INV-402"]
        assert [row["family_id"] for row in exported_rows] == ["fam-legal-01", "fam-erp-02"]
        # Observed failed trace completions stay diagnostic metadata, never gold expectedCompletion
        assert all("expectedCompletion" not in row for row in exported_rows)
        assert [row["metadata"]["observedCompletion"] for row in exported_rows] == ["Art. 422 applies.", "Reconciled."]
        with pytest.raises(ValueError, match="missing gold grading signals"):
            run_cli(["env", "push", str(out_dir)], client_override=client)

        # train submit TOML + status (normalizes flat TOML into UnifiedTrainingSubmitRequest envelope; rejects --volume)
        toml_file = tmp_path / "rl.toml"
        toml_file.write_text(
            'mode = "rl"\nbaseModel = "zai-org/GLM-5.3-Flash-BF16"\noutputUri = "gs://fwdi-demo/rl-out"\n'
            'gpu_count = 2\n[spec]\ngpuPoolId = "h100"\nmax_runtime_seconds = 10800\n',
            encoding="utf-8",
        )
        ambiguous = tmp_path / "ambiguous.toml"
        ambiguous.write_text(toml_file.read_text(encoding="utf-8") + 'gpuType = "l4"\n', encoding="utf-8")
        with pytest.raises(ValueError, match="Conflicting training values for gpuType"):
            run_cli(["train", "submit", str(ambiguous)], client_override=client)
        with pytest.raises(ValueError, match="Persistent volume attachment"):
            run_cli(["train", "submit", str(toml_file), "--volume", "legal-rl-v2"], client_override=client)
        assert not any(p == "/v1/training/jobs" for _m, _h, p, _b in calls)
        run_cli(["train", "submit", str(toml_file)], client_override=client)
        run_cli(["train", "status", "run_84ab"], client_override=client)
    finally:
        client.close()

    call_paths = {(m, p) for m, _h, p, _b in calls}
    assert ("GET", "/v1/sandboxes/sbx_9f2a") in call_paths
    assert ("POST", "/v1/sandboxes/sbx_9f2a/tunnels") in call_paths
    assert ("POST", "/v1/environments") in call_paths
    assert ("POST", "/v1/evaluations/hosted") in call_paths
    assert ("GET", "/v1/traces") in call_paths
    assert ("POST", "/v1/training/jobs") in call_paths
    assert ("GET", "/v1/training/jobs/run_84ab") in call_paths

    env_push_body = next(b for m, _h, p, b in calls if (m, p) == ("POST", "/v1/environments"))
    assert env_push_body is not None
    assert env_push_body["visibility"] == "org_private"
    assert env_push_body["verifierPack"] == "legal_citation"
    assert env_push_body["taskCount"] == 1
    assert env_push_body["promotedExamples"] == [
        {
            "taskId": "cv-01",
            "prompt": "Audit Art. 422 good faith.",
            "familyId": "legal",
            "partition": "test",
            "expectedSignals": {"required_citations": ["Art. 422"]},
        }
    ]
    assert str(env_push_body["ociImageDigest"]).startswith("sha256:")
    assert len(str(env_push_body["ociImageDigest"])) == 71

    train_body = next(b for m, _h, p, b in calls if (m, p) == ("POST", "/v1/training/jobs"))
    assert train_body == {
        "kind": "rl",
        "spec": {
            "baseModel": "zai-org/GLM-5.3-Flash-BF16",
            "outputUri": "gs://fwdi-demo/rl-out",
            "gpuType": "h100",
            "gpuCount": 2,
            "maxRuntimeSeconds": 10800,
        },
    }
