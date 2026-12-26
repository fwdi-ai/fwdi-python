"""Regression tests for AsyncForwardClient Model Factory parity (ENG-9281 / MF-11)."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest

from fwdi.client import AsyncForwardClient, ForwardClient

EXPECTED_MODEL_FACTORY_ASYNC_METHODS = (
    "submit_sft_job",
    "submit_rl_job",
    "submit_agentic_rl_job",
    "submit_pretrain_job",
    "submit_training_job",
    "list_training_jobs",
    "get_training_job",
    "pause_training_job",
    "resume_training_job",
    "cancel_training_job",
    "deploy_training_checkpoint",
    "get_training_report",
    "get_training_events",
    "get_training_checkpoints",
    "list_datasets",
    "get_dataset",
    "list_training_plans",
    "get_training_plan",
    "approve_training_plan",
    "submit_training_plan",
    "get_training_primitive_capabilities",
    "list_training_sessions",
    "get_training_session",
    "list_training_session_futures",
    "list_training_session_checkpoints",
    "park_training_session",
    "resume_training_session",
    "close_training_session",
    "list_volumes",
    "create_volume",
    "delete_volume",
    "list_traces",
    "ingest_trace",
    "promote_trace",
    "list_environments",
    "get_environment",
    "register_environment",
    "score_non_generative",
    "list_hosted_evals",
    "run_hosted_eval",
    "get_hosted_eval",
    "get_eval_leaderboard",
    "list_sandboxes",
    "get_sandbox",
    "create_sandbox",
    "exec_sandbox",
    "pause_sandbox",
    "resume_sandbox",
    "snapshot_sandbox",
    "fork_sandbox",
    "terminate_sandbox",
    "list_deployments",
    "get_deployment",
    "create_deployment",
    "delete_deployment",
    "get_entitlements_summary",
    "get_public_status",
)


def test_async_forward_client_exposes_all_model_factory_methods() -> None:
    for name in EXPECTED_MODEL_FACTORY_ASYNC_METHODS:
        assert hasattr(ForwardClient, name), f"Missing sync method ForwardClient.{name}"
        assert hasattr(AsyncForwardClient, name), f"Missing async method AsyncForwardClient.{name}"


def test_async_forward_client_model_factory_round_trips() -> None:
    seen: list[tuple[str, str, dict[str, Any] | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        seen.append((request.method, request.url.path, body))
        if request.url.path == "/v1/evaluations/hosted" and request.method == "GET":
            return httpx.Response(200, json={"runs": [{"id": "eval_run_1", "status": "completed"}]})
        if request.url.path == "/v1/traces" and request.method == "GET":
            return httpx.Response(200, json={"traces": [{"id": "tr_1"}, {"id": "tr_2"}]})
        return httpx.Response(200, json={"ok": True, "path": request.url.path})

    async def _run() -> None:
        transport = httpx.MockTransport(handler)
        async with AsyncForwardClient(
            base_url="https://api.fwdi.ai",
            grid_base_url="https://bff.fwdi.ai",
            api_key="fwdi_test",
            org_id="org_async_mf",
            transport=transport,
            grid_transport=transport,
        ) as client:
            assert (await client.list_training_jobs())["ok"] is True
            assert (await client.submit_pretrain_job({"baseModel": "Qwen/Qwen3.8-27B"}, idempotency_key="ik-1"))[
                "ok"
            ] is True
            assert (await client.pause_training_job("job_1", reason="budget"))["ok"] is True
            assert (await client.resume_training_job("job_1"))["ok"] is True
            assert (await client.deploy_training_checkpoint("job_1", step=200, mode="multi_lora"))["ok"] is True
            assert (await client.create_volume({"name": "vol-1", "sizeGib": 200}))["ok"] is True
            traces = await client.list_traces(source="agentic_os", max_reward=0.5, limit=1)
            assert len(traces["traces"]) == 1
            assert (await client.score_non_generative({"mode": "score", "input": "x", "reference": "y"}))["ok"] is True
            assert (await client.get_hosted_eval("eval_run_1"))["status"] == "completed"
            with pytest.raises(KeyError):
                await client.get_hosted_eval("eval_missing")
            assert (await client.create_sandbox({"image": "python:3.13"}))["ok"] is True
            assert (await client.fork_sandbox("sbx_1", count=2, prefix="rollout"))["ok"] is True
            assert (await client.get_entitlements_summary())["ok"] is True
            assert (await client.get_public_status())["ok"] is True

    asyncio.run(_run())
    paths = [path for _m, path, _b in seen]
    assert "/v1/training/pretrain" in paths
    assert "/v1/training/jobs/job_1:deploy" in paths
    assert "/v1/volumes" in paths
    assert "/v1/evaluations" in paths
    assert "/v1/access-control/entitlements/summary" in paths
