"""Comprehensive tests for FCLI-16 (ENG-9121): Marketplace, Reseller, Yield extensions, AWS grants & clusters access."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from fwdi import ForwardClient, run_cli


def test_fcli16_yield_diff_enforces_sovereign_and_root_access_ineligibility_and_partner_ops(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == "/v1/exchange/elastic-yield/clusters/clu_sov":
            return httpx.Response(
                200,
                json={"elasticYieldEnabled": False, "lendingLimit": 0, "sovereignLocked": True},
            )
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_sov":
            return httpx.Response(200, json={"id": "clu_sov", "nodeAccessLevel": "node_admin_root", "sovereign": True})
        if request.method == "GET" and request.url.path == "/v1/exchange/partner-nodes":
            return httpx.Response(200, json={"partnerNodes": [{"id": "pn_1", "status": "pending_attestation"}]})
        if request.method == "POST" and request.url.path == "/v1/exchange/partner-nodes/pn_1/heartbeat":
            return httpx.Response(200, json={"id": "pn_1", "healthy": True})
        if request.method == "POST" and request.url.path == "/v1/exchange/partner-nodes/pn_1/certify":
            return httpx.Response(200, json={"id": "pn_1", "certificationStatus": "awaiting_external_verification"})
        return httpx.Response(404)

    cert_file = tmp_path / "cert.json"
    cert_file.write_text(json.dumps({"gate1Hardware": True, "gate2Network": True}), encoding="utf-8")

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_yield_test_1234",
        transport=httpx.MockTransport(handler),
    )
    try:
        diff = run_cli(
            ["yield", "diff", "clu_sov", "--enable", "--lending-limit", "4", "--floor-rate", "2.5"],
            client_override=client,
        )
        assert diff["lendingEligible"] is False
        assert diff["proposedPolicy"]["elasticYieldEnabled"] is False
        assert diff["proposedPolicy"]["lendingLimit"] == 0
        assert len(diff["ineligibilityReasons"]) >= 2

        assert run_cli(["yield", "partner", "list"], client_override=client)["partnerNodes"][0]["id"] == "pn_1"
        assert (
            run_cli(["yield", "partner", "heartbeat", "pn_1", "--gpu-utilization", "0.25"], client_override=client)[
                "healthy"
            ]
            is True
        )
        cert = run_cli(["yield", "partner", "certify", "pn_1", "--input", str(cert_file)], client_override=client)
        assert "cannot self-certify" in cert["attestationNote"]
    finally:
        client.close()


def test_fcli16_marketplace_preview_vs_confirm_and_aws_grants(tmp_path: Path) -> None:
    seen_headers: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.append(dict(request.headers))
        if request.method == "GET" and request.url.path == "/v1/exchange/listings":
            return httpx.Response(200, json={"listings": [{"id": "lst_b200", "title": "8x B200"}]})
        if request.method == "POST" and request.url.path == "/v1/exchange/access-requests":
            return httpx.Response(200, json={"id": "exreq_1", "status": "pending", "listingId": "lst_b200"})
        if request.method == "GET" and request.url.path == "/v1/exchange/access-requests":
            return httpx.Response(200, json={"requests": [{"id": "exreq_1", "status": "pending"}]})
        if request.method == "GET" and request.url.path == "/v1/marketplace/servers":
            assert request.headers.get("x-fwdi-grant-envelope") == "env_signed_1"
            return httpx.Response(200, json={"servers": [{"id": "srv_1", "gpus": 8}]})
        if request.method == "POST" and request.url.path == "/v1/marketplace/servers/srv_1/lease":
            assert request.headers.get("x-fwdi-grant-envelope") == "env_signed_1"
            return httpx.Response(200, json={"leaseId": "lease_1", "status": "active"})
        if request.method == "POST" and request.url.path == "/v1/aws-connections/grants":
            return httpx.Response(201, json={"connectionId": "aws_1", "connectionState": "pending_template"})
        if request.method == "GET" and request.url.path == "/v1/aws-connections/aws_1/grant":
            return httpx.Response(200, json={"package": {"connectionId": "aws_1", "scope": "read_only"}})
        if request.method == "GET" and request.url.path == "/v1/aws-connections/aws_1/grant/template":
            return httpx.Response(
                200, json={"template": {"AWSTemplateFormatVersion": "2010-09-09"}, "templateSha256": "abc"}
            )
        if request.method == "POST" and request.url.path == "/v1/aws-connections/aws_1/grant/register":
            return httpx.Response(
                200,
                json={
                    "connectionId": "aws_1",
                    "connectionState": "verified",
                    "roleArn": "arn:aws:iam::123456789012:role/Forward",
                },
            )
        return httpx.Response(404)

    grant_req = tmp_path / "grant.json"
    grant_req.write_text(json.dumps({"awsAccountId": "123456789012", "region": "us-east-1"}), encoding="utf-8")

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_mkt_test_1234",
        transport=httpx.MockTransport(handler),
    )
    try:
        assert run_cli(["marketplace", "listings"], client_override=client)["listings"][0]["id"] == "lst_b200"
        assert (
            run_cli(["marketplace", "access-requests", "create", "lst_b200"], client_override=client)["id"] == "exreq_1"
        )
        assert (
            run_cli(["marketplace", "access-requests", "list"], client_override=client)["requests"][0]["id"]
            == "exreq_1"
        )
        assert (
            run_cli(["marketplace", "servers", "--grant-envelope", "env_signed_1"], client_override=client)["servers"][
                0
            ]["id"]
            == "srv_1"
        )

        # Default lease without --confirm MUST preview only (no paid effect executed) and default to container_rootless.
        preview = run_cli(["marketplace", "lease", "srv_1", "--gpu-slices", "2"], client_override=client)
        assert preview["status"] == "preview_only"
        assert preview["paidEffectExecuted"] is False
        assert preview["proposedLease"]["isolationDriver"] == "container_rootless"

        # Confirmed lease executes with grant envelope.
        leased = run_cli(
            ["marketplace", "lease", "srv_1", "--gpu-slices", "2", "--grant-envelope", "env_signed_1", "--confirm"],
            client_override=client,
        )
        assert leased["leaseId"] == "lease_1"

        # External AWS grants
        assert (
            run_cli(["grants", "aws", "request", "--input", str(grant_req)], client_override=client)["connectionId"]
            == "aws_1"
        )
        assert run_cli(["grants", "aws", "get", "aws_1"], client_override=client)["package"]["connectionId"] == "aws_1"
        tpl_file = tmp_path / "cfn.json"
        tpl_res = run_cli(["grants", "aws", "template", "aws_1", "--out", str(tpl_file)], client_override=client)
        assert tpl_res["templateSha256"] == "abc"
        assert tpl_file.is_file()
        reg = run_cli(
            ["grants", "aws", "register", "aws_1", "--role-arn", "arn:aws:iam::123456789012:role/Forward"],
            client_override=client,
        )
        assert reg["connectionState"] == "verified"
    finally:
        client.close()


def test_fcli16_reseller_delegation_enforces_org_isolated_and_confirm_on_suspend(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path == "/v1/reseller/sub-organizations":
            return httpx.Response(200, json={"childOrgId": "org_child_1", "status": "active"})
        if request.method == "GET" and request.url.path == "/v1/reseller/allocations":
            return httpx.Response(200, json={"allocations": [{"childOrgId": "org_child_1", "maxGpus": 8}]})
        if request.method == "POST" and request.url.path == "/v1/reseller/sub-organizations/org_child_1/allocations":
            body = json.loads(request.content.decode())
            assert body["quotaEnvelope"]["storage_bucket_scope"] == "org_isolated"
            return httpx.Response(200, json={"allocationId": "alloc_1", "childOrgId": "org_child_1"})
        if request.method == "POST" and request.url.path == "/v1/reseller/sub-organizations/org_child_1/suspend":
            return httpx.Response(200, json={"childOrgId": "org_child_1", "status": "SUSPENDING_CORDON"})
        return httpx.Response(404)

    bad_quota = tmp_path / "bad_quota.json"
    bad_quota.write_text(json.dumps({"max_gpus": 8, "storage_bucket_scope": "shared_bucket"}), encoding="utf-8")
    good_quota = tmp_path / "good_quota.json"
    good_quota.write_text(json.dumps({"max_gpus": 8, "storage_bucket_scope": "org_isolated"}), encoding="utf-8")

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_reseller_1234",
        transport=httpx.MockTransport(handler),
    )
    try:
        assert (
            run_cli(
                ["reseller", "sub-orgs", "create", "--child-org-id", "org_child_1", "--display-name", "Client A"],
                client_override=client,
            )["status"]
            == "active"
        )
        assert run_cli(["reseller", "allocations", "list"], client_override=client)["allocations"][0]["maxGpus"] == 8

        with pytest.raises(ValueError, match="ORG_ISOLATED_STORAGE_REQUIRED"):
            run_cli(
                [
                    "reseller",
                    "allocations",
                    "create",
                    "org_child_1",
                    "--entitlement-key",
                    "ent_fwdi_ai_cluster_gke_slurm",
                    "--quota-file",
                    str(bad_quota),
                ],
                client_override=client,
            )

        alloc = run_cli(
            [
                "reseller",
                "allocations",
                "create",
                "org_child_1",
                "--entitlement-key",
                "ent_fwdi_ai_cluster_gke_slurm",
                "--quota-file",
                str(good_quota),
            ],
            client_override=client,
        )
        assert alloc["allocationId"] == "alloc_1"

        sus_preview = run_cli(["reseller", "suspend", "org_child_1"], client_override=client)
        assert sus_preview["status"] == "confirmation_required"
        sus_ok = run_cli(["reseller", "suspend", "org_child_1", "--confirm"], client_override=client)
        assert sus_ok["status"] == "SUSPENDING_CORDON"
    finally:
        client.close()


def test_fcli16_clusters_access_namespace_delegation_and_security_guards(tmp_path: Path) -> None:
    state_dir = tmp_path / "fwdi-state"

    # Protected system namespace MUST fail closed.
    with pytest.raises(ValueError, match="PROTECTED_NAMESPACE_FORBIDDEN"):
        run_cli(
            [
                "clusters",
                "access",
                "invite",
                "clu-private-demo",
                "--subject",
                "dev@customer.example",
                "--namespace",
                "kube-system",
                "--role",
                "developer",
                "--state-dir",
                str(state_dir),
            ]
        )

    # Cluster-admin / org-admin delegation MUST fail closed.
    with pytest.raises(ValueError, match="DISALLOWED_DELEGATION_ROLE"):
        run_cli(
            [
                "clusters",
                "access",
                "invite",
                "clu-private-demo",
                "--subject",
                "dev@customer.example",
                "--namespace",
                "team-ml",
                "--role",
                "cluster-admin",
                "--state-dir",
                str(state_dir),
            ]
        )

    # Valid reseller -> end-customer delegation dry-run emits Role + RoleBinding only (no disk write or kubeconfig).
    inv = run_cli(
        [
            "clusters",
            "access",
            "invite",
            "clu-private-demo",
            "--subject",
            "alice@endcustomer.example",
            "--namespace",
            "endcustomer-train",
            "--role",
            "developer",
            "--tier",
            "reseller_managed",
            "--child-org-id",
            "org_end_1",
            "--dry-run",
        ]
    )
    assert inv["status"] == "planned_dry_run"
    assert inv["delegation"]["staticKubeconfigExportAllowed"] is False
    assert inv["authorityMatrix"]["staticKubeconfigZipAllowed"] is False
    assert "kind: Role\n" in inv["manifestYaml"]
    assert "kind: RoleBinding\n" in inv["manifestYaml"]
    assert "ClusterRole" not in inv["manifestYaml"]

    # Explicit offline break-glass diagnostic mode still supports local ledger inspection/revocation when opted in.
    bg_inv = run_cli(
        [
            "clusters",
            "access",
            "invite",
            "clu-private-demo",
            "--subject",
            "alice@endcustomer.example",
            "--namespace",
            "endcustomer-train",
            "--role",
            "developer",
            "--tier",
            "reseller_managed",
            "--child-org-id",
            "org_end_1",
            "--offline-break-glass",
            "--state-dir",
            str(state_dir),
        ]
    )
    assert bg_inv["status"] == "planned_dry_run"
    listed = run_cli(
        ["clusters", "access", "list", "clu-private-demo", "--offline-break-glass", "--state-dir", str(state_dir)]
    )
    assert listed["count"] == 1
    del_id = listed["delegations"][0]["delegationId"]

    revoked = run_cli(
        [
            "clusters",
            "access",
            "revoke",
            "clu-private-demo",
            del_id,
            "--offline-break-glass",
            "--state-dir",
            str(state_dir),
        ]
    )
    assert revoked["status"] == "revoked"
    assert (
        run_cli(
            ["clusters", "access", "list", "clu-private-demo", "--offline-break-glass", "--state-dir", str(state_dir)]
        )["count"]
        == 0
    )

    # Grafana viewer subcommands route cleanly to cluster_observability.py
    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_1/observability/grafana/viewers":
            return httpx.Response(200, json={"viewerIds": ["usr_1"]})
        if request.method == "GET" and request.url.path == "/v1/clusters/clu_1/observability/grafana/members":
            return httpx.Response(200, json=[{"id": "usr_1", "name": "Alice"}])
        if request.method == "PUT" and request.url.path == "/v1/clusters/clu_1/observability/grafana/viewers/usr_2":
            return httpx.Response(204)
        if request.method == "DELETE" and request.url.path == "/v1/clusters/clu_1/observability/grafana/viewers/usr_2":
            return httpx.Response(204)
        return httpx.Response(404)

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1", api_key="fwk_v_1234", transport=httpx.MockTransport(handler)
    )
    try:
        assert run_cli(["clusters", "access", "viewers", "list", "clu_1"], client_override=client)["viewerIds"] == [
            "usr_1"
        ]
        assert (
            run_cli(["clusters", "access", "viewers", "grant", "clu_1", "usr_2"], client_override=client)["status"]
            == "granted"
        )
        assert (
            run_cli(["clusters", "access", "viewers", "revoke", "clu_1", "usr_2"], client_override=client)["status"]
            == "revoked"
        )
    finally:
        client.close()


def test_mkt002_canonical_isolation_drivers_aliases_and_bare_metal_ssh_guard() -> None:
    from fwdi.cli import (
        CANONICAL_MARKETPLACE_ISOLATION_DRIVERS,
        normalize_marketplace_isolation_driver,
    )

    assert CANONICAL_MARKETPLACE_ISOLATION_DRIVERS == (
        "container_rootless",
        "kata_microvm",
        "cluster_pure_node",
        "bare_metal_ssh",
    )
    assert normalize_marketplace_isolation_driver("openshell_container") == "container_rootless"
    assert normalize_marketplace_isolation_driver("container_rootless_pquota") == "container_rootless"
    assert normalize_marketplace_isolation_driver("kubevirt_vm") == "kata_microvm"
    assert normalize_marketplace_isolation_driver("kata_vm") == "kata_microvm"
    assert normalize_marketplace_isolation_driver("vcluster_private_node") == "cluster_pure_node"
    assert normalize_marketplace_isolation_driver("bare_metal_ssh") == "bare_metal_ssh"

    with pytest.raises(ValueError, match="Unsupported marketplace isolation driver"):
        normalize_marketplace_isolation_driver("gce_confidential_vm")

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_mkt002_1234",
        transport=httpx.MockTransport(lambda _req: httpx.Response(200, json={"leaseId": "lease_ok"})),
    )
    try:
        # Deprecated alias normalizes to canonical driver on the wire
        alias_preview = run_cli(
            [
                "marketplace",
                "lease",
                "srv_1",
                "--isolation-driver",
                "openshell_container",
                "--gpu-slices",
                "4",
                "--gpu-index-mask",
                "15",
            ],
            client_override=client,
        )
        assert alias_preview["proposedLease"]["isolationDriver"] == "container_rootless"

        # gce_confidential_vm fails closed
        with pytest.raises(ValueError, match="Unsupported marketplace isolation driver"):
            run_cli(
                [
                    "marketplace",
                    "lease",
                    "srv_1",
                    "--isolation-driver",
                    "gce_confidential_vm",
                    "--gpu-slices",
                    "8",
                    "--gpu-index-mask",
                    "255",
                    "--whole-host",
                ],
                client_override=client,
            )

        # bare_metal_ssh prohibited on fractional slices / non-whole-host
        with pytest.raises(ValueError, match="BARE_METAL_SSH_FRACTIONAL_SLICE_FORBIDDEN"):
            run_cli(
                [
                    "marketplace",
                    "lease",
                    "srv_1",
                    "--isolation-driver",
                    "bare_metal_ssh",
                    "--gpu-slices",
                    "4",
                    "--gpu-index-mask",
                    "15",
                ],
                client_override=client,
            )

        # bare_metal_ssh succeeds on 8-GPU whole-host with mask 255
        whole_preview = run_cli(
            [
                "marketplace",
                "lease",
                "srv_1",
                "--isolation-driver",
                "bare_metal_ssh",
                "--gpu-slices",
                "8",
                "--gpu-index-mask",
                "255",
                "--whole-host",
            ],
            client_override=client,
        )
        assert whole_preview["proposedLease"]["isolationDriver"] == "bare_metal_ssh"
        assert whole_preview["proposedLease"]["isWholeHost"] is True
    finally:
        client.close()
