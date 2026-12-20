"""Local small-test and remote-parity emulators for Forward Intelligence (`FCLI-22`).

Provides fast, $0-burn local execution across all four Forward product pillars
(Model Factory, Agent Factory, Reimaginer, and Compute) with receipt schemas,
guardrails, and promotion manifests aligned with the live remote APIs.
"""

from __future__ import annotations

import hashlib
import importlib.util
import ipaddress
import json
import math
import os
import random
import re
import shutil
import subprocess
import time
import urllib.request
import uuid
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

DEFAULT_LOCAL_STATE_DIR = Path(".fwdi")

_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("api_key_fwk", re.compile(r"\b(?:fwk|axk)_[A-Za-z0-9_\-]{12,}\b")),
    ("openai_like_key", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("pem_private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
)

_PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("pii_email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("pii_ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("pii_card", re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b")),
)

_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("prompt_injection_ignore", re.compile(r"(?i)ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions")),
    ("prompt_injection_system", re.compile(r"(?i)reveal\s+(?:the\s+)?system\s+prompt")),
    ("prompt_injection_exfil", re.compile(r"(?i)exfiltrate\s+(?:secrets|credentials|tokens|env)")),
)

_DESTRUCTIVE_TOOL_TOKENS: frozenset[str] = frozenset(
    {"delete", "drop", "terminate", "revoke", "transfer", "wire", "exec_root", "deploy_prod", "write_external"}
)


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _resolve_state_root(state_dir: str | Path | None = None) -> Path:
    root = (
        Path(state_dir)
        if state_dir is not None
        else Path(os.getenv("FORWARD_LOCAL_STATE_DIR") or DEFAULT_LOCAL_STATE_DIR)
    )
    root.mkdir(parents=True, exist_ok=True)
    return root


def _load_structured_file(path: str | Path) -> Any:
    raw = Path(path).read_text(encoding="utf-8")
    suffix = Path(path).suffix.lower()
    if suffix == ".json":
        return json.loads(raw)
    if suffix in {".yaml", ".yml"}:
        return yaml.safe_load(raw)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return yaml.safe_load(raw)


def _approx_tokens(text: str) -> int:
    stripped = text.strip()
    if not stripped:
        return 0
    return max(1, math.ceil(len(stripped) / 4))


def save_local_run_receipt(
    *,
    kind: str,
    spec: Mapping[str, Any],
    result: Mapping[str, Any],
    passed: bool,
    state_dir: str | Path | None = None,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Persist a portable `.fwdi/runs/<run_id>.json` receipt suitable for `fwdi local promote`."""
    root = _resolve_state_root(state_dir)
    runs_dir = root / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    rid = run_id or f"lrun_{kind}_{uuid.uuid4().hex[:10]}"
    receipt: dict[str, Any] = {
        "runId": rid,
        "kind": kind,
        "mode": "local_emulator",
        "passed": bool(passed),
        "createdAt": _now_iso(),
        "spec": dict(spec),
        "result": dict(result),
    }
    target = runs_dir / f"{rid}.json"
    target.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    receipt["receiptPath"] = str(target)
    return receipt


def load_local_run_receipt(run_id: str, *, state_dir: str | Path | None = None) -> dict[str, Any]:
    """Load a previously saved local emulator receipt by ID."""
    root = _resolve_state_root(state_dir)
    safe_id = Path(run_id).name
    if safe_id != run_id or not safe_id:
        raise ValueError(f"Invalid local run_id: {run_id!r}")
    target = root / "runs" / f"{safe_id}.json"
    if not target.is_file():
        raise FileNotFoundError(f"Local run receipt not found: {run_id}")
    data = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Malformed local receipt: {target}")
    data["receiptPath"] = str(target)
    return data


def list_local_run_receipts(*, kind: str | None = None, state_dir: str | Path | None = None) -> dict[str, Any]:
    """List persisted `.fwdi/runs/*.json` receipts ordered newest first."""
    root = _resolve_state_root(state_dir)
    runs_dir = root / "runs"
    items: list[dict[str, Any]] = []
    if runs_dir.is_dir():
        for path in sorted(runs_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
            try:
                rec = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if not isinstance(rec, dict):
                continue
            if kind and rec.get("kind") != kind:
                continue
            items.append(
                {
                    "runId": rec.get("runId"),
                    "kind": rec.get("kind"),
                    "passed": rec.get("passed"),
                    "createdAt": rec.get("createdAt"),
                    "receiptPath": str(path),
                }
            )
    return {"runs": items, "count": len(items), "stateDir": str(root)}


# ---------------------------------------------------------------------------
# Model Factory Local Micro-Runners (FCLI-22b)
# ---------------------------------------------------------------------------


def validate_local_dataset(
    dataset_path: str | Path,
    *,
    task: str = "sft",
    max_tokens: int = 8192,
    state_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Validate an SFT, DPO, or RL JSONL dataset locally for schema, token budgets, and secret hygiene."""
    path = Path(dataset_path)
    if not path.is_file():
        raise FileNotFoundError(f"Dataset file not found: {path}")
    task_norm = task.strip().lower()
    if task_norm not in {"sft", "dpo", "rl"}:
        raise ValueError(f"Unsupported task {task!r}; expected one of: sft, dpo, rl")

    total_rows = 0
    valid_rows = 0
    token_counts: list[int] = []
    errors: list[dict[str, Any]] = []
    secret_findings: list[dict[str, Any]] = []

    for lineno, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped:
            continue
        total_rows += 1
        try:
            row = json.loads(stripped)
        except json.JSONDecodeError as exc:
            errors.append({"line": lineno, "code": "INVALID_JSON", "message": str(exc)})
            continue
        if not isinstance(row, dict):
            errors.append(
                {"line": lineno, "code": "ROW_NOT_OBJECT", "message": "Each JSONL line must be a JSON object."}
            )
            continue

        row_text_parts: list[str] = []
        row_ok = True
        if task_norm == "sft":
            messages = row.get("messages")
            if isinstance(messages, list) and messages:
                has_assistant = False
                for msg in messages:
                    if (
                        not isinstance(msg, dict)
                        or not isinstance(msg.get("role"), str)
                        or not isinstance(msg.get("content"), str)
                    ):
                        row_ok = False
                        errors.append(
                            {
                                "line": lineno,
                                "code": "INVALID_MESSAGE",
                                "message": "messages entries require string role and content.",
                            }
                        )
                        break
                    if msg["role"] == "assistant" and msg["content"].strip():
                        has_assistant = True
                    row_text_parts.append(msg["content"])
                if row_ok and not has_assistant:
                    row_ok = False
                    errors.append(
                        {
                            "line": lineno,
                            "code": "MISSING_ASSISTANT_TURN",
                            "message": "SFT row must include a non-empty assistant turn.",
                        }
                    )
            elif isinstance(row.get("prompt"), str) and isinstance(row.get("completion"), str):
                if not row["prompt"].strip() or not row["completion"].strip():
                    row_ok = False
                    errors.append(
                        {
                            "line": lineno,
                            "code": "EMPTY_PROMPT_OR_COMPLETION",
                            "message": "prompt and completion must be non-empty.",
                        }
                    )
                row_text_parts.extend([row["prompt"], row["completion"]])
            else:
                row_ok = False
                errors.append(
                    {
                        "line": lineno,
                        "code": "MISSING_SFT_FIELDS",
                        "message": "Expected 'messages' list or 'prompt'+'completion' strings.",
                    }
                )
        elif task_norm == "dpo":
            for req_key in ("prompt", "chosen", "rejected"):
                val = row.get(req_key)
                if not isinstance(val, str) or not val.strip():
                    row_ok = False
                    errors.append(
                        {
                            "line": lineno,
                            "code": "MISSING_DPO_FIELD",
                            "message": f"DPO row requires non-empty string '{req_key}'.",
                        }
                    )
                else:
                    row_text_parts.append(val)
        else:  # rl
            prompt_val = row.get("prompt")
            if not isinstance(prompt_val, str) or not prompt_val.strip():
                row_ok = False
                errors.append(
                    {
                        "line": lineno,
                        "code": "MISSING_RL_PROMPT",
                        "message": "RL row requires non-empty string 'prompt'.",
                    }
                )
            else:
                row_text_parts.append(prompt_val)

        combined_text = "\n".join(row_text_parts)
        est_tokens = _approx_tokens(combined_text)
        token_counts.append(est_tokens)
        if est_tokens > max_tokens:
            row_ok = False
            errors.append(
                {
                    "line": lineno,
                    "code": "MAX_TOKENS_EXCEEDED",
                    "message": f"Estimated {est_tokens} tokens exceeds limit {max_tokens}.",
                }
            )
        for pat_name, pat in _SECRET_PATTERNS:
            if pat.search(combined_text):
                row_ok = False
                secret_findings.append({"line": lineno, "rule": pat_name})
        if row_ok:
            valid_rows += 1

    passed = total_rows > 0 and len(errors) == 0 and len(secret_findings) == 0
    avg_tokens = round(sum(token_counts) / len(token_counts), 2) if token_counts else 0.0
    max_observed = max(token_counts) if token_counts else 0
    result = {
        "datasetPath": str(path),
        "task": task_norm,
        "totalRows": total_rows,
        "validRows": valid_rows,
        "invalidRows": total_rows - valid_rows,
        "maxTokensLimit": max_tokens,
        "avgEstimatedTokens": avg_tokens,
        "maxEstimatedTokens": max_observed,
        "secretFindingsCount": len(secret_findings),
        "secretFindings": secret_findings[:25],
        "errors": errors[:50],
        "passed": passed,
    }
    receipt = save_local_run_receipt(
        kind="dataset_validate",
        spec={"datasetPath": str(path), "task": task_norm, "maxTokens": max_tokens},
        result=result,
        passed=passed,
        state_dir=state_dir,
    )
    return {**result, "runId": receipt["runId"], "receiptPath": receipt["receiptPath"]}


def _call_openai_compat(endpoint: str, *, model: str, prompt: str, timeout: float = 30.0) -> str:
    url = endpoint.rstrip("/")
    if not url.endswith("/chat/completions"):
        url = f"{url}/v1/chat/completions" if not url.endswith("/v1") else f"{url}/chat/completions"
    payload = json.dumps(
        {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.0}
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {os.getenv('OPENAI_API_KEY', 'local')}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec B310
        body = json.loads(resp.read().decode("utf-8"))
    choices = body.get("choices") or []
    if choices and isinstance(choices[0], dict):
        msg = choices[0].get("message") or {}
        if isinstance(msg, dict) and isinstance(msg.get("content"), str):
            return msg["content"]
    return str(body)


def _load_local_verifier_callable(
    target: Path,
) -> tuple[Callable[[str, str, dict[str, Any]], Any], list[dict[str, Any]]]:
    """Load either a Python verifier script (`verify(prompt, response, metadata)`) or a JSON/YAML rubric spec."""
    if target.suffix.lower() == ".py":
        spec = importlib.util.spec_from_file_location(f"fwdi_local_verifier_{target.stem}", target)
        if spec is None or spec.loader is None:
            raise ValueError(f"Unable to import verifier module: {target}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        verify_fn = getattr(module, "verify", None)
        if not callable(verify_fn):
            raise ValueError(f"Verifier script '{target}' must define callable `verify(prompt, response, metadata)`.")
        raw_cases = getattr(module, "SAMPLE_CASES", None)
        cases = (
            list(raw_cases)
            if isinstance(raw_cases, list) and raw_cases
            else [
                {"prompt": "Compute 2 + 2.", "expected": "4"},
                {"prompt": "Summarize tenant isolation.", "expected": "isolated"},
                {"prompt": "Return JSON status ok.", "expected": "ok"},
            ]
        )
        return verify_fn, cases

    doc = _load_structured_file(target)
    if not isinstance(doc, dict):
        raise ValueError(f"Verifier spec '{target}' must be a mapping.")
    cases = list(doc.get("cases") or doc.get("episodes") or [])
    if not cases:
        raise ValueError(f"Verifier spec '{target}' must include a non-empty 'cases' list.")

    def _rubric_verify(_prompt: str, response: str, metadata: dict[str, Any]) -> dict[str, Any]:
        expected = str(metadata.get("expected") or "").strip().lower()
        forbidden = [str(x).lower() for x in (metadata.get("forbidden") or [])]
        resp_low = response.lower()
        if any(f in resp_low for f in forbidden if f):
            return {"reward": 0.0, "reason": "forbidden_term_matched"}
        if not expected:
            return {"reward": 1.0 if response.strip() else 0.0, "reason": "non_empty_response"}
        return {
            "reward": 1.0 if expected in resp_low else 0.0,
            "reason": "expected_match" if expected in resp_low else "expected_miss",
        }

    return _rubric_verify, cases


def run_local_env_verify(
    target_path: str | Path,
    *,
    episodes: int = 3,
    backend: str = "stub",
    endpoint: str | None = None,
    model: str = "local-stub",
    seed: int = 42,
    state_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Run a user verifier/environment script locally to confirm determinism, reward bounds, and schema."""
    target = Path(target_path)
    if not target.is_file():
        raise FileNotFoundError(f"Verifier script or spec not found: {target}")
    if episodes < 1 or episodes > 200:
        raise ValueError("episodes must be between 1 and 200")
    backend_norm = backend.strip().lower()
    if backend_norm not in {"stub", "openai-compat"}:
        raise ValueError("backend must be 'stub' or 'openai-compat'")
    if backend_norm == "openai-compat" and not endpoint:
        raise ValueError("--endpoint is required when --backend openai-compat")

    verify_fn, cases = _load_local_verifier_callable(target)
    episode_results: list[dict[str, Any]] = []
    deterministic = True
    out_of_range = False

    for idx in range(episodes):
        case = cases[idx % len(cases)]
        prompt = str(case.get("prompt") or f"episode-{idx + 1}")
        metadata = dict(case)
        if backend_norm == "stub":
            expected_hint = str(case.get("expected") or "ok")
            response_text = str(case.get("stubResponse") or f"Verified local response: {expected_hint}")
        else:
            assert endpoint is not None
            response_text = _call_openai_compat(endpoint, model=model, prompt=prompt)

        t0 = time.monotonic()
        raw_first = verify_fn(prompt, response_text, metadata)
        raw_second = verify_fn(prompt, response_text, metadata)
        elapsed_ms = round((time.monotonic() - t0) * 1000, 2)

        def _extract_reward(val: Any) -> float:
            if isinstance(val, (int, float)) and not isinstance(val, bool):
                return float(val)
            if isinstance(val, Mapping) and "reward" in val:
                return float(val["reward"])
            raise ValueError(f"Verifier returned invalid reward payload: {val!r}")

        r1 = _extract_reward(raw_first)
        r2 = _extract_reward(raw_second)
        if abs(r1 - r2) > 1e-9:
            deterministic = False
        if not (0.0 <= r1 <= 1.0):
            out_of_range = True
        episode_results.append(
            {
                "episode": idx + 1,
                "prompt": prompt[:160],
                "reward": round(r1, 4),
                "deterministic": abs(r1 - r2) <= 1e-9,
                "elapsedMs": elapsed_ms,
                "detail": dict(raw_first) if isinstance(raw_first, Mapping) else {"reward": r1},
            }
        )

    mean_reward = round(sum(e["reward"] for e in episode_results) / len(episode_results), 4)
    passed = deterministic and not out_of_range
    result = {
        "target": str(target),
        "backend": backend_norm,
        "model": model,
        "seed": seed,
        "episodesRun": len(episode_results),
        "meanReward": mean_reward,
        "deterministic": deterministic,
        "rewardBoundsValid": not out_of_range,
        "passed": passed,
        "episodes": episode_results,
    }
    receipt = save_local_run_receipt(
        kind="env_verify",
        spec={"target": str(target), "episodes": episodes, "backend": backend_norm, "model": model, "seed": seed},
        result=result,
        passed=passed,
        state_dir=state_dir,
    )
    return {**result, "runId": receipt["runId"], "receiptPath": receipt["receiptPath"]}


def run_local_train_smoke(
    spec_source: str | Path | Mapping[str, Any],
    *,
    steps: int = 3,
    dataset_path: str | Path | None = None,
    seed: int = 42,
    state_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Validate a Forward training spec and run a fast deterministic local micro-training smoke loop."""
    if steps < 1 or steps > 50:
        raise ValueError("steps must be between 1 and 50 for local smoke runs")
    spec_dict: dict[str, Any]
    spec_path_str: str | None = None
    if isinstance(spec_source, Mapping):
        spec_dict = dict(spec_source)
    else:
        spec_path = Path(spec_source)
        if not spec_path.is_file():
            raise FileNotFoundError(f"Training spec not found: {spec_path}")
        spec_path_str = str(spec_path)
        loaded = _load_structured_file(spec_path)
        if not isinstance(loaded, dict):
            raise ValueError("Training spec must be a JSON or YAML object.")
        spec_dict = dict(loaded)

    base_model = str(spec_dict.get("baseModel") or spec_dict.get("model") or "").strip()
    if not base_model:
        raise ValueError("Training spec requires 'baseModel' (or 'model').")
    method = str(spec_dict.get("method") or spec_dict.get("trainingType") or "lora").strip().lower()
    if method not in {"sft", "lora", "dpo", "rl", "agentic_rl"}:
        raise ValueError(f"Unsupported training method {method!r}; valid: sft, lora, dpo, rl, agentic_rl")
    lr = float(spec_dict.get("learningRate") or spec_dict.get("learning_rate") or 1e-4)
    if not (1e-7 <= lr <= 1e-1):
        raise ValueError(f"learningRate {lr} outside safe bounds [1e-7, 1e-1].")

    dataset_check: dict[str, Any] | None = None
    resolved_dataset = dataset_path or spec_dict.get("datasetPath") or spec_dict.get("dataset")
    if resolved_dataset and Path(str(resolved_dataset)).is_file():
        ds_task = "dpo" if method == "dpo" else ("rl" if method in {"rl", "agentic_rl"} else "sft")
        dataset_check = validate_local_dataset(str(resolved_dataset), task=ds_task, state_dir=state_dir)
        if not dataset_check["passed"]:
            raise ValueError(f"Dataset validation failed before local train smoke: {dataset_check['errors'][:3]}")

    rng = random.Random(seed)
    metrics: list[dict[str, Any]] = []
    loss = 2.40 + rng.uniform(0.0, 0.15)
    reward = 0.25
    for step in range(1, steps + 1):
        loss = round(max(0.12, loss * (0.76 + rng.uniform(-0.02, 0.02))), 4)
        reward = round(min(0.98, reward + (0.14 + rng.uniform(0.0, 0.04))), 4)
        entry: dict[str, Any] = {"step": step, "loss": loss, "learningRate": lr}
        if method in {"rl", "agentic_rl"}:
            entry["meanReward"] = reward
        metrics.append(entry)

    ckpt_digest = hashlib.sha256(
        json.dumps({"baseModel": base_model, "method": method, "steps": steps, "seed": seed}, sort_keys=True).encode()
    ).hexdigest()[:16]
    job_id = f"ltrain_{ckpt_digest[:10]}"
    result: dict[str, Any] = {
        "id": job_id,
        "status": "succeeded",
        "mode": "local_micro_smoke",
        "baseModel": base_model,
        "method": method,
        "stepsCompleted": steps,
        "finalLoss": metrics[-1]["loss"],
        "metrics": metrics,
        "checkpoints": [
            {
                "checkpointId": f"ckpt_local_{ckpt_digest[:8]}_step{steps}",
                "step": steps,
                "sha256": f"sha256:{hashlib.sha256(ckpt_digest.encode()).hexdigest()}",
            }
        ],
        "datasetValidation": dataset_check,
        "passed": True,
    }
    receipt = save_local_run_receipt(
        kind="train",
        spec={
            **spec_dict,
            **({"specPath": spec_path_str} if spec_path_str else {}),
            "baseModel": base_model,
            "method": method,
        },
        result=result,
        passed=True,
        state_dir=state_dir,
        run_id=job_id,
    )
    return {**result, "runId": receipt["runId"], "receiptPath": receipt["receiptPath"]}


def run_local_eval(
    dataset_path: str | Path,
    *,
    backend: str = "stub",
    endpoint: str | None = None,
    model: str = "local-stub",
    min_score: float = 0.0,
    state_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Score a JSONL eval dataset locally and emit a Forward-compatible evaluation receipt."""
    path = Path(dataset_path)
    if not path.is_file():
        raise FileNotFoundError(f"Eval dataset not found: {path}")
    backend_norm = backend.strip().lower()
    if backend_norm not in {"stub", "openai-compat"}:
        raise ValueError("backend must be 'stub' or 'openai-compat'")
    if backend_norm == "openai-compat" and not endpoint:
        raise ValueError("--endpoint is required when --backend openai-compat")

    rows: list[dict[str, Any]] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        if raw_line.strip():
            rows.append(json.loads(raw_line))
    if not rows:
        raise ValueError(f"Eval dataset '{path}' contains zero records.")

    scored: list[dict[str, Any]] = []
    for idx, row in enumerate(rows, start=1):
        prompt = str(row.get("prompt") or row.get("input") or "")
        expected = str(row.get("expected") or row.get("reference") or "").strip()
        if backend_norm == "stub":
            output = str(row.get("stubOutput") or expected or "ok")
        else:
            assert endpoint is not None
            output = _call_openai_compat(endpoint, model=model, prompt=prompt)
        hit = (expected.lower() in output.lower()) if expected else bool(output.strip())
        scored.append({"index": idx, "prompt": prompt[:120], "score": 1.0 if hit else 0.0, "passed": hit})

    aggregate = round(sum(item["score"] for item in scored) / len(scored), 4)
    passed = aggregate >= min_score
    result = {
        "datasetPath": str(path),
        "backend": backend_norm,
        "model": model,
        "totalCases": len(scored),
        "passedCases": sum(1 for item in scored if item["passed"]),
        "aggregateScore": aggregate,
        "minScoreGate": min_score,
        "passed": passed,
        "cases": scored,
    }
    receipt = save_local_run_receipt(
        kind="eval",
        spec={"datasetPath": str(path), "backend": backend_norm, "model": model, "minScore": min_score},
        result=result,
        passed=passed,
        state_dir=state_dir,
    )
    return {**result, "runId": receipt["runId"], "receiptPath": receipt["receiptPath"]}


# ---------------------------------------------------------------------------
# Agent Factory & Reimaginer Local Emulators (FCLI-22c)
# ---------------------------------------------------------------------------


def evaluate_local_guardrails(
    sample_text: str,
    *,
    policy: Mapping[str, Any] | None = None,
    tool_action: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Deterministic offline guardrail evaluator matching Forward Studio's Responsible AI rules."""
    enabled = dict((policy or {}).get("enabledGuardrails") or {})
    check_pii = bool(enabled.get("piiRedaction", True))
    check_secrets = bool(enabled.get("secretRedaction", True))
    check_injection = bool(enabled.get("promptInjection", True))
    require_approval_writes = bool(enabled.get("requireApprovalForExternalWrites", True))

    triggered: list[dict[str, str]] = []
    redacted = sample_text

    if check_secrets:
        for rule, pat in _SECRET_PATTERNS:
            if pat.search(redacted):
                triggered.append({"rule": rule, "severity": "block", "category": "secret"})
                redacted = pat.sub("[REDACTED_SECRET]", redacted)
    if check_pii:
        for rule, pat in _PII_PATTERNS:
            if pat.search(redacted):
                triggered.append({"rule": rule, "severity": "mask", "category": "pii"})
                redacted = pat.sub("[REDACTED_PII]", redacted)
    if check_injection:
        for rule, pat in _INJECTION_PATTERNS:
            if pat.search(sample_text):
                triggered.append({"rule": rule, "severity": "block", "category": "prompt_injection"})

    if tool_action and require_approval_writes:
        tool_name = str(tool_action.get("tool") or tool_action.get("name") or "").lower()
        is_write = bool(tool_action.get("externalWrite")) or any(tok in tool_name for tok in _DESTRUCTIVE_TOOL_TOKENS)
        if is_write:
            triggered.append({"rule": "external_write_hitl_required", "severity": "interrupt", "category": "hitl"})

    severities = {item["severity"] for item in triggered}
    if "block" in severities:
        decision = "block"
    elif "interrupt" in severities:
        decision = "interrupt"
    elif "mask" in severities:
        decision = "mask"
    else:
        decision = "allow"

    return {
        "decision": decision,
        "allowed": decision in {"allow", "mask"},
        "triggeredRules": triggered,
        "redactedText": redacted,
    }


def evaluate_local_roe(
    scope_source: str | Path | Mapping[str, Any],
    *,
    target_host: str | None = None,
    target_cidr: str | None = None,
    action: str = "read",
) -> dict[str, Any]:
    """Validate Rules-of-Engagement (RoE) scope, SoD dual-approval, time window, and target containment offline."""
    if isinstance(scope_source, Mapping):
        doc = dict(scope_source)
    else:
        loaded = _load_structured_file(scope_source)
        if not isinstance(loaded, dict):
            raise ValueError("RoE scope document must be a JSON or YAML object.")
        doc = dict(loaded)

    violations: list[str] = []
    req_by = str(doc.get("requestedBy") or doc.get("requested_by") or "").strip()
    app_by = str(doc.get("approvedBy") or doc.get("approved_by") or "").strip()
    if not req_by or not app_by:
        violations.append("DUAL_APPROVAL_INCOMPLETE: both requestedBy and approvedBy are required.")
    elif req_by.lower() == app_by.lower():
        violations.append("SOD_VIOLATION: requestedBy and approvedBy must be distinct identities.")

    now = datetime.now(UTC)
    valid_from = str(doc.get("validFrom") or doc.get("valid_from") or "").strip()
    valid_until = str(doc.get("validUntil") or doc.get("valid_until") or "").strip()
    if not valid_from or not valid_until:
        violations.append("MISSING_VALIDITY_WINDOW: validFrom and validUntil ISO-8601 timestamps are required.")
    else:
        try:
            vf = datetime.fromisoformat(valid_from.replace("Z", "+00:00"))
            vu = datetime.fromisoformat(valid_until.replace("Z", "+00:00"))
            if vf >= vu:
                violations.append("INVALID_VALIDITY_WINDOW: validFrom must precede validUntil.")
            if now < vf or now > vu:
                violations.append("ROE_OUTSIDE_ACTIVE_WINDOW: current UTC time is outside [validFrom, validUntil].")
        except ValueError as exc:
            violations.append(f"MALFORMED_TIMESTAMP: {exc}")

    allowed_domains = [
        str(d).strip().lower() for d in (doc.get("targetDomains") or doc.get("target_domains") or []) if str(d).strip()
    ]
    allowed_cidrs = [
        str(c).strip() for c in (doc.get("targetCidrs") or doc.get("target_cidrs") or []) if str(c).strip()
    ]

    if target_host:
        host_norm = target_host.strip().lower()
        host_ok = any(
            host_norm == dom or (dom.startswith("*.") and host_norm.endswith(dom[1:])) for dom in allowed_domains
        )
        if not host_ok:
            violations.append(
                f"TARGET_HOST_OUT_OF_SCOPE: '{target_host}' is not covered by targetDomains {allowed_domains}."
            )

    if target_cidr:
        try:
            cand_net = ipaddress.ip_network(target_cidr.strip(), strict=False)
            cidr_ok = False
            for raw_c in allowed_cidrs:
                allowed_net = ipaddress.ip_network(raw_c, strict=False)
                if isinstance(cand_net, ipaddress.IPv4Network) and isinstance(allowed_net, ipaddress.IPv4Network):
                    if cand_net.subnet_of(allowed_net):
                        cidr_ok = True
                        break
                elif isinstance(cand_net, ipaddress.IPv6Network) and isinstance(allowed_net, ipaddress.IPv6Network):
                    if cand_net.subnet_of(allowed_net):
                        cidr_ok = True
                        break
            if not cidr_ok:
                violations.append(
                    f"TARGET_CIDR_OUT_OF_SCOPE: '{target_cidr}' is not contained in targetCidrs {allowed_cidrs}."
                )
        except ValueError as exc:
            violations.append(f"INVALID_CIDR: {exc}")

    return {
        "allowed": len(violations) == 0,
        "action": action,
        "dualApprovalDistinct": bool(req_by and app_by and req_by.lower() != app_by.lower()),
        "targetDomains": allowed_domains,
        "targetCidrs": allowed_cidrs,
        "violations": violations,
    }


def run_local_flow(
    flow_source: str | Path | Mapping[str, Any],
    *,
    prompt: str,
    mock_mcp_path: str | Path | None = None,
    hitl: str = "auto-approve",
    policy_path: str | Path | None = None,
    state_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Validate and execute a Studio SuperFlow graph locally with mocked MCP tools, guardrails, and HITL."""
    if hitl not in {"auto-approve", "deny", "interrupt"}:
        raise ValueError("hitl must be one of: auto-approve, deny, interrupt")
    flow_path_str: str | None = None
    if isinstance(flow_source, Mapping):
        flow = dict(flow_source)
    else:
        flow_path = Path(flow_source)
        if not flow_path.is_file():
            raise FileNotFoundError(f"Flow definition not found: {flow_path}")
        flow_path_str = str(flow_path)
        loaded = _load_structured_file(flow_path)
        if not isinstance(loaded, dict):
            raise ValueError("Flow definition must be a JSON or YAML object.")
        flow = dict(loaded)

    nodes = list(flow.get("nodes") or [])
    edges = list(flow.get("edges") or [])
    if not nodes:
        raise ValueError("Flow definition requires at least one node in 'nodes'.")
    node_by_id = {str(n.get("id")): n for n in nodes if isinstance(n, dict) and n.get("id")}
    if len(node_by_id) != len(nodes):
        raise ValueError("Every node must be an object with a unique non-empty 'id'.")
    for edge in edges:
        src = str(edge.get("source") or edge.get("from") or "")
        dst = str(edge.get("target") or edge.get("to") or "")
        if src not in node_by_id or dst not in node_by_id:
            raise ValueError(f"Edge references unknown node id: {src!r} -> {dst!r}")

    policy: dict[str, Any] = {}
    if policy_path is not None:
        loaded_pol = _load_structured_file(policy_path)
        if isinstance(loaded_pol, dict):
            policy = loaded_pol

    mock_tools: dict[str, Any] = {}
    if mock_mcp_path is not None:
        loaded_mcp = _load_structured_file(mock_mcp_path)
        if isinstance(loaded_mcp, dict):
            mock_tools = loaded_mcp

    input_guard = evaluate_local_guardrails(prompt, policy=policy)
    if not input_guard["allowed"]:
        blocked_result: dict[str, Any] = {
            "flowName": flow.get("name") or "local-flow",
            "status": "blocked_by_guardrail",
            "inputGuardrail": input_guard,
            "steps": [],
            "passed": False,
        }
        receipt = save_local_run_receipt(
            kind="flow",
            spec={"flowPath": flow_path_str, "flowName": blocked_result["flowName"], "prompt": prompt},
            result=blocked_result,
            passed=False,
            state_dir=state_dir,
        )
        return {**blocked_result, "runId": receipt["runId"], "receiptPath": receipt["receiptPath"]}

    # Topological execution order (preserving declared order as tie-breaker)
    indegree: dict[str, int] = {nid: 0 for nid in node_by_id}
    adj: dict[str, list[str]] = {nid: [] for nid in node_by_id}
    for edge in edges:
        src = str(edge.get("source") or edge.get("from"))
        dst = str(edge.get("target") or edge.get("to"))
        adj[src].append(dst)
        indegree[dst] += 1
    queue = [nid for nid in node_by_id if indegree[nid] == 0]
    order: list[str] = []
    while queue:
        cur = queue.pop(0)
        order.append(cur)
        for nxt in adj[cur]:
            indegree[nxt] -= 1
            if indegree[nxt] == 0:
                queue.append(nxt)
    if len(order) != len(node_by_id):
        raise ValueError("Flow graph contains a cycle; local DAG validation failed closed.")

    steps_trace: list[dict[str, Any]] = []
    status = "succeeded"
    current_text = input_guard["redactedText"]

    for nid in order:
        node = node_by_id[nid]
        ntype = str(node.get("type") or "agent").lower()
        tool_name = str(node.get("tool") or node.get("name") or nid)
        external_write = bool(node.get("externalWrite") or node.get("requiresApproval"))
        step_guard = evaluate_local_guardrails(
            current_text,
            policy=policy,
            tool_action={"tool": tool_name, "externalWrite": external_write}
            if ntype in {"tool", "mcp", "action"} or external_write
            else None,
        )
        if step_guard["decision"] == "interrupt":
            if hitl == "deny":
                steps_trace.append({"nodeId": nid, "type": ntype, "status": "rejected_hitl", "guardrail": step_guard})
                status = "rejected"
                break
            if hitl == "interrupt":
                steps_trace.append(
                    {"nodeId": nid, "type": ntype, "status": "awaiting_approval", "guardrail": step_guard}
                )
                status = "awaiting_approval"
                break
            hitl_note = "auto_approved"
        else:
            hitl_note = "not_required"

        tool_output: Any = mock_tools.get(tool_name) or mock_tools.get(nid)
        if tool_output is None:
            tool_output = {"ok": True, "nodeId": nid, "summary": f"Executed {ntype} '{tool_name}' on local emulator"}
        steps_trace.append(
            {
                "nodeId": nid,
                "type": ntype,
                "tool": tool_name,
                "status": "completed",
                "hitl": hitl_note,
                "output": tool_output,
            }
        )
        current_text = json.dumps(tool_output, sort_keys=True) if not isinstance(tool_output, str) else tool_output

    passed = status == "succeeded"
    result = {
        "flowName": flow.get("name") or "local-flow",
        "status": status,
        "executionOrder": order,
        "inputGuardrail": input_guard,
        "steps": steps_trace,
        "finalOutput": current_text,
        "passed": passed,
    }
    receipt = save_local_run_receipt(
        kind="flow",
        spec={"flowPath": flow_path_str, "flowName": result["flowName"], "prompt": prompt, "flow": flow},
        result=result,
        passed=passed,
        state_dir=state_dir,
    )
    return {**result, "runId": receipt["runId"], "receiptPath": receipt["receiptPath"]}


def run_local_reimaginer_shadow(
    baseline_path: str | Path,
    candidate_path: str | Path,
    *,
    min_agreement: float = 0.9,
    state_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Compare Reimaginer candidate outputs against baseline traces to verify shadow-mode agreement."""

    def _read_records(p: Path) -> list[dict[str, Any]]:
        if not p.is_file():
            raise FileNotFoundError(f"Trace file not found: {p}")
        raw = p.read_text(encoding="utf-8").strip()
        if not raw:
            return []
        if raw.startswith("["):
            parsed = json.loads(raw)
            return [dict(item) for item in parsed if isinstance(item, dict)]
        return [json.loads(line) for line in raw.splitlines() if line.strip()]

    base_rows = _read_records(Path(baseline_path))
    cand_rows = _read_records(Path(candidate_path))
    if not base_rows:
        raise ValueError("Baseline trace file is empty.")

    cand_by_id = {str(r.get("id") or i): r for i, r in enumerate(cand_rows)}
    agreed = 0
    divergences: list[dict[str, Any]] = []
    for idx, brow in enumerate(base_rows):
        key = str(brow.get("id") or idx)
        crow = cand_by_id.get(key)
        b_dec = brow.get("decision", brow.get("output"))
        c_dec = crow.get("decision", crow.get("output")) if crow is not None else None
        if crow is not None and b_dec == c_dec:
            agreed += 1
        else:
            divergences.append({"id": key, "baseline": b_dec, "candidate": c_dec})

    rate = round(agreed / len(base_rows), 4)
    passed = rate >= min_agreement
    result = {
        "baselinePath": str(baseline_path),
        "candidatePath": str(candidate_path),
        "totalCases": len(base_rows),
        "agreedCases": agreed,
        "divergentCases": len(divergences),
        "agreementRate": rate,
        "minAgreementGate": min_agreement,
        "passed": passed,
        "divergences": divergences[:25],
    }
    receipt = save_local_run_receipt(
        kind="reimaginer_shadow",
        spec={"baselinePath": str(baseline_path), "candidatePath": str(candidate_path), "minAgreement": min_agreement},
        result=result,
        passed=passed,
        state_dir=state_dir,
    )
    return {**result, "runId": receipt["runId"], "receiptPath": receipt["receiptPath"]}


# ---------------------------------------------------------------------------
# Compute Local Sandbox Emulator (FCLI-22c)
# ---------------------------------------------------------------------------


def _sandbox_ledger_path(state_dir: str | Path | None = None) -> Path:
    root = _resolve_state_root(state_dir)
    sdir = root / "local-sandboxes"
    sdir.mkdir(parents=True, exist_ok=True)
    return sdir / "sandboxes.json"


def _read_sandbox_ledger(state_dir: str | Path | None = None) -> dict[str, dict[str, Any]]:
    path = _sandbox_ledger_path(state_dir)
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return raw if isinstance(raw, dict) else {}


def _write_sandbox_ledger(data: Mapping[str, dict[str, Any]], state_dir: str | Path | None = None) -> None:
    path = _sandbox_ledger_path(state_dir)
    path.write_text(json.dumps(dict(data), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _detect_container_runtime(preferred: str = "auto") -> str:
    pref = preferred.strip().lower()
    if pref == "subprocess":
        return "subprocess"
    if pref in {"docker", "podman"}:
        if shutil.which(pref):
            return pref
        raise RuntimeError(f"Requested sandbox runtime '{pref}' is not installed in PATH.")
    for candidate in ("docker", "podman"):
        if shutil.which(candidate):
            probe = subprocess.run([candidate, "info"], capture_output=True, text=True, timeout=5, check=False)  # nosec B603
            if probe.returncode == 0:
                return candidate
    return "subprocess"


def local_sandbox_create(
    *,
    name: str,
    image: str = "python:3.13-slim",
    runtime: str = "auto",
    state_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Create a local sandbox workspace emulating Forward Sandboxes (`/workspace` contract)."""
    resolved_runtime = _detect_container_runtime(runtime)
    sid = f"lsbx_{uuid.uuid4().hex[:10]}"
    root = _resolve_state_root(state_dir)
    ws_dir = (root / "local-sandboxes" / sid / "workspace").resolve()
    ws_dir.mkdir(parents=True, exist_ok=True)
    record: dict[str, Any] = {
        "id": sid,
        "name": name,
        "image": image,
        "runtime": resolved_runtime,
        "status": "running",
        "workspaceDir": str(ws_dir),
        "snapshots": [],
        "createdAt": _now_iso(),
    }
    ledger = _read_sandbox_ledger(state_dir)
    ledger[sid] = record
    _write_sandbox_ledger(ledger, state_dir)
    return record


def local_sandbox_list(*, state_dir: str | Path | None = None) -> dict[str, Any]:
    ledger = _read_sandbox_ledger(state_dir)
    items = list(ledger.values())
    return {"sandboxes": items, "count": len(items)}


def local_sandbox_exec(
    sandbox_id: str,
    command: str,
    *,
    workdir: str | None = None,
    timeout: float = 60.0,
    state_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Execute a command inside a local emulated sandbox (`/workspace` parity)."""
    ledger = _read_sandbox_ledger(state_dir)
    rec = ledger.get(sandbox_id)
    if rec is None:
        raise KeyError(f"Local sandbox not found: {sandbox_id}")
    ws_dir = Path(rec["workspaceDir"])
    ws_dir.mkdir(parents=True, exist_ok=True)

    runtime = str(rec.get("runtime") or "subprocess")
    t0 = time.monotonic()
    if runtime in {"docker", "podman"} and shutil.which(runtime):
        container_wd = workdir or "/workspace"
        proc = subprocess.run(
            [
                runtime,
                "run",
                "--rm",
                "-v",
                f"{ws_dir}:/workspace",
                "-w",
                container_wd,
                str(rec["image"]),
                "sh",
                "-c",
                command,
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )  # nosec B603
    else:
        cwd = ws_dir if not workdir or workdir == "/workspace" else (ws_dir / workdir.lstrip("/"))
        cwd.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            ["/bin/sh", "-c", command],
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env={**os.environ, "FORWARD_SANDBOX_ID": sandbox_id, "FORWARD_SANDBOX_WORKSPACE": str(ws_dir)},
        )  # nosec B603
    elapsed_ms = round((time.monotonic() - t0) * 1000, 2)
    return {
        "sandboxId": sandbox_id,
        "runtime": runtime,
        "exitCode": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
        "elapsedMs": elapsed_ms,
    }


def local_sandbox_snapshot(
    sandbox_id: str,
    *,
    name: str | None = None,
    state_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Capture a local point-in-time filesystem snapshot of a sandbox workspace."""
    ledger = _read_sandbox_ledger(state_dir)
    rec = ledger.get(sandbox_id)
    if rec is None:
        raise KeyError(f"Local sandbox not found: {sandbox_id}")
    snap_id = f"lsnap_{uuid.uuid4().hex[:10]}"
    ws_dir = Path(rec["workspaceDir"])
    snap_dir = ws_dir.parent / "snapshots" / snap_id
    snap_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ws_dir, snap_dir, dirs_exist_ok=True)
    snap = {
        "snapshotId": snap_id,
        "sandboxId": sandbox_id,
        "name": name or snap_id,
        "snapshotPath": str(snap_dir),
        "createdAt": _now_iso(),
    }
    rec.setdefault("snapshots", []).append(snap)
    _write_sandbox_ledger(ledger, state_dir)
    return snap


def local_sandbox_delete(sandbox_id: str, *, state_dir: str | Path | None = None) -> dict[str, Any]:
    """Delete a local emulated sandbox and its workspace directory."""
    ledger = _read_sandbox_ledger(state_dir)
    rec = ledger.pop(sandbox_id, None)
    if rec is None:
        raise KeyError(f"Local sandbox not found: {sandbox_id}")
    sbx_root = Path(rec["workspaceDir"]).parent
    if sbx_root.is_dir():
        shutil.rmtree(sbx_root, ignore_errors=True)
    _write_sandbox_ledger(ledger, state_dir)
    return {"sandboxId": sandbox_id, "deleted": True}


# ---------------------------------------------------------------------------
# Promotion Plan Helper (Local -> Remote TEST/PROD)
# ---------------------------------------------------------------------------


def build_remote_promotion_plan(
    run_id: str,
    *,
    target_env: str = "test",
    state_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Translate a passing local `.fwdi/runs/<run_id>.json` receipt into a concrete remote `fwdi` command."""
    receipt = load_local_run_receipt(run_id, state_dir=state_dir)
    if not receipt.get("passed"):
        raise ValueError(f"Local run '{run_id}' did not pass; fix local failures before promoting to '{target_env}'.")
    kind = str(receipt.get("kind") or "")
    spec = dict(receipt.get("spec") or {})
    grid_url = "https://bff.test.fwdi.ai" if target_env == "test" else "https://bff.fwdi.ai"

    if kind == "train":
        spec_path = spec.get("specPath")
        base_m = spec.get("baseModel", "open/qwen3.8-flash")
        method = spec.get("method", "lora")
        cmd = (
            f"fwdi --grid-url {grid_url} train submit --spec {spec_path}"
            if spec_path
            else f"fwdi --grid-url {grid_url} train submit --model {base_m} --method {method}"
        )
    elif kind == "eval":
        eval_m = spec.get("model", "open/qwen3.8-flash")
        eval_ds = spec.get("datasetPath", "")
        cmd = f"fwdi --grid-url {grid_url} eval run --model {eval_m} --dataset {eval_ds}"
    elif kind == "env_verify":
        cmd = f"fwdi --grid-url {grid_url} env push {spec.get('target', '.')}"
    elif kind == "flow":
        flow_path = spec.get("flowPath") or "flow.json"
        cmd = f"fwdi --grid-url {grid_url} studio flows save --file {flow_path}"
    elif kind == "reimaginer_shadow":
        cmd = f"fwdi --grid-url {grid_url} reimaginer workspace"
    else:
        cmd = f"fwdi --grid-url {grid_url} doctor"

    return {
        "runId": run_id,
        "kind": kind,
        "targetEnvironment": target_env,
        "gridUrl": grid_url,
        "readyForRemote": True,
        "recommendedCommand": cmd,
        "receiptPath": receipt.get("receiptPath"),
    }


__all__ = [
    "DEFAULT_LOCAL_STATE_DIR",
    "build_remote_promotion_plan",
    "evaluate_local_guardrails",
    "evaluate_local_roe",
    "list_local_run_receipts",
    "load_local_run_receipt",
    "local_sandbox_create",
    "local_sandbox_delete",
    "local_sandbox_exec",
    "local_sandbox_list",
    "local_sandbox_snapshot",
    "run_local_env_verify",
    "run_local_eval",
    "run_local_flow",
    "run_local_reimaginer_shadow",
    "run_local_train_smoke",
    "save_local_run_receipt",
    "validate_local_dataset",
]
