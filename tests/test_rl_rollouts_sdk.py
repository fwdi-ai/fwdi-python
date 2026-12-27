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
            org_id=srv.org_a_id,
        )
        try:
            pool = client.get_rl_rollout_pool(model="nemotron-3.5-bolt-e4b")
            assert pool["configured"] is True
            assert pool["activePolicyVersion"] == 0

            # Task without verifier_env_ref is refused with 422
            with pytest.raises(httpx.HTTPStatusError) as exc_info:
                client.execute_rl_rollouts(
                    {
                        "runId": "run_no_verifier",
                        "model": "nemotron-3.5-bolt-e4b",
                        "policyRevisionId": "rev_v0",
                        "policyVersion": 0,
                        "tasks": [{"taskId": "t1", "groupId": "g0", "siblingIndex": 0, "prompt": "Q"}],
                    }
                )
            assert exc_info.value.response.status_code == 422

            # Valid task with real verifier executes & returns retrievable receipt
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
            receipt = client.get_rl_rollout_receipt(batch["batchId"])
            assert receipt["batchId"] == batch["batchId"]
            assert receipt["accounting"]["completed"] == 1

            # Syncing a new policy revision updates activePolicyVersion reported by pool
            synced = client.sync_rl_policy_revision(
                "rev_v1",
                {"runId": "run_ok", "model": "nemotron-3.5-bolt-e4b", "policyVersion": 1},
            )
            assert synced["status"] == "active" and synced["policyVersion"] == 1
            assert client.get_rl_rollout_pool(model="nemotron-3.5-bolt-e4b")["activePolicyVersion"] == 1

            # Path traversal IDs rejected fail-closed before HTTP call
            with pytest.raises(ValueError, match="INVALID_PARTNER_NODE_ID"):
                client.get_rl_rollout_receipt("../other")
            with pytest.raises(ValueError, match="INVALID_PARTNER_NODE_ID"):
                client.sync_rl_policy_revision("../other", {})
        finally:
            client.close()

        async def _async_roundtrip() -> None:
            async with AsyncForwardClient(
                base_url=srv.base_url,
                grid_base_url=srv.base_url,
                api_key=srv.org_a_owner_key,
                org_id=srv.org_a_id,
            ) as aclient:
                apool = await aclient.get_rl_rollout_pool(model="nemotron-3.5-bolt-e4b")
                assert apool["configured"] is True
                abatch = await aclient.execute_rl_rollouts(
                    {
                        "runId": "run_async",
                        "model": "nemotron-3.5-bolt-e4b",
                        "policyRevisionId": "rev_v1",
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
                    {"runId": "run_async", "model": "nemotron-3.5-bolt-e4b", "policyVersion": 2},
                )
                assert async_sync["policyVersion"] == 2

        asyncio.run(_async_roundtrip())


def test_outside_trainer_example_runs_end_to_end_in_local_mode(capsys: pytest.CaptureFixture[str]) -> None:
    example_path = REPO_ROOT / "examples" / "own_trainer_rl_rollouts.py"
    spec = importlib.util.spec_from_file_location("own_trainer_rl_rollouts_example", example_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)

    rc = mod.main(["--local"])
    assert rc == 0
    out = capsys.readouterr().out
    assert '"batchId"' in out
    assert '"advantages"' in out
    assert '"policyVersion": 0' in out
