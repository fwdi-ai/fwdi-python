"""Phase 1 (Agent Factory & Reimaginer 360°) and Phase 3 (`fwdi local` emulator) CLI registration & handlers."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import yaml

from fwdi._reimaginer_ops import _ALLOWED_SHADOW_SPEC_KEYS
from fwdi.client import ForwardClient
from fwdi.local_emulator import (
    build_remote_promotion_plan,
    evaluate_local_guardrails,
    evaluate_local_roe,
    list_local_run_receipts,
    load_local_run_receipt,
    local_sandbox_create,
    local_sandbox_delete,
    local_sandbox_exec,
    local_sandbox_list,
    local_sandbox_snapshot,
    run_local_env_verify,
    run_local_eval,
    run_local_flow,
    run_local_reimaginer_shadow,
    run_local_train_smoke,
    validate_local_dataset,
)
from fwdi.testing import LocalForwardServer


def _load_json_or_yaml(path_or_json: str | None) -> dict[str, Any]:
    if not path_or_json:
        return {}
    stripped = path_or_json.strip()
    if stripped.startswith("{"):
        parsed = json.loads(stripped)
        if not isinstance(parsed, dict):
            raise ValueError("Inline JSON payload must be an object.")
        return parsed
    p = Path(stripped).expanduser()
    if not p.is_file():
        raise FileNotFoundError(f"Input file not found: {p}")
    raw = p.read_text(encoding="utf-8")
    loaded = json.loads(raw) if p.suffix.lower() == ".json" else yaml.safe_load(raw)
    if not isinstance(loaded, dict):
        raise ValueError(f"File '{p}' must contain a JSON/YAML object.")
    return loaded


def register_phase1_and_local_parsers(
    sub: Any,
    *,
    tpl_sub: Any,
    apps_sub: Any,
    agt_sub: Any,
) -> None:
    """Register all Phase 1 (FCLI-20) and Phase 3 (FCLI-22 `fwdi local`) CLI subparsers."""
    # --- Extend `templates` (FCLI-20b) ---
    p_tpl_get = tpl_sub.add_parser("get", help="Inspect a versioned Agent template")
    p_tpl_get.add_argument("template_id")
    p_tpl_get.add_argument("--version", default=None)

    p_tpl_pub = tpl_sub.add_parser("publish", help="Validate, gate, sign, and publish a tenant Agent template")
    p_tpl_pub.add_argument("--spec", required=True, help="JSON/YAML template spec file or inline JSON")
    p_tpl_pub.add_argument("--visibility", default="tenant_private")
    p_tpl_pub.add_argument("--skip-eval-gate", action="store_true", default=False)

    p_tpl_inst = tpl_sub.add_parser("instantiate", help="Instantiate a template into Studio, Hosted App, or Reimaginer")
    p_tpl_inst.add_argument("template_id")
    p_tpl_inst.add_argument("--file", dest="spec_file", default=None, help="JSON/YAML instantiation payload")
    p_tpl_inst.add_argument("--version", default=None)
    p_tpl_inst.add_argument("--delivery-mode", default="self_serve_studio")
    p_tpl_inst.add_argument("--slug", default=None, help="Optional Hosted App slug")
    p_tpl_inst.add_argument("--roe-attestation-id", default=None)

    p_tpl_rev = tpl_sub.add_parser("revoke", help="Revoke a tenant template version so future installs fail closed")
    p_tpl_rev.add_argument("template_id")
    p_tpl_rev.add_argument("--version", required=True)
    p_tpl_rev.add_argument("--reason", required=True)

    p_tpl_in = tpl_sub.add_parser("installations", help="Operate template installations (list, get, upgrade, rollback)")
    tpl_in_sub = p_tpl_in.add_subparsers(dest="inst_action", required=True)
    tpl_in_sub.add_parser("list", help="List tenant template installations")
    p_ti_get = tpl_in_sub.add_parser("get", help="Inspect a template installation")
    p_ti_get.add_argument("installation_id")
    p_ti_up = tpl_in_sub.add_parser("upgrade", help="Upgrade a template installation to a target version")
    p_ti_up.add_argument("installation_id")
    p_ti_up.add_argument("--target-version", required=True)
    p_ti_up.add_argument("--params", dest="params_file", default=None)
    p_ti_up.add_argument("--roe-attestation-id", default=None)
    p_ti_up.add_argument("--skip-eval-gate", action="store_true", default=False)
    p_ti_rb = tpl_in_sub.add_parser("rollback", help="Roll back a template installation atomically")
    p_ti_rb.add_argument("installation_id")
    p_ti_rb.add_argument("--reason", default="operator_requested_rollback")
    p_ti_fb = tpl_in_sub.add_parser("secops-feedback", help="Record analyst shadow-mode feedback on a SecOps install")
    p_ti_fb.add_argument("installation_id")
    p_ti_fb.add_argument("--file", dest="feedback_file", required=True, help="JSON/YAML shadow feedback payload")

    p_tpl_roe = tpl_sub.add_parser("roe", help="Manage Dual-Approval Rules of Engagement (RoE) attestations")
    tpl_roe_sub = p_tpl_roe.add_subparsers(dest="roe_action", required=True)
    p_roe_get = tpl_roe_sub.add_parser("get", help="Get signed RoE attestation bound to an installation")
    p_roe_get.add_argument("installation_id")
    p_roe_req = tpl_roe_sub.add_parser("request", help="Submit Step-1 Dual-Approval SoD RoE request")
    p_roe_req.add_argument("--installation-id", default=None)
    p_roe_req.add_argument("--template-id", default=None)
    p_roe_req.add_argument("--file", dest="roe_file", required=True, help="JSON/YAML RoE scope payload")
    p_roe_att = tpl_roe_sub.add_parser("attest", help="Submit Step-2 Dual-Approval SoD RoE attestation")
    p_roe_att.add_argument("--installation-id", default=None)
    p_roe_att.add_argument("--template-id", default=None)
    p_roe_att.add_argument("--file", dest="roe_file", required=True, help="JSON/YAML RoE attestation payload")
    p_roe_rev = tpl_roe_sub.add_parser(
        "revoke", help="Immediately revoke an installation or standalone RoE attestation"
    )
    p_roe_rev.add_argument("--installation-id", default=None)
    p_roe_rev.add_argument("--attestation-id", default=None)
    p_roe_rev.add_argument("--reason", required=True)
    p_roe_rqg = tpl_roe_sub.add_parser("request-get", help="Inspect a pending RoE approval request")
    p_roe_rqg.add_argument("request_id")
    p_roe_atg = tpl_roe_sub.add_parser("attestation-get", help="Inspect a signed RoE attestation by ID")
    p_roe_atg.add_argument("attestation_id")
    p_roe_aud = tpl_roe_sub.add_parser("audit-receipts", help="List immutable RoE execution & HITL audit receipts")
    p_roe_aud.add_argument("attestation_id")
    p_roe_aud.add_argument("--run-id", default=None)
    p_roe_aud.add_argument("--limit", type=int, default=200)

    # --- Extend `apps` (FCLI-20b) ---
    p_app_cr = apps_sub.add_parser("create", help="Create a tenant-scoped Stage-03 hosted Agent application")
    p_app_cr.add_argument("--slug", required=True)
    p_app_cr.add_argument("--name", required=True)
    p_app_cr.add_argument("--description", default="")
    p_app_cr.add_argument("--flow-id", default=None)
    p_app_cr.add_argument("--file", dest="app_file", default=None, help="Optional full JSON/YAML app spec")

    p_app_run = apps_sub.add_parser("run", help="Execute a live Stage-03 hosted Agent application run")
    p_app_run.add_argument("slug")
    p_app_run.add_argument("--prompt", required=True)
    p_app_run.add_argument("--thread-id", default=None)
    p_app_run.add_argument("--requested-tool", default=None)
    p_app_run.add_argument("--require-approval", action="store_true", default=False)

    p_app_gh = apps_sub.add_parser("guest-hitl", help="Mint or consume single-use HMAC external guest HITL links")
    app_gh_sub = p_app_gh.add_subparsers(dest="gh_action", required=True)
    p_gh_mint = app_gh_sub.add_parser("mint", help="Mint a time-limited guest HITL link for a pending approval")
    p_gh_mint.add_argument("slug")
    p_gh_mint.add_argument("--approval-id", required=True)
    p_gh_mint.add_argument("--ttl-seconds", type=int, default=3600)
    p_gh_mint.add_argument("--reviewer-email", default=None)
    p_gh_dec = app_gh_sub.add_parser("decide", help="Approve or reject a guest HITL link token")
    p_gh_dec.add_argument("token")
    p_gh_dec.add_argument("--decision", choices=["approve", "reject"], required=True)
    p_gh_dec.add_argument("--note", default=None)

    p_app_ch = apps_sub.add_parser(
        "channels", help="Manage multi-channel bindings (Slack, WhatsApp, email, cron, webhook)"
    )
    app_ch_sub = p_app_ch.add_subparsers(dest="ch_action", required=True)
    p_ch_ls = app_ch_sub.add_parser("list", help="List configured channel bindings for a hosted app")
    p_ch_ls.add_argument("slug")
    p_ch_set = app_ch_sub.add_parser("set", help="Create or update a channel publisher binding")
    p_ch_set.add_argument("slug")
    p_ch_set.add_argument("--type", dest="channel_type", required=True)
    p_ch_set.add_argument("--config", dest="config_file", default=None, help="JSON/YAML channel config")
    p_ch_set.add_argument("--disabled", action="store_true", default=False)
    p_ch_cron = app_ch_sub.add_parser("cron-toggle", help="Pause or resume a cron schedule channel")
    p_ch_cron.add_argument("slug")
    p_ch_cron.add_argument("--pause", dest="paused", action="store_true", default=False)
    p_ch_cron.add_argument("--resume", dest="resume_cron", action="store_true", default=False)
    p_ch_del = app_ch_sub.add_parser("delete", help="Delete a channel binding from a hosted app")
    p_ch_del.add_argument("slug")
    p_ch_del.add_argument("channel_type")

    p_app_emb = apps_sub.add_parser("embed", help="Inspect or invoke a capability-scoped hosted app embed")
    app_emb_sub = p_app_emb.add_subparsers(dest="embed_action", required=True)
    p_emb_get = app_emb_sub.add_parser("get", help="Fetch embed metadata")
    p_emb_get.add_argument("slug")
    p_emb_get.add_argument("--embed-token", default=None)
    p_emb_get.add_argument("--origin", default=None)
    p_emb_run = app_emb_sub.add_parser("run", help="Invoke an embed run")
    p_emb_run.add_argument("slug")
    p_emb_run.add_argument("--prompt", required=True)
    p_emb_run.add_argument("--embed-token", default=None)
    p_emb_run.add_argument("--origin", default=None)
    p_emb_st = app_emb_sub.add_parser("status", help="Poll an embed run by ID")
    p_emb_st.add_argument("slug")
    p_emb_st.add_argument("run_id")
    p_emb_st.add_argument("--embed-token", default=None)
    p_emb_st.add_argument("--origin", default=None)

    p_app_mcp = apps_sub.add_parser("mcp", help="Invoke a hosted app's inbound MCP JSON-RPC 2.0 endpoint")
    p_app_mcp.add_argument("slug")
    p_app_mcp.add_argument("--method", dest="rpc_method", default="tools/list")
    p_app_mcp.add_argument("--params", dest="rpc_params", default=None)

    p_app_ver = apps_sub.add_parser("versions", help="List immutable attested version history for a flow/app")
    p_app_ver.add_argument("flow_id")
    p_app_ver.add_argument("--artifact-kind", default=None)
    p_app_rb = apps_sub.add_parser("rollback", help="Roll back a flow/app atomically to a target version number")
    p_app_rb.add_argument("flow_id")
    p_app_rb.add_argument("--target-version", type=int, required=True)
    p_app_rb.add_argument("--artifact-kind", default=None)

    # --- Extend `agent` with traces & corrections (FCLI-20b) ---
    p_agt_tr = agt_sub.add_parser(
        "traces", help="Inspect hosted-app/Dual-IR traces and propose trace-to-diff corrections"
    )
    agt_tr_sub = p_agt_tr.add_subparsers(dest="traces_action", required=True)
    p_atr_ls = agt_tr_sub.add_parser("list", help="List persisted agent traces")
    p_atr_ls.add_argument("--artifact-id", default=None)
    p_atr_ls.add_argument("--artifact-kind", default=None)
    p_atr_cor = agt_tr_sub.add_parser("correct", help="Propose a trace-to-diff correction")
    p_atr_cor.add_argument("trace_id")
    p_atr_cor.add_argument("--critique", required=True)
    p_atr_cor.add_argument("--expected", required=True)
    p_atr_cor.add_argument("--expect-blocked", action="store_true", default=False)

    p_agt_cor = agt_sub.add_parser("corrections", help="Promote verified trace-to-diff corrections")
    agt_cor_sub = p_agt_cor.add_subparsers(dest="corr_action", required=True)
    p_acor_pr = agt_cor_sub.add_parser("promote", help="Evaluate against golden evals and promote an attested version")
    p_acor_pr.add_argument("correction_id")
    p_acor_pr.add_argument("--file", dest="override_file", default=None)

    # --- Forward Architect (`FCLI-20a`) ---
    p_arch = sub.add_parser(
        "architect", help="Operate Forward Architect (workspace, Stage-01 plan, 3-stage build, insights)"
    )
    arch_sub = p_arch.add_subparsers(dest="action", required=True)
    p_arch_ws = arch_sub.add_parser("workspace", help="Inspect Architect personas, prompt library, and built apps")
    p_arch_ws.add_argument("--persona-id", default=None)
    p_arch_ws.add_argument("--demo", action="store_true", default=False)
    p_arch_pl = arch_sub.add_parser("plan", help="Generate Stage-01 Plan Mode clarifying questions and editable PRD")
    p_arch_pl.add_argument("--prompt", default=None)
    p_arch_pl.add_argument("--persona-id", default=None)
    p_arch_pl.add_argument("--build-mode", default="guided")
    p_arch_pl.add_argument("--language", default="en")
    p_arch_pl.add_argument("--file", dest="spec_file", default=None)
    p_arch_bd = arch_sub.add_parser(
        "build", help="Run all 3 Architect stages and register the generated Studio SuperFlow"
    )
    p_arch_bd.add_argument("--prompt", default=None)
    p_arch_bd.add_argument("--persona-id", default=None)
    p_arch_bd.add_argument("--build-mode", default="guided")
    p_arch_bd.add_argument("--file", dest="spec_file", default=None)
    p_arch_in = arch_sub.add_parser("insights", help="Fetch Enterprise Admin Insights & Opportunity Map")
    p_arch_in.add_argument("--demo", action="store_true", default=False)

    # --- Agent Studio (`FCLI-20a`) ---
    p_std = sub.add_parser("studio", help="Operate Forward Agent Studio (flows, connectors, guardrails, simulations)")
    std_sub = p_std.add_subparsers(dest="action", required=True)
    std_sub.add_parser("workspace", help="Inspect complete 4-pillar Agent Studio workspace state")

    p_std_cn = std_sub.add_parser("connectors", help="Manage tenant OAuth & MCP connectors in Agent Studio")
    std_cn_sub = p_std_cn.add_subparsers(dest="conn_action", required=True)
    std_cn_sub.add_parser("list", help="List tenant OAuth/MCP connectors")
    p_scn_co = std_cn_sub.add_parser("connect", help="Initiate or bind an OAuth/MCP connector")
    p_scn_co.add_argument("provider_id")
    p_scn_co.add_argument("--scope", dest="scopes", action="append", default=[])
    p_scn_co.add_argument("--redirect-uri", default=None)
    p_scn_co.add_argument("--broker-tier", default=None)
    p_scn_cp = std_cn_sub.add_parser("complete", help="Complete a pending OAuth callback with state nonce")
    p_scn_cp.add_argument("connection_id")
    p_scn_cp.add_argument("--state", required=True)
    p_scn_dc = std_cn_sub.add_parser("disconnect", help="Revoke a tenant-owned OAuth/MCP connector")
    p_scn_dc.add_argument("connection_id")

    p_std_fl = std_sub.add_parser("flows", help="Generate, save, validate, publish, and inspect Studio SuperFlows")
    std_fl_sub = p_std_fl.add_subparsers(dest="flow_action", required=True)
    p_sfl_gn = std_fl_sub.add_parser("generate", help="Generate or merge a SuperFlow with Build with AI")
    p_sfl_gn.add_argument("--prompt", required=True)
    p_sfl_gn.add_argument("--name", default=None)
    p_sfl_gn.add_argument("--flow-id", default=None)
    p_sfl_gn.add_argument("--merge-mode", default=None)
    p_sfl_sv = std_fl_sub.add_parser("save", help="Save a SuperFlow graph from a JSON/YAML file")
    p_sfl_sv.add_argument("--file", dest="flow_file", required=True)
    p_sfl_vl = std_fl_sub.add_parser("validate", help="Validate a draft SuperFlow graph against governance rules")
    p_sfl_vl.add_argument("--file", dest="flow_file", required=True)
    p_sfl_pb = std_fl_sub.add_parser("publish", help="Publish an immutable versioned flow after passing simulation")
    p_sfl_pb.add_argument("flow_id")
    p_sfl_pb.add_argument("--simulation-run-id", required=True)
    p_sfl_pb.add_argument("--release-notes", default=None)
    p_sfl_vr = std_fl_sub.add_parser("version", help="Inspect a frozen immutable published flow version")
    p_sfl_vr.add_argument("flow_id")
    p_sfl_vr.add_argument("version")

    p_std_gr = std_sub.add_parser("guardrails", help="Configure and test Studio Responsible AI guardrail policies")
    std_gr_sub = p_std_gr.add_subparsers(dest="gr_action", required=True)
    p_sgr_st = std_gr_sub.add_parser("set", help="Save tenant Responsible AI guardrail policy")
    p_sgr_st.add_argument("--name", default="enterprise_default_policy")
    p_sgr_st.add_argument("--apply-on", default="input_and_output")
    p_sgr_st.add_argument("--file", dest="policy_file", default=None)
    p_sgr_ts = std_gr_sub.add_parser("test", help="Run inline Test-this-policy evaluation")
    p_sgr_ts.add_argument("--text", required=True)
    p_sgr_ts.add_argument("--file", dest="policy_file", default=None)

    p_std_sm = std_sub.add_parser("simulations", help="Run 4-step Agent Simulation Engine and 1-click hardening")
    std_sm_sub = p_std_sm.add_subparsers(dest="sim_action", required=True)
    p_ssm_rn = std_sm_sub.add_parser("run", help="Execute 4-step Agent Simulation Engine on a saved flow")
    p_ssm_rn.add_argument("--target-id", required=True)
    p_ssm_rn.add_argument("--target-name", required=True)
    p_ssm_rn.add_argument("--scenarios", type=int, default=18)
    p_ssm_hd = std_sm_sub.add_parser("harden", help="Apply 1-click Agent Hardening patches from a simulation run")
    p_ssm_hd.add_argument("simulation_run_id")

    # --- Forward Reimaginer (`FCLI-20a`) ---
    p_reim = sub.add_parser("reimaginer", help="Operate Forward Reimaginer (RADAR FDE engagements & stage sign-offs)")
    reim_sub = p_reim.add_subparsers(dest="action", required=True)
    reim_sub.add_parser("workspace", help="Inspect RADAR methodology catalog, FDE pod roles, and engagements")
    p_reim_eg = reim_sub.add_parser("engagements", help="Create or sign off on Forward Reimaginer RADAR engagements")
    reim_eg_sub = p_reim_eg.add_subparsers(dest="eng_action", required=True)
    p_reg_cr = reim_eg_sub.add_parser("create", help="Create a tenant-scoped Forward Reimaginer RADAR engagement")
    p_reg_cr.add_argument("--process-name", required=True)
    p_reg_cr.add_argument("--department", default="Operations")
    p_reg_cr.add_argument("--business-owner", default="Operations Owner")
    p_reg_cr.add_argument("--entry-ramp", default="prototype_72h")
    p_reg_cr.add_argument("--system", dest="systems", action="append", default=[])
    p_reg_cr.add_argument("--baseline-hours", type=float, default=40.0)
    p_reg_cr.add_argument("--target-hours", type=float, default=0.5)
    p_reg_so = reim_eg_sub.add_parser("sign-off", help="Record explicit business-owner sign-off for a RADAR stage")
    p_reg_so.add_argument("engagement_id")
    p_reg_so.add_argument("--stage", required=True)
    p_reg_so.add_argument("--signer", required=True)
    p_reg_so.add_argument("--notes", default="")

    # --- FDE Hybrid Reimaginer Workbench (`FCLI-26` / `ENG-9765`) ---
    p_reim_wb = reim_sub.add_parser(
        "workbench", help="Inspect Hybrid Human + Digital FDE Workbench state for a Reimaginer engagement"
    )
    p_reim_wb.add_argument("engagement_id")

    p_reim_sod = reim_sub.add_parser(
        "dual-sod-sign-off",
        help="Record named Business Owner + Security Approver Dual-SoD RADAR sign-off",
    )
    p_reim_sod.add_argument("engagement_id")
    p_reim_sod.add_argument(
        "--stage",
        choices=["reimagine", "align", "deploy", "adopt", "realize"],
        required=True,
    )
    p_reim_sod.add_argument("--business-owner", required=True, help="Named business owner principal")
    p_reim_sod.add_argument("--security-approver", required=True, help="Distinct security approver principal")
    p_reim_sod.add_argument("--callback-channel", choices=["console", "slack", "linear"], default="console")
    p_reim_sod.add_argument("--callback-ref", default=None, help="Optional Slack/Linear callback message reference")
    p_reim_sod.add_argument("--notes", default="")

    p_reim_sc = reim_sub.add_parser(
        "shadow-calibration",
        help="Update live Shadow-Mode agreement curve, disagreement clusters & Cost per Accepted Outcome",
    )
    p_reim_sc.add_argument("engagement_id")
    p_reim_sc.add_argument(
        "--spec-file", default=None, help="Optional JSON/YAML calibration payload (merged with flags)"
    )
    p_reim_sc.add_argument("--shadow-days", type=int, default=None, help="Shadow days observed (>= 0)")
    p_reim_sc.add_argument("--replayed-cases", type=int, default=None, help="Replayed cases count (>= 0)")
    p_reim_sc.add_argument("--agreement-rate", default=None, help="Human agreement rate in [0, 1] (decimal)")
    p_reim_sc.add_argument("--min-agreement-rate", default=None, help="Minimum agreement threshold in [0.80, 1.00]")
    p_reim_sc.add_argument(
        "--p95-latency-regression-pct", default=None, help="P95 latency regression percentage (>= 0)"
    )
    p_reim_sc.add_argument("--ungrounded-schema-refs", type=int, default=None, help="Ungrounded schema reference count")
    p_reim_sc.add_argument("--accepted-outcomes", type=int, default=None, help="Accepted outcome count (>= 0)")
    p_reim_sc.add_argument("--total-cost-usd", default=None, help="Total cost in USD (>= 0, decimal)")
    p_reim_sc.add_argument("--clusters-file", default=None, help="JSON/YAML file listing disagreement_clusters")

    p_reim_sp = reim_sub.add_parser(
        "skill-patches",
        help="Approve Teach-by-Correcting SKILL.md patches from Shadow-Mode disagreement clusters",
    )
    reim_sp_sub = p_reim_sp.add_subparsers(dest="sp_action", required=True)
    p_rsp_ap = reim_sp_sub.add_parser("approve", help="Approve a SKILL.md patch for a disagreement cluster")
    p_rsp_ap.add_argument("engagement_id")
    p_rsp_ap.add_argument("cluster_id")
    p_rsp_ap.add_argument("--confirm", action="store_true", default=False, help="Confirm SKILL.md patch approval")

    # --- 3D Vector Maps (`FCLI-20b`) ---
    p_vm = sub.add_parser("vector-maps", help="Build, inspect, and query tenant-isolated 3D Vector Maps")
    vm_sub = p_vm.add_subparsers(dest="action", required=True)
    p_vm_jb = vm_sub.add_parser("jobs", help="Create or poll 3D Vector Map projection jobs")
    vm_jb_sub = p_vm_jb.add_subparsers(dest="job_action", required=True)
    p_vm_cr = vm_jb_sub.add_parser("create", help="Start a 3D Vector Map projection job")
    p_vm_cr.add_argument("--scope", dest="scopes", action="append", default=[])
    p_vm_cr.add_argument("--method", default="pca")
    p_vm_cr.add_argument("--max-points", type=int, default=10000)
    p_vm_cr.add_argument("--vault-id", dest="vault_ids", action="append", default=[])
    p_vm_cr.add_argument("--file", dest="spec_file", default=None)
    p_vm_gt = vm_jb_sub.add_parser("get", help="Get status & manifest of a 3D Vector Map job")
    p_vm_gt.add_argument("job_id")
    p_vm_gt.add_argument("--source-backend", default=None)
    p_vm_pt = vm_sub.add_parser("points", help="Fetch 3D Vector Map points (json or binary byte count)")
    p_vm_pt.add_argument("map_id")
    p_vm_pt.add_argument("--format", dest="response_format", choices=["json", "binary"], default="json")
    p_vm_qr = vm_sub.add_parser("query", help="Project a live semantic query into an existing 3D Vector Map")
    p_vm_qr.add_argument("map_id")
    p_vm_qr.add_argument("--query", required=True)
    p_vm_qr.add_argument("--top-k", type=int, default=10)

    # --- Local Small-Test & Remote-Parity Emulator (`FCLI-22`) ---
    p_loc = sub.add_parser(
        "local",
        help="Run $0-burn local small tests & remote-parity emulators across all Forward products",
    )
    loc_sub = p_loc.add_subparsers(dest="local_action", required=True)

    p_loc_srv = loc_sub.add_parser("server", help="Start local in-process Forward API contract emulator (127.0.0.1)")
    p_loc_srv.add_argument("--host", default="127.0.0.1")
    p_loc_srv.add_argument("--port", type=int, default=8787)
    p_loc_srv.add_argument("--record", dest="record_path", default=None, help="Record JSONL transcript")
    p_loc_srv.add_argument("--replay", dest="replay_path", default=None, help="Replay JSONL transcript offline")

    p_loc_ds = loc_sub.add_parser("dataset", help="Validate local JSONL datasets before uploading to Model Factory")
    loc_ds_sub = p_loc_ds.add_subparsers(dest="ds_action", required=True)
    p_lds_vl = loc_ds_sub.add_parser(
        "validate", help="Validate SFT/DPO/RL JSONL schema, token budgets & secret hygiene"
    )
    p_lds_vl.add_argument("dataset_path")
    p_lds_vl.add_argument("--task", choices=["sft", "dpo", "rl"], default="sft")
    p_lds_vl.add_argument("--max-tokens", type=int, default=8192)
    p_lds_vl.add_argument("--state-dir", default=None)

    p_loc_env = loc_sub.add_parser("env", help="Verify user verifier/environment scripts locally before RL rollouts")
    loc_env_sub = p_loc_env.add_subparsers(dest="env_action", required=True)
    p_lenv_vr = loc_env_sub.add_parser(
        "verify", help="Run local verifier episodes and check determinism & reward bounds"
    )
    p_lenv_vr.add_argument("target_path")
    p_lenv_vr.add_argument("--episodes", type=int, default=3)
    p_lenv_vr.add_argument("--backend", choices=["stub", "openai-compat"], default="stub")
    p_lenv_vr.add_argument("--endpoint", default=None)
    p_lenv_vr.add_argument("--model", default="local-stub")
    p_lenv_vr.add_argument("--seed", type=int, default=42)
    p_lenv_vr.add_argument("--state-dir", default=None)

    p_loc_tr = loc_sub.add_parser("train", help="Run a tiny local training smoke loop emitting a promotable receipt")
    p_loc_tr.add_argument("--spec", dest="spec_path", default=None, help="JSON/YAML training spec")
    p_loc_tr.add_argument("--model", default=None)
    p_loc_tr.add_argument("--method", default="lora")
    p_loc_tr.add_argument("--dataset", dest="dataset_path", default=None)
    p_loc_tr.add_argument("--steps", type=int, default=3)
    p_loc_tr.add_argument("--seed", type=int, default=42)
    p_loc_tr.add_argument("--state-dir", default=None)

    p_loc_ev = loc_sub.add_parser("eval", help="Score a local eval JSONL dataset with a stub or local model endpoint")
    p_loc_ev.add_argument("dataset_path")
    p_loc_ev.add_argument("--backend", choices=["stub", "openai-compat"], default="stub")
    p_loc_ev.add_argument("--endpoint", default=None)
    p_loc_ev.add_argument("--model", default="local-stub")
    p_loc_ev.add_argument("--min-score", type=float, default=0.0)
    p_loc_ev.add_argument("--state-dir", default=None)

    p_loc_fl = loc_sub.add_parser("flow", help="Validate and execute a Studio SuperFlow locally with mocked MCP tools")
    loc_fl_sub = p_loc_fl.add_subparsers(dest="flow_action", required=True)
    p_lfl_rn = loc_fl_sub.add_parser("run", help="Run a SuperFlow DAG locally with guardrails & HITL simulation")
    p_lfl_rn.add_argument("flow_path")
    p_lfl_rn.add_argument("--prompt", required=True)
    p_lfl_rn.add_argument("--mock-mcp", dest="mock_mcp_path", default=None)
    p_lfl_rn.add_argument("--hitl", choices=["auto-approve", "deny", "interrupt"], default="auto-approve")
    p_lfl_rn.add_argument("--policy", dest="policy_path", default=None)
    p_lfl_rn.add_argument("--state-dir", default=None)

    p_loc_gr = loc_sub.add_parser("guardrails", help="Evaluate text & tool actions against local Responsible AI rules")
    loc_gr_sub = p_loc_gr.add_subparsers(dest="gr_action", required=True)
    p_lgr_ts = loc_gr_sub.add_parser("test", help="Test text/tool action against local guardrail policy")
    p_lgr_ts.add_argument("--text", required=True)
    p_lgr_ts.add_argument("--policy", dest="policy_path", default=None)
    p_lgr_ts.add_argument("--tool", default=None)
    p_lgr_ts.add_argument("--external-write", action="store_true", default=False)

    p_loc_roe = loc_sub.add_parser(
        "roe-check", help="Validate Rules-of-Engagement scope, SoD & target containment offline"
    )
    p_loc_roe.add_argument("roe_path")
    p_loc_roe.add_argument("--target-host", default=None)
    p_loc_roe.add_argument("--target-cidr", default=None)
    p_loc_roe.add_argument("--action", dest="roe_check_action", default="read")

    p_loc_reim = loc_sub.add_parser("reimaginer", help="Run local Reimaginer shadow-mode agreement diffs")
    loc_reim_sub = p_loc_reim.add_subparsers(dest="reim_action", required=True)
    p_lrm_sh = loc_reim_sub.add_parser("shadow", help="Compare candidate outputs against baseline traces")
    p_lrm_sh.add_argument("--baseline", required=True)
    p_lrm_sh.add_argument("--candidate", required=True)
    p_lrm_sh.add_argument("--min-agreement", type=float, default=0.9)
    p_lrm_sh.add_argument("--state-dir", default=None)

    p_loc_sbx = loc_sub.add_parser("sandbox", help="Emulate Forward Sandboxes locally (Docker/Podman or subprocess)")
    loc_sbx_sub = p_loc_sbx.add_subparsers(dest="sbx_action", required=True)
    p_lsbx_cr = loc_sbx_sub.add_parser("create", help="Create a local emulated sandbox")
    p_lsbx_cr.add_argument("--name", required=True)
    p_lsbx_cr.add_argument("--image", default="python:3.13-slim")
    p_lsbx_cr.add_argument("--runtime", choices=["auto", "docker", "podman", "subprocess"], default="auto")
    p_lsbx_cr.add_argument("--state-dir", default=None)
    p_lsbx_ls = loc_sbx_sub.add_parser("list", help="List local emulated sandboxes")
    p_lsbx_ls.add_argument("--state-dir", default=None)
    p_lsbx_ex = loc_sbx_sub.add_parser("exec", help="Execute a command inside a local emulated sandbox")
    p_lsbx_ex.add_argument("sandbox_id")
    p_lsbx_ex.add_argument("--workdir", default=None)
    p_lsbx_ex.add_argument("--timeout", type=float, default=60.0)
    p_lsbx_ex.add_argument("--state-dir", default=None)
    p_lsbx_ex.add_argument("cmd", nargs="+")
    p_lsbx_sn = loc_sbx_sub.add_parser("snapshot", help="Capture a local workspace snapshot")
    p_lsbx_sn.add_argument("sandbox_id")
    p_lsbx_sn.add_argument("--name", default=None)
    p_lsbx_sn.add_argument("--state-dir", default=None)
    p_lsbx_dl = loc_sbx_sub.add_parser("delete", help="Delete a local emulated sandbox")
    p_lsbx_dl.add_argument("sandbox_id")
    p_lsbx_dl.add_argument("--state-dir", default=None)

    p_loc_runs = loc_sub.add_parser("runs", help="List or inspect persisted `.fwdi/runs/*.json` local receipts")
    loc_runs_sub = p_loc_runs.add_subparsers(dest="runs_action", required=True)
    p_lr_ls = loc_runs_sub.add_parser("list", help="List local emulator run receipts")
    p_lr_ls.add_argument("--kind", default=None)
    p_lr_ls.add_argument("--state-dir", default=None)
    p_lr_gt = loc_runs_sub.add_parser("get", help="Inspect a local emulator run receipt by ID")
    p_lr_gt.add_argument("run_id")
    p_lr_gt.add_argument("--state-dir", default=None)

    p_loc_pr = loc_sub.add_parser(
        "promote", help="Generate remote TEST/PROD promotion command from a passing local run"
    )
    p_loc_pr.add_argument("run_id")
    p_loc_pr.add_argument("--target", choices=["test", "prod"], default="test")
    p_loc_pr.add_argument("--state-dir", default=None)


def handle_local_command(args: argparse.Namespace) -> dict[str, Any]:
    """Execute `fwdi local ...` offline without requiring remote credentials."""
    act = args.local_action
    if act == "server":
        srv = LocalForwardServer(
            host=args.host,
            port=args.port,
            record_path=args.record_path,
            replay_path=args.replay_path,
        )
        srv.serve_forever()
        return {"status": "stopped", "baseUrl": srv.base_url}
    if act == "dataset" and args.ds_action == "validate":
        return validate_local_dataset(
            args.dataset_path,
            task=args.task,
            max_tokens=args.max_tokens,
            state_dir=args.state_dir,
        )
    if act == "env" and args.env_action == "verify":
        return run_local_env_verify(
            args.target_path,
            episodes=args.episodes,
            backend=args.backend,
            endpoint=args.endpoint,
            model=args.model,
            seed=args.seed,
            state_dir=args.state_dir,
        )
    if act == "train":
        if args.spec_path:
            spec_source: str | dict[str, Any] = args.spec_path
        elif args.model:
            spec_source = {"baseModel": args.model, "method": args.method}
        else:
            raise ValueError("Supply either --spec <file> or --model <model_id> for `fwdi local train`.")
        return run_local_train_smoke(
            spec_source,
            steps=args.steps,
            dataset_path=args.dataset_path,
            seed=args.seed,
            state_dir=args.state_dir,
        )
    if act == "eval":
        return run_local_eval(
            args.dataset_path,
            backend=args.backend,
            endpoint=args.endpoint,
            model=args.model,
            min_score=args.min_score,
            state_dir=args.state_dir,
        )
    if act == "flow" and args.flow_action == "run":
        return run_local_flow(
            args.flow_path,
            prompt=args.prompt,
            mock_mcp_path=args.mock_mcp_path,
            hitl=args.hitl,
            policy_path=args.policy_path,
            state_dir=args.state_dir,
        )
    if act == "guardrails" and args.gr_action == "test":
        policy = _load_json_or_yaml(args.policy_path) if args.policy_path else None
        tool_action = {"tool": args.tool, "externalWrite": bool(args.external_write)} if args.tool else None
        return evaluate_local_guardrails(args.text, policy=policy, tool_action=tool_action)
    if act == "roe-check":
        return evaluate_local_roe(
            args.roe_path,
            target_host=args.target_host,
            target_cidr=args.target_cidr,
            action=args.roe_check_action,
        )
    if act == "reimaginer" and args.reim_action == "shadow":
        return run_local_reimaginer_shadow(
            args.baseline,
            args.candidate,
            min_agreement=args.min_agreement,
            state_dir=args.state_dir,
        )
    if act == "sandbox":
        if args.sbx_action == "create":
            return local_sandbox_create(
                name=args.name,
                image=args.image,
                runtime=args.runtime,
                state_dir=args.state_dir,
            )
        if args.sbx_action == "list":
            return local_sandbox_list(state_dir=args.state_dir)
        if args.sbx_action == "exec":
            return local_sandbox_exec(
                args.sandbox_id,
                " ".join(args.cmd),
                workdir=args.workdir,
                timeout=args.timeout,
                state_dir=args.state_dir,
            )
        if args.sbx_action == "snapshot":
            return local_sandbox_snapshot(args.sandbox_id, name=args.name, state_dir=args.state_dir)
        if args.sbx_action == "delete":
            return local_sandbox_delete(args.sandbox_id, state_dir=args.state_dir)
    if act == "runs":
        if args.runs_action == "list":
            return list_local_run_receipts(kind=args.kind, state_dir=args.state_dir)
        if args.runs_action == "get":
            return load_local_run_receipt(args.run_id, state_dir=args.state_dir)
    if act == "promote":
        return build_remote_promotion_plan(args.run_id, target_env=args.target, state_dir=args.state_dir)
    raise ValueError(f"Unsupported local action: {act!r}")


def handle_phase1_command(
    args: argparse.Namespace,
    *,
    client: ForwardClient,
    idem_key: str | None,
) -> dict[str, Any] | None:
    """Dispatch Phase 1 commands (`architect`, `studio`, `reimaginer`, `vector-maps`, `templates`, `apps`, `agent`)."""
    cmd = args.command

    if cmd == "architect":
        if args.action == "workspace":
            return client.get_architect_workspace(persona_id=args.persona_id, demo=args.demo)
        if args.action == "plan":
            spec = _load_json_or_yaml(args.spec_file) if args.spec_file else {}
            if args.prompt:
                spec["prompt"] = args.prompt
            if args.persona_id:
                spec["personaId"] = args.persona_id
            spec.setdefault("buildMode", args.build_mode)
            spec.setdefault("language", args.language)
            return client.create_architect_plan(spec)
        if args.action == "build":
            spec = _load_json_or_yaml(args.spec_file) if args.spec_file else {}
            if args.prompt:
                spec["prompt"] = args.prompt
            if args.persona_id:
                spec["personaId"] = args.persona_id
            spec.setdefault("buildMode", args.build_mode)
            return client.build_architect_app(spec, idempotency_key=idem_key)
        if args.action == "insights":
            return client.get_architect_admin_insights(demo=args.demo)

    if cmd == "studio":
        if args.action == "workspace":
            return client.get_studio_workspace()
        if args.action == "connectors":
            if args.conn_action == "list":
                conns = client.list_studio_connectors()
                return {"connectors": conns, "count": len(conns)}
            if args.conn_action == "connect":
                return client.connect_studio_connector(
                    args.provider_id,
                    scopes=args.scopes or None,
                    redirect_uri=args.redirect_uri,
                    broker_tier=args.broker_tier,
                )
            if args.conn_action == "complete":
                return client.complete_studio_connector(args.connection_id, state=args.state)
            if args.conn_action == "disconnect":
                return client.disconnect_studio_connector(args.connection_id)
        if args.action == "flows":
            if args.flow_action == "generate":
                payload: dict[str, Any] = {"prompt": args.prompt}
                if args.name:
                    payload["name"] = args.name
                if args.flow_id:
                    payload["flowId"] = args.flow_id
                if args.merge_mode:
                    payload["mergeMode"] = args.merge_mode
                return client.generate_studio_flow(payload)
            if args.flow_action == "save":
                return client.save_studio_flow(_load_json_or_yaml(args.flow_file))
            if args.flow_action == "validate":
                return client.validate_studio_flow(_load_json_or_yaml(args.flow_file))
            if args.flow_action == "publish":
                return client.publish_studio_flow(
                    args.flow_id,
                    simulation_run_id=args.simulation_run_id,
                    release_notes=args.release_notes,
                )
            if args.flow_action == "version":
                return client.get_studio_flow_version(args.flow_id, args.version)
        if args.action == "guardrails":
            if args.gr_action == "set":
                pol = _load_json_or_yaml(args.policy_file) if args.policy_file else {}
                return client.update_studio_guardrail_policy(
                    name=str(pol.get("name") or args.name),
                    apply_on=str(pol.get("applyOn") or args.apply_on),
                    enabled_guardrails=pol.get("enabledGuardrails")
                    if isinstance(pol.get("enabledGuardrails"), dict)
                    else pol,
                )
            if args.gr_action == "test":
                pol_opt = _load_json_or_yaml(args.policy_file) if args.policy_file else None
                return client.test_studio_guardrails(args.text, policy=pol_opt)
        if args.action == "simulations":
            if args.sim_action == "run":
                return client.run_studio_simulation(
                    {"targetId": args.target_id, "targetName": args.target_name, "scenarioCount": args.scenarios}
                )
            if args.sim_action == "harden":
                return client.harden_studio_simulation(args.simulation_run_id)

    if cmd == "reimaginer":
        if args.action == "workspace":
            return client.get_reimaginer_workspace()
        if args.action == "engagements":
            if args.eng_action == "create":
                return client.create_reimaginer_engagement(
                    {
                        "processName": args.process_name,
                        "department": args.department,
                        "businessOwner": args.business_owner,
                        "entryRamp": args.entry_ramp,
                        "systemsToConnect": list(args.systems or []),
                        "baselineCycleHours": args.baseline_hours,
                        "targetCycleHours": args.target_hours,
                    },
                    idempotency_key=idem_key,
                )
            if args.eng_action == "sign-off":
                return client.sign_off_reimaginer_stage(
                    args.engagement_id,
                    stage_id=args.stage,
                    signer_name=args.signer,
                    notes=args.notes,
                )
        if args.action == "workbench":
            return client.get_reimaginer_workbench(args.engagement_id)
        if args.action == "dual-sod-sign-off":
            return client.record_reimaginer_dual_sod_sign_off(
                args.engagement_id,
                stage_id=args.stage,
                business_owner_principal=args.business_owner,
                security_approver_principal=args.security_approver,
                callback_channel=args.callback_channel,
                callback_message_ref=args.callback_ref,
                notes=args.notes,
                idempotency_key=idem_key,
            )
        if args.action == "shadow-calibration":
            spec = _load_json_or_yaml(args.spec_file) if args.spec_file else {}
            unexpected = sorted(set(spec.keys()) - _ALLOWED_SHADOW_SPEC_KEYS)
            if unexpected:
                raise ValueError(
                    f"SHADOW_CALIBRATION_UNEXPECTED_FIELDS: unrecognized fields in --spec-file: "
                    f"{', '.join(unexpected)}."
                )
            if args.shadow_days is not None:
                spec["shadow_days_observed"] = int(args.shadow_days)
            if args.replayed_cases is not None:
                spec["replayed_cases"] = int(args.replayed_cases)
            if args.agreement_rate is not None:
                spec["human_agreement_rate"] = args.agreement_rate
            if args.min_agreement_rate is not None:
                spec["min_human_agreement_rate"] = args.min_agreement_rate
            if args.p95_latency_regression_pct is not None:
                spec["p95_latency_regression_pct"] = args.p95_latency_regression_pct
            if args.ungrounded_schema_refs is not None:
                spec["ungrounded_schema_refs"] = int(args.ungrounded_schema_refs)
            if args.accepted_outcomes is not None:
                spec["accepted_outcomes"] = int(args.accepted_outcomes)
            if args.total_cost_usd is not None:
                spec["total_cost_usd"] = args.total_cost_usd
            if args.clusters_file:
                cp = Path(args.clusters_file).expanduser()
                if not cp.is_file():
                    raise FileNotFoundError(f"Clusters file not found: {cp}")
                loaded_clusters = yaml.safe_load(cp.read_text(encoding="utf-8"))
                if isinstance(loaded_clusters, dict) and "disagreement_clusters" in loaded_clusters:
                    loaded_clusters = loaded_clusters["disagreement_clusters"]
                if not isinstance(loaded_clusters, list):
                    raise ValueError(
                        "INVALID_CLUSTERS_FILE: --clusters-file must contain a JSON/YAML list of cluster objects."
                    )
                spec["disagreement_clusters"] = loaded_clusters
            if "disagreement_clusters" in spec and spec["disagreement_clusters"] is None:
                raise ValueError(
                    "INVALID_DISAGREEMENT_CLUSTERS: disagreement_clusters cannot be null; omit it or pass a list."
                )
            required_keys = (
                "shadow_days_observed",
                "replayed_cases",
                "human_agreement_rate",
                "accepted_outcomes",
                "total_cost_usd",
            )
            missing = [k for k in required_keys if k not in spec or spec[k] is None]
            if missing:
                raise ValueError(
                    f"SHADOW_CALIBRATION_FIELDS_REQUIRED: missing required calibration fields: {', '.join(missing)}."
                )
            return client.update_reimaginer_shadow_calibration(
                args.engagement_id,
                shadow_days_observed=spec["shadow_days_observed"],
                replayed_cases=spec["replayed_cases"],
                human_agreement_rate=spec["human_agreement_rate"],
                accepted_outcomes=spec["accepted_outcomes"],
                total_cost_usd=spec["total_cost_usd"],
                min_human_agreement_rate=spec.get("min_human_agreement_rate", "0.92"),
                p95_latency_regression_pct=spec.get("p95_latency_regression_pct", "0.0"),
                ungrounded_schema_refs=spec.get("ungrounded_schema_refs", 0),
                disagreement_clusters=spec.get("disagreement_clusters"),
                idempotency_key=idem_key,
            )
        if args.action == "skill-patches" and args.sp_action == "approve":
            if not args.confirm:
                raise ValueError(
                    "SKILL_PATCH_CONFIRMATION_REQUIRED: pass --confirm to approve a Shadow-Mode SKILL.md patch."
                )
            return client.approve_reimaginer_skill_patch(
                args.engagement_id,
                args.cluster_id,
                idempotency_key=idem_key,
            )

    if cmd == "vector-maps":
        if args.action == "jobs":
            if args.job_action == "create":
                spec = _load_json_or_yaml(args.spec_file) if args.spec_file else {}
                if args.scopes:
                    spec["scopes"] = list(args.scopes)
                spec.setdefault("method", args.method)
                spec.setdefault("max_points", args.max_points)
                if args.vault_ids:
                    spec["vault_ids"] = list(args.vault_ids)
                return client.create_vector_map_job(spec)
            if args.job_action == "get":
                return client.get_vector_map_job(args.job_id, source_backend=args.source_backend)
        if args.action == "points":
            return client.get_vector_map_points(args.map_id, response_format=args.response_format)
        if args.action == "query":
            return client.query_vector_map_point(args.map_id, query=args.query, top_k=args.top_k)

    if cmd == "templates":
        if args.action == "get":
            return client.get_template(args.template_id, version=args.version)
        if args.action == "publish":
            return client.publish_template(
                _load_json_or_yaml(args.spec),
                visibility=args.visibility,
                run_eval_gate=not args.skip_eval_gate,
            )
        if args.action == "instantiate":
            spec = _load_json_or_yaml(args.spec_file) if args.spec_file else {}
            if args.version:
                spec["version"] = args.version
            spec.setdefault("deliveryMode", args.delivery_mode)
            if args.slug:
                spec["hostedAppSlug"] = args.slug
            if args.roe_attestation_id:
                spec["roeAttestationId"] = args.roe_attestation_id
            return client.instantiate_template(args.template_id, spec, idempotency_key=idem_key)
        if args.action == "revoke":
            return client.revoke_template_version(args.template_id, version=args.version, reason=args.reason)
        if args.action == "installations":
            if args.inst_action == "list":
                return client.list_template_installations()
            if args.inst_action == "get":
                return client.get_template_installation(args.installation_id)
            if args.inst_action == "upgrade":
                params = _load_json_or_yaml(args.params_file) if args.params_file else None
                return client.upgrade_template_installation(
                    args.installation_id,
                    target_version=args.target_version,
                    parameter_overrides=params,
                    roe_attestation_id=args.roe_attestation_id,
                    run_eval_gate=not args.skip_eval_gate,
                )
            if args.inst_action == "rollback":
                return client.rollback_template_installation(args.installation_id, reason=args.reason)
            if args.inst_action == "secops-feedback":
                return client.submit_secops_shadow_feedback(
                    args.installation_id, _load_json_or_yaml(args.feedback_file)
                )
        if args.action == "roe":
            if args.roe_action == "get":
                return client.get_installation_roe(args.installation_id)
            if args.roe_action == "request":
                body = _load_json_or_yaml(args.roe_file)
                if args.installation_id:
                    return client.request_installation_roe(args.installation_id, body)
                if args.template_id:
                    return client.request_template_roe(args.template_id, body)
                raise ValueError("Supply either --installation-id or --template-id for `templates roe request`.")
            if args.roe_action == "attest":
                body = _load_json_or_yaml(args.roe_file)
                if args.installation_id:
                    return client.attest_installation_roe(args.installation_id, body)
                if args.template_id:
                    return client.attest_template_roe(args.template_id, body)
                raise ValueError("Supply either --installation-id or --template-id for `templates roe attest`.")
            if args.roe_action == "revoke":
                if args.installation_id:
                    return client.revoke_installation_roe(args.installation_id, reason=args.reason)
                if args.attestation_id:
                    return client.revoke_roe_attestation(args.attestation_id, reason=args.reason)
                raise ValueError("Supply either --installation-id or --attestation-id for `templates roe revoke`.")
            if args.roe_action == "request-get":
                return client.get_roe_request(args.request_id)
            if args.roe_action == "attestation-get":
                return client.get_roe_attestation(args.attestation_id)
            if args.roe_action == "audit-receipts":
                return client.list_roe_audit_receipts(args.attestation_id, run_id=args.run_id, limit=args.limit)

    if cmd == "apps":
        if args.action == "create":
            spec = _load_json_or_yaml(args.app_file) if args.app_file else {}
            spec["slug"] = args.slug
            spec["name"] = args.name
            if args.description:
                spec["description"] = args.description
            if args.flow_id:
                spec["flowId"] = args.flow_id
            return client.create_hosted_app(spec, idempotency_key=idem_key)
        if args.action == "run":
            return client.run_hosted_app(
                args.slug,
                prompt=args.prompt,
                thread_id=args.thread_id,
                requested_tool=args.requested_tool,
                require_approval=args.require_approval,
            )
        if args.action == "guest-hitl":
            if args.gh_action == "mint":
                return client.mint_guest_hitl_link(
                    args.slug,
                    approval_id=args.approval_id,
                    ttl_seconds=args.ttl_seconds,
                    reviewer_email=args.reviewer_email,
                )
            if args.gh_action == "decide":
                return client.decide_guest_hitl(args.token, decision=args.decision, note=args.note)
        if args.action == "channels":
            if args.ch_action == "list":
                return client.list_app_channels(args.slug)
            if args.ch_action == "set":
                cfg = _load_json_or_yaml(args.config_file) if args.config_file else {}
                return client.upsert_app_channel(
                    args.slug, channel_type=args.channel_type, enabled=not args.disabled, config=cfg
                )
            if args.ch_action == "cron-toggle":
                paused = False if args.resume_cron else bool(args.paused)
                return client.toggle_app_cron_channel(args.slug, paused=paused)
            if args.ch_action == "delete":
                return client.delete_app_channel(args.slug, args.channel_type)
        if args.action == "embed":
            if args.embed_action == "get":
                return client.get_app_embed_metadata(args.slug, embed_token=args.embed_token, origin=args.origin)
            if args.embed_action == "run":
                return client.run_app_embed(
                    args.slug, prompt=args.prompt, embed_token=args.embed_token, origin=args.origin
                )
            if args.embed_action == "status":
                return client.get_app_embed_run(
                    args.slug, args.run_id, embed_token=args.embed_token, origin=args.origin
                )
        if args.action == "mcp":
            rpc_params = _load_json_or_yaml(args.rpc_params) if args.rpc_params else {}
            return client.call_app_mcp(
                args.slug, {"jsonrpc": "2.0", "id": 1, "method": args.rpc_method, "params": rpc_params}
            )
        if args.action == "versions":
            return client.list_flow_versions(args.flow_id, artifact_kind=args.artifact_kind)
        if args.action == "rollback":
            return client.rollback_flow_version(args.flow_id, args.target_version, artifact_kind=args.artifact_kind)

    if cmd == "agent":
        if args.action == "traces":
            if args.traces_action == "list":
                return client.list_agent_traces(artifact_id=args.artifact_id, artifact_kind=args.artifact_kind)
            if args.traces_action == "correct":
                return client.propose_trace_correction(
                    args.trace_id,
                    {
                        "operatorCritique": args.critique,
                        "expectedBehavior": args.expected,
                        "expectBlocked": bool(args.expect_blocked),
                    },
                )
        if args.action == "corrections" and args.corr_action == "promote":
            override_payload = _load_json_or_yaml(args.override_file) if args.override_file else None
            return client.promote_trace_correction(args.correction_id, override_payload)

    return None
