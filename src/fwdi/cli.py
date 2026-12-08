"""Unified `fwdi` / `forward` CLI for Inference, Sandboxes, Environments, Evals, Traces, Training, Compute & Yield."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import sys
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from fwdi.client import ForwardClient

__version__ = "0.2.0"

DEFAULT_BASE_URL = "https://api.fwdi.ai"
DEFAULT_GRID_BASE_URL = "https://bff.fwdi.ai"
CONFIG_PATH = Path.home() / ".forward" / "config.json"

_REWARD_FILTER_RE = re.compile(r"^\s*reward\s*<=?\s*([0-9]+(?:\.[0-9]+)?)\s*$", re.IGNORECASE)


def _load_config(config_path: Path | None = None) -> dict[str, str]:
    path = config_path or CONFIG_PATH
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in raw.items()} if isinstance(raw, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_config(data: dict[str, str], config_path: Path | None = None) -> Path:
    path = config_path or CONFIG_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return path


def _resolve_client(
    args: argparse.Namespace,
    *,
    client_override: ForwardClient | None = None,
    config_path: Path | None = None,
) -> ForwardClient:
    if client_override is not None:
        return client_override
    cfg = _load_config(config_path=config_path)
    base_url = (
        getattr(args, "base_url", None)
        or os.getenv("FORWARD_BASE_URL")
        or os.getenv("FORWARD_API_BASE")
        or cfg.get("base_url")
        or DEFAULT_BASE_URL
    )
    grid_base_url = (
        getattr(args, "grid_url", None)
        or os.getenv("FORWARD_GRID_URL")
        or cfg.get("grid_base_url")
        or DEFAULT_GRID_BASE_URL
    )
    api_key = (
        getattr(args, "api_key", None)
        or os.getenv("FORWARD_API_KEY")
        or os.getenv("FORLEX_API_KEY")
        or cfg.get("api_key")
        or ""
    )
    grid_token = getattr(args, "grid_token", None) or os.getenv("FORWARD_GRID_TOKEN") or cfg.get("grid_token") or None
    org_id = getattr(args, "org_id", None) or os.getenv("FORWARD_ORG_ID") or cfg.get("org_id") or None
    return ForwardClient(
        base_url=base_url,
        grid_base_url=grid_base_url,
        api_key=api_key,
        grid_token=grid_token,
        org_id=org_id,
    )


def _hash_directory(bundle_dir: Path) -> str:
    hasher = hashlib.sha256()
    for path in sorted(bundle_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(bundle_dir).as_posix()
        if rel.startswith(".git/") or "__pycache__" in rel:
            continue
        hasher.update(rel.encode("utf-8"))
        hasher.update(b"\0")
        hasher.update(path.read_bytes())
        hasher.update(b"\0")
    return f"sha256:{hasher.hexdigest()}"


_VALID_TRAINING_KINDS: frozenset[str] = frozenset({"sft", "cpt", "rl", "rft", "agentic_rl"})


def _normalize_training_submit_payload(
    parsed_cfg: dict[str, Any],
    *,
    volume: str | None = None,
) -> dict[str, Any]:
    """Normalize flat or structured TOML configs into the Grid `UnifiedTrainingSubmitRequest` envelope."""
    raw_kind = parsed_cfg.get("kind") or parsed_cfg.get("mode")
    if not isinstance(raw_kind, str) or not raw_kind.strip():
        raise ValueError(
            "Training config must specify 'kind' (or 'mode'), e.g. 'rl', 'sft', 'rft', 'cpt', 'agentic_rl'"
        )
    kind = raw_kind.strip().lower().replace("-", "_")
    if kind not in _VALID_TRAINING_KINDS:
        allowed = ", ".join(sorted(_VALID_TRAINING_KINDS))
        raise ValueError(f"Unsupported training kind {raw_kind!r}; expected one of: {allowed}")

    raw_spec = parsed_cfg.get("spec")
    spec: dict[str, Any] = dict(raw_spec) if isinstance(raw_spec, dict) else {}
    for key, value in parsed_cfg.items():
        if key in {"kind", "mode", "spec"}:
            continue
        spec.setdefault(key, value)
    if volume or any(spec.get(k) for k in ("volume", "volume_id", "volumeId")):
        raise ValueError(
            "Persistent volume attachment (--volume / volume) is not supported by the hosted training "
            "execution backend yet; remove --volume and specify outputUri in your training TOML instead."
        )
    return {"kind": kind, "spec": spec}


_GOLD_SIGNAL_KEYS: tuple[str, ...] = (
    "required_citations",
    "requiredCitations",
    "forbidden_citations",
    "forbiddenCitations",
    "expected_state",
    "expectedState",
    "expected_fields",
    "expectedFields",
    "rubric_keywords",
    "rubricKeywords",
)


def _normalize_promoted_example(item: dict[str, Any], idx: int) -> dict[str, Any] | None:
    prompt = str(
        item.get("prompt") or item.get("instruction") or item.get("redactedPrompt") or item.get("input") or ""
    ).strip()
    if not prompt:
        return None
    example: dict[str, Any] = {
        "taskId": str(item.get("taskId") or item.get("task_id") or item.get("id") or f"task-{idx + 1:04d}"),
        "prompt": prompt,
        "familyId": str(item.get("familyId") or item.get("family_id") or item.get("slice_tag") or "pushed_bundle"),
        "partition": str(item.get("partition") or "test"),
    }
    # Only accept explicit gold/reference fields; never promote observed/failed model completions as ground truth.
    raw_completion = item.get("expectedCompletion") or item.get("expected_completion") or item.get("reference")
    if raw_completion is not None and str(raw_completion).strip():
        example["expectedCompletion"] = str(raw_completion)
    raw_signals = item.get("expectedSignals") or item.get("expected_signals") or item.get("expected")
    if isinstance(raw_signals, dict) and raw_signals:
        example["expectedSignals"] = dict(raw_signals)
    for direct_key in _GOLD_SIGNAL_KEYS:
        if item.get(direct_key) is not None:
            example[direct_key] = item[direct_key]
    return example


def _has_gold_grading_signal(example: dict[str, Any]) -> bool:
    if str(example.get("expectedCompletion") or "").strip():
        return True
    if isinstance(example.get("expectedSignals"), dict) and example["expectedSignals"]:
        return True
    return any(example.get(key) is not None for key in _GOLD_SIGNAL_KEYS)


def _load_bundle_promoted_examples(bundle_path: Path, meta: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract executable task examples from `forward-env.json`, `tasks.jsonl`, or `tasks.json`."""
    raw_items: list[Any] = []
    meta_examples = meta.get("promotedExamples")
    if isinstance(meta_examples, list) and meta_examples:
        raw_items = meta_examples
    elif (bundle_path / "tasks.jsonl").is_file():
        for line in (bundle_path / "tasks.jsonl").read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped:
                raw_items.append(json.loads(stripped))
    elif (bundle_path / "tasks.json").is_file():
        loaded = json.loads((bundle_path / "tasks.json").read_text(encoding="utf-8"))
        if isinstance(loaded, list):
            raw_items = loaded
    examples: list[dict[str, Any]] = []
    unlabeled_ids: list[str] = []
    for idx, item in enumerate(raw_items):
        if not isinstance(item, dict):
            continue
        normalized = _normalize_promoted_example(item, idx)
        if normalized is not None:
            if not _has_gold_grading_signal(normalized):
                unlabeled_ids.append(str(normalized["taskId"]))
            examples.append(normalized)
    if unlabeled_ids:
        preview = ", ".join(unlabeled_ids[:5])
        raise ValueError(
            f"Tasks missing gold grading signals ('expectedCompletion' or 'expectedSignals'): {preview}. "
            "Observed trace completions are diagnostic-only; annotate verified references before pushing."
        )
    return examples


def _parse_reward_filter(raw_filter: str | None) -> float | None:
    if not raw_filter:
        return None
    m = _REWARD_FILTER_RE.match(raw_filter)
    if not m:
        raise ValueError(f"Unsupported trace filter {raw_filter!r}; expected e.g. 'reward<0.5'")
    return float(m.group(1))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fwdi",
        description="Forward Intelligence unified CLI (Model Factory, Agents, Inference, Compute, Elastic Yield).",
    )
    parser.add_argument("--version", action="version", version=f"fwdi {__version__}")
    parser.add_argument(
        "--base-url",
        dest="base_url",
        default=None,
        help="Override Inference API base URL (default: https://api.fwdi.ai)",
    )
    parser.add_argument(
        "--grid-url",
        dest="grid_url",
        default=None,
        help="Override Control Plane base URL (default: https://bff.fwdi.ai)",
    )
    parser.add_argument(
        "--api-key",
        dest="api_key",
        default=None,
        help="Override Forward API key (fwk_* or axk_*; env: FORWARD_API_KEY or FORLEX_API_KEY)",
    )
    parser.add_argument(
        "--grid-token",
        dest="grid_token",
        default=None,
        help="Optional Console session token for organization admin mutations",
    )
    parser.add_argument(
        "--org-id",
        dest="org_id",
        default=None,
        help="Optional organization ID (env: FORWARD_ORG_ID)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # login
    p_login = sub.add_parser("login", help="Save Forward API key and base URLs to ~/.forward/config.json")
    p_login.add_argument(
        "--key",
        default=None,
        help="Forward API key (fwk_* or axk_*; defaults to FORWARD_API_KEY / FORLEX_API_KEY)",
    )
    p_login.add_argument("--url", default=DEFAULT_BASE_URL, help="Forward Inference API base URL")
    p_login.add_argument("--grid-url", dest="login_grid_url", default=DEFAULT_GRID_BASE_URL, help="Control Plane URL")
    p_login.add_argument(
        "--grid-token",
        dest="login_grid_token",
        default=None,
        help="Optional Console session token for organization admin mutations",
    )
    p_login.add_argument("--org-id", dest="login_org_id", default=None, help="Optional organization ID")

    # models
    p_models = sub.add_parser("models", help="Inspect Forward Hosted and Gateway models")
    models_sub = p_models.add_subparsers(dest="action", required=True)
    p_models_ls = models_sub.add_parser("list", help="List available models")
    p_models_ls.add_argument("--hosting", choices=["forward_hosted", "forward_gateway"], default=None)

    # inference
    p_inf = sub.add_parser("inference", help="Test Forward Inference endpoints")
    inf_sub = p_inf.add_subparsers(dest="action", required=True)
    p_inf_test = inf_sub.add_parser("test", help="Send a chat completion probe")
    p_inf_test.add_argument("--model", required=True)
    p_inf_test.add_argument("--prompt", required=True)

    # sandbox
    p_sbx = sub.add_parser("sandbox", help="Manage Forward Sandboxes (1,024 microVMs, live forking, OpenShell)")
    sbx_sub = p_sbx.add_subparsers(dest="action", required=True)
    sbx_sub.add_parser("list", help="List sandboxes")
    p_sbx_create = sbx_sub.add_parser("create", help="Create a sandbox")
    p_sbx_create.add_argument("--name", required=True)
    p_sbx_create.add_argument("--image", default="forward/sandbox-python:3.13")
    p_sbx_create.add_argument("--vcpus", "--cpu", dest="vcpus", type=int, default=2)
    p_sbx_create.add_argument("--memory-gib", "--mem", dest="memory_gib", type=float, default=4.0)
    p_sbx_create.add_argument("--disk-gib", "--disk", dest="disk_gib", type=int, default=20)
    p_sbx_create.add_argument("--gpu-type", default=None)
    p_sbx_create.add_argument("--gpu-count", type=int, default=0)
    p_sbx_exec = sbx_sub.add_parser("exec", help="Execute a command inside a sandbox")
    p_sbx_exec.add_argument("sandbox_id")
    p_sbx_exec.add_argument("cmd")
    p_sbx_exec.add_argument("--workdir", default="/workspace")
    p_sbx_ssh = sbx_sub.add_parser("ssh", help="Retrieve SSH connection details or run a remote command on a sandbox")
    p_sbx_ssh.add_argument("sandbox_id")
    p_sbx_ssh.add_argument("--cmd", default=None, help="Optional command to execute over the sandbox control channel")
    for op in ("pause", "resume", "checkpoint", "snapshot", "terminate"):
        p_op = sbx_sub.add_parser(op, help=f"{op.capitalize()} a sandbox")
        p_op.add_argument("sandbox_id")
    p_sbx_fork = sbx_sub.add_parser("fork", help="Live-fork a sandbox (copy-on-write memory)")
    p_sbx_fork.add_argument("sandbox_id")
    p_sbx_fork.add_argument("--count", type=int, default=1)
    p_sbx_fork.add_argument("--with-memory", action="store_true", default=True)
    p_sbx_fork.add_argument("--no-memory", action="store_true")
    p_sbx_fork.add_argument("--name", default=None)
    p_sbx_upg = sbx_sub.add_parser("upgrade-openshell", help="Upgrade sandbox to Dedicated OpenShell")
    p_sbx_upg.add_argument("sandbox_id")
    p_sbx_upg.add_argument(
        "--tier",
        choices=["dedicated_openshell_c4", "dedicated_openshell_c4a", "dedicated_openshell_n4a"],
        default="dedicated_openshell_c4a",
    )
    p_sbx_net = sbx_sub.add_parser("network-create", help="Create a Private Sandbox Network (.sandbox.internal)")
    p_sbx_net.add_argument("--name", required=True)
    p_sbx_tun = sbx_sub.add_parser("tunnel-create", help="Expose a sandbox port over Forward Tunnel")
    p_sbx_tun.add_argument("sandbox_id")
    p_sbx_tun.add_argument("--port", type=int, required=True)

    # tunnel (top-level convenience alias documented in /docs/forward-cli)
    p_tun = sub.add_parser("tunnel", help="Manage authenticated Forward Tunnels")
    tun_sub = p_tun.add_subparsers(dest="action", required=True)
    p_tun_start = tun_sub.add_parser("start", help="Expose a sandbox port over Forward Tunnel")
    p_tun_start.add_argument("--sandbox", required=True, dest="sandbox_id")
    p_tun_start.add_argument("--port", type=int, required=True)
    p_tun_start.add_argument("--no-auth", action="store_true")

    # env
    p_env = sub.add_parser("env", help="Forward Environments & Verifiers Hub")
    env_sub = p_env.add_subparsers(dest="action", required=True)
    env_sub.add_parser("list", help="List public and org-private environments")
    p_env_install = env_sub.add_parser("install", help="Install a pinned environment lockfile from the Hub")
    p_env_install.add_argument(
        "spec", help="Environment slug or slug@version (e.g. forward/legal-citation-verifier@1.4.0)"
    )
    p_env_install.add_argument(
        "--dest",
        default=".forward/environments",
        help="Directory where the verified environment manifest JSON is written",
    )
    p_env_reg = env_sub.add_parser("register", help="Register an org-private environment")
    p_env_reg.add_argument("--slug", required=True)
    p_env_reg.add_argument("--name", required=True)
    p_env_reg.add_argument("--version", default="0.1.0")
    p_env_reg.add_argument("--digest", required=True)
    p_env_reg.add_argument("--description", default="Custom verifier environment")
    p_env_push = env_sub.add_parser("push", help="Bundle a local directory and register it in Environments Hub")
    p_env_push.add_argument("path", help="Path to local environment directory containing forward-env.json or source")
    p_env_push.add_argument("--slug", default=None)
    p_env_push.add_argument("--name", default=None)
    p_env_push.add_argument("--version", default=None)
    p_env_push.add_argument("--visibility", choices=["private", "org_private", "public"], default="private")
    p_env_push.add_argument("--description", default=None)

    # eval
    p_eval = sub.add_parser("eval", help="Hosted Evaluations & Non-Generative Scorer")
    eval_sub = p_eval.add_subparsers(dest="action", required=True)
    eval_sub.add_parser("list", help="List hosted evaluation runs")
    p_eval_lb = eval_sub.add_parser("leaderboard", help="Show Forward-EnterpriseBench leaderboard")
    p_eval_lb.add_argument("--env", default=None, help="Filter leaderboard by environment slug")
    p_eval_run = eval_sub.add_parser("run", help="Run a hosted evaluation ($0 sandbox on Forward Inference)")
    p_eval_run.add_argument("env_pos", nargs="?", default=None, help="Optional positional environment slug")
    p_eval_run.add_argument("--env", dest="env_opt", default=None, help="Environment slug")
    p_eval_run.add_argument("--model", required=True)
    p_eval_run.add_argument("--seeds", type=int, default=3)
    p_eval_run.add_argument("--concurrency", type=int, default=None)
    p_eval_run.add_argument("--baseline", default=None)
    p_eval_run.add_argument("--hosted", action="store_true", default=True)
    p_eval_run.add_argument("--follow", action="store_true", default=False)
    p_eval_run.add_argument("--provider", choices=["forward_hosted", "external"], default="forward_hosted")
    p_eval_run.add_argument(
        "--external-api-base-url",
        "--api-base-url",
        dest="external_api_base_url",
        default=os.getenv("FORWARD_EXTERNAL_EVAL_API_BASE_URL"),
        help="OpenAI-compatible base URL required when --provider=external",
    )
    p_eval_score = eval_sub.add_parser("score", help="Call non-generative POST /v1/evaluations")
    p_eval_score.add_argument("--prompt", required=True)
    p_eval_score.add_argument("--candidate", required=True)
    p_eval_score.add_argument("--rubric", default="")
    p_eval_score.add_argument(
        "--mode",
        choices=["rubric", "opendetector_ai_text", "opendetector_injection"],
        default="rubric",
    )

    # traces
    p_trc = sub.add_parser("traces", help="Forward Traces observability & Eval/RL promotion")
    trc_sub = p_trc.add_subparsers(dest="action", required=True)
    p_trc_ls = trc_sub.add_parser("list", help="List traces")
    p_trc_ls.add_argument("--source", default=None)
    p_trc_ls.add_argument("--max-reward", type=float, default=None)
    p_trc_prom = trc_sub.add_parser("promote", help="Promote trace to an eval taskset or RL dataset")
    p_trc_prom.add_argument("trace_id")
    p_trc_prom.add_argument("--target-kind", choices=["eval_taskset", "rl_dataset"], required=True)
    p_trc_prom.add_argument("--target-name", required=True)
    p_trc_exp = trc_sub.add_parser("export-env", help="Export filtered traces as a local fwdi-verifiers Taskset bundle")
    p_trc_exp.add_argument("--source", default=None)
    p_trc_exp.add_argument("--filter", dest="reward_filter", default=None, help="Filter expression e.g. 'reward<0.5'")
    p_trc_exp.add_argument("--max-reward", type=float, default=None)
    p_trc_exp.add_argument("--out", required=True, help="Output directory for exported Taskset files")

    # volumes
    p_vol = sub.add_parser("volumes", help="Manage Persistent Training Volumes")
    vol_sub = p_vol.add_subparsers(dest="action", required=True)
    vol_sub.add_parser("list", help="List persistent volumes")
    p_vol_create = vol_sub.add_parser("create", help="Create a persistent volume")
    p_vol_create.add_argument("--name", required=True)
    p_vol_create.add_argument("--size-gib", type=int, default=200)
    p_vol_create.add_argument("--tier", choices=["zonal_rapid", "regional_hns_lake"], default="zonal_rapid")
    p_vol_del = vol_sub.add_parser("delete", help="Delete a persistent volume")
    p_vol_del.add_argument("volume_id")

    # train
    p_trn = sub.add_parser("train", help="Manage Hosted Training lifecycle")
    trn_sub = p_trn.add_subparsers(dest="action", required=True)
    p_trn_submit = trn_sub.add_parser("submit", help="Submit a Hosted Training TOML config")
    p_trn_submit.add_argument("config", help="Path to TOML training configuration file")
    p_trn_submit.add_argument("--volume", default=None, help=argparse.SUPPRESS)
    p_trn_status = trn_sub.add_parser("status", help="Inspect training job status")
    p_trn_status.add_argument("job_id")
    p_trn_pause = trn_sub.add_parser("pause", help="Pause a training job cleanly ($0 GPU billing)")
    p_trn_pause.add_argument("job_id")
    p_trn_pause.add_argument("--reason", default=None)
    p_trn_resume = trn_sub.add_parser("resume", help="Resume a paused training job")
    p_trn_resume.add_argument("job_id")
    p_trn_deploy = trn_sub.add_parser("deploy", help="1-click deploy checkpoint (Multi-LoRA or Dedicated)")
    p_trn_deploy.add_argument("job_id")
    p_trn_deploy.add_argument("--step", type=int, required=True)
    p_trn_deploy.add_argument("--mode", choices=["multi_lora", "dedicated"], default="multi_lora")
    p_trn_deploy.add_argument("--adapter-name", default=None)

    # compute
    p_cmp = sub.add_parser("compute", help="Self-serve Multi-XPU On-Demand Compute")
    cmp_sub = p_cmp.add_subparsers(dest="action", required=True)
    cmp_sub.add_parser("skus", help="List available On-Demand GPU/TPU SKUs")
    cmp_sub.add_parser("list", help="List active On-Demand allocations")
    p_cmp_launch = cmp_sub.add_parser("launch", help="Launch On-Demand GPUs or TPU slices")
    p_cmp_launch.add_argument("--name", required=True)
    p_cmp_launch.add_argument("--sku", required=True)
    p_cmp_launch.add_argument("--gpus", type=int, required=True)
    p_cmp_launch.add_argument("--region", default="us-central1")
    p_cmp_launch.add_argument("--ssh-public-key", default=None)
    p_cmp_exec = cmp_sub.add_parser("exec", help="Execute an authenticated command on a ready On-Demand allocation")
    p_cmp_exec.add_argument("allocation_id")
    p_cmp_exec.add_argument("--node-index", type=int, default=0)
    p_cmp_exec.add_argument("--timeout", type=int, default=120)
    p_cmp_exec.add_argument("cmd", nargs="+", help="Command to execute (separate flags with --)")
    p_cmp_term = cmp_sub.add_parser("terminate", help="Terminate an On-Demand allocation and release its GPUs/TPUs")
    p_cmp_term.add_argument("allocation_id")

    # yield
    p_yld = sub.add_parser("yield", help="Forward Elastic Yield (Mode 1 P0a lending & Mode 2 Partner Supply)")
    yld_sub = p_yld.add_subparsers(dest="action", required=True)
    p_yld_st = yld_sub.add_parser("status", help="Get Elastic Yield policy for a cluster")
    p_yld_st.add_argument("cluster_id")
    p_yld_en = yld_sub.add_parser("enable", help="Enable Mode 1 P0a Elastic Yield lending")
    p_yld_en.add_argument("cluster_id")
    p_yld_en.add_argument("--lending-limit", type=int, required=True)
    p_yld_en.add_argument("--floor-rate", type=float, default=1.95)
    p_yld_dis = yld_sub.add_parser("disable", help="Disable Elastic Yield lending")
    p_yld_dis.add_argument("cluster_id")
    p_yld_rec = yld_sub.add_parser("reclaim", help="Trigger <5s P0 priority reclaim")
    p_yld_rec.add_argument("cluster_id")
    p_yld_part = yld_sub.add_parser("enroll-partner", help="Enroll Mode 2 partner cluster for 4-Gate certification")
    p_yld_part.add_argument("--provider", required=True)
    p_yld_part.add_argument("--region", required=True)
    p_yld_part.add_argument("--gpu-type", required=True)
    p_yld_part.add_argument("--gpus", type=int, required=True)
    p_yld_part.add_argument("--floor-price", type=float, required=True)

    return parser


def run_cli(
    argv: Sequence[str] | None = None,
    *,
    client_override: ForwardClient | None = None,
    config_path: Path | None = None,
) -> dict[str, Any]:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.command == "login":
        resolved_key = args.key or os.getenv("FORWARD_API_KEY") or os.getenv("FORLEX_API_KEY")
        if not resolved_key:
            raise ValueError(
                "API key required: pass --key fwk_... or export FORWARD_API_KEY / FORLEX_API_KEY "
                "(generate scoped keys at https://console.fwdi.ai/keys)."
            )
        cfg_data: dict[str, str] = {"api_key": resolved_key, "base_url": args.url, "grid_base_url": args.login_grid_url}
        if args.login_grid_token:
            cfg_data["grid_token"] = args.login_grid_token
        if args.login_org_id:
            cfg_data["org_id"] = args.login_org_id
        saved = _save_config(cfg_data, config_path=config_path)
        return {
            "status": "authenticated",
            "configPath": str(saved),
            "baseUrl": args.url,
            "gridBaseUrl": args.login_grid_url,
            "hasGridToken": bool(args.login_grid_token),
        }

    client = _resolve_client(args, client_override=client_override, config_path=config_path)
    should_close = client_override is None
    try:
        if args.command == "models" and args.action == "list":
            return client.list_models(hosting_provider=args.hosting)
        if args.command == "inference" and args.action == "test":
            return client.chat_completions(model=args.model, messages=[{"role": "user", "content": args.prompt}])
        if args.command == "sandbox":
            if args.action == "list":
                return client.list_sandboxes()
            if args.action == "create":
                payload: dict[str, Any] = {
                    "name": args.name,
                    "image": args.image,
                    "vcpus": args.vcpus,
                    "memoryGib": args.memory_gib,
                    "diskGib": args.disk_gib,
                    "gpuCount": args.gpu_count,
                }
                if args.gpu_type:
                    payload["gpuType"] = args.gpu_type
                return client.create_sandbox(payload)
            if args.action == "exec":
                return client.exec_sandbox(args.sandbox_id, args.cmd, workdir=args.workdir)
            if args.action == "ssh":
                if args.cmd:
                    return client.exec_sandbox(args.sandbox_id, args.cmd)
                sbx = client.get_sandbox(args.sandbox_id)
                return {
                    "sandboxId": args.sandbox_id,
                    "sshEndpoint": sbx.get("sshEndpoint") or sbx.get("ssh_endpoint"),
                    "sandbox": sbx,
                }
            if args.action == "pause":
                return client.pause_sandbox(args.sandbox_id)
            if args.action == "resume":
                return client.resume_sandbox(args.sandbox_id)
            if args.action == "checkpoint":
                return client.checkpoint_sandbox(args.sandbox_id)
            if args.action == "snapshot":
                return client.snapshot_sandbox(args.sandbox_id)
            if args.action == "terminate":
                return client.terminate_sandbox(args.sandbox_id)
            if args.action == "fork":
                return client.fork_sandbox(
                    args.sandbox_id,
                    count=args.count,
                    with_memory=not args.no_memory,
                    name=args.name,
                )
            if args.action == "upgrade-openshell":
                return client.upgrade_sandbox_openshell(args.sandbox_id, target_tier=args.tier)
            if args.action == "network-create":
                return client.create_sandbox_network(args.name)
            if args.action == "tunnel-create":
                return client.create_sandbox_tunnel(args.sandbox_id, args.port)
        if args.command == "tunnel" and args.action == "start":
            return client.create_sandbox_tunnel(args.sandbox_id, args.port, require_auth=not args.no_auth)
        if args.command == "env":
            if args.action == "list":
                return client.list_environments()
            if args.action == "install":
                raw_spec = str(args.spec).strip()
                if "@" in raw_spec:
                    slug, requested_version = raw_spec.rsplit("@", 1)
                else:
                    slug, requested_version = raw_spec, None
                slug = slug.strip()
                if not slug:
                    raise ValueError("Environment slug cannot be empty")
                env_record = client.get_environment(slug, version=requested_version)
                actual_version = str(env_record.get("version") or "")
                if requested_version and actual_version and actual_version != requested_version:
                    raise ValueError(
                        f"Environment '{slug}' registry version '{actual_version}' does not match "
                        f"requested version '{requested_version}'."
                    )
                dest_dir = Path(args.dest)
                dest_dir.mkdir(parents=True, exist_ok=True)
                safe_name = slug.replace("/", "__").replace("..", "_")
                manifest_path = dest_dir / f"{safe_name}.json"
                manifest = {
                    "slug": env_record.get("slug", slug),
                    "version": actual_version or requested_version or "",
                    "ociImageDigest": env_record.get("ociImageDigest"),
                    "wheelSha256": env_record.get("wheelSha256"),
                    "axiomDatasetPolicyHash": env_record.get("axiomDatasetPolicyHash"),
                    "compatibility": env_record.get("compatibility", []),
                    "installCommand": env_record.get("installCommand"),
                }
                manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
                return {
                    "status": "installed",
                    "slug": manifest["slug"],
                    "version": manifest["version"],
                    "manifestPath": str(manifest_path),
                    "environment": env_record,
                }
            if args.action == "register":
                return client.register_environment(
                    {
                        "slug": args.slug,
                        "name": args.name,
                        "version": args.version,
                        "ociImageDigest": args.digest,
                        "description": args.description,
                    }
                )
            if args.action == "push":
                bundle_path = Path(args.path)
                if not bundle_path.is_dir():
                    raise FileNotFoundError(f"Environment directory not found: {bundle_path}")
                meta: dict[str, Any] = {}
                manifest_file = bundle_path / "forward-env.json"
                if manifest_file.is_file():
                    meta = json.loads(manifest_file.read_text(encoding="utf-8"))
                slug = args.slug or meta.get("slug") or f"org/{bundle_path.name}"
                name = args.name or meta.get("name") or bundle_path.name
                version = args.version or meta.get("version") or "0.1.0"
                description = (
                    args.description or meta.get("description") or f"Environment bundle from {bundle_path.name}"
                )
                digest = meta.get("ociImageDigest") or _hash_directory(bundle_path)
                normalized_visibility = "org_private" if args.visibility == "private" else args.visibility
                promoted_examples = _load_bundle_promoted_examples(bundle_path, meta)
                if not promoted_examples:
                    raise ValueError(
                        f"Environment directory '{bundle_path}' has no executable tasks; include "
                        "'promotedExamples' in forward-env.json or provide tasks.jsonl / tasks.json"
                    )
                push_payload: dict[str, Any] = {
                    "slug": slug,
                    "name": name,
                    "version": version,
                    "visibility": normalized_visibility,
                    "verifierPack": str(meta.get("verifierPack") or "custom"),
                    "ociImageDigest": digest,
                    "description": description,
                    "taskCount": int(meta.get("taskCount") or len(promoted_examples)),
                    "promotedExamples": promoted_examples,
                }
                for opt_key in (
                    "compatibility",
                    "wheelSha256",
                    "axiomDatasetPolicyHash",
                    "decontaminationChecked",
                    "interceptionProxyRequired",
                ):
                    if opt_key in meta and meta[opt_key] is not None:
                        push_payload[opt_key] = meta[opt_key]
                return client.register_environment(push_payload)
        if args.command == "eval":
            if args.action == "list":
                return client.list_hosted_evals()
            if args.action == "leaderboard":
                return client.get_eval_leaderboard(environment_slug=args.env)
            if args.action == "run":
                env_slug = args.env_opt or args.env_pos
                if not env_slug:
                    raise ValueError("Environment slug is required (pass positional slug or --env <slug>)")
                eval_payload: dict[str, Any] = {
                    "environmentSlug": env_slug,
                    "modelId": args.model,
                    "seeds": args.seeds,
                    "targetProvider": args.provider,
                }
                if args.concurrency is not None:
                    eval_payload["concurrency"] = args.concurrency
                if args.baseline:
                    eval_payload["baselineRunId"] = args.baseline
                if args.provider == "external":
                    if not args.external_api_base_url:
                        raise ValueError(
                            "--external-api-base-url (or FORWARD_EXTERNAL_EVAL_API_BASE_URL) is required "
                            "when --provider=external"
                        )
                    eval_payload["externalApiBaseUrl"] = args.external_api_base_url
                elif args.external_api_base_url:
                    eval_payload["externalApiBaseUrl"] = args.external_api_base_url
                return client.run_hosted_eval(eval_payload)
            if args.action == "score":
                return client.score_non_generative(
                    {
                        "prompt": args.prompt,
                        "candidateOutput": args.candidate,
                        "rubric": args.rubric,
                        "scorerMode": args.mode,
                    }
                )
        if args.command == "traces":
            if args.action == "list":
                return client.list_traces(source=args.source, max_reward=args.max_reward)
            if args.action == "promote":
                return client.promote_trace(
                    args.trace_id,
                    {"targetKind": args.target_kind, "targetName": args.target_name},
                )
            if args.action == "export-env":
                parsed_max = args.max_reward
                if parsed_max is None and args.reward_filter:
                    parsed_max = _parse_reward_filter(args.reward_filter)
                traces_resp = client.list_traces(source=args.source, max_reward=parsed_max)
                items = traces_resp.get("traces", traces_resp.get("items", []))
                out_dir = Path(args.out)
                out_dir.mkdir(parents=True, exist_ok=True)
                tasks_path = out_dir / "tasks.jsonl"
                exported: list[dict[str, Any]] = []
                for idx, item in enumerate(items if isinstance(items, list) else []):
                    if not isinstance(item, dict):
                        continue
                    prompt_text = (
                        item.get("redactedPrompt")
                        or item.get("redacted_prompt")
                        or item.get("prompt")
                        or item.get("input")
                        or ""
                    )
                    observed_completion = (
                        item.get("redactedCompletion")
                        or item.get("redacted_completion")
                        or item.get("completion")
                        or ""
                    )
                    exported.append(
                        {
                            "task_id": str(item.get("id") or f"trace-{idx:04d}"),
                            "prompt": str(prompt_text),
                            "slice_tag": str(item.get("source") or "traces"),
                            "partition": str(item.get("partition") or "test"),
                            "family_id": item.get("familyId") or item.get("family_id"),
                            "metadata": {
                                "reward": item.get("reward"),
                                "trace_id": item.get("id"),
                                "observedCompletion": str(observed_completion),
                            },
                        }
                    )
                tasks_path.write_text(
                    "".join(json.dumps(row, sort_keys=True) + "\n" for row in exported),
                    encoding="utf-8",
                )
                env_manifest = {
                    "slug": f"org/{out_dir.name}",
                    "version": "0.1.0",
                    "description": f"Exported from Forward Traces ({len(exported)} tasks)",
                    "taskCount": len(exported),
                }
                (out_dir / "forward-env.json").write_text(json.dumps(env_manifest, indent=2) + "\n", encoding="utf-8")
                return {
                    "status": "exported",
                    "outDir": str(out_dir),
                    "tasksPath": str(tasks_path),
                    "taskCount": len(exported),
                }
        if args.command == "volumes":
            if args.action == "list":
                return client.list_volumes()
            if args.action == "create":
                return client.create_volume({"name": args.name, "sizeGib": args.size_gib, "storageTier": args.tier})
            if args.action == "delete":
                return client.delete_volume(args.volume_id)
        if args.command == "train":
            if args.action == "submit":
                cfg_path = Path(args.config)
                if not cfg_path.is_file():
                    raise FileNotFoundError(f"Training config file not found: {cfg_path}")
                parsed_cfg = tomllib.loads(cfg_path.read_text(encoding="utf-8"))
                envelope = _normalize_training_submit_payload(parsed_cfg, volume=args.volume)
                return client.submit_training_job(envelope)
            if args.action == "status":
                return client.get_training_job(args.job_id)
            if args.action == "pause":
                return client.pause_training_job(args.job_id, reason=args.reason)
            if args.action == "resume":
                return client.resume_training_job(args.job_id)
            if args.action == "deploy":
                return client.deploy_training_checkpoint(
                    args.job_id,
                    step=args.step,
                    mode=args.mode,
                    adapter_name=args.adapter_name,
                )
        if args.command == "compute":
            if args.action == "skus":
                return client.list_on_demand_skus()
            if args.action == "list":
                return client.list_on_demand_allocations()
            if args.action == "launch":
                launch_payload: dict[str, Any] = {
                    "name": args.name,
                    "skuId": args.sku,
                    "gpuCount": args.gpus,
                    "region": args.region,
                }
                if args.ssh_public_key:
                    launch_payload["sshPublicKey"] = args.ssh_public_key
                return client.launch_on_demand(launch_payload)
            if args.action == "exec":
                cmd_tokens = list(args.cmd)
                if cmd_tokens and cmd_tokens[0] == "--":
                    cmd_tokens = cmd_tokens[1:]
                if not cmd_tokens:
                    raise ValueError("A non-empty command is required for `fwdi compute exec`")
                command_str = shlex.join(cmd_tokens)
                return client.exec_on_demand(
                    args.allocation_id,
                    command_str,
                    node_index=args.node_index,
                    timeout_seconds=args.timeout,
                )
            if args.action == "terminate":
                return client.terminate_on_demand(args.allocation_id)
        if args.command == "yield":
            if args.action == "status":
                return client.get_elastic_yield_policy(args.cluster_id)
            if args.action == "enable":
                return client.update_elastic_yield_policy(
                    args.cluster_id,
                    {
                        "elasticYieldEnabled": True,
                        "lendingLimit": args.lending_limit,
                        "floorRateUsdPerGpuHour": args.floor_rate,
                    },
                )
            if args.action == "disable":
                return client.update_elastic_yield_policy(
                    args.cluster_id,
                    {"elasticYieldEnabled": False, "lendingLimit": 0},
                )
            if args.action == "reclaim":
                return client.reclaim_elastic_yield_cluster(args.cluster_id)
            if args.action == "enroll-partner":
                return client.enroll_partner_node(
                    {
                        "providerName": args.provider,
                        "region": args.region,
                        "gpuType": args.gpu_type,
                        "gpuCount": args.gpus,
                        "floorPriceUsdPerGpuHour": args.floor_price,
                    }
                )
        raise ValueError(f"Unhandled command: {args.command}")
    finally:
        if should_close:
            client.close()


def main(argv: Sequence[str] | None = None) -> int:
    try:
        result = run_cli(argv)
    except Exception as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
