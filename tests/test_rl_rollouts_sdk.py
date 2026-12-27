"""Tests for Own-Trainer RL Rollouts SDK methods & outside-trainer example (ENG-10787)."""

from __future__ import annotations

import asyncio
import importlib.util
import sys
from pathlib import Path

import httpx
import pytest

from fwdi import AsyncForwardClient, ForwardClient
from fwdi.testing import LocalForwardServer

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_sync_and_async_rl_rollouts_sdk_against_local_server() -> None:
    with LocalForwardServer() as srv:
        client = ForwardClient(
            base_url=srv.base_url,
            grid_base_url=srv.base_url,
            api_key=srv.org_a_owner_key,
            client_id="",
            org_id=srv.org_a_id,
        )
        other_org_client = ForwardClient(
            base_url=srv.base_url,
            grid_base_url=srv.base_url,
            api_key=srv.org_b_owner_key,
            client_id="",
            org_id=srv.org_b_id,
        )
        try:
            pool = client.get_rl_rollout_pool(model="nemotron-3.5-bolt-e4b")
            assert pool["configured"] is True
            assert pool["activePolicyVersion"] == 0

            # Task without verifier_env_ref or malformed task item is refused with 422
            for bad_tasks in (
                [{"taskId": "t1", "groupId": "g0", "siblingIndex": 0, "prompt": "Q"}],
                ["not-a-dict"],
            ):
                with pytest.raises(httpx.HTTPStatusError) as exc_info:
                    client.execute_rl_rollouts(
                        {
                            "runId": "run_bad",
                            "model": "nemotron-3.5-bolt-e4b",
                            "policyRevisionId": "rev_v0",
                            "policyVersion": 0,
                            "tasks": bad_tasks,
                        }
                    )
                assert exc_info.value.response.status_code == 422

            # Mismatched body tenantId is refused with 403
            with pytest.raises(httpx.HTTPStatusError) as spoof_exc:
                client.execute_rl_rollouts(
                    {
                        "runId": "run_spoof",
                        "tenantId": srv.org_b_id,
                        "model": "nemotron-3.5-bolt-e4b",
                        "policyRevisionId": "rev_v0",
                        "policyVersion": 0,
                        "tasks": [
                            {
                                "taskId": "t1",
                                "groupId": "g0",
                                "siblingIndex": 0,
                                "prompt": "Q",
                                "metadata": {"verifier_env_ref": "forward/legal-citation-verifier@1.0.0"},
                            }
                        ],
                    }
                )
            assert spoof_exc.value.response.status_code == 403

            # Valid task with real verifier executes & returns retrievable receipt with sha256 & outputText
            batch = client.execute_rl_rollouts(
                {
                    "runId": "run_ok",
                    "model": "nemotron-3.5-bolt-e4b",
                    "policyRevisionId": "rev_v0",
                    "policyVersion": 0,
                    "sandboxRuntime": "gke_gvisor",
                    "tasks": [
                        {
                            "taskId": "t1",
                            "groupId": "g0",
                            "siblingIndex": 0,
                            "prompt": "Cite Art. 422",
                            "metadata": {
                                "verifier_env_ref": "forward/legal-citation-verifier@1.0.0",
                                "expected_signals": {"required_citations": ["Art. 422"]},
                            },
                        }
                    ],
                }
            )
            assert batch["status"] == "completed"
            assert batch["policyVersion"] == 0
            assert batch["receiptSha256"]
            receipt = client.get_rl_rollout_receipt(batch["batchId"])
            assert receipt["batchId"] == batch["batchId"]
            assert receipt["accounting"]["completed"] == 1
            assert receipt["episodes"][0]["outputText"]

            # Cross-tenant isolation: org_b cannot read org_a's receipt (404)
            with pytest.raises(httpx.HTTPStatusError) as cross_exc:
                other_org_client.get_rl_rollout_receipt(batch["batchId"])
            assert cross_exc.value.response.status_code == 404

            # Sync requires weightsUri (422 when missing) and updates activePolicyVersion & revisionId per pool
            with pytest.raises(httpx.HTTPStatusError) as missing_weights:
                client.sync_rl_policy_revision(
                    "rev_missing_w",
                    {"runId": "run_ok", "model": "nemotron-3.5-bolt-e4b", "policyVersion": 1},
                )
            assert missing_weights.value.response.status_code == 422

            synced = client.sync_rl_policy_revision(
                "rev_custom_v1",
                {
                    "runId": "run_ok",
                    "model": "nemotron-3.5-bolt-e4b",
                    "policyVersion": 1,
                    "weightsUri": "gs://fwdi-test/checkpoints/rev_custom_v1",
                    "poolId": "pool-a",
                },
            )
            assert synced["status"] == "active" and synced["policyVersion"] == 1 and synced["revisionSha256"]
            pool_a = client.get_rl_rollout_pool(model="nemotron-3.5-bolt-e4b", pool_id="pool-a")
            assert pool_a["activePolicyVersion"] == 1 and pool_a["revisionId"] == "rev_custom_v1"
            assert (
                client.get_rl_rollout_pool(model="nemotron-3.5-bolt-e4b", pool_id="pool-b")["activePolicyVersion"] == 0
            )

            # Path traversal IDs rejected fail-closed with specific field error codes before HTTP call
            with pytest.raises(ValueError, match="INVALID_BATCH_ID"):
                client.get_rl_rollout_receipt("../other")
            with pytest.raises(ValueError, match="INVALID_REVISION_ID"):
                client.sync_rl_policy_revision("../other", {})
        finally:
            client.close()
            other_org_client.close()

        async def _async_roundtrip() -> None:
            async with AsyncForwardClient(
                base_url=srv.base_url,
                grid_base_url=srv.base_url,
                api_key=srv.org_a_owner_key,
                client_id="",
                org_id=srv.org_a_id,
            ) as aclient:
                apool = await aclient.get_rl_rollout_pool(model="nemotron-3.5-bolt-e4b", pool_id="pool-a")
                assert apool["configured"] is True and apool["activePolicyVersion"] == 1
                abatch = await aclient.execute_rl_rollouts(
                    {
                        "runId": "run_async",
                        "model": "nemotron-3.5-bolt-e4b",
                        "poolId": "pool-a",
                        "policyRevisionId": "rev_custom_v1",
                        "policyVersion": 1,
                        "tasks": [
                            {
                                "taskId": "ta1",
                                "groupId": "ga0",
                                "siblingIndex": 0,
                                "prompt": "Cite Art. 422",
                                "metadata": {"verifier_env_ref": "forward/legal-citation-verifier@1.0.0"},
                            }
                        ],
                    }
                )
                areceipt = await aclient.get_rl_rollout_receipt(abatch["batchId"])
                assert areceipt["batchId"] == abatch["batchId"]
                async_sync = await aclient.sync_rl_policy_revision(
                    "rev_v2",
                    {
                        "runId": "run_async",
                        "model": "nemotron-3.5-bolt-e4b",
                        "policyVersion": 2,
                        "weightsUri": "gs://fwdi-test/checkpoints/rev_v2",
                        "poolId": "pool-a",
                    },
                )
                assert async_sync["policyVersion"] == 2

        asyncio.run(_async_roundtrip())


def test_outside_trainer_example_runs_end_to_end_in_local_mode(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # Ensure ambient OAuth service-account env vars do not break explicit api_key local execution
    monkeypatch.setenv("FWDI_CLIENT_ID", "ambient_client")
    monkeypatch.setenv("FWDI_CLIENT_SECRET", "ambient_secret")
    example_path = REPO_ROOT / "examples" / "own_trainer_rl_rollouts.py"
    spec = importlib.util.spec_from_file_location("own_trainer_rl_rollouts_example", example_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)

    rc = mod.main(["--local", "--run-id", "custom_run_42"])
    assert rc == 0
    out = capsys.readouterr().out
    assert '"batchId"' in out
    assert '"advantages"' in out
    assert '"policyVersion": 0' in out
