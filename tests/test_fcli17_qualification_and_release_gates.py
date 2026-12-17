"""Comprehensive tests for FCLI-17 (ENG-9122): 30-workflow release qualification gate & executable docs parity."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from fwdi import (
    CUSTOMER_WORKFLOW_INVENTORY,
    CLIExitCode,
    cli_main,
    evaluate_release_qualification,
    render_scorecard_markdown,
    run_cli,
    verify_docs_parity,
)
from fwdi.cli import build_parser

REPO_ROOT = Path(__file__).resolve().parents[1]


def _all_passing_results() -> list[dict[str, Any]]:
    return [
        {
            "workflowId": wf.workflow_id,
            "result": "pass",
            "evidenceMode": "live",
            "runId": f"run_{wf.workflow_id.lower()}",
            "receipt": {"acu": "0.10", "cleanedUp": True},
            "role": "org_admin",
            "organizationId": "org_test_a",
        }
        for wf in CUSTOMER_WORKFLOW_INVENTORY
    ]


_ALL_NEG_CONTROLS = {
    "cross_org_isolation": True,
    "unauthorized_role_denied": True,
    "idempotent_retry_no_duplicate_spend": True,
}


def test_fcli17_full_30_workflow_qualification_passes_and_renders_markdown(tmp_path: Path) -> None:
    fake_whl = tmp_path / "fwdi-0.5.0-py3-none-any.whl"
    fake_whl.write_bytes(b"wheel-artifact-bytes")
    results_json = tmp_path / "results.json"
    results_json.write_text(
        json.dumps({"results": _all_passing_results(), "negativeControls": _ALL_NEG_CONTROLS}),
        encoding="utf-8",
    )
    md_out = tmp_path / "scorecard.md"

    sc = run_cli(
        [
            "qualify",
            "scorecard",
            "--results",
            str(results_json),
            "--wheel",
            str(fake_whl),
            "--environment",
            "test",
            "--markdown-out",
            str(md_out),
        ]
    )
    assert sc["qualified"] is True
    assert sc["releaseDecision"] == "pass"
    assert sc["summary"]["eligibleNumerator"] == 30
    assert sc["summary"]["eligibleDenominator"] == 30
    assert sc["summary"]["criticalPercent"] == 100.0
    assert sc["provenance"]["wheelSha256"].startswith("sha256:")
    assert md_out.is_file()
    md = md_out.read_text(encoding="utf-8")
    assert "PASS" in md
    assert "30/30" in md


def test_fcli17_rejects_mock_only_help_only_unjustified_exclusions_and_missing_negative_controls(
    tmp_path: Path,
) -> None:
    # 1. Mock-only result on a critical workflow MUST hold release!
    rows_mock = _all_passing_results()
    rows_mock[0]["evidenceMode"] = "mock_only"
    sc_mock = evaluate_release_qualification(
        rows_mock,
        cli_version="0.5.0",
        negative_controls=_ALL_NEG_CONTROLS,
    )
    assert sc_mock["qualified"] is False
    assert sc_mock["releaseDecision"] == "hold"
    assert any("non_qualifying_evidence_mode:mock_only" in f["reason"] for f in sc_mock["failures"])

    # 2. Unjustified exclusion (missing entitlementProof or invalid reason) counts as failure!
    rows_excl = _all_passing_results()
    rows_excl[0] = {
        "workflowId": rows_excl[0]["workflowId"],
        "result": "excluded",
        "exclusionReason": "not_implemented",
    }
    sc_excl = evaluate_release_qualification(
        rows_excl,
        cli_version="0.5.0",
        negative_controls=_ALL_NEG_CONTROLS,
    )
    assert sc_excl["qualified"] is False
    assert any("unjustified_exclusion" in f["reason"] for f in sc_excl["failures"])

    # 3. Valid entitlement_not_granted exclusion on a non-critical workflow is accepted cleanly.
    rows_valid_excl = _all_passing_results()
    non_crit_idx = next(i for i, wf in enumerate(CUSTOMER_WORKFLOW_INVENTORY) if not wf.critical)
    rows_valid_excl[non_crit_idx] = {
        "workflowId": CUSTOMER_WORKFLOW_INVENTORY[non_crit_idx].workflow_id,
        "result": "excluded",
        "exclusionReason": "entitlement_not_granted",
        "entitlementProof": {"organizationId": "org_test_b", "grantedKeys": ["ent_fwdi_serverless_inference"]},
    }
    sc_ok = evaluate_release_qualification(
        rows_valid_excl,
        cli_version="0.5.0",
        negative_controls=_ALL_NEG_CONTROLS,
    )
    assert sc_ok["qualified"] is True
    assert sc_ok["summary"]["excludedCount"] == 1
    assert sc_ok["summary"]["eligibleDenominator"] == 29

    # 4. Missing negative access-control proof holds release.
    sc_neg = evaluate_release_qualification(
        _all_passing_results(),
        cli_version="0.5.0",
        negative_controls={"cross_org_isolation": True},
    )
    assert sc_neg["qualified"] is False
    assert "unauthorized_role_denied" in sc_neg["negativeControls"]["missing"]

    # 5. Zero-eligible cohort MUST NOT qualify.
    all_excluded = [
        {
            "workflowId": wf.workflow_id,
            "result": "excluded",
            "exclusionReason": "entitlement_not_granted",
            "entitlementProof": {"organizationId": "org_empty", "grantedKeys": []},
        }
        for wf in CUSTOMER_WORKFLOW_INVENTORY
    ]
    sc_zero = evaluate_release_qualification(
        all_excluded,
        cli_version="0.5.0",
        negative_controls=_ALL_NEG_CONTROLS,
    )
    assert sc_zero["qualified"] is False
    assert "Zero eligible workflows" in " ".join(sc_zero["holdReasons"])

    # 6. CLI exits non-zero when scorecard holds release!
    hold_file = tmp_path / "hold.json"
    hold_file.write_text(json.dumps({"results": rows_mock, "negativeControls": _ALL_NEG_CONTROLS}), encoding="utf-8")
    assert cli_main(["qualify", "scorecard", "--results", str(hold_file)]) == int(CLIExitCode.ERROR)
    assert "HOLD" in render_scorecard_markdown(sc_mock)


def test_fcli17_executable_docs_and_recipes_100pct_parity_both_aliases(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths = [
        REPO_ROOT / "README.md",
        REPO_ROOT / "tests" / "fixtures" / "fwdi_site_forward_cli.md",
        *sorted((REPO_ROOT / "recipes").glob("*.sh")),
    ]
    report = verify_docs_parity(paths, parser_factory=build_parser)
    assert report["ok"] is True, report["failures"]
    assert report["failedCount"] == 0
    assert report["commandsChecked"] >= 20
    assert "fwdi" in report["aliasesObserved"]
    assert "forward" in report["aliasesObserved"]

    # A clean install must check the same corpus outside a source tree.
    monkeypatch.chdir(tmp_path)
    (tmp_path / "README.md").write_text("```bash\nforward invalid-command\n```\n", encoding="utf-8")
    cli_rep = run_cli(["qualify", "docs-parity"])
    assert cli_rep["ok"] is True
    assert cli_rep["commandsChecked"] == report["commandsChecked"]
    assert len(cli_rep["filesChecked"]) == len(paths)


def test_fcli17_docs_parity_fails_closed_on_invalid_flag(tmp_path: Path) -> None:
    bad_doc = tmp_path / "bad.md"
    bad_doc.write_text("```bash\nforward inference test --nonexistent-flag oops\n```\n", encoding="utf-8")
    assert cli_main(["qualify", "docs-parity", "--docs", str(bad_doc)]) == int(CLIExitCode.ERROR)


def test_fcli17_legacy_v1_flat_config_backwards_compatibility(tmp_path: Path) -> None:
    cfg = tmp_path / "config.json"
    cfg.write_text(
        json.dumps(
            {
                "api_key": "fwk_legacy_v1_secret_9876",
                "base_url": "https://api.fwdi.ai",
                "grid_base_url": "https://bff.fwdi.ai",
                "org_id": "org_legacy",
            }
        ),
        encoding="utf-8",
    )
    status = run_cli(["auth", "status"], config_path=cfg)
    assert status["authenticated"] is True
    assert status["orgId"] == "org_legacy"
    assert "fwk_legacy_v1_secret_9876" not in json.dumps(status)
