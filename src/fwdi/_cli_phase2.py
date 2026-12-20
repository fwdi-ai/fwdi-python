"""Phase 2 CLI registration & handlers: Model Factory Auto-Training, Artifacts, Traces & Compute (`FCLI-21`)."""

from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path
from typing import Any

from fwdi.client import ForwardClient


def _load_json_arg(raw: str | None, *, file_path: str | None = None, label: str = "spec") -> dict[str, Any]:
    if file_path:
        p = Path(file_path).expanduser()
        if not p.is_file():
            raise FileNotFoundError(f"{label} file not found: {p}")
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"{label} file must contain a JSON object")
        return data
    if raw:
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError(f"{label} must be a JSON object")
        return data
    raise ValueError(f"Either --{label}-file or --{label}-json is required")


def register_phase2_parsers(
    *,
    trn_sub: Any,
    trn_ds_sub: Any,
    trc_sub: Any,
    clu_sub: Any,
    clu_val_sub: Any,
) -> None:
    """Attach Phase 2 (`FCLI-21a` / `FCLI-21b`) subparsers onto `train`, `traces`, and `clusters`."""
    # --- train datasets extensions ---
    p_ds_pol_get = trn_ds_sub.add_parser("policy-get", help="Fetch dataset usage policy and consent grants")
    p_ds_pol_get.add_argument("dataset_id")
    p_ds_pol_set = trn_ds_sub.add_parser("policy-set", help="Set or update dataset usage policy grants")
    p_ds_pol_set.add_argument("dataset_id")
    p_ds_pol_set.add_argument("--spec-file", default=None)
    p_ds_pol_set.add_argument("--spec-json", default=None)
    p_ds_card = trn_ds_sub.add_parser("card", help="Fetch governed dataset provenance card")
    p_ds_card.add_argument("dataset_id")
    p_ds_up = trn_ds_sub.add_parser("upload-endpoint", help="Request signed self-serve dataset upload URL")
    p_ds_up.add_argument("--filename", required=True)
    p_ds_up.add_argument("--kind", choices=["sft", "corpus", "dpo", "rft"], default="sft")
    p_ds_up.add_argument("--content-type", default="application/jsonl")
    p_ds_comp = trn_ds_sub.add_parser("complete-upload", help="Validate uploaded bytes and register dataset")
    p_ds_comp.add_argument("dataset_id")
    p_ds_comp.add_argument("--spec-file", default=None)
    p_ds_comp.add_argument("--spec-json", default=None)
    p_ds_rnd = trn_ds_sub.add_parser("render-samples", help="Render formatted training dataset sample rows")
    p_ds_rnd.add_argument("dataset_id")
    p_ds_rnd.add_argument("--limit", type=int, default=5)
    p_ds_rnd.add_argument("--base-model", default=None)

    # --- train dataset-imports ---
    p_di = trn_sub.add_parser("dataset-imports", help="Model Factory Auto-Training dataset imports & OCR review")
    di_sub = p_di.add_subparsers(dest="dataset_imports_action", required=True)
    p_di_up = di_sub.add_parser("upload-endpoint", help="Request signed upload URL for dataset import")
    p_di_up.add_argument("--filename", required=True)
    p_di_up.add_argument("--kind", choices=["sft", "corpus", "dpo", "rft"], default="sft")
    p_di_up.add_argument("--content-type", default="application/octet-stream")
    p_di_prev = di_sub.add_parser("preview", help="Preview a dataset import and extraction diagnostics")
    p_di_prev.add_argument("--spec-file", default=None)
    p_di_prev.add_argument("--spec-json", default=None)
    p_di_crt = di_sub.add_parser("create", help="Register a dataset import")
    p_di_crt.add_argument("--spec-file", default=None)
    p_di_crt.add_argument("--spec-json", default=None)
    p_di_pg = di_sub.add_parser("preview-get", help="Fetch an existing dataset import preview")
    p_di_pg.add_argument("import_id")
    p_di_ev = di_sub.add_parser("evidence", help="Fetch paginated dataset import preview evidence rows")
    p_di_ev.add_argument("import_id")
    p_di_ev.add_argument(
        "--name",
        choices=["train.jsonl", "dev.jsonl", "test.jsonl", "rejected.jsonl", "extraction.jsonl"],
        default="train.jsonl",
    )
    p_di_ev.add_argument("--offset", type=int, default=0)
    p_di_ev.add_argument("--limit", type=int, default=25)
    p_di_ev.add_argument("--uncertain-only", action="store_true", default=False)
    p_di_rev = di_sub.add_parser("review", help="Approve reviewed extraction rows for a dataset import preview")
    p_di_rev.add_argument("import_id")
    p_di_rev.add_argument("--row-id", dest="row_ids", action="append", required=True)
    p_di_rev.add_argument("--note", required=True)
    p_di_rev.add_argument("--accept-rejections", action="store_true", default=False)
    p_di_get = di_sub.add_parser("get", help="Fetch a registered dataset import")
    p_di_get.add_argument("import_id")

    # --- train dataset-generations ---
    p_dg = trn_sub.add_parser("dataset-generations", help="Synthetic dataset generation drafts and review decisions")
    dg_sub = p_dg.add_subparsers(dest="dataset_generations_action", required=True)
    p_dg_crt = dg_sub.add_parser("create", help="Create a synthetic dataset generation draft")
    p_dg_crt.add_argument("--spec-file", default=None)
    p_dg_crt.add_argument("--spec-json", default=None)
    p_dg_get = dg_sub.add_parser("get", help="Inspect a synthetic dataset generation draft")
    p_dg_get.add_argument("generation_id")
    p_dg_dec = dg_sub.add_parser("decide", help="Submit human review decisions on a dataset generation draft")
    p_dg_dec.add_argument("generation_id")
    p_dg_dec.add_argument("--draft-sha256", required=True)
    p_dg_dec.add_argument("--decisions-file", default=None)
    p_dg_dec.add_argument("--decisions-json", default=None)

    # --- train generation-runs ---
    p_gr = trn_sub.add_parser("generation-runs", help="Durable synthetic dataset generation runs")
    gr_sub = p_gr.add_subparsers(dest="generation_runs_action", required=True)
    p_gr_crt = gr_sub.add_parser("create", help="Start a durable synthetic dataset generation run")
    p_gr_crt.add_argument("--spec-file", default=None)
    p_gr_crt.add_argument("--spec-json", default=None)
    p_gr_get = gr_sub.add_parser("get", help="Inspect a generation run")
    p_gr_get.add_argument("run_id")
    p_gr_ctl = gr_sub.add_parser(
        "control", help="Control a generation run (approve/pause/resume/cancel/skip_uncertain)"
    )
    p_gr_ctl.add_argument("run_id")
    p_gr_ctl.add_argument("--expected-revision", type=int, required=True)
    p_gr_ctl.add_argument(
        "--action",
        dest="control_action",
        choices=["approve", "pause", "resume", "cancel", "skip_uncertain"],
        required=True,
    )
    p_gr_ctl.add_argument("--preview-sha256", default=None)
    p_gr_ctl.add_argument("--reason", default=None)
    p_gr_pub = gr_sub.add_parser("publish", help="Publish an approved generation run as a dataset")
    p_gr_pub.add_argument("run_id")

    # --- train auto (auto-training recipes, plans & trials) ---
    p_auto = trn_sub.add_parser("auto", help="Model Factory Auto-Training recipe preview, plans, and trials")
    auto_sub = p_auto.add_subparsers(dest="auto_action", required=True)
    p_auto_prev = auto_sub.add_parser("preview", help="Preview Auto-Training recipe admission for a dataset & intent")
    p_auto_prev.add_argument("--spec-file", default=None)
    p_auto_prev.add_argument("--spec-json", default=None)
    p_auto_crt = auto_sub.add_parser("plans-create", help="Create an Auto-Training plan")
    p_auto_crt.add_argument("--spec-file", default=None)
    p_auto_crt.add_argument("--spec-json", default=None)
    p_auto_get = auto_sub.add_parser("plans-get", help="Inspect an Auto-Training plan")
    p_auto_get.add_argument("plan_id")
    p_auto_apr = auto_sub.add_parser("plans-approve", help="Approve an Auto-Training plan")
    p_auto_apr.add_argument("plan_id")
    p_auto_apr.add_argument("--notes", default="")
    p_auto_sub = auto_sub.add_parser("plans-submit", help="Submit an approved Auto-Training plan")
    p_auto_sub.add_argument("plan_id")
    p_auto_tls = auto_sub.add_parser("trials-list", help="List trials for an Auto-Training plan")
    p_auto_tls.add_argument("plan_id")
    p_auto_tctl = auto_sub.add_parser("trials-control", help="Control an Auto-Training trial (pause/resume/cancel)")
    p_auto_tctl.add_argument("plan_id")
    p_auto_tctl.add_argument("job_id")
    p_auto_tctl.add_argument("--action", dest="trial_action", choices=["pause", "resume", "cancel"], required=True)
    p_auto_tctl.add_argument("--expected-version", required=True)

    # --- train artifacts, promote-adapter, activation-requests, scoreboard, reward-curve, async-rl ---
    p_art = trn_sub.add_parser("artifacts", help="Inspect and promote trained model/adapter artifacts")
    art_sub = p_art.add_subparsers(dest="artifacts_action", required=True)
    art_sub.add_parser("list", help="List trained artifacts")
    p_art_get = art_sub.add_parser("get", help="Inspect a trained artifact")
    p_art_get.add_argument("artifact_id")
    p_art_prm = art_sub.add_parser("promote", help="Promote an artifact to a serving profile")
    p_art_prm.add_argument("artifact_id")
    p_art_prm.add_argument("--target-profile", required=True)
    p_art_prm.add_argument("--mode", default="lora_adapter")
    p_art_prm.add_argument("--adapter-name", default=None)

    p_pa = trn_sub.add_parser("promote-adapter", help="Promote a LoRA adapter checkpoint directly")
    p_pa.add_argument("--spec-file", default=None)
    p_pa.add_argument("--spec-json", default=None)

    p_act = trn_sub.add_parser("activation-requests", help="Inspect serving activation requests")
    act_sub = p_act.add_subparsers(dest="activation_action", required=True)
    p_act_get = act_sub.add_parser("get", help="Fetch an activation request receipt")
    p_act_get.add_argument("request_id")

    p_sb = trn_sub.add_parser("scoreboard", help="Fetch training job evaluation scoreboard")
    p_sb.add_argument("job_id")
    p_rc = trn_sub.add_parser("reward-curve", help="Fetch RL training job reward curve")
    p_rc.add_argument("job_id")

    p_arl = trn_sub.add_parser("async-rl", help="4-Plane Async RL step execution")
    arl_sub = p_arl.add_subparsers(dest="async_rl_action", required=True)
    p_arl_step = arl_sub.add_parser("step", help="Execute a 4-Plane Async RL verifier-scored step")
    p_arl_step.add_argument("--spec-file", default=None)
    p_arl_step.add_argument("--spec-json", default=None)

    # --- traces export-rollouts ---
    p_trc_rl = trc_sub.add_parser("export-rollouts", help="Export governed traces directly into RL rollouts")
    p_trc_rl.add_argument("--spec-file", default=None)
    p_trc_rl.add_argument("--spec-json", default=None)
    p_trc_rl.add_argument("--source", default=None)
    p_trc_rl.add_argument("--target-dataset", default=None)

    # --- clusters create / storage / firewall / upgrade / validation extensions ---
    p_clu_crt = clu_sub.add_parser("create", help="Provision a Dedicated AI Cluster with Oikos contract sync")
    p_clu_crt.add_argument("--name", required=True)
    p_clu_crt.add_argument("--gpu", "--accelerator-type", dest="accelerator_type", required=True)
    p_clu_crt.add_argument("--gpus", "--xpu-count", dest="xpu_count", type=int, required=True)
    p_clu_crt.add_argument("--term-months", type=int, default=12)
    p_clu_crt.add_argument("--region", default="us-central1")
    p_clu_crt.add_argument(
        "--isolation-tier",
        choices=["shared_kueue", "dedicated_cluster", "isolated_sovereign_psc_cmek"],
        default="dedicated_cluster",
    )
    p_clu_crt.add_argument(
        "--storage-tier",
        choices=["rapid_zonal_elastic", "s3_posix_low_cost", "shared_zonal_lustre", "dedicated_spine_lustre"],
        default=None,
    )
    p_clu_crt.add_argument("--lustre-enabled", action="store_true", default=False)
    p_clu_crt.add_argument("--lustre-capacity-gib", type=int, default=None)
    p_clu_crt.add_argument("--spec-file", default=None, help="Optional full JSON create spec (merged with flags)")

    p_clu_sto = clu_sub.add_parser("storage", help="Manage Day-2 4-tier AI storage settings for a cluster")
    clu_sto_sub = p_clu_sto.add_subparsers(dest="storage_action", required=True)
    p_clu_sto_up = clu_sto_sub.add_parser("update", help="Update cluster 4-tier AI storage configuration")
    p_clu_sto_up.add_argument("cluster_id")
    p_clu_sto_up.add_argument(
        "--storage-tier",
        choices=["rapid_zonal_elastic", "s3_posix_low_cost", "shared_zonal_lustre", "dedicated_spine_lustre"],
        default=None,
    )
    p_clu_sto_up.add_argument("--lustre-enabled", choices=["true", "false"], default=None)
    p_clu_sto_up.add_argument("--lustre-capacity-gib", type=int, default=None)
    p_clu_sto_up.add_argument("--lustre-tier-mbps", type=int, default=None)
    p_clu_sto_up.add_argument("--rapid-cache-enabled", choices=["true", "false"], default=None)
    p_clu_sto_up.add_argument("--object-storage-capacity-gib", type=int, default=None)
    p_clu_sto_up.add_argument("--spec-file", default=None)

    p_clu_fw = clu_sub.add_parser("firewall", help="Manage remote kubectl endpoint firewall allowlists")
    clu_fw_sub = p_clu_fw.add_subparsers(dest="firewall_action", required=True)
    p_clu_fw_up = clu_fw_sub.add_parser("update", help="Update authorized CIDRs or explicit public access policy")
    p_clu_fw_up.add_argument("cluster_id")
    p_clu_fw_up.add_argument("--cidr", dest="cidrs", action="append", default=None)
    p_clu_fw_up.add_argument("--public-access", action="store_true", default=False)
    p_clu_fw_up.add_argument("--acknowledge-risk", action="store_true", default=False)

    p_clu_upg = clu_sub.add_parser("upgrade", help="3-Plane Kubernetes & vCluster control-plane upgrades")
    clu_upg_sub = p_clu_upg.add_subparsers(dest="upgrade_action", required=True)
    p_upg_paths = clu_upg_sub.add_parser("paths", help="List available Kubernetes & vCluster upgrade paths")
    p_upg_paths.add_argument("cluster_id")
    p_upg_paths.add_argument("--track", choices=["lts", "latest"], default=None)
    p_upg_paths.add_argument("--disruption-mode", default=None)
    p_upg_trig = clu_upg_sub.add_parser("trigger", help="Trigger an ordered, skew-safe cluster control-plane upgrade")
    p_upg_trig.add_argument("cluster_id")
    p_upg_trig.add_argument("--track", choices=["lts", "latest"], default=None)
    p_upg_trig.add_argument("--target-k8s-version", default=None)
    p_upg_trig.add_argument("--target-vcluster-version", default=None)
    p_upg_trig.add_argument("--disruption-mode", default=None)
    p_upg_trig.add_argument("--confirm", action="store_true", default=False)
    p_upg_st = clu_upg_sub.add_parser("status", help="Inspect upgrade operation status")
    p_upg_st.add_argument("cluster_id")
    p_upg_st.add_argument("operation_id")
    p_upg_rb = clu_upg_sub.add_parser("rollback", help="Roll back a dedicated vCluster upgrade to its snapshot")
    p_upg_rb.add_argument("cluster_id")
    p_upg_rb.add_argument("upgrade_id")

    # --- clusters validation extensions (`validation.py` 8/8 parity) ---
    p_cv_crt = clu_val_sub.add_parser("create", help="Create a cluster validation run")
    p_cv_crt.add_argument("cluster_id")
    p_cv_crt.add_argument("--customer-reference", required=True)
    p_cv_crt.add_argument("--contract-reference", default=None)
    p_cv_crt.add_argument("--supersedes-run-id", default=None)
    p_cv_get = clu_val_sub.add_parser("get", help="Inspect a cluster validation run")
    p_cv_get.add_argument("cluster_id")
    p_cv_get.add_argument("run_id")
    p_cv_exp = clu_val_sub.add_parser("export", help="Export a cluster validation evidence package")
    p_cv_exp.add_argument("cluster_id")
    p_cv_exp.add_argument("run_id")
    p_cv_exp.add_argument("--format", dest="export_format", choices=["json", "csv", "html", "zip"], default="json")
    p_cv_exp.add_argument("--out", default=None, help="Optional output file path")
    p_cv_art = clu_val_sub.add_parser("artifact-download", help="Download a customer-visible validation artifact")
    p_cv_art.add_argument("cluster_id")
    p_cv_art.add_argument("run_id")
    p_cv_art.add_argument("artifact_id")
    p_cv_art.add_argument("--out", required=True, help="Destination file path")
    p_cv_ho = clu_val_sub.add_parser("handoff", help="Execute reviewer/customer validation handoff action")
    p_cv_ho.add_argument("cluster_id")
    p_cv_ho.add_argument("run_id")
    p_cv_ho.add_argument(
        "--action", dest="handoff_action", choices=["release", "deliver", "acknowledge"], required=True
    )
    p_cv_ho.add_argument("--package-sha256", required=True)
    p_cv_acc = clu_val_sub.add_parser("customer-acceptance", help="Import a customer acceptance report (GCAT)")
    p_cv_acc.add_argument("cluster_id")
    p_cv_acc.add_argument("run_id")
    p_cv_acc.add_argument("--metadata-file", required=True)
    p_cv_acc.add_argument(
        "--artifact",
        dest="artifact_files",
        action="append",
        required=True,
        help="Repeatable name=path pair to base64-encode and import",
    )
    p_cv_can = clu_val_sub.add_parser("cancel", help="Cancel a running cluster validation run")
    p_cv_can.add_argument("cluster_id")
    p_cv_can.add_argument("run_id")


def handle_phase2_command(
    args: argparse.Namespace,
    *,
    client: ForwardClient,
    idem_key: str | None,
) -> dict[str, Any] | None:
    """Execute Phase 2 CLI commands; returns None if not handled here."""
    if args.command == "train":
        if args.action == "datasets":
            da = args.datasets_action
            if da == "policy-get":
                return client.get_dataset_policy(args.dataset_id)
            if da == "policy-set":
                return client.set_dataset_policy(
                    args.dataset_id,
                    _load_json_arg(args.spec_json, file_path=args.spec_file, label="spec"),
                )
            if da == "card":
                return client.get_dataset_card(args.dataset_id)
            if da == "upload-endpoint":
                return client.create_dataset_upload_endpoint(
                    {"filename": args.filename, "kind": args.kind, "contentType": args.content_type}
                )
            if da == "complete-upload":
                return client.complete_dataset_upload(
                    args.dataset_id,
                    _load_json_arg(args.spec_json, file_path=args.spec_file, label="spec"),
                )
            if da == "render-samples":
                return client.render_dataset_samples(
                    args.dataset_id,
                    limit=args.limit,
                    base_model=args.base_model,
                )
        if args.action == "dataset-imports":
            dia = args.dataset_imports_action
            if dia == "upload-endpoint":
                return client.create_dataset_import_upload_endpoint(
                    filename=args.filename,
                    kind=args.kind,
                    content_type=args.content_type,
                )
            if dia == "preview":
                return client.preview_dataset_import(
                    _load_json_arg(args.spec_json, file_path=args.spec_file, label="spec")
                )
            if dia == "create":
                return client.create_dataset_import(
                    _load_json_arg(args.spec_json, file_path=args.spec_file, label="spec")
                )
            if dia == "preview-get":
                return client.get_dataset_import_preview(args.import_id)
            if dia == "evidence":
                return client.get_dataset_import_preview_evidence(
                    args.import_id,
                    args.name,
                    offset=args.offset,
                    limit=args.limit,
                    uncertain_only=bool(args.uncertain_only),
                )
            if dia == "review":
                return client.review_dataset_import_extraction(
                    args.import_id,
                    accepted_row_ids=list(args.row_ids),
                    note=args.note,
                    accept_rejections=bool(args.accept_rejections),
                )
            if dia == "get":
                return client.get_dataset_import(args.import_id)
        if args.action == "dataset-generations":
            dga = args.dataset_generations_action
            if dga == "create":
                return client.create_dataset_generation(
                    _load_json_arg(args.spec_json, file_path=args.spec_file, label="spec")
                )
            if dga == "get":
                return client.get_dataset_generation(args.generation_id)
            if dga == "decide":
                if args.decisions_file:
                    raw_dec = json.loads(Path(args.decisions_file).expanduser().read_text(encoding="utf-8"))
                elif args.decisions_json:
                    raw_dec = json.loads(args.decisions_json)
                else:
                    raise ValueError("Either --decisions-file or --decisions-json is required")
                if not isinstance(raw_dec, list):
                    raise ValueError("decisions payload must be a JSON array")
                return client.decide_dataset_generation(
                    args.generation_id,
                    draft_sha256=args.draft_sha256,
                    decisions=raw_dec,
                )
        if args.action == "generation-runs":
            gra = args.generation_runs_action
            if gra == "create":
                return client.create_generation_run(
                    _load_json_arg(args.spec_json, file_path=args.spec_file, label="spec")
                )
            if gra == "get":
                return client.get_generation_run(args.run_id)
            if gra == "control":
                return client.control_generation_run(
                    args.run_id,
                    expected_revision=args.expected_revision,
                    action=args.control_action,
                    preview_sha256=args.preview_sha256,
                    reason=args.reason,
                )
            if gra == "publish":
                return client.publish_generation_run(args.run_id)
        if args.action == "auto":
            aa = args.auto_action
            if aa == "preview":
                return client.preview_auto_training(
                    _load_json_arg(args.spec_json, file_path=args.spec_file, label="spec")
                )
            if aa == "plans-create":
                return client.create_auto_training_plan(
                    _load_json_arg(args.spec_json, file_path=args.spec_file, label="spec")
                )
            if aa == "plans-get":
                return client.get_auto_training_plan(args.plan_id)
            if aa == "plans-approve":
                return client.approve_auto_training_plan(args.plan_id, notes=args.notes)
            if aa == "plans-submit":
                return client.submit_auto_training_plan(args.plan_id)
            if aa == "trials-list":
                return client.list_auto_training_trials(args.plan_id)
            if aa == "trials-control":
                return client.control_auto_training_trial(
                    args.plan_id,
                    args.job_id,
                    action=args.trial_action,
                    expected_version=args.expected_version,
                )
        if args.action == "artifacts":
            ara = args.artifacts_action
            if ara == "list":
                return client.list_training_artifacts()
            if ara == "get":
                return client.get_training_artifact(args.artifact_id)
            if ara == "promote":
                return client.promote_training_artifact(
                    args.artifact_id,
                    target_profile=args.target_profile,
                    mode=args.mode,
                    adapter_name=args.adapter_name,
                )
        if args.action == "promote-adapter":
            return client.promote_training_adapter(
                _load_json_arg(args.spec_json, file_path=args.spec_file, label="spec")
            )
        if args.action == "activation-requests" and args.activation_action == "get":
            return client.get_training_activation_request(args.request_id)
        if args.action == "scoreboard":
            return client.get_training_scoreboard(args.job_id)
        if args.action == "reward-curve":
            return client.get_training_reward_curve(args.job_id)
        if args.action == "async-rl" and args.async_rl_action == "step":
            return client.execute_async_rl_step(_load_json_arg(args.spec_json, file_path=args.spec_file, label="spec"))

    if args.command == "traces" and args.action == "export-rollouts":
        if args.spec_file or args.spec_json:
            payload = _load_json_arg(args.spec_json, file_path=args.spec_file, label="spec")
        else:
            payload = {}
        if args.source:
            payload["source"] = args.source
        if args.target_dataset:
            payload["targetDatasetName"] = args.target_dataset
        return client.export_traces_to_rollouts(payload)

    if args.command == "clusters":
        if args.action == "create":
            payload = _load_json_arg(None, file_path=args.spec_file, label="spec") if args.spec_file else {}
            payload.update(
                {
                    "name": args.name,
                    "acceleratorType": args.accelerator_type,
                    "xpuCount": int(args.xpu_count),
                    "termMonths": int(args.term_months),
                    "region": args.region,
                    "isolationTier": args.isolation_tier,
                }
            )
            if args.storage_tier:
                payload["storageTier"] = args.storage_tier
            if args.lustre_enabled:
                payload["lustreEnabled"] = True
            if args.lustre_capacity_gib is not None:
                payload["lustreCapacityGib"] = int(args.lustre_capacity_gib)
            return client.create_cluster(payload, idempotency_key=idem_key)
        if args.action == "storage" and args.storage_action == "update":
            payload = _load_json_arg(None, file_path=args.spec_file, label="spec") if args.spec_file else {}
            if args.storage_tier:
                payload["storageTier"] = args.storage_tier
            if args.lustre_enabled is not None:
                payload["lustreEnabled"] = args.lustre_enabled == "true"
            if args.lustre_capacity_gib is not None:
                payload["lustreCapacityGib"] = int(args.lustre_capacity_gib)
            if args.lustre_tier_mbps is not None:
                payload["lustreTierMbpsPerTib"] = int(args.lustre_tier_mbps)
            if args.rapid_cache_enabled is not None:
                payload["rapidCacheEnabled"] = args.rapid_cache_enabled == "true"
            if args.object_storage_capacity_gib is not None:
                payload["objectStorageCapacityGib"] = int(args.object_storage_capacity_gib)
            return client.update_cluster_storage(args.cluster_id, payload)
        if args.action == "firewall" and args.firewall_action == "update":
            return client.update_cluster_firewall(
                args.cluster_id,
                authorized_cidrs=list(args.cidrs) if args.cidrs is not None else None,
                public_access_enabled=bool(args.public_access),
                security_risk_acknowledged=bool(args.acknowledge_risk),
            )
        if args.action == "upgrade":
            ua = args.upgrade_action
            if ua == "paths":
                return client.get_cluster_upgrade_paths(
                    args.cluster_id,
                    target_kubernetes_track=args.track,
                    disruption_mode=args.disruption_mode,
                )
            if ua == "trigger":
                if not args.confirm:
                    raise ValueError(
                        "UPGRADE_CONFIRMATION_REQUIRED: pass --confirm to dispatch a cluster control-plane upgrade."
                    )
                upg_spec: dict[str, Any] = {}
                if args.track:
                    upg_spec["targetKubernetesTrack"] = args.track
                if args.target_k8s_version:
                    upg_spec["targetKubernetesVersion"] = args.target_k8s_version
                if args.target_vcluster_version:
                    upg_spec["targetVClusterVersion"] = args.target_vcluster_version
                if args.disruption_mode:
                    upg_spec["disruptionMode"] = args.disruption_mode
                return client.submit_cluster_upgrade(args.cluster_id, upg_spec, idempotency_key=idem_key)
            if ua == "status":
                return client.get_cluster_upgrade_operation(args.cluster_id, args.operation_id)
            if ua == "rollback":
                return client.rollback_cluster_upgrade(args.cluster_id, args.upgrade_id)
        if args.action == "validation":
            va = args.validation_action
            if va == "create":
                return client.create_cluster_validation_run(
                    args.cluster_id,
                    customer_reference=args.customer_reference,
                    contract_reference=args.contract_reference,
                    supersedes_run_id=args.supersedes_run_id,
                    idempotency_key=idem_key,
                )
            if va == "get":
                return client.get_cluster_validation_run(args.cluster_id, args.run_id)
            if va == "export":
                raw = client.export_cluster_validation_run(
                    args.cluster_id,
                    args.run_id,
                    export_format=args.export_format,
                )
                if args.out:
                    out_path = Path(args.out).expanduser()
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    out_path.write_bytes(raw)
                    return {
                        "status": "exported",
                        "clusterId": args.cluster_id,
                        "runId": args.run_id,
                        "format": args.export_format,
                        "outPath": str(out_path),
                        "byteLength": len(raw),
                    }
                if args.export_format == "json":
                    parsed = json.loads(raw.decode("utf-8"))
                    if isinstance(parsed, dict):
                        return parsed
                    return {"clusterId": args.cluster_id, "runId": args.run_id, "format": "json", "data": parsed}
                return {
                    "clusterId": args.cluster_id,
                    "runId": args.run_id,
                    "format": args.export_format,
                    "byteLength": len(raw),
                }
            if va == "artifact-download":
                raw_art = client.download_cluster_validation_artifact(args.cluster_id, args.run_id, args.artifact_id)
                out_p = Path(args.out).expanduser()
                out_p.parent.mkdir(parents=True, exist_ok=True)
                out_p.write_bytes(raw_art)
                return {
                    "status": "downloaded",
                    "clusterId": args.cluster_id,
                    "runId": args.run_id,
                    "artifactId": args.artifact_id,
                    "outPath": str(out_p),
                    "byteLength": len(raw_art),
                }
            if va == "handoff":
                return client.handoff_cluster_validation_run(
                    args.cluster_id,
                    args.run_id,
                    action=args.handoff_action,
                    package_sha256=args.package_sha256,
                )
            if va == "customer-acceptance":
                meta = json.loads(Path(args.metadata_file).expanduser().read_text(encoding="utf-8"))
                if not isinstance(meta, dict):
                    raise ValueError("--metadata-file must contain a JSON object")
                encoded_artifacts: dict[str, str] = {}
                for spec_pair in args.artifact_files:
                    if "=" not in spec_pair:
                        raise ValueError(f"--artifact must be in name=path format, got {spec_pair!r}")
                    name, fpath = spec_pair.split("=", 1)
                    raw_bytes = Path(fpath).expanduser().read_bytes()
                    encoded_artifacts[name.strip()] = base64.b64encode(raw_bytes).decode("ascii")
                return client.import_cluster_customer_acceptance(
                    args.cluster_id,
                    args.run_id,
                    metadata=meta,
                    artifacts=encoded_artifacts,
                )
            if va == "cancel":
                return client.cancel_cluster_validation_run(args.cluster_id, args.run_id)

    return None
