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
    p_clu_sto_av = clu_sto_sub.add_parser(
        "availability", help="Inspect live 4-tier AI storage availability and network physics"
    )
    p_clu_sto_av.add_argument("--region", default="us-central1")
    p_clu_sto_av.add_argument("--gpu", "--accelerator-type", dest="accelerator_type", default="b200")
    p_clu_sto_av.add_argument("--tier1-networking", action="store_true", default=False)
    p_clu_sto_lr = clu_sto_sub.add_parser(
        "lustre-resize",
        help="Perform an online Managed Lustre capacity/throughput resize (TEST-gated; HTTP 501 in prod)",
    )
    p_clu_sto_lr.add_argument("cluster_id")
    p_clu_sto_lr.add_argument("--capacity-gib", type=int, required=True, help="Target Lustre capacity in GiB (>= 250)")
    p_clu_sto_lr.add_argument("--tier-mbps", type=int, default=None, help="Optional throughput tier in MB/s per TiB")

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
    p_upg_conv = clu_upg_sub.add_parser(
        "converge-gpu-nodes", help="Converge deferred physical GPU node pools up to the host Kubernetes version"
    )
    p_upg_conv.add_argument("cluster_id")
    p_upg_conv.add_argument(
        "--disruption-mode",
        choices=["checkpoint_gated_maintenance_window", "hitless_inference_blue_green"],
        default="checkpoint_gated_maintenance_window",
    )
    p_upg_conv.add_argument("--soak-seconds", type=int, default=3600)
    p_upg_conv.add_argument(
        "--confirm", action="store_true", default=False, help="Confirm human approval before converging GPU node pools"
    )

    # --- Dedicated AI Cluster Day-2 Pack (`FCLI-25` / `ENG-9760`) ---
    p_clu_sshk = clu_sub.add_parser("ssh-keys", help="Manage authorized SSH public keys for a Dedicated AI Cluster")
    clu_sshk_sub = p_clu_sshk.add_subparsers(dest="ssh_keys_action", required=True)
    p_sshk_set = clu_sshk_sub.add_parser("set", help="Replace the authorized SSH public key set (or --disable)")
    p_sshk_set.add_argument("cluster_id")
    p_sshk_set.add_argument(
        "--key", dest="public_keys", action="append", default=[], help="SSH public key (repeatable)"
    )
    p_sshk_set.add_argument("--keys-file", default=None, help="File containing one SSH public key per line")
    p_sshk_set.add_argument(
        "--disable", action="store_true", default=False, help="Clear all authorized keys and disable SSH login"
    )
    p_sshk_add = clu_sshk_sub.add_parser("add", help="Append one SSH public key to a cluster's authorized key set")
    p_sshk_add.add_argument("cluster_id")
    p_sshk_add.add_argument("--key", dest="public_key", default=None, help="SSH public key string")
    p_sshk_add.add_argument("--key-file", default=None, help="Path to a .pub SSH public key file")

    p_clu_na = clu_sub.add_parser("node-access", help="Manage 3-level Node Remote Access posture & Level-2 reimage")
    clu_na_sub = p_clu_na.add_subparsers(dest="node_access_action", required=True)
    p_na_up = clu_na_sub.add_parser("update", help="Update cluster Node Remote Access / Node Admin policy")
    p_na_up.add_argument("cluster_id")
    p_na_up.add_argument(
        "--remote-access",
        choices=["true", "false"],
        required=True,
        help="Required explicit full-replacement toggle for Node Remote Access (true|false)",
    )
    p_na_up.add_argument("--node-admin", choices=["true", "false"], default="false")
    p_na_up.add_argument(
        "--acknowledge-risk",
        action="store_true",
        default=False,
        help="Required explicit acknowledgement when enabling Level-2 Node Admin (root/sudo)",
    )
    p_na_up.add_argument("--cidr", dest="cidrs", action="append", default=None, help="Authorized CIDR (repeatable)")
    p_na_up.add_argument("--request-reimage", action="store_true", default=False)
    p_na_re = clu_na_sub.add_parser(
        "reimage-complete", help="Submit hardware scrub & reimage evidence to complete a Level-2 downgrade"
    )
    p_na_re.add_argument("cluster_id")
    p_na_re.add_argument("--workflow-id", required=True)
    p_na_re.add_argument("--hardware-erase-file", required=True, help="JSON file with hardware erase evidence")
    p_na_re.add_argument("--provider-reimage-file", default=None, help="Optional JSON file with provider reimage proof")

    p_clu_pl = clu_sub.add_parser("private-links", help="Manage AWS PrivateLink / GCP PSC / cross-cloud VPN endpoints")
    clu_pl_sub = p_clu_pl.add_subparsers(dest="private_links_action", required=True)
    p_pl_ls = clu_pl_sub.add_parser("list", help="List PrivateLink / PSC endpoints attached to a cluster")
    p_pl_ls.add_argument("cluster_id")
    p_pl_cr = clu_pl_sub.add_parser(
        "create", help="Create a PrivateLink / PSC / cross-cloud VPN endpoint (TEST-gated; HTTP 501 in prod)"
    )
    p_pl_cr.add_argument("cluster_id")
    p_pl_cr.add_argument(
        "--type",
        dest="connectivity_type",
        choices=["aws_privatelink", "gcp_psc", "aws_gcp_cross_cloud_vpn"],
        default="aws_privatelink",
    )
    p_pl_cr.add_argument("--account-id", required=True, help="Customer AWS account ID or GCP project ID")
    p_pl_cr.add_argument("--vpc", required=True, help="Customer VPC ID or GCP network name")
    p_pl_cr.add_argument("--region", default="us-east-1")
    p_pl_cr.add_argument("--principal", dest="principals", action="append", default=[], help="Allowed principal ARN/ID")
    p_pl_vf = clu_pl_sub.add_parser(
        "verify", help="Verify connectivity for a PrivateLink / PSC endpoint (TEST-gated; HTTP 501 in prod)"
    )
    p_pl_vf.add_argument("cluster_id")
    p_pl_vf.add_argument("link_id")
    p_pl_rm = clu_pl_sub.add_parser("delete", help="Delete a PrivateLink / PSC endpoint from a cluster")
    p_pl_rm.add_argument("cluster_id")
    p_pl_rm.add_argument("link_id")

    p_clu_s3 = clu_sub.add_parser("s3-mounts", help="Manage external S3 / GCS / R2 / MinIO / Wasabi bucket mounts")
    clu_s3_sub = p_clu_s3.add_subparsers(dest="s3_mounts_action", required=True)
    p_s3_ls = clu_s3_sub.add_parser("list", help="List external object-storage mounts for a cluster")
    p_s3_ls.add_argument("cluster_id")
    p_s3_cr = clu_s3_sub.add_parser(
        "create", help="Mount an external object-storage bucket into a cluster (TEST-gated; HTTP 501 in prod)"
    )
    p_s3_cr.add_argument("cluster_id")
    p_s3_cr.add_argument("--name", dest="mount_name", required=True)
    p_s3_cr.add_argument("--bucket", dest="bucket_name", required=True)
    p_s3_cr.add_argument(
        "--provider",
        dest="provider_type",
        choices=["aws_s3", "cloudflare_r2", "gcs_s3_hmac", "minio_s3", "wasabi_s3"],
        default="aws_s3",
    )
    p_s3_cr.add_argument("--region", default="us-east-1")
    p_s3_cr.add_argument("--endpoint-url", default=None)
    p_s3_cr.add_argument("--prefix", default="")
    p_s3_cr.add_argument(
        "--read-write", action="store_true", default=False, help="Mount read-write (default read-only)"
    )
    p_s3_cr.add_argument("--auth-mode", choices=["aws_iam_role_sts", "kms_secret_ref"], default="aws_iam_role_sts")
    p_s3_cr.add_argument("--iam-role-arn", default=None)
    p_s3_cr.add_argument("--kms-secret-ref", default=None)
    p_s3_vf = clu_s3_sub.add_parser(
        "verify", help="Verify access and connectivity for an external bucket mount (TEST-gated; HTTP 501 in prod)"
    )
    p_s3_vf.add_argument("cluster_id")
    p_s3_vf.add_argument("mount_id")
    p_s3_rm = clu_s3_sub.add_parser("delete", help="Remove an external object-storage bucket mount")
    p_s3_rm.add_argument("cluster_id")
    p_s3_rm.add_argument("mount_id")

    p_clu_cn = clu_sub.add_parser("compute-nodes", help="Assign or scale compute node pools on a Managed AI Cluster")
    clu_cn_sub = p_clu_cn.add_subparsers(dest="compute_nodes_action", required=True)
    p_cn_up = clu_cn_sub.add_parser("update", help="Update cluster compute node pool assignments")
    p_cn_up.add_argument("cluster_id")
    p_cn_up.add_argument("--cpu-nodes", type=int, default=None)
    p_cn_up.add_argument("--cpu-arch", default=None)
    p_cn_up.add_argument("--cpu-machine-type", default=None)
    p_cn_up.add_argument("--capacity-type", choices=["spot", "on_demand"], default=None)
    p_cn_up.add_argument("--simulated-gpus-per-cpu-node", type=int, default=None)
    p_cn_up.add_argument("--kwok-nodes", type=int, default=None)
    p_cn_up.add_argument("--simulated-gpus-per-kwok-node", type=int, default=None)
    p_cn_up.add_argument("--simulated-accelerator", default=None)
    p_cn_up.add_argument("--physical-gpu-spot-nodes", type=int, default=None)
    p_cn_up.add_argument("--spec-file", default=None)
    p_cn_up.add_argument(
        "--confirm",
        action="store_true",
        default=False,
        help="Confirm billable compute node pool update (omitting --kwok-nodes uses backend default of 125 nodes)",
    )

    p_clu_sh = clu_sub.add_parser(
        "self-heal",
        help="Trigger an automated hot-spare self-healing drill (TEST-gated; HTTP 501 in prod)",
    )
    p_clu_sh.add_argument("cluster_id")
    p_clu_sh.add_argument("--faulted-unit-id", default=None)
    p_clu_sh.add_argument("--fault-trigger", default="DCGM_FI_DEV_XID_ERRORS=79")
    p_clu_sh.add_argument("--confirm", action="store_true", default=False, help="Confirm self-healing dispatch")

    p_clu_slar = clu_sub.add_parser(
        "sla-reconcile", help="Run a dry-run SLA / contract-delivery drift reconciliation for a cluster"
    )
    p_clu_slar.add_argument("cluster_id")
    p_clu_slar.add_argument("--environment", choices=["prod", "test"], default=None)
    p_clu_slar.add_argument("--escalation-threshold-seconds", type=int, default=None)
    p_clu_slar.add_argument("--emit-telemetry", action="store_true", default=False)
    p_clu_slar.add_argument("--no-canonical-presets", action="store_true", default=False)
    p_clu_slar.add_argument("--spec-file", default=None, help="Optional JSON reconciliation request body")

    p_clu_rem = clu_sub.add_parser("remittance", help="Submit wire prepayment remittance advice for a cluster")
    clu_rem_sub = p_clu_rem.add_subparsers(dest="remittance_action", required=True)
    p_rem_sub = clu_rem_sub.add_parser("submit", help="Submit bank wire remittance advice to unlock staging")
    p_rem_sub.add_argument("cluster_id")
    p_rem_sub.add_argument("--wire-ref", required=True, help="Bank wire reference / Fedwire IMAD / SWIFT UETR")
    p_rem_sub.add_argument("--invoice-id", default=None)
    p_rem_sub.add_argument("--bank-name", default=None)
    p_rem_sub.add_argument("--amount-usd", type=float, default=None)
    p_rem_sub.add_argument("--submitted-by", default=None)

    p_clu_graf = clu_sub.add_parser("grafana", help="Inspect or update Grafana observability exposure for a cluster")
    clu_graf_sub = p_clu_graf.add_subparsers(dest="grafana_action", required=True)
    p_graf_get = clu_graf_sub.add_parser("get", help="Inspect Grafana exposure status and URL")
    p_graf_get.add_argument("cluster_id")
    p_graf_set = clu_graf_sub.add_parser("set", help="Enable or disable public Grafana dashboard exposure")
    p_graf_set.add_argument("cluster_id")
    p_graf_set.add_argument("--public", choices=["true", "false"], required=True)

    p_clu_swap = clu_sub.add_parser(
        "swap-generation",
        help="Swap cluster accelerator generation with Oikos contract amendment (TEST-gated; HTTP 501 in prod)",
    )
    p_clu_swap.add_argument("cluster_id")
    p_clu_swap.add_argument("--target-accelerator", required=True)
    p_clu_swap.add_argument("--target-xpus", type=int, default=None)
    p_clu_swap.add_argument("--elapsed-hours", type=int, default=None)
    p_clu_swap.add_argument("--confirm", action="store_true", default=False, help="Confirm generation swap")

    p_clu_man = clu_sub.add_parser("manifests", help="Fetch rendered supercluster infrastructure manifests")
    p_clu_man.add_argument("cluster_id")

    p_clu_del = clu_sub.add_parser("delete", help="Deallocate and decommission a Dedicated AI Cluster")
    p_clu_del.add_argument("cluster_id")
    p_clu_del.add_argument("--confirm", action="store_true", default=False, help="Confirm cluster decommission")

    p_clu_al = clu_sub.add_parser(
        "audit-logs",
        help="Configure Dedicated AI Cluster Kubernetes audit log streaming, OIDC/JWKS WIF setup, and event queries",
    )
    clu_al_sub = p_clu_al.add_subparsers(dest="audit_logs_action", required=True)
    p_al_st = clu_al_sub.add_parser("status", help="Inspect Kubernetes audit log streaming configuration and policy")
    p_al_st.add_argument("cluster_id")
    p_al_en = clu_al_sub.add_parser("enable", help="Enable non-blocking sidecar Kubernetes audit log streaming")
    p_al_en.add_argument("cluster_id")
    p_al_en.add_argument(
        "--profile",
        choices=["cis_default", "metadata_all", "request_all"],
        default=None,
        help="CIS-safe Kubernetes audit policy profile",
    )
    p_al_en.add_argument("--flush-interval-seconds", type=int, default=None)
    p_al_en.add_argument("--max-batch-bytes", type=int, default=None)
    p_al_en.add_argument(
        "--query-ingest",
        dest="query_ingest_enabled",
        action="store_true",
        default=None,
        help="Automatically mirror redacted Metadata-only events to the Console/CLI query index (default on)",
    )
    p_al_en.add_argument(
        "--no-query-ingest",
        dest="query_ingest_enabled",
        action="store_false",
        help="Disable automatic mirroring of events to Forward's Console/CLI query index",
    )
    p_al_dis = clu_al_sub.add_parser("disable", help="Disable customer audit log streaming sinks for a cluster")
    p_al_dis.add_argument("cluster_id")
    p_al_pol = clu_al_sub.add_parser("policy", help="Manage Kubernetes audit policy profile for a cluster")
    al_pol_sub = p_al_pol.add_subparsers(dest="audit_policy_action", required=True)
    p_al_pol_set = al_pol_sub.add_parser("set", help="Set the Kubernetes audit policy profile")
    p_al_pol_set.add_argument("cluster_id")
    p_al_pol_set.add_argument(
        "--profile",
        choices=["cis_default", "metadata_all", "request_all"],
        required=True,
    )
    p_al_oidc = clu_al_sub.add_parser(
        "oidc-identity",
        help="Inspect cluster ServiceAccount OIDC issuer, public JWKS (/openid/v1/jwks), writer GSA, and WIF guide",
    )
    p_al_oidc.add_argument("cluster_id")
    p_al_oidc.add_argument(
        "--jwks-out",
        default=None,
        help="Optional file path to write the public JWKS JSON for GCP/AWS WIF provider creation",
    )
    p_al_sinks = clu_al_sub.add_parser("sinks", help="Manage GCS (GSA/WIF), S3, and HTTPS webhook audit log sinks")
    al_sinks_sub = p_al_sinks.add_subparsers(dest="audit_sinks_action", required=True)
    p_al_sk_ls = al_sinks_sub.add_parser("list", help="List configured audit log streaming sinks")
    p_al_sk_ls.add_argument("cluster_id")
    p_al_sk_cr = al_sinks_sub.add_parser("create", help="Create a GCS, S3, or HTTPS webhook audit log sink")
    p_al_sk_cr.add_argument("cluster_id")
    p_al_sk_cr.add_argument("--name", required=True, help="RFC-1123 sink name (3-63 lowercase chars)")
    p_al_sk_cr.add_argument("--type", dest="sink_type", choices=["gcs", "s3", "webhook"], required=True)
    p_al_sk_cr.add_argument("--bucket", default=None, help="Target GCS or S3 bucket name")
    p_al_sk_cr.add_argument("--prefix", default="k8s-audit-logs", help="Object key prefix for GCS/S3 batches")
    p_al_sk_cr.add_argument(
        "--auth-mode",
        choices=["per_cluster_gsa", "customer_wif"],
        default=None,
        help="GCS auth mode: per-cluster GSA or customer GCP Workload Identity Federation",
    )
    p_al_sk_cr.add_argument("--wif-audience", default=None, help="GCP WIF OIDC provider audience URI")
    p_al_sk_cr.add_argument("--wif-service-account", default=None, help="Optional GCP SA email to impersonate via WIF")
    p_al_sk_cr.add_argument("--region", default=None, help="AWS region for S3 sinks")
    p_al_sk_cr.add_argument("--role-arn", default=None, help="AWS IAM role ARN for S3 sinks")
    p_al_sk_cr.add_argument("--url", default=None, help="Public HTTPS URL for webhook sinks")
    p_al_sk_cr.add_argument("--secret-ref", default=None, help="Optional mounted bearer-token secret reference")
    p_al_sk_vf = al_sinks_sub.add_parser("verify", help="Verify IAM, TLS, and SSRF checks for an audit log sink")
    p_al_sk_vf.add_argument("cluster_id")
    p_al_sk_vf.add_argument("sink_id")
    p_al_sk_rm = al_sinks_sub.add_parser("delete", help="Delete a configured audit log sink")
    p_al_sk_rm.add_argument("cluster_id")
    p_al_sk_rm.add_argument("sink_id")
    p_al_ev = clu_al_sub.add_parser("events", help="Query or export recent Kubernetes audit.k8s.io/v1 events")
    p_al_ev.add_argument("cluster_id")
    p_al_ev.add_argument("--verb", default=None)
    p_al_ev.add_argument("--namespace", default=None)
    p_al_ev.add_argument("--resource", default=None)
    p_al_ev.add_argument("--user", default=None)
    p_al_ev.add_argument("--min-status-code", type=int, default=None)
    p_al_ev.add_argument("--since", default=None)
    p_al_ev.add_argument("--until", default=None)
    p_al_ev.add_argument("--limit", type=int, default=50)
    p_al_ev.add_argument("--out", default=None, help="Optional file path to export NDJSON audit events")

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
        if args.action == "storage":
            sa = args.storage_action
            if sa == "update":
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
            if sa == "availability":
                return client.get_cluster_storage_availability(
                    region=args.region,
                    accelerator_type=args.accelerator_type,
                    tier1_networking_enabled=bool(args.tier1_networking),
                )
            if sa == "lustre-resize":
                return client.resize_cluster_lustre(
                    args.cluster_id,
                    new_capacity_gib=int(args.capacity_gib),
                    requested_tier_mbps_per_tib=args.tier_mbps,
                    idempotency_key=idem_key,
                )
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
            if ua == "converge-gpu-nodes":
                if not args.confirm:
                    raise ValueError(
                        "GPU_CONVERGENCE_CONFIRMATION_REQUIRED: pass --confirm to converge physical GPU node pools."
                    )
                return client.converge_cluster_gpu_nodes(
                    args.cluster_id,
                    disruption_mode=args.disruption_mode,
                    soak_duration_seconds=int(args.soak_seconds),
                    idempotency_key=idem_key,
                )
        if args.action == "ssh-keys":
            ska = args.ssh_keys_action
            if ska == "set":
                keys: list[str] = list(args.public_keys or [])
                if args.keys_file:
                    raw_text = Path(args.keys_file).expanduser().read_text(encoding="utf-8")
                    if "-----BEGIN" in raw_text.upper() or "PRIVATE KEY" in raw_text.upper():
                        raise ValueError(
                            "SSH_PRIVATE_KEY_REJECTED: --keys-file appears to contain a private key; "
                            "provide only OpenSSH public keys (.pub)."
                        )
                    keys.extend(
                        line.strip()
                        for line in raw_text.splitlines()
                        if line.strip() and not line.strip().startswith("#")
                    )
                if args.disable:
                    if keys:
                        raise ValueError("SSH_KEYS_CONFLICT: --disable cannot be combined with --key or --keys-file.")
                    return client.set_cluster_ssh_keys(args.cluster_id, [], idempotency_key=idem_key)
                if not keys:
                    raise ValueError("SSH_KEYS_REQUIRED: supply --key, --keys-file, or --disable.")
                return client.set_cluster_ssh_keys(args.cluster_id, keys, idempotency_key=idem_key)
            if ska == "add":
                key_val = args.public_key
                if args.key_file:
                    if key_val:
                        raise ValueError("SSH_KEY_CONFLICT: pass either --key or --key-file, not both.")
                    raw_key_text = Path(args.key_file).expanduser().read_text(encoding="utf-8")
                    if "-----BEGIN" in raw_key_text.upper() or "PRIVATE KEY" in raw_key_text.upper():
                        raise ValueError(
                            "SSH_PRIVATE_KEY_REJECTED: --key-file appears to contain a private key; "
                            "provide only an OpenSSH public key (.pub)."
                        )
                    key_val = raw_key_text.strip()
                if not key_val:
                    raise ValueError("SSH_KEY_REQUIRED: pass --key or --key-file.")
                return client.add_cluster_ssh_key(args.cluster_id, key_val, idempotency_key=idem_key)
        if args.action == "node-access":
            naa = args.node_access_action
            if naa == "update":
                return client.update_cluster_node_access(
                    args.cluster_id,
                    node_remote_access_enabled=args.remote_access == "true",
                    node_admin_enabled=args.node_admin == "true",
                    node_admin_risk_acknowledged=bool(args.acknowledge_risk),
                    authorized_cidrs=list(args.cidrs) if args.cidrs is not None else None,
                    reimage_workflow_requested=bool(args.request_reimage),
                )
            if naa == "reimage-complete":
                erase_ev = _load_json_arg(None, file_path=args.hardware_erase_file, label="hardware-erase")
                prov_ev = (
                    _load_json_arg(None, file_path=args.provider_reimage_file, label="provider-reimage")
                    if args.provider_reimage_file
                    else None
                )
                return client.complete_cluster_node_access_reimage(
                    args.cluster_id,
                    workflow_id=args.workflow_id,
                    hardware_erase_evidence=erase_ev,
                    provider_reimage_evidence=prov_ev,
                )
        if args.action == "private-links":
            pla = args.private_links_action
            if pla == "list":
                return client.list_cluster_private_links(args.cluster_id)
            if pla == "create":
                return client.create_cluster_private_link(
                    args.cluster_id,
                    connectivity_type=args.connectivity_type,
                    customer_cloud_account_id=args.account_id,
                    customer_vpc_or_network=args.vpc,
                    customer_region=args.region,
                    allowed_principals=list(args.principals or []),
                    idempotency_key=idem_key,
                )
            if pla == "verify":
                return client.verify_cluster_private_link(args.cluster_id, args.link_id)
            if pla == "delete":
                return client.delete_cluster_private_link(args.cluster_id, args.link_id)
        if args.action == "s3-mounts":
            s3a = args.s3_mounts_action
            if s3a == "list":
                return client.list_cluster_s3_mounts(args.cluster_id)
            if s3a == "create":
                return client.create_cluster_s3_mount(
                    args.cluster_id,
                    mount_name=args.mount_name,
                    bucket_name=args.bucket_name,
                    provider_type=args.provider_type,
                    region=args.region,
                    endpoint_url=args.endpoint_url,
                    prefix=args.prefix,
                    read_only=not bool(args.read_write),
                    auth_mode=args.auth_mode,
                    iam_role_arn=args.iam_role_arn,
                    kms_secret_ref=args.kms_secret_ref,
                    idempotency_key=idem_key,
                )
            if s3a == "verify":
                return client.verify_cluster_s3_mount(args.cluster_id, args.mount_id)
            if s3a == "delete":
                return client.delete_cluster_s3_mount(args.cluster_id, args.mount_id)
        if args.action == "compute-nodes" and args.compute_nodes_action == "update":
            if not args.confirm:
                raise ValueError(
                    "COMPUTE_NODES_CONFIRMATION_REQUIRED: pass --confirm to dispatch a billable "
                    "compute node pool update."
                )
            cn_payload = _load_json_arg(None, file_path=args.spec_file, label="spec") if args.spec_file else {}
            if args.cpu_nodes is not None:
                cn_payload["cpuComputeNodes"] = int(args.cpu_nodes)
            if args.cpu_arch is not None:
                cn_payload["cpuArchitecture"] = args.cpu_arch
            if args.cpu_machine_type is not None:
                cn_payload["cpuMachineType"] = args.cpu_machine_type
            if args.capacity_type is not None:
                cn_payload["capacityType"] = args.capacity_type
            if args.simulated_gpus_per_cpu_node is not None:
                cn_payload["simulatedGpusPerCpuNode"] = int(args.simulated_gpus_per_cpu_node)
            if args.kwok_nodes is not None:
                cn_payload["kwokVirtualGpuNodes"] = int(args.kwok_nodes)
            if args.simulated_gpus_per_kwok_node is not None:
                cn_payload["simulatedGpusPerKwokNode"] = int(args.simulated_gpus_per_kwok_node)
            if args.simulated_accelerator is not None:
                cn_payload["simulatedAcceleratorType"] = args.simulated_accelerator
            if args.physical_gpu_spot_nodes is not None:
                cn_payload["physicalGpuSpotNodes"] = int(args.physical_gpu_spot_nodes)
            return client.assign_cluster_compute_nodes(args.cluster_id, cn_payload, idempotency_key=idem_key)
        if args.action == "self-heal":
            if not args.confirm:
                raise ValueError("SELF_HEAL_CONFIRMATION_REQUIRED: pass --confirm to dispatch hot-spare self-healing.")
            return client.trigger_cluster_self_heal(
                args.cluster_id,
                faulted_unit_id=args.faulted_unit_id,
                fault_trigger=args.fault_trigger,
                idempotency_key=idem_key,
            )
        if args.action == "sla-reconcile":
            sla_payload = _load_json_arg(None, file_path=args.spec_file, label="spec") if args.spec_file else {}
            if args.environment is not None:
                sla_payload["environment"] = args.environment
            if args.escalation_threshold_seconds is not None:
                sla_payload["escalationThresholdSeconds"] = int(args.escalation_threshold_seconds)
            if args.emit_telemetry:
                sla_payload["emitTelemetry"] = True
            if args.no_canonical_presets:
                sla_payload["includeCanonicalPresets"] = False
            return client.reconcile_cluster_contract_delivery(args.cluster_id, sla_payload)
        if args.action == "remittance" and args.remittance_action == "submit":
            return client.submit_cluster_remittance_advice(
                args.cluster_id,
                bank_wire_reference=args.wire_ref,
                invoice_id=args.invoice_id,
                remitter_bank_name=args.bank_name,
                remitted_amount_usd=args.amount_usd,
                submitted_by=args.submitted_by,
                idempotency_key=idem_key,
            )
        if args.action == "grafana":
            ga = args.grafana_action
            if ga == "get":
                return client.get_cluster_grafana_observability(args.cluster_id)
            if ga == "set":
                return client.update_cluster_grafana_observability(
                    args.cluster_id,
                    public_grafana=args.public == "true",
                )
        if args.action == "swap-generation":
            if not args.confirm:
                raise ValueError("SWAP_GENERATION_CONFIRMATION_REQUIRED: pass --confirm to swap hardware generation.")
            return client.swap_cluster_generation(
                args.cluster_id,
                target_accelerator=args.target_accelerator,
                target_xpu_count=args.target_xpus,
                elapsed_hours=args.elapsed_hours,
                idempotency_key=idem_key,
            )
        if args.action == "manifests":
            return client.get_cluster_manifests(args.cluster_id)
        if args.action == "delete":
            if not args.confirm:
                raise ValueError("CLUSTER_DELETE_CONFIRMATION_REQUIRED: pass --confirm to decommission this cluster.")
            return client.delete_cluster(args.cluster_id)
        if args.action == "audit-logs":
            ala = args.audit_logs_action
            if ala == "status":
                return client.get_cluster_audit_logs_config(args.cluster_id)
            if ala == "enable":
                return client.update_cluster_audit_logs_config(
                    args.cluster_id,
                    enabled=True,
                    policy_profile=args.profile,
                    flush_interval_seconds=args.flush_interval_seconds,
                    max_batch_bytes=args.max_batch_bytes,
                    query_ingest_enabled=getattr(args, "query_ingest_enabled", None),
                )
            if ala == "disable":
                return client.update_cluster_audit_logs_config(args.cluster_id, enabled=False)
            if ala == "policy" and args.audit_policy_action == "set":
                return client.update_cluster_audit_logs_config(
                    args.cluster_id,
                    policy_profile=args.profile,
                )
            if ala == "oidc-identity":
                result = client.get_cluster_audit_logs_oidc_identity(args.cluster_id)
                if args.jwks_out:
                    out_path = Path(args.jwks_out).expanduser()
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    out_path.write_text(
                        json.dumps(result.get("jwks", {"keys": []}), indent=2, sort_keys=True) + "\n",
                        encoding="utf-8",
                    )
                    return {**result, "jwksWrittenTo": str(out_path)}
                return result
            if ala == "sinks":
                sa = args.audit_sinks_action
                if sa == "list":
                    return client.list_cluster_audit_logs_sinks(args.cluster_id)
                if sa == "create":
                    return client.create_cluster_audit_logs_sink(
                        args.cluster_id,
                        name=args.name,
                        sink_type=args.sink_type,
                        bucket=args.bucket,
                        prefix=args.prefix,
                        auth_mode=args.auth_mode,
                        wif_audience=args.wif_audience,
                        wif_service_account_email=args.wif_service_account,
                        region=args.region,
                        role_arn=args.role_arn,
                        url=args.url,
                        secret_ref=args.secret_ref,
                        idempotency_key=idem_key,
                    )
                if sa == "verify":
                    return client.verify_cluster_audit_logs_sink(args.cluster_id, args.sink_id)
                if sa == "delete":
                    return client.delete_cluster_audit_logs_sink(args.cluster_id, args.sink_id)
            if ala == "events":
                if args.out:
                    ndjson_text = client.export_cluster_audit_logs_events_ndjson(
                        args.cluster_id,
                        verb=args.verb,
                        namespace=args.namespace,
                        resource=args.resource,
                        user=args.user,
                        min_status_code=args.min_status_code,
                        since=args.since,
                        until=args.until,
                        limit=args.limit,
                    )
                    out_path = Path(args.out).expanduser()
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    out_path.write_text(ndjson_text, encoding="utf-8")
                    line_count = len([ln for ln in ndjson_text.splitlines() if ln.strip()])
                    return {"clusterId": args.cluster_id, "writtenTo": str(out_path), "count": line_count}
                return client.query_cluster_audit_logs_events(
                    args.cluster_id,
                    verb=args.verb,
                    namespace=args.namespace,
                    resource=args.resource,
                    user=args.user,
                    min_status_code=args.min_status_code,
                    since=args.since,
                    until=args.until,
                    limit=args.limit,
                )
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
