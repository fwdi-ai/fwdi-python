"""Comprehensive tests for FCLI-15 (ENG-9120): Workspace servicing & Dedicated Cluster M3 commands."""

from __future__ import annotations

import json
import stat
from pathlib import Path

import httpx
import pytest

from fwdi import (
    CLIExitCode,
    ForwardClient,
    cli_main,
    run_cli,
)
from fwdi.workspace_ops import (
    build_support_bundle,
    compute_policy_diff,
    parse_usage_export,
    rotate_workspace_key,
    sanitize_support_text,
)


def test_fcli15_keys_list_create_secret_file_rotate_and_revoke(tmp_path: Path) -> None:
    calls: list[tuple[str, str]] = []
    secret_value = "fwk_live_one_time_secret_1234567890"
    rotated_secret = "fwk_live_rotated_secret_9876543210"

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path))
        if request.method == "GET" and request.url.path == "/v1/keys":
            return httpx.Response(200, json={"keys": [{"id": "key_old", "name": "ci", "purpose": "inference"}]})
        if request.method == "POST" and request.url.path == "/v1/keys":
            body = json.loads(request.content.decode())
            if body.get("name") == "ci-v2":
                return httpx.Response(
                    200,
                    json={"id": "key_new", "name": "ci-v2", "purpose": body.get("purpose"), "secret": rotated_secret},
                )
            return httpx.Response(
                200,
                json={"id": "key_1", "name": body["name"], "purpose": body.get("purpose"), "secret": secret_value},
            )
        if request.method == "GET" and request.url.path == "/v1/models":
            return httpx.Response(200, json={"object": "list", "data": [{"id": "grid-auto"}]})
        if request.method == "DELETE" and request.url.path == "/v1/keys/key_old":
            return httpx.Response(200, json={"id": "key_old", "status": "revoked"})
        if request.method == "DELETE" and request.url.path == "/v1/keys/key_1":
            return httpx.Response(204)
        return httpx.Response(404, json={"detail": "not found"})

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_initial_admin_key_0000",
        transport=httpx.MockTransport(handler),
    )
    try:
        listed = run_cli(["keys", "list"], client_override=client)
        assert listed["keys"][0]["id"] == "key_old"

        out_secret = tmp_path / "keys" / "new-key.json"
        created = run_cli(
            ["keys", "create", "--name", "ci-runner", "--purpose", "agent_read", "--secret-out", str(out_secret)],
            client_override=client,
        )
        assert created["secretDelivery"] == "protected_file_0600"
        assert secret_value not in json.dumps(created)
        assert out_secret.is_file()
        assert stat.S_IMODE(out_secret.stat().st_mode) == 0o600
        assert json.loads(out_secret.read_text(encoding="utf-8"))["apiKey"] == secret_value

        rot_secret = tmp_path / "keys" / "rotated.json"
        rotated = run_cli(
            ["keys", "rotate", "key_old", "--name", "ci-v2", "--purpose", "inference", "--secret-out", str(rot_secret)],
            client_override=client,
        )
        assert rotated["status"] == "rotated"
        assert rotated["oldKeyRevoked"] is True
        assert rotated["newKeyId"] == "key_new"
        assert rotated_secret not in json.dumps(rotated)
        assert json.loads(rot_secret.read_text(encoding="utf-8"))["apiKey"] == rotated_secret

        revoked = run_cli(["keys", "revoke", "key_1"], client_override=client)
        assert revoked["status"] == "revoked"
    finally:
        client.close()


def test_fcli15_key_rotation_retains_old_key_when_verification_fails_or_secret_missing() -> None:
    revoked_ids: list[str] = []

    def _record_revoke(kid: str) -> dict[str, str]:
        revoked_ids.append(kid)
        return {"revoked": kid}

    def _record_revoke_empty(kid: str) -> dict[str, str]:
        revoked_ids.append(kid)
        return {}

    res_fail = rotate_workspace_key(
        create_fn=lambda: {"id": "key_new", "name": "ci", "secret": "fwk_new_secret_123456"},
        verify_fn=lambda _s: (_ for _ in ()).throw(RuntimeError("401 unauthorized fwk_new_secret_123456")),
        revoke_fn=_record_revoke,
        old_key_id="key_old",
    )
    assert res_fail["status"] == "verification_failed_old_key_retained"
    assert res_fail["oldKeyRevoked"] is False
    assert revoked_ids == []
    assert "fwk_new_secret_123456" not in res_fail["verificationError"]

    # Lost create response missing one-time secret must abort before revocation.
    with pytest.raises(RuntimeError, match="KEY_ROTATION_SECRET_MISSING"):
        rotate_workspace_key(
            create_fn=lambda: {"id": "key_lost", "name": "ci"},
            verify_fn=lambda _s: {"ok": True},
            revoke_fn=_record_revoke_empty,
            old_key_id="key_old",
        )
    assert revoked_ids == []


def test_fcli15_onboarding_settings_usage_export_quota_and_run_receipt(tmp_path: Path) -> None:
    csv_body = (
        "timestamp,run_id,acu,amount_usd,settlement_status\n"
        "2026-12-01T00:00:00Z,run_1,1.10,0.2200,settled\n"
        "2026-12-02T00:00:00Z,run_2,2.20,0.4400,estimated\n"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == "/v1/onboarding/status":
            return httpx.Response(200, json={"completed": False, "eligible": True})
        if request.method == "POST" and request.url.path == "/v1/onboarding/complete":
            return httpx.Response(200, json={"completed": True})
        if request.method == "GET" and request.url.path == "/v1/settings/organization":
            return httpx.Response(200, json={"id": "org_1", "name": "Acme Legal"})
        if request.method == "PATCH" and request.url.path == "/v1/settings/organization":
            return httpx.Response(200, json={"id": "org_1", "name": "Acme AI"})
        if request.method == "GET" and request.url.path == "/v1/usage/quota":
            return httpx.Response(200, json={"limitAcu": 1000, "usedAcu": 3.3, "remainingAcu": 996.7})
        if request.method == "GET" and request.url.path == "/v1/usage/runs/run_1":
            return httpx.Response(200, json={"runId": "run_1", "totalAcu": 1.1})
        if request.method == "POST" and request.url.path == "/v1/usage/authorization-check":
            return httpx.Response(200, json={"authorized": True, "estimatedAcu": 5.0})
        if request.method == "GET" and request.url.path == "/v1/usage/export":
            return httpx.Response(200, text=csv_body, headers={"content-type": "text/csv"})
        if request.method == "GET" and request.url.path == "/v1/usage":
            return httpx.Response(200, json={"totalAcu": 3.3})
        return httpx.Response(404)

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_usage_test_1234",
        transport=httpx.MockTransport(handler),
    )
    try:
        assert run_cli(["onboarding", "status"], client_override=client)["eligible"] is True
        assert (
            run_cli(["onboarding", "complete", "--invite-code", "INV-1"], client_override=client)["completed"] is True
        )
        assert run_cli(["settings", "get"], client_override=client)["name"] == "Acme Legal"
        assert run_cli(["settings", "set", "--name", "Acme AI"], client_override=client)["name"] == "Acme AI"
        assert run_cli(["usage", "quota"], client_override=client)["remainingAcu"] == 996.7
        assert run_cli(["usage", "run", "run_1"], client_override=client)["totalAcu"] == 1.1
        assert run_cli(["usage", "check", "--estimated-acu", "5"], client_override=client)["authorized"] is True

        export_file = tmp_path / "usage.json"
        exported = run_cli(
            [
                "usage",
                "export",
                "--from",
                "2026-12-01T00:00:00Z",
                "--to",
                "2026-12-03T00:00:00Z",
                "--out",
                str(export_file),
            ],
            client_override=client,
        )
        # Decimal-exact sum: 1.10 + 2.20 == 3.3 (no IEEE-754 3.3000000000000003 drift).
        assert exported["totalsDecimal"]["acu"] == "3.3"
        assert exported["totalsDecimal"]["usd"] == "0.6600"
        assert exported["settlementStatus"] == "mixed_estimated_and_settled"
        assert exported["periodUtc"]["from"] == "2026-12-01T00:00:00+00:00"
        assert export_file.is_file()
    finally:
        client.close()


def test_fcli15_policy_diff_update_audit_export_webhooks_status_and_support_bundle(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == "/v1/governance/policy":
            return httpx.Response(200, json={"requireRedaction": True, "maxRetentionDays": 30})
        if request.method == "PUT" and request.url.path == "/v1/governance/policy":
            return httpx.Response(200, json=json.loads(request.content.decode()))
        if request.method == "GET" and request.url.path == "/v1/policies/routing":
            return httpx.Response(200, json={"defaultTier": "flash_first"})
        if request.method == "GET" and request.url.path == "/v1/audit/export":
            return httpx.Response(200, text='{"event":"key.create"}\n')
        if request.method == "POST" and request.url.path == "/v1/webhooks/quota":
            return httpx.Response(200, json={"status": "registered", "url": "https://hooks.acme.example/quota"})
        if request.method == "POST" and request.url.path == "/v1/webhooks/quota/test":
            return httpx.Response(200, json={"delivered": True})
        if request.method == "GET" and request.url.path == "/v1/status/public":
            return httpx.Response(
                200, json={"status": "operational", "components": [{"id": "grid_api", "status": "operational"}]}
            )
        if request.method == "GET" and request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok"})
        return httpx.Response(404)

    cand_file = tmp_path / "gov.json"
    cand_file.write_text(json.dumps({"requireRedaction": True, "maxRetentionDays": 90}), encoding="utf-8")

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_policy_secret_999999",
        transport=httpx.MockTransport(handler),
    )
    try:
        diff = run_cli(["policy", "governance", "diff", "--file", str(cand_file)], client_override=client)
        assert diff["hasChanges"] is True
        assert diff["applied"] is False
        assert diff["changedFields"][0]["field"] == "maxRetentionDays"

        saved = run_cli(["policy", "governance", "set", "--file", str(cand_file)], client_override=client)
        assert saved["applied"] is True
        assert saved["savedPolicy"]["maxRetentionDays"] == 90

        assert run_cli(["policy", "routing", "get"], client_override=client)["defaultTier"] == "flash_first"

        audit_out = tmp_path / "audit.jsonl"
        aud = run_cli(["audit", "export", "--export-format", "jsonl", "--out", str(audit_out)], client_override=client)
        assert aud["status"] == "exported"
        assert audit_out.is_file()

        assert (
            run_cli(["webhooks", "quota", "set", "https://hooks.acme.example/quota"], client_override=client)["status"]
            == "registered"
        )
        assert run_cli(["webhooks", "quota", "test"], client_override=client)["delivered"] is True
        assert run_cli(["status"], client_override=client)["status"] == "operational"

        bundle_out = tmp_path / "support-bundle.json"
        bundle = run_cli(
            [
                "support",
                "bundle",
                "--request-id",
                "req_abc123",
                "--reason",
                (
                    "failed fetching https://s3.example/obj?X-Amz-Signature=supersecret123&Expires=999 "
                    "with fwk_leak_secret_12345"
                ),
                "--out",
                str(bundle_out),
            ],
            client_override=client,
        )
        assert bundle["previewOnly"] is False
        assert bundle_out.is_file()
        assert stat.S_IMODE(bundle_out.stat().st_mode) == 0o600
        dumped = json.dumps(bundle)
        assert "supersecret123" not in dumped
        assert "fwk_leak_secret_12345" not in dumped
        assert "fwk_policy_secret_999999" not in dumped
    finally:
        client.close()


def test_fcli15_support_redaction_strips_private_keys_cookies_and_signed_urls() -> None:
    raw = (
        "Cookie: pref=en; forlex_session=sess_12345; secondary_sid=second_cookie_secret; "
        "https://storage.googleapis.com/b/o?Signature=abcXYZ&Expires=12345 "
        "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAK\n-----END RSA PRIVATE KEY-----"
    )
    cleaned = sanitize_support_text(raw)
    assert "sess_12345" not in cleaned
    assert "second_cookie_secret" not in cleaned
    assert "abcXYZ" not in cleaned
    assert "MIIEowIBAAK" not in cleaned
    assert "[REDACTED_PRIVATE_KEY]" in cleaned

    # Direct helper preview mode (no output file).
    preview = build_support_bundle(
        request_id="req_99",
        cli_version="0.5.0",
        profile_info={"profile": "default", "api_key": "fwk_secret_abcd1234", "api_key_source": "env"},
        base_url="https://api.fwdi.ai",
        grid_base_url="https://bff.fwdi.ai",
        health_payload={"status": "ok", "signedUrl": "https://s3.example/a?X-Amz-Signature=leak"},
    )
    assert preview["previewOnly"] is True
    assert "leak" not in json.dumps(preview)
    assert "fwk_secret_abcd1234" not in json.dumps(preview)


def test_fcli19c_support_create_preview_confirm_list_get_and_fail_closed() -> None:
    import asyncio
    from typing import Any

    from fwdi.client import AsyncForwardClient

    seen_requests: list[tuple[str, str, dict[str, Any] | None, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        body = json.loads(request.content.decode()) if request.content else None
        seen_requests.append((request.method, path, body, request.headers.get("Idempotency-Key")))
        if request.method == "GET" and path == "/health":
            return httpx.Response(200, json={"status": "ok"})
        if request.method == "GET" and path == "/v1/status/public":
            return httpx.Response(200, json={"overall": "operational"})
        if request.method == "POST" and path == "/v1/support/requests":
            assert body is not None
            if body.get("subject") == "Malformed upstream":
                return httpx.Response(200, json={"status": "queued"})
            return httpx.Response(
                200,
                json={
                    "id": "scr_01fcli19c0000000000000001",
                    "organizationId": "org_a",
                    "subject": body["subject"],
                    "severity": body["severity"],
                    "status": "queued",
                    "queued": True,
                    "bundleSha256": body.get("bundleSha256"),
                },
            )
        if request.method == "GET" and path == "/v1/support/requests":
            return httpx.Response(
                200,
                json={
                    "organizationId": "org_a",
                    "requests": [{"id": "scr_01fcli19c0000000000000001", "status": "delivered"}],
                    "count": 1,
                },
            )
        if request.method == "GET" and path == "/v1/support/requests/scr_01fcli19c0000000000000001":
            return httpx.Response(
                200,
                json={"id": "scr_01fcli19c0000000000000001", "organizationId": "org_a", "status": "delivered"},
            )
        if request.method == "GET" and path == "/v1/support/requests/scr_other_org":
            return httpx.Response(404, json={"detail": {"code": "support_request_not_found"}})
        raise AssertionError(f"Unexpected request: {request.method} {path}")

    with ForwardClient(
        base_url="https://api.test.fwdi.ai",
        grid_base_url="https://bff.test.fwdi.ai",
        api_key="fwk_test_key_1234",
        transport=httpx.MockTransport(handler),
    ) as client:
        # 1. Default without --confirm is preview-only and makes zero POST calls
        preview_out = run_cli(
            [
                "support",
                "create",
                "--subject",
                "Batch timeout with fwk_leakSecret9999",
                "--message",
                "Failed with https://s3.example/x?X-Amz-Signature=deadbeef12345 on req_77",
                "--request-id",
                "req_77",
                "--severity",
                "low",
                "--offline",
            ],
            client_override=client,
        )
        assert preview_out["status"] == "preview_only"
        assert preview_out["submitted"] is False
        assert "fwk_leakSecret9999" not in json.dumps(preview_out)
        assert "deadbeef12345" not in json.dumps(preview_out)
        assert preview_out["bundleSha256"].startswith("sha256:")
        assert not any(m == "POST" for m, _, _, _ in seen_requests)

        # 2. --preview + --confirm conflict fails cleanly
        with pytest.raises(ValueError, match="INVALID_SUPPORT_FLAGS"):
            run_cli(
                [
                    "support",
                    "create",
                    "--subject",
                    "Conflict test",
                    "--message",
                    "Cannot pass preview and confirm together.",
                    "--preview",
                    "--confirm",
                ],
                client_override=client,
            )

        # 3. --confirm transmits scrubbed payload with Idempotency-Key and verifies scr_ receipt
        confirmed = run_cli(
            [
                "support",
                "create",
                "--subject",
                "Batch timeout with fwk_leakSecret9999",
                "--message",
                "Failed with https://s3.example/x?X-Amz-Signature=deadbeef12345 on req_77",
                "--cluster",
                "cls_01",
                "--request-id",
                "req_77",
                "--severity",
                "low",
                "--idempotency-key",
                "idem-cli-sup-001",
                "--confirm",
            ],
            client_override=client,
        )
        assert confirmed["submitted"] is True
        assert confirmed["receiptId"] == "scr_01fcli19c0000000000000001"
        assert confirmed["idempotencyKey"] == "idem-cli-sup-001"
        post_calls = [entry for entry in seen_requests if entry[0] == "POST" and entry[1] == "/v1/support/requests"]
        assert len(post_calls) == 1
        assert post_calls[0][3] == "idem-cli-sup-001"
        assert post_calls[0][2] is not None
        assert "fwk_leakSecret9999" not in json.dumps(post_calls[0][2])
        assert "deadbeef12345" not in json.dumps(post_calls[0][2])

        # 4. Malformed server response lacking scr_ receipt fails closed
        with pytest.raises(RuntimeError, match="unverified receipt"):
            client.create_support_request(
                subject="Malformed upstream",
                message="Upstream returning missing scr_ id must raise.",
                severity="low",
            )

        # 5. list and get + cross-org 404 propagation
        listed = run_cli(["support", "list", "--limit", "10"], client_override=client)
        assert listed["count"] == 1
        fetched = run_cli(["support", "get", "scr_01fcli19c0000000000000001"], client_override=client)
        assert fetched["status"] == "delivered"
        with pytest.raises(httpx.HTTPStatusError) as exc_404:
            run_cli(["support", "get", "scr_other_org"], client_override=client)
        assert exc_404.value.response.status_code == 404

    # 6. AsyncForwardClient parity
    async def _check_async() -> None:
        async with AsyncForwardClient(
            base_url="https://api.test.fwdi.ai",
            grid_base_url="https://bff.test.fwdi.ai",
            api_key="fwk_test_key_1234",
            transport=httpx.MockTransport(handler),
        ) as aclient:
            created = await aclient.create_support_request(
                subject="Async support test",
                message="Verifying AsyncForwardClient support create/list/get parity.",
                severity="low",
                idempotency_key="idem-async-1",
            )
            assert created["id"] == "scr_01fcli19c0000000000000001"
            all_reqs = await aclient.list_support_requests(limit=5)
            assert all_reqs["count"] == 1
            one = await aclient.get_support_request("scr_01fcli19c0000000000000001")
            assert one["id"] == "scr_01fcli19c0000000000000001"

    asyncio.run(_check_async())


def test_fcli15_clusters_helm_suggest_values_addons_health_events_sla_and_maintenance(tmp_path: Path) -> None:
    bad_manifest = tmp_path / "rendered.yaml"
    bad_manifest.write_text(
        "apiVersion: apps/v1\n"
        "kind: Deployment\n"
        "metadata:\n"
        "  name: ray-app\n"
        "  namespace: kube-system\n"
        "spec:\n"
        "  template:\n"
        "    spec:\n"
        "      hostNetwork: true\n"
        "      containers:\n"
        "      - name: worker\n"
        "        image: python:3.12\n"
        "        securityContext:\n"
        "          privileged: true\n",
        encoding="utf-8",
    )

    suggested = run_cli(
        [
            "clusters",
            "helm",
            "check",
            str(bad_manifest),
            "--cluster",
            "clu_demo",
            "--suggest-values",
            "--namespace",
            "ml-team",
        ]
    )
    assert suggested["compatible"] is False
    assert suggested["suggestedValues"]["namespaceOverride"] == "ml-team"
    assert suggested["suggestedValues"]["securityContext"]["privileged"] is False
    assert "namespaceOverride: ml-team" in suggested["suggestedValuesYaml"]
    assert "values.plane2b-suggested.yaml" in suggested["valuesDiff"]

    addon_prev = run_cli(["clusters", "addons", "preview", "kuberay", "--dry-run"])
    assert addon_prev["status"] == "preview_ready"
    assert addon_prev["addon"]["digestPinned"] is True

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path == "/v1/clusters/clu_demo/addons/kueue:enable":
            return httpx.Response(
                200,
                json={
                    "operationId": "addonop-kueue-01",
                    "addonId": "kueue",
                    "action": "enable",
                    "status": "succeeded",
                    "protectedNamespace": "forward-addon-kueue",
                    "chartSha256": "sha256:7089ba847e397b7552c58b7cdf1311bbabdb7ac687134fecafe52d8e1fdc1d02",
                },
            )
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_demo/observability":
            return httpx.Response(200, json={"datadogEnabled": True, "gpuNodesHealthy": 8})
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_demo/provisioning-status":
            return httpx.Response(200, json={"stage": "ready", "percentComplete": 100})
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_demo/logs":
            return httpx.Response(200, json={"logs": [{"msg": "node attested"}]})
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_demo/contract-delivery/snapshot":
            return httpx.Response(200, json={"contractedGpus": 8, "deliveredGpus": 8})
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_demo/contract-delivery/reconciliation":
            return httpx.Response(200, json={"driftDetected": False, "slaMet": True})
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_demo/upgrade-paths":
            return httpx.Response(200, json={"paths": [{"targetKubernetesVersion": "1.37.1"}]})
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_demo/upgrade/operations/op_1":
            return httpx.Response(200, json={"operationId": "op_1", "status": "completed"})
        if request.method == "POST" and request.url.path == "/v1/clusters/clu_demo/upgrade":
            return httpx.Response(200, json={"operationId": "op_2", "status": "queued"})
        if request.method == "PUT" and request.url.path == "/v1/clusters/clu_demo/maintenance-policy":
            return httpx.Response(200, json={"freezeDays": 14, "recurringWindowStartTime": "02:00Z"})
        if request.method == "POST" and request.url.path == "/v1/clusters/clu_demo/upgrade/upg_1/rollback":
            return httpx.Response(200, json={"upgradeId": "upg_1", "status": "rolling_back"})
        return httpx.Response(404)

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_clu_test_1234",
        transport=httpx.MockTransport(handler),
    )
    try:
        addon_en = run_cli(
            ["clusters", "addons", "enable", "kueue", "--cluster", "clu_demo"],
            client_override=client,
        )
        assert addon_en["status"] == "succeeded"
        assert addon_en["operationId"] == "addonop-kueue-01"

        health = run_cli(["clusters", "health", "clu_demo"], client_override=client)
        assert health["observability"]["gpuNodesHealthy"] == 8
        assert health["provisioningStatus"]["stage"] == "ready"

        evts = run_cli(["clusters", "events", "clu_demo"], client_override=client)
        assert evts["redacted"] is True
        assert evts["controlPlaneLogs"]["logs"][0]["msg"] == "node attested"

        sla = run_cli(["clusters", "sla", "clu_demo"], client_override=client)
        assert sla["snapshot"]["deliveredGpus"] == 8
        assert sla["reconciliation"]["slaMet"] is True

        assert (
            run_cli(["clusters", "maintenance", "list", "clu_demo"], client_override=client)["paths"][0][
                "targetKubernetesVersion"
            ]
            == "1.37.1"
        )
        assert (
            run_cli(["clusters", "maintenance", "show", "clu_demo", "op_1"], client_override=client)["status"]
            == "completed"
        )

        # Without --confirm, approve must pause for human decision handoff!
        handoff = run_cli(["clusters", "maintenance", "approve", "clu_demo", "--track", "lts"], client_override=client)
        assert handoff["status"] == "confirmation_required"

        approved = run_cli(
            ["clusters", "maintenance", "approve", "clu_demo", "--track", "lts", "--confirm"], client_override=client
        )
        assert approved["operationId"] == "op_2"

        resched = run_cli(
            ["clusters", "maintenance", "reschedule", "clu_demo", "--freeze-days", "14", "--window-start", "02:00Z"],
            client_override=client,
        )
        assert resched["freezeDays"] == 14

        rb_handoff = run_cli(["clusters", "maintenance", "rollback", "clu_demo", "upg_1"], client_override=client)
        assert rb_handoff["status"] == "confirmation_required"
        rb_ok = run_cli(
            ["clusters", "maintenance", "rollback", "clu_demo", "upg_1", "--confirm"], client_override=client
        )
        assert rb_ok["status"] == "rolling_back"
    finally:
        client.close()


def test_fcli15_policy_diff_and_usage_export_helpers() -> None:
    d = compute_policy_diff({"a": 1, "b": 2}, {"a": 1, "b": 3, "c": 4}, policy_name="governance")
    assert d["hasChanges"] is True
    assert d["addedFields"] == ["c"]
    assert d["changedFields"] == [{"field": "b", "before": 2, "after": 3}]

    parsed = parse_usage_export("acu,cost_usd\n0.1,0.02\n0.2,0.04\n")
    assert parsed["totalsDecimal"]["acu"] == "0.3"
    assert parsed["totalsDecimal"]["usd"] == "0.0600"
    assert parsed["settlementStatus"] == "estimated"


def test_fcli15_unauthenticated_client_omits_empty_bearer_header_for_public_status() -> None:
    seen_auth: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_auth.append(request.headers.get("authorization"))
        if request.method == "GET" and request.url.path == "/v1/status/public":
            return httpx.Response(200, json={"status": "operational", "components": []})
        return httpx.Response(404)

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="",
        transport=httpx.MockTransport(handler),
    )
    try:
        res = run_cli(["status"], client_override=client)
        assert res["status"] == "operational"
        assert seen_auth == [None]
    finally:
        client.close()


def test_fcli15_cli_main_nonzero_on_failed_key_rotation() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path == "/v1/keys":
            return httpx.Response(200, json={"id": "k_new", "name": "rot", "secret": "fwk_rot_bad_123456"})
        if request.method == "GET" and request.url.path == "/v1/models":
            return httpx.Response(401, json={"detail": "unauthorized"})
        return httpx.Response(404)

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_admin_123456",
        transport=httpx.MockTransport(handler),
    )
    try:
        rc = cli_main(["keys", "rotate", "k_old", "--name", "rot"], client_override=client)
        assert rc == int(CLIExitCode.ERROR)
    finally:
        client.close()
