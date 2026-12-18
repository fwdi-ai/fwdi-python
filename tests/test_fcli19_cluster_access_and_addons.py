"""Contract tests for FCLI-19a (`ENG-9253`) managed add-ons & FCLI-19b (`ENG-9251`) cluster namespace delegation."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx
import pytest

from fwdi.cli import main, run_cli
from fwdi.client import AsyncForwardClient, ForwardClient
from fwdi.contracts import CLIExitCode


def test_fcli19a_managed_addons_full_lifecycle_follow_tailscale_and_guards() -> None:
    calls: list[tuple[str, str, dict[str, Any] | None, str | None]] = []
    poll_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal poll_count
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        idem = request.headers.get("Idempotency-Key")
        calls.append((request.method, request.url.path, body, idem))

        if request.method == "GET" and request.url.path == "/v1/clusters/clu_01/addons":
            return httpx.Response(
                200,
                json={
                    "clusterId": "clu_01",
                    "targetEnvironment": "test",
                    "addons": [
                        {
                            "addonId": "tailscale-operator",
                            "version": "1.106.5",
                            "verifiedEnvironments": ["test"],
                            "installed": False,
                        },
                        {
                            "addonId": "jobset",
                            "version": "0.13.0",
                            "verifiedEnvironments": ["test"],
                            "installed": False,
                        },
                    ],
                    "count": 2,
                },
            )
        if request.method == "POST" and request.url.path == "/v1/clusters/clu_01/addons/tailscale-operator:preview":
            return httpx.Response(
                200,
                json={
                    "operationId": "addonprev-tailscale-operator-1",
                    "addonId": "tailscale-operator",
                    "action": "preview",
                    "status": "preview_ready",
                    "targetVersion": "1.106.5",
                    "protectedNamespace": "tailscale",
                    "artifactVerified": True,
                    "chartSha256": "sha256:73c70e42b97b4842a47345a19955e5fedc21930404fd88b122bb07b5970048ad",
                    "imageDigest": "sha256:bddda358922c3788b1da3d772249320fdb87e75b6955a1311ef2973e32565fce",
                },
            )
        if request.method == "POST" and request.url.path == "/v1/clusters/clu_01/addons/tailscale-operator:enable":
            assert idem == "idem-ts-1"
            assert body is not None and body["values"] == {"enableSelfTokenGrant": True, "operatorReplicas": 2}
            return httpx.Response(
                200,
                json={
                    "operationId": "addonop-ts-01",
                    "addonId": "tailscale-operator",
                    "action": "enable",
                    "status": "reconciling",
                    "protectedNamespace": "tailscale",
                },
            )
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_01/addons/operations/addonop-ts-01":
            poll_count += 1
            return httpx.Response(
                200,
                json={
                    "operationId": "addonop-ts-01",
                    "addonId": "tailscale-operator",
                    "action": "enable",
                    "status": "reconciling" if poll_count == 1 else "succeeded",
                    "targetVersion": "1.106.5",
                    "protectedNamespace": "tailscale",
                    "chartSha256": "sha256:73c70e42b97b4842a47345a19955e5fedc21930404fd88b122bb07b5970048ad",
                },
            )
        if request.method == "POST" and request.url.path == "/v1/clusters/clu_01/addons/jobset:upgrade":
            assert idem == "idem-jobset-upg"
            return httpx.Response(
                200,
                json={
                    "operationId": "addonop-jobset-upg",
                    "addonId": "jobset",
                    "action": "upgrade",
                    "status": "succeeded",
                    "targetVersion": "0.13.0",
                },
            )
        if request.method == "POST" and request.url.path == "/v1/clusters/clu_01/addons/jobset:rollback":
            assert body is not None and body["allowCompatibleRollback"] is True
            return httpx.Response(
                200,
                json={
                    "operationId": "addonop-jobset-rb",
                    "addonId": "jobset",
                    "action": "rollback",
                    "status": "succeeded",
                    "targetVersion": "0.12.0",
                },
            )
        if request.method == "POST" and request.url.path == "/v1/clusters/clu_01/addons/jobset:disable":
            return httpx.Response(
                200,
                json={
                    "operationId": "addonop-jobset-dis",
                    "addonId": "jobset",
                    "action": "disable",
                    "status": "succeeded",
                },
            )
        if request.url.path == "/v1/clusters/clu_old/addons/jobset:enable":
            return httpx.Response(404, json={"detail": "Not Found"})
        if request.url.path == "/v1/clusters/clu_501/addons/jobset:enable":
            return httpx.Response(501, json={"detail": "Not Implemented"})
        if request.url.path == "/v1/clusters/clu_sovereign_01/addons/jobset:enable":
            return httpx.Response(403, json={"detail": {"code": "SOVEREIGN_ACCOUNT_EXCLUDED"}})
        if request.url.path == "/v1/clusters/clu_prod/addons/jobset:enable":
            return httpx.Response(422, json={"detail": {"code": "ADDON_ARTIFACT_UNVERIFIED"}})
        return httpx.Response(404, json={"detail": {"code": "CLUSTER_NOT_FOUND"}})

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_addon_test_1234",
        transport=httpx.MockTransport(handler),
    )
    try:
        # 1. List catalog from Grid API
        ls = run_cli(["clusters", "addons", "list", "--cluster", "clu_01"], client_override=client)
        assert ls["count"] == 2
        assert any(a["addonId"] == "tailscale-operator" for a in ls["addons"])

        # 2. Preview tailscale-operator via Grid API
        prev = run_cli(["clusters", "addons", "preview", "tailscale", "--cluster", "clu_01"], client_override=client)
        assert prev["status"] == "preview_ready"
        assert prev["protectedNamespace"] == "tailscale"

        # 3. Enable tailscale-operator with constrained --set overrides, --idempotency-key, and --follow polling
        en = run_cli(
            [
                "--idempotency-key",
                "idem-ts-1",
                "clusters",
                "addons",
                "enable",
                "tailscale-operator",
                "--cluster",
                "clu_01",
                "--set",
                "enableSelfTokenGrant=true",
                "--set",
                "operatorReplicas=2",
                "--follow",
                "--poll-interval",
                "0.05",
            ],
            client_override=client,
            sleep_fn=lambda _: None,
        )
        assert en["status"] == "succeeded"
        assert poll_count == 2

        # 4. Upgrade -> rollback -> disable
        upg = run_cli(
            [
                "--idempotency-key",
                "idem-jobset-upg",
                "clusters",
                "addons",
                "upgrade",
                "jobset",
                "--cluster",
                "clu_01",
                "--version",
                "0.13.0",
            ],
            client_override=client,
        )
        assert upg["status"] == "succeeded"

        rb = run_cli(
            [
                "clusters",
                "addons",
                "rollback",
                "jobset",
                "--cluster",
                "clu_01",
                "--target-version",
                "0.12.0",
                "--allow-compatible-rollback",
            ],
            client_override=client,
        )
        assert rb["targetVersion"] == "0.12.0"

        dis = run_cli(["clusters", "addons", "disable", "jobset", "--cluster", "clu_01"], client_override=client)
        assert dis["status"] == "succeeded"

        # 5. Hostile override keys fail closed client-side before sending any HTTP request
        before_calls = len(calls)
        for hostile in ("chartUrl=https://evil", "image=evil/img:1", "postRenderer=/bin/sh", "clusterRoleRules=[]"):
            with pytest.raises(ValueError, match="HOSTILE_ADDON_INPUT_FORBIDDEN"):
                run_cli(
                    ["clusters", "addons", "enable", "jobset", "--cluster", "clu_01", "--set", hostile],
                    client_override=client,
                )
        assert len(calls) == before_calls

        # 6. Unknown add-on and server-enforced sovereign/prod denials fail closed with stable exit codes
        assert main(
            ["clusters", "addons", "enable", "unknown-addon", "--cluster", "clu_01"], client_override=client
        ) == int(CLIExitCode.USAGE)
        assert main(
            ["clusters", "addons", "enable", "jobset", "--cluster", "clu_sovereign_01"], client_override=client
        ) == int(CLIExitCode.ENTITLEMENT)
        assert main(["clusters", "addons", "enable", "jobset", "--cluster", "clu_prod"], client_override=client) == int(
            CLIExitCode.USAGE
        )

        # 7. Unmatched 404 / 501 from older servers surface explicit actionable errors (no local handoff fallback)
        with pytest.raises(RuntimeError, match="MANAGED_ADDONS_ROUTE_UNAVAILABLE"):
            run_cli(["clusters", "addons", "enable", "jobset", "--cluster", "clu_old"], client_override=client)
        with pytest.raises(RuntimeError, match="MANAGED_ADDONS_NOT_IMPLEMENTED"):
            run_cli(["clusters", "addons", "enable", "jobset", "--cluster", "clu_501"], client_override=client)
    finally:
        client.close()


def test_fcli19b_cluster_access_delegation_control_plane_cli_and_exit_codes() -> None:
    seen: list[tuple[str, str, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path, request.headers.get("Idempotency-Key")))
        if request.method == "POST" and request.url.path == "/v1/clusters/clu_01/access/delegations":
            payload = json.loads(request.content.decode("utf-8"))
            if payload.get("subject") == "dup@acme.example":
                return httpx.Response(409, json={"detail": {"code": "DELEGATION_ALREADY_ACTIVE"}})
            if payload.get("childOrgId") == "org_sibling_forbidden":
                return httpx.Response(403, json={"detail": {"code": "CHILD_ORG_RELATIONSHIP_UNVERIFIED"}})
            return httpx.Response(
                201,
                json={
                    "status": "active",
                    "auditId": "aud_del_001",
                    "staticKubeconfigExportAllowed": False,
                    "delegation": {
                        "delegationId": "del_0123456789abcdef",
                        "clusterId": "clu_01",
                        "namespace": payload["namespace"],
                        "subject": payload["subject"],
                        "role": payload["role"],
                        "tier": payload["tier"],
                        "childOrgId": payload.get("childOrgId"),
                        "status": "active",
                    },
                },
            )
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_01/access/delegations":
            return httpx.Response(
                200,
                json={
                    "clusterId": "clu_01",
                    "count": 1,
                    "delegations": [{"delegationId": "del_0123456789abcdef", "status": "active"}],
                },
            )
        if (
            request.method == "DELETE"
            and request.url.path == "/v1/clusters/clu_01/access/delegations/del_0123456789abcdef"
        ):
            return httpx.Response(
                200,
                json={
                    "status": "revoked",
                    "delegationId": "del_0123456789abcdef",
                    "auditId": "aud_rev_001",
                },
            )
        return httpx.Response(404, json={"detail": {"code": "CLUSTER_NOT_FOUND"}})

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_acc_test_1234",
        transport=httpx.MockTransport(handler),
    )
    try:
        inv = run_cli(
            [
                "--idempotency-key",
                "idem-acc-1",
                "clusters",
                "access",
                "invite",
                "clu_01",
                "--subject",
                "dev@acme.example",
                "--namespace",
                "workloads",
                "--role",
                "developer",
            ],
            client_override=client,
        )
        assert inv["status"] == "active"
        assert inv["auditId"] == "aud_del_001"
        assert seen[-1] == ("POST", "/v1/clusters/clu_01/access/delegations", "idem-acc-1")

        ls = run_cli(["clusters", "access", "list", "clu_01", "--include-revoked"], client_override=client)
        assert ls["count"] == 1

        rev = run_cli(
            ["clusters", "access", "revoke", "clu_01", "del_0123456789abcdef"],
            client_override=client,
        )
        assert rev["status"] == "revoked"
        assert rev["auditId"] == "aud_rev_001"

        # Implicit local kubectl apply is refused unless --offline-break-glass is explicitly requested
        with pytest.raises(ValueError, match="LOCAL_KUBECTL_APPLY_DISABLED"):
            run_cli(
                [
                    "clusters",
                    "access",
                    "invite",
                    "clu_01",
                    "--subject",
                    "dev@acme.example",
                    "--namespace",
                    "workloads",
                    "--apply",
                ],
                client_override=client,
            )

        # Stable exit codes on 403 / 409 / 422 denials
        assert main(
            [
                "clusters",
                "access",
                "invite",
                "clu_01",
                "--subject",
                "dup@acme.example",
                "--namespace",
                "workloads",
            ],
            client_override=client,
        ) == int(CLIExitCode.CONFLICT)
        assert main(
            [
                "clusters",
                "access",
                "invite",
                "clu_01",
                "--subject",
                "alice@end.example",
                "--namespace",
                "workloads",
                "--tier",
                "reseller_managed",
                "--child-org-id",
                "org_sibling_forbidden",
            ],
            client_override=client,
        ) == int(CLIExitCode.ENTITLEMENT)
        assert main(
            [
                "clusters",
                "access",
                "invite",
                "clu_01",
                "--subject",
                "dev@acme.example",
                "--namespace",
                "kube-system",
            ],
            client_override=client,
        ) == int(CLIExitCode.USAGE)
    finally:
        client.close()


def test_async_forward_client_cluster_access_and_addons_parity() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_a/addons":
            return httpx.Response(200, json={"clusterId": "clu_a", "addons": [], "count": 0})
        if request.method == "POST" and request.url.path == "/v1/clusters/clu_a/addons/tailscale-operator:enable":
            return httpx.Response(200, json={"operationId": "op_a1", "status": "succeeded"})
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_a/addons/operations/op_a1":
            return httpx.Response(200, json={"operationId": "op_a1", "status": "succeeded"})
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_a/access/delegations":
            return httpx.Response(200, json={"clusterId": "clu_a", "delegations": [], "count": 0})
        if request.method == "POST" and request.url.path == "/v1/clusters/clu_a/access/delegations":
            return httpx.Response(201, json={"status": "active", "delegation": {"delegationId": "del_a1"}})
        if request.method == "DELETE" and request.url.path == "/v1/clusters/clu_a/access/delegations/del_a1":
            return httpx.Response(200, json={"status": "revoked", "delegationId": "del_a1"})
        return httpx.Response(404)

    async def _run() -> None:
        async with AsyncForwardClient(
            base_url="https://api.fwdi.ai/v1",
            api_key="fwk_async_1234",
            transport=httpx.MockTransport(handler),
        ) as client:
            assert (await client.list_cluster_addons("clu_a"))["count"] == 0
            en = await client.run_cluster_addon_action("clu_a", "tailscale", "enable", idempotency_key="idem-a1")
            assert en["operationId"] == "op_a1"
            assert (await client.get_cluster_addon_operation("clu_a", "op_a1"))["status"] == "succeeded"
            assert (await client.list_cluster_access_delegations("clu_a"))["count"] == 0
            cr = await client.create_cluster_access_delegation(
                "clu_a", subject="dev@acme.example", namespace="ml", role="developer", idempotency_key="idem-del-a1"
            )
            assert cr["delegation"]["delegationId"] == "del_a1"
            assert (await client.revoke_cluster_access_delegation("clu_a", "del_a1"))["status"] == "revoked"

    asyncio.run(_run())
