"""Workspace servicing, cluster M3 self-service, and partner/reseller helpers (`FCLI-15` / `FCLI-16`).

Keeps secret handling, decimal-exact UTC usage reporting, versioned policy diffing,
default-deny support bundles, Helm values suggestions, add-on lifecycle planning,
namespace-scoped OIDC cluster delegation, and Elastic Yield eligibility guards
cleanly separated from CLI argument parsing.
"""

from __future__ import annotations

import csv
import difflib
import hashlib
import io
import json
import os
import platform
import re
import subprocess
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import yaml

from fwdi.contracts import mask_secret, redact_mapping, redact_text
from fwdi.helm_preflight import (
    MANAGED_ADDON_SUMMARY,
    PROTECTED_SYSTEM_NAMESPACES,
    analyze_rendered_helm_text,
)

# Extra redaction patterns for support bundles (signed URLs, private keys, cookies, kubeconfig blobs).
_SIGNED_URL_PARAM_RE = re.compile(
    r"([?&](?:X-Amz-Signature|X-Amz-Security-Token|X-Amz-Credential|Signature|GoogleAccessId|Expires|sig|token)=)[^&\s\"']+",
    re.IGNORECASE,
)
_PRIVATE_KEY_BLOCK_RE = re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----")
_COOKIE_HEADER_RE = re.compile(
    r'(?i)((?:set-)?cookie\s*:\s*)[A-Za-z0-9_.-]+=(?:"[^"\r\n]*"|[^\s;\r\n"\']*)(?:\s*;\s*[A-Za-z0-9_.-]+=(?:"[^"\r\n]*"|[^\s;\r\n"\']*))*'
)
_SESSION_COOKIE_RE = re.compile(r"(?i)((?:fwdi|forlex)_session=)[^\s;\"']+")

_FORBIDDEN_DELEGATION_ROLES: frozenset[str] = frozenset(
    {
        "cluster-admin",
        "org-admin",
        "organization-admin",
        "forward-tenant-operator",
        "forward-tenant-crd-operator",
        "forward-node-attestor",
    }
)
ALLOWED_NAMESPACE_ROLES: frozenset[str] = frozenset({"developer", "operator", "viewer"})

_DAC07_AUTHORITY_MATRIX: dict[str, dict[str, Any]] = {
    "direct_customer": {
        "namespaceAccessDelegation": "customer_org_admin",
        "maintenanceWindowApproval": "customer_org_admin",
        "changeControlAuthority": "customer_org_admin",
        "escalationPath": "forward_staffed_support",
        "staticKubeconfigZipAllowed": False,
    },
    "reseller_managed": {
        "namespaceAccessDelegation": "reseller_admin_for_child_namespaces",
        "maintenanceWindowApproval": "reseller_admin_with_child_notice",
        "changeControlAuthority": "reseller_admin",
        "escalationPath": "reseller_tier1_then_forward_staffed_support",
        "staticKubeconfigZipAllowed": False,
    },
    "end_customer_scoped": {
        "namespaceAccessDelegation": "read_only_self_namespace",
        "maintenanceWindowApproval": "reseller_co_approval_required",
        "changeControlAuthority": "namespace_workloads_only",
        "escalationPath": "reseller_tier1",
        "staticKubeconfigZipAllowed": False,
    },
}


def _atomic_write_private(path: Path, text: str) -> Path:
    resolved = path.expanduser()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = resolved.parent / f".{resolved.name}.tmp.{os.getpid()}"
    fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise
    os.replace(tmp_path, resolved)
    try:
        os.chmod(resolved, 0o600)
    except OSError:
        pass
    return resolved


def write_one_time_secret_file(path: Path, *, key_id: str, secret: str, name: str, purpose: str | None) -> Path:
    """Persist a one-time API key secret to a 0600 file without echoing it to stdout."""
    payload = {
        "id": key_id,
        "name": name,
        "purpose": purpose,
        "apiKey": secret,
        "writtenAt": datetime.now(UTC).isoformat(),
    }
    return _atomic_write_private(path, json.dumps(payload, indent=2) + "\n")


def rotate_workspace_key(
    *,
    create_fn: Callable[[], dict[str, Any]],
    verify_fn: Callable[[str], dict[str, Any]],
    revoke_fn: Callable[[str], dict[str, Any]],
    old_key_id: str,
    secret_out: Path | None = None,
) -> dict[str, Any]:
    """Execute safe key rotation: create -> verify new key -> revoke old key.

    Never revokes ``old_key_id`` if creation omitted a one-time secret or verification fails.
    Supports both flat ``{"id", "secret"}`` responses and Grid BFF's nested
    ``{"key": {"id", "name", "purpose", ...}, "secret": "fwk_..."}`` envelope.
    """
    created = create_fn()
    raw_key = created.get("key")
    nested_key: Mapping[str, Any] = raw_key if isinstance(raw_key, Mapping) else {}
    new_key_id = str(
        created.get("id") or created.get("keyId") or nested_key.get("id") or nested_key.get("keyId") or ""
    ).strip()
    raw_key_str = raw_key if isinstance(raw_key, str) else ""
    new_secret = str(
        created.get("secret")
        or created.get("apiKey")
        or raw_key_str
        or nested_key.get("secret")
        or created.get("token")
        or ""
    ).strip()
    if not new_key_id:
        raise RuntimeError(
            "KEY_ROTATION_INCOMPLETE: create_key response did not include a key ID; old key was NOT revoked."
        )
    if not new_secret:
        raise RuntimeError(
            f"KEY_ROTATION_SECRET_MISSING: created key '{new_key_id}' returned no one-time secret "
            "(possible lost-response replay); old key was NOT revoked."
        )

    key_name = str(created.get("name") or nested_key.get("name") or "")
    raw_purpose = created.get("purpose") or nested_key.get("purpose")
    key_purpose = str(raw_purpose) if raw_purpose else None

    written_path: str | None = None
    if secret_out is not None:
        written = write_one_time_secret_file(
            secret_out,
            key_id=new_key_id,
            secret=new_secret,
            name=key_name,
            purpose=key_purpose,
        )
        written_path = str(written)

    try:
        verify_result = verify_fn(new_secret)
    except Exception as exc:
        return {
            "status": "verification_failed_old_key_retained",
            "newKeyId": new_key_id,
            "newKeyMasked": mask_secret(new_secret),
            "oldKeyId": old_key_id,
            "oldKeyRevoked": False,
            "secretFile": written_path,
            "verificationError": redact_text(str(exc)),
            "remediation": (
                f"Verify network/scope for '{new_key_id}' before manually revoking '{old_key_id}' "
                f"via `forward keys revoke {old_key_id}`."
            ),
        }

    revoked = revoke_fn(old_key_id)
    result: dict[str, Any] = {
        "status": "rotated",
        "newKeyId": new_key_id,
        "newKeyMasked": mask_secret(new_secret),
        "oldKeyId": old_key_id,
        "oldKeyRevoked": True,
        "revokeReceipt": redact_mapping(revoked),
        "verification": redact_mapping(verify_result),
        "secretDelivery": "protected_file_0600" if written_path else "masked_stdout_use_secret_out",
    }
    if written_path:
        result["secretFile"] = written_path
    else:
        result["oneTimeSecretNote"] = (
            "Pass --secret-out <path> to persist the one-time secret with 0600 permissions; "
            "raw secret is masked from standard output by default."
        )
    return result


def _parse_utc_iso(value: str | None) -> str | None:
    if not value:
        return None
    raw = value.strip()
    if not raw:
        return None
    try:
        ts = float(raw)
        return datetime.fromtimestamp(ts, tz=UTC).isoformat()
    except ValueError:
        pass
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC).isoformat()
    except ValueError:
        return raw


def _safe_decimal(raw: Any) -> Decimal | None:
    if raw is None or isinstance(raw, bool):
        return None
    text = str(raw).strip()
    if not text:
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def parse_usage_export(
    csv_text: str,
    *,
    from_ts: str | None = None,
    to_ts: str | None = None,
    summary: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Parse `/v1/usage/export?format=csv` into decimal-exact totals with explicit UTC bounds and settlement status."""
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    rows: list[dict[str, str]] = [dict(r) for r in reader] if reader.fieldnames else []

    total_acu = Decimal("0")
    total_usd = Decimal("0")
    total_credits = Decimal("0")
    has_acu = False
    has_usd = False
    has_credits = False
    statuses: set[str] = set()

    for row in rows:
        for key in ("acu", "total_acu", "totalAcu", "grid_units", "gridUnits"):
            val = _safe_decimal(row.get(key))
            if val is not None:
                total_acu += val
                has_acu = True
                break
        for key in ("usd", "amount_usd", "amountUsd", "cost_usd", "costUsd"):
            val = _safe_decimal(row.get(key))
            if val is not None:
                total_usd += val
                has_usd = True
                break
        for key in ("credits", "total_credits", "totalCredits"):
            val = _safe_decimal(row.get(key))
            if val is not None:
                total_credits += val
                has_credits = True
                break
        st = str(row.get("settlement_status") or row.get("settlementStatus") or row.get("status") or "").strip().lower()
        if st in {"settled", "estimated", "invoiced", "pending"}:
            statuses.add(st)

    if not has_acu and summary:
        s_acu = _safe_decimal(summary.get("totalAcu") or summary.get("total_acu") or summary.get("acu"))
        if s_acu is not None:
            total_acu = s_acu
            has_acu = True
    if not has_usd and summary:
        s_usd = _safe_decimal(summary.get("totalUsd") or summary.get("total_usd") or summary.get("costUsd"))
        if s_usd is not None:
            total_usd = s_usd
            has_usd = True

    if statuses == {"settled"}:
        settlement_status = "settled"
    elif "settled" in statuses and len(statuses) > 1:
        settlement_status = "mixed_estimated_and_settled"
    elif summary and str(summary.get("settlementStatus") or "").strip().lower() == "settled":
        settlement_status = "settled"
    else:
        settlement_status = "estimated"

    return {
        "periodUtc": {
            "from": _parse_utc_iso(from_ts),
            "to": _parse_utc_iso(to_ts),
            "exportedAt": datetime.now(UTC).isoformat(),
        },
        "rowCount": len(rows),
        "units": {
            "acu": "ACU",
            "currency": "USD",
        },
        "totalsDecimal": {
            "acu": str(total_acu.normalize()) if has_acu else None,
            "usd": str(total_usd.quantize(Decimal("0.0001"))) if has_usd else None,
            "credits": str(total_credits.normalize()) if has_credits else None,
        },
        "settlementStatus": settlement_status,
        "invoiceNote": (
            "Usage exports reflect metered ledger records; official tax invoices and settled statements "
            "are issued separately via contracted billing reconciliation (ENG-9065)."
        ),
        "rows": rows,
        "csv": csv_text,
    }


def compute_policy_diff(
    current: Mapping[str, Any],
    proposed: Mapping[str, Any],
    *,
    policy_name: str,
) -> dict[str, Any]:
    """Compute a deterministic JSON field diff and unified diff between current and proposed policy."""
    cur_canon = json.dumps(current, indent=2, sort_keys=True) + "\n"
    prop_canon = json.dumps(proposed, indent=2, sort_keys=True) + "\n"
    unified = "".join(
        difflib.unified_diff(
            cur_canon.splitlines(keepends=True),
            prop_canon.splitlines(keepends=True),
            fromfile=f"{policy_name}:current",
            tofile=f"{policy_name}:proposed",
        )
    )
    all_keys = sorted(set(current.keys()) | set(proposed.keys()))
    added: list[str] = []
    removed: list[str] = []
    changed: list[dict[str, Any]] = []
    for k in all_keys:
        if k not in current:
            added.append(k)
        elif k not in proposed:
            removed.append(k)
        elif current[k] != proposed[k]:
            changed.append({"field": k, "before": current[k], "after": proposed[k]})

    return {
        "policy": policy_name,
        "hasChanges": bool(added or removed or changed),
        "currentDigest": "sha256:" + hashlib.sha256(cur_canon.encode("utf-8")).hexdigest(),
        "proposedDigest": "sha256:" + hashlib.sha256(prop_canon.encode("utf-8")).hexdigest(),
        "addedFields": added,
        "removedFields": removed,
        "changedFields": changed,
        "unifiedDiff": unified,
    }


def sanitize_support_text(text: str) -> str:
    """Strip secrets, signed URL query tokens, private key blocks, and session cookies."""
    cleaned = _PRIVATE_KEY_BLOCK_RE.sub("[REDACTED_PRIVATE_KEY]", text)
    cleaned = _SIGNED_URL_PARAM_RE.sub(r"\1[REDACTED]", cleaned)
    cleaned = _COOKIE_HEADER_RE.sub(r"\1[REDACTED]", cleaned)
    cleaned = _SESSION_COOKIE_RE.sub(r"\1[REDACTED]", cleaned)
    return redact_text(cleaned)


def _sanitize_support_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        out: dict[str, Any] = {}
        for k, v in value.items():
            raw_key = str(k)
            scrubbed_key = sanitize_support_text(raw_key) or "redacted_key"
            safe_key = scrubbed_key
            suffix = 1
            while safe_key in out:
                safe_key = f"{scrubbed_key}_{suffix}"
                suffix += 1
            kl = raw_key.lower()
            sl = safe_key.lower()
            if any(
                deny in kl or deny in sl
                for deny in (
                    "secret",
                    "token",
                    "password",
                    "api_key",
                    "apikey",
                    "authorization",
                    "cookie",
                    "private_key",
                    "client-key-data",
                    "client-certificate-data",
                    "signed_url",
                    "signedurl",
                    "presigned",
                    "prompt",
                    "messages",
                    "payload",
                    "contentbase64",
                )
            ):
                out[safe_key] = "[REDACTED]"
            else:
                out[safe_key] = _sanitize_support_value(v)
        return out
    if isinstance(value, list):
        return [_sanitize_support_value(item) for item in value]
    if isinstance(value, str):
        return sanitize_support_text(value)
    return value


def build_support_bundle(
    *,
    request_id: str,
    cli_version: str,
    profile_info: Mapping[str, Any],
    base_url: str,
    grid_base_url: str,
    health_payload: Mapping[str, Any] | None = None,
    public_status_payload: Mapping[str, Any] | None = None,
    route_class: str = "control_plane",
    failure_reason: str | None = None,
    output_path: Path | None = None,
) -> dict[str, Any]:
    """Assemble an allowlisted, default-deny redacted diagnostic bundle for Forward support (`FCLI-15`)."""
    rid = request_id.strip()
    if not rid:
        raise ValueError("INVALID_REQUEST_ID: --request-id must be non-empty.")

    bundle: dict[str, Any] = {
        "schemaVersion": 1,
        "generatedAt": datetime.now(UTC).isoformat(),
        "requestId": sanitize_support_text(rid),
        "redacted": True,
        "allowlistPolicy": "default_deny_secrets_signed_urls_customer_payloads",
        "client": {
            "cliVersion": cli_version,
            "pythonVersion": platform.python_version(),
            "platform": platform.system(),
            "machine": platform.machine(),
        },
        "workspace": {
            "profile": str(profile_info.get("profile") or "default"),
            "orgId": profile_info.get("org_id"),
            "apiKeySource": profile_info.get("api_key_source"),
            "apiKeyMasked": mask_secret(str(profile_info.get("api_key") or "")),
            "baseUrl": sanitize_support_text(base_url),
            "gridBaseUrl": sanitize_support_text(grid_base_url),
        },
        "serviceHealth": {
            "inferenceHealth": _sanitize_support_value(dict(health_payload)) if health_payload else None,
            "publicStatus": _sanitize_support_value(dict(public_status_payload)) if public_status_payload else None,
        },
        "diagnostics": {
            "routeClass": route_class,
            "reason": sanitize_support_text(failure_reason) if failure_reason else None,
            "retryGuidance": (
                "Retry with exponential backoff honoring Retry-After for HTTP 429/503; "
                "pass --idempotency-key on mutating commands to prevent duplicate spend."
            ),
            "actionGuidance": (
                "Review this redacted preview before sharing with Forward Support. "
                "Include the requestId and bundleSha256; never attach raw API keys, kubeconfigs, or customer prompts."
            ),
        },
    }
    canon = json.dumps(bundle, indent=2, sort_keys=True) + "\n"
    digest = "sha256:" + hashlib.sha256(canon.encode("utf-8")).hexdigest()
    bundle["bundleSha256"] = digest

    written: str | None = None
    if output_path is not None:
        written_file = _atomic_write_private(output_path, json.dumps(bundle, indent=2, sort_keys=True) + "\n")
        written = str(written_file)

    return {
        "previewOnly": written is None,
        "outputPath": written,
        "bundleSha256": digest,
        "bundle": bundle,
    }


_ALLOWED_SUPPORT_SEVERITIES: frozenset[str] = frozenset({"low", "normal", "high", "urgent"})
_ALLOWED_SUPPORT_BUNDLE_KEYS: frozenset[str] = frozenset(
    {
        "schemaVersion",
        "bundleVersion",
        "bundleSha256",
        "requestId",
        "routeClass",
        "generatedAt",
        "redacted",
        "allowlistPolicy",
        "client",
        "workspace",
        "serviceHealth",
        "diagnostics",
        "cli",
        "endpoints",
        "health",
        "symptom",
        "redactionPolicy",
    }
)


def prepare_support_request_payload(
    *,
    subject: str,
    message: str,
    severity: str = "normal",
    cluster_id: str | None = None,
    correlated_request_id: str | None = None,
    bundle_sha256: str | None = None,
    diagnostic_bundle: Mapping[str, Any] | None = None,
    source: str = "forward_cli",
    idempotency_key: str | None = None,
) -> tuple[dict[str, Any], str]:
    """Sanitize and allowlist an org-scoped support request payload + deterministic Idempotency-Key (`FCLI-19c`)."""
    sev = severity.strip().lower()
    if sev not in _ALLOWED_SUPPORT_SEVERITIES:
        raise ValueError(
            f"Unsupported support severity {severity!r}; expected one of: {sorted(_ALLOWED_SUPPORT_SEVERITIES)}."
        )
    clean_subject = sanitize_support_text(subject).strip()
    clean_message = sanitize_support_text(message).strip()
    if len(clean_subject) < 3:
        raise ValueError("INVALID_SUPPORT_SUBJECT: --subject must be at least 3 characters after sanitization.")
    if len(clean_message) < 10:
        raise ValueError("INVALID_SUPPORT_MESSAGE: --message must be at least 10 characters after sanitization.")

    clean_bundle: dict[str, Any] | None = None
    if diagnostic_bundle is not None:
        inner_candidate = diagnostic_bundle.get("bundle")
        raw_inner: Mapping[str, Any] = inner_candidate if isinstance(inner_candidate, Mapping) else diagnostic_bundle
        clean_bundle = {
            str(k): _sanitize_support_value(v) for k, v in raw_inner.items() if str(k) in _ALLOWED_SUPPORT_BUNDLE_KEYS
        }

    resolved_bundle_sha = (bundle_sha256 or "").strip() or None
    if not resolved_bundle_sha and clean_bundle and isinstance(clean_bundle.get("bundleSha256"), str):
        resolved_bundle_sha = str(clean_bundle["bundleSha256"]).strip() or None

    payload: dict[str, Any] = {
        "subject": clean_subject[:200],
        "message": clean_message[:4000],
        "severity": sev,
        "source": sanitize_support_text(source).strip()[:64] or "forward_cli",
    }
    if cluster_id and cluster_id.strip():
        payload["clusterId"] = sanitize_support_text(cluster_id).strip()[:128]
    if correlated_request_id and correlated_request_id.strip():
        payload["correlatedRequestId"] = sanitize_support_text(correlated_request_id).strip()[:128]
    if resolved_bundle_sha:
        payload["bundleSha256"] = resolved_bundle_sha
    if clean_bundle is not None:
        payload["diagnosticBundle"] = clean_bundle

    if idempotency_key and idempotency_key.strip():
        resolved_idem = idempotency_key.strip()
    else:
        canon = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        resolved_idem = f"fwdi-sup-{hashlib.sha256(canon.encode('utf-8')).hexdigest()[:32]}"

    return payload, resolved_idem


# --- Dedicated AI Cluster M3 Helpers (Helm --suggest-values, Add-ons Lifecycle, Access Delegation) ---


def suggest_helm_values_diff(
    manifest_text: str,
    *,
    cluster_id: str | None = None,
    installed_crds: Sequence[str] | None = None,
    node_access_level: str = "managed_no_ssh",
    target_namespace: str = "workloads",
) -> dict[str, Any]:
    """Run Plane 2B Helm compatibility check and synthesize a safe suggested `values` YAML diff (`FCLI-15`)."""
    report = analyze_rendered_helm_text(
        manifest_text,
        node_access_level=node_access_level,  # type: ignore[arg-type]
    )
    installed_set = {c.strip().lower() for c in (installed_crds or ()) if c.strip()}

    suggested_values: dict[str, Any] = {}
    recommendations: list[dict[str, Any]] = []
    managed_prerequisites: list[str] = []
    missing_cluster_crds: list[str] = []

    for finding in report.findings:
        policy = finding.policy
        if policy == "forward-private-node-system-namespace-guard":
            suggested_values["namespaceOverride"] = target_namespace
            recommendations.append(
                {
                    "policy": policy,
                    "action": (
                        f"Install chart into tenant namespace '{target_namespace}' "
                        f"(`helm upgrade --install -n {target_namespace}`)."
                    ),
                    "valuesKey": "namespaceOverride",
                }
            )
        elif policy == "forward-hardened-non-root-pod-security":
            pod_sec = suggested_values.setdefault("podSecurityContext", {})
            pod_sec["runAsNonRoot"] = True
            sec = suggested_values.setdefault("securityContext", {})
            sec["privileged"] = False
            sec["allowPrivilegeEscalation"] = False
            sec["capabilities"] = {"drop": ["ALL"]}
            suggested_values["hostNetwork"] = False
            suggested_values["hostPID"] = False
            suggested_values["hostIPC"] = False
            recommendations.append(
                {
                    "policy": policy,
                    "action": "Disable privileged/host namespaces and drop ALL Linux capabilities in chart values.",
                    "valuesKey": "securityContext",
                }
            )
        elif policy == "forward-private-node-addon-crd-guard":
            suggested_values["installCRDs"] = False
            crds_cfg = suggested_values.setdefault("crds", {})
            crds_cfg["enabled"] = False
            if finding.category == "managed_prerequisite_required":
                for addon in MANAGED_ADDON_SUMMARY:
                    aid = str(addon["addonId"])
                    if aid not in managed_prerequisites and any(
                        str(crd).lower() in finding.detail.lower() or aid.split("-")[0] in finding.detail.lower()
                        for crd in addon.get("allowedTenantCrds", ())
                    ):
                        managed_prerequisites.append(aid)
            recommendations.append(
                {
                    "policy": policy,
                    "action": (
                        "Disable chart-managed CRD installation (`installCRDs: false`) "
                        "and rely on platform-managed add-ons."
                    ),
                    "valuesKey": "installCRDs",
                }
            )
        elif policy in {
            "forward-private-node-clusterrole-guard",
            "forward-private-node-clusterrolebinding-guard",
        }:
            rbac_cfg = suggested_values.setdefault("rbac", {})
            rbac_cfg["namespaced"] = True
            rbac_cfg["createClusterRole"] = False
            recommendations.append(
                {
                    "policy": policy,
                    "action": "Switch chart RBAC to namespace-scoped Roles (`rbac.namespaced: true`).",
                    "valuesKey": "rbac",
                }
            )
        elif policy in {"forward-private-node-pv-guard", "forward-private-node-storageclass-guard"}:
            persistence = suggested_values.setdefault("persistence", {})
            persistence["enabled"] = True
            persistence["storageClass"] = "cephfs-tenant"
            recommendations.append(
                {
                    "policy": policy,
                    "action": "Replace sensitive hostPath/PV definitions with tenant PVC storage (`cephfs-tenant`).",
                    "valuesKey": "persistence",
                }
            )
        elif policy == "forward-private-node-scheduling-guard":
            recommendations.append(
                {
                    "policy": policy,
                    "action": "Remove reserved node-attestation tolerations and target approved GPU node shapes.",
                    "valuesKey": "tolerations",
                }
            )

    if installed_crds is not None:
        for addon in MANAGED_ADDON_SUMMARY:
            addon_id = str(addon["addonId"])
            if addon_id in managed_prerequisites:
                for crd in addon.get("allowedTenantCrds", ()):
                    if str(crd).lower() not in installed_set:
                        missing_cluster_crds.append(str(crd))

    suggested_yaml = yaml.safe_dump(suggested_values, sort_keys=False) if suggested_values else "{}\n"
    diff_lines = "".join(
        difflib.unified_diff(
            ["# original chart values (unspecified)\n"],
            suggested_yaml.splitlines(keepends=True),
            fromfile="values.original.yaml",
            tofile="values.plane2b-suggested.yaml",
        )
    )

    return {
        "clusterId": cluster_id,
        "verdict": report.verdict,
        "compatible": report.verdict == "compatible" and not missing_cluster_crds,
        "findingCount": len(report.findings),
        "managedPrerequisites": managed_prerequisites,
        "missingClusterCrds": missing_cluster_crds,
        "suggestedValues": suggested_values,
        "suggestedValuesYaml": suggested_yaml,
        "valuesDiff": diff_lines,
        "recommendations": recommendations,
        "report": report.to_dict(),
    }


_HOSTILE_ADDON_VALUE_KEYS_NORMALIZED: frozenset[str] = frozenset(
    {
        "charturl",
        "repourl",
        "image",
        "imagerepository",
        "imagetag",
        "postrenderer",
        "helmplugins",
        "serviceaccountannotations",
        "clusterrolerules",
        "apiserverproxyconfig",
        "allowimpersonation",
        "oauthclientsecret",
    }
)
_ADDON_KEY_NORM_RE = re.compile(r"[\s\-_]+")


def validate_addon_override_values(values: Mapping[str, Any] | None, *, depth: int = 0) -> dict[str, Any]:
    """Fail-closed client-side validation rejecting hostile managed add-on override keys."""
    if values is None:
        return {}
    if depth > 6:
        raise ValueError("ADDON_VALUES_TOO_DEEP: add-on override values exceed maximum nesting depth.")
    out: dict[str, Any] = {}
    for k, v in values.items():
        key_str = str(k).strip()
        norm = _ADDON_KEY_NORM_RE.sub("", key_str.lower())
        if norm in _HOSTILE_ADDON_VALUE_KEYS_NORMALIZED:
            raise ValueError(
                f"HOSTILE_ADDON_INPUT_FORBIDDEN: key '{key_str}' cannot be passed to platform-managed add-ons."
            )
        if isinstance(v, Mapping):
            out[key_str] = validate_addon_override_values(v, depth=depth + 1)
        elif isinstance(v, list):
            for item in v:
                if isinstance(item, Mapping):
                    validate_addon_override_values(item, depth=depth + 1)
            out[key_str] = list(v)
        else:
            out[key_str] = v
    return out


def parse_addon_override_values(
    *,
    values_source: str | None = None,
    set_items: Sequence[str] = (),
) -> dict[str, Any]:
    """Parse `--values` (file path or inline JSON/YAML) and `--set key=value` overrides fail-closed."""
    merged: dict[str, Any] = {}
    if values_source and values_source.strip():
        src = values_source.strip()
        candidate = Path(src).expanduser()
        if candidate.is_file():
            raw_text = candidate.read_text(encoding="utf-8")
        else:
            raw_text = src
        parsed = yaml.safe_load(raw_text)
        if parsed is not None:
            if not isinstance(parsed, Mapping):
                raise ValueError("INVALID_ADDON_VALUES: --values must decode to a JSON/YAML mapping.")
            merged.update({str(k): v for k, v in parsed.items()})
    for item in set_items:
        if "=" not in item:
            raise ValueError(f"INVALID_SET_OVERRIDE: expected key=value, got '{item}'.")
        k, raw_v = item.split("=", 1)
        key_clean = k.strip()
        if not key_clean:
            raise ValueError(f"INVALID_SET_OVERRIDE: empty key in '{item}'.")
        val_clean = raw_v.strip()
        low = val_clean.lower()
        if low == "true":
            coerced: Any = True
        elif low == "false":
            coerced = False
        else:
            try:
                coerced = int(val_clean)
            except ValueError:
                try:
                    coerced = json.loads(val_clean)
                except ValueError:
                    coerced = val_clean
        merged[key_clean] = coerced
    return validate_addon_override_values(merged)


def resolve_managed_addon_id(name: str) -> str:
    """Resolve an add-on name or alias to its canonical catalog ID, failing closed if unknown."""
    cleaned = name.strip().lower()
    aliases = {"kuberay": "kuberay-crds", "eso": "external-secrets", "tailscale": "tailscale-operator"}
    target = aliases.get(cleaned, cleaned)
    for addon in MANAGED_ADDON_SUMMARY:
        if str(addon["addonId"]).lower() == target:
            return str(addon["addonId"])
    valid = [str(a["addonId"]) for a in MANAGED_ADDON_SUMMARY]
    raise ValueError(f"UNKNOWN_MANAGED_ADDON: '{name}' is not in the digest-pinned catalog {valid}.")


def _find_managed_addon(name: str) -> dict[str, Any]:
    target = resolve_managed_addon_id(name)
    for addon in MANAGED_ADDON_SUMMARY:
        if str(addon["addonId"]).lower() == target:
            return dict(addon)
    valid = [str(a["addonId"]) for a in MANAGED_ADDON_SUMMARY]
    raise ValueError(f"UNKNOWN_MANAGED_ADDON: '{name}' is not in the digest-pinned catalog {valid}.")


def build_addon_lifecycle_plan(
    *,
    action: str,
    addon_name: str,
    cluster_id: str | None = None,
    target_version: str | None = None,
    values: Mapping[str, Any] | None = None,
    installed_crds: Sequence[str] | None = None,
    cluster_record: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Plan or preview a Plane 2B platform-managed add-on lifecycle action (`FCLI-15` / `FCLI-19a` / `DAC-22`)."""
    valid_actions = {"preview", "enable", "upgrade", "rollback", "disable"}
    if action not in valid_actions:
        raise ValueError(f"Unsupported add-on action {action!r}; valid: {sorted(valid_actions)}")

    sanitized_values = validate_addon_override_values(values)
    addon = _find_managed_addon(addon_name)
    addon_id = str(addon["addonId"])
    protected_ns = str(addon["protectedNamespace"])
    required_crds = [str(c) for c in addon.get("allowedTenantCrds", ())]
    installed_set = {c.strip().lower() for c in (installed_crds or ()) if c.strip()}
    present_crds = [c for c in required_crds if c.lower() in installed_set] if installed_crds is not None else []
    missing_crds = (
        [c for c in required_crds if c.lower() not in installed_set] if installed_crds is not None else required_crds
    )

    resolved_version = target_version or str(addon["version"])
    if action != "preview":
        raise ValueError(
            f"CLUSTER_REQUIRED: mutating add-on action '{action}' requires `--cluster <cluster_id>` "
            "and executes through Grid API (`POST /v1/clusters/{cluster_id}/addons/{addon_id}:" + action + "`)."
        )

    return {
        "action": action,
        "status": "preview_ready",
        "clusterId": cluster_id,
        "clusterStatus": (cluster_record or {}).get("status") if cluster_record else None,
        "addon": {
            "addonId": addon_id,
            "kind": addon["kind"],
            "protectedNamespace": protected_ns,
            "chartRef": addon["chartRef"],
            "chartSha256": addon["chartSha256"],
            "imageDigest": addon["imageDigest"],
            "pinnedVersion": addon["version"],
            "requestedVersion": resolved_version,
            "verifiedEnvironments": list(addon.get("verifiedEnvironments", [])),
            "digestPinned": True,
            "allowedTenantCrds": required_crds,
        },
        "sanitizedValues": sanitized_values,
        "liveCrdDiscovery": {
            "inspected": installed_crds is not None,
            "presentCrds": present_crds,
            "missingCrds": missing_crds,
            "alreadyInstalled": installed_crds is not None and len(missing_crds) == 0,
        },
    }


def _delegation_ledger_path(cluster_id: str, *, base_dir: Path | None = None) -> Path:
    root = (base_dir or (Path.home() / ".forward")).expanduser()
    safe_cid = re.sub(r"[^A-Za-z0-9_.-]+", "_", cluster_id.strip())
    return root / "clusters" / f"{safe_cid}.access-delegations.json"


def _load_delegation_ledger(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return [dict(item) for item in raw if isinstance(item, dict)]
    except (OSError, ValueError):
        pass
    return []


def build_cluster_namespace_delegation(
    *,
    cluster_id: str,
    subject: str,
    namespace: str,
    role: str = "developer",
    subject_kind: str = "User",
    tier: str = "direct_customer",
    child_org_id: str | None = None,
    apply_live: bool = False,
    write_ledger: bool = True,
    kubeconfig_path: Path | None = None,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    """Create a fail-closed namespace-scoped OIDC RBAC delegation manifest (`FCLI-16` / `FCLI-19b` / `DAC-07`).

    Strictly prohibits protected system namespaces, cluster-admin / org-admin bindings,
    and static kubeconfig zip distribution.
    """
    cleaned_ns = namespace.strip()
    if not cleaned_ns or not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", cleaned_ns):
        raise ValueError(f"INVALID_NAMESPACE: '{namespace}' is not a valid RFC-1123 Kubernetes namespace.")
    if cleaned_ns in PROTECTED_SYSTEM_NAMESPACES or cleaned_ns.startswith(("kube-", "forward-", "vcluster-", "fwdi-")):
        raise ValueError(
            f"PROTECTED_NAMESPACE_FORBIDDEN: cannot delegate access to protected system namespace '{cleaned_ns}'."
        )

    cleaned_role = role.strip().lower()
    if cleaned_role in _FORBIDDEN_DELEGATION_ROLES or cleaned_role not in ALLOWED_NAMESPACE_ROLES:
        raise ValueError(
            f"DISALLOWED_DELEGATION_ROLE: '{role}' is forbidden for namespace delegation; "
            f"allowed namespace-scoped roles: {sorted(ALLOWED_NAMESPACE_ROLES)}."
        )

    cleaned_subject = subject.strip()
    if not cleaned_subject or len(cleaned_subject) > 256:
        raise ValueError("INVALID_SUBJECT: OIDC subject email or group name is required.")
    if subject_kind not in {"User", "Group"}:
        raise ValueError("INVALID_SUBJECT_KIND: must be 'User' or 'Group'.")
    if tier not in _DAC07_AUTHORITY_MATRIX:
        raise ValueError(f"INVALID_TIER: must be one of {sorted(_DAC07_AUTHORITY_MATRIX)}.")
    cleaned_child = child_org_id.strip() if isinstance(child_org_id, str) and child_org_id.strip() else None
    if tier in {"reseller_managed", "end_customer_scoped"} and not cleaned_child:
        raise ValueError(f"CHILD_ORG_ID_REQUIRED: tier '{tier}' requires --child-org-id.")
    if tier == "direct_customer" and cleaned_child is not None:
        raise ValueError("DIRECT_CUSTOMER_CHILD_ORG_FORBIDDEN: direct_customer cannot set --child-org-id.")

    slug = hashlib.sha256(
        f"{cluster_id}:{cleaned_ns}:{subject_kind}:{cleaned_subject}:{cleaned_role}".encode()
    ).hexdigest()[:12]
    role_name = f"fwdi-ns-{cleaned_role}-{slug}"
    binding_name = f"fwdi-bind-{cleaned_role}-{slug}"

    rules_by_role: dict[str, list[dict[str, Any]]] = {
        "viewer": [
            {
                "apiGroups": ["", "apps", "batch"],
                "resources": ["pods", "pods/log", "deployments", "jobs", "services", "events", "configmaps"],
                "verbs": ["get", "list", "watch"],
            },
        ],
        "developer": [
            {
                "apiGroups": ["", "apps", "batch"],
                "resources": [
                    "pods",
                    "pods/log",
                    "pods/exec",
                    "deployments",
                    "statefulsets",
                    "jobs",
                    "cronjobs",
                    "services",
                    "configmaps",
                    "persistentvolumeclaims",
                ],
                "verbs": ["get", "list", "watch", "create", "update", "patch", "delete"],
            },
            {"apiGroups": [""], "resources": ["events"], "verbs": ["get", "list", "watch"]},
        ],
        "operator": [
            {
                "apiGroups": ["", "apps", "batch", "networking.k8s.io"],
                "resources": [
                    "pods",
                    "pods/log",
                    "pods/exec",
                    "deployments",
                    "statefulsets",
                    "jobs",
                    "cronjobs",
                    "services",
                    "ingresses",
                    "configmaps",
                    "persistentvolumeclaims",
                    "secrets",
                ],
                "verbs": ["get", "list", "watch", "create", "update", "patch", "delete"],
            },
            {"apiGroups": [""], "resources": ["events"], "verbs": ["get", "list", "watch"]},
        ],
    }

    role_doc = {
        "apiVersion": "rbac.authorization.k8s.io/v1",
        "kind": "Role",
        "metadata": {
            "name": role_name,
            "namespace": cleaned_ns,
            "labels": {
                "app.kubernetes.io/managed-by": "fwdi-cli",
                "fwdi.ai/cluster-id": cluster_id,
                "fwdi.ai/delegation-tier": tier,
            },
        },
        "rules": rules_by_role[cleaned_role],
    }
    binding_doc = {
        "apiVersion": "rbac.authorization.k8s.io/v1",
        "kind": "RoleBinding",
        "metadata": {
            "name": binding_name,
            "namespace": cleaned_ns,
            "labels": {
                "app.kubernetes.io/managed-by": "fwdi-cli",
                "fwdi.ai/cluster-id": cluster_id,
                "fwdi.ai/delegation-tier": tier,
            },
        },
        "subjects": [
            {
                "kind": subject_kind,
                "name": cleaned_subject,
                "apiGroup": "rbac.authorization.k8s.io",
            }
        ],
        "roleRef": {
            "apiGroup": "rbac.authorization.k8s.io",
            "kind": "Role",
            "name": role_name,
        },
    }
    manifest_yaml = yaml.safe_dump_all([role_doc, binding_doc], explicit_start=True, sort_keys=False)

    applied = False
    kubectl_output = ""
    if apply_live:
        if kubeconfig_path is None or not kubeconfig_path.is_file():
            raise FileNotFoundError(
                f"Kubeconfig not found for live delegation apply; run `forward clusters connect {cluster_id}` first."
            )
        proc = subprocess.run(
            ["kubectl", "--kubeconfig", str(kubeconfig_path), "apply", "-f", "-"],
            input=manifest_yaml,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"KUBECTL_APPLY_FAILED: {sanitize_support_text((proc.stderr or proc.stdout).strip())}")
        applied = True
        kubectl_output = proc.stdout.strip()

    record: dict[str, Any] = {
        "delegationId": f"del_{slug}",
        "clusterId": cluster_id,
        "namespace": cleaned_ns,
        "subject": cleaned_subject,
        "subjectKind": subject_kind,
        "role": cleaned_role,
        "roleName": role_name,
        "bindingName": binding_name,
        "tier": tier,
        "childOrgId": cleaned_child,
        "authMode": "oidc_sso_only",
        "staticKubeconfigExportAllowed": False,
        "appliedLive": applied,
        "createdAt": datetime.now(UTC).isoformat(),
    }
    if write_ledger:
        ledger_path = _delegation_ledger_path(cluster_id, base_dir=base_dir)
        entries = [e for e in _load_delegation_ledger(ledger_path) if e.get("delegationId") != record["delegationId"]]
        entries.append(record)
        _atomic_write_private(ledger_path, json.dumps(entries, indent=2) + "\n")

    return {
        "status": "applied" if applied else "planned_dry_run",
        "delegation": record,
        "authorityMatrix": _DAC07_AUTHORITY_MATRIX[tier],
        "manifestYaml": manifest_yaml,
        "kubectlOutput": kubectl_output or None,
    }


def list_cluster_namespace_delegations(
    cluster_id: str,
    *,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    ledger_path = _delegation_ledger_path(cluster_id, base_dir=base_dir)
    entries = _load_delegation_ledger(ledger_path)
    return {
        "clusterId": cluster_id,
        "delegations": entries,
        "count": len(entries),
        "staticKubeconfigExportAllowed": False,
    }


def revoke_cluster_namespace_delegation(
    cluster_id: str,
    delegation_id: str,
    *,
    apply_live: bool = False,
    kubeconfig_path: Path | None = None,
    base_dir: Path | None = None,
) -> dict[str, Any]:
    ledger_path = _delegation_ledger_path(cluster_id, base_dir=base_dir)
    entries = _load_delegation_ledger(ledger_path)
    target = next((e for e in entries if e.get("delegationId") == delegation_id), None)
    if target is None:
        raise KeyError(f"DELEGATION_NOT_FOUND: delegation '{delegation_id}' not found for cluster '{cluster_id}'.")

    revoked_live = False
    if apply_live:
        if kubeconfig_path is None or not kubeconfig_path.is_file():
            raise FileNotFoundError(
                f"Kubeconfig not found for live delegation revoke; run `forward clusters connect {cluster_id}` first."
            )
        ns = str(target["namespace"])
        for kind, name in (("rolebinding", str(target["bindingName"])), ("role", str(target["roleName"]))):
            proc = subprocess.run(
                [
                    "kubectl",
                    "--kubeconfig",
                    str(kubeconfig_path),
                    "-n",
                    ns,
                    "delete",
                    kind,
                    name,
                    "--ignore-not-found=true",
                ],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            if proc.returncode != 0:
                raise RuntimeError(
                    f"KUBECTL_DELETE_FAILED: {sanitize_support_text((proc.stderr or proc.stdout).strip())}"
                )
        revoked_live = True

    remaining = [e for e in entries if e.get("delegationId") != delegation_id]
    _atomic_write_private(ledger_path, json.dumps(remaining, indent=2) + "\n")
    return {
        "status": "revoked",
        "clusterId": cluster_id,
        "delegationId": delegation_id,
        "namespace": target["namespace"],
        "subject": target["subject"],
        "revokedLive": revoked_live,
    }


def compute_yield_policy_diff(
    current: Mapping[str, Any],
    *,
    enable: bool,
    lending_limit: int,
    floor_rate: float,
    cluster_record: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Inspect/diff Elastic Yield policy changes and flag ineligible sovereign or root-access capacity (`FCLI-16`)."""
    reasons: list[str] = []
    if current.get("sovereignLocked") or current.get("immutableGovernanceLocked"):
        reasons.append("Cluster is sovereign or governance-locked; idle lending is permanently prohibited.")
    if cluster_record:
        node_access = str(cluster_record.get("nodeAccessLevel") or cluster_record.get("node_access_level") or "")
        if node_access == "node_admin_root":
            reasons.append(
                "Cluster grants root worker access (`node_admin_root`); ineligible for Elastic Yield lending."
            )
        if cluster_record.get("sovereign") or cluster_record.get("dedicatedSingleTenantOnly"):
            reasons.append("Cluster contract prohibits multi-tenant idle lending.")

    ineligible = bool(reasons)
    proposed = {
        "elasticYieldEnabled": bool(enable) and not ineligible,
        "lendingLimit": 0 if (not enable or ineligible) else int(lending_limit),
        "floorRateUsdPerGpuHour": float(floor_rate) if (enable and not ineligible) else 0.0,
    }
    diff = compute_policy_diff(
        {
            "elasticYieldEnabled": bool(current.get("elasticYieldEnabled", False)),
            "lendingLimit": int(current.get("lendingLimit", 0) or 0),
            "floorRateUsdPerGpuHour": float(current.get("floorRateUsdPerGpuHour", 0.0) or 0.0),
        },
        proposed,
        policy_name="elastic-yield",
    )
    return {
        **diff,
        "lendingEligible": not ineligible,
        "ineligibilityReasons": reasons,
        "currentPolicy": dict(current),
        "proposedPolicy": proposed,
    }
