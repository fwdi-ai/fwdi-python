"""30-workflow customer automation qualification scorecard & release gate (`FCLI-17` / `ENG-9122`).

Evaluates real workflow execution transcripts against the frozen ``CUSTOMER_WORKFLOW_INVENTORY``:
  - 100% of eligible critical workflows must pass
  - >= 90% of all eligible workflows must pass
  - >= 80% of eligible workflows in every enabled scope must pass
  - Partial, mock_only, help_only, and untested outcomes NEVER count as passing
  - Missing customer CLI operations count as failures, never exclusions
  - Only explicit ``entitlement_not_granted`` exclusions backed by org entitlement evidence are accepted
  - Zero-eligible cohorts are refused as unqualified
  - Negative access-control proofs (cross-org denial, unauthorized role, duplicate-spend safety) are required
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fwdi.operations import CUSTOMER_WORKFLOW_INVENTORY, WorkflowSpec

CRITICAL_THRESHOLD_PCT = 100.0
OVERALL_THRESHOLD_PCT = 90.0
PER_SCOPE_THRESHOLD_PCT = 80.0

VALID_EXCLUSION_REASONS: frozenset[str] = frozenset({"entitlement_not_granted"})
NON_PASSING_EVIDENCE_MODES: frozenset[str] = frozenset({"mock_only", "help_only", "partial", "untested"})
REQUIRED_NEGATIVE_CONTROLS: tuple[str, ...] = (
    "cross_org_isolation",
    "unauthorized_role_denied",
    "idempotent_retry_no_duplicate_spend",
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return "sha256:" + h.hexdigest()


def evaluate_release_qualification(
    results: Sequence[Mapping[str, Any]],
    *,
    cli_version: str,
    sdk_version: str | None = None,
    server_version: str | None = None,
    docs_version: str | None = None,
    environment: str = "test",
    wheel_path: Path | None = None,
    negative_controls: Mapping[str, Any] | None = None,
    inventory: Sequence[WorkflowSpec] = CUSTOMER_WORKFLOW_INVENTORY,
) -> dict[str, Any]:
    """Compute a fail-closed FCLI-17 release qualification scorecard from real workflow outcomes."""
    by_id: dict[str, Mapping[str, Any]] = {}
    duplicate_ids: list[str] = []
    for row in results:
        wf_id = str(row.get("workflowId") or "").strip()
        if not wf_id:
            continue
        if wf_id in by_id:
            duplicate_ids.append(wf_id)
        by_id[wf_id] = row

    eligible_total = 0
    eligible_passed = 0
    critical_total = 0
    critical_passed = 0

    exclusions: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    scope_totals: dict[str, dict[str, int]] = {}
    workflow_rows: list[dict[str, Any]] = []

    for wf in inventory:
        rec = by_id.get(wf.workflow_id)
        if rec is None:
            # Missing result for an inventory workflow is a failure, never an exclusion.
            eligible_total += 1
            if wf.critical:
                critical_total += 1
            sc = scope_totals.setdefault(wf.scope, {"eligible": 0, "passed": 0})
            sc["eligible"] += 1
            failure_item = {
                "workflowId": wf.workflow_id,
                "scope": wf.scope,
                "critical": wf.critical,
                "reason": "missing_workflow_result",
            }
            failures.append(failure_item)
            workflow_rows.append({**wf.to_dict(), "outcome": "fail", "reason": "missing_workflow_result"})
            continue

        raw_result = str(rec.get("result") or "").strip().lower()
        evidence_mode = str(rec.get("evidenceMode") or "live").strip().lower()
        exclusion_reason = str(rec.get("exclusionReason") or "").strip().lower()

        if raw_result == "excluded":
            if exclusion_reason in VALID_EXCLUSION_REASONS and rec.get("entitlementProof"):
                exclusions.append(
                    {
                        "workflowId": wf.workflow_id,
                        "scope": wf.scope,
                        "reason": exclusion_reason,
                        "entitlementProof": rec.get("entitlementProof"),
                    }
                )
                workflow_rows.append({**wf.to_dict(), "outcome": "excluded", "reason": exclusion_reason})
                continue
            # Unjustified exclusion is counted as a failure (FCLI-17).
            eligible_total += 1
            if wf.critical:
                critical_total += 1
            sc = scope_totals.setdefault(wf.scope, {"eligible": 0, "passed": 0})
            sc["eligible"] += 1
            failures.append(
                {
                    "workflowId": wf.workflow_id,
                    "scope": wf.scope,
                    "critical": wf.critical,
                    "reason": f"unjustified_exclusion:{exclusion_reason or 'missing_reason_or_entitlement_proof'}",
                }
            )
            workflow_rows.append({**wf.to_dict(), "outcome": "fail", "reason": "unjustified_exclusion"})
            continue

        eligible_total += 1
        if wf.critical:
            critical_total += 1
        sc = scope_totals.setdefault(wf.scope, {"eligible": 0, "passed": 0})
        sc["eligible"] += 1

        if evidence_mode in NON_PASSING_EVIDENCE_MODES:
            failures.append(
                {
                    "workflowId": wf.workflow_id,
                    "scope": wf.scope,
                    "critical": wf.critical,
                    "reason": f"non_qualifying_evidence_mode:{evidence_mode}",
                }
            )
            workflow_rows.append({**wf.to_dict(), "outcome": "fail", "reason": f"invalid_mode:{evidence_mode}"})
            continue

        if raw_result == "pass":
            if not rec.get("runId") or not rec.get("receipt"):
                failures.append(
                    {
                        "workflowId": wf.workflow_id,
                        "scope": wf.scope,
                        "critical": wf.critical,
                        "reason": "missing_run_id_or_receipt_evidence",
                    }
                )
                workflow_rows.append({**wf.to_dict(), "outcome": "fail", "reason": "missing_evidence_binding"})
                continue
            eligible_passed += 1
            if wf.critical:
                critical_passed += 1
            sc["passed"] += 1
            workflow_rows.append(
                {
                    **wf.to_dict(),
                    "outcome": "pass",
                    "runId": rec.get("runId"),
                    "role": rec.get("role"),
                    "organizationId": rec.get("organizationId"),
                }
            )
        else:
            failures.append(
                {
                    "workflowId": wf.workflow_id,
                    "scope": wf.scope,
                    "critical": wf.critical,
                    "reason": str(rec.get("failureReason") or raw_result or "failed"),
                }
            )
            workflow_rows.append(
                {**wf.to_dict(), "outcome": "fail", "reason": str(rec.get("failureReason") or raw_result or "failed")}
            )

    hold_reasons: list[str] = []
    if duplicate_ids:
        hold_reasons.append(f"Duplicate workflow IDs reported: {sorted(set(duplicate_ids))}")
    if eligible_total == 0:
        hold_reasons.append("Zero eligible workflows in cohort; a zero-eligible cohort is not qualified.")
    if critical_total == 0:
        hold_reasons.append("Zero eligible critical workflows in cohort.")

    overall_pct = round((eligible_passed / eligible_total) * 100.0, 2) if eligible_total else 0.0
    critical_pct = round((critical_passed / critical_total) * 100.0, 2) if critical_total else 0.0

    if critical_total > 0 and critical_pct < CRITICAL_THRESHOLD_PCT:
        hold_reasons.append(
            f"Critical workflow pass rate {critical_passed}/{critical_total} ({critical_pct}%) is below 100%."
        )
    if eligible_total > 0 and overall_pct < OVERALL_THRESHOLD_PCT:
        hold_reasons.append(
            f"Overall eligible workflow pass rate {eligible_passed}/{eligible_total} ({overall_pct}%) is below 90%."
        )

    by_scope: dict[str, dict[str, Any]] = {}
    for scope_name, counts in sorted(scope_totals.items()):
        el = counts["eligible"]
        pa = counts["passed"]
        pct = round((pa / el) * 100.0, 2) if el else 0.0
        meets = el > 0 and pct >= PER_SCOPE_THRESHOLD_PCT
        if not meets:
            hold_reasons.append(f"Scope '{scope_name}' pass rate {pa}/{el} ({pct}%) is below 80%.")
        by_scope[scope_name] = {
            "passed": pa,
            "eligible": el,
            "coveragePercent": pct,
            "meetsGate": meets,
        }

    neg_map = dict(negative_controls or {})
    missing_neg = [k for k in REQUIRED_NEGATIVE_CONTROLS if neg_map.get(k) is not True]
    if missing_neg:
        hold_reasons.append(f"Missing required negative access-control proofs: {missing_neg}")

    wheel_digest = sha256_file(wheel_path) if (wheel_path and wheel_path.is_file()) else None
    qualified = len(hold_reasons) == 0

    return {
        "schemaVersion": 1,
        "generatedAt": datetime.now(UTC).isoformat(),
        "qualified": qualified,
        "releaseDecision": "pass" if qualified else "hold",
        "holdReasons": hold_reasons,
        "provenance": {
            "cliVersion": cli_version,
            "sdkVersion": sdk_version or cli_version,
            "serverVersion": server_version,
            "docsVersion": docs_version,
            "environment": environment,
            "wheelPath": str(wheel_path) if wheel_path else None,
            "wheelSha256": wheel_digest,
        },
        "summary": {
            "inventoryTotal": len(inventory),
            "eligibleNumerator": eligible_passed,
            "eligibleDenominator": eligible_total,
            "overallPercent": overall_pct,
            "criticalNumerator": critical_passed,
            "criticalDenominator": critical_total,
            "criticalPercent": critical_pct,
            "excludedCount": len(exclusions),
            "failedCount": len(failures),
        },
        "thresholds": {
            "criticalPercent": CRITICAL_THRESHOLD_PCT,
            "overallPercent": OVERALL_THRESHOLD_PCT,
            "perScopePercent": PER_SCOPE_THRESHOLD_PCT,
        },
        "byScope": by_scope,
        "negativeControls": {
            "required": list(REQUIRED_NEGATIVE_CONTROLS),
            "provided": neg_map,
            "missing": missing_neg,
        },
        "exclusions": exclusions,
        "failures": failures,
        "workflows": workflow_rows,
    }


def render_scorecard_markdown(scorecard: Mapping[str, Any]) -> str:
    """Render a deterministic Markdown qualification report for release evidence."""
    summary = scorecard["summary"]
    prov = scorecard["provenance"]
    decision = str(scorecard["releaseDecision"]).upper()
    lines = [
        f"# Forward CLI Release Qualification Scorecard — `{decision}`",
        "",
        f"- **CLI / SDK Version:** `{prov['cliVersion']}` / `{prov['sdkVersion']}`",
        f"- **Environment:** `{prov['environment']}`",
        f"- **Wheel SHA-256:** `{prov.get('wheelSha256') or 'n/a'}`",
        (
            f"- **Critical Workflows:** `{summary['criticalNumerator']}/{summary['criticalDenominator']}` "
            f"(`{summary['criticalPercent']}%`, gate `100%`)"
        ),
        (
            f"- **Overall Eligible Workflows:** `{summary['eligibleNumerator']}/{summary['eligibleDenominator']}` "
            f"(`{summary['overallPercent']}%`, gate `>=90%`)"
        ),
        f"- **Exclusions:** `{summary['excludedCount']}` · **Failures:** `{summary['failedCount']}`",
        "",
        "## Per-Scope Breakdown (gate `>=80%`)",
        "",
        "| Scope | Passed / Eligible | Coverage | Gate |",
        "| --- | --- | --- | --- |",
    ]
    for scope, row in scorecard["byScope"].items():
        gate_txt = "PASS" if row["meetsGate"] else "HOLD"
        lines.append(f"| `{scope}` | {row['passed']}/{row['eligible']} | {row['coveragePercent']}% | {gate_txt} |")

    if scorecard.get("holdReasons"):
        lines.extend(["", "## Release Hold Reasons", ""])
        for reason in scorecard["holdReasons"]:
            lines.append(f"- {reason}")

    return "\n".join(lines) + "\n"
