"""Machine-readable CLI output, exit codes, secret redaction, idempotency, and polling primitives (`FCLI-03`)."""

from __future__ import annotations

import enum
import hashlib
import json
import re
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import httpx

OutputFormat = Literal["json", "jsonl", "table", "text"]

_SECRET_PATTERN = re.compile(
    r"(?i)(fwk_[A-Za-z0-9_\-]{6,}|axk_[A-Za-z0-9_\-]{6,}|fwsa_[A-Za-z0-9_\-]{6,}|sk_[A-Za-z0-9_\-]{10,}|Bearer\s+[A-Za-z0-9._\-]{8,})"
)
_SENSITIVE_KEY_TOKENS: tuple[str, ...] = ("api_key", "apikey", "token", "secret", "password", "authorization")


class CLIExitCode(enum.IntEnum):
    """Stable exit codes for automated scripts, CI pipelines, and coding agents (`FCLI-03`)."""

    OK = 0
    ERROR = 1
    USAGE = 2
    AUTH = 3
    ENTITLEMENT = 4
    NOT_FOUND = 5
    CONFLICT = 6
    RATE_LIMITED = 7
    TRANSIENT = 8
    TIMEOUT = 9
    AWAITING_OWNER_AGREEMENT = 20


@dataclass(frozen=True)
class StructuredCliError:
    """Normalized machine-readable error payload emitted on stderr when CLI commands fail."""

    code: str
    message: str
    exit_code: CLIExitCode
    http_status: int | None = None
    retry_after_seconds: float | None = None
    remediation: str | None = None
    request_id: str | None = None
    missing_scope: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "error": redact_text(self.message),
            "errorDetail": {
                "code": self.code,
                "message": redact_text(self.message),
                "exitCode": int(self.exit_code),
            },
        }
        if self.http_status is not None:
            payload["errorDetail"]["httpStatus"] = self.http_status
        if self.retry_after_seconds is not None:
            payload["errorDetail"]["retryAfterSeconds"] = self.retry_after_seconds
        if self.remediation:
            payload["errorDetail"]["remediation"] = self.remediation
        if self.request_id:
            payload["errorDetail"]["requestId"] = self.request_id
        if self.missing_scope:
            payload["errorDetail"]["missingScope"] = self.missing_scope
        return payload


def mask_secret(secret: str | None) -> str:
    """Mask an API key or bearer token while preserving a short non-sensitive prefix/suffix fingerprint."""
    if not secret:
        return ""
    cleaned = secret.strip()
    if len(cleaned) <= 8:
        return "****"
    return f"{cleaned[:4]}...{cleaned[-4:]}"


def redact_text(text: str) -> str:
    """Redact API keys and bearer tokens from free-form text or exception messages."""

    def _replace(match: re.Match[str]) -> str:
        raw = match.group(0)
        if raw.lower().startswith("bearer "):
            return "Bearer ****"
        return mask_secret(raw)

    return _SECRET_PATTERN.sub(_replace, text)


def redact_mapping(value: Any) -> Any:
    """Recursively redact sensitive fields and inline secrets from JSON-like structures."""
    if isinstance(value, Mapping):
        out: dict[str, Any] = {}
        for key, item in value.items():
            key_str = str(key)
            key_lower = key_str.lower()
            if any(tok in key_lower for tok in _SENSITIVE_KEY_TOKENS) and isinstance(item, str):
                out[key_str] = mask_secret(item)
            else:
                out[key_str] = redact_mapping(item)
        return out
    if isinstance(value, list):
        return [redact_mapping(v) for v in value]
    if isinstance(value, tuple):
        return [redact_mapping(v) for v in value]
    if isinstance(value, str):
        return redact_text(value)
    return value


def classify_exception(exc: BaseException) -> StructuredCliError:
    """Map SDK/HTTP/CLI exceptions into stable exit codes and structured error payloads."""
    from fwdi.service_accounts import ForwardApiError

    if isinstance(exc, ForwardApiError):
        return StructuredCliError(
            code=exc.code,
            message=exc.message,
            exit_code=exc.cli_exit_code,
            http_status=exc.status_code,
            retry_after_seconds=exc.retry_after_seconds,
            request_id=exc.request_id,
            missing_scope=exc.missing_scope,
        )
    if isinstance(exc, httpx.HTTPStatusError):
        status = int(exc.response.status_code)
        retry_after: float | None = None
        raw_ra = exc.response.headers.get("Retry-After")
        if raw_ra:
            try:
                retry_after = float(raw_ra)
            except ValueError:
                retry_after = None
        detail = ""
        server_code: str | None = None
        request_id: str | None = exc.response.headers.get("X-Request-Id") or None
        missing_scope: str | None = None
        try:
            body = exc.response.json()
            if isinstance(body, Mapping):
                raw_detail = body.get("detail")
                if isinstance(raw_detail, Mapping):
                    detail = str(raw_detail.get("message") or raw_detail.get("code") or "")
                    if isinstance(raw_detail.get("code"), str) and raw_detail["code"].strip():
                        server_code = raw_detail["code"].strip()
                else:
                    detail = str(body.get("message") or raw_detail or body.get("error") or "")
                if server_code is None and isinstance(body.get("code"), str) and body["code"].strip():
                    server_code = body["code"].strip()
                if isinstance(body.get("requestId"), str) and body["requestId"].strip():
                    request_id = body["requestId"].strip()
                if isinstance(body.get("missingScope"), str) and body["missingScope"].strip():
                    missing_scope = body["missingScope"].strip()
        except ValueError:
            detail = exc.response.text[:300]
        msg = detail or str(exc)
        if status == 401:
            return StructuredCliError(
                code=server_code or "AUTH_REQUIRED",
                message=msg,
                exit_code=CLIExitCode.AUTH,
                http_status=status,
                request_id=request_id,
                remediation=(
                    "Run `forward auth login --key <fwk_...>` or `--client-id <svc_...> --client-secret <fwsa_...>`."
                ),
            )
        if status == 403:
            return StructuredCliError(
                code=server_code or "ENTITLEMENT_OR_PERMISSION_DENIED",
                message=msg,
                exit_code=CLIExitCode.ENTITLEMENT,
                http_status=status,
                request_id=request_id,
                missing_scope=missing_scope,
                remediation="Run `forward capabilities` to inspect enabled scopes for your active organization.",
            )
        if status == 404:
            return StructuredCliError(
                code=server_code or "NOT_FOUND",
                message=msg,
                exit_code=CLIExitCode.NOT_FOUND,
                http_status=status,
                request_id=request_id,
            )
        if status in {409, 412}:
            if server_code in {"OWNER_AGREEMENT_REQUIRED", "ACTION_AGREEMENT_NOT_APPROVED"}:
                return StructuredCliError(
                    code=server_code,
                    message=msg,
                    exit_code=CLIExitCode.AWAITING_OWNER_AGREEMENT,
                    http_status=status,
                    request_id=request_id,
                    remediation=(
                        "Submit a disruptive action request with `forward clusters requests create <cluster_id> "
                        "--for <owner_org_id> --action <action> --summary ... --reason ...`."
                    ),
                )
            return StructuredCliError(
                code=server_code or ("PRECONDITION_FAILED" if status == 412 else "CONFLICT"),
                message=msg,
                exit_code=CLIExitCode.CONFLICT,
                http_status=status,
                request_id=request_id,
            )
        if status == 422:
            return StructuredCliError(
                code="VALIDATION_ERROR",
                message=msg,
                exit_code=CLIExitCode.USAGE,
                http_status=status,
            )
        if status == 429:
            return StructuredCliError(
                code="RATE_LIMITED",
                message=msg,
                exit_code=CLIExitCode.RATE_LIMITED,
                http_status=status,
                retry_after_seconds=retry_after,
                remediation="Retry with exponential backoff honoring retryAfterSeconds.",
            )
        if status >= 500:
            remediation = (
                "If 503 cold-start or unavailable before execution, retry with bounded backoff "
                "(honoring Retry-After if present); otherwise check whether the action took effect first."
                if status == 503
                else (
                    "Safe to retry with bounded backoff only if the command reads data; "
                    "otherwise check whether the action took effect first."
                )
            )
            return StructuredCliError(
                code="UPSTREAM_TRANSIENT",
                message=msg,
                exit_code=CLIExitCode.TRANSIENT,
                http_status=status,
                retry_after_seconds=retry_after,
                remediation=remediation,
            )
        return StructuredCliError(
            code="HTTP_ERROR",
            message=msg,
            exit_code=CLIExitCode.ERROR,
            http_status=status,
        )
    if isinstance(exc, (TimeoutError, httpx.TimeoutException)):
        return StructuredCliError(
            code="TIMEOUT",
            message=str(exc),
            exit_code=CLIExitCode.TIMEOUT,
            remediation=(
                "Inspect resource status before retrying; the operation may still be running "
                "(client HTTP timeout is 600s, so keep server-side --timeout below 600)."
            ),
        )
    if isinstance(exc, httpx.TransportError):
        return StructuredCliError(
            code="NETWORK_ERROR",
            message=str(exc),
            exit_code=CLIExitCode.TRANSIENT,
            remediation="Verify connectivity and endpoints with `forward doctor`.",
        )
    if isinstance(exc, PermissionError):
        return StructuredCliError(
            code="PERMISSION_DENIED",
            message=str(exc),
            exit_code=CLIExitCode.ENTITLEMENT,
        )
    if isinstance(exc, (ValueError, FileNotFoundError)):
        return StructuredCliError(
            code="INVALID_INPUT",
            message=str(exc),
            exit_code=CLIExitCode.USAGE,
        )
    return StructuredCliError(
        code="CLI_ERROR",
        message=str(exc),
        exit_code=CLIExitCode.ERROR,
    )


def derive_idempotency_key(operation: str, payload: Mapping[str, Any], *, explicit_key: str | None = None) -> str:
    """Return caller-supplied idempotency key or derive a deterministic SHA-256 operation key."""
    if explicit_key and explicit_key.strip():
        return explicit_key.strip()
    canonical = json.dumps({"op": operation, "payload": payload}, sort_keys=True, separators=(",", ":"), default=str)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:24]
    return f"fwdi-{operation.replace('.', '-')}-{digest}"


def parse_size_gib(raw: str | int | float) -> float:
    """Parse human-friendly GiB/MiB size strings (e.g. ``4G``, ``4Gi``, ``4096M``, ``20``) into GiB."""
    if isinstance(raw, (int, float)):
        return float(raw)
    cleaned = str(raw).strip()
    m = re.fullmatch(r"^([0-9]+(?:\.[0-9]+)?)\s*(Ki|K|Mi|M|Gi|G|Ti|T)?B?$", cleaned, re.IGNORECASE)
    if not m:
        raise ValueError(f"Invalid size specification {raw!r}; expected e.g. '4', '4G', '20Gi', or '512M'.")
    amount = float(m.group(1))
    unit = (m.group(2) or "G").lower()
    if unit in {"g", "gi"}:
        return amount
    if unit in {"m", "mi"}:
        return amount / 1024.0
    if unit in {"t", "ti"}:
        return amount * 1024.0
    if unit in {"k", "ki"}:
        return amount / (1024.0 * 1024.0)
    return amount


def project_fields(data: Any, fields: Sequence[str] | None) -> Any:
    """Project selected top-level keys on dict or list-of-dict payloads when `--fields` is specified."""
    if not fields:
        return data
    wanted = [f.strip() for f in fields if f.strip()]
    if not wanted:
        return data
    if isinstance(data, Mapping):
        # If payload wraps a single collection key (e.g. {"models": [...]} or {"clusters": [...]}), project items.
        if len(data) == 1:
            only_key = next(iter(data))
            only_val = data[only_key]
            if isinstance(only_val, list) and all(isinstance(x, Mapping) for x in only_val):
                return {only_key: [{k: item.get(k) for k in wanted if k in item} for item in only_val]}
        return {k: data.get(k) for k in wanted if k in data}
    if isinstance(data, list):
        return [{k: item.get(k) for k in wanted if k in item} if isinstance(item, Mapping) else item for item in data]
    return data


def format_output(data: Any, *, output_format: OutputFormat = "json", fields: Sequence[str] | None = None) -> str:
    """Format CLI command results into JSON, JSONL, human table, or plain text (`FCLI-03`)."""
    projected = project_fields(data, fields)
    if output_format == "json":
        return json.dumps(projected, indent=2, default=str)
    if output_format == "jsonl":
        if isinstance(projected, Mapping) and len(projected) == 1:
            only_val = next(iter(projected.values()))
            if isinstance(only_val, list):
                return "\n".join(json.dumps(item, separators=(",", ":"), default=str) for item in only_val)
        if isinstance(projected, list):
            return "\n".join(json.dumps(item, separators=(",", ":"), default=str) for item in projected)
        return json.dumps(projected, separators=(",", ":"), default=str)
    if output_format == "table":
        rows: list[Mapping[str, Any]] = []
        if isinstance(projected, list) and all(isinstance(x, Mapping) for x in projected):
            rows = projected
        elif isinstance(projected, Mapping) and len(projected) == 1:
            only_val = next(iter(projected.values()))
            if isinstance(only_val, list) and all(isinstance(x, Mapping) for x in only_val):
                rows = only_val
        if not rows and isinstance(projected, Mapping):
            rows = [projected]
        if not rows:
            return "(empty)"
        cols: list[str] = []
        for row in rows:
            for k in row:
                ks = str(k)
                if ks not in cols:
                    cols.append(ks)
        widths = {c: max(len(c), *(len(str(r.get(c, ""))) for r in rows)) for c in cols}
        header = "  ".join(c.ljust(widths[c]) for c in cols)
        sep = "  ".join("-" * widths[c] for c in cols)
        lines = [header, sep]
        for row in rows:
            lines.append("  ".join(str(row.get(c, "")).ljust(widths[c]) for c in cols))
        return "\n".join(lines)
    # text
    if isinstance(projected, Mapping):
        return "\n".join(f"{k}: {v}" for k, v in projected.items())
    return str(projected)


def poll_until_terminal(
    fetch_fn: Callable[[], dict[str, Any]],
    *,
    is_terminal: Callable[[dict[str, Any]], bool],
    interval_seconds: float = 2.0,
    timeout_seconds: float = 600.0,
    sleep_fn: Callable[[float], None] = time.sleep,
    clock_fn: Callable[[], float] = time.monotonic,
) -> dict[str, Any]:
    """Poll an async operation with bounded interval and hard timeout until terminal status."""
    deadline = clock_fn() + max(0.0, timeout_seconds)
    latest = fetch_fn()
    while not is_terminal(latest):
        remaining = deadline - clock_fn()
        if remaining <= 0:
            raise TimeoutError(
                f"Timed out after {timeout_seconds:.1f}s waiting for operation to reach terminal status "
                f"(last status: {latest.get('status')!r})."
            )
        sleep_fn(min(max(0.05, interval_seconds), remaining))
        latest = fetch_fn()
    return latest


__all__ = [
    "CLIExitCode",
    "OutputFormat",
    "StructuredCliError",
    "classify_exception",
    "derive_idempotency_key",
    "format_output",
    "mask_secret",
    "parse_size_gib",
    "poll_until_terminal",
    "project_fields",
    "redact_mapping",
    "redact_text",
]
