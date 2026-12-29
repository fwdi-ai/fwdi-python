"""Offline `fwdi local` emulator CLI kept inside the Python SDK per Decision #5 (ENG-10290).

The native Rust `fwdi` CLI automatically delegates `fwdi local ...` commands to
`python3 -m fwdi.local_cli` because local verifiers and flows execute customer Python code.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import yaml

from fwdi.contracts import CLIExitCode, OutputFormat, format_output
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


def build_local_parser() -> argparse.ArgumentParser:
    """Build the argparse parser for all 17 offline `fwdi local` emulator commands."""
    parser = argparse.ArgumentParser(
        prog="fwdi",
        description="Forward Intelligence Python SDK local emulator (`fwdi local`).",
    )
    parser.add_argument(
        "-o",
        "--output",
        choices=["json", "jsonl", "table", "text"],
        default="json",
        help="Output format (default: json)",
    )
    parser.add_argument("--fields", default=None, help="Comma-separated top-level keys to include")
    sub = parser.add_subparsers(dest="command", required=True)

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
    return parser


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


def run_local_cli(argv: Sequence[str]) -> dict[str, Any]:
    """Parse and run a `fwdi local ...` invocation, returning its structured dict result."""
    parser = build_local_parser()
    args = parser.parse_args(list(argv))
    return handle_local_command(args)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for `python3 -m fwdi.local_cli`."""
    raw = list(sys.argv[1:] if argv is None else argv)
    parser = build_local_parser()
    try:
        args = parser.parse_args(raw)
        result = handle_local_command(args)
    except SystemExit as exc:
        code = exc.code
        return int(code) if isinstance(code, int) else int(CLIExitCode.USAGE)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return int(CLIExitCode.ERROR)

    fmt: OutputFormat = args.output
    fields = [f.strip() for f in args.fields.split(",") if f.strip()] if args.fields else None
    print(format_output(result, output_format=fmt, fields=fields))
    return int(CLIExitCode.OK)


if __name__ == "__main__":
    raise SystemExit(main())
