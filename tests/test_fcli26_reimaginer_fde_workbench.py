"""Tests for FCLI-26 / ENG-9765 FDE Hybrid Reimaginer Workbench CLI & SDK routes (v0.8.1)."""

from __future__ import annotations

import asyncio
import json
from decimal import Decimal
from pathlib import Path

import httpx
import pytest

from fwdi import AsyncForwardClient, ForwardClient, LocalForwardServer, run_cli


def _make_client(srv: LocalForwardServer, *, token: str, org_id: str) -> ForwardClient:
    return ForwardClient(
        base_url=srv.base_url,
        api_key=token,
        grid_base_url=srv.base_url,
        grid_token=token,
        org_id=org_id,
    )


def _make_async_client(srv: LocalForwardServer, *, token: str, org_id: str) -> AsyncForwardClient:
    return AsyncForwardClient(
        base_url=srv.base_url,
        api_key=token,
        grid_base_url=srv.base_url,
        grid_token=token,
        org_id=org_id,
    )


def test_fcli26_reimaginer_workbench_cli_end_to_end(tmp_path: Path) -> None:
    """Exercise all 4 FDE Hybrid Reimaginer Workbench CLI commands end-to-end against LocalForwardServer."""
    with LocalForwardServer() as srv:
        with _make_client(srv, token=srv.org_a_owner_key, org_id=srv.org_a_id) as owner:
            eng = run_cli(
                [
                    "reimaginer",
                    "engagements",
                    "create",
                    "--process-name",
                    "Invoice Reconciliation",
                    "--department",
                    "Finance",
                ],
                client_override=owner,
            )
            eid = eng["engagementId"]

            # 1. Initial workbench state (N/A cost display on 0 outcomes)
            wb0 = run_cli(["reimaginer", "workbench", eid], client_override=owner)
            assert wb0["engagementId"] == eid
            assert wb0["shadowMetrics"]["costPerAcceptedOutcomeDisplay"] == "N/A"
            assert wb0["shadowMetrics"]["readyForProdCutover"] is False

            # 2. Record named Business Owner + distinct Security Approver Dual-SoD sign-off
            wb_sod = run_cli(
                [
                    "reimaginer",
                    "dual-sod-sign-off",
                    eid,
                    "--stage",
                    "deploy",
                    "--business-owner",
                    "vp-finance@example.com",
                    "--security-approver",
                    "ciso@example.com",
                    "--callback-channel",
                    "slack",
                    "--callback-ref",
                    "slack:C0123:1700000000.000100",
                    "--notes",
                    "Approved for controlled rollout",
                ],
                client_override=owner,
            )
            assert len(wb_sod["dualSodSignOffs"]) == 1
            assert wb_sod["dualSodSignOffs"][0]["stageId"] == "deploy"
            assert wb_sod["dualSodSignOffs"][0]["callbackChannel"] == "slack"

            # 3. Shadow-mode calibration with disagreement clusters file
            clusters_file = tmp_path / "clusters.json"
            clusters_file.write_text(
                json.dumps(
                    [
                        {
                            "cluster_id": "dc_tax_code_01",
                            "title": "VAT cross-border reverse charge mismatch",
                            "occurrences": 7,
                            "sample_diff": "expected=RC-EU actual=STD-20",
                            "proposed_skill_patch": "Always apply RC-EU when buyer VAT prefix differs from seller.",
                        }
                    ]
                ),
                encoding="utf-8",
            )
            wb_cal = run_cli(
                [
                    "reimaginer",
                    "shadow-calibration",
                    eid,
                    "--shadow-days",
                    "10",
                    "--replayed-cases",
                    "120",
                    "--agreement-rate",
                    "0.95",
                    "--min-agreement-rate",
                    "0.92",
                    "--p95-latency-regression-pct",
                    "4.5",
                    "--ungrounded-schema-refs",
                    "0",
                    "--accepted-outcomes",
                    "100",
                    "--total-cost-usd",
                    "25.00",
                    "--clusters-file",
                    str(clusters_file),
                ],
                client_override=owner,
            )
            assert wb_cal["shadowMetrics"]["readyForProdCutover"] is True
            assert wb_cal["shadowMetrics"]["costPerAcceptedOutcomeDisplay"] == "$0.2500"
            assert len(wb_cal["disagreementClusters"]) == 1
            assert wb_cal["disagreementClusters"][0]["approved"] is False

            # 4. Approve 1-click Teach-by-Correcting SKILL.md patch
            wb_pat = run_cli(
                ["reimaginer", "skill-patches", "approve", eid, "dc_tax_code_01", "--confirm"],
                client_override=owner,
            )
            assert wb_pat["disagreementClusters"][0]["approved"] is True
            assert len(wb_pat["approvedSkillPatches"]) == 1
            assert wb_pat["approvedSkillPatches"][0]["clusterId"] == "dc_tax_code_01"
            assert len(wb_pat["approvedSkillPatches"][0]["patchDigestSha256"]) == 64

            # 5. Also verify --spec-file support (0 accepted outcomes -> N/A, not ready)
            spec_file = tmp_path / "calibration.json"
            spec_file.write_text(
                json.dumps(
                    {
                        "shadow_days_observed": 2,
                        "replayed_cases": 10,
                        "human_agreement_rate": "0.85",
                        "accepted_outcomes": 0,
                        "total_cost_usd": "5.00",
                    }
                ),
                encoding="utf-8",
            )
            wb_zero = run_cli(
                ["reimaginer", "shadow-calibration", eid, "--spec-file", str(spec_file)],
                client_override=owner,
            )
            assert wb_zero["shadowMetrics"]["costPerAcceptedOutcomeDisplay"] == "N/A"
            assert wb_zero["shadowMetrics"]["readyForProdCutover"] is False


def test_fcli26_async_sdk_and_two_org_isolation() -> None:
    """Verify AsyncForwardClient parity and strict 2-org tenant isolation on LocalForwardServer."""
    with LocalForwardServer() as srv:

        async def _exercise() -> None:
            async with (
                _make_async_client(srv, token=srv.org_a_owner_key, org_id=srv.org_a_id) as org_a,
                _make_async_client(srv, token=srv.org_b_owner_key, org_id=srv.org_b_id) as org_b,
            ):
                eid = "reim_async_01"
                w0 = await org_a.get_reimaginer_workbench(eid)
                assert w0["dualSodSignOffs"] == []

                w1 = await org_a.record_reimaginer_dual_sod_sign_off(
                    eid,
                    stage_id="align",
                    business_owner_principal="owner@org-a.example",
                    security_approver_principal="sec@org-a.example",
                    callback_channel="linear",
                    idempotency_key="idem-sod-async-1",
                )
                assert len(w1["dualSodSignOffs"]) == 1

                w2 = await org_a.update_reimaginer_shadow_calibration(
                    eid,
                    shadow_days_observed=8,
                    replayed_cases=80,
                    human_agreement_rate=Decimal("0.97"),
                    accepted_outcomes=80,
                    total_cost_usd=Decimal("16.00"),
                    disagreement_clusters=[
                        {
                            "cluster_id": "dc_async_01",
                            "title": "Invoice currency normalization",
                            "occurrences": 3,
                            "sample_diff": "USD vs US$",
                            "proposed_skill_patch": "Normalize currency codes to ISO-4217 before posting.",
                        }
                    ],
                    idempotency_key="idem-cal-async-1",
                )
                assert w2["shadowMetrics"]["readyForProdCutover"] is True

                w3 = await org_a.approve_reimaginer_skill_patch(eid, "dc_async_01", idempotency_key="idem-pat-async-1")
                assert len(w3["approvedSkillPatches"]) == 1

                # Tenant isolation: Org B sees empty fresh state & 404 on Org A's cluster patch
                wb_b = await org_b.get_reimaginer_workbench(eid)
                assert wb_b["dualSodSignOffs"] == []
                assert wb_b["approvedSkillPatches"] == []
                with pytest.raises(httpx.HTTPStatusError) as exc_info:
                    await org_b.approve_reimaginer_skill_patch(eid, "dc_async_01")
                assert exc_info.value.response.status_code == 404

        asyncio.run(_exercise())


def test_fcli26_fail_closed_validation_wire_contract_and_idempotency(tmp_path: Path) -> None:
    """Verify exact percent-encoded /v1/fde URLs, snake_case bodies, Idempotency-Key & fail-closed validation."""
    captured: list[tuple[str, bytes, dict[str, object] | None, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        captured.append((request.method, request.url.raw_path, body, request.headers.get("Idempotency-Key")))
        return httpx.Response(200, json={"ok": True})

    bad_spec = tmp_path / "bad_calibration.json"
    bad_spec.write_text(
        json.dumps(
            {
                "shadow_days_observed": 7,
                "replayed_cases": 50,
                "human_agreement_rate": "0.95",
                "min_human_agreement_rates": "0.99",
                "accepted_outcomes": 50,
                "total_cost_usd": "10.00",
            }
        ),
        encoding="utf-8",
    )

    with ForwardClient(
        base_url="https://api.fwdi.ai",
        grid_base_url="https://bff.fwdi.ai",
        api_key="unit-test-reim-cred",
        transport=httpx.MockTransport(handler),
    ) as client:
        # Fail-closed validation (zero HTTP traffic)
        with pytest.raises(ValueError, match="SHADOW_CALIBRATION_UNEXPECTED_FIELDS"):
            run_cli(
                ["reimaginer", "shadow-calibration", "reim_01", "--spec-file", str(bad_spec)],
                client_override=client,
            )
        null_clusters_spec = tmp_path / "null_clusters.json"
        null_clusters_spec.write_text(
            json.dumps(
                {
                    "shadow_days_observed": 7,
                    "replayed_cases": 50,
                    "human_agreement_rate": "0.95",
                    "accepted_outcomes": 50,
                    "total_cost_usd": "10.00",
                    "disagreement_clusters": None,
                }
            ),
            encoding="utf-8",
        )
        with pytest.raises(ValueError, match="INVALID_DISAGREEMENT_CLUSTERS"):
            run_cli(
                ["reimaginer", "shadow-calibration", "reim_01", "--spec-file", str(null_clusters_spec)],
                client_override=client,
            )
        with pytest.raises(ValueError, match="DUAL_SOD_DISTINCT_PRINCIPALS_REQUIRED"):
            client.record_reimaginer_dual_sod_sign_off(
                "reim_01",
                stage_id="deploy",
                business_owner_principal="Alice@example.com",
                security_approver_principal="alice@example.com",
            )
        with pytest.raises(ValueError, match="INVALID_STAGE_ID"):
            client.record_reimaginer_dual_sod_sign_off(
                "reim_01",
                stage_id="invalid_stage",
                business_owner_principal="owner@example.com",
                security_approver_principal="sec@example.com",
            )
        with pytest.raises(ValueError, match="INVALID_HUMAN_AGREEMENT_RATE"):
            client.update_reimaginer_shadow_calibration(
                "reim_01",
                shadow_days_observed=7,
                replayed_cases=50,
                human_agreement_rate="1.25",
                accepted_outcomes=10,
                total_cost_usd="5.00",
            )
        with pytest.raises(ValueError, match="INVALID_SHADOW_DAYS_OBSERVED"):
            client.update_reimaginer_shadow_calibration(
                "reim_01",
                shadow_days_observed=True,  # type: ignore[arg-type]
                replayed_cases=50,
                human_agreement_rate="0.95",
                accepted_outcomes=10,
                total_cost_usd="5.00",
            )
        with pytest.raises(ValueError, match="INVALID_DISAGREEMENT_CLUSTERS"):
            client.update_reimaginer_shadow_calibration(
                "reim_01",
                shadow_days_observed=7,
                replayed_cases=50,
                human_agreement_rate="0.95",
                accepted_outcomes=10,
                total_cost_usd="5.00",
                disagreement_clusters={},  # type: ignore[arg-type]
            )
        with pytest.raises(ValueError, match="INVALID_DISAGREEMENT_CLUSTER"):
            client.update_reimaginer_shadow_calibration(
                "reim_01",
                shadow_days_observed=7,
                replayed_cases=50,
                human_agreement_rate="0.95",
                accepted_outcomes=10,
                total_cost_usd="5.00",
                disagreement_clusters=[{"cluster_id": "c1", "unexpected": True}],
            )
        with pytest.raises(ValueError, match="INVALID_DISAGREEMENT_CLUSTER"):
            client.update_reimaginer_shadow_calibration(
                "reim_01",
                shadow_days_observed=7,
                replayed_cases=50,
                human_agreement_rate="0.95",
                accepted_outcomes=10,
                total_cost_usd="5.00",
                disagreement_clusters=[
                    {
                        "cluster_id": "dc_len",
                        "title": "Overlong trailing spaces",
                        "occurrences": 1,
                        "sample_diff": "a -> b",
                        "proposed_skill_patch": ("x" * 3998) + "    ",
                    }
                ],
            )
        with pytest.raises(ValueError, match="SKILL_PATCH_CONFIRMATION_REQUIRED"):
            run_cli(["reimaginer", "skill-patches", "approve", "reim_01", "dc_01"], client_override=client)
        with pytest.raises(ValueError, match="INVALID_ENGAGEMENT_ID"):
            client.get_reimaginer_workbench("../escape")
        with pytest.raises(ValueError, match="INVALID_CLUSTER_ID"):
            client.approve_reimaginer_skill_patch("reim_01", "../escape")

        assert captured == []

        # Exact percent-encoded raw_path, snake_case bodies & Idempotency-Key forwarding
        tricky_eid = "reim 42%20?q=1#café"
        tricky_cid = "dc 07%20?x=1#é"
        exp_eid = "reim%2042%2520%3Fq%3D1%23caf%C3%A9"
        exp_cid = "dc%2007%2520%3Fx%3D1%23%C3%A9"

        client.get_reimaginer_workbench(tricky_eid)
        client.record_reimaginer_dual_sod_sign_off(
            tricky_eid,
            stage_id="realize",
            business_owner_principal="biz@example.com",
            security_approver_principal="sec@example.com",
            callback_channel="slack",
            idempotency_key="idem-sod-1",
        )
        client.update_reimaginer_shadow_calibration(
            tricky_eid,
            shadow_days_observed=7,
            replayed_cases=60,
            human_agreement_rate="0.94",
            accepted_outcomes=55,
            total_cost_usd="11.00",
            idempotency_key="idem-cal-1",
        )
        client.approve_reimaginer_skill_patch(tricky_eid, tricky_cid, idempotency_key="idem-pat-1")

    assert [(m, p) for m, p, _b, _i in captured] == [
        ("GET", f"/v1/fde/reimaginer/engagements/{exp_eid}/workbench".encode("ascii")),
        ("POST", f"/v1/fde/reimaginer/engagements/{exp_eid}:dual-sod-sign-off".encode("ascii")),
        ("POST", f"/v1/fde/reimaginer/engagements/{exp_eid}/shadow-calibration".encode("ascii")),
        ("POST", f"/v1/fde/reimaginer/engagements/{exp_eid}/skill-patches/{exp_cid}:approve".encode("ascii")),
    ]
    assert captured[1][3] == "idem-sod-1"
    assert captured[2][3] == "idem-cal-1"
    assert captured[3][3] == "idem-pat-1"
    assert isinstance(captured[2][2], dict)
    assert captured[2][2]["human_agreement_rate"] == "0.94"
    assert captured[2][2]["total_cost_usd"] == "11.00"


def test_fcli26_local_server_strict_422_and_encoded_id_round_trip() -> None:
    """Confirm LocalForwardServer enforces 422 on malformed/extra bodies, 405 on bad methods & encoded-ID round trip."""
    with LocalForwardServer() as srv:
        headers = {"Authorization": f"Bearer {srv.org_a_owner_key}", "X-Organization-Id": srv.org_a_id}

        # Empty body & extra fields rejected with 422
        assert (
            httpx.post(
                f"{srv.base_url}/v1/fde/reimaginer/engagements/reim_strict/shadow-calibration",
                headers=headers,
                json={},
            ).status_code
            == 422
        )
        assert (
            httpx.post(
                f"{srv.base_url}/v1/fde/reimaginer/engagements/reim_strict/shadow-calibration",
                headers=headers,
                json={
                    "shadow_days_observed": 7,
                    "replayed_cases": 50,
                    "human_agreement_rate": "0.95",
                    "accepted_outcomes": 50,
                    "total_cost_usd": "10.00",
                    "extra_forbidden": True,
                },
            ).status_code
            == 422
        )
        assert (
            httpx.post(
                f"{srv.base_url}/v1/fde/reimaginer/engagements/reim_strict:dual-sod-sign-off",
                headers=headers,
                json={
                    "stage_id": "deploy",
                    "business_owner_principal": "a@example.com",
                    "security_approver_principal": "b@example.com",
                    "unexpected": 1,
                },
            ).status_code
            == 422
        )
        assert (
            httpx.delete(
                f"{srv.base_url}/v1/fde/reimaginer/engagements/reim_strict/workbench",
                headers=headers,
            ).status_code
            == 405
        )

        # Encoded-ID round trip (spaces + Unicode) against LocalForwardServer
        with _make_client(srv, token=srv.org_a_owner_key, org_id=srv.org_a_id) as owner:
            eid = "reim café 01"
            cid = "dc café 01"
            owner.update_reimaginer_shadow_calibration(
                eid,
                shadow_days_observed=7,
                replayed_cases=50,
                human_agreement_rate="0.96",
                accepted_outcomes=50,
                total_cost_usd="10.00",
                disagreement_clusters=[
                    {
                        "cluster_id": cid,
                        "title": "Unicode normalization mismatch",
                        "occurrences": 2,
                        "sample_diff": "cafe vs café",
                        "proposed_skill_patch": "Normalize UTF-8 NFC before field comparison.",
                    }
                ],
            )
            approved = owner.approve_reimaginer_skill_patch(eid, cid)
            assert approved["approvedSkillPatches"][0]["clusterId"] == cid

            # Explicit null disagreement_clusters rejected with 422 by emulator
            assert (
                httpx.post(
                    f"{srv.base_url}/v1/fde/reimaginer/engagements/reim_strict/shadow-calibration",
                    headers=headers,
                    json={
                        "shadow_days_observed": 7,
                        "replayed_cases": 50,
                        "human_agreement_rate": "0.95",
                        "accepted_outcomes": 50,
                        "total_cost_usd": "10.00",
                        "disagreement_clusters": None,
                    },
                ).status_code
                == 422
            )

            # Idempotency replay returns original deep-copied snapshot even after later mutations
            sod1 = owner.record_reimaginer_dual_sod_sign_off(
                "reim_idem_01",
                stage_id="reimagine",
                business_owner_principal="biz1@example.com",
                security_approver_principal="sec1@example.com",
                idempotency_key="idem-sod-snap-1",
            )
            assert len(sod1["dualSodSignOffs"]) == 1
            sod2 = owner.record_reimaginer_dual_sod_sign_off(
                "reim_idem_01",
                stage_id="align",
                business_owner_principal="biz2@example.com",
                security_approver_principal="sec2@example.com",
                idempotency_key="idem-sod-snap-2",
            )
            assert len(sod2["dualSodSignOffs"]) == 2
            replay1 = owner.record_reimaginer_dual_sod_sign_off(
                "reim_idem_01",
                stage_id="reimagine",
                business_owner_principal="biz1@example.com",
                security_approver_principal="sec1@example.com",
                idempotency_key="idem-sod-snap-1",
            )
            assert replay1.get("idempotentReplay") is True
            assert len(replay1["dualSodSignOffs"]) == 1
