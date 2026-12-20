"""Phase 2 end-to-end tests: Auto-Training, Artifacts, Traces & Compute Validation/Lifecycle (ENG-9606)."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from fwdi import AsyncForwardClient, ForwardClient, LocalForwardServer, cli_main


def _run_json(
    argv: list[str],
    *,
    srv: LocalForwardServer,
    api_key: str,
    org_id: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> tuple[int, Any]:
    _ = capsys
    monkeypatch.setenv("FORWARD_BASE_URL", srv.base_url)
    monkeypatch.setenv("FORWARD_GRID_URL", srv.base_url)
    monkeypatch.setenv("FORWARD_API_KEY", api_key)
    monkeypatch.setenv("FORWARD_GRID_TOKEN", api_key)
    monkeypatch.setenv("FORWARD_ORG_ID", org_id)
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = cli_main(["--output", "json", *argv])
    raw = out.getvalue().strip() or err.getvalue().strip()
    return rc, (json.loads(raw) if raw.startswith(("{", "[")) else raw)


def test_phase2_autotraining_and_artifacts_cli_and_sdk_parity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with LocalForwardServer() as srv:
        # 1. Dataset imports lifecycle (upload-endpoint, preview, preview-get, evidence, review, create, get)
        rc, up = _run_json(
            ["train", "dataset-imports", "upload-endpoint", "--filename", "corpus.jsonl", "--kind", "sft"],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and "uploadUrl" in up

        import_spec = tmp_path / "import_spec.json"
        import_spec.write_text(
            json.dumps({"source_uri": "gs://demo/train.jsonl", "spec": {"kind": "sft"}}), encoding="utf-8"
        )
        rc, prev = _run_json(
            ["train", "dataset-imports", "preview", "--spec-file", str(import_spec)],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and prev["status"] == "preview_ready"
        imp_id = prev["importId"]

        rc, pg = _run_json(
            ["train", "dataset-imports", "preview-get", imp_id],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and pg["importId"] == imp_id

        # Cross-org isolation on import preview -> 404
        rc_xb, _ = _run_json(
            ["train", "dataset-imports", "preview-get", imp_id],
            srv=srv,
            api_key=srv.org_b_owner_key,
            org_id=srv.org_b_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc_xb != 0

        rc, ev = _run_json(
            ["train", "dataset-imports", "evidence", imp_id, "--name", "train.jsonl", "--limit", "10"],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and ev["total"] == 1

        rc, rev = _run_json(
            [
                "train",
                "dataset-imports",
                "review",
                imp_id,
                "--row-id",
                "r1",
                "--note",
                "Verified OCR rows",
            ],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and rev["extractionReviewed"] is True

        rc, created_imp = _run_json(
            ["train", "dataset-imports", "create", "--spec-file", str(import_spec)],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and created_imp["status"] == "registered"
        rc, fetched_imp = _run_json(
            ["train", "dataset-imports", "get", created_imp["importId"]],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and fetched_imp["importId"] == created_imp["importId"]

        # 2. Synthetic dataset generations + generation-runs + datasets policy/card/upload/render-samples
        gen_spec = tmp_path / "gen_spec.json"
        gen_spec.write_text(json.dumps({"source_dataset_id": "ds_01", "generation": {"count": 10}}), encoding="utf-8")
        rc, dgen = _run_json(
            ["train", "dataset-generations", "create", "--spec-file", str(gen_spec)],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and dgen["draftSha256"]
        rc, dgen_got = _run_json(
            ["train", "dataset-generations", "get", dgen["generationId"]],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and dgen_got["generationId"] == dgen["generationId"]
        rc, dgen_dec = _run_json(
            [
                "train",
                "dataset-generations",
                "decide",
                dgen["generationId"],
                "--draft-sha256",
                dgen["draftSha256"],
                "--decisions-json",
                '[{"rowId":"r1","decision":"approve"}]',
            ],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and dgen_dec["status"] == "decided"

        rc, pol_set = _run_json(
            ["train", "datasets", "policy-set", "ds_01", "--spec-json", '{"grants":["sft"]}'],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and pol_set["grants"] == ["sft"]
        rc, pol_get = _run_json(
            ["train", "datasets", "policy-get", "ds_01"],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and pol_get["grants"] == ["sft"]
        rc, card = _run_json(
            ["train", "datasets", "card", "ds_01"],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and card["datasetId"] == "ds_01"
        rc, ds_up = _run_json(
            ["train", "datasets", "upload-endpoint", "--filename", "data.jsonl", "--kind", "sft"],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and "uploadUrl" in ds_up
        rc, ds_comp = _run_json(
            [
                "train",
                "datasets",
                "complete-upload",
                ds_up["datasetId"],
                "--spec-json",
                '{"sha256":"' + "a" * 64 + '"}',
            ],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and ds_comp["status"] == "ready"
        rc, ds_rnd = _run_json(
            ["train", "datasets", "render-samples", "ds_01", "--limit", "3"],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and len(ds_rnd["samples"]) == 1

        rc, grun = _run_json(
            [
                "train",
                "generation-runs",
                "create",
                "--spec-json",
                '{"source_dataset_id":"ds_01","idempotency_key":"idem_12345678","generation":{}}',
            ],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and grun["previewSha256"]
        rid = grun["runId"]
        rc, grun_ctl = _run_json(
            ["train", "generation-runs", "control", rid, "--expected-revision", "1", "--action", "approve"],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and grun_ctl["status"] == "action_approve"
        rc, grun_pub = _run_json(
            ["train", "generation-runs", "publish", rid],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and grun_pub["status"] == "published"

        # 3. Auto-Training preview, plans, trials, artifacts, promotion, scoreboard, reward-curve, async-rl, traces
        rc, aprev = _run_json(
            ["train", "auto", "preview", "--spec-json", '{"dataset_id":"ds_01","intent":{"task":"sft"}}'],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and aprev["admitted"] is True
        rc, aplan = _run_json(
            ["train", "auto", "plans-create", "--spec-json", '{"dataset_id":"ds_01","intent":{"task":"sft"}}'],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        pid = aplan["planId"]
        assert rc == 0 and aplan["status"] == "pending_approval"
        rc, _ = _run_json(
            ["train", "auto", "plans-approve", pid, "--notes", "ok"],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0
        rc, asub = _run_json(
            ["train", "auto", "plans-submit", pid],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and asub["status"] == "submitted"
        rc, trials = _run_json(
            ["train", "auto", "trials-list", pid],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        t0 = trials["trials"][0]
        rc, tctl = _run_json(
            [
                "train",
                "auto",
                "trials-control",
                pid,
                t0["jobId"],
                "--action",
                "pause",
                "--expected-version",
                t0["version"],
            ],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and tctl["action"] == "pause"

        rc, arts = _run_json(
            ["train", "artifacts", "list"],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        aid = arts["artifacts"][0]["id"]
        rc, art_prm = _run_json(
            ["train", "artifacts", "promote", aid, "--target-profile", "prod-lora"],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and art_prm["status"] == "activated"
        rc, act = _run_json(
            ["train", "activation-requests", "get", art_prm["requestId"]],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and act["artifactId"] == aid

        with ForwardClient(
            api_key=srv.org_a_owner_key,
            base_url=srv.base_url,
            grid_base_url=srv.base_url,
            grid_token=srv.org_a_owner_key,
            org_id=srv.org_a_id,
        ) as sdk_a:
            created_job = sdk_a.submit_training_job({"model": "open/qwen3.8-flash", "datasetId": "ds_01"})
        jid = created_job["id"]

        rc, sb = _run_json(
            ["train", "scoreboard", jid],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and sb["meanScore"] == pytest.approx(0.91)
        rc_xb_sb, _ = _run_json(
            ["train", "scoreboard", jid],
            srv=srv,
            api_key=srv.org_b_owner_key,
            org_id=srv.org_b_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc_xb_sb != 0
        rc, rcurve = _run_json(
            ["train", "reward-curve", jid],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and len(rcurve["points"]) == 2
        rc, arl = _run_json(
            [
                "train",
                "async-rl",
                "step",
                "--spec-json",
                '{"runId":"arl_1","environmentSlug":"demo","candidateOutputs":["ok"]}',
            ],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and arl["status"] == "scored"
        rc, trl = _run_json(
            ["traces", "export-rollouts", "--source", "inference", "--target-dataset", "rl-ds-1"],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and trl["status"] == "exported"


def test_phase2_compute_lifecycle_and_validation_runs_with_tenant_and_rbac_guards(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with LocalForwardServer() as srv:
        # Member cannot create cluster (403)
        rc_mem, _ = _run_json(
            ["clusters", "create", "--name", "denied-clu", "--gpu", "b200", "--gpus", "8"],
            srv=srv,
            api_key=srv.org_a_member_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc_mem != 0

        # Owner creates cluster
        rc, clu = _run_json(
            [
                "clusters",
                "create",
                "--name",
                "phase2-b200",
                "--gpu",
                "b200",
                "--gpus",
                "8",
                "--term-months",
                "12",
                "--storage-tier",
                "rapid_zonal_elastic",
            ],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and clu["name"] == "phase2-b200"
        cid = clu["id"]

        # Storage + firewall + upgrade paths/trigger/status/rollback
        rc, sto = _run_json(
            [
                "clusters",
                "storage",
                "update",
                cid,
                "--storage-tier",
                "rapid_zonal_elastic",
                "--rapid-cache-enabled",
                "true",
            ],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and sto["rapidCacheEnabled"] is True

        rc, fw = _run_json(
            ["clusters", "firewall", "update", cid, "--cidr", "198.51.100.0/24"],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and fw["firewall"]["authorizedCidrs"] == ["198.51.100.0/24"]

        rc, paths = _run_json(
            ["clusters", "upgrade", "paths", cid, "--track", "lts"],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and len(paths["paths"]) == 1

        # Upgrade trigger fails closed without --confirm
        rc_noconf, _ = _run_json(
            ["clusters", "upgrade", "trigger", cid, "--track", "lts"],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc_noconf != 0

        rc, upg = _run_json(
            ["clusters", "upgrade", "trigger", cid, "--track", "lts", "--confirm"],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and upg["status"] == "SUCCEEDED"
        rc, upg_st = _run_json(
            ["clusters", "upgrade", "status", cid, upg["operationId"]],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and upg_st["operationId"] == upg["operationId"]
        rc, upg_rb = _run_json(
            ["clusters", "upgrade", "rollback", cid, upg["upgradeId"]],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and upg_rb["status"] == "ROLLED_BACK"

        # Validation runs 8/8 lifecycle
        rc, vrun = _run_json(
            ["clusters", "validation", "create", cid, "--customer-reference", "REF-42"],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and vrun["cluster_id"] == cid
        rid = vrun["run_id"]

        # Cross-org B cannot access Org A validation run -> 404
        rc_xb, _ = _run_json(
            ["clusters", "validation", "get", cid, rid],
            srv=srv,
            api_key=srv.org_b_owner_key,
            org_id=srv.org_b_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc_xb != 0

        exp_out = tmp_path / "export.json"
        rc, exp_res = _run_json(
            ["clusters", "validation", "export", cid, rid, "--format", "json", "--out", str(exp_out)],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and exp_out.is_file() and exp_res["byteLength"] > 0

        art_out = tmp_path / "summary.json"
        rc, art_res = _run_json(
            ["clusters", "validation", "artifact-download", cid, rid, "art_summary", "--out", str(art_out)],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and art_out.is_file() and art_res["status"] == "downloaded"

        rc, ho = _run_json(
            [
                "clusters",
                "validation",
                "handoff",
                cid,
                rid,
                "--action",
                "acknowledge",
                "--package-sha256",
                vrun["package_sha256"],
            ],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and ho["handoff_state"] == "acknowledge"

        meta_file = tmp_path / "gcat_meta.json"
        meta_file.write_text(json.dumps({"reportVersion": "1.0"}), encoding="utf-8")
        rep_file = tmp_path / "report.json"
        rep_file.write_text('{"passed":true}', encoding="utf-8")
        rc, acc = _run_json(
            [
                "clusters",
                "validation",
                "customer-acceptance",
                cid,
                rid,
                "--metadata-file",
                str(meta_file),
                "--artifact",
                f"report.json={rep_file}",
            ],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and acc["customer_acceptance_imported"] is True

        rc, can = _run_json(
            ["clusters", "validation", "cancel", cid, rid],
            srv=srv,
            api_key=srv.org_a_owner_key,
            org_id=srv.org_a_id,
            monkeypatch=monkeypatch,
            capsys=capsys,
        )
        assert rc == 0 and can["status"] == "cancelled"


@pytest.mark.asyncio
async def test_phase2_async_client_parity() -> None:
    with LocalForwardServer() as srv:
        async with AsyncForwardClient(
            api_key=srv.org_a_owner_key,
            base_url=srv.base_url,
            grid_base_url=srv.base_url,
            grid_token=srv.org_a_owner_key,
            org_id=srv.org_a_id,
        ) as client:
            prev = await client.preview_auto_training({"dataset_id": "ds_async", "intent": {"task": "sft"}})
            assert prev["admitted"] is True
            arts = await client.list_training_artifacts()
            assert arts["artifacts"]
            clu = await client.create_cluster({"name": "async-b200", "acceleratorType": "b200", "xpuCount": 8})
            vrun = await client.create_cluster_validation_run(clu["id"], customer_reference="ASYNC-1")
            raw = await client.export_cluster_validation_run(clu["id"], vrun["run_id"])
            assert hashlib.sha256(raw).hexdigest()
            with pytest.raises(httpx.HTTPStatusError):
                await client.get_cluster_validation_run(clu["id"], "val_nonexistent")
