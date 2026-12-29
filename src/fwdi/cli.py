"""Unified `fwdi` / `forward` CLI for Inference, Agents, Model Factory, Compute, Clusters, and Elastic Yield."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tomllib
from collections.abc import Callable, Sequence
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _pkg_version
from pathlib import Path
from typing import Any

import yaml

from fwdi import _connection
from fwdi._cli_phase1_local import (
    handle_local_command,
    handle_phase1_command,
    register_phase1_and_local_parsers,
)
from fwdi._cli_phase2 import handle_phase2_command, register_phase2_parsers
from fwdi.client import ForwardClient, _default_grid_base_url
from fwdi.cluster_ops import (
    DEFAULT_GOOGLE_OIDC_ISSUER,
    DEFAULT_OIKOS_OIDC_CLIENT_ID,
    DEFAULT_OIKOS_OIDC_ISSUER,
    OIKOS_CLUSTER_RESOURCE_PREFIX,
    VALID_ADAPTATION_PROFILES,
    VALID_REMEDIATION_MODES,
    AdaptationProfile,
    adapt_rendered_helm_manifests,
    apply_kubeconfig_overrides,
    build_exec_kubeconfig,
    cluster_credential_path,
    cluster_kubeconfig_path,
    cluster_metadata_path,
    explain_policy_error,
    get_cluster_tunnel_status,
    import_cluster_token,
    is_oikos_oidc_issuer,
    load_cluster_metadata,
    merge_fwdi_context_into_kubeconfig,
    remove_fwdi_context_from_kubeconfig,
    resolve_exec_credential,
    run_live_cluster_doctor_checks,
    run_managed_helm_install,
    run_oidc_pkce_login,
    save_cluster_metadata,
    start_cluster_tunnel,
    stop_cluster_tunnel,
)
from fwdi.compute_pods import (
    format_ssh_command_from_endpoint,
    handle_compute_pods_command,
    register_compute_pods_parsers,
    resolve_caller_cidr,
    resolve_ssh_public_key,
    validate_cidr_allowlist,
)
from fwdi.contracts import (
    CLIExitCode,
    OutputFormat,
    classify_exception,
    format_output,
    mask_secret,
    parse_size_gib,
    poll_until_terminal,
    redact_mapping,
)
from fwdi.docs_parity import verify_docs_parity
from fwdi.helm_preflight import (
    MANAGED_ADDON_SUMMARY,
    NodeAccessLevel,
    analyze_rendered_helm_text,
)
from fwdi.operations import CUSTOMER_WORKFLOW_INVENTORY, compute_coverage_scorecard
from fwdi.qualification import evaluate_release_qualification, render_scorecard_markdown
from fwdi.secops import handle_secops_command, register_secops_parsers
from fwdi.workspace_ops import (
    ALLOWED_NAMESPACE_ROLES,
    build_addon_lifecycle_plan,
    build_cluster_namespace_delegation,
    build_support_bundle,
    compute_policy_diff,
    compute_yield_policy_diff,
    list_cluster_namespace_delegations,
    parse_addon_override_values,
    parse_usage_export,
    resolve_managed_addon_id,
    revoke_cluster_namespace_delegation,
    rotate_workspace_key,
    sanitize_support_text,
    suggest_helm_values_diff,
    write_one_time_secret_file,
)

try:
    __version__ = _pkg_version("fwdi")
except PackageNotFoundError:  # pragma: no cover - editable/uninstalled fallback
    __version__ = "0.10.0"

DEFAULT_BASE_URL = _connection.DEFAULT_BASE_URL
DEFAULT_GRID_BASE_URL = _connection.DEFAULT_GRID_BASE_URL
DEFAULT_PROFILE_NAME = "default"
CONFIG_PATH = Path.home() / ".forward" / "config.json"

_REWARD_FILTER_RE = re.compile(r"reward\s*<=?\s*([0-9]+(?:\.[0-9]+)?)", re.IGNORECASE)
_TERMINAL_STATUSES: frozenset[str] = frozenset(
    {
        "completed",
        "complete",
        "succeeded",
        "passed",
        "failed",
        "cancelled",
        "canceled",
        "expired",
        "error",
        "terminated",
    }
)
_AGENT_STOP_STATUSES: frozenset[str] = _TERMINAL_STATUSES | frozenset({"interrupted", "awaiting_approval"})

CANONICAL_MARKETPLACE_ISOLATION_DRIVERS: tuple[str, ...] = (
    "container_rootless",
    "kata_microvm",
    "cluster_pure_node",
    "bare_metal_ssh",
)

MARKETPLACE_ISOLATION_DRIVER_ALIASES: dict[str, str] = {
    "container_rootless": "container_rootless",
    "openshell_container": "container_rootless",
    "container_rootless_pquota": "container_rootless",
    "kata_microvm": "kata_microvm",
    "kubevirt_vm": "kata_microvm",
    "kata_vm": "kata_microvm",
    "cluster_pure_node": "cluster_pure_node",
    "vcluster_private_node": "cluster_pure_node",
    "bare_metal_ssh": "bare_metal_ssh",
}


def normalize_marketplace_isolation_driver(raw: str) -> str:
    """Normalize a Mode 3 Server Marketplace isolation driver to its canonical MKT-002 enum value."""
    cleaned = raw.strip().lower()
    canonical = MARKETPLACE_ISOLATION_DRIVER_ALIASES.get(cleaned)
    if canonical is None:
        raise ValueError(
            f"Unsupported marketplace isolation driver {raw!r}; "
            f"allowed canonical drivers are {list(CANONICAL_MARKETPLACE_ISOLATION_DRIVERS)}."
        )
    return canonical


def _load_raw_config(config_path: Path | None = None) -> dict[str, Any]:
    path = config_path or CONFIG_PATH
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _load_profiles_state(config_path: Path | None = None) -> tuple[str, dict[str, dict[str, str]]]:
    raw = _load_raw_config(config_path=config_path)
    if isinstance(raw.get("profiles"), dict):
        active = str(raw.get("active_profile") or DEFAULT_PROFILE_NAME)
        profiles: dict[str, dict[str, str]] = {}
        for pname, pval in raw["profiles"].items():
            if isinstance(pval, dict):
                profiles[str(pname)] = {str(k): str(v) for k, v in pval.items() if v is not None}
        return active, profiles
    flat = {str(k): str(v) for k, v in raw.items() if isinstance(v, str)}
    if flat:
        return DEFAULT_PROFILE_NAME, {DEFAULT_PROFILE_NAME: flat}
    return DEFAULT_PROFILE_NAME, {}


def _save_profiles_state(
    active_profile: str,
    profiles: dict[str, dict[str, str]],
    *,
    config_path: Path | None = None,
) -> Path:
    path = config_path or CONFIG_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    active_cfg = profiles.get(active_profile, {})
    doc: dict[str, Any] = {
        "active_profile": active_profile,
        "profiles": profiles,
    }
    # Preserve flat top-level keys of the active profile for v1 config readers.
    for key in ("api_key", "base_url", "grid_base_url", "grid_token", "org_id"):
        if key in active_cfg:
            doc[key] = active_cfg[key]
    path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return path


def _load_config(config_path: Path | None = None, *, profile: str | None = None) -> dict[str, str]:
    active, profiles = _load_profiles_state(config_path=config_path)
    selected = profile or os.getenv("FORWARD_PROFILE") or active
    return dict(profiles.get(selected, {}))


def _save_config(
    data: dict[str, str],
    config_path: Path | None = None,
    *,
    profile: str | None = None,
) -> Path:
    active, profiles = _load_profiles_state(config_path=config_path)
    target = profile or os.getenv("FORWARD_PROFILE") or active or DEFAULT_PROFILE_NAME
    profiles[target] = dict(data)
    return _save_profiles_state(target, profiles, config_path=config_path)


def _resolve_credentials_info(
    args: argparse.Namespace,
    *,
    config_path: Path | None = None,
) -> dict[str, Any]:
    active, profiles = _load_profiles_state(config_path=config_path)
    selected_profile = getattr(args, "profile", None) or os.getenv("FORWARD_PROFILE") or active
    cfg = dict(profiles.get(selected_profile, {}))

    base_url = _connection.api_base(getattr(args, "base_url", None), fallback=cfg.get("base_url"))
    use_profile_origin = not cfg.get("base_url") or base_url == _connection.normalize_base_url(cfg["base_url"])
    grid_base_url = _connection.control_plane(
        base_url,
        getattr(args, "grid_url", None)
        or _connection.env_value("FWDI_GRID_URL", "FORWARD_GRID_URL")
        or (cfg.get("grid_base_url") if use_profile_origin else None),
    )
    api_key_source = "none"
    api_key = ""
    if getattr(args, "api_key", None) is not None:
        api_key = str(args.api_key).strip()
        api_key_source = "flag:--api-key"
    elif env_name := next((key for key in _connection.KEY_ENV if _connection.env_value(key)), None):
        api_key = os.environ[env_name].strip()
        api_key_source = f"env:{env_name}"
    elif use_profile_origin and cfg.get("api_key"):
        api_key = cfg["api_key"]
        api_key_source = f"config:{selected_profile}"

    use_profile_grid = use_profile_origin and grid_base_url == _connection.normalize_base_url(
        cfg.get("grid_base_url") or _default_grid_base_url(base_url)
    )
    grid_token = getattr(args, "grid_token", None)
    if grid_token is None:
        grid_token = _connection.env_value("FWDI_GRID_TOKEN", "FORWARD_GRID_TOKEN") or (
            cfg.get("grid_token") if use_profile_grid else None
        )
    if not use_profile_grid and grid_token is None and api_key_source.startswith("config:"):
        grid_token = ""
    org_id = _connection.organization(getattr(args, "org_id", None)) or (
        cfg.get("org_id") if use_profile_origin else None
    )
    client_id = _connection.env_value("FWDI_CLIENT_ID") or (cfg.get("client_id") if use_profile_origin else None)
    client_secret = _connection.env_value("FWDI_CLIENT_SECRET") or (
        cfg.get("client_secret") if use_profile_origin else None
    )
    oidc_provider = cfg.get("oidc_provider") if use_profile_origin else None
    auth_url = _connection.env_value("FWDI_AUTH_URL", "FORWARD_AUTH_URL") or (
        cfg.get("auth_url") if use_profile_origin else None
    )
    return {
        "profile": selected_profile,
        "base_url": base_url,
        "grid_base_url": grid_base_url,
        "api_key": api_key,
        "api_key_source": api_key_source,
        "grid_token": grid_token,
        "org_id": org_id,
        "client_id": client_id,
        "client_secret": client_secret,
        "oidc_provider": oidc_provider,
        "auth_url": auth_url,
    }


def _resolve_client(
    args: argparse.Namespace,
    *,
    client_override: ForwardClient | None = None,
    config_path: Path | None = None,
) -> ForwardClient:
    if client_override is not None:
        return client_override
    info = _resolve_credentials_info(args, config_path=config_path)
    return ForwardClient(
        base_url=info["base_url"],
        grid_base_url=info["grid_base_url"],
        api_key=info["api_key"],
        grid_token=info["grid_token"],
        org_id=info["org_id"],
        client_id=info["client_id"],
        client_secret=info["client_secret"],
        oidc_provider=info["oidc_provider"],
        auth_url=info["auth_url"],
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
    nested = raw_spec if isinstance(raw_spec, dict) else {}
    spec = {k: v for k, v in parsed_cfg.items() if k not in {"kind", "mode", "spec"}}
    spec.update(nested)
    # Both the gateway and the shared scheduler must see the same resource
    # bounds. Refuse ambiguous top-level + [spec] overrides before sending.
    for canonical, aliases in (
        ("gpuType", ("gpuType", "gpu_type", "gpuPoolId", "gpu_pool_id", "gpuPool", "gpu_pool", "acceleratorType")),
        ("gpuCount", ("gpuCount", "gpu_count")),
        ("maxRuntimeSeconds", ("maxRuntimeSeconds", "max_runtime_seconds")),
    ):
        values = [src[k] for src in (nested, parsed_cfg) for k in aliases if k in src]
        if not values:
            continue
        if canonical == "gpuType":
            if not all(isinstance(v, str) and v.strip() for v in values):
                raise ValueError("gpuType must be a non-empty SKU")
            values = [v.strip().lower() for v in values]
        elif any(type(v) is not int or v <= 0 for v in values):
            raise ValueError(f"{canonical} must be a positive integer")
        if any(v != values[0] for v in values):
            raise ValueError(f"Conflicting training values for {canonical}")
        spec[canonical] = values[0]
        for alias in aliases[1:]:
            spec.pop(alias, None)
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


_REWARD_CLAUSE_RE = re.compile(r"^reward\s*(<=|<)\s*([0-9]+(?:\.[0-9]+)?)$", re.IGNORECASE)
_STR_CLAUSE_RE = re.compile(r"^(partition|source)\s*=\s*([A-Za-z0-9._-]+)$", re.IGNORECASE)


def _parse_trace_filter(raw_filter: str | None) -> tuple[str, list[tuple[str, str, Any]]]:
    """Strictly parse and validate trace filter expressions (`reward<0.5`, `AND`/`OR` clauses)."""
    if not raw_filter or not raw_filter.strip():
        return ("and", [])
    cleaned = raw_filter.strip()
    has_or = bool(re.search(r"\bOR\b", cleaned, re.IGNORECASE))
    has_and = bool(re.search(r"\bAND\b", cleaned, re.IGNORECASE))
    if has_or and has_and:
        raise ValueError(f"Unsupported mixed AND/OR trace filter {raw_filter!r}; use a single boolean combinator.")
    combinator = "or" if has_or else "and"
    parts = re.split(r"\b(?:OR|AND)\b", cleaned, flags=re.IGNORECASE)
    predicates: list[tuple[str, str, Any]] = []
    for raw_part in parts:
        part = raw_part.strip()
        if not part:
            raise ValueError(f"Empty clause in trace filter {raw_filter!r}")
        m_rew = _REWARD_CLAUSE_RE.fullmatch(part)
        if m_rew:
            predicates.append(("reward", m_rew.group(1), float(m_rew.group(2))))
            continue
        m_str = _STR_CLAUSE_RE.fullmatch(part)
        if m_str:
            predicates.append((m_str.group(1).lower(), "=", m_str.group(2)))
            continue
        raise ValueError(
            f"Unsupported trace filter clause {part!r}; supported predicates: "
            "'reward<N', 'reward<=N', 'partition=<name>', 'source=<name>'."
        )
    return (combinator, predicates)


def _trace_matches_filter(
    item: dict[str, Any],
    combinator: str,
    predicates: Sequence[tuple[str, str, Any]],
) -> bool:
    if not predicates:
        return True
    results: list[bool] = []
    for field, op, expected in predicates:
        if field == "reward":
            val = item.get("reward")
            if val is None:
                results.append(False)
            else:
                num = float(val)
                results.append(num <= float(expected) if op == "<=" else num < float(expected))
        elif field == "partition":
            results.append(str(item.get("partition") or "") == str(expected))
        elif field == "source":
            results.append(str(item.get("source") or "") == str(expected))
    return any(results) if combinator == "or" else all(results)


def _parse_reward_filter(raw_filter: str | None) -> float | None:
    combinator, predicates = _parse_trace_filter(raw_filter)
    # Only push down maxReward to the server when it is a safe upper bound (i.e. AND combinator).
    if combinator == "and":
        reward_bounds = [float(val) for field, _op, val in predicates if field == "reward"]
        if reward_bounds:
            return min(reward_bounds)
    return None


def _parse_network_rule(raw_rule: str) -> dict[str, Any]:
    """Parse concise network ACL syntax like `tag:agent->tag:db@5432` into structured rule JSON."""
    cleaned = raw_rule.strip()
    m = re.fullmatch(r"^tag:([A-Za-z0-9._-]+)->tag:([A-Za-z0-9._-]+)(?::|@)([0-9]+)$", cleaned)
    if m:
        return {
            "sourceTag": m.group(1),
            "targetTag": m.group(2),
            "port": int(m.group(3)),
            "protocol": "tcp",
        }
    return {"expression": cleaned}


def _slug_name_from_token(prefix: str, token: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9-]+", "-", token.strip().lower()).strip("-")
    cleaned = cleaned[:40] or "instance"
    return f"{prefix}-{cleaned}"


def _read_default_ssh_public_key() -> str | None:
    for candidate in (Path.home() / ".ssh" / "id_ed25519.pub", Path.home() / ".ssh" / "id_rsa.pub"):
        if candidate.is_file():
            try:
                content = candidate.read_text(encoding="utf-8").strip()
                if content:
                    return content
            except OSError:
                continue
    return None


_SENSITIVE_FIELD_TOKENS: tuple[str, ...] = (
    "secret",
    "token",
    "password",
    "passwd",
    "apikey",
    "api_key",
    "authorization",
    "connectionstring",
    "connection_string",
    "uploadurl",
    "upload_url",
    "presigned",
    "privatekey",
    "private_key",
    "credential",
    "headers",
)


def _redact_sensitive_payload(value: Any) -> Any:
    """Recursively redact raw secret/credential/connection-string fields before CLI output."""
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in value.items():
            kl = str(k).lower().replace("-", "")
            if any(tok in kl for tok in _SENSITIVE_FIELD_TOKENS):
                out[k] = "[REDACTED]"
            else:
                out[k] = _redact_sensitive_payload(v)
        return out
    if isinstance(value, list):
        return [_redact_sensitive_payload(item) for item in value]
    return value


def _is_agent_stop_status(record: dict[str, Any]) -> bool:
    raw = str(record.get("status") or "").strip().lower()
    if not raw:
        return True
    return raw in _AGENT_STOP_STATUSES


def _is_terminal_status(record: dict[str, Any]) -> bool:
    raw = str(record.get("status") or "").strip().lower()
    if not raw:
        return True
    return raw in _TERMINAL_STATUSES


_HOISTABLE_VALUE_FLAGS: frozenset[str] = frozenset({"--output", "--fields", "--idempotency-key"})
_HOISTABLE_BOOL_FLAGS: frozenset[str] = frozenset({"--quiet", "-q", "--no-color"})


def _hoist_global_flags(argv: Sequence[str]) -> list[str]:
    """Allow universal output and idempotency flags anywhere before `--`."""
    hoisted: list[str] = []
    rest: list[str] = []
    tokens = list(argv)
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if tok == "--":
            rest.extend(tokens[idx:])
            break
        if tok in _HOISTABLE_BOOL_FLAGS:
            hoisted.append(tok)
            idx += 1
            continue
        if tok in _HOISTABLE_VALUE_FLAGS and idx + 1 < len(tokens):
            hoisted.extend((tok, tokens[idx + 1]))
            idx += 2
            continue
        if any(tok.startswith(f"{flag}=") for flag in _HOISTABLE_VALUE_FLAGS):
            hoisted.append(tok)
            idx += 1
            continue
        rest.append(tok)
        idx += 1
    return hoisted + rest


class _ForwardArgumentParser(argparse.ArgumentParser):
    """ArgumentParser subclass accepting universal output and idempotency flags in any position."""

    def parse_args(  # type: ignore[override]
        self,
        args: Sequence[str] | None = None,
        namespace: argparse.Namespace | None = None,
    ) -> argparse.Namespace:
        normalized = _hoist_global_flags(sys.argv[1:] if args is None else args)
        if namespace is None:
            return super().parse_args(normalized)
        return super().parse_args(normalized, namespace)


def _cluster_auth_mode(value: str) -> str:
    # Keep the established API and saved kubeconfig discriminator readable.
    return "oikos_oidc" if value == "forward_oidc" else value


def _add_connection_override_flags(subparser: argparse.ArgumentParser) -> None:
    """Allow profile and endpoint auth overrides after subcommands without clobbering global values."""
    subparser.add_argument(
        "--profile",
        dest="profile",
        default=argparse.SUPPRESS,
        help="Named local workspace profile from ~/.forward/config.json (env: FORWARD_PROFILE)",
    )
    subparser.add_argument(
        "--base-url",
        dest="base_url",
        default=argparse.SUPPRESS,
        help="Override Inference API base URL (default: https://api.fwdi.ai)",
    )
    subparser.add_argument(
        "--grid-url",
        dest="grid_url",
        default=argparse.SUPPRESS,
        help="Override Control Plane base URL (default: https://bff.fwdi.ai)",
    )
    subparser.add_argument(
        "--api-key",
        dest="api_key",
        default=argparse.SUPPRESS,
        help="Override Forward API key (env: FWDI_API_KEY, FORWARD_API_KEY or FORLEX_API_KEY)",
    )
    subparser.add_argument(
        "--grid-token",
        dest="grid_token",
        default=argparse.SUPPRESS,
        help="Optional Console session token for organization admin mutations",
    )
    subparser.add_argument(
        "--org-id",
        dest="org_id",
        default=argparse.SUPPRESS,
        help="Optional organization ID (env: FORWARD_ORG_ID)",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = _ForwardArgumentParser(
        prog="fwdi",
        description="Forward Intelligence unified CLI (Model Factory, Agents, Inference, Compute, Clusters, Yield).",
    )
    parser.add_argument("--version", action="version", version=f"fwdi {__version__} (python)")
    parser.add_argument(
        "--output",
        dest="output_format",
        choices=["json", "jsonl", "table", "text"],
        default="json",
        help="Machine-readable or tabular output format (default: json)",
    )
    parser.add_argument(
        "--profile",
        dest="profile",
        default=None,
        help="Named local workspace profile from ~/.forward/config.json (env: FORWARD_PROFILE)",
    )
    parser.add_argument(
        "--idempotency-key",
        dest="idempotency_key",
        default=None,
        help="Optional Idempotency-Key header for safe automated retries on mutating commands",
    )
    parser.add_argument(
        "--fields",
        dest="fields",
        default=None,
        help="Comma-separated top-level keys to include in formatted output",
    )
    parser.add_argument("--quiet", "-q", action="store_true", default=False, help="Suppress non-essential output")
    parser.add_argument("--no-color", action="store_true", default=False, help="Disable ANSI color sequences")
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
        help="Override Forward API key (env: FWDI_API_KEY, FORWARD_API_KEY or FORLEX_API_KEY)",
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

    # login (top-level convenience alias)
    p_login = sub.add_parser("login", help="Save Forward API key and base URLs to ~/.forward/config.json")
    p_login.add_argument(
        "--key",
        default=None,
        help="Forward API key (env: FWDI_API_KEY, FORWARD_API_KEY or FORLEX_API_KEY)",
    )
    p_login.add_argument("--url", help="Forward Inference API base URL")
    p_login.add_argument("--grid-url", dest="login_grid_url", help="Control Plane URL")
    p_login.add_argument(
        "--grid-token",
        dest="login_grid_token",
        default=None,
        help="Optional Console session token for organization admin mutations",
    )
    p_login.add_argument("--org-id", dest="login_org_id", default=None, help="Optional organization ID")

    # auth (FCLI-04)
    p_auth = sub.add_parser("auth", help="Manage local authentication profiles and inspect active identity")
    auth_sub = p_auth.add_subparsers(dest="action", required=True)
    p_auth_login = auth_sub.add_parser("login", help="Authenticate and store credentials under a named profile")
    p_auth_login.add_argument(
        "--key", default=None, help="Forward API key (or FWDI_API_KEY / FORWARD_API_KEY / FORLEX_API_KEY)"
    )
    p_auth_login.add_argument("--url", help="Forward Inference API base URL")
    p_auth_login.add_argument("--grid-url", dest="login_grid_url")
    p_auth_login.add_argument("--grid-token", dest="login_grid_token", default=None)
    p_auth_login.add_argument("--org-id", dest="login_org_id", default=None)
    p_auth_login.add_argument("--client-id", dest="login_client_id", default=None, help="Service account ID (svc_...)")
    p_auth_login.add_argument(
        "--client-secret",
        dest="login_client_secret",
        default=None,
        help="Service account secret (fwsa_..., or FWDI_CLIENT_SECRET)",
    )
    p_auth_login.add_argument(
        "--oidc-provider",
        dest="login_oidc_provider",
        choices=["github_actions", "kubernetes"],
        default=None,
        help="Keyless workload OIDC federation provider",
    )
    p_auth_login.add_argument("--auth-url", dest="login_auth_url", default=None, help="Forward auth/OAuth host URL")
    p_auth_logout = auth_sub.add_parser("logout", help="Remove stored credentials for the active or named profile")
    p_auth_logout.add_argument("--profile", dest="logout_profile", default=None)
    auth_sub.add_parser("status", help="Show masked credential status and active profile without secrets")
    auth_sub.add_parser("whoami", help="Verify active credentials and inspect granted workspace organization")

    # context (FCLI-04)
    p_ctx = sub.add_parser("context", help="Manage named Forward workspace contexts and active organization")
    ctx_sub = p_ctx.add_subparsers(dest="action", required=True)
    ctx_sub.add_parser("list", help="List configured local profiles")
    ctx_sub.add_parser("current", help="Show the currently active profile and endpoints")
    p_ctx_use = ctx_sub.add_parser("use", help="Switch the active local profile")
    p_ctx_use.add_argument("profile_name")
    p_ctx_set = ctx_sub.add_parser("set", help="Update org-id or base URLs on the active profile")
    p_ctx_set.add_argument("--org-id", dest="ctx_org_id", default=None)
    p_ctx_set.add_argument("--base-url", dest="ctx_base_url", default=None)
    p_ctx_set.add_argument("--grid-url", dest="ctx_grid_url", default=None)

    # capabilities (FCLI-02 / FCLI-04)
    p_cap = sub.add_parser("capabilities", help="Inspect enabled entitlements and the 30-workflow automation catalog")
    p_cap.add_argument("--scorecard", action="store_true", default=False, help="Include 30-workflow coverage scorecard")
    p_cap.add_argument("--offline", action="store_true", default=False, help="Skip remote entitlement lookup")

    # doctor (FCLI-04)
    p_doc = sub.add_parser("doctor", help="Run local credential, config permission, binary, and API health checks")
    p_doc.add_argument("--offline", action="store_true", default=False, help="Skip remote API /health probes")

    # usage (FCLI-05 / FCLI-15)
    p_usg = sub.add_parser("usage", help="Inspect Forward workspace usage, quota, run receipts, and CSV/JSON exports")
    usg_sub = p_usg.add_subparsers(dest="action", required=True)
    p_usg_sum = usg_sub.add_parser("summary", help="Show usage summary for the active workspace")
    p_usg_sum.add_argument("--from", dest="from_ts", default=None, help="Optional start Unix timestamp or ISO-8601 UTC")
    p_usg_sum.add_argument("--to", dest="to_ts", default=None, help="Optional end Unix timestamp or ISO-8601 UTC")
    usg_sub.add_parser("alerts", help="Show active workspace quota and spend alerts")
    usg_sub.add_parser("quota", help="Show authoritative workspace quota ledger and spend headroom")
    p_usg_run = usg_sub.add_parser("run", help="Look up per-run aggregated ACU usage receipt")
    p_usg_run.add_argument("run_id")
    p_usg_exp = usg_sub.add_parser("export", help="Export metered usage with decimal-exact UTC totals (CSV or JSON)")
    p_usg_exp.add_argument("--from", dest="from_ts", default=None)
    p_usg_exp.add_argument("--to", dest="to_ts", default=None)
    p_usg_exp.add_argument("--export-format", choices=["json", "csv"], default="json")
    p_usg_exp.add_argument("--out", dest="output_path", default=None, help="Optional local file path to save export")
    p_usg_chk = usg_sub.add_parser("check", help="Pre-flight quota authorization check for estimated ACU spend")
    p_usg_chk.add_argument("--estimated-acu", type=float, default=1.0)
    p_usg_chk.add_argument("--estimated-credits", type=int, default=None)

    # keys (FCLI-15)
    p_keys = sub.add_parser("keys", help="Manage scoped workspace API keys (list, create, rotate, revoke)")
    keys_sub = p_keys.add_subparsers(dest="action", required=True)
    keys_sub.add_parser("list", help="List workspace API key metadata (secrets redacted)")
    p_keys_cr = keys_sub.add_parser("create", help="Create a least-privilege workspace API key")
    p_keys_cr.add_argument("--name", required=True)
    p_keys_cr.add_argument(
        "--purpose",
        choices=["inference", "agent", "agent_run", "agent_read", "reimaginer_approve"],
        default="inference",
    )
    p_keys_cr.add_argument(
        "--secret-out",
        default=None,
        help="Write the one-time API secret to a 0600 file instead of masking it",
    )
    p_keys_rot = keys_sub.add_parser("rotate", help="Rotate an API key safely (create -> verify -> revoke old)")
    p_keys_rot.add_argument("old_key_id", help="Existing API key ID to revoke only after new key verification passes")
    p_keys_rot.add_argument("--name", required=True, help="Display name for the replacement key")
    p_keys_rot.add_argument(
        "--purpose",
        choices=["inference", "agent", "agent_run", "agent_read", "reimaginer_approve"],
        default="inference",
    )
    p_keys_rot.add_argument("--secret-out", default=None, help="Write replacement secret to a protected 0600 file")
    p_keys_rev = keys_sub.add_parser("revoke", help="Revoke a workspace API key by ID")
    p_keys_rev.add_argument("key_id")

    # service-accounts (FCLI-30i)
    p_sa = sub.add_parser(
        "service-accounts",
        aliases=["sa"],
        help="Manage scoped organization service accounts, secrets, and keyless OIDC federation",
    )
    sa_sub = p_sa.add_subparsers(dest="sa_action", required=True)
    sa_sub.add_parser("list", help="List service accounts in the active organization")
    p_sa_get = sa_sub.add_parser("get", help="Get details for one service account")
    p_sa_get.add_argument("service_account_id")
    p_sa_cr = sa_sub.add_parser("create", help="Create a least-privilege service account")
    p_sa_cr.add_argument("--name", required=True)
    p_sa_cr.add_argument("--owner-contact", required=True)
    p_sa_cr.add_argument("--scope", dest="scopes", action="append", required=True, help="Repeat for each granted scope")
    p_sa_cr.add_argument("--description", default=None)
    p_sa_cr.add_argument("--issue-secret", action="store_true", default=False)
    p_sa_cr.add_argument("--expires-in-days", type=int, default=90)
    p_sa_cr.add_argument("--secret-out", default=None, help="Write one-time fwsa_* secret to a 0600 file")
    p_sa_up = sa_sub.add_parser("update", help="Update service account metadata or scopes")
    p_sa_up.add_argument("service_account_id")
    p_sa_up.add_argument("--name", default=None)
    p_sa_up.add_argument("--description", default=None)
    p_sa_up.add_argument("--owner-contact", default=None)
    p_sa_up.add_argument("--scope", dest="scopes", action="append", default=None)
    p_sa_dis = sa_sub.add_parser("disable", help="Disable a service account and broadcast immediate revocation")
    p_sa_dis.add_argument("service_account_id")
    p_sa_en = sa_sub.add_parser("enable", help="Re-enable a disabled service account")
    p_sa_en.add_argument("service_account_id")
    p_sa_del = sa_sub.add_parser("delete", help="Delete a service account and revoke all credentials & rules")
    p_sa_del.add_argument("service_account_id")

    p_sa_creds = sa_sub.add_parser("credentials", help="Mint, rotate, or revoke service-account client secrets")
    sa_creds_sub = p_sa_creds.add_subparsers(dest="sa_cred_action", required=True)
    p_sac_cr = sa_creds_sub.add_parser("create", help="Create a new expiring fwsa_* secret")
    p_sac_cr.add_argument("service_account_id")
    p_sac_cr.add_argument("--name", default="primary")
    p_sac_cr.add_argument("--expires-in-days", type=int, default=90)
    p_sac_cr.add_argument("--revoke-credential-id", default=None)
    p_sac_cr.add_argument("--secret-out", default=None, help="Write one-time fwsa_* secret to a 0600 file")
    p_sac_rev = sa_creds_sub.add_parser("revoke", help="Revoke one service-account secret")
    p_sac_rev.add_argument("service_account_id")
    p_sac_rev.add_argument("credential_id")

    p_sa_fed = sa_sub.add_parser("federation", help="Manage keyless GitHub Actions & Kubernetes OIDC trust rules")
    sa_fed_sub = p_sa_fed.add_subparsers(dest="sa_fed_action", required=True)
    p_saf_ls = sa_fed_sub.add_parser("list", help="List active federation rules on a service account")
    p_saf_ls.add_argument("service_account_id")
    p_saf_add = sa_fed_sub.add_parser("add", help="Add a GitHub Actions or Kubernetes OIDC federation rule")
    p_saf_add.add_argument("service_account_id")
    p_saf_add.add_argument("--name", required=True)
    p_saf_add.add_argument("--provider", choices=["github_actions", "kubernetes", "oidc"], required=True)
    p_saf_add.add_argument("--issuer", required=True)
    p_saf_add.add_argument("--audience", default="https://auth.fwdi.ai")
    p_saf_add.add_argument("--subject-match-json", required=True, help="JSON object with provider claim matchers")
    p_saf_del = sa_fed_sub.add_parser("delete", help="Delete a federation rule and broadcast revocation")
    p_saf_del.add_argument("service_account_id")
    p_saf_del.add_argument("rule_id")

    # onboarding & settings (FCLI-15)
    p_onb = sub.add_parser("onboarding", help="Inspect or complete workspace onboarding status")
    onb_sub = p_onb.add_subparsers(dest="action", required=True)
    onb_sub.add_parser("status", help="Show workspace onboarding readiness and eligibility")
    p_onb_done = onb_sub.add_parser("complete", help="Complete workspace onboarding with optional invite code")
    p_onb_done.add_argument("--invite-code", default=None)

    p_set = sub.add_parser("settings", help="Inspect or update permitted organization workspace settings")
    set_sub = p_set.add_subparsers(dest="action", required=True)
    set_sub.add_parser("get", help="Show organization settings and regional copy profile")
    p_set_up = set_sub.add_parser("set", help="Update organization display name")
    p_set_up.add_argument("--name", required=True)

    # policy (governance & routing) (FCLI-15)
    p_pol = sub.add_parser("policy", help="Inspect, diff, and update permitted governance and routing policies")
    pol_sub = p_pol.add_subparsers(dest="policy_domain", required=True)
    for dom in ("governance", "routing"):
        p_dom = pol_sub.add_parser(dom, help=f"Manage organization {dom} policy")
        dom_sub = p_dom.add_subparsers(dest="policy_action", required=True)
        dom_sub.add_parser("get", help=f"Fetch active {dom} policy")
        p_dom_diff = dom_sub.add_parser("diff", help=f"Preview versioned diff against active {dom} policy")
        p_dom_diff.add_argument("--file", dest="policy_file", required=True, help="Candidate JSON or YAML policy file")
        p_dom_set = dom_sub.add_parser("set", help=f"Update active {dom} policy from a reviewed JSON or YAML file")
        p_dom_set.add_argument("--file", dest="policy_file", required=True)
        p_dom_set.add_argument("--dry-run", action="store_true", default=False)

    # audit (FCLI-15 + Serverless/Organization Audit Log Streaming & Querying)
    p_aud = sub.add_parser(
        "audit",
        help="Query, stream, and export organization & serverless multi-tenant audit logs",
    )
    aud_sub = p_aud.add_subparsers(dest="action", required=True)
    p_aud_exp = aud_sub.add_parser("export", help="Export organization audit log in CSV or JSONL format")
    p_aud_exp.add_argument("--export-format", choices=["csv", "jsonl"], default="jsonl")
    p_aud_exp.add_argument("--out", dest="output_path", default=None)
    aud_sub.add_parser("status", help="Inspect organization audit log streaming config, writer GSA, and AWS ExternalId")
    p_aud_en = aud_sub.add_parser("enable", help="Enable organization & serverless audit log streaming")
    p_aud_en.add_argument(
        "--categories",
        default=None,
        help="Comma-separated categories (control_plane,auth,inference,sandbox,training,batch,billing,security)",
    )
    p_aud_en.add_argument("--flush-interval-seconds", type=int, default=None)
    p_aud_en.add_argument("--retention-days", type=int, default=None)
    aud_sub.add_parser("disable", help="Disable organization & serverless audit log streaming")
    p_aud_sk = aud_sub.add_parser(
        "sinks", help="Manage organization GCS, S3 (STS + ExternalId), and HTTPS webhook sinks"
    )
    aud_sk_sub = p_aud_sk.add_subparsers(dest="org_audit_sinks_action", required=True)
    aud_sk_sub.add_parser("list", help="List configured organization audit log sinks")
    p_aud_sk_cr = aud_sk_sub.add_parser("create", help="Create an organization GCS, S3, or HTTPS webhook audit sink")
    p_aud_sk_cr.add_argument("--name", required=True, help="RFC-1123 sink name (3-63 lowercase chars)")
    p_aud_sk_cr.add_argument("--type", dest="sink_type", choices=["gcs", "s3", "webhook"], required=True)
    p_aud_sk_cr.add_argument("--bucket", default=None)
    p_aud_sk_cr.add_argument("--prefix", default="org-audit-logs")
    p_aud_sk_cr.add_argument(
        "--auth-mode",
        dest="org_audit_auth_mode",
        choices=["per_org_gsa", "customer_wif"],
        default=None,
    )
    p_aud_sk_cr.add_argument("--wif-audience", default=None)
    p_aud_sk_cr.add_argument("--wif-service-account", default=None)
    p_aud_sk_cr.add_argument("--region", default=None)
    p_aud_sk_cr.add_argument("--role-arn", default=None)
    p_aud_sk_cr.add_argument("--url", default=None)
    p_aud_sk_cr.add_argument("--secret-ref", default=None)
    p_aud_sk_vf = aud_sk_sub.add_parser("verify", help="Verify IAM, ExternalId, and HTTPS reachability for a sink")
    p_aud_sk_vf.add_argument("sink_id")
    p_aud_sk_rm = aud_sk_sub.add_parser("delete", help="Delete an organization audit log sink")
    p_aud_sk_rm.add_argument("sink_id")
    aud_sk_sub.add_parser("flush", help="Flush pending organization & serverless audit events to active sinks")
    p_aud_ev = aud_sub.add_parser("events", help="Query or export filtered organization & serverless audit events")
    p_aud_ev.add_argument("--category", default=None)
    p_aud_ev.add_argument("--service", default=None)
    p_aud_ev.add_argument("--event-action", dest="event_action", default=None)
    p_aud_ev.add_argument("--actor", default=None)
    p_aud_ev.add_argument("--resource-type", default=None)
    p_aud_ev.add_argument("--resource-id", default=None)
    p_aud_ev.add_argument("--since", default=None)
    p_aud_ev.add_argument("--until", default=None)
    p_aud_ev.add_argument("--cursor", type=int, default=None)
    p_aud_ev.add_argument("--limit", type=int, default=50)
    p_aud_ev.add_argument("--export-format", choices=["ndjson", "csv"], default="ndjson")
    p_aud_ev.add_argument("--out", dest="output_path", default=None)

    # webhooks (customer quota webhooks only; internal hardware intake never exposed) (FCLI-15)
    p_wh = sub.add_parser("webhooks", help="Configure and test customer quota alert webhooks")
    wh_sub = p_wh.add_subparsers(dest="webhook_domain", required=True)
    p_wh_q = wh_sub.add_parser("quota", help="Manage customer quota alert webhook destination")
    wh_q_sub = p_wh_q.add_subparsers(dest="webhook_action", required=True)
    p_wh_set = wh_q_sub.add_parser("set", help="Register an SSRF-validated customer HTTPS quota webhook URL")
    p_wh_set.add_argument("url")
    wh_q_sub.add_parser("test", help="Send a test alert event to the registered customer quota webhook")

    # status & support (FCLI-15 / FCLI-19c)
    sub.add_parser("status", help="Inspect public Forward service health status")
    p_sup = sub.add_parser(
        "support", help="Preview redacted diagnostic bundles and manage org-scoped Forward Support requests"
    )
    sup_sub = p_sup.add_subparsers(dest="action", required=True)
    p_sup_bun = sup_sub.add_parser("bundle", help="Preview or save a redacted diagnostic bundle for a request ID")
    p_sup_bun.add_argument("--request-id", required=True, help="Request or tracking ID to diagnose")
    p_sup_bun.add_argument("--route-class", default="control_plane")
    p_sup_bun.add_argument("--reason", default=None, help="Optional redacted failure symptom note")
    p_sup_bun.add_argument("--offline", action="store_true", default=False)
    p_sup_bun.add_argument("--out", dest="output_path", default=None, help="Write 0600 bundle JSON after preview")
    p_sup_create = sup_sub.add_parser(
        "create",
        help="Preview (default) or submit (--confirm) an org-scoped Forward Support request",
    )
    p_sup_create.add_argument("--subject", required=True, help="Short summary of the issue")
    p_sup_create.add_argument("--message", required=True, help="Detailed issue description (auto-scrubbed)")
    p_sup_create.add_argument(
        "--severity",
        choices=("low", "normal", "high", "urgent"),
        default="normal",
        help="Support severity tier (default: normal)",
    )
    p_sup_create.add_argument("--cluster", dest="cluster_id", default=None, help="Optional Dedicated Cluster ID")
    p_sup_create.add_argument(
        "--request-id",
        dest="correlated_request_id",
        default=None,
        help="Optional correlated request ID (attaches an allowlisted redacted diagnostic bundle)",
    )
    p_sup_create.add_argument(
        "--bundle-file",
        dest="bundle_file",
        default=None,
        help="Optional path to a saved redacted bundle JSON produced by `forward support bundle --out`",
    )
    p_sup_create.add_argument("--offline", action="store_true", default=False)
    p_sup_create.add_argument(
        "--preview", action="store_true", default=False, help="Preview payload without submitting"
    )
    p_sup_create.add_argument(
        "--confirm",
        action="store_true",
        default=False,
        help="Confirm and submit the redacted support request to Forward Support",
    )
    p_sup_list = sup_sub.add_parser("list", help="List support requests scoped to your organization")
    p_sup_list.add_argument("--limit", type=int, default=50)
    p_sup_list.add_argument("--offset", type=int, default=0)
    p_sup_get = sup_sub.add_parser("get", help="Inspect a single organization-scoped support request by receipt ID")
    p_sup_get.add_argument("support_request_id", help="Durable support receipt ID (scr_...)")

    # agent (FCLI-05 / FCLI-10)
    p_agt = sub.add_parser("agent", help="Estimate, delegate, inspect receipts, cancel, and resume Forward Agent runs")
    agt_sub = p_agt.add_subparsers(dest="action", required=True)
    agt_sub.add_parser("catalog", help="List available Forward Managed Agents and signed tool packs")
    p_agt_est = agt_sub.add_parser("estimate", help="Estimate ACU cost for an agent run before delegating")
    p_agt_est.add_argument("--goal", required=True)
    p_agt_est.add_argument("--tool", dest="tools", action="append", default=[])
    p_agt_est.add_argument("--tier-policy", default="flash-first")
    p_agt_run = agt_sub.add_parser("run", help="Delegate an autonomous agent run with explicit budget guardrails")
    p_agt_run.add_argument("--goal", default=None, help="Goal prompt (or supply via --input JSON file/stdin)")
    p_agt_run.add_argument(
        "--input", dest="input_path", default=None, help="Structured JSON input file or '-' for stdin"
    )
    p_agt_run.add_argument("--agent-id", default=None)
    p_agt_run.add_argument("--tool", dest="tools", action="append", default=[])
    p_agt_run.add_argument("--max-acu", type=float, default=None)
    p_agt_run.add_argument("--deadline-seconds", type=int, default=None)
    p_agt_run.add_argument("--grounding", default=None)
    p_agt_run.add_argument("--latency-class", default=None)
    p_agt_run.add_argument("--follow", action="store_true", default=False)
    p_agt_run.add_argument("--poll-interval", type=float, default=2.0)
    p_agt_run.add_argument("--timeout", type=float, default=600.0)
    p_agt_runs = agt_sub.add_parser("runs", help="List, inspect, or look up delegated agent runs")
    agt_runs_sub = p_agt_runs.add_subparsers(dest="runs_action", required=True)
    p_agt_runs_ls = agt_runs_sub.add_parser("list", help="List recent delegated agent runs for this workspace")
    p_agt_runs_ls.add_argument("--limit", type=int, default=20)
    p_agt_runs_get = agt_runs_sub.add_parser("get", help="Inspect an agent run by ID")
    p_agt_runs_get.add_argument("run_id")
    p_agt_runs_lk = agt_runs_sub.add_parser("lookup", help="Look up an agent run by Idempotency-Key")
    p_agt_runs_lk.add_argument("key")
    p_agt_st = agt_sub.add_parser("status", help="Inspect agent run status")
    p_agt_st.add_argument("run_id")
    p_agt_rc = agt_sub.add_parser("receipt", help="Inspect verifiable receipt for an agent run")
    p_agt_rc.add_argument("run_id")
    p_agt_res = agt_sub.add_parser("resume", help="Approve or reject a paused HITL agent run")
    p_agt_res.add_argument("run_id")
    p_agt_res.add_argument("--decision", choices=["approve", "reject"], required=True)
    p_agt_res.add_argument("--note", default=None)
    p_agt_can = agt_sub.add_parser("cancel", help="Cancel an active or paused agent run")
    p_agt_can.add_argument("run_id")

    # mcp & vault (FCLI-10)
    p_mcp = sub.add_parser("mcp", help="Inspect, verify, and disconnect scoped MCP tool connections")
    mcp_sub = p_mcp.add_subparsers(dest="action", required=True)
    mcp_sub.add_parser("list", help="List authorized MCP connections (credentials redacted)")
    p_mcp_ver = mcp_sub.add_parser("verify", help="Verify an MCP connection via SSRF-safe initialize/tools probe")
    p_mcp_ver.add_argument("server_id")
    p_mcp_dis = mcp_sub.add_parser("disconnect", help="Disconnect and detach an MCP server from agent deployments")
    p_mcp_dis.add_argument("server_id")

    p_vlt = sub.add_parser("vault", help="Inspect scoped Agent Vault metadata and manage bounded file uploads")
    vlt_sub = p_vlt.add_subparsers(dest="action", required=True)
    vlt_sub.add_parser("list", help="List authorized Agent Vaults (credentials redacted)")
    p_vlt_get = vlt_sub.add_parser("get", help="Inspect Agent Vault metadata (credentials redacted)")
    p_vlt_get.add_argument("vault_id")
    p_vlt_files = vlt_sub.add_parser("files", help="List file references inside an Agent Vault")
    p_vlt_files.add_argument("vault_id")
    p_vlt_up = vlt_sub.add_parser("upload", help="Upload a bounded local file into a writable Agent Vault")
    p_vlt_up.add_argument("vault_id")
    p_vlt_up.add_argument("path")
    p_vlt_up.add_argument("--content-type", default="application/octet-stream")
    p_vlt_up.add_argument("--max-mb", type=int, default=50)
    p_vlt_del = vlt_sub.add_parser("delete-file", help="Delete a file reference from an Agent Vault")
    p_vlt_del.add_argument("vault_id")
    p_vlt_del.add_argument("file_id")

    # clusters (DAC-17 / FCLI-05)
    p_clu = sub.add_parser("clusters", help="Inspect Dedicated AI Clusters and connect via SSO/OIDC kubeconfig")
    p_clu.add_argument(
        "--for",
        "--owner-org-id",
        dest="act_for_org",
        default=None,
        help="Owner org ID when operating a client's cluster as an approved company (X-Fwdi-Act-For-Org)",
    )
    p_clu.add_argument(
        "--action-request-id",
        dest="action_request_id",
        default=None,
        help="Approved single-use owner agreement request ID for disruptive maintain actions",
    )
    clu_sub = p_clu.add_subparsers(dest="action", required=True)
    clu_sub.add_parser("list", help="List dedicated clusters for the active organization")
    p_clu_get = clu_sub.add_parser("get", help="Inspect a dedicated cluster record and contract metadata")
    p_clu_get.add_argument("cluster_id")
    p_clu_kc = clu_sub.add_parser("kubeconfig", help="Fetch a cluster kubeconfig (defaults to WorkOS SSO)")
    p_clu_kc.add_argument("cluster_id")
    p_clu_kc.add_argument(
        "--auth-mode",
        type=_cluster_auth_mode,
        choices=["workos_oidc", "oikos_oidc", "bearer"],
        metavar="{workos_oidc,forward_oidc,bearer}",
        default="workos_oidc",
    )
    p_clu_kc.add_argument("--out", default=None, help="Optional file path to write kubeconfig (0600)")
    p_clu_conn = clu_sub.add_parser(
        "connect",
        help="Configure local kubectl/Helm access via Forward OIDC, WorkOS SSO, or Google Workspace OIDC",
    )
    p_clu_conn.add_argument("cluster_id")
    p_clu_conn.add_argument(
        "--auth-mode",
        type=_cluster_auth_mode,
        metavar="{workos_oidc,forward_oidc,bearer,google_oidc}",
        choices=["workos_oidc", "oikos_oidc", "bearer", "google_oidc"],
        default="workos_oidc",
    )
    p_clu_conn.add_argument(
        "--out",
        default=None,
        help="Kubeconfig output path (default: ~/.forward/kubeconfigs/<cluster_id>.yaml)",
    )
    p_clu_conn.add_argument("--state-dir", default=None, help="Override ~/.forward state directory")
    p_clu_conn.add_argument(
        "--api-server", default=None, help="Direct Kubernetes API URL (required for google_oidc / direct forward_oidc)"
    )
    p_clu_conn.add_argument("--ca-file", default=None, help="Path to cluster CA PEM file")
    p_clu_conn.add_argument("--ca-data", default=None, help="Base64-encoded cluster CA PEM data")
    p_clu_conn.add_argument("--tls-server-name", default=None, help="Optional TLS SNI override (e.g. for local tunnel)")
    p_clu_conn.add_argument(
        "--oidc-issuer",
        default=None,
        help="OIDC issuer URL (defaults to the issuer for the selected authentication mode)",
    )
    p_clu_conn.add_argument(
        "--oidc-client-id",
        default=None,
        help="OIDC client ID (defaults to fwdi-cli for Forward OIDC)",
    )
    p_clu_conn.add_argument(
        "--oidc-resource",
        default=None,
        help="RFC 8707 resource for direct OIDC with --api-server (defaults to the selected Forward cluster)",
    )
    p_clu_conn.add_argument(
        "--oidc-client-secret-env",
        default=None,
        help="Environment variable holding optional OIDC client secret (never written to kubeconfig)",
    )
    p_clu_conn.add_argument(
        "--impersonate-user",
        default=None,
        help="Embed Kubernetes impersonation (`as: <user>`, e.g. `infra-admin`) so stock kubectl/helm need no flags",
    )
    p_clu_conn.add_argument(
        "--impersonate-group",
        dest="impersonate_groups",
        action="append",
        default=[],
        help="Optional Kubernetes impersonation group (`as-groups:`, repeatable)",
    )
    p_clu_conn.add_argument("--namespace", default=None, help="Default Kubernetes namespace for the generated context")
    p_clu_conn.add_argument("--bastion", default=None, help="Optional SSH bastion host for private API tunneling")
    p_clu_conn.add_argument("--bastion-user", default=None, help="Optional SSH bastion username")
    p_clu_conn.add_argument("--api-vip", default=None, help="Private cluster API VIP behind bastion (e.g. 10.0.0.10)")
    p_clu_conn.add_argument("--local-port", type=int, default=16443, help="Local port for SSH bastion tunnel")
    p_clu_conn.add_argument(
        "--merge-kubeconfig",
        default=None,
        nargs="?",
        const="~/.kube/config",
        help="Atomically merge the fwdi-<cluster> context into a kubeconfig (default: ~/.kube/config)",
    )
    p_clu_conn.add_argument(
        "--use-context",
        action="store_true",
        default=False,
        help="Switch current-context when using --merge-kubeconfig (never switches silently by default)",
    )

    p_clu_exec = clu_sub.add_parser(
        "exec-credential",
        help="Kubernetes client-go ExecCredential plugin (auto-refreshes OIDC tokens & warns on <48h expiry)",
    )
    p_clu_exec.add_argument("cluster_id")
    p_clu_exec.add_argument("--state-dir", default=None, help="Override ~/.forward state directory")

    p_clu_oidc = clu_sub.add_parser(
        "auth-oidc",
        help="Sign in via OIDC PKCE loopback or import an existing token into the 0600 credential cache",
    )
    p_clu_oidc.add_argument("cluster_id")
    p_clu_oidc.add_argument("--state-dir", default=None, help="Override ~/.forward state directory")
    p_clu_oidc.add_argument("--issuer", default=None, help="OIDC issuer URL (defaults to saved cluster metadata)")
    p_clu_oidc.add_argument("--client-id", default=None, help="OIDC client ID (defaults to fwdi-cli for Forward OIDC)")
    p_clu_oidc.add_argument("--resource", default=None, help="Optional RFC 8707 resource URI (urn:forlex:cluster:<id>)")
    p_clu_oidc.add_argument("--client-secret-env", default=None, help="Env var holding optional OIDC client secret")
    p_clu_oidc.add_argument(
        "--no-browser", action="store_true", default=False, help="Print login URL without opening browser"
    )
    p_clu_oidc.add_argument("--timeout", type=float, default=180.0, help="OIDC callback wait timeout in seconds")
    p_clu_oidc.add_argument("--import-token-file", default=None, help="Import an existing JWT token from file")
    p_clu_oidc.add_argument(
        "--import-kubeconfig", default=None, help="Import an existing user token from kubeconfig YAML"
    )

    p_clu_tun = clu_sub.add_parser("tunnel", help="Manage local SSH bastion tunnel to a private cluster Kubernetes API")
    clu_tun_sub = p_clu_tun.add_subparsers(dest="tunnel_action", required=True)
    p_clu_tun_start = clu_tun_sub.add_parser("start", help="Start local SSH port-forward to private API VIP")
    p_clu_tun_start.add_argument("cluster_id")
    p_clu_tun_start.add_argument("--bastion", default=None)
    p_clu_tun_start.add_argument("--bastion-user", default=None)
    p_clu_tun_start.add_argument("--target-host", default=None)
    p_clu_tun_start.add_argument("--target-port", type=int, default=443)
    p_clu_tun_start.add_argument("--local-port", type=int, default=16443)
    p_clu_tun_start.add_argument("--identity-file", default=None)
    p_clu_tun_start.add_argument("--state-dir", default=None)
    p_clu_tun_st = clu_tun_sub.add_parser("status", help="Check local SSH bastion tunnel status")
    p_clu_tun_st.add_argument("cluster_id")
    p_clu_tun_st.add_argument("--state-dir", default=None)
    p_clu_tun_stop = clu_tun_sub.add_parser("stop", help="Stop local SSH bastion tunnel")
    p_clu_tun_stop.add_argument("cluster_id")
    p_clu_tun_stop.add_argument("--state-dir", default=None)

    p_clu_disc = clu_sub.add_parser(
        "disconnect",
        help="Remove ONLY FWDI-managed local kubeconfig entry for a cluster (preserves unrelated contexts)",
    )
    p_clu_disc.add_argument("cluster_id")
    p_clu_disc.add_argument("--kubeconfig-dir", default=None, help="Override FWDI managed kubeconfigs directory")
    p_clu_disc.add_argument("--state-dir", default=None, help="Override ~/.forward state directory")
    p_clu_disc.add_argument(
        "--merged-kubeconfig",
        default=None,
        help="Also prune only the fwdi-<cluster> context from a merged kubeconfig (e.g. ~/.kube/config)",
    )
    p_clu_disc.add_argument(
        "--purge-credentials",
        action="store_true",
        default=False,
        help="Also remove cached local OIDC/token credentials and cluster metadata",
    )

    p_clu_doc = clu_sub.add_parser(
        "doctor",
        help="Diagnose cluster readiness, OIDC auth state, and live local kubeconfig health (secrets redacted)",
    )
    p_clu_doc.add_argument("cluster_id")
    p_clu_doc.add_argument("--kubeconfig-dir", default=None)
    p_clu_doc.add_argument("--kubeconfig", default=None, help="Explicit kubeconfig path to probe in --live mode")
    p_clu_doc.add_argument("--state-dir", default=None, help="Override ~/.forward state directory")
    p_clu_doc.add_argument(
        "--live",
        action="store_true",
        default=False,
        help="Run live client-side DNS, TCP, TLS, JWT expiry, API discovery, RBAC can-i, and identity checks",
    )
    p_clu_doc.add_argument(
        "--local-only",
        action="store_true",
        default=False,
        help="Skip Grid API calls and run live local/kubeconfig diagnostics only (ideal for private/bespoke clusters)",
    )

    p_clu_exp = clu_sub.add_parser(
        "explain",
        help="Translate a Kubernetes/Helm `forward-private-node-*` policy denial into plain-English remediation",
    )
    p_clu_exp.add_argument(
        "error_text",
        nargs="?",
        default="-",
        help="Error string from kubectl/helm, or '-' (default) to read from stdin",
    )
    p_clu_ssh = clu_sub.add_parser("ssh", help="Inspect Private Node SSH connection metadata for a cluster")
    p_clu_ssh.add_argument("cluster_id")
    p_clu_quote = clu_sub.add_parser("quote", help="Request a Dedicated AI Cluster pricing quote")
    p_clu_quote.add_argument("--gpu", dest="accelerator_type", required=True)
    p_clu_quote.add_argument("--gpus", dest="xpu_count", type=int, required=True)
    p_clu_quote.add_argument("--term-months", type=int, default=12)
    p_clu_quote.add_argument("--region", default="us-central1")
    p_clu_quote.add_argument(
        "--isolation-tier",
        choices=["shared_kueue", "dedicated_cluster", "isolated_sovereign_psc_cmek"],
        default="dedicated_cluster",
    )
    p_clu_val = clu_sub.add_parser("validation", help="Inspect cluster validation runs")
    clu_val_sub = p_clu_val.add_subparsers(dest="validation_action", required=True)
    p_clu_val_ls = clu_val_sub.add_parser("list", help="List validation runs for a cluster")
    p_clu_val_ls.add_argument("cluster_id")
    p_clu_logs = clu_sub.add_parser("logs", help="Inspect cluster control-plane provisioning logs")
    p_clu_logs.add_argument("cluster_id")
    p_clu_helm = clu_sub.add_parser(
        "helm",
        help="Helm chart compatibility preflight, audited Plane 2B post-renderer, and safe live install/upgrade",
    )
    clu_helm_sub = p_clu_helm.add_subparsers(dest="helm_action", required=True)
    for helm_verb in ("preflight", "check"):
        p_clu_helm_pre = clu_helm_sub.add_parser(
            helm_verb,
            help="Analyze rendered YAML/JSON manifests (`helm template`) against Plane 2B tenant boundaries",
        )
        p_clu_helm_pre.add_argument("manifest_path", help="Path to rendered manifests file, or '-' for stdin")
        p_clu_helm_pre.add_argument(
            "--cluster", dest="cluster_id", default=None, help="Optional cluster ID for live CRD discovery"
        )
        p_clu_helm_pre.add_argument("--kubeconfig", default=None, help="Optional kubeconfig path for live CRD check")
        p_clu_helm_pre.add_argument(
            "--suggest-values",
            action="store_true",
            default=False,
            help="Synthesize a safe Plane 2B values YAML override diff for any detected findings",
        )
        p_clu_helm_pre.add_argument(
            "--namespace", default="workloads", help="Target tenant namespace for values suggestions"
        )
        p_clu_helm_pre.add_argument(
            "--node-access-level",
            choices=["managed_no_ssh", "unprivileged_ssh", "node_admin_root"],
            default="managed_no_ssh",
        )
        p_clu_helm_pre.add_argument(
            "--require-approved-shape",
            action="store_true",
            default=False,
            help="Require explicit node-restriction.kubernetes.io/approved-shape selector (when MAP is disabled)",
        )
        p_clu_helm_pre.add_argument(
            "--strict",
            action="store_true",
            default=False,
            help="Return non-zero exit status if verdict is not 'compatible'",
        )

    p_clu_helm_pr = clu_helm_sub.add_parser(
        "post-renderer",
        help="Deterministic, audited Plane 2B Helm --post-renderer (reads rendered YAML from stdin, outputs YAML)",
    )
    p_clu_helm_pr.add_argument("--profile", choices=list(VALID_ADAPTATION_PROFILES), required=True)
    p_clu_helm_pr.add_argument("--input", dest="input_path", default="-", help="Input YAML file or '-' for stdin")
    p_clu_helm_pr.add_argument(
        "--dry-run-diff",
        action="store_true",
        default=False,
        help="Emit structured JSON summary of stripped/narrowed rules instead of raw adapted YAML",
    )
    p_clu_helm_pr.add_argument("--audit-file", default=None, help="Optional path to write JSON audit receipt")

    for live_verb in ("install", "upgrade"):
        p_clu_helm_live = clu_helm_sub.add_parser(
            live_verb,
            help="Preflight, optionally adapt with explicit --adapt consent, server-dry-run, and run stock Helm",
        )
        p_clu_helm_live.add_argument("release", help="Helm release name")
        p_clu_helm_live.add_argument("chart", help="Chart reference (e.g. tailscale/tailscale-operator or oci://...)")
        p_clu_helm_live.add_argument("-n", "--namespace", default=None)
        p_clu_helm_live.add_argument("--create-namespace", action="store_true", default=False)
        p_clu_helm_live.add_argument("--version", dest="chart_version", default=None)
        p_clu_helm_live.add_argument("-f", "--values", dest="values_files", action="append", default=[])
        p_clu_helm_live.add_argument("--set", dest="set_values", action="append", default=[])
        p_clu_helm_live.add_argument("--kubeconfig", default=None)
        p_clu_helm_live.add_argument("--kube-context", default=None)
        p_clu_helm_live.add_argument("--kube-as-user", default=None)
        p_clu_helm_live.add_argument(
            "--node-access-level",
            choices=["managed_no_ssh", "unprivileged_ssh", "node_admin_root"],
            default="managed_no_ssh",
        )
        p_clu_helm_live.add_argument(
            "--adapt",
            choices=["auto", *VALID_ADAPTATION_PROFILES],
            default=None,
            help="Explicitly opt into a built-in audited Plane 2B post-renderer profile (never applied silently)",
        )
        p_clu_helm_live.add_argument("--dry-run", action="store_true", default=False)
        p_clu_helm_live.add_argument("--skip-server-dry-run", action="store_true", default=False)
        p_clu_helm_live.add_argument("--wait", action="store_true", default=False)
        p_clu_helm_live.add_argument("--timeout", default=None)
    p_clu_addons = clu_sub.add_parser(
        "addons", help="Manage digest-pinned platform-managed Plane 2B add-ons & CRD prerequisites (DAC-22)"
    )
    clu_addons_sub = p_clu_addons.add_subparsers(dest="addons_action", required=True)
    p_ad_ls = clu_addons_sub.add_parser("list", help="List digest-pinned platform-managed add-ons and installed state")
    p_ad_ls.add_argument(
        "--cluster",
        dest="cluster_id",
        default=None,
        help="Optional cluster ID to query authoritative catalog digests and installed state from Grid API",
    )
    for addon_verb in ("preview", "enable", "upgrade", "rollback", "disable"):
        p_ad_v = clu_addons_sub.add_parser(
            addon_verb,
            help=f"{addon_verb.capitalize()} a digest-pinned Plane 2B managed add-on (DAC-22)",
        )
        p_ad_v.add_argument(
            "addon_name",
            help="Managed add-on name (kuberay-crds|kuberay, jobset, kueue, external-secrets|eso, tailscale-operator)",
        )
        p_ad_v.add_argument("--cluster", dest="cluster_id", default=None, help="Target Dedicated AI Cluster ID")
        p_ad_v.add_argument("--version", "--target-version", dest="target_version", default=None)
        p_ad_v.add_argument(
            "--values",
            dest="addon_values",
            default=None,
            help="Optional constrained values file path or inline JSON/YAML mapping",
        )
        p_ad_v.add_argument(
            "--set",
            dest="addon_set",
            action="append",
            default=[],
            help="Optional constrained key=value override (hostile keys fail closed)",
        )
        p_ad_v.add_argument(
            "--active-dependent-cr-count",
            type=int,
            default=0,
            help="Observed active tenant custom resource count for rollback/disable safety checks",
        )
        p_ad_v.add_argument(
            "--allow-compatible-rollback",
            action="store_true",
            default=False,
            help="Attest schema compatibility when rolling back with active dependent CRs",
        )
        p_ad_v.add_argument(
            "--dry-run",
            action="store_true",
            default=False,
            help="Force local non-mutating preview without contacting Grid API (preview only)",
        )
        p_ad_v.add_argument(
            "--follow",
            action="store_true",
            default=False,
            help="Poll the control-plane operation until it reaches a terminal state",
        )
        p_ad_v.add_argument("--poll-interval", type=float, default=2.0)
        p_ad_v.add_argument("--timeout", type=float, default=300.0)
        p_ad_v.add_argument("--kubeconfig", default=None)

    p_clu_health = clu_sub.add_parser(
        "health", help="Inspect cluster control-plane observability, provisioning, and live health"
    )
    p_clu_health.add_argument("cluster_id")
    p_clu_health.add_argument("--live", action="store_true", default=False)
    p_clu_health.add_argument("--kubeconfig", default=None)
    p_clu_health.add_argument("--state-dir", default=None)
    p_clu_health.add_argument("--kubeconfig-dir", default=None)

    p_clu_evt = clu_sub.add_parser(
        "events", help="Inspect redacted cluster provisioning logs and live Warning/admission events"
    )
    p_clu_evt.add_argument("cluster_id")
    p_clu_evt.add_argument("--live", action="store_true", default=False)
    p_clu_evt.add_argument("--namespace", default=None)
    p_clu_evt.add_argument("--kubeconfig", default=None)

    p_clu_sla = clu_sub.add_parser(
        "sla", help="Inspect cluster contract-delivery snapshot and SLA drift reconciliation (DAC-08)"
    )
    p_clu_sla.add_argument("cluster_id")
    p_clu_sla.add_argument("--environment", default=None)

    p_clu_mnt = clu_sub.add_parser(
        "maintenance", help="Inspect upgrade paths, maintenance policy, and schedule approvals (DAC-07)"
    )
    clu_mnt_sub = p_clu_mnt.add_subparsers(dest="maintenance_action", required=True)
    p_mnt_ls = clu_mnt_sub.add_parser("list", help="List available Kubernetes/vCluster upgrade paths for a cluster")
    p_mnt_ls.add_argument("cluster_id")
    p_mnt_ls.add_argument("--track", choices=["lts", "latest"], default=None)
    p_mnt_ls.add_argument("--disruption-mode", default=None)
    p_mnt_show = clu_mnt_sub.add_parser("show", help="Inspect status of a cluster upgrade/maintenance operation")
    p_mnt_show.add_argument("cluster_id")
    p_mnt_show.add_argument("operation_id")
    p_mnt_app = clu_mnt_sub.add_parser("approve", help="Approve and trigger an eligible cluster control-plane upgrade")
    p_mnt_app.add_argument("cluster_id")
    p_mnt_app.add_argument("--track", choices=["lts", "latest"], default=None)
    p_mnt_app.add_argument("--target-k8s-version", default=None)
    p_mnt_app.add_argument("--target-vcluster-version", default=None)
    p_mnt_app.add_argument("--disruption-mode", default=None)
    p_mnt_app.add_argument(
        "--confirm", action="store_true", default=False, help="Confirm human approval before dispatching upgrade"
    )
    p_mnt_res = clu_mnt_sub.add_parser(
        "reschedule", help="Update recurring UTC maintenance window or GPU upgrade freeze"
    )
    p_mnt_res.add_argument("cluster_id")
    p_mnt_res.add_argument("--freeze-days", type=int, default=None)
    p_mnt_res.add_argument(
        "--exclusion-scope", choices=["NO_MINOR_OR_NODE_UPGRADES", "NO_MINOR_UPGRADES", "NO_UPGRADES"], default=None
    )
    p_mnt_res.add_argument("--window-start", default=None, help="UTC recurring window start (e.g. 02:00Z)")
    p_mnt_res.add_argument("--window-end", default=None, help="UTC recurring window end (e.g. 06:00Z)")
    p_mnt_res.add_argument("--recurrence", default=None)
    p_mnt_res.add_argument("--reason", default=None)
    p_mnt_rb = clu_mnt_sub.add_parser(
        "rollback", help="Roll back a cluster vCluster upgrade to its pre-upgrade snapshot"
    )
    p_mnt_rb.add_argument("cluster_id")
    p_mnt_rb.add_argument("upgrade_id")
    p_mnt_rb.add_argument("--confirm", action="store_true", default=False)

    p_clu_acc = clu_sub.add_parser(
        "access", help="Two-tier reseller & namespace-scoped OIDC cluster delegation (FCLI-16 / DAC-07)"
    )
    clu_acc_sub = p_clu_acc.add_subparsers(dest="access_action", required=True)
    p_acc_inv = clu_acc_sub.add_parser(
        "invite", help="Delegate namespace-scoped OIDC access without org-admin or static kubeconfigs"
    )
    p_acc_inv.add_argument("cluster_id")
    p_acc_inv.add_argument("--subject", required=True, help="OIDC user email or group claim")
    p_acc_inv.add_argument("--subject-kind", choices=["User", "Group"], default="User")
    p_acc_inv.add_argument("-n", "--namespace", required=True, help="Non-system tenant namespace")
    p_acc_inv.add_argument(
        "--role", default="developer", help=f"Namespace role ({', '.join(sorted(ALLOWED_NAMESPACE_ROLES))})"
    )
    p_acc_inv.add_argument(
        "--tier", choices=["direct_customer", "reseller_managed", "end_customer_scoped"], default="direct_customer"
    )
    p_acc_inv.add_argument("--child-org-id", default=None)
    p_acc_inv.add_argument(
        "--child-delegation-envelope",
        default=None,
        help="Optional signed Mode 2B child delegation envelope for reseller verification",
    )
    p_acc_inv.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Preview namespace-scoped Role/RoleBinding manifests locally without mutating control-plane or disk state",
    )
    p_acc_inv.add_argument(
        "--offline-break-glass",
        action="store_true",
        default=False,
        help="Explicit opt-in for offline break-glass local ledger/kubectl diagnostics (never used by default)",
    )
    p_acc_inv.add_argument("--apply", dest="apply_live", action="store_true", default=False)
    p_acc_inv.add_argument("--kubeconfig", default=None)
    p_acc_inv.add_argument("--state-dir", default=None)
    p_acc_ls = clu_acc_sub.add_parser("list", help="List authoritative namespace-scoped cluster delegations")
    p_acc_ls.add_argument("cluster_id")
    p_acc_ls.add_argument("--child-org-id", default=None)
    p_acc_ls.add_argument("-n", "--namespace", default=None)
    p_acc_ls.add_argument("--include-revoked", action="store_true", default=False)
    p_acc_ls.add_argument("--offline-break-glass", action="store_true", default=False)
    p_acc_ls.add_argument("--state-dir", default=None)
    p_acc_rev = clu_acc_sub.add_parser("revoke", help="Revoke an authoritative namespace-scoped cluster delegation")
    p_acc_rev.add_argument("cluster_id")
    p_acc_rev.add_argument("delegation_id")
    p_acc_rev.add_argument("--child-org-id", default=None)
    p_acc_rev.add_argument("--offline-break-glass", action="store_true", default=False)
    p_acc_rev.add_argument("--apply", dest="apply_live", action="store_true", default=False)
    p_acc_rev.add_argument("--kubeconfig", default=None)
    p_acc_rev.add_argument("--state-dir", default=None)
    p_acc_vw = clu_acc_sub.add_parser("viewers", help="Manage cluster Grafana observability viewers")
    acc_vw_sub = p_acc_vw.add_subparsers(dest="viewers_action", required=True)
    p_vw_ls = acc_vw_sub.add_parser("list", help="List authorized Grafana viewers for a cluster")
    p_vw_ls.add_argument("cluster_id")
    p_vw_mem = acc_vw_sub.add_parser("members", help="List eligible organization members for Grafana viewer access")
    p_vw_mem.add_argument("cluster_id")
    p_vw_gr = acc_vw_sub.add_parser("grant", help="Grant Grafana viewer access to a user ID")
    p_vw_gr.add_argument("cluster_id")
    p_vw_gr.add_argument("viewer_id")
    p_vw_rv = acc_vw_sub.add_parser("revoke", help="Revoke Grafana viewer access from a user ID")
    p_vw_rv.add_argument("cluster_id")
    p_vw_rv.add_argument("viewer_id")

    # Owner-approved company access (`RSL-03` / `ENG-10184`)
    p_acc_co = clu_acc_sub.add_parser(
        "companies",
        help="Approve, review, and remove external company access to a cluster (owner-approved)",
    )
    acc_co_sub = p_acc_co.add_subparsers(dest="company_action", required=True)
    p_co_ls = acc_co_sub.add_parser("list", help="List company approvals on a cluster")
    p_co_ls.add_argument("cluster_id")
    p_co_ls.add_argument("--include-inactive", action="store_true", default=False)
    p_co_ap = acc_co_sub.add_parser("approve", help="Approve another company to access a cluster you own")
    p_co_ap.add_argument("cluster_id")
    p_co_ap.add_argument("--org-id", dest="approved_org_id", required=True)
    p_co_ap.add_argument("--level", dest="access_level", choices=["view", "operate", "maintain"], default="view")
    p_co_ap.add_argument("--scope", dest="scope_kind", choices=["namespaces", "cluster"], default="namespaces")
    p_co_ap.add_argument("-n", "--namespace", dest="allowed_namespaces", action="append", default=[])
    p_co_ap.add_argument("--expires-at", required=True, help="ISO-8601 expiry timestamp (e.g. 2027-06-01T00:00:00Z)")
    p_co_ap.add_argument(
        "--acknowledge-shell-data-access",
        action="store_true",
        default=False,
        help="Required for operate/maintain: acknowledge that a shell can read workload data",
    )
    p_co_ap.add_argument(
        "--allow-service-accounts",
        action="store_true",
        default=False,
        help="Permit service accounts from the approved company at view or operate level (never maintain)",
    )
    p_co_rv = acc_co_sub.add_parser("revoke", help="Revoke or surrender a company cluster approval")
    p_co_rv.add_argument("cluster_id")
    p_co_rv.add_argument("approval_id")
    p_co_rv.add_argument("--reason", default="")
    p_co_am = acc_co_sub.add_parser("add-member", help="Assign one of your company's users to an active approval")
    p_co_am.add_argument("cluster_id")
    p_co_am.add_argument("approval_id")
    p_co_am.add_argument("--user-id", default=None)
    p_co_am.add_argument("--email", dest="user_email", default=None)
    p_co_am.add_argument("--name", dest="display_name", default=None)
    p_co_am.add_argument(
        "--principal-type",
        dest="principal_type",
        choices=["user", "service_account"],
        default="user",
        help="Principal type ('user' or 'service_account' when owner enabled allowServiceAccounts)",
    )
    p_co_rm = acc_co_sub.add_parser("remove-member", help="Remove a named user from a company approval")
    p_co_rm.add_argument("cluster_id")
    p_co_rm.add_argument("approval_id")
    p_co_rm.add_argument("member_user_id")

    # Shared clusters & non-admin OIDC connection details (`RSL-03` / `FCLI-41d`)
    p_clu_sh = clu_sub.add_parser("shared", help="List clusters shared with your organization ('Shared with us')")
    p_clu_sh.add_argument("--assigned-to-me", action="store_true", default=False)
    p_clu_ci = clu_sub.add_parser(
        "connection-info",
        help="Fetch secret-free OIDC connection details for a cluster without org-admin rights",
    )
    p_clu_ci.add_argument("cluster_id")
    p_clu_ci.add_argument(
        "--for",
        "--owner-org-id",
        dest="connection_owner_org_id",
        default=None,
        help="Explicit cluster owner organization ID when multiple owners share the same cluster ID",
    )

    # Canonical FCLI-41a Cluster Action Authority catalog, FCLI-41c action requests & maintenance windows
    clu_sub.add_parser(
        "action-authority",
        help="Fetch the canonical FCLI-41a cluster action authority table shared by server, CLI, SDKs, and Console",
    )

    p_clu_req = clu_sub.add_parser(
        "requests",
        help="Manage single-use owner agreements for disruptive cluster actions (FCLI-41c)",
    )
    clu_req_sub = p_clu_req.add_subparsers(dest="request_action", required=True)
    p_req_ls = clu_req_sub.add_parser("list", help="List disruptive action requests for a cluster")
    p_req_ls.add_argument("cluster_id")
    p_req_ls.add_argument("--status", default=None)
    p_req_get = clu_req_sub.add_parser("get", help="Fetch one disruptive action request")
    p_req_get.add_argument("cluster_id")
    p_req_get.add_argument("request_id")
    p_req_cr = clu_req_sub.add_parser("create", help="Request owner agreement before a disruptive maintain action")
    p_req_cr.add_argument("cluster_id")
    p_req_cr.add_argument(
        "--for",
        "--owner-org-id",
        dest="req_owner_org_id",
        default=None,
        help="Cluster owner organization ID",
    )
    p_req_cr.add_argument(
        "--action",
        dest="disruptive_action",
        choices=["checkpoint_drain", "reboot", "replacement", "restoration", "upgrade", "maintenance"],
        required=True,
    )
    p_req_cr.add_argument("--summary", required=True)
    p_req_cr.add_argument("--reason", required=True)
    p_req_cr.add_argument("--machine-id", dest="machine_ids", action="append", default=[])
    p_req_cr.add_argument("--operation-id", default="")
    p_req_cr.add_argument("--window-start", default=None)
    p_req_cr.add_argument("--window-end", default=None)
    p_req_cr.add_argument("--expires-at", default=None)
    p_req_cr.add_argument("--wait", action="store_true", default=False, help="Poll until owner approves or refuses")
    p_req_cr.add_argument("--timeout-seconds", type=int, default=300)
    p_req_ap = clu_req_sub.add_parser("approve", help="Approve a disruptive action request (human cluster owner/admin)")
    p_req_ap.add_argument("cluster_id")
    p_req_ap.add_argument("request_id")
    p_req_ap.add_argument("--note", dest="decision_note", default=None)
    p_req_rf = clu_req_sub.add_parser("refuse", help="Refuse a disruptive action request (human cluster owner/admin)")
    p_req_rf.add_argument("cluster_id")
    p_req_rf.add_argument("request_id")
    p_req_rf.add_argument("--note", dest="decision_note", default=None)

    p_clu_mw = clu_sub.add_parser(
        "maintenance-windows",
        help="Manage pre-agreed cluster maintenance windows for approved companies (FCLI-41c)",
    )
    clu_mw_sub = p_clu_mw.add_subparsers(dest="mw_action", required=True)
    p_mw_ls = clu_mw_sub.add_parser("list", help="List maintenance windows for a cluster")
    p_mw_ls.add_argument("cluster_id")
    p_mw_ls.add_argument("--include-inactive", action="store_true", default=False)
    p_mw_cr = clu_mw_sub.add_parser("create", help="Create a bounded maintenance window (human cluster owner/admin)")
    p_mw_cr.add_argument("cluster_id")
    p_mw_cr.add_argument("--org-id", dest="approved_org_id", required=True)
    p_mw_cr.add_argument(
        "--action",
        dest="allowed_actions",
        action="append",
        choices=["checkpoint_drain", "reboot", "replacement", "restoration", "upgrade", "maintenance"],
        required=True,
    )
    p_mw_cr.add_argument("--machine-id", dest="allowed_machine_ids", action="append", default=[])
    p_mw_cr.add_argument("--starts-at", required=True)
    p_mw_cr.add_argument("--ends-at", required=True)
    p_mw_cr.add_argument("--reason", default="")
    p_mw_rv = clu_mw_sub.add_parser("revoke", help="Immediately revoke an active maintenance window")
    p_mw_rv.add_argument("cluster_id")
    p_mw_rv.add_argument("window_id")

    # GPU hardware fault incident ledger, L2 drain approval, and remediation policy (DAC-23/25 / ENG-9379)
    p_clu_hf = clu_sub.add_parser(
        "hardware-faults",
        help="List GPU hardware fault incidents for a Dedicated AI Cluster (DAC-23)",
    )
    p_clu_hf.add_argument("cluster_id", help="Dedicated AI Cluster ID")
    p_clu_hf.add_argument(
        "--status",
        default=None,
        help="Optional incident status filter (e.g. open, quarantined, awaiting_drain_approval, resolved)",
    )
    p_clu_hf.add_argument(
        "--limit",
        type=int,
        default=50,
        help="Maximum number of incidents to return (default: 50)",
    )
    _add_connection_override_flags(p_clu_hf)

    p_clu_ad = clu_sub.add_parser(
        "approve-drain",
        help="Record Level-2 customer drain approval for a GPU hardware fault incident (DAC-23/25)",
    )
    p_clu_ad.add_argument("cluster_id", help="Dedicated AI Cluster ID")
    p_clu_ad.add_argument("incident_id", help="Hardware fault incident ID")
    p_clu_ad.add_argument(
        "--boot-id",
        dest="boot_id",
        required=True,
        help="Observed node boot ID binding drain approval to the current boot epoch",
    )
    p_clu_ad.add_argument(
        "--reason",
        default="",
        help="Optional audit reason for approving node drain",
    )
    _add_connection_override_flags(p_clu_ad)

    p_clu_rp = clu_sub.add_parser(
        "remediation-policy",
        help="Inspect (GET) or update (PUT with --mode) cluster automated remediation policy (DAC-23/25)",
    )
    p_clu_rp.add_argument("cluster_id", help="Dedicated AI Cluster ID")
    p_clu_rp.add_argument(
        "--mode",
        choices=list(VALID_REMEDIATION_MODES),
        default=None,
        help="Target remediation mode; omit to inspect current policy (GET), supply to update (PUT)",
    )
    p_clu_rp.add_argument(
        "--opt-in-receipt",
        dest="customer_opt_in_receipt_id",
        default=None,
        help="Customer opt-in receipt ID required when leaving notify_only on protected clusters",
    )
    p_clu_rp.add_argument(
        "--fleet-circuit-breaker-pct",
        dest="fleet_circuit_breaker_pct",
        type=float,
        default=None,
        help="Maximum affected fleet percentage before pausing automated remediation (default: 20.0)",
    )
    p_clu_rp.add_argument(
        "--repeat-fault-window-hours",
        dest="repeat_fault_window_hours",
        type=int,
        default=None,
        help="Lookback window in hours for repeat hardware fault escalation (default: 72)",
    )
    p_clu_rp.add_argument(
        "--repeat-fault-max-count",
        dest="repeat_fault_max_count",
        type=int,
        default=None,
        help="Maximum faults within the repeat window before human RMA escalation (default: 2)",
    )
    p_clu_rp.add_argument(
        "--idle-grace-seconds",
        dest="idle_grace_seconds",
        type=int,
        default=None,
        help="Seconds a quarantined node must remain idle before rebooting (default: 60)",
    )
    _add_connection_override_flags(p_clu_rp)

    # files (FCLI-06)
    p_files = sub.add_parser("files", help="Manage scoped files for batch inference and training inputs")
    files_sub = p_files.add_subparsers(dest="action", required=True)
    p_files_up = files_sub.add_parser("upload", help="Upload a local file (e.g. JSONL batch input)")
    p_files_up.add_argument("path")
    p_files_up.add_argument("--purpose", default="batch")
    p_files_ls = files_sub.add_parser("list", help="List uploaded files")
    p_files_ls.add_argument("--purpose", default=None)
    p_files_get = files_sub.add_parser("get", help="Inspect file metadata")
    p_files_get.add_argument("file_id")
    p_files_dl = files_sub.add_parser("download", help="Download file bytes to a deterministic local path")
    p_files_dl.add_argument("file_id")
    p_files_dl.add_argument("--out", required=True)
    p_files_del = files_sub.add_parser("delete", help="Delete an uploaded file")
    p_files_del.add_argument("file_id")

    # batch (FCLI-06)
    p_batch = sub.add_parser("batch", help="Submit, monitor, cancel, and retrieve file-backed batch inference jobs")
    batch_sub = p_batch.add_subparsers(dest="action", required=True)
    p_batch_sub = batch_sub.add_parser("submit", help="Submit a file-backed batch inference job")
    p_batch_sub.add_argument("--input-file", required=True)
    p_batch_sub.add_argument("--endpoint", default="/v1/chat/completions")
    p_batch_sub.add_argument("--completion-window", default="24h")
    p_batch_sub.add_argument("--follow", action="store_true", default=False)
    p_batch_sub.add_argument("--poll-interval", type=float, default=2.0)
    p_batch_sub.add_argument("--timeout", type=float, default=600.0)
    batch_sub.add_parser("list", help="List batch inference jobs")
    p_batch_get = batch_sub.add_parser("get", help="Inspect a batch inference job")
    p_batch_get.add_argument("batch_id")
    p_batch_wait = batch_sub.add_parser("wait", help="Poll a batch inference job until terminal completion")
    p_batch_wait.add_argument("batch_id")
    p_batch_wait.add_argument("--poll-interval", type=float, default=2.0)
    p_batch_wait.add_argument("--timeout", type=float, default=600.0)
    p_batch_can = batch_sub.add_parser("cancel", help="Cancel a running batch inference job")
    p_batch_can.add_argument("batch_id")

    # deployments (FCLI-06)
    p_dep = sub.add_parser("deployments", help="Manage dedicated inference deployments")
    dep_sub = p_dep.add_subparsers(dest="action", required=True)
    dep_sub.add_parser("list", help="List dedicated inference deployments")
    p_dep_get = dep_sub.add_parser("get", help="Inspect a dedicated inference deployment")
    p_dep_get.add_argument("deployment_id")
    p_dep_cr = dep_sub.add_parser("create", help="Create a dedicated inference deployment")
    p_dep_cr.add_argument("--name", required=True)
    p_dep_cr.add_argument("--model", required=True)
    p_dep_cr.add_argument(
        "--tier",
        choices=["serverless", "reserved", "private"],
        default="reserved",
        help="Deployment tier required by Grid API (default: reserved)",
    )
    p_dep_cr.add_argument("--gpu-count", type=int, default=1)
    p_dep_cr.add_argument(
        "--replicas", type=int, default=None, help="Fixed replica count (sets minReplicas=maxReplicas)"
    )
    p_dep_cr.add_argument("--min-replicas", type=int, default=None)
    p_dep_cr.add_argument("--max-replicas", type=int, default=None)
    p_dep_cr.add_argument("--node-pool", default=None, help="Required when --tier=private")
    p_dep_cr.add_argument("--cluster-id", default=None)
    p_dep_cr.add_argument("--region", default="us-central1")
    p_dep_rec = dep_sub.add_parser("reconcile", help="Trigger reconciliation for a dedicated inference deployment")
    p_dep_rec.add_argument("deployment_id")
    p_dep_del = dep_sub.add_parser("delete", help="Delete a dedicated inference deployment")
    p_dep_del.add_argument("deployment_id")

    # templates & apps (FCLI-11)
    p_tpl = sub.add_parser("templates", help="Discover and dry-run versioned Agent templates")
    tpl_sub = p_tpl.add_subparsers(dest="action", required=True)
    tpl_sub.add_parser("list", help="List available Agent templates")
    p_tpl_dry = tpl_sub.add_parser("dry-run", help="Dry-run an Agent template before installation")
    p_tpl_dry.add_argument("template_id")

    p_apps = sub.add_parser("apps", help="Operate hosted Agent applications and HITL approval queues")
    apps_sub = p_apps.add_subparsers(dest="action", required=True)
    apps_sub.add_parser("list", help="List hosted Agent applications")
    p_apps_get = apps_sub.add_parser("get", help="Inspect a hosted Agent application")
    p_apps_get.add_argument("slug")
    p_apps_apr = apps_sub.add_parser("approvals", help="List pending HITL approvals for a hosted app")
    p_apps_apr.add_argument("slug")
    p_apps_dec = apps_sub.add_parser("decide", help="Approve or reject a hosted app HITL approval")
    p_apps_dec.add_argument("slug")
    p_apps_dec.add_argument("approval_id")
    p_apps_dec.add_argument("--decision", choices=["approve", "reject"], required=True)
    p_apps_dec.add_argument("--note", default=None)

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
    p_sbx = sub.add_parser("sandbox", help="Manage Forward Sandboxes within your workspace's runtime limits")
    sbx_sub = p_sbx.add_subparsers(dest="action", required=True)
    sbx_sub.add_parser("list", help="List sandboxes")
    p_sbx_create = sbx_sub.add_parser("create", help="Create a sandbox")
    p_sbx_create.add_argument("image_pos", nargs="?", default=None, help="Optional positional OCI image reference")
    p_sbx_create.add_argument("--name", default=None)
    p_sbx_create.add_argument("--image", dest="image_opt", default=None)
    p_sbx_create.add_argument("--vcpus", "--cpu", dest="vcpus", type=int, default=2)
    p_sbx_create.add_argument("--memory-gib", "--mem", dest="memory_gib", default="4")
    p_sbx_create.add_argument("--disk-gib", "--disk", dest="disk_gib", default="20")
    p_sbx_create.add_argument("--tag", dest="tags", action="append", default=[])
    p_sbx_create.add_argument("--gpu-type", default=None)
    p_sbx_create.add_argument("--gpu-count", type=int, default=0)
    p_sbx_exec = sbx_sub.add_parser("exec", help="Execute a command inside a sandbox")
    p_sbx_exec.add_argument("sandbox_id")
    p_sbx_exec.add_argument("cmd", nargs="+", help="Command to execute (optionally after --)")
    p_sbx_exec.add_argument("--workdir", default="/workspace")
    p_sbx_ssh = sbx_sub.add_parser(
        "ssh",
        help="Mint a short-lived SSH token, retrieve SSH connection details, or run a remote command on a sandbox",
    )
    p_sbx_ssh.add_argument("sandbox_id")
    p_sbx_ssh.add_argument("--cmd", default=None, help="Optional command to execute over the sandbox control channel")
    p_sbx_ssh.add_argument(
        "--allow-cidr",
        dest="allow_cidrs",
        action="append",
        default=[],
        help="Allowed client CIDR for SSH access (repeatable, for example `203.0.113.7/32`)",
    )
    p_sbx_ssh.add_argument(
        "--allow-my-ip",
        action="store_true",
        default=False,
        help="Resolve caller's IP as a `/32` CIDR (or `/128` for IPv6) for the SSH allowlist",
    )
    p_sbx_ssh.add_argument(
        "--my-ip",
        default=None,
        help="Explicit caller IP converted to `/32` CIDR for SSH allowlist (implies `--allow-my-ip`)",
    )
    p_sbx_ssh.add_argument("--ssh-key", default=None, help="Optional SSH public key string or `.pub` file path")
    p_sbx_ssh.add_argument("--ttl", type=int, default=300, help="Short-lived SSH certificate TTL in seconds")
    p_sbx_ssh.add_argument(
        "--print-command",
        action="store_true",
        default=False,
        help="Return ready-to-run `ssh` command without opening an interactive session",
    )
    for op in ("pause", "resume", "checkpoint", "terminate"):
        p_op = sbx_sub.add_parser(op, help=f"{op.capitalize()} a sandbox")
        p_op.add_argument("sandbox_id")
    p_sbx_snap = sbx_sub.add_parser("snapshot", help="Snapshot a sandbox on a supported runtime")
    p_sbx_snap.add_argument("sandbox_id")
    p_sbx_snap.add_argument("--name", default=None, help="Optional snapshot label")
    p_sbx_fork = sbx_sub.add_parser("fork", help="Fork a sandbox (live memory requires a compatible runtime)")
    p_sbx_fork.add_argument("sandbox_id")
    p_sbx_fork.add_argument("--count", type=int, default=1)
    p_sbx_fork.add_argument("--with-memory", action="store_true", default=True)
    p_sbx_fork.add_argument("--no-memory", action="store_true")
    p_sbx_fork.add_argument("--name", default=None)
    p_sbx_fork.add_argument("--prefix", default=None, help="Prefix for forked sandbox names")
    p_sbx_upg = sbx_sub.add_parser("upgrade-openshell", help="Upgrade sandbox to Dedicated OpenShell")
    p_sbx_upg.add_argument("sandbox_id")
    p_sbx_upg.add_argument(
        "--tier",
        choices=["dedicated_openshell_c4", "dedicated_openshell_c4a", "dedicated_openshell_n4a"],
        default="dedicated_openshell_c4a",
    )
    p_sbx_net_grp = sbx_sub.add_parser("network", help="Manage Private Sandbox Networks (.sandbox.internal)")
    sbx_net_sub = p_sbx_net_grp.add_subparsers(dest="network_action", required=True)
    sbx_net_sub.add_parser("list", help="List Private Sandbox Networks")
    p_sbx_net_create = sbx_net_sub.add_parser("create", help="Create a Private Sandbox Network")
    p_sbx_net_create.add_argument("name_pos", nargs="?", default=None)
    p_sbx_net_create.add_argument("--name", dest="name_opt", default=None)
    p_sbx_net_create.add_argument("--rule", dest="rules", action="append", default=[])
    p_sbx_net = sbx_sub.add_parser("network-create", help="Create a Private Sandbox Network (.sandbox.internal)")
    p_sbx_net.add_argument("--name", required=True)
    p_sbx_net.add_argument("--rule", dest="rules", action="append", default=[])
    p_sbx_tun = sbx_sub.add_parser("tunnel-create", help="Expose a sandbox port over Forward Tunnel")
    p_sbx_tun.add_argument("sandbox_id")
    p_sbx_tun.add_argument("--port", type=int, required=True)

    # tunnel (top-level convenience alias documented in /docs/forward-cli)
    p_tun = sub.add_parser("tunnel", help="Manage authenticated Forward Tunnels")
    tun_sub = p_tun.add_subparsers(dest="action", required=True)
    p_tun_start = tun_sub.add_parser("start", help="Expose a sandbox port over Forward Tunnel")
    p_tun_start.add_argument("--sandbox", required=True, dest="sandbox_id")
    p_tun_start.add_argument("--port", type=int, required=True)
    p_tun_start.add_argument("--auth", choices=["org", "bearer", "none"], default="org")
    p_tun_start.add_argument("--no-auth", action="store_true")
    p_tun_ls = tun_sub.add_parser("list", help="List active tunnels for a sandbox")
    p_tun_ls.add_argument("--sandbox", required=True, dest="sandbox_id")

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
    p_env_reg.add_argument("--digest", required=True, help="Content or manifest digest (sha256:...)")
    p_env_reg.add_argument("--description", default="Custom verifier environment")
    p_env_push = env_sub.add_parser(
        "push",
        help="Hash a local environment directory (sha256) and register its tasks in Environments Hub",
    )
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
    p_eval_run = eval_sub.add_parser(
        "run",
        help="Run a single-turn hosted evaluation (resubmit if interrupted; $0 sandbox fee on Forward Inference)",
    )
    p_eval_run.add_argument("env_pos", nargs="?", default=None, help="Optional positional environment slug")
    p_eval_run.add_argument("--env", dest="env_opt", default=None, help="Environment slug")
    p_eval_run.add_argument("--model", required=True)
    p_eval_run.add_argument("--seeds", type=int, default=3)
    p_eval_run.add_argument("--max-tasks", type=int, help="Maximum tasks per seed (1–2000; service default: 50)")
    p_eval_run.add_argument("--concurrency", type=int, default=None)
    p_eval_run.add_argument("--baseline", default=None)
    p_eval_run.add_argument("--hosted", action="store_true", default=True)
    p_eval_run.add_argument("--follow", action="store_true", default=False)
    p_eval_run.add_argument("--poll-interval", type=float, default=2.0)
    p_eval_run.add_argument("--timeout", type=float, default=600.0)
    p_eval_run.add_argument(
        "--min-score",
        type=float,
        default=None,
        help="Optional CI release gate threshold; fail closed if final score < min-score",
    )
    p_eval_run.add_argument("--provider", choices=["forward_hosted", "external"], default="forward_hosted")
    p_eval_run.add_argument(
        "--external-api-base-url",
        "--api-base-url",
        dest="external_api_base_url",
        default=os.getenv("FORWARD_EXTERNAL_EVAL_API_BASE_URL"),
        help=(
            "OpenAI-compatible HTTPS base URL when --provider=external "
            "(shows latency estimate; not billed as Sandbox PAYG)"
        ),
    )
    p_eval_score = eval_sub.add_parser("score", help="Call non-generative POST /v1/evaluations")
    p_eval_score.add_argument("--prompt", required=True)
    p_eval_score.add_argument("--candidate", required=True)
    p_eval_score.add_argument("--rubric", default="")
    p_eval_score.add_argument(
        "--mode",
        choices=["rubric", "opendetector_injection"],
        default="rubric",
    )

    # traces
    p_trc = sub.add_parser("traces", help="Forward Traces observability & Eval/RL promotion")
    trc_sub = p_trc.add_subparsers(dest="action", required=True)
    p_trc_ls = trc_sub.add_parser("list", help="List traces")
    p_trc_ls.add_argument("--source", default=None)
    p_trc_ls.add_argument("--project", default=None)
    p_trc_ls.add_argument("--filter", dest="reward_filter", default=None)
    p_trc_ls.add_argument("--max-reward", type=float, default=None)
    p_trc_ls.add_argument("--limit", type=int, default=None)
    p_trc_ing = trc_sub.add_parser("ingest", help="Ingest a redacted trace record")
    p_trc_ing.add_argument(
        "--source",
        choices=["agentic_os", "managed_agents", "inference", "hosted_eval", "rl_rollout"],
        default="inference",
    )
    p_trc_ing.add_argument("--episode-id", required=True, help="Episode identifier (required by Grid API)")
    p_trc_ing.add_argument("--run-id", required=True, help="Run identifier (required by Grid API)")
    p_trc_ing.add_argument("--prompt", required=True)
    p_trc_ing.add_argument("--completion", required=True)
    p_trc_ing.add_argument("--model", required=True)
    p_trc_ing.add_argument("--reward", type=float, default=None)
    p_trc_ing.add_argument("--family-id", default=None)
    p_trc_ing.add_argument("--partition", choices=["train", "dev", "test"], default="train")
    p_trc_ing.add_argument("--training-opt-in", action="store_true", default=False)
    p_trc_prom = trc_sub.add_parser("promote", help="Promote trace to an eval taskset or RL dataset")
    p_trc_prom.add_argument("trace_id")
    p_trc_prom.add_argument("--target-kind", choices=["eval_taskset", "rl_dataset"], required=True)
    p_trc_prom.add_argument("--target-name", required=True)
    p_trc_exp = trc_sub.add_parser("export-env", help="Export filtered traces as a local fwdi-verifiers Taskset bundle")
    p_trc_exp.add_argument("--source", default=None)
    p_trc_exp.add_argument("--project", default=None)
    p_trc_exp.add_argument("--filter", dest="reward_filter", default=None, help="Filter expression e.g. 'reward<0.5'")
    p_trc_exp.add_argument("--max-reward", type=float, default=None)
    p_trc_exp.add_argument("--split", default=None, help="Optional target partition label (overrides trace partition)")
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
    p_trn_status.add_argument("--follow", action="store_true", default=False, help="Poll until terminal status")
    p_trn_status.add_argument("--poll-interval", type=float, default=2.0)
    p_trn_status.add_argument("--timeout", type=float, default=3600.0)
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
    trn_sub.add_parser("list", help="List hosted training jobs")
    p_trn_can = trn_sub.add_parser("cancel", help="Cancel a running hosted training job")
    p_trn_can.add_argument("job_id")
    p_trn_rep = trn_sub.add_parser("report", help="Fetch structured training evaluation report")
    p_trn_rep.add_argument("job_id")
    p_trn_evt = trn_sub.add_parser("events", help="Fetch training job lifecycle events")
    p_trn_evt.add_argument("job_id")
    p_trn_chk = trn_sub.add_parser("checkpoints", help="List checkpoints emitted by a training job")
    p_trn_chk.add_argument("job_id")
    p_trn_ds = trn_sub.add_parser("datasets", help="Inspect governed training datasets")
    trn_ds_sub = p_trn_ds.add_subparsers(dest="datasets_action", required=True)
    trn_ds_sub.add_parser("list", help="List authorized datasets")
    p_trn_ds_get = trn_ds_sub.add_parser("get", help="Inspect dataset metadata and policy hash")
    p_trn_ds_get.add_argument("dataset_id")
    p_trn_pl = trn_sub.add_parser("plans", help="Manage Auto-Training plans and approvals")
    trn_pl_sub = p_trn_pl.add_subparsers(dest="plans_action", required=True)
    trn_pl_sub.add_parser("list", help="List Auto-Training plans")
    p_trn_pl_get = trn_pl_sub.add_parser("get", help="Inspect an Auto-Training plan")
    p_trn_pl_get.add_argument("plan_id")
    p_trn_pl_apr = trn_pl_sub.add_parser("approve", help="Approve an Auto-Training plan for execution")
    p_trn_pl_apr.add_argument("plan_id")
    p_trn_pl_sub = trn_pl_sub.add_parser("submit", help="Submit an approved Auto-Training plan")
    p_trn_pl_sub.add_argument("plan_id")
    p_trn_ses = trn_sub.add_parser("sessions", help="Manage native training primitive sessions and futures")
    trn_ses_sub = p_trn_ses.add_subparsers(dest="sessions_action", required=True)
    trn_ses_sub.add_parser("capabilities", help="Inspect native training primitive capabilities")
    trn_ses_sub.add_parser("list", help="List native training primitive sessions")
    for s_op in ("get", "futures", "checkpoints", "park", "resume", "close"):
        p_s_op = trn_ses_sub.add_parser(s_op, help=f"{s_op.capitalize()} a native training primitive session")
        p_s_op.add_argument("session_id")

    # compute
    p_cmp = sub.add_parser("compute", help="Self-serve Multi-XPU On-Demand Compute")
    cmp_sub = p_cmp.add_subparsers(dest="action", required=True)
    cmp_sub.add_parser("skus", help="List available On-Demand GPU/TPU SKUs")
    p_cmp_ls = cmp_sub.add_parser("list", help="List active On-Demand allocations")
    p_cmp_ls.add_argument("--gpu", dest="gpu_filter", default=None, help="Filter allocations by SKU / GPU family")
    p_cmp_launch = cmp_sub.add_parser("launch", help="Launch On-Demand GPUs or TPU slices")
    p_cmp_launch.add_argument("--name", default=None)
    p_cmp_launch.add_argument("--sku", "--gpu", dest="sku", required=True)
    p_cmp_launch.add_argument("--gpus", "--count", dest="gpus", type=int, required=True)
    p_cmp_launch.add_argument("--region", default="us-central1")
    p_cmp_launch.add_argument("--ssh", action="store_true", default=False, help="Attach default local SSH public key")
    p_cmp_launch.add_argument("--ssh-public-key", default=None)
    p_cmp_launch.add_argument("--volume", default=None, help=argparse.SUPPRESS)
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
    p_yld_st.add_argument("cluster_id_pos", nargs="?", default=None)
    p_yld_st.add_argument("--cluster", dest="cluster_id_opt", default=None)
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
    p_yld_cert = yld_sub.add_parser("cert-report", help="Inspect Mode 2 Forward Verified 4-Gate certification report")
    p_yld_cert.add_argument("pool_pos", nargs="?", default=None)
    p_yld_cert.add_argument("--pool", dest="pool_opt", default=None)
    p_yld_diff = yld_sub.add_parser(
        "diff", help="Diff proposed Elastic Yield policy and check sovereign/root-access eligibility"
    )
    p_yld_diff.add_argument("cluster_id")
    p_yld_diff.add_argument("--enable", action="store_true", default=False)
    p_yld_diff.add_argument("--disable", action="store_true", default=False)
    p_yld_diff.add_argument("--lending-limit", type=int, default=0)
    p_yld_diff.add_argument("--floor-rate", type=float, default=1.95)
    p_yld_pn = yld_sub.add_parser("partner", help="Operate Mode 2 external partner supply lifecycle (FCLI-16)")
    yld_pn_sub = p_yld_pn.add_subparsers(dest="partner_action", required=True)
    yld_pn_sub.add_parser("list", help="List enrolled partner supply nodes and certification status")
    p_yld_pn_hb = yld_pn_sub.add_parser("heartbeat", help="Submit partner supply heartbeat telemetry")
    p_yld_pn_hb.add_argument("node_id")
    p_yld_pn_hb.add_argument("--healthy", action="store_true", default=True)
    p_yld_pn_hb.add_argument("--gpu-utilization", type=float, default=0.0)
    p_yld_pn_hb.add_argument("--available-gpus", type=int, default=None)
    p_yld_pn_hb.add_argument(
        "--nccl-bus-bw-gbps",
        type=float,
        default=400.0,
        help="Measured NCCL bus bandwidth in GB/s (required by Grid API PartnerNodeHeartbeatRequest)",
    )
    p_yld_pn_hb.add_argument("--uncorrectable-ecc-errors", type=int, default=0)
    p_yld_pn_hb.add_argument("--xid-fatal-errors", type=int, default=0)
    p_yld_pn_ct = yld_pn_sub.add_parser(
        "certify",
        help="Submit 4-Gate certification inputs (provider attestation remains externally verified)",
    )
    p_yld_pn_ct.add_argument("node_id")
    p_yld_pn_ct.add_argument(
        "--input", dest="input_path", required=True, help="JSON file with 4-Gate certification inputs"
    )
    p_yld_pn_wd = yld_pn_sub.add_parser(
        "withdraw",
        help="Withdraw and deregister an enrolled Mode 2 partner supply node",
    )
    p_yld_pn_wd.add_argument("node_id", help="Partner supply node ID to withdraw")
    p_yld_pn_wd.add_argument(
        "--profile",
        dest="profile",
        default=argparse.SUPPRESS,
        help="Named local workspace profile from ~/.forward/config.json (env: FORWARD_PROFILE)",
    )
    p_yld_pn_wd.add_argument(
        "--base-url",
        dest="base_url",
        default=argparse.SUPPRESS,
        help="Override Inference API base URL (default: https://api.fwdi.ai)",
    )
    p_yld_pn_wd.add_argument(
        "--grid-url",
        dest="grid_url",
        default=argparse.SUPPRESS,
        help="Override Control Plane base URL (default: https://bff.fwdi.ai)",
    )
    p_yld_pn_wd.add_argument(
        "--api-key",
        dest="api_key",
        default=argparse.SUPPRESS,
        help="Override Forward API key (env: FWDI_API_KEY, FORWARD_API_KEY or FORLEX_API_KEY)",
    )
    p_yld_pn_wd.add_argument(
        "--grid-token",
        dest="grid_token",
        default=argparse.SUPPRESS,
        help="Optional Console session token for organization admin mutations",
    )
    p_yld_pn_wd.add_argument(
        "--org-id",
        dest="org_id",
        default=argparse.SUPPRESS,
        help="Optional organization ID (env: FORWARD_ORG_ID)",
    )

    # marketplace (FCLI-16)
    p_mkt = sub.add_parser(
        "marketplace", help="Discover authorized marketplace listings, access requests, and server leases"
    )
    mkt_sub = p_mkt.add_subparsers(dest="action", required=True)
    mkt_sub.add_parser("listings", help="List public Forward Exchange listings")
    p_mkt_ar = mkt_sub.add_parser("access-requests", help="Inspect or create Exchange listing access requests")
    mkt_ar_sub = p_mkt_ar.add_subparsers(dest="ar_action", required=True)
    mkt_ar_sub.add_parser("list", help="List organization Exchange access requests")
    p_mkt_ar_cr = mkt_ar_sub.add_parser("create", help="Request access to an Exchange listing")
    p_mkt_ar_cr.add_argument("listing_id")
    p_mkt_srv = mkt_sub.add_parser(
        "servers", help="List Mode 3 Server Marketplace inventory (requires entitlement envelope)"
    )
    p_mkt_srv.add_argument("--grant-envelope", default=None)
    p_mkt_lease = mkt_sub.add_parser("lease", help="Preview or execute an authorized Server Marketplace lease")
    p_mkt_lease.add_argument("server_unit_id")
    p_mkt_lease.add_argument(
        "--isolation-driver",
        default="container_rootless",
        help=(
            "Canonical isolation driver: container_rootless, kata_microvm, cluster_pure_node, or bare_metal_ssh "
            "(deprecated aliases openshell_container, container_rootless_pquota, kubevirt_vm, kata_vm, "
            "vcluster_private_node are normalized)"
        ),
    )
    p_mkt_lease.add_argument("--gpu-slices", type=int, default=1)
    p_mkt_lease.add_argument("--gpu-index-mask", type=int, default=1)
    p_mkt_lease.add_argument("--whole-host", action="store_true", default=False)
    p_mkt_lease.add_argument("--grant-envelope", default=None)
    p_mkt_lease.add_argument(
        "--preview", action="store_true", default=False, help="Preview lease payload without paid execution"
    )
    p_mkt_lease.add_argument(
        "--confirm", action="store_true", default=False, help="Explicitly confirm paid server lease execution"
    )

    # grants (external AWS cloud grants) (FCLI-16)
    p_grt = sub.add_parser("grants", help="Manage external cloud grant packages without surrendering account control")
    grt_sub = p_grt.add_subparsers(dest="grant_provider", required=True)
    p_grt_aws = grt_sub.add_parser("aws", help="Manage AWS IAM CloudFormation grant packages")
    grt_aws_sub = p_grt_aws.add_subparsers(dest="grant_action", required=True)
    p_grt_req = grt_aws_sub.add_parser("request", help="Request a scoped AWS grant package from a JSON spec")
    p_grt_req.add_argument("--input", dest="input_path", required=True, help="JSON file matching GrantPackageRequest")
    p_grt_get = grt_aws_sub.add_parser("get", help="Inspect grant manifest summary for a connection ID")
    p_grt_get.add_argument("connection_id")
    p_grt_tpl = grt_aws_sub.add_parser("template", help="Download CloudFormation grant template JSON + SHA-256")
    p_grt_tpl.add_argument("connection_id")
    p_grt_tpl.add_argument("--out", dest="output_path", default=None)
    p_grt_reg = grt_aws_sub.add_parser("register", help="Register customer-applied IAM role ARN for an AWS grant")
    p_grt_reg.add_argument("connection_id")
    p_grt_reg.add_argument("--role-arn", required=True)

    # reseller (Mode 2B delegated child organizations; never exposes internal Deal Desk) (FCLI-16)
    p_rsl = sub.add_parser(
        "reseller", help="Operate authorized Mode 2B reseller child organizations and bounded allocations"
    )
    rsl_sub = p_rsl.add_subparsers(dest="reseller_domain", required=True)
    p_rsl_so = rsl_sub.add_parser("sub-orgs", help="Manage delegated child organizations")
    rsl_so_sub = p_rsl_so.add_subparsers(dest="reseller_action", required=True)
    p_rsl_so_cr = rsl_so_sub.add_parser("create", help="Bootstrap an isolated reseller child organization")
    p_rsl_so_cr.add_argument("--child-org-id", required=True)
    p_rsl_so_cr.add_argument("--display-name", default="")
    p_rsl_so_cr.add_argument("--grant-envelope", default=None)
    p_rsl_so_cr.add_argument("--child-delegation-envelope", default=None)
    p_rsl_al = rsl_sub.add_parser("allocations", help="List or delegate bounded org_isolated child allocations")
    rsl_al_sub = p_rsl_al.add_subparsers(dest="reseller_action", required=True)
    p_rsl_al_ls = rsl_al_sub.add_parser("list", help="List delegated child allocations for this reseller org")
    p_rsl_al_ls.add_argument("--grant-envelope", default=None)
    p_rsl_al_cr = rsl_al_sub.add_parser(
        "create", help="Delegate bounded capacity to a child org (enforces org_isolated storage)"
    )
    p_rsl_al_cr.add_argument("child_org_id")
    p_rsl_al_cr.add_argument("--entitlement-key", required=True)
    p_rsl_al_cr.add_argument(
        "--quota-file", required=True, help="JSON file defining quotaEnvelope (storage_bucket_scope=org_isolated)"
    )
    p_rsl_al_cr.add_argument("--grant-envelope", default=None)
    p_rsl_al_cr.add_argument("--child-delegation-envelope", default=None)
    p_rsl_al_rec = rsl_al_sub.add_parser(
        "reconcile",
        help="Check and report drift between Grid API and Oikos reseller allocations",
    )
    p_rsl_al_rec.add_argument("--grant-envelope", default=None)
    p_rsl_lnk = rsl_sub.add_parser("links", help="List or set reseller earning/operating model per client")
    rsl_lnk_sub = p_rsl_lnk.add_subparsers(dest="reseller_action", required=True)
    p_rsl_lnk_ls = rsl_lnk_sub.add_parser("list", help="List reseller-client links")
    p_rsl_lnk_ls.add_argument("--include-inactive", action="store_true", default=False)
    p_rsl_lnk_set = rsl_lnk_sub.add_parser("set", help="Set earning model and operating role for a client")
    p_rsl_lnk_set.add_argument("--client-org-id", required=True)
    p_rsl_lnk_set.add_argument("--earning-model", choices=["wholesale", "commission"], required=True)
    p_rsl_lnk_set.add_argument("--operating-role", choices=["hands_on", "financial_only"], required=True)
    p_rsl_lnk_set.add_argument("--parent-contract-id", default=None)
    p_rsl_lnk_set.add_argument("--starts-at", default=None)
    p_rsl_lnk_set.add_argument("--ends-at", default=None)
    p_rsl_com = rsl_sub.add_parser("commissions", help="Read-only reseller commission statement (RSL-07)")
    p_rsl_com.add_argument("--currency", default=None)
    p_rsl_sus = rsl_sub.add_parser("suspend", help="Suspend a reseller child organization and cordon workloads")
    p_rsl_sus.add_argument("child_org_id")
    p_rsl_sus.add_argument("--reason", default="reseller_initiated_suspension")
    p_rsl_sus.add_argument("--grant-envelope", default=None)
    p_rsl_sus.add_argument("--confirm", action="store_true", default=False)

    # qualify (FCLI-17 release qualification scorecard & docs parity gate)
    p_qlf = sub.add_parser(
        "qualify", help="Evaluate 30-workflow release qualification scorecard and executable docs parity"
    )
    qlf_sub = p_qlf.add_subparsers(dest="action", required=True)
    p_qlf_sc = qlf_sub.add_parser("scorecard", help="Evaluate workflow results JSON against FCLI-17 GA thresholds")
    p_qlf_sc.add_argument("--results", required=True, help="JSON file with workflow results & negativeControls")
    p_qlf_sc.add_argument(
        "--wheel", dest="wheel_path", default=None, help="Optional built wheel path to hash for provenance"
    )
    p_qlf_sc.add_argument("--environment", default="test")
    p_qlf_sc.add_argument("--server-version", default=None)
    p_qlf_sc.add_argument("--docs-version", default=None)
    p_qlf_sc.add_argument("--markdown-out", default=None, help="Optional path to write Markdown release scorecard")
    p_qlf_dp = qlf_sub.add_parser(
        "docs-parity", help="Verify 100%% parser parity across Markdown docs and shell recipes"
    )
    p_qlf_dp.add_argument(
        "--docs", dest="docs_paths", action="append", default=[], help="Markdown or .sh path (repeatable)"
    )

    register_phase1_and_local_parsers(sub, tpl_sub=tpl_sub, apps_sub=apps_sub, agt_sub=agt_sub)
    register_phase2_parsers(
        trn_sub=trn_sub,
        trn_ds_sub=trn_ds_sub,
        trc_sub=trc_sub,
        clu_sub=clu_sub,
        clu_val_sub=clu_val_sub,
    )
    register_secops_parsers(sub)
    register_compute_pods_parsers(sub, cmp_sub=cmp_sub)

    return parser


def _handle_sandbox_ssh_command(args: argparse.Namespace, *, client: ForwardClient) -> dict[str, Any]:
    if args.cmd:
        return client.exec_sandbox(args.sandbox_id, args.cmd)
    if args.allow_cidrs or args.allow_my_ip or args.my_ip or args.ssh_key:
        combined_cidrs = list(args.allow_cidrs)
        if args.allow_my_ip or args.my_ip:
            combined_cidrs.append(resolve_caller_cidr(explicit_ip=args.my_ip))
        validated_cidrs = (
            validate_cidr_allowlist(combined_cidrs, field_name="allowedCidrs", allow_empty=False)
            if combined_cidrs
            else None
        )
        pub_key = resolve_ssh_public_key(args.ssh_key, fallback_default=False)
        tok = client.create_sandbox_ssh_token(
            args.sandbox_id,
            allowed_cidrs=validated_cidrs,
            public_key=pub_key,
            ttl_seconds=args.ttl,
        )
        tok_endpoint = tok.get("sshEndpoint") or tok.get("endpoint")
        ssh_cmd = tok.get("sshCommand") or format_ssh_command_from_endpoint(
            tok_endpoint,
            host=tok.get("host"),
            port=tok.get("port"),
            username=tok.get("username"),
        )
        out_tok: dict[str, Any] = {
            **tok,
            "sandboxId": args.sandbox_id,
            "sshEndpoint": tok_endpoint,
        }
        if ssh_cmd:
            out_tok["sshCommand"] = ssh_cmd
        if args.print_command:
            out_tok["printCommand"] = True
        return out_tok
    sbx = client.get_sandbox(args.sandbox_id)
    ssh_endpoint = sbx.get("sshEndpoint") or sbx.get("ssh_endpoint")
    sbx_ssh_cmd: str | None = sbx.get("sshCommand") or format_ssh_command_from_endpoint(
        ssh_endpoint,
        host=sbx.get("sshHost"),
        port=sbx.get("sshPort"),
        username=sbx.get("sshUsername"),
    )
    if args.print_command and not sbx_ssh_cmd:
        if sbx.get("sshAllowedCidrs"):
            tok = client.create_sandbox_ssh_token(args.sandbox_id, ttl_seconds=args.ttl)
            tok_endpoint = tok.get("sshEndpoint") or tok.get("endpoint")
            sbx_ssh_cmd = tok.get("sshCommand") or format_ssh_command_from_endpoint(
                tok_endpoint,
                host=tok.get("host"),
                port=tok.get("port"),
                username=tok.get("username"),
            )
            return {
                **tok,
                "sandboxId": args.sandbox_id,
                "sshEndpoint": tok_endpoint,
                "sshCommand": sbx_ssh_cmd,
                "printCommand": True,
            }
        raise ValueError(
            "SSH_ALLOWLIST_REQUIRED: pass --allow-cidr <CIDR> or --allow-my-ip to mint a "
            "short-lived SSH token for this sandbox."
        )
    out_sbx: dict[str, Any] = {
        "sandboxId": args.sandbox_id,
        "sshEndpoint": ssh_endpoint,
        "sandbox": sbx,
    }
    if sbx_ssh_cmd:
        out_sbx["sshCommand"] = sbx_ssh_cmd
    if args.print_command:
        out_sbx["printCommand"] = True
    return out_sbx


def _handle_support_command(
    args: argparse.Namespace,
    *,
    client: ForwardClient,
    config_path: Path | None,
) -> dict[str, Any]:
    from fwdi.workspace_ops import prepare_support_request_payload

    if args.action == "bundle":
        info = _resolve_credentials_info(args, config_path=config_path)
        health_doc: dict[str, Any] | None = None
        status_doc: dict[str, Any] | None = None
        if not args.offline:
            try:
                health_doc = client.health()
            except Exception as exc:
                health_doc = {"error": sanitize_support_text(str(exc))}
            try:
                status_doc = client.get_public_status()
            except Exception as exc:
                status_doc = {"error": sanitize_support_text(str(exc))}
        return build_support_bundle(
            request_id=args.request_id,
            cli_version=__version__,
            profile_info=info,
            base_url=client.base_url,
            grid_base_url=client.grid_base_url,
            health_payload=health_doc,
            public_status_payload=status_doc,
            route_class=args.route_class,
            failure_reason=args.reason,
            output_path=Path(args.output_path) if args.output_path else None,
        )
    if args.action == "create":
        if args.preview and args.confirm:
            raise ValueError("INVALID_SUPPORT_FLAGS: pass either --preview or --confirm, not both.")
        diag_bundle: dict[str, Any] | None = None
        bundle_sha: str | None = None
        if args.bundle_file:
            bundle_path = Path(args.bundle_file).expanduser()
            if not bundle_path.is_file():
                raise FileNotFoundError(f"Support bundle file not found: {bundle_path}")
            loaded_bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
            if not isinstance(loaded_bundle, dict):
                raise ValueError("INVALID_SUPPORT_BUNDLE: --bundle-file must contain a JSON object.")
            diag_bundle = loaded_bundle
            nested_bundle = loaded_bundle.get("bundle")
            bundle_sha = (
                str(
                    loaded_bundle.get("bundleSha256")
                    or (nested_bundle.get("bundleSha256") if isinstance(nested_bundle, dict) else "")
                    or ""
                ).strip()
                or None
            )
        elif args.correlated_request_id:
            info = _resolve_credentials_info(args, config_path=config_path)
            health_doc = None
            status_doc = None
            if not args.offline:
                try:
                    health_doc = client.health()
                except Exception as exc:
                    health_doc = {"error": sanitize_support_text(str(exc))}
                try:
                    status_doc = client.get_public_status()
                except Exception as exc:
                    status_doc = {"error": sanitize_support_text(str(exc))}
            built = build_support_bundle(
                request_id=args.correlated_request_id,
                cli_version=__version__,
                profile_info=info,
                base_url=client.base_url,
                grid_base_url=client.grid_base_url,
                health_payload=health_doc,
                public_status_payload=status_doc,
                failure_reason=args.subject,
            )
            diag_bundle = built["bundle"]
            bundle_sha = str(built["bundleSha256"])

        support_payload, idem = prepare_support_request_payload(
            subject=args.subject,
            message=args.message,
            severity=args.severity,
            cluster_id=args.cluster_id,
            correlated_request_id=args.correlated_request_id,
            bundle_sha256=bundle_sha,
            diagnostic_bundle=diag_bundle,
            idempotency_key=getattr(args, "idempotency_key", None),
        )
        if not args.confirm or args.preview:
            return {
                "status": "preview_only",
                "submitted": False,
                "idempotencyKey": idem,
                "bundleSha256": support_payload.get("bundleSha256"),
                "payload": support_payload,
                "confirmHint": (
                    "Review this redacted preview, then re-run with --confirm to transmit to Forward Support."
                ),
            }
        receipt = client.create_support_request(
            subject=support_payload["subject"],
            message=support_payload["message"],
            severity=support_payload["severity"],
            cluster_id=support_payload.get("clusterId"),
            correlated_request_id=support_payload.get("correlatedRequestId"),
            bundle_sha256=support_payload.get("bundleSha256"),
            diagnostic_bundle=support_payload.get("diagnosticBundle"),
            source=support_payload["source"],
            idempotency_key=idem,
        )
        return {
            "submitted": True,
            "receiptId": receipt["id"],
            "idempotencyKey": idem,
            **receipt,
        }
    if args.action == "list":
        return client.list_support_requests(limit=args.limit, offset=args.offset)
    if args.action == "get":
        return client.get_support_request(args.support_request_id)
    raise ValueError(f"Unsupported support action: {args.action!r}")


def _handle_login(args: argparse.Namespace, *, config_path: Path | None) -> dict[str, Any]:
    client_id = getattr(args, "login_client_id", None) or _connection.env_value("FWDI_CLIENT_ID")
    client_secret = getattr(args, "login_client_secret", None) or _connection.env_value("FWDI_CLIENT_SECRET")
    oidc_provider = getattr(args, "login_oidc_provider", None)
    auth_url = getattr(args, "login_auth_url", None) or _connection.env_value("FWDI_AUTH_URL", "FORWARD_AUTH_URL")
    resolved_key = _connection.api_credential(args.key)
    if not resolved_key and not (client_id and (client_secret or oidc_provider)):
        raise ValueError(
            "API key or service-account credentials required: pass --key fwk_..., "
            "or --client-id svc_... --client-secret fwsa_... (or --oidc-provider github_actions|kubernetes)."
        )
    base = _connection.api_base(args.url or getattr(args, "base_url", None))
    grid = _connection.control_plane(base, args.login_grid_url or getattr(args, "grid_url", None))
    cfg_data: dict[str, str] = {"base_url": base, "grid_base_url": grid}
    if resolved_key:
        cfg_data["api_key"] = resolved_key
    if client_id:
        cfg_data["client_id"] = client_id.strip()
    if client_secret:
        cfg_data["client_secret"] = client_secret.strip()
    if oidc_provider:
        cfg_data["oidc_provider"] = str(oidc_provider).strip()
    if auth_url:
        cfg_data["auth_url"] = auth_url.strip().rstrip("/")
    if args.login_grid_token:
        cfg_data["grid_token"] = args.login_grid_token
    if args.login_org_id:
        cfg_data["org_id"] = args.login_org_id
    active_profile, _ = _load_profiles_state(config_path=config_path)
    profile_name = (
        getattr(args, "profile", None) or os.getenv("FORWARD_PROFILE") or active_profile or DEFAULT_PROFILE_NAME
    )
    saved = _save_config(cfg_data, config_path=config_path, profile=profile_name)
    out: dict[str, Any] = {
        "status": "authenticated",
        "profile": profile_name,
        "configPath": str(saved),
        "apiKeyMasked": mask_secret(resolved_key),
        "baseUrl": base,
        "gridBaseUrl": grid,
        "orgId": args.login_org_id,
        "hasGridToken": bool(args.login_grid_token),
    }
    if client_id:
        out["clientId"] = client_id.strip()
        out["authMode"] = oidc_provider or "client_credentials"
        if client_secret:
            out["clientSecretMasked"] = mask_secret(client_secret)
    return out


def _handle_service_accounts(args: argparse.Namespace, client: ForwardClient) -> dict[str, Any]:
    sa_client = client.service_accounts
    try:
        if args.sa_action == "list":
            return redact_mapping(sa_client.list())
        if args.sa_action == "get":
            return redact_mapping(sa_client.get(args.service_account_id))
        if args.sa_action == "create":
            created_sa = sa_client.create(
                name=args.name,
                owner_contact=args.owner_contact,
                scopes=args.scopes,
                description=args.description,
                issue_initial_credential=args.issue_secret,
                expires_in_days=args.expires_in_days,
            )
            raw_sa_secret = str(created_sa.get("client_secret") or "").strip()
            sa_secret_file: str | None = None
            if args.secret_out and raw_sa_secret:
                written = write_one_time_secret_file(
                    Path(args.secret_out),
                    key_id=str(
                        (created_sa.get("credential") or {}).get("credential_id")
                        or (created_sa.get("service_account") or {}).get("service_account_id")
                        or ""
                    ),
                    secret=raw_sa_secret,
                    name=args.name,
                    purpose="service_account",
                )
                sa_secret_file = str(written)
            redacted_sa = redact_mapping(created_sa)
            if sa_secret_file:
                redacted_sa["secretFile"] = sa_secret_file
                redacted_sa["secretDelivery"] = "protected_file_0600"
            return redacted_sa
        if args.sa_action == "update":
            return redact_mapping(
                sa_client.update(
                    args.service_account_id,
                    name=args.name,
                    description=args.description,
                    owner_contact=args.owner_contact,
                    scopes=args.scopes,
                )
            )
        if args.sa_action == "disable":
            return redact_mapping(sa_client.disable(args.service_account_id))
        if args.sa_action == "enable":
            return redact_mapping(sa_client.enable(args.service_account_id))
        if args.sa_action == "delete":
            return redact_mapping(sa_client.delete(args.service_account_id))
        if args.sa_action == "credentials":
            if args.sa_cred_action == "create":
                created_cred = sa_client.create_credential(
                    args.service_account_id,
                    name=args.name,
                    expires_in_days=args.expires_in_days,
                    revoke_credential_id=args.revoke_credential_id,
                )
                raw_cred_secret = str(created_cred.get("client_secret") or "").strip()
                cred_secret_file: str | None = None
                if args.secret_out and raw_cred_secret:
                    written = write_one_time_secret_file(
                        Path(args.secret_out),
                        key_id=str((created_cred.get("credential") or {}).get("credential_id") or ""),
                        secret=raw_cred_secret,
                        name=args.name,
                        purpose="service_account",
                    )
                    cred_secret_file = str(written)
                redacted_cred = redact_mapping(created_cred)
                if cred_secret_file:
                    redacted_cred["secretFile"] = cred_secret_file
                    redacted_cred["secretDelivery"] = "protected_file_0600"
                return redacted_cred
            if args.sa_cred_action == "revoke":
                return redact_mapping(sa_client.revoke_credential(args.service_account_id, args.credential_id))
        if args.sa_action == "federation":
            if args.sa_fed_action == "list":
                return redact_mapping(sa_client.list_federation_rules(args.service_account_id))
            if args.sa_fed_action == "add":
                parsed_match = json.loads(args.subject_match_json)
                if not isinstance(parsed_match, dict):
                    raise ValueError("--subject-match-json must be a JSON object")
                return redact_mapping(
                    sa_client.add_federation_rule(
                        args.service_account_id,
                        name=args.name,
                        provider=args.provider,
                        issuer=args.issuer,
                        audience=args.audience,
                        subject_match=parsed_match,
                    )
                )
            if args.sa_fed_action == "delete":
                return redact_mapping(sa_client.delete_federation_rule(args.service_account_id, args.rule_id))
        raise ValueError(f"Unsupported service-accounts action: {args.sa_action}")
    finally:
        sa_client.close()


def _read_structured_file(path_str: str) -> dict[str, Any]:
    path = Path(path_str).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"Structured payload file not found: {path}")
    raw = path.read_text(encoding="utf-8")
    loaded = yaml.safe_load(raw) if path.suffix.lower() in {".yaml", ".yml"} else json.loads(raw)
    if not isinstance(loaded, dict):
        raise ValueError(f"Expected a JSON/YAML object in {path}")
    return dict(loaded)


def _discover_live_cluster_crds(kubeconfig_path: Path | None) -> list[str] | None:
    if kubeconfig_path is None or not kubeconfig_path.is_file():
        return None
    if not shutil.which("kubectl"):
        return None
    try:
        proc = subprocess.run(
            ["kubectl", "--kubeconfig", str(kubeconfig_path), "get", "crd", "-o", "jsonpath={.items[*].metadata.name}"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    return [tok.strip() for tok in proc.stdout.split() if tok.strip()]


def _handle_clusters_auth_oidc(args: argparse.Namespace) -> dict[str, Any]:
    state_dir = Path(args.state_dir).expanduser() if getattr(args, "state_dir", None) else None
    if args.import_token_file or args.import_kubeconfig:
        return import_cluster_token(
            args.cluster_id,
            token_file=Path(args.import_token_file) if args.import_token_file else None,
            kubeconfig_file=Path(args.import_kubeconfig) if args.import_kubeconfig else None,
            base_dir=state_dir,
        )
    cluster_meta = load_cluster_metadata(args.cluster_id, base_dir=state_dir)
    saved_mode = str(cluster_meta.get("authMode") or "").strip()
    default_issuer = DEFAULT_OIKOS_OIDC_ISSUER if saved_mode == "oikos_oidc" else DEFAULT_GOOGLE_OIDC_ISSUER
    issuer = str(args.issuer or cluster_meta.get("oidcIssuer") or default_issuer).strip()
    oikos_mode = saved_mode == "oikos_oidc" or is_oikos_oidc_issuer(issuer)
    client_id = str(
        args.client_id or cluster_meta.get("oidcClientId") or (DEFAULT_OIKOS_OIDC_CLIENT_ID if oikos_mode else "")
    ).strip()
    if not client_id:
        raise ValueError(
            f"OIDC --client-id is required for cluster {args.cluster_id!r} "
            "(or save it first with `forward clusters connect --auth-mode google_oidc`)."
        )
    resource = (
        str(
            getattr(args, "resource", None)
            or cluster_meta.get("oidcResource")
            or (f"{OIKOS_CLUSTER_RESOURCE_PREFIX}{args.cluster_id}" if oikos_mode else "")
        ).strip()
        or None
    )
    secret_env = str(args.client_secret_env or cluster_meta.get("oidcClientSecretEnv") or "").strip()
    client_secret = os.getenv(secret_env) if secret_env else None
    return run_oidc_pkce_login(
        args.cluster_id,
        issuer=issuer,
        client_id=client_id,
        client_secret=client_secret,
        resource=resource,
        auth_mode="oikos_oidc" if oikos_mode else "google_oidc",
        open_browser=not bool(args.no_browser),
        timeout_seconds=float(args.timeout),
        base_dir=state_dir,
    )


def _handle_clusters_connect_direct_oidc(args: argparse.Namespace) -> dict[str, Any]:
    # The suggested login and kubectl's exec plugin may run from a different directory.
    state_dir = Path(args.state_dir).expanduser().resolve() if getattr(args, "state_dir", None) else None
    is_oikos = args.auth_mode == "oikos_oidc"
    if not args.api_server:
        raise ValueError(f"--api-server is required when using `--auth-mode {args.auth_mode}`.")
    resolved_issuer = (
        str(args.oidc_issuer).strip()
        if args.oidc_issuer
        else (DEFAULT_OIKOS_OIDC_ISSUER if is_oikos else DEFAULT_GOOGLE_OIDC_ISSUER)
    )
    resolved_client_id = (
        str(args.oidc_client_id).strip() if args.oidc_client_id else (DEFAULT_OIKOS_OIDC_CLIENT_ID if is_oikos else "")
    )
    if not resolved_client_id:
        raise ValueError(f"--oidc-client-id is required when using `--auth-mode {args.auth_mode}`.")
    resolved_resource = (
        str(args.oidc_resource).strip()
        if getattr(args, "oidc_resource", None)
        else (f"{OIKOS_CLUSTER_RESOURCE_PREFIX}{args.cluster_id}" if is_oikos else None)
    )
    kc_doc = build_exec_kubeconfig(
        cluster_id=args.cluster_id,
        api_server=args.api_server,
        ca_data=args.ca_data,
        ca_file=args.ca_file,
        tls_server_name=args.tls_server_name,
        impersonate_user=args.impersonate_user,
        impersonate_groups=list(args.impersonate_groups or []),
        namespace=args.namespace,
        base_dir=state_dir,
    )
    out_path = Path(args.out).expanduser() if args.out else cluster_kubeconfig_path(args.cluster_id, base_dir=state_dir)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(yaml.safe_dump(kc_doc, sort_keys=False), encoding="utf-8")
    try:
        out_path.chmod(0o600)
    except OSError:
        pass
    save_cluster_metadata(
        args.cluster_id,
        {
            "clusterId": args.cluster_id,
            "authMode": args.auth_mode,
            "apiServer": args.api_server,
            "tlsServerName": args.tls_server_name,
            "oidcIssuer": resolved_issuer,
            "oidcClientId": resolved_client_id,
            "oidcResource": resolved_resource,
            "oidcClientSecretEnv": args.oidc_client_secret_env,
            "impersonateUser": args.impersonate_user,
            "impersonateGroups": list(args.impersonate_groups or []),
            "namespace": args.namespace,
            "bastion": args.bastion,
            "bastionUser": args.bastion_user,
            "apiVip": args.api_vip,
            "localPort": int(args.local_port),
            "kubeconfigPath": str(out_path),
        },
        base_dir=state_dir,
    )
    login_command = ["forward", "clusters", "auth-oidc", args.cluster_id]
    if state_dir is not None:
        login_command.extend(["--state-dir", str(state_dir)])
    res_oidc: dict[str, Any] = {
        "status": "connected",
        "clusterId": args.cluster_id,
        "authMode": args.auth_mode,
        "oidcIssuer": resolved_issuer,
        "oidcClientId": resolved_client_id,
        "oidcResource": resolved_resource,
        "kubeconfigPath": str(out_path),
        "contextName": kc_doc["current-context"],
        "impersonateUser": args.impersonate_user,
        "exportCommand": f"export KUBECONFIG={shlex.quote(str(out_path))}",
        "nextCommand": shlex.join(login_command),
        "tailscaleRequired": False,
    }
    if args.merge_kubeconfig:
        res_oidc["merge"] = merge_fwdi_context_into_kubeconfig(
            Path(args.merge_kubeconfig),
            kc_doc,
            set_current_context=bool(args.use_context),
        )
    return res_oidc


def _maybe_handle_clusters_addons_offline(args: argparse.Namespace) -> dict[str, Any] | None:
    """Validate and optionally handle local/dry-run `forward clusters addons` actions without API auth."""
    if args.addons_action == "list" and not getattr(args, "cluster_id", None):
        return {"addons": list(MANAGED_ADDON_SUMMARY)}
    if args.addons_action == "list":
        return None
    parsed_values = parse_addon_override_values(
        values_source=getattr(args, "addon_values", None),
        set_items=getattr(args, "addon_set", ()),
    )
    resolve_managed_addon_id(args.addon_name)
    if args.addons_action == "preview" and (
        bool(getattr(args, "dry_run", False)) or not getattr(args, "cluster_id", None)
    ):
        kc_addon = Path(args.kubeconfig).expanduser() if getattr(args, "kubeconfig", None) else None
        if kc_addon is None and getattr(args, "cluster_id", None):
            kc_addon = cluster_kubeconfig_path(args.cluster_id)
        live_crds = _discover_live_cluster_crds(kc_addon)
        return build_addon_lifecycle_plan(
            action="preview",
            addon_name=args.addon_name,
            cluster_id=getattr(args, "cluster_id", None),
            target_version=getattr(args, "target_version", None),
            values=parsed_values,
            installed_crds=live_crds,
        )
    if args.addons_action != "preview" and bool(getattr(args, "dry_run", False)):
        raise ValueError(f"Use `forward clusters addons preview {args.addon_name}` for non-mutating previews.")
    if args.addons_action != "preview" and not getattr(args, "cluster_id", None):
        raise ValueError(
            f"CLUSTER_REQUIRED: `forward clusters addons {args.addons_action}` requires `--cluster <cluster_id>`."
        )
    return None


def _maybe_handle_clusters_access_offline(args: argparse.Namespace) -> dict[str, Any] | None:
    """Validate and optionally handle `--dry-run` or explicit `--offline-break-glass` cluster access commands."""
    if args.access_action == "invite":
        if bool(getattr(args, "dry_run", False)):
            return build_cluster_namespace_delegation(
                cluster_id=args.cluster_id,
                subject=args.subject,
                namespace=args.namespace,
                role=args.role,
                subject_kind=args.subject_kind,
                tier=args.tier,
                child_org_id=args.child_org_id,
                apply_live=False,
                write_ledger=False,
            )
        if bool(getattr(args, "offline_break_glass", False)):
            state_dir = Path(args.state_dir).expanduser() if getattr(args, "state_dir", None) else None
            kc_acc = (
                Path(args.kubeconfig).expanduser()
                if getattr(args, "kubeconfig", None)
                else cluster_kubeconfig_path(args.cluster_id, base_dir=state_dir)
            )
            return build_cluster_namespace_delegation(
                cluster_id=args.cluster_id,
                subject=args.subject,
                namespace=args.namespace,
                role=args.role,
                subject_kind=args.subject_kind,
                tier=args.tier,
                child_org_id=args.child_org_id,
                apply_live=bool(args.apply_live),
                write_ledger=True,
                kubeconfig_path=kc_acc,
                base_dir=state_dir,
            )
        if bool(getattr(args, "apply_live", False)):
            raise ValueError(
                "LOCAL_KUBECTL_APPLY_DISABLED: `forward clusters access invite` reconciles RBAC via Grid API "
                "by default; pass `--offline-break-glass --apply` only for explicit offline diagnostics."
            )
        build_cluster_namespace_delegation(
            cluster_id=args.cluster_id,
            subject=args.subject,
            namespace=args.namespace,
            role=args.role,
            subject_kind=args.subject_kind,
            tier=args.tier,
            child_org_id=args.child_org_id,
            apply_live=False,
            write_ledger=False,
        )
        return None
    if bool(getattr(args, "offline_break_glass", False)):
        state_dir = Path(args.state_dir).expanduser() if getattr(args, "state_dir", None) else None
        if args.access_action == "list":
            return list_cluster_namespace_delegations(args.cluster_id, base_dir=state_dir)
        kc_acc = (
            Path(args.kubeconfig).expanduser()
            if getattr(args, "kubeconfig", None)
            else cluster_kubeconfig_path(args.cluster_id, base_dir=state_dir)
        )
        return revoke_cluster_namespace_delegation(
            args.cluster_id,
            args.delegation_id,
            apply_live=bool(args.apply_live),
            kubeconfig_path=kc_acc,
            base_dir=state_dir,
        )
    if args.access_action == "revoke" and bool(getattr(args, "apply_live", False)):
        raise ValueError(
            "LOCAL_KUBECTL_DELETE_DISABLED: `forward clusters access revoke` revokes RBAC via Grid API "
            "by default; pass `--offline-break-glass --apply` only for explicit offline diagnostics."
        )
    return None


def _handle_clusters_addons_online(
    args: argparse.Namespace,
    client: ForwardClient,
    *,
    idem_key: str | None,
    sleep_fn: Callable[[float], None] | None,
) -> dict[str, Any]:
    if args.addons_action == "list":
        return client.list_cluster_addons(args.cluster_id)
    parsed_values = parse_addon_override_values(
        values_source=getattr(args, "addon_values", None),
        set_items=getattr(args, "addon_set", ()),
    )
    receipt = client.run_cluster_addon_action(
        args.cluster_id,
        args.addon_name,
        args.addons_action,
        target_version=getattr(args, "target_version", None),
        values=parsed_values,
        active_dependent_cr_count=int(getattr(args, "active_dependent_cr_count", 0) or 0),
        allow_compatible_rollback=bool(getattr(args, "allow_compatible_rollback", False)),
        idempotency_key=idem_key,
    )
    if args.addons_action == "preview":
        kc_addon = Path(args.kubeconfig).expanduser() if getattr(args, "kubeconfig", None) else None
        if kc_addon is not None:
            live_crds = _discover_live_cluster_crds(kc_addon)
            if live_crds is not None:
                allowed = [str(c) for c in receipt.get("allowedTenantCrds", ())]
                installed_set = {c.strip().lower() for c in live_crds if c.strip()}
                receipt["liveCrdDiscovery"] = {
                    "inspected": True,
                    "presentCrds": [c for c in allowed if c.lower() in installed_set],
                    "missingCrds": [c for c in allowed if c.lower() not in installed_set],
                }
    elif bool(getattr(args, "follow", False)):
        op_id = str(receipt.get("operationId") or "").strip()
        op_status = str(receipt.get("status") or "").strip().lower()
        if op_id and op_status not in {"succeeded", "failed", "preview_ready", "completed", "cancelled"}:
            receipt = client.wait_cluster_addon_operation(
                args.cluster_id,
                op_id,
                poll_interval=float(getattr(args, "poll_interval", 2.0)),
                timeout=float(getattr(args, "timeout", 300.0)),
                sleep_fn=sleep_fn,
            )
    return receipt


def _handle_clusters_requests_online(
    args: argparse.Namespace,
    client: ForwardClient,
    *,
    sleep_fn: Callable[[float], None] | None,
) -> dict[str, Any]:
    import time

    if args.request_action == "list":
        return client.list_cluster_action_requests(args.cluster_id, status=args.status)
    if args.request_action == "get":
        return client.get_cluster_action_request(args.cluster_id, args.request_id)
    if args.request_action == "create":
        req_owner = getattr(args, "req_owner_org_id", None) or getattr(args, "act_for_org", None)
        created_resp = client.create_cluster_action_request(
            args.cluster_id,
            action=args.disruptive_action,
            summary=args.summary,
            reason=args.reason,
            owner_org_id=req_owner,
            machine_ids=list(args.machine_ids or []),
            operation_id=args.operation_id,
            requested_window_start=args.window_start,
            requested_window_end=args.window_end,
            expires_at=args.expires_at,
        )
        rec = created_resp.get("actionRequest") if isinstance(created_resp, dict) else None
        if not args.wait or not isinstance(rec, dict) or not rec.get("requestId"):
            if isinstance(rec, dict) and rec.get("status") == "PENDING":
                return {**created_resp, "awaitingOwnerAgreement": True}
            return created_resp
        req_id = str(rec["requestId"])
        deadline = time.monotonic() + max(1, int(args.timeout_seconds))
        while time.monotonic() < deadline:
            polled = client.get_cluster_action_request(args.cluster_id, req_id)
            polled_rec = polled.get("actionRequest") if isinstance(polled, dict) else None
            st = str(polled_rec.get("status") or "") if isinstance(polled_rec, dict) else ""
            if st == "APPROVED":
                return polled
            if st in {"REFUSED", "EXPIRED", "CONSUMED"}:
                return {**polled, "status": "server_dry_run_failed"}
            (sleep_fn or time.sleep)(2.0)
        return {**created_resp, "awaitingOwnerAgreement": True}
    if args.request_action == "approve":
        return client.decide_cluster_action_request(
            args.cluster_id,
            args.request_id,
            decision="approve",
            decision_note=args.decision_note,
        )
    return client.decide_cluster_action_request(
        args.cluster_id,
        args.request_id,
        decision="refuse",
        decision_note=args.decision_note,
    )


def _handle_clusters_maintenance_windows_online(
    args: argparse.Namespace,
    client: ForwardClient,
) -> dict[str, Any]:
    if args.mw_action == "list":
        return client.list_cluster_maintenance_windows(
            args.cluster_id,
            include_inactive=bool(args.include_inactive),
        )
    if args.mw_action == "create":
        return client.create_cluster_maintenance_window(
            args.cluster_id,
            approved_org_id=args.approved_org_id,
            allowed_actions=list(args.allowed_actions),
            allowed_machine_ids=list(args.allowed_machine_ids or []),
            starts_at=args.starts_at,
            ends_at=args.ends_at,
            reason=args.reason,
        )
    return client.revoke_cluster_maintenance_window(args.cluster_id, args.window_id)


def _handle_clusters_company_ops_online(
    args: argparse.Namespace,
    client: ForwardClient,
    *,
    sleep_fn: Callable[[float], None] | None,
) -> dict[str, Any]:
    if args.action == "shared":
        return client.list_shared_clusters(assigned_to_me=bool(args.assigned_to_me))
    if args.action == "connection-info":
        conn_owner = getattr(args, "connection_owner_org_id", None) or getattr(args, "act_for_org", None)
        return client.get_cluster_connection_info(args.cluster_id, owner_org_id=conn_owner)
    if args.action == "action-authority":
        return client.get_cluster_action_authority()
    if args.action == "requests":
        return _handle_clusters_requests_online(args, client, sleep_fn=sleep_fn)
    return _handle_clusters_maintenance_windows_online(args, client)


def _apply_cluster_acting_for(args: argparse.Namespace, client: ForwardClient) -> None:
    act_for = getattr(args, "act_for_org", None)
    act_req_id = getattr(args, "action_request_id", None)
    if act_for or act_req_id:
        client.set_acting_for(act_for, action_request_id=act_req_id)
        if act_for and not getattr(args, "quiet", False):
            caller_org = getattr(client, "_org_id", None) or "current-org"
            print(f"Acting for {act_for} (your organization: {caller_org})", file=sys.stderr)


def _handle_clusters_access_online(
    args: argparse.Namespace,
    client: ForwardClient,
    *,
    idem_key: str | None,
) -> dict[str, Any]:
    if args.access_action == "list":
        return client.list_cluster_access_delegations(
            args.cluster_id,
            child_org_id=getattr(args, "child_org_id", None),
            namespace=getattr(args, "namespace", None),
            include_revoked=bool(getattr(args, "include_revoked", False)),
        )
    if args.access_action == "invite":
        return client.create_cluster_access_delegation(
            args.cluster_id,
            subject=args.subject,
            namespace=args.namespace,
            role=args.role,
            subject_kind=args.subject_kind,
            tier=args.tier,
            child_org_id=getattr(args, "child_org_id", None),
            child_delegation_envelope=getattr(args, "child_delegation_envelope", None),
            idempotency_key=idem_key,
        )
    if args.access_action == "revoke":
        return client.revoke_cluster_access_delegation(
            args.cluster_id,
            args.delegation_id,
            child_org_id=getattr(args, "child_org_id", None),
        )
    if args.access_action == "companies":
        if args.company_action == "list":
            return client.list_cluster_company_approvals(
                args.cluster_id,
                include_inactive=bool(args.include_inactive),
            )
        if args.company_action == "approve":
            return client.grant_cluster_company_approval(
                args.cluster_id,
                approved_org_id=args.approved_org_id,
                access_level=args.access_level,
                scope_kind=args.scope_kind,
                expires_at=args.expires_at,
                allowed_namespaces=list(args.allowed_namespaces or []),
                shell_data_access_acknowledged=bool(args.acknowledge_shell_data_access),
                allow_service_accounts=bool(getattr(args, "allow_service_accounts", False)),
            )
        if args.company_action == "revoke":
            return client.revoke_cluster_company_approval(
                args.cluster_id,
                args.approval_id,
                reason=args.reason,
            )
        if args.company_action == "add-member":
            return client.assign_cluster_approval_member(
                args.cluster_id,
                args.approval_id,
                user_id=args.user_id,
                user_email=args.user_email,
                display_name=args.display_name,
                principal_type=str(getattr(args, "principal_type", "user") or "user"),
            )
        return client.remove_cluster_approval_member(
            args.cluster_id,
            args.approval_id,
            args.member_user_id,
        )
    if args.viewers_action == "list":
        return client.list_cluster_grafana_viewers(args.cluster_id)
    if args.viewers_action == "members":
        return client.list_cluster_grafana_members(args.cluster_id)
    if args.viewers_action == "grant":
        return client.grant_cluster_grafana_viewer(args.cluster_id, args.viewer_id)
    return client.revoke_cluster_grafana_viewer(args.cluster_id, args.viewer_id)


def _handle_reseller_command(
    args: argparse.Namespace,
    client: ForwardClient,
) -> dict[str, Any]:
    """Dispatch `forward reseller ...` subcommands cleanly."""
    if args.reseller_domain == "sub-orgs" and args.reseller_action == "create":
        return client.create_reseller_sub_org(
            {
                "childOrgId": args.child_org_id,
                "displayName": args.display_name,
            },
            grant_envelope=args.grant_envelope,
            child_delegation_envelope=args.child_delegation_envelope,
        )
    if args.reseller_domain == "allocations":
        if args.reseller_action == "list":
            return client.list_reseller_allocations(grant_envelope=args.grant_envelope)
        if args.reseller_action == "create":
            quota_doc = _read_structured_file(args.quota_file)
            storage_scope = quota_doc.get("storage_bucket_scope") or quota_doc.get("storageBucketScope")
            if storage_scope != "org_isolated":
                raise ValueError(
                    "ORG_ISOLATED_STORAGE_REQUIRED: reseller child quotaEnvelope must explicitly set "
                    "storage_bucket_scope='org_isolated'."
                )
            return client.create_reseller_allocation(
                args.child_org_id,
                {
                    "entitlementKey": args.entitlement_key,
                    "quotaEnvelope": quota_doc,
                },
                grant_envelope=args.grant_envelope,
                child_delegation_envelope=args.child_delegation_envelope,
            )
        if args.reseller_action == "reconcile":
            return client.reconcile_reseller_allocations(grant_envelope=args.grant_envelope)
    if args.reseller_domain == "links":
        if args.reseller_action == "list":
            return client.list_reseller_links(include_inactive=bool(args.include_inactive))
        return client.upsert_reseller_link(
            client_org_id=args.client_org_id,
            earning_model=args.earning_model,
            operating_role=args.operating_role,
            parent_contract_id=args.parent_contract_id,
            starts_at=args.starts_at,
            ends_at=args.ends_at,
        )
    if args.reseller_domain == "commissions":
        return client.get_reseller_commission_statement(currency=args.currency)
    if args.reseller_domain == "suspend":
        if not args.confirm:
            return {
                "status": "confirmation_required",
                "childOrgId": args.child_org_id,
                "reason": args.reason,
                "remediation": (
                    f"Re-run `forward reseller suspend {args.child_org_id} --confirm` "
                    "to revoke child access and cordon workloads."
                ),
            }
        return client.suspend_reseller_sub_org(
            args.child_org_id,
            reason=args.reason,
            grant_envelope=args.grant_envelope,
        )
    raise ValueError(f"Unhandled reseller subcommand: {args.reseller_domain}")


def _run_parsed_args(
    args: argparse.Namespace,
    *,
    client_override: ForwardClient | None = None,
    config_path: Path | None = None,
    sleep_fn: Callable[[float], None] | None = None,
) -> dict[str, Any]:
    if args.command == "login":
        return _handle_login(args, config_path=config_path)

    if args.command == "auth":
        if args.action == "login":
            return _handle_login(args, config_path=config_path)
        if args.action == "logout":
            active, profiles = _load_profiles_state(config_path=config_path)
            target = args.logout_profile or getattr(args, "profile", None) or os.getenv("FORWARD_PROFILE") or active
            removed = profiles.pop(target, None) is not None
            next_active = active if active in profiles else next(iter(profiles), DEFAULT_PROFILE_NAME)
            _save_profiles_state(next_active, profiles, config_path=config_path)
            return {"status": "logged_out", "profile": target, "removed": removed, "activeProfile": next_active}
        if args.action == "status":
            info = _resolve_credentials_info(args, config_path=config_path)
            path = config_path or CONFIG_PATH
            return {
                "authenticated": bool(info["api_key"]),
                "profile": info["profile"],
                "apiKeyMasked": mask_secret(info["api_key"]),
                "apiKeySource": info["api_key_source"],
                "hasGridToken": bool(info["grid_token"]),
                "orgId": info["org_id"],
                "baseUrl": info["base_url"],
                "gridBaseUrl": info["grid_base_url"],
                "configPath": str(path),
                "configExists": path.is_file(),
            }

    if args.command == "context":
        active, profiles = _load_profiles_state(config_path=config_path)
        if args.action == "list":
            return {
                "activeProfile": active,
                "profiles": [
                    {
                        "name": name,
                        "active": name == active,
                        "baseUrl": cfg.get("base_url", DEFAULT_BASE_URL),
                        "gridBaseUrl": cfg.get("grid_base_url", DEFAULT_GRID_BASE_URL),
                        "orgId": cfg.get("org_id"),
                        "authenticated": bool(cfg.get("api_key")),
                    }
                    for name, cfg in sorted(profiles.items())
                ],
            }
        if args.action == "current":
            effective = getattr(args, "profile", None) or os.getenv("FORWARD_PROFILE") or active
            cur = profiles.get(effective, {})
            return {
                "activeProfile": effective,
                "storedActiveProfile": active,
                "baseUrl": cur.get("base_url", DEFAULT_BASE_URL),
                "gridBaseUrl": cur.get("grid_base_url", DEFAULT_GRID_BASE_URL),
                "orgId": cur.get("org_id"),
                "authenticated": bool(cur.get("api_key")),
            }
        if args.action == "use":
            if args.profile_name not in profiles:
                raise ValueError(f"Unknown profile {args.profile_name!r}; available: {sorted(profiles)}")
            _save_profiles_state(args.profile_name, profiles, config_path=config_path)
            return {"status": "switched", "activeProfile": args.profile_name}
        if args.action == "set":
            target = getattr(args, "profile", None) or os.getenv("FORWARD_PROFILE") or active or DEFAULT_PROFILE_NAME
            cur = dict(profiles.get(target, {}))
            if args.ctx_org_id is not None:
                cur["org_id"] = args.ctx_org_id
            if args.ctx_base_url is not None:
                cur["base_url"] = args.ctx_base_url
            if args.ctx_grid_url is not None:
                cur["grid_base_url"] = args.ctx_grid_url
            profiles[target] = cur
            saved = _save_profiles_state(target, profiles, config_path=config_path)
            return {
                "status": "updated",
                "profile": target,
                "configPath": str(saved),
                "orgId": cur.get("org_id"),
                "baseUrl": cur.get("base_url", DEFAULT_BASE_URL),
                "gridBaseUrl": cur.get("grid_base_url", DEFAULT_GRID_BASE_URL),
            }

    if args.command == "capabilities" and args.offline:
        out_cap: dict[str, Any] = {
            "mode": "offline",
            "workflows": [wf.to_dict() for wf in CUSTOMER_WORKFLOW_INVENTORY],
        }
        if args.scorecard:
            out_cap["scorecard"] = compute_coverage_scorecard()
        return out_cap

    if args.command == "local":
        return handle_local_command(args)

    if args.command == "qualify":
        if args.action == "scorecard":
            raw_doc = _read_structured_file(args.results)
            wf_results = raw_doc.get("results", raw_doc.get("workflows", []))
            if not isinstance(wf_results, list):
                raise ValueError("INVALID_QUALIFICATION_INPUT: expected 'results' list in JSON file.")
            neg_controls = raw_doc.get("negativeControls")
            wheel = Path(args.wheel_path).expanduser() if args.wheel_path else None
            scorecard = evaluate_release_qualification(
                wf_results,
                cli_version=__version__,
                sdk_version=__version__,
                server_version=args.server_version or raw_doc.get("serverVersion"),
                docs_version=args.docs_version or raw_doc.get("docsVersion"),
                environment=args.environment,
                wheel_path=wheel,
                negative_controls=neg_controls if isinstance(neg_controls, dict) else None,
            )
            if args.markdown_out:
                md_path = Path(args.markdown_out).expanduser()
                md_path.parent.mkdir(parents=True, exist_ok=True)
                md_path.write_text(render_scorecard_markdown(scorecard), encoding="utf-8")
                scorecard["markdownPath"] = str(md_path)
            return scorecard
        if args.action == "docs-parity":
            doc_paths = [Path(p).expanduser() for p in (args.docs_paths or [])]
            if not doc_paths:
                # Installed wheels have no checkout. Never silently validate
                # unrelated files from the caller's working directory.
                package = Path(__file__).resolve().parent
                root = package / "_examples"
                guide = root / "forward-cli.md"
                if not root.exists() and package.parent.name == "src":
                    root = package.parent.parent
                    guide = root / "tests" / "fixtures" / "fwdi_site_forward_cli.md"
                doc_paths = [root / "README.md", guide, *sorted((root / "recipes").glob("*.sh"))]
            return verify_docs_parity(doc_paths, parser_factory=build_parser)

    if args.command == "clusters" and args.action == "helm" and args.helm_action in {"preflight", "check"}:
        if args.manifest_path == "-":
            raw_text = sys.stdin.read()
        else:
            mpath = Path(args.manifest_path)
            if not mpath.is_file():
                raise FileNotFoundError(f"Rendered manifest file not found: {mpath}")
            raw_text = mpath.read_text(encoding="utf-8")
        level: NodeAccessLevel = args.node_access_level
        if getattr(args, "suggest_values", False) or getattr(args, "cluster_id", None):
            kc_override = Path(args.kubeconfig).expanduser() if getattr(args, "kubeconfig", None) else None
            if kc_override is None and getattr(args, "cluster_id", None):
                kc_override = cluster_kubeconfig_path(args.cluster_id)
            live_crds = _discover_live_cluster_crds(kc_override)
            suggested = suggest_helm_values_diff(
                raw_text,
                cluster_id=getattr(args, "cluster_id", None),
                installed_crds=live_crds,
                node_access_level=level,
                target_namespace=getattr(args, "namespace", "workloads"),
            )
            if args.strict and not suggested["compatible"]:
                raise ValueError(
                    f"HELM_PREFLIGHT_FAILED: verdict={suggested['verdict']!r} "
                    f"with {suggested['findingCount']} policy finding(s)."
                )
            return suggested
        report = analyze_rendered_helm_text(
            raw_text,
            node_access_level=level,
            require_explicit_approved_shape_selector=bool(getattr(args, "require_approved_shape", False)),
        )
        if args.strict and report.verdict != "compatible":
            raise ValueError(
                f"HELM_PREFLIGHT_FAILED: verdict={report.verdict!r} with {len(report.findings)} policy finding(s)."
            )
        return report.to_dict()

    if args.command == "clusters" and args.action == "helm" and args.helm_action == "post-renderer":
        if args.input_path == "-":
            raw_text = sys.stdin.read()
        else:
            ipath = Path(args.input_path)
            if not ipath.is_file():
                raise FileNotFoundError(f"Rendered manifest file not found: {ipath}")
            raw_text = ipath.read_text(encoding="utf-8")
        prof: AdaptationProfile = args.profile
        adapted = adapt_rendered_helm_manifests(raw_text, profile=prof)
        summary = adapted.to_summary_dict()
        if args.audit_file:
            audit_path = Path(args.audit_file).expanduser()
            audit_path.parent.mkdir(parents=True, exist_ok=True)
            audit_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(
            f"[fwdi post-renderer] profile={prof} changes={len(adapted.changes)}",
            file=sys.stderr,
        )
        if args.dry_run_diff:
            return summary
        return {**summary, "renderedYaml": adapted.rendered_yaml, "_raw_stdout": adapted.rendered_yaml}

    if args.command == "clusters" and args.action == "helm" and args.helm_action in {"install", "upgrade"}:
        lvl: NodeAccessLevel = args.node_access_level
        return run_managed_helm_install(
            release=args.release,
            chart=args.chart,
            namespace=args.namespace,
            create_namespace=bool(args.create_namespace),
            version=args.chart_version,
            values_files=list(args.values_files or []),
            set_values=list(args.set_values or []),
            kubeconfig=args.kubeconfig,
            kube_context=args.kube_context,
            kube_as_user=args.kube_as_user,
            node_access_level=lvl,
            adapt=args.adapt,
            dry_run=bool(args.dry_run),
            skip_server_dry_run=bool(args.skip_server_dry_run),
            wait=bool(args.wait),
            timeout=args.timeout,
        )

    if args.command == "clusters" and args.action == "explain":
        raw_err = sys.stdin.read() if args.error_text == "-" else str(args.error_text)
        return explain_policy_error(raw_err)

    if args.command == "clusters" and args.action == "exec-credential":
        state_dir = Path(args.state_dir).expanduser() if getattr(args, "state_dir", None) else None
        return resolve_exec_credential(args.cluster_id, base_dir=state_dir)

    if args.command == "clusters" and args.action == "auth-oidc":
        return _handle_clusters_auth_oidc(args)

    if args.command == "clusters" and args.action == "tunnel":
        state_dir = Path(args.state_dir).expanduser() if getattr(args, "state_dir", None) else None
        if args.tunnel_action == "start":
            return start_cluster_tunnel(
                args.cluster_id,
                bastion=args.bastion,
                bastion_user=args.bastion_user,
                target_host=args.target_host,
                target_port=int(args.target_port),
                local_port=int(args.local_port),
                identity_file=args.identity_file,
                base_dir=state_dir,
            )
        if args.tunnel_action == "status":
            return get_cluster_tunnel_status(args.cluster_id, base_dir=state_dir)
        if args.tunnel_action == "stop":
            return stop_cluster_tunnel(args.cluster_id, base_dir=state_dir)

    if args.command == "clusters" and args.action == "connect":
        if args.auth_mode == "google_oidc" or (args.auth_mode == "oikos_oidc" and args.api_server):
            return _handle_clusters_connect_direct_oidc(args)
        if args.oidc_resource is not None:
            raise ValueError(
                "--oidc-resource requires direct OIDC with --api-server; managed kubeconfigs set their own resource."
            )

    if args.command == "clusters" and args.action == "doctor" and getattr(args, "local_only", False):
        state_dir = Path(args.state_dir).expanduser() if getattr(args, "state_dir", None) else None
        kc_dir = Path(args.kubeconfig_dir).expanduser() if getattr(args, "kubeconfig_dir", None) else None
        kc_file = (
            Path(args.kubeconfig).expanduser()
            if getattr(args, "kubeconfig", None)
            else cluster_kubeconfig_path(args.cluster_id, base_dir=state_dir, kubeconfig_dir=kc_dir)
        )
        ref_id = "diag-" + hashlib.sha256(f"{args.cluster_id}:local".encode()).hexdigest()[:12]
        local_checks: list[dict[str, Any]] = [
            {
                "check": "local_kubeconfig_context",
                "status": "pass" if kc_file.is_file() else "fail",
                "detail": str(kc_file) if kc_file.is_file() else "Not configured locally",
                "remediation": (
                    ""
                    if kc_file.is_file()
                    else f"Run `forward clusters connect {args.cluster_id}` to configure kubeconfig."
                ),
            }
        ]
        local_checks.extend(
            run_live_cluster_doctor_checks(
                args.cluster_id,
                kubeconfig_path=kc_file,
                base_dir=state_dir,
            )
        )
        return _redact_sensitive_payload(
            {
                "clusterId": args.cluster_id,
                "referenceId": ref_id,
                "healthy": all(c["status"] != "fail" for c in local_checks),
                "redacted": True,
                "tailscaleRequired": False,
                "checks": local_checks,
            }
        )

    if args.command == "clusters" and args.action == "disconnect":
        state_dir = Path(args.state_dir).expanduser() if getattr(args, "state_dir", None) else None
        kc_dir = Path(args.kubeconfig_dir).expanduser() if getattr(args, "kubeconfig_dir", None) else None
        target_kc = cluster_kubeconfig_path(args.cluster_id, base_dir=state_dir, kubeconfig_dir=kc_dir)
        removed = False
        if target_kc.is_file():
            target_kc.unlink()
            removed = True
        merged_removed = False
        if getattr(args, "merged_kubeconfig", None):
            merged_removed = remove_fwdi_context_from_kubeconfig(Path(args.merged_kubeconfig), args.cluster_id)
        creds_purged = False
        if getattr(args, "purge_credentials", False):
            for p in (
                cluster_credential_path(args.cluster_id, base_dir=state_dir),
                cluster_metadata_path(args.cluster_id, base_dir=state_dir),
            ):
                if p.is_file():
                    p.unlink()
                    creds_purged = True
        return {
            "status": "disconnected",
            "clusterId": args.cluster_id,
            "kubeconfigPath": str(target_kc),
            "localKubeconfigRemoved": removed,
            "mergedContextRemoved": merged_removed,
            "credentialsPurged": creds_purged,
            "scope": "local_only",
            "unrelatedContextsPreserved": True,
            "serverRevocationNote": (
                "Local FWDI-managed kubeconfig removed; server-side OIDC access is revoked via WorkOS/Workspace org "
                "membership removal or Console session revocation."
            ),
        }

    if args.command == "clusters" and args.action == "addons":
        offline_addon = _maybe_handle_clusters_addons_offline(args)
        if offline_addon is not None:
            return offline_addon

    if args.command == "clusters" and args.action == "access" and args.access_action in {"invite", "list", "revoke"}:
        offline_access = _maybe_handle_clusters_access_offline(args)
        if offline_access is not None:
            return offline_access

    client = _resolve_client(args, client_override=client_override, config_path=config_path)
    should_close = client_override is None
    idem_key: str | None = getattr(args, "idempotency_key", None)
    try:
        if args.command == "auth" and args.action == "whoami":
            info = _resolve_credentials_info(args, config_path=config_path)
            entitlements: dict[str, Any] | None = None
            ent_error: str | None = None
            try:
                entitlements = client.get_entitlements_summary()
            except Exception as exc:
                ent_error = str(exc)
            return redact_mapping(
                {
                    "profile": info["profile"],
                    "apiKeyMasked": mask_secret(info["api_key"]),
                    "apiKeySource": info["api_key_source"],
                    "orgId": (entitlements or {}).get("organizationId") or info["org_id"],
                    "grantedKeys": (entitlements or {}).get("grantedKeys", []),
                    "entitlementLookupWarning": ent_error,
                    "baseUrl": client.base_url,
                    "gridBaseUrl": client.grid_base_url,
                }
            )

        if args.command == "capabilities":
            granted_keys: list[str] | None = None
            entitlements_payload: dict[str, Any] | None = None
            warning: str | None = None
            try:
                entitlements_payload = client.get_entitlements_summary()
                raw_keys = entitlements_payload.get("grantedKeys")
                if isinstance(raw_keys, list):
                    granted_keys = [str(k) for k in raw_keys]
            except Exception as exc:
                warning = str(exc)
            result_cap: dict[str, Any] = {
                "organizationId": (entitlements_payload or {}).get("organizationId"),
                "grantedKeys": granted_keys,
                "workflows": [wf.to_dict() for wf in CUSTOMER_WORKFLOW_INVENTORY],
            }
            if warning:
                result_cap["entitlementLookupWarning"] = warning
            if args.scorecard:
                result_cap["scorecard"] = compute_coverage_scorecard(granted_keys)
            return result_cap

        if args.command == "doctor":
            info = _resolve_credentials_info(args, config_path=config_path)
            cfg_path = config_path or CONFIG_PATH
            checks: list[dict[str, Any]] = []
            if cfg_path.is_file():
                mode = stat.S_IMODE(cfg_path.stat().st_mode)
                perms_ok = (mode & 0o077) == 0
                checks.append(
                    {
                        "name": "config_permissions",
                        "status": "pass" if perms_ok else "warn",
                        "detail": f"{cfg_path} mode={oct(mode)}" + ("" if perms_ok else " (recommend chmod 600)"),
                    }
                )
            else:
                checks.append({"name": "config_file", "status": "info", "detail": f"Not present at {cfg_path}"})
            checks.append(
                {
                    "name": "credentials",
                    "status": "pass" if info["api_key"] else "warn",
                    "detail": (
                        f"source={info['api_key_source']} key={mask_secret(info['api_key'])}"
                        if info["api_key"]
                        else "No API key configured; set FORWARD_API_KEY or run `forward auth login`"
                    ),
                }
            )
            for tool_bin in ("kubectl", "helm"):
                resolved_bin = shutil.which(tool_bin)
                checks.append(
                    {
                        "name": f"binary:{tool_bin}",
                        "status": "pass" if resolved_bin else "info",
                        "detail": resolved_bin or f"{tool_bin} not found in PATH (optional for cluster ops)",
                    }
                )
            if not args.offline:
                try:
                    health_res = client.health()
                    checks.append({"name": "inference_api_health", "status": "pass", "detail": str(health_res)})
                except Exception as exc:
                    checks.append({"name": "inference_api_health", "status": "fail", "detail": str(exc)})
            overall_ok = all(c["status"] != "fail" for c in checks)
            return {
                "ok": overall_ok,
                "version": __version__,
                "profile": info["profile"],
                "baseUrl": client.base_url,
                "gridBaseUrl": client.grid_base_url,
                "checks": checks,
            }

        if args.command == "usage":
            if args.action == "summary":
                return client.get_usage_summary(from_ts=args.from_ts, to_ts=args.to_ts)
            if args.action == "alerts":
                return client.get_usage_alerts()
            if args.action == "quota":
                return client.get_usage_quota()
            if args.action == "run":
                return client.get_run_usage(args.run_id)
            if args.action == "check":
                return client.check_usage_authorization(
                    estimated_acu=args.estimated_acu,
                    estimated_credits=args.estimated_credits,
                )
            if args.action == "export":
                csv_text = client.export_usage_csv(from_ts=args.from_ts, to_ts=args.to_ts)
                summary_rec: dict[str, Any] | None = None
                try:
                    summary_rec = client.get_usage_summary(from_ts=args.from_ts, to_ts=args.to_ts)
                except Exception:
                    summary_rec = None
                parsed_exp = parse_usage_export(
                    csv_text,
                    from_ts=args.from_ts,
                    to_ts=args.to_ts,
                    summary=summary_rec,
                )
                if args.output_path:
                    out_p = Path(args.output_path).expanduser()
                    out_p.parent.mkdir(parents=True, exist_ok=True)
                    if args.export_format == "csv":
                        out_p.write_text(csv_text, encoding="utf-8")
                    else:
                        out_copy = {k: v for k, v in parsed_exp.items() if k != "csv"}
                        out_p.write_text(json.dumps(out_copy, indent=2) + "\n", encoding="utf-8")
                    parsed_exp["outputPath"] = str(out_p)
                if args.export_format == "csv" and not args.output_path:
                    return {**parsed_exp, "_raw_stdout": csv_text}
                parsed_exp.pop("csv", None)
                return parsed_exp

        if args.command in {"service-accounts", "sa"}:
            return _handle_service_accounts(args, client)

        if args.command == "keys":
            if args.action == "list":
                return redact_mapping(client.list_keys())
            if args.action == "create":
                created = client.create_key(args.name, purpose=args.purpose, idempotency_key=idem_key)
                raw_key = created.get("key")
                nested_key: dict[str, Any] = raw_key if isinstance(raw_key, dict) else {}
                raw_key_str = raw_key if isinstance(raw_key, str) else ""
                raw_secret = str(
                    created.get("secret")
                    or created.get("apiKey")
                    or raw_key_str
                    or nested_key.get("secret")
                    or created.get("token")
                    or ""
                ).strip()
                key_id = str(
                    created.get("id") or created.get("keyId") or nested_key.get("id") or nested_key.get("keyId") or ""
                )
                secret_file: str | None = None
                if args.secret_out and raw_secret:
                    written = write_one_time_secret_file(
                        Path(args.secret_out),
                        key_id=key_id,
                        secret=raw_secret,
                        name=args.name,
                        purpose=args.purpose,
                    )
                    secret_file = str(written)
                out_key = redact_mapping(created)
                if secret_file:
                    out_key["secretFile"] = secret_file
                    out_key["secretDelivery"] = "protected_file_0600"
                else:
                    out_key["secretDelivery"] = "masked_stdout_use_secret_out"
                return out_key
            if args.action == "rotate":

                def _verify_new_key(new_secret: str) -> dict[str, Any]:
                    if client_override is not None:
                        return client.list_models()
                    probe = ForwardClient(
                        base_url=client.base_url,
                        api_key=new_secret,
                        grid_base_url=client.grid_base_url,
                        org_id=client._org_id,
                    )
                    try:
                        return probe.list_models()
                    finally:
                        probe.close()

                return rotate_workspace_key(
                    create_fn=lambda: client.create_key(args.name, purpose=args.purpose, idempotency_key=idem_key),
                    verify_fn=_verify_new_key,
                    revoke_fn=client.revoke_key,
                    old_key_id=args.old_key_id,
                    secret_out=Path(args.secret_out) if args.secret_out else None,
                )
            if args.action == "revoke":
                return client.revoke_key(args.key_id)

        if args.command == "onboarding":
            if args.action == "status":
                return client.get_onboarding_status()
            if args.action == "complete":
                return client.complete_onboarding(invite_code=args.invite_code)

        if args.command == "settings":
            if args.action == "get":
                return redact_mapping(client.get_organization_settings())
            if args.action == "set":
                return redact_mapping(client.update_organization_settings(name=args.name))

        if args.command == "policy":
            get_fn = client.get_governance_policy if args.policy_domain == "governance" else client.get_routing_policy
            put_fn = (
                client.update_governance_policy if args.policy_domain == "governance" else client.update_routing_policy
            )
            if args.policy_action == "get":
                return get_fn()
            proposed_pol = _read_structured_file(args.policy_file)
            current_pol = get_fn()
            diff_res = compute_policy_diff(current_pol, proposed_pol, policy_name=args.policy_domain)
            if args.policy_action == "diff" or getattr(args, "dry_run", False):
                return {**diff_res, "applied": False}
            saved_pol = put_fn(proposed_pol)
            return {**diff_res, "applied": True, "savedPolicy": saved_pol}

        if args.command == "audit":
            if args.action == "export":
                raw_audit = client.export_audit(fmt=args.export_format)
                if args.output_path:
                    aud_path = Path(args.output_path).expanduser()
                    aud_path.parent.mkdir(parents=True, exist_ok=True)
                    aud_path.write_text(raw_audit, encoding="utf-8")
                    return {
                        "status": "exported",
                        "format": args.export_format,
                        "outputPath": str(aud_path),
                        "bytes": len(raw_audit.encode("utf-8")),
                        "sha256": "sha256:" + hashlib.sha256(raw_audit.encode("utf-8")).hexdigest(),
                    }
                return {
                    "status": "exported",
                    "format": args.export_format,
                    "bytes": len(raw_audit.encode("utf-8")),
                    "_raw_stdout": raw_audit,
                }
            if args.action == "status":
                return client.get_org_audit_logs_config()
            if args.action == "enable":
                cats = (
                    [c.strip() for c in str(args.categories).split(",") if c.strip()]
                    if getattr(args, "categories", None)
                    else None
                )
                return client.update_org_audit_logs_config(
                    streaming_enabled=True,
                    include_categories=cats,
                    flush_interval_seconds=args.flush_interval_seconds,
                    retention_days=args.retention_days,
                )
            if args.action == "disable":
                return client.update_org_audit_logs_config(streaming_enabled=False)
            if args.action == "sinks":
                sact = args.org_audit_sinks_action
                if sact == "list":
                    return client.list_org_audit_logs_sinks()
                if sact == "create":
                    return client.create_org_audit_logs_sink(
                        name=args.name,
                        sink_type=args.sink_type,
                        bucket=args.bucket,
                        prefix=args.prefix,
                        auth_mode=args.org_audit_auth_mode,
                        wif_audience=args.wif_audience,
                        wif_service_account_email=args.wif_service_account,
                        region=args.region,
                        role_arn=args.role_arn,
                        url=args.url,
                        secret_ref=args.secret_ref,
                        idempotency_key=getattr(args, "idempotency_key", None),
                    )
                if sact == "verify":
                    return client.verify_org_audit_logs_sink(args.sink_id)
                if sact == "delete":
                    return client.delete_org_audit_logs_sink(args.sink_id)
                if sact == "flush":
                    return client.flush_org_audit_logs_sinks()
            if args.action == "events":
                if args.output_path:
                    raw_ev = client.export_org_audit_logs_events(
                        fmt=args.export_format,
                        category=args.category,
                        service=args.service,
                        action=args.event_action,
                        actor=args.actor,
                        resource_type=args.resource_type,
                        resource_id=args.resource_id,
                        since=args.since,
                        until=args.until,
                        limit=args.limit,
                    )
                    ev_path = Path(args.output_path).expanduser()
                    ev_path.parent.mkdir(parents=True, exist_ok=True)
                    ev_path.write_text(raw_ev, encoding="utf-8")
                    return {
                        "status": "exported",
                        "format": args.export_format,
                        "outputPath": str(ev_path),
                        "bytes": len(raw_ev.encode("utf-8")),
                        "sha256": "sha256:" + hashlib.sha256(raw_ev.encode("utf-8")).hexdigest(),
                    }
                return client.query_org_audit_logs_events(
                    category=args.category,
                    service=args.service,
                    action=args.event_action,
                    actor=args.actor,
                    resource_type=args.resource_type,
                    resource_id=args.resource_id,
                    since=args.since,
                    until=args.until,
                    cursor=args.cursor,
                    limit=args.limit,
                )

        if args.command == "webhooks" and args.webhook_domain == "quota":
            if args.webhook_action == "set":
                return client.register_quota_webhook(args.url)
            if args.webhook_action == "test":
                return client.test_quota_webhook()

        if args.command == "status":
            return client.get_public_status()

        if args.command == "support":
            return _handle_support_command(args, client=client, config_path=config_path)

        phase1_res = handle_phase1_command(args, client=client, idem_key=idem_key)
        if phase1_res is not None:
            return phase1_res

        phase2_res = handle_phase2_command(args, client=client, idem_key=idem_key)
        if phase2_res is not None:
            return phase2_res

        secops_res = handle_secops_command(args, client=client, idem_key=idem_key)
        if secops_res is not None:
            return secops_res

        pods_res = handle_compute_pods_command(args, client=client, idem_key=idem_key)
        if pods_res is not None:
            return pods_res

        if args.command == "agent":
            if args.action == "catalog":
                return client.get_agent_catalog()
            if args.action == "estimate":
                return client.estimate_agent_run(
                    goal=args.goal,
                    tools=args.tools,
                    tier_policy=args.tier_policy,
                )
            if args.action == "run":
                structured: dict[str, Any] = {}
                if getattr(args, "input_path", None):
                    if args.input_path == "-":
                        raw_in = sys.stdin.read()
                    else:
                        in_path = Path(args.input_path)
                        if not in_path.is_file():
                            raise FileNotFoundError(f"Agent input JSON file not found: {in_path}")
                        raw_in = in_path.read_text(encoding="utf-8")
                    loaded_in = json.loads(raw_in)
                    if not isinstance(loaded_in, dict):
                        raise ValueError("INVALID_AGENT_INPUT: --input payload must be a JSON object.")
                    structured = loaded_in
                goal_text = args.goal or str(structured.get("goal") or "").strip()
                if not goal_text:
                    raise ValueError(
                        "MISSING_AGENT_GOAL: supply --goal or a JSON object containing 'goal' via --input."
                    )
                merged_tools = list(args.tools or structured.get("tools") or [])
                merged_budget: dict[str, Any] | None = (
                    dict(structured["budget"]) if isinstance(structured.get("budget"), dict) else None
                )
                if getattr(args, "deadline_seconds", None) is not None:
                    merged_budget = dict(merged_budget or {})
                    merged_budget["max_wall_clock_s"] = int(args.deadline_seconds)
                merged_max_acu = args.max_acu if args.max_acu is not None else structured.get("maxAcu")
                if merged_max_acu is not None and merged_budget is not None:
                    merged_budget = dict(merged_budget)
                    merged_budget["max_acu"] = float(merged_max_acu)
                    merged_budget.pop("max_credits", None)
                merged_context = structured.get("context") if isinstance(structured.get("context"), dict) else None
                run_res = client.delegate_agent_run(
                    goal=goal_text,
                    agent_id=str(args.agent_id or structured.get("agentId") or "forward_triage"),
                    tools=merged_tools,
                    budget=merged_budget,
                    max_acu=float(merged_max_acu) if merged_max_acu is not None else None,
                    grounding=str(args.grounding or structured.get("grounding") or "strict"),
                    latency_class=str(args.latency_class or structured.get("latencyClass") or "standard"),
                    context=merged_context,
                    idempotency_key=idem_key,
                )
                raw_run = run_res.get("run")
                nested_run: dict[str, Any] = raw_run if isinstance(raw_run, dict) else {}
                run_id = str(
                    run_res.get("runId")
                    or run_res.get("run_id")
                    or run_res.get("id")
                    or nested_run.get("runId")
                    or nested_run.get("run_id")
                    or nested_run.get("id")
                    or ""
                )
                final_run = nested_run if nested_run else run_res
                if args.follow and run_id and not _is_agent_stop_status(final_run):
                    poll_kwargs: dict[str, Any] = {
                        "interval_seconds": args.poll_interval,
                        "timeout_seconds": args.timeout,
                    }
                    if sleep_fn is not None:
                        poll_kwargs["sleep_fn"] = sleep_fn
                    final_run = poll_until_terminal(
                        lambda: client.get_agent_run(run_id),
                        is_terminal=_is_agent_stop_status,
                        **poll_kwargs,
                    )
                st_lower = str(final_run.get("status") or "").strip().lower()
                if st_lower in {"interrupted", "awaiting_approval"} and run_id:
                    final_run = {
                        **final_run,
                        "approvalRequired": True,
                        "resumeCommand": f"forward agent resume {run_id} --decision approve",
                    }
                return final_run
            if args.action == "runs":
                if args.runs_action == "list":
                    return client.list_agent_runs(limit=args.limit)
                if args.runs_action == "get":
                    return client.get_agent_run(args.run_id)
                if args.runs_action == "lookup":
                    return client.get_agent_run_by_idempotency_key(args.key)
            if args.action == "status":
                return client.get_agent_run(args.run_id)
            if args.action == "receipt":
                return client.get_agent_receipt(args.run_id)
            if args.action == "resume":
                return client.resume_agent_run(args.run_id, decision=args.decision, note=args.note)
            if args.action == "cancel":
                return client.cancel_agent_run(args.run_id)

        if args.command == "mcp":
            if args.action == "list":
                return _redact_sensitive_payload(client.list_mcp_servers())
            if args.action == "verify":
                return _redact_sensitive_payload(client.verify_mcp_server(args.server_id))
            if args.action == "disconnect":
                return _redact_sensitive_payload(client.disconnect_mcp_server(args.server_id))

        if args.command == "vault":
            if args.action == "list":
                return _redact_sensitive_payload(client.list_vaults())
            if args.action == "get":
                return _redact_sensitive_payload(client.get_vault(args.vault_id))
            if args.action == "files":
                return _redact_sensitive_payload(client.list_vault_files(args.vault_id))
            if args.action == "upload":
                return _redact_sensitive_payload(
                    client.upload_vault_file(
                        args.vault_id,
                        args.path,
                        content_type=args.content_type,
                        max_bytes=max(1, int(args.max_mb)) * 1024 * 1024,
                    )
                )
            if args.action == "delete-file":
                return _redact_sensitive_payload(client.delete_vault_file(args.vault_id, args.file_id))

        if args.command == "clusters":
            _apply_cluster_acting_for(args, client)
            if args.action == "list":
                return client.list_clusters()
            if args.action == "get":
                return client.get_cluster(args.cluster_id)
            if args.action in {"kubeconfig", "connect"}:
                kc_res = client.get_cluster_kubeconfig(args.cluster_id, auth_mode=args.auth_mode)
                kc_yaml = kc_res.get("kubeconfig") or kc_res.get("kubeconfigYaml") or kc_res.get("yaml")
                out_path_str = args.out
                state_dir = Path(args.state_dir).expanduser() if getattr(args, "state_dir", None) else None
                if args.action == "connect" and not out_path_str:
                    out_path_str = str(cluster_kubeconfig_path(args.cluster_id, base_dir=state_dir))
                if out_path_str and isinstance(kc_yaml, str) and kc_yaml.strip():
                    if args.action == "connect":
                        kc_yaml = apply_kubeconfig_overrides(
                            kc_yaml,
                            impersonate_user=getattr(args, "impersonate_user", None),
                            impersonate_groups=list(getattr(args, "impersonate_groups", None) or []),
                            namespace=getattr(args, "namespace", None),
                            server_override=getattr(args, "api_server", None),
                            tls_server_name=getattr(args, "tls_server_name", None),
                        )
                    out_path = Path(out_path_str).expanduser()
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    out_path.write_text(kc_yaml, encoding="utf-8")
                    try:
                        out_path.chmod(0o600)
                    except OSError:
                        pass
                    conn_out: dict[str, Any] = {
                        "status": "connected",
                        "clusterId": args.cluster_id,
                        "authMode": args.auth_mode,
                        "kubeconfigPath": str(out_path),
                        "exportCommand": f"export KUBECONFIG={shlex.quote(str(out_path))}",
                        "tailscaleRequired": False,
                    }
                    if args.action == "connect" and getattr(args, "impersonate_user", None):
                        conn_out["impersonateUser"] = args.impersonate_user
                    if args.action == "connect" and getattr(args, "merge_kubeconfig", None):
                        loaded_kc = yaml.safe_load(kc_yaml)
                        if isinstance(loaded_kc, dict):
                            conn_out["merge"] = merge_fwdi_context_into_kubeconfig(
                                Path(args.merge_kubeconfig),
                                loaded_kc,
                                set_current_context=bool(getattr(args, "use_context", False)),
                            )
                    return conn_out
                return kc_res
            if args.action == "ssh":
                return client.get_cluster_ssh(args.cluster_id)
            if args.action == "quote":
                return client.quote_cluster(
                    {
                        "acceleratorType": args.accelerator_type,
                        "xpuCount": args.xpu_count,
                        "termMonths": args.term_months,
                        "region": args.region,
                        "isolationTier": args.isolation_tier,
                    }
                )
            if args.action == "validation" and args.validation_action == "list":
                return client.list_cluster_validation_runs(args.cluster_id)
            if args.action == "logs":
                return client.get_cluster_logs(args.cluster_id)
            if args.action == "health":
                obs_data: dict[str, Any] | None = None
                prov_data: dict[str, Any] | None = None
                obs_err: str | None = None
                prov_err: str | None = None
                try:
                    obs_data = client.get_cluster_observability(args.cluster_id)
                except Exception as exc:
                    obs_err = sanitize_support_text(str(exc))
                try:
                    prov_data = client.get_cluster_provisioning_status(args.cluster_id)
                except Exception as exc:
                    prov_err = sanitize_support_text(str(exc))
                live_health: list[dict[str, Any]] | None = None
                if getattr(args, "live", False) or getattr(args, "kubeconfig", None):
                    sd = Path(args.state_dir).expanduser() if getattr(args, "state_dir", None) else None
                    kd = Path(args.kubeconfig_dir).expanduser() if getattr(args, "kubeconfig_dir", None) else None
                    kc_h = (
                        Path(args.kubeconfig).expanduser()
                        if getattr(args, "kubeconfig", None)
                        else cluster_kubeconfig_path(args.cluster_id, base_dir=sd, kubeconfig_dir=kd)
                    )
                    live_health = run_live_cluster_doctor_checks(args.cluster_id, kubeconfig_path=kc_h, base_dir=sd)
                return _redact_sensitive_payload(
                    {
                        "clusterId": args.cluster_id,
                        "observability": obs_data,
                        "observabilityWarning": obs_err,
                        "provisioningStatus": prov_data,
                        "provisioningWarning": prov_err,
                        "liveChecks": live_health,
                    }
                )
            if args.action == "events":
                logs_payload: dict[str, Any] | None = None
                logs_err: str | None = None
                try:
                    logs_payload = client.get_cluster_logs(args.cluster_id)
                except Exception as exc:
                    logs_err = sanitize_support_text(str(exc))
                live_events: list[str] = []
                if getattr(args, "live", False) or getattr(args, "kubeconfig", None):
                    kc_e = (
                        Path(args.kubeconfig).expanduser()
                        if getattr(args, "kubeconfig", None)
                        else cluster_kubeconfig_path(args.cluster_id)
                    )
                    if kc_e.is_file() and shutil.which("kubectl"):
                        kcmd = [
                            "kubectl",
                            "--kubeconfig",
                            str(kc_e),
                            "get",
                            "events",
                            "--field-selector",
                            "type=Warning",
                        ]
                        if getattr(args, "namespace", None):
                            kcmd.extend(["-n", args.namespace])
                        else:
                            kcmd.append("-A")
                        kcmd.extend(
                            [
                                "-o",
                                "custom-columns=LASTSEEN:.lastTimestamp,NS:.metadata.namespace,REASON:.reason,MSG:.message",
                            ]
                        )
                        proc = subprocess.run(kcmd, capture_output=True, text=True, timeout=15, check=False)
                        if proc.returncode == 0:
                            live_events = [sanitize_support_text(line) for line in proc.stdout.splitlines()[:50]]
                return _redact_sensitive_payload(
                    {
                        "clusterId": args.cluster_id,
                        "redacted": True,
                        "controlPlaneLogs": logs_payload,
                        "controlPlaneWarning": logs_err,
                        "liveWarningEvents": live_events,
                    }
                )
            if args.action == "sla":
                snap = client.get_cluster_contract_delivery_snapshot(args.cluster_id, environment=args.environment)
                recon = client.get_cluster_contract_delivery_reconciliation(
                    args.cluster_id, environment=args.environment
                )
                return {
                    "clusterId": args.cluster_id,
                    "snapshot": snap,
                    "reconciliation": recon,
                }
            if args.action == "maintenance":
                if args.maintenance_action == "list":
                    return client.get_cluster_upgrade_paths(
                        args.cluster_id,
                        target_kubernetes_track=args.track,
                        disruption_mode=args.disruption_mode,
                    )
                if args.maintenance_action == "show":
                    return client.get_cluster_upgrade_operation(args.cluster_id, args.operation_id)
                if args.maintenance_action == "approve":
                    spec_upg: dict[str, Any] = {}
                    if args.track:
                        spec_upg["targetKubernetesTrack"] = args.track
                    if args.target_k8s_version:
                        spec_upg["targetKubernetesVersion"] = args.target_k8s_version
                    if args.target_vcluster_version:
                        spec_upg["targetVClusterVersion"] = args.target_vcluster_version
                    if args.disruption_mode:
                        spec_upg["disruptionMode"] = args.disruption_mode
                    if not args.confirm:
                        paths = client.get_cluster_upgrade_paths(
                            args.cluster_id,
                            target_kubernetes_track=args.track,
                            target_kubernetes_version=args.target_k8s_version,
                            target_vcluster_version=args.target_vcluster_version,
                            disruption_mode=args.disruption_mode,
                        )
                        return {
                            "status": "confirmation_required",
                            "clusterId": args.cluster_id,
                            "proposedUpgrade": spec_upg,
                            "availablePaths": paths,
                            "remediation": (
                                f"Re-run with `--confirm` to record explicit human approval "
                                f"for cluster '{args.cluster_id}' upgrade."
                            ),
                        }
                    return client.submit_cluster_upgrade(args.cluster_id, spec_upg, idempotency_key=idem_key)
                if args.maintenance_action == "reschedule":
                    pol_spec: dict[str, Any] = {}
                    if args.freeze_days is not None:
                        pol_spec["freezeDays"] = args.freeze_days
                    if args.exclusion_scope:
                        pol_spec["exclusionScope"] = args.exclusion_scope
                    if args.window_start:
                        pol_spec["recurringWindowStartTime"] = args.window_start
                    if args.window_end:
                        pol_spec["recurringWindowEndTime"] = args.window_end
                    if args.recurrence:
                        pol_spec["recurrence"] = args.recurrence
                    if args.reason:
                        pol_spec["exclusionReason"] = args.reason
                    if not pol_spec:
                        raise ValueError(
                            "Supply at least one maintenance policy option "
                            "(--freeze-days, --window-start/--window-end, --recurrence, --exclusion-scope)."
                        )
                    return client.update_cluster_maintenance_policy(args.cluster_id, pol_spec)
                if args.maintenance_action == "rollback":
                    if not args.confirm:
                        return {
                            "status": "confirmation_required",
                            "clusterId": args.cluster_id,
                            "upgradeId": args.upgrade_id,
                            "remediation": (
                                f"Re-run `forward clusters maintenance rollback {args.cluster_id} "
                                f"{args.upgrade_id} --confirm` to restore the pre-upgrade vCluster snapshot."
                            ),
                        }
                    return client.rollback_cluster_upgrade(args.cluster_id, args.upgrade_id)
            if args.action == "addons":
                return _handle_clusters_addons_online(args, client, idem_key=idem_key, sleep_fn=sleep_fn)
            if args.action == "access":
                return _handle_clusters_access_online(args, client, idem_key=idem_key)
            if args.action in {"shared", "connection-info", "action-authority", "requests", "maintenance-windows"}:
                return _handle_clusters_company_ops_online(args, client, sleep_fn=sleep_fn)
            if args.action == "hardware-faults":
                return client.list_hardware_faults(
                    args.cluster_id,
                    status=args.status,
                    limit=args.limit,
                )
            if args.action == "approve-drain":
                return client.approve_hardware_fault_drain(
                    args.cluster_id,
                    args.incident_id,
                    boot_id=args.boot_id,
                    reason=args.reason,
                    idempotency_key=idem_key,
                )
            if args.action == "remediation-policy":
                if args.mode is None:
                    if any(
                        val is not None
                        for val in (
                            args.customer_opt_in_receipt_id,
                            args.fleet_circuit_breaker_pct,
                            args.repeat_fault_window_hours,
                            args.repeat_fault_max_count,
                            args.idle_grace_seconds,
                        )
                    ):
                        raise ValueError(
                            "MODE_REQUIRED_FOR_POLICY_UPDATE: supply --mode when updating remediation policy options "
                            "(omit update flags to inspect the current policy)."
                        )
                    return client.get_remediation_policy(args.cluster_id)
                return client.update_remediation_policy(
                    args.cluster_id,
                    mode=args.mode,
                    fleet_circuit_breaker_pct=(
                        20.0 if args.fleet_circuit_breaker_pct is None else args.fleet_circuit_breaker_pct
                    ),
                    repeat_fault_window_hours=(
                        72 if args.repeat_fault_window_hours is None else args.repeat_fault_window_hours
                    ),
                    repeat_fault_max_count=(2 if args.repeat_fault_max_count is None else args.repeat_fault_max_count),
                    idle_grace_seconds=(60 if args.idle_grace_seconds is None else args.idle_grace_seconds),
                    customer_opt_in_receipt_id=args.customer_opt_in_receipt_id,
                    idempotency_key=idem_key,
                )
            if args.action == "doctor":
                ref_id = "diag-" + hashlib.sha256(f"{args.cluster_id}:{client.grid_base_url}".encode()).hexdigest()[:12]
                doc_checks: list[dict[str, Any]] = []
                try:
                    c_rec = client.get_cluster(args.cluster_id)
                    c_status = str(c_rec.get("status") or "unknown").strip().lower()
                    c_ok = c_status in {"active", "ready", "running", "healthy"}
                    doc_checks.append(
                        {
                            "check": "cluster_readiness",
                            "status": "pass" if c_ok else "warn",
                            "detail": f"cluster status={c_status}",
                            "remediation": (
                                ""
                                if c_ok
                                else "Wait for provisioning to reach active/ready or inspect `forward clusters logs`."
                            ),
                        }
                    )
                except Exception as exc:
                    doc_checks.append(
                        {
                            "check": "cluster_readiness",
                            "status": "fail",
                            "detail": f"Unable to inspect cluster ({type(exc).__name__})",
                            "remediation": (
                                "Verify org membership, RBAC scope, and cluster ID via `forward auth whoami`."
                            ),
                        }
                    )
                try:
                    vc_rec = client.get_cluster_vcluster(args.cluster_id)
                    endpoint = str(vc_rec.get("apiEndpoint") or vc_rec.get("endpoint") or "")
                    workos_oidc = vc_rec.get("workosOidc")
                    if isinstance(workos_oidc, dict):
                        oidc_ok = bool(workos_oidc.get("enabled", False))
                    else:
                        oidc_ok = bool(vc_rec.get("oidcEnabled", False))
                    api_and_oidc_ok = bool(endpoint) and oidc_ok
                    if not endpoint:
                        api_remediation = "Tenant vCluster API endpoint is not yet ready; check provisioning status."
                    elif not oidc_ok:
                        api_remediation = (
                            "WorkOS OIDC SSO is disabled on this cluster; enable WorkOS OIDC or request "
                            "org-admin access reconfiguration before using `forward clusters connect`."
                        )
                    else:
                        api_remediation = ""
                    doc_checks.append(
                        {
                            "check": "tenant_api_and_oidc",
                            "status": "pass" if api_and_oidc_ok else "warn",
                            "detail": f"endpoint_present={bool(endpoint)} oidc_enabled={oidc_ok}",
                            "remediation": api_remediation,
                        }
                    )
                except Exception as exc:
                    doc_checks.append(
                        {
                            "check": "tenant_api_and_oidc",
                            "status": "warn",
                            "detail": f"vCluster status unavailable ({type(exc).__name__})",
                            "remediation": "Run `forward clusters connect <id>` once vCluster control plane is ready.",
                        }
                    )
                state_dir = Path(args.state_dir).expanduser() if getattr(args, "state_dir", None) else None
                kc_dir = Path(args.kubeconfig_dir).expanduser() if getattr(args, "kubeconfig_dir", None) else None
                kc_file = (
                    Path(args.kubeconfig).expanduser()
                    if getattr(args, "kubeconfig", None)
                    else cluster_kubeconfig_path(args.cluster_id, base_dir=state_dir, kubeconfig_dir=kc_dir)
                )
                doc_checks.append(
                    {
                        "check": "local_kubeconfig_context",
                        "status": "pass" if kc_file.is_file() else "info",
                        "detail": str(kc_file) if kc_file.is_file() else "Not configured locally",
                        "remediation": (
                            ""
                            if kc_file.is_file()
                            else f"Run `forward clusters connect {args.cluster_id}` to configure SSO kubeconfig."
                        ),
                    }
                )
                if getattr(args, "live", False) or getattr(args, "kubeconfig", None):
                    doc_checks.extend(
                        run_live_cluster_doctor_checks(
                            args.cluster_id,
                            kubeconfig_path=kc_file,
                            base_dir=state_dir,
                        )
                    )
                return _redact_sensitive_payload(
                    {
                        "clusterId": args.cluster_id,
                        "referenceId": ref_id,
                        "healthy": all(c["status"] != "fail" for c in doc_checks),
                        "redacted": True,
                        "tailscaleRequired": False,
                        "checks": doc_checks,
                    }
                )

        if args.command == "files":
            if args.action == "upload":
                fpath = Path(args.path)
                if not fpath.is_file():
                    raise FileNotFoundError(f"File not found: {fpath}")
                content = fpath.read_bytes()
                res_file = client.upload_file(fpath.name, content, purpose=args.purpose)
                if isinstance(res_file, dict) and "sha256" not in res_file:
                    res_file = {**res_file, "localSha256": hashlib.sha256(content).hexdigest()}
                return res_file
            if args.action == "list":
                return client.list_files(purpose=args.purpose)
            if args.action == "get":
                return client.get_file(args.file_id)
            if args.action == "download":
                raw_bytes = client.download_file_bytes(args.file_id)
                out_file = Path(args.out).expanduser()
                out_file.parent.mkdir(parents=True, exist_ok=True)
                out_file.write_bytes(raw_bytes)
                return {
                    "status": "downloaded",
                    "fileId": args.file_id,
                    "outPath": str(out_file),
                    "bytes": len(raw_bytes),
                    "sha256": hashlib.sha256(raw_bytes).hexdigest(),
                }
            if args.action == "delete":
                return client.delete_file(args.file_id)

        if args.command == "batch":
            if args.action == "submit":
                created_batch = client.create_batch(
                    input_file_id=args.input_file,
                    endpoint=args.endpoint,
                    completion_window=args.completion_window,
                    idempotency_key=idem_key,
                )
                bid = str(created_batch.get("id") or "")
                if args.follow and bid and not _is_terminal_status(created_batch):
                    poll_kwargs = {
                        "interval_seconds": args.poll_interval,
                        "timeout_seconds": args.timeout,
                    }
                    if sleep_fn is not None:
                        poll_kwargs["sleep_fn"] = sleep_fn
                    return poll_until_terminal(
                        lambda: client.get_batch(bid),
                        is_terminal=_is_terminal_status,
                        **poll_kwargs,
                    )
                return created_batch
            if args.action == "list":
                return client.list_batches()
            if args.action == "get":
                return client.get_batch(args.batch_id)
            if args.action == "wait":
                poll_kwargs = {
                    "interval_seconds": args.poll_interval,
                    "timeout_seconds": args.timeout,
                }
                if sleep_fn is not None:
                    poll_kwargs["sleep_fn"] = sleep_fn
                return poll_until_terminal(
                    lambda: client.get_batch(args.batch_id),
                    is_terminal=_is_terminal_status,
                    **poll_kwargs,
                )
            if args.action == "cancel":
                return client.cancel_batch(args.batch_id)

        if args.command == "deployments":
            if args.action == "list":
                return client.list_deployments()
            if args.action == "get":
                return client.get_deployment(args.deployment_id)
            if args.action == "create":
                dep_payload: dict[str, Any] = {
                    "name": args.name,
                    "modelId": args.model,
                    "tier": args.tier,
                    "gpuCount": args.gpu_count,
                }
                min_rep = args.min_replicas if args.min_replicas is not None else args.replicas
                max_rep = args.max_replicas if args.max_replicas is not None else args.replicas
                if args.tier == "serverless" and min_rep is None and args.replicas is None:
                    min_rep = 0
                if min_rep is not None:
                    dep_payload["minReplicas"] = min_rep
                if max_rep is not None:
                    dep_payload["maxReplicas"] = max_rep
                if args.node_pool:
                    dep_payload["nodePool"] = args.node_pool
                if args.cluster_id:
                    dep_payload["clusterId"] = args.cluster_id
                return client.create_deployment(dep_payload, idempotency_key=idem_key)
            if args.action == "reconcile":
                return client.reconcile_deployment(args.deployment_id)
            if args.action == "delete":
                return client.delete_deployment(args.deployment_id)

        if args.command == "templates":
            if args.action == "list":
                return client.list_templates()
            if args.action == "dry-run":
                return client.dry_run_template(args.template_id)

        if args.command == "apps":
            if args.action == "list":
                return client.list_hosted_apps()
            if args.action == "get":
                return client.get_hosted_app(args.slug)
            if args.action == "approvals":
                return client.list_hosted_app_approvals(args.slug)
            if args.action == "decide":
                return client.decide_hosted_app_approval(
                    args.slug,
                    args.approval_id,
                    decision=args.decision,
                    note=args.note,
                )

        if args.command == "models" and args.action == "list":
            return client.list_models(hosting_provider=args.hosting)
        if args.command == "inference" and args.action == "test":
            return client.chat_completions(model=args.model, messages=[{"role": "user", "content": args.prompt}])
        if args.command == "sandbox":
            if args.action == "list":
                return client.list_sandboxes()
            if args.action == "create":
                resolved_image = args.image_opt or args.image_pos
                resolved_name = args.name or _slug_name_from_token("sbx", resolved_image or "python")
                mem_gib = parse_size_gib(args.memory_gib)
                disk_gib = max(1, int(round(parse_size_gib(args.disk_gib))))
                payload: dict[str, Any] = {
                    "name": resolved_name,
                    "vcpus": args.vcpus,
                    "memoryGib": int(mem_gib) if mem_gib.is_integer() else mem_gib,
                    "diskGib": disk_gib,
                    "gpuCount": args.gpu_count,
                }
                # A missing image selects the service's regional runtime. Never
                # turn a logical default into an unqualified public image pull.
                if resolved_image:
                    payload["image"] = resolved_image
                if args.tags:
                    payload["networkTags"] = list(args.tags)
                if args.gpu_type:
                    payload["gpuType"] = args.gpu_type
                return client.create_sandbox(payload, idempotency_key=idem_key)
            if args.action == "exec":
                cmd_tokens = list(args.cmd)
                if cmd_tokens and cmd_tokens[0] == "--":
                    cmd_tokens = cmd_tokens[1:]
                if not cmd_tokens:
                    raise ValueError("A non-empty command is required for `fwdi sandbox exec`")
                cmd_str = cmd_tokens[0] if len(cmd_tokens) == 1 else shlex.join(cmd_tokens)
                return client.exec_sandbox(args.sandbox_id, cmd_str, workdir=args.workdir)
            if args.action == "ssh":
                return _handle_sandbox_ssh_command(args, client=client)
            if args.action == "pause":
                return client.pause_sandbox(args.sandbox_id)
            if args.action == "resume":
                return client.resume_sandbox(args.sandbox_id)
            if args.action == "checkpoint":
                return client.checkpoint_sandbox(args.sandbox_id)
            if args.action == "snapshot":
                return client.snapshot_sandbox(args.sandbox_id, name=args.name)
            if args.action == "terminate":
                return client.terminate_sandbox(args.sandbox_id)
            if args.action == "fork":
                return client.fork_sandbox(
                    args.sandbox_id,
                    count=args.count,
                    with_memory=not args.no_memory,
                    name=args.name,
                    prefix=args.prefix,
                )
            if args.action == "upgrade-openshell":
                return client.upgrade_sandbox_openshell(args.sandbox_id, target_tier=args.tier)
            if args.action == "network" and args.network_action == "list":
                return client.list_sandbox_networks()
            if args.action == "network" and args.network_action == "create":
                net_name = args.name_opt or args.name_pos
                if not net_name:
                    raise ValueError("Network name is required (`forward sandbox network create <name>`)")
                parsed_rules = [_parse_network_rule(r) for r in args.rules]
                return client.create_sandbox_network(net_name, rules=parsed_rules)
            if args.action == "network-create":
                parsed_rules = [_parse_network_rule(r) for r in args.rules]
                return client.create_sandbox_network(args.name, rules=parsed_rules)
            if args.action == "tunnel-create":
                return client.create_sandbox_tunnel(args.sandbox_id, args.port)
        if args.command == "tunnel" and args.action == "list":
            return client.list_sandbox_tunnels(args.sandbox_id)
        if args.command == "tunnel" and args.action == "start":
            req_auth = (not args.no_auth) and (args.auth != "none")
            return client.create_sandbox_tunnel(
                args.sandbox_id,
                args.port,
                require_auth=req_auth,
            )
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
                if args.max_tasks is not None:
                    if not 1 <= args.max_tasks <= 2000:
                        raise ValueError("--max-tasks must be between 1 and 2000")
                    eval_payload["maxTasks"] = args.max_tasks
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
                created_eval = client.run_hosted_eval(eval_payload, idempotency_key=idem_key)
                eval_id = str(created_eval.get("id") or created_eval.get("runId") or "")
                final_eval = created_eval
                if args.follow and eval_id and not _is_terminal_status(created_eval):
                    poll_kwargs = {
                        "interval_seconds": args.poll_interval,
                        "timeout_seconds": args.timeout,
                    }
                    if sleep_fn is not None:
                        poll_kwargs["sleep_fn"] = sleep_fn
                    final_eval = poll_until_terminal(
                        lambda: client.get_hosted_eval(eval_id),
                        is_terminal=_is_terminal_status,
                        **poll_kwargs,
                    )
                if args.min_score is not None:
                    raw_score = next(
                        (
                            final_eval[k]
                            for k in ("meanReward", "mean_reward", "score", "meanScore", "passRate")
                            if final_eval.get(k) is not None
                        ),
                        None,
                    )
                    if raw_score is None or float(raw_score) < float(args.min_score):
                        raise ValueError(
                            f"EVAL_GATE_FAILED: evaluation score {raw_score!r} is below required "
                            f"--min-score={args.min_score}"
                        )
                return final_eval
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
                combinator, predicates = _parse_trace_filter(args.reward_filter)
                parsed_max = args.max_reward
                if parsed_max is None and args.reward_filter:
                    parsed_max = _parse_reward_filter(args.reward_filter)
                resolved_source = args.source or args.project
                resp_trc = client.list_traces(
                    source=resolved_source,
                    max_reward=parsed_max,
                    limit=None if predicates else args.limit,
                )
                if predicates and isinstance(resp_trc, dict):
                    key = "traces" if isinstance(resp_trc.get("traces"), list) else "items"
                    raw_rows = resp_trc.get(key)
                    if isinstance(raw_rows, list):
                        filtered_rows = [
                            r
                            for r in raw_rows
                            if isinstance(r, dict) and _trace_matches_filter(r, combinator, predicates)
                        ]
                        if args.limit is not None:
                            filtered_rows = filtered_rows[: args.limit]
                        return {**resp_trc, key: filtered_rows}
                return resp_trc
            if args.action == "ingest":
                ing_payload: dict[str, Any] = {
                    "source": args.source,
                    "episodeId": args.episode_id,
                    "runId": args.run_id,
                    "prompt": args.prompt,
                    "completion": args.completion,
                    "modelId": args.model,
                    "partition": args.partition,
                    "trainingOptIn": bool(args.training_opt_in),
                }
                if args.family_id:
                    ing_payload["familyId"] = args.family_id
                if args.reward is not None:
                    ing_payload["reward"] = args.reward
                return client.ingest_trace(ing_payload)
            if args.action == "promote":
                return client.promote_trace(
                    args.trace_id,
                    {"targetKind": args.target_kind, "targetName": args.target_name},
                )
            if args.action == "export-env":
                combinator, predicates = _parse_trace_filter(args.reward_filter)
                parsed_max = args.max_reward
                if parsed_max is None and args.reward_filter:
                    parsed_max = _parse_reward_filter(args.reward_filter)
                resolved_source = args.source or args.project
                traces_resp = client.list_traces(source=resolved_source, max_reward=parsed_max)
                items = traces_resp.get("traces", traces_resp.get("items", []))
                if predicates and isinstance(items, list):
                    items = [
                        r for r in items if isinstance(r, dict) and _trace_matches_filter(r, combinator, predicates)
                    ]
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
                            "partition": str(args.split or item.get("partition") or "test"),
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
                return client.submit_training_job(envelope, idempotency_key=idem_key)
            if args.action == "status":
                if getattr(args, "follow", False):
                    poll_kwargs = {
                        "interval_seconds": args.poll_interval,
                        "timeout_seconds": args.timeout,
                    }
                    if sleep_fn is not None:
                        poll_kwargs["sleep_fn"] = sleep_fn
                    return poll_until_terminal(
                        lambda: client.get_training_job(args.job_id),
                        is_terminal=_is_terminal_status,
                        **poll_kwargs,
                    )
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
            if args.action == "list":
                return client.list_training_jobs()
            if args.action == "cancel":
                return client.cancel_training_job(args.job_id)
            if args.action == "report":
                return client.get_training_report(args.job_id)
            if args.action == "events":
                return client.get_training_events(args.job_id)
            if args.action == "checkpoints":
                return client.get_training_checkpoints(args.job_id)
            if args.action == "datasets":
                if args.datasets_action == "list":
                    return client.list_datasets()
                if args.datasets_action == "get":
                    return client.get_dataset(args.dataset_id)
            if args.action == "plans":
                if args.plans_action == "list":
                    return client.list_training_plans()
                if args.plans_action == "get":
                    return client.get_training_plan(args.plan_id)
                if args.plans_action == "approve":
                    return client.approve_training_plan(args.plan_id)
                if args.plans_action == "submit":
                    return client.submit_training_plan(args.plan_id)
            if args.action == "sessions":
                if args.sessions_action == "capabilities":
                    return client.get_training_primitive_capabilities()
                if args.sessions_action == "list":
                    return client.list_training_sessions()
                if args.sessions_action == "get":
                    return client.get_training_session(args.session_id)
                if args.sessions_action == "futures":
                    return client.list_training_session_futures(args.session_id)
                if args.sessions_action == "checkpoints":
                    return client.list_training_session_checkpoints(args.session_id)
                if args.sessions_action == "park":
                    return client.park_training_session(args.session_id)
                if args.sessions_action == "resume":
                    return client.resume_training_session(args.session_id)
                if args.sessions_action == "close":
                    return client.close_training_session(args.session_id)
        if args.command == "compute":
            if args.action == "skus":
                return client.list_on_demand_skus()
            if args.action == "list":
                resp = client.list_on_demand_allocations()
                if args.gpu_filter and isinstance(resp, dict) and isinstance(resp.get("allocations"), list):
                    needle = str(args.gpu_filter).strip().lower()
                    filtered = [
                        a
                        for a in resp["allocations"]
                        if isinstance(a, dict)
                        and needle in str(a.get("skuId") or a.get("sku_id") or a.get("gpuType") or "").lower()
                    ]
                    return {**resp, "allocations": filtered, "gpuFilter": args.gpu_filter}
                return resp
            if args.action == "launch":
                if args.volume:
                    raise ValueError(
                        "Persistent volume attachment (--volume) is not supported on on-demand launch yet; "
                        "omit --volume and mount object storage inside the workload."
                    )
                resolved_name = args.name or _slug_name_from_token("od", args.sku)
                launch_payload: dict[str, Any] = {
                    "name": resolved_name,
                    "skuId": args.sku,
                    "gpuCount": args.gpus,
                    "region": args.region,
                }
                ssh_key = args.ssh_public_key or (_read_default_ssh_public_key() if args.ssh else None)
                if ssh_key:
                    launch_payload["sshPublicKey"] = ssh_key
                return client.launch_on_demand(launch_payload, idempotency_key=idem_key)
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
                cid = args.cluster_id_opt or args.cluster_id_pos
                if not cid:
                    raise ValueError("Cluster ID is required (`forward yield status <cluster_id>` or `--cluster <id>`)")
                return client.get_elastic_yield_policy(cid)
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
            if args.action == "cert-report":
                pool_id = args.pool_opt or args.pool_pos
                partner_resp = client.list_partner_nodes()
                nodes = partner_resp.get("partnerNodes", partner_resp.get("nodes", []))
                if pool_id and isinstance(nodes, list):
                    matched = [
                        n
                        for n in nodes
                        if isinstance(n, dict)
                        and pool_id in {str(n.get("id") or ""), str(n.get("poolId") or ""), str(n.get("name") or "")}
                    ]
                    return {"poolId": pool_id, "partnerNodes": matched, "matchedCount": len(matched)}
                return partner_resp
            if args.action == "diff":
                if args.enable and args.disable:
                    raise ValueError("Cannot pass both --enable and --disable to `yield diff`.")
                current_y = client.get_elastic_yield_policy(args.cluster_id)
                cluster_rec_y: dict[str, Any] | None = None
                try:
                    cluster_rec_y = client.get_cluster(args.cluster_id)
                except Exception:
                    cluster_rec_y = None
                desired_enable = (
                    True if args.enable else (False if args.disable else bool(current_y.get("elasticYieldEnabled")))
                )
                return compute_yield_policy_diff(
                    current_y,
                    enable=desired_enable,
                    lending_limit=args.lending_limit,
                    floor_rate=args.floor_rate,
                    cluster_record=cluster_rec_y,
                )
            if args.action == "partner":
                if args.partner_action == "list":
                    return client.list_partner_nodes()
                if args.partner_action == "heartbeat":
                    hb_spec: dict[str, Any] = {
                        "healthy": bool(args.healthy),
                        "gpuUtilization": float(args.gpu_utilization),
                        "ncclBusBwGbps": float(args.nccl_bus_bw_gbps),
                        "uncorrectableEccErrors": int(args.uncorrectable_ecc_errors),
                        "xidFatalErrors": int(args.xid_fatal_errors),
                    }
                    if args.available_gpus is not None:
                        hb_spec["availableGpus"] = int(args.available_gpus)
                    return client.heartbeat_partner_node(args.node_id, hb_spec)
                if args.partner_action == "certify":
                    cert_spec = _read_structured_file(args.input_path)
                    res_cert = client.certify_partner_node(args.node_id, cert_spec)
                    return {
                        **res_cert,
                        "attestationNote": (
                            "Partner-submitted metrics cannot self-certify supply; final Forward Verified "
                            "4-Gate attestation remains externally verified."
                        ),
                    }
                if args.partner_action == "withdraw":
                    return client.withdraw_partner_node(args.node_id)

        if args.command == "marketplace":
            if args.action == "listings":
                return client.list_exchange_listings()
            if args.action == "access-requests":
                if args.ar_action == "list":
                    return client.list_exchange_access_requests()
                if args.ar_action == "create":
                    return client.create_exchange_access_request(args.listing_id)
            if args.action == "servers":
                return client.list_marketplace_servers(grant_envelope=args.grant_envelope)
            if args.action == "lease":
                canonical_driver = normalize_marketplace_isolation_driver(str(args.isolation_driver))
                gpu_slices = int(args.gpu_slices)
                gpu_index_mask = int(args.gpu_index_mask)
                is_whole_host = bool(args.whole_host)
                if canonical_driver == "bare_metal_ssh" and (
                    not is_whole_host or gpu_slices != 8 or gpu_index_mask != 0xFF
                ):
                    raise ValueError(
                        "BARE_METAL_SSH_FRACTIONAL_SLICE_FORBIDDEN: bare_metal_ssh is strictly restricted "
                        "to 8-GPU whole-host servers (--whole-host --gpu-slices 8 --gpu-index-mask 255)."
                    )
                if canonical_driver == "cluster_pure_node" and (
                    not is_whole_host or gpu_slices != 8 or gpu_index_mask != 0xFF
                ):
                    raise ValueError(
                        "DRIVER_REQUIRES_WHOLE_HOST_8_GPU: cluster_pure_node requires an 8-GPU whole-host "
                        "server (--whole-host --gpu-slices 8 --gpu-index-mask 255)."
                    )
                lease_spec: dict[str, Any] = {
                    "isolationDriver": canonical_driver,
                    "gpuSliceCount": gpu_slices,
                    "gpuIndexMask": gpu_index_mask,
                    "isWholeHost": is_whole_host,
                }
                if args.preview or not args.confirm:
                    return {
                        "status": "preview_only",
                        "paidEffectExecuted": False,
                        "serverUnitId": args.server_unit_id,
                        "proposedLease": lease_spec,
                        "remediation": (
                            f"Re-run with `--confirm` (and `--grant-envelope` if required) "
                            f"to execute paid lease for '{args.server_unit_id}'."
                        ),
                    }
                return client.lease_marketplace_server(
                    args.server_unit_id,
                    lease_spec,
                    grant_envelope=args.grant_envelope,
                    idempotency_key=idem_key,
                )

        if args.command == "grants" and args.grant_provider == "aws":
            if args.grant_action == "request":
                spec_g = _read_structured_file(args.input_path)
                return client.request_aws_grant(spec_g)
            if args.grant_action == "get":
                return client.get_aws_grant(args.connection_id)
            if args.grant_action == "template":
                tpl_res = client.download_aws_grant_template(args.connection_id)
                if args.output_path:
                    out_tpl = Path(args.output_path).expanduser()
                    out_tpl.parent.mkdir(parents=True, exist_ok=True)
                    tpl_body = tpl_res.get("template")
                    rendered = tpl_body if isinstance(tpl_body, str) else json.dumps(tpl_body, indent=2) + "\n"
                    out_tpl.write_text(rendered, encoding="utf-8")
                    return {
                        "connectionId": args.connection_id,
                        "templateSha256": tpl_res.get("templateSha256"),
                        "outputPath": str(out_tpl),
                    }
                return tpl_res
            if args.grant_action == "register":
                return client.register_aws_grant(args.connection_id, role_arn=args.role_arn)

        if args.command == "reseller":
            return _handle_reseller_command(args, client)
        raise ValueError(f"Unhandled command: {args.command}")
    finally:
        if should_close:
            client.close()


def run_cli(
    argv: Sequence[str] | None = None,
    *,
    client_override: ForwardClient | None = None,
    config_path: Path | None = None,
    sleep_fn: Callable[[float], None] | None = None,
) -> dict[str, Any]:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    return _run_parsed_args(
        args,
        client_override=client_override,
        config_path=config_path,
        sleep_fn=sleep_fn,
    )


def main(
    argv: Sequence[str] | None = None,
    *,
    client_override: ForwardClient | None = None,
    config_path: Path | None = None,
) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else int(CLIExitCode.USAGE)

    try:
        result = _run_parsed_args(args, client_override=client_override, config_path=config_path)
    except Exception as exc:
        err = classify_exception(exc)
        print(json.dumps(err.to_dict(), indent=2), file=sys.stderr)
        return int(err.exit_code)

    if not getattr(args, "quiet", False):
        if isinstance(result, dict) and isinstance(result.get("_raw_stdout"), str):
            sys.stdout.write(result["_raw_stdout"])
        else:
            fmt: OutputFormat = getattr(args, "output_format", "json")
            raw_fields = getattr(args, "fields", None)
            fields = [f.strip() for f in raw_fields.split(",") if f.strip()] if isinstance(raw_fields, str) else None
            print(format_output(result, output_format=fmt, fields=fields))
    if isinstance(result, dict):
        if result.get("awaitingOwnerAgreement") is True:
            return int(CLIExitCode.AWAITING_OWNER_AGREEMENT)
        if result.get("status") in {
            "blocked_by_preflight",
            "server_dry_run_failed",
            "install_failed",
            "verification_failed_old_key_retained",
        }:
            return int(CLIExitCode.ERROR)
        if result.get("qualified") is False:
            return int(CLIExitCode.ERROR)
        if args.command == "qualify" and result.get("ok") is False:
            return int(CLIExitCode.ERROR)
        if args.command == "local" and (result.get("passed") is False or result.get("allowed") is False):
            return int(CLIExitCode.ERROR)
    return int(CLIExitCode.OK)


if __name__ == "__main__":
    raise SystemExit(main())
