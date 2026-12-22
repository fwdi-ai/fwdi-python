"""End-to-end tests for FCLI-25 / ENG-9760 Dedicated AI Cluster Day-2 Maintenance & Implementation Pack (v0.8.0)."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from pathlib import Path

import httpx
import pytest

import fwdi.cluster_ops as cluster_ops_mod
from fwdi import AsyncForwardClient, ForwardClient, LocalForwardServer, run_cli

_SYNTHETIC_EXCLUDED_CLUSTER = "sov-synthetic-cluster-01"
_SYNTHETIC_EXCLUDED_ACCOUNT = "000111222333"
_SAMPLE_PUBKEY_1 = (
    "ssh-ed25519 "
    + base64.b64encode(b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00 " + b"\x11" * 32).decode("ascii")
    + " ops1@example.com"
)
_SAMPLE_PUBKEY_2 = (
    "ssh-ed25519 "
    + base64.b64encode(b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00 " + b"\x22" * 32).decode("ascii")
    + " ops2@example.com"
)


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


def test_fcli25_all_cluster_day2_cli_commands_end_to_end(tmp_path: Path) -> None:
    """Exercise every v0.8.0 Dedicated AI Cluster Day-2 CLI command against LocalForwardServer."""
    with LocalForwardServer() as srv:
        with _make_client(srv, token=srv.org_a_owner_key, org_id=srv.org_a_id) as owner:
            cid = "clu_local_a_01"

            # 1. Storage availability & Lustre online resize
            avail = run_cli(
                ["clusters", "storage", "availability", "--region", "us-central1", "--gpu", "b200"],
                client_override=owner,
            )
            assert avail["lustreEnabled"] is True
            assert isinstance(avail["regionalCells"], list) and len(avail["regionalCells"]) >= 1
            assert "dedicated_spine_lustre" in avail["tiers"]

            resized = run_cli(
                [
                    "clusters",
                    "storage",
                    "lustre-resize",
                    cid,
                    "--capacity-gib",
                    "10240",
                    "--tier-mbps",
                    "250",
                ],
                client_override=owner,
            )
            assert resized["lustre"]["capacityGib"] == 10240
            assert resized["lustre"]["tierMbpsPerTib"] == 250

            # 2. SSH keys set, add, inspect (backward-compatible `clusters ssh`), and disable
            keys_file = tmp_path / "authorized_keys.pub"
            keys_file.write_text(f"# team keys\n{_SAMPLE_PUBKEY_1}\n", encoding="utf-8")
            ssh_set = run_cli(
                ["clusters", "ssh-keys", "set", cid, "--keys-file", str(keys_file)],
                client_override=owner,
            )
            assert ssh_set["enabled"] is True
            assert ssh_set["keyCount"] == 1

            ssh_add = run_cli(
                ["clusters", "ssh-keys", "add", cid, "--key", _SAMPLE_PUBKEY_2],
                client_override=owner,
            )
            assert ssh_add["keyCount"] == 2

            ssh_status = run_cli(["clusters", "ssh", cid], client_override=owner)
            assert ssh_status["keyCount"] == 2

            ssh_off = run_cli(["clusters", "ssh-keys", "set", cid, "--disable"], client_override=owner)
            assert ssh_off["enabled"] is False
            assert ssh_off["keyCount"] == 0

            # 3. Node remote access posture & Level-2 reimage downgrade completion
            na_up = run_cli(
                [
                    "clusters",
                    "node-access",
                    "update",
                    cid,
                    "--remote-access",
                    "true",
                    "--node-admin",
                    "true",
                    "--acknowledge-risk",
                    "--cidr",
                    "198.51.100.0/24",
                ],
                client_override=owner,
            )
            assert na_up["nodeAccessLevel"] == "customer_node_admin"
            assert na_up["requiresReimageOnRelease"] is True

            erase_file = tmp_path / "erase.json"
            erase_file.write_text(json.dumps({"nvmeCryptographicErase": True, "attestedBy": "ops"}), encoding="utf-8")
            na_re = run_cli(
                [
                    "clusters",
                    "node-access",
                    "reimage-complete",
                    cid,
                    "--workflow-id",
                    "wf_reimage_01",
                    "--hardware-erase-file",
                    str(erase_file),
                ],
                client_override=owner,
            )
            assert na_re["nodeAccessLevel"] == "managed_no_ssh"
            assert na_re["nodeRemoteAccessEnabled"] is False
            assert na_re["nodeRemoteAccessAuthorizedCidrs"] == []
            assert na_re["lastReimageWorkflowId"] == "wf_reimage_01"

            # 4. Private connectivity (PrivateLink / PSC) CRUD + verify
            pl_created = run_cli(
                [
                    "clusters",
                    "private-links",
                    "create",
                    cid,
                    "--type",
                    "aws_privatelink",
                    "--account-id",
                    "123456789012",
                    "--vpc",
                    "vpc-0123456789abcdef0",
                    "--region",
                    "us-east-1",
                    "--principal",
                    "arn:aws:iam::123456789012:root",
                ],
                client_override=owner,
            )
            link_id = pl_created["id"]
            assert pl_created["status"] == "PROVISIONED"

            pl_listed = run_cli(["clusters", "private-links", "list", cid], client_override=owner)
            assert any(item["id"] == link_id for item in pl_listed["privateLinks"])

            pl_verified = run_cli(["clusters", "private-links", "verify", cid, link_id], client_override=owner)
            assert pl_verified["verified"] is True

            pl_deleted = run_cli(["clusters", "private-links", "delete", cid, link_id], client_override=owner)
            assert pl_deleted["deleted"] is True

            # 5. External S3 / GCS / R2 bucket mounts CRUD + verify
            mnt_created = run_cli(
                [
                    "clusters",
                    "s3-mounts",
                    "create",
                    cid,
                    "--name",
                    "datasets",
                    "--bucket",
                    "example-training-data",
                    "--provider",
                    "aws_s3",
                    "--region",
                    "us-east-1",
                    "--read-write",
                ],
                client_override=owner,
            )
            mount_id = mnt_created["id"]
            assert mnt_created["readOnly"] is False

            mnt_listed = run_cli(["clusters", "s3-mounts", "list", cid], client_override=owner)
            assert any(m["id"] == mount_id for m in mnt_listed["mounts"])

            mnt_verified = run_cli(["clusters", "s3-mounts", "verify", cid, mount_id], client_override=owner)
            assert mnt_verified["verified"] is True

            mnt_deleted = run_cli(["clusters", "s3-mounts", "delete", cid, mount_id], client_override=owner)
            assert mnt_deleted["deleted"] is True

            # 6. GPU node-pool convergence & compute node scaling
            conv = run_cli(
                [
                    "clusters",
                    "upgrade",
                    "converge-gpu-nodes",
                    cid,
                    "--disruption-mode",
                    "hitless_inference_blue_green",
                    "--soak-seconds",
                    "120",
                    "--confirm",
                ],
                client_override=owner,
            )
            assert conv["status"] == "SUCCEEDED"
            assert conv["disruptionMode"] == "hitless_inference_blue_green"

            cn = run_cli(
                [
                    "clusters",
                    "compute-nodes",
                    "update",
                    cid,
                    "--cpu-nodes",
                    "8",
                    "--capacity-type",
                    "on_demand",
                    "--simulated-accelerator",
                    "b200",
                    "--confirm",
                ],
                client_override=owner,
            )
            assert cn["computeNodes"]["cpuComputeNodes"] == 8
            assert cn["computeNodes"]["capacityType"] == "on_demand"

            # 7. Self-heal, SLA dry-run reconciliation, wire remittance & Grafana exposure
            heal = run_cli(
                [
                    "clusters",
                    "self-heal",
                    cid,
                    "--faulted-unit-id",
                    "gpu-node-07",
                    "--fault-trigger",
                    "DCGM_FI_DEV_XID_ERRORS=79",
                    "--confirm",
                ],
                client_override=owner,
            )
            assert heal["status"] == "SELF_HEALED"
            assert heal["faultedUnitId"] == "gpu-node-07"

            sla_rec = run_cli(
                ["clusters", "sla-reconcile", cid, "--environment", "test", "--escalation-threshold-seconds", "300"],
                client_override=owner,
            )
            assert sla_rec["drifted"] is False
            assert sla_rec["environment"] == "test"

            rem = run_cli(
                [
                    "clusters",
                    "remittance",
                    "submit",
                    cid,
                    "--wire-ref",
                    "FEDWIRE-20261222-0001",
                    "--bank-name",
                    "Example Treasury Bank",
                    "--amount-usd",
                    "25000.0",
                ],
                client_override=owner,
            )
            assert rem["status"] == "PREPAYMENT_VERIFICATION_PENDING"
            assert rem["canStageControlPlane"] is True

            graf_before = run_cli(["clusters", "grafana", "get", cid], client_override=owner)
            assert graf_before["publicGrafana"] is False

            graf_after = run_cli(["clusters", "grafana", "set", cid, "--public", "true"], client_override=owner)
            assert graf_after["publicGrafana"] is True
            assert graf_after["status"] == "ready"

            # 8. Hardware faults, drain approval & remediation policy via LocalForwardServer
            faults = run_cli(["clusters", "hardware-faults", cid], client_override=owner)
            assert faults["count"] == 1
            inc_id = faults["incidents"][0]["incidentId"]
            approved = run_cli(
                ["clusters", "approve-drain", cid, inc_id, "--boot-id", "boot_local_01", "--reason", "drained"],
                client_override=owner,
            )
            assert approved["status"] == "drain_approved"

            rp = run_cli(
                ["clusters", "remediation-policy", cid, "--mode", "quarantine_and_idle_reboot"],
                client_override=owner,
            )
            assert rp["mode"] == "quarantine_and_idle_reboot"

            # 9. Generation swap, manifests, and cluster decommission (on a freshly created cluster)
            created = run_cli(
                [
                    "clusters",
                    "create",
                    "--name",
                    "day2-swap-demo",
                    "--gpu",
                    "h200",
                    "--gpus",
                    "8",
                    "--term-months",
                    "0",
                ],
                client_override=owner,
            )
            new_cid = created["id"]
            swapped = run_cli(
                [
                    "clusters",
                    "swap-generation",
                    new_cid,
                    "--target-accelerator",
                    "b200",
                    "--target-xpus",
                    "16",
                    "--confirm",
                ],
                client_override=owner,
            )
            assert swapped["acceleratorType"] == "b200"
            assert swapped["requestedXpus"] == 16

            manifests = run_cli(["clusters", "manifests", new_cid], client_override=owner)
            assert manifests["clusterId"] == new_cid
            assert len(manifests["manifests"]) >= 1

            deleted = run_cli(["clusters", "delete", new_cid, "--confirm"], client_override=owner)
            assert deleted["status"] == "DEALLOCATED"


def test_fcli25_async_sdk_full_parity() -> None:
    """Verify every v0.8.0 Day-2 cluster method works on AsyncForwardClient."""
    with LocalForwardServer() as srv:

        async def _exercise() -> None:
            async with _make_async_client(srv, token=srv.org_a_owner_key, org_id=srv.org_a_id) as client:
                cid = "clu_local_a_01"
                avail = await client.get_cluster_storage_availability(region="us-central1", accelerator_type="b200")
                assert avail["lustreEnabled"] is True

                kset = await client.set_cluster_ssh_keys(cid, [_SAMPLE_PUBKEY_1])
                assert kset["keyCount"] == 1
                kadd = await client.add_cluster_ssh_key(cid, _SAMPLE_PUBKEY_2)
                assert kadd["keyCount"] == 2

                na = await client.update_cluster_node_access(
                    cid,
                    node_remote_access_enabled=True,
                    node_admin_enabled=True,
                    node_admin_risk_acknowledged=True,
                    authorized_cidrs=["203.0.113.0/24"],
                )
                assert na["nodeAccessLevel"] == "customer_node_admin"

                reim = await client.complete_cluster_node_access_reimage(
                    cid,
                    workflow_id="wf_async_reimage",
                    hardware_erase_evidence={"nvmeSecureErase": True},
                )
                assert reim["nodeAccessLevel"] == "managed_no_ssh"

                pl = await client.create_cluster_private_link(
                    cid,
                    connectivity_type="gcp_psc",
                    customer_cloud_account_id="example-gcp-proj",
                    customer_vpc_or_network="projects/example-gcp-proj/global/networks/default",
                    customer_region="us-central1",
                )
                assert len((await client.list_cluster_private_links(cid))["privateLinks"]) == 1
                assert (await client.verify_cluster_private_link(cid, pl["id"]))["verified"] is True
                assert (await client.delete_cluster_private_link(cid, pl["id"]))["deleted"] is True

                mnt = await client.create_cluster_s3_mount(
                    cid,
                    mount_name="checkpoints",
                    bucket_name="example-ckpt-bucket",
                    provider_type="gcs_s3_hmac",
                )
                assert len((await client.list_cluster_s3_mounts(cid))["mounts"]) == 1
                assert (await client.verify_cluster_s3_mount(cid, mnt["id"]))["verified"] is True
                assert (await client.delete_cluster_s3_mount(cid, mnt["id"]))["deleted"] is True

                lus = await client.resize_cluster_lustre(cid, new_capacity_gib=4096, requested_tier_mbps_per_tib=500)
                assert lus["lustre"]["capacityGib"] == 4096

                conv = await client.converge_cluster_gpu_nodes(cid, soak_duration_seconds=300)
                assert conv["status"] == "SUCCEEDED"

                cn = await client.assign_cluster_compute_nodes(cid, {"cpuComputeNodes": 6, "capacityType": "spot"})
                assert cn["computeNodes"]["cpuComputeNodes"] == 6

                heal = await client.trigger_cluster_self_heal(cid, faulted_unit_id="gpu-02")
                assert heal["status"] == "SELF_HEALED"

                rec = await client.reconcile_cluster_contract_delivery(cid, {"environment": "test"})
                assert rec["drifted"] is False

                rem = await client.submit_cluster_remittance_advice(cid, bank_wire_reference="SWIFT-2026-ASYNC")
                assert rem["canStageControlPlane"] is True

                g1 = await client.get_cluster_grafana_observability(cid)
                assert g1["publicGrafana"] is False
                g2 = await client.update_cluster_grafana_observability(cid, public_grafana=True)
                assert g2["publicGrafana"] is True

                man = await client.get_cluster_manifests(cid)
                assert man["clusterId"] == cid

                created = await client.create_cluster(
                    {"name": "async-del", "acceleratorType": "h200", "xpuCount": 4, "termMonths": 0}
                )
                sw = await client.swap_cluster_generation(created["id"], target_accelerator="b200", target_xpu_count=8)
                assert sw["acceleratorType"] == "b200"
                dl = await client.delete_cluster(created["id"])
                assert dl["status"] == "DEALLOCATED"

        asyncio.run(_exercise())


def test_fcli25_two_org_isolation_and_member_rbac_fail_closed() -> None:
    """Verify Org B gets 404 on Org A clusters and Org A member gets 403 on cluster admin mutations."""
    with LocalForwardServer() as srv:
        with (
            _make_client(srv, token=srv.org_b_owner_key, org_id=srv.org_b_id) as org_b,
            _make_client(srv, token=srv.org_a_member_key, org_id=srv.org_a_id) as member_a,
        ):
            target = "clu_local_a_01"

            # Cross-org isolation: Org B must receive 404 across all cluster Day-2 endpoints
            for call in (
                lambda: org_b.list_cluster_private_links(target),
                lambda: org_b.list_cluster_s3_mounts(target),
                lambda: org_b.set_cluster_ssh_keys(target, [_SAMPLE_PUBKEY_1]),
                lambda: org_b.update_cluster_node_access(target, node_remote_access_enabled=True),
                lambda: org_b.resize_cluster_lustre(target, new_capacity_gib=1024),
                lambda: org_b.converge_cluster_gpu_nodes(target),
                lambda: org_b.trigger_cluster_self_heal(target),
                lambda: org_b.reconcile_cluster_contract_delivery(target),
                lambda: org_b.update_cluster_grafana_observability(target, public_grafana=True),
                lambda: org_b.get_cluster_manifests(target),
                lambda: org_b.delete_cluster(target),
            ):
                with pytest.raises(httpx.HTTPStatusError) as exc_info:
                    call()
                assert exc_info.value.response.status_code == 404

            # Member RBAC: read-only succeeds, admin mutations fail closed with 403
            assert member_a.list_cluster_private_links(target)["privateLinks"] == []
            assert member_a.list_cluster_s3_mounts(target)["mounts"] == []
            assert member_a.get_cluster_manifests(target)["clusterId"] == target

            for admin_call in (
                lambda: member_a.set_cluster_ssh_keys(target, [_SAMPLE_PUBKEY_2]),
                lambda: member_a.update_cluster_node_access(target, node_remote_access_enabled=True),
                lambda: member_a.create_cluster_private_link(
                    target, customer_cloud_account_id="123456789012", customer_vpc_or_network="vpc-01234567"
                ),
                lambda: member_a.create_cluster_s3_mount(target, mount_name="ds", bucket_name="example-bucket"),
                lambda: member_a.resize_cluster_lustre(target, new_capacity_gib=1024),
                lambda: member_a.converge_cluster_gpu_nodes(target),
                lambda: member_a.trigger_cluster_self_heal(target),
                lambda: member_a.update_cluster_grafana_observability(target, public_grafana=True),
                lambda: member_a.swap_cluster_generation(target, target_accelerator="b200"),
                lambda: member_a.delete_cluster(target),
            ):
                with pytest.raises(httpx.HTTPStatusError) as exc_info:
                    admin_call()
                assert exc_info.value.response.status_code == 403


def test_fcli25_fail_closed_validation_and_sovereign_account_exclusion(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Confirm dangerous CLI mutations require --confirm and sovereign accounts/clusters are blocked locally."""
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(f"{request.method} {request.url.path}")
        return httpx.Response(200, json={"ok": True})

    synthetic_hashes: dict[int, frozenset[str]] = {
        len(_SYNTHETIC_EXCLUDED_CLUSTER): frozenset(
            {hashlib.sha256(_SYNTHETIC_EXCLUDED_CLUSTER.encode("utf-8")).hexdigest()}
        ),
        len(_SYNTHETIC_EXCLUDED_ACCOUNT): frozenset(
            {hashlib.sha256(_SYNTHETIC_EXCLUDED_ACCOUNT.encode("utf-8")).hexdigest()}
        ),
    }
    monkeypatch.setattr(cluster_ops_mod, "_EXCLUDED_SOVEREIGN_TOKEN_SHA256", synthetic_hashes)

    with ForwardClient(
        base_url="https://api.fwdi.ai",
        grid_base_url="https://bff.fwdi.ai",
        api_key="unit-test-day2-cred",
        transport=httpx.MockTransport(handler),
    ) as client:
        # Sovereign account/cluster exclusion before any network request
        for excluded in (_SYNTHETIC_EXCLUDED_CLUSTER, _SYNTHETIC_EXCLUDED_ACCOUNT):
            with pytest.raises(ValueError, match="SOVEREIGN_ACCOUNT_EXCLUDED"):
                client.set_cluster_ssh_keys(excluded, [])
            with pytest.raises(ValueError, match="SOVEREIGN_ACCOUNT_EXCLUDED"):
                client.delete_cluster(excluded)
            with pytest.raises(ValueError, match="SOVEREIGN_ACCOUNT_EXCLUDED"):
                client.create_cluster_private_link(
                    "clu_normal_01",
                    customer_cloud_account_id=excluded,
                    customer_vpc_or_network="vpc-01234567",
                )

        # SDK update_cluster_node_access requires explicit node_remote_access_enabled (cannot silently disable)
        with pytest.raises(TypeError):
            client.update_cluster_node_access("clu_01", authorized_cidrs=["198.51.100.0/24"])  # type: ignore[call-arg]

        # Confirmation gates fail closed without sending network traffic
        with pytest.raises(ValueError, match="GPU_CONVERGENCE_CONFIRMATION_REQUIRED"):
            run_cli(["clusters", "upgrade", "converge-gpu-nodes", "clu_01"], client_override=client)
        with pytest.raises(ValueError, match="SELF_HEAL_CONFIRMATION_REQUIRED"):
            run_cli(["clusters", "self-heal", "clu_01"], client_override=client)
        with pytest.raises(ValueError, match="SWAP_GENERATION_CONFIRMATION_REQUIRED"):
            run_cli(["clusters", "swap-generation", "clu_01", "--target-accelerator", "b200"], client_override=client)
        with pytest.raises(ValueError, match="CLUSTER_DELETE_CONFIRMATION_REQUIRED"):
            run_cli(["clusters", "delete", "clu_01"], client_override=client)
        with pytest.raises(ValueError, match="COMPUTE_NODES_CONFIRMATION_REQUIRED"):
            run_cli(["clusters", "compute-nodes", "update", "clu_01", "--cpu-nodes", "4"], client_override=client)

        # Node admin without explicit risk acknowledgement or remote access fails closed
        with pytest.raises(ValueError, match="NODE_ADMIN_RISK_ACK_REQUIRED"):
            client.update_cluster_node_access("clu_01", node_remote_access_enabled=True, node_admin_enabled=True)
        with pytest.raises(ValueError, match="NODE_ADMIN_REQUIRES_REMOTE_ACCESS"):
            client.update_cluster_node_access(
                "clu_01",
                node_remote_access_enabled=False,
                node_admin_enabled=True,
                node_admin_risk_acknowledged=True,
            )

        # Malformed CIDR fails closed before HTTP dispatch
        with pytest.raises(ValueError, match="INVALID_NODE_ACCESS_CIDR"):
            client.update_cluster_node_access(
                "clu_01", node_remote_access_enabled=True, authorized_cidrs=["not-a-cidr/99"]
            )

        # SSH private keys & malformed keys fail closed before HTTP dispatch
        pem_priv = "-----BEGIN OPENSSH " + "PRIVATE KEY-----\nb3BlbnNzaC1rZXktdjE=\n-----END OPENSSH PRIVATE KEY-----"
        with pytest.raises(ValueError, match="SSH_PRIVATE_KEY_REJECTED"):
            client.add_cluster_ssh_key("clu_01", pem_priv)
        with pytest.raises(ValueError, match="INVALID_SSH_PUBLIC_KEY"):
            client.add_cluster_ssh_key("clu_01", "not-a-valid-key-type short")

        # S3 mount auth-mode mismatches fail closed
        with pytest.raises(ValueError, match="S3_MOUNT_AUTH_MISMATCH"):
            client.create_cluster_s3_mount(
                "clu_01",
                mount_name="ds",
                bucket_name="example-bucket",
                auth_mode="aws_iam_role_sts",
                kms_secret_ref="kms/secret/ref",
            )
        with pytest.raises(ValueError, match="S3_MOUNT_KMS_SECRET_REQUIRED"):
            client.create_cluster_s3_mount(
                "clu_01",
                mount_name="ds",
                bucket_name="example-bucket",
                auth_mode="kms_secret_ref",
            )

        # SSH key conflict and Lustre minimum GiB guard
        with pytest.raises(ValueError, match="SSH_KEYS_CONFLICT"):
            run_cli(
                ["clusters", "ssh-keys", "set", "clu_01", "--disable", "--key", _SAMPLE_PUBKEY_1],
                client_override=client,
            )
        with pytest.raises(ValueError, match="INVALID_LUSTRE_CAPACITY_GIB"):
            client.resize_cluster_lustre("clu_01", new_capacity_gib=100)

        # Path traversal rejection
        with pytest.raises(ValueError, match="INVALID_CLUSTER_ID"):
            client.get_cluster_manifests("../escape")

    assert seen == []


def test_fcli25_codex_regressions_privkey_file_required_remote_access_204_delete_and_405(tmp_path: Path) -> None:
    """Regression suite covering Codex P1/P2 findings: private-key files, required --remote-access, 204 DELETE, 405."""
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(f"{request.method} {request.url.path}")
        if request.method == "DELETE":
            return httpx.Response(204)
        return httpx.Response(200, json={"ok": True})

    priv_file = tmp_path / "id_ed25519"
    priv_file.write_text(
        "-----BEGIN OPENSSH " + "PRIVATE KEY-----\nb3BlbnNzaC1rZXktdjE=\n-----END OPENSSH PRIVATE KEY-----\n",
        encoding="utf-8",
    )

    with ForwardClient(
        base_url="https://api.fwdi.ai",
        grid_base_url="https://bff.fwdi.ai",
        api_key="unit-test-reg-cred",
        transport=httpx.MockTransport(handler),
    ) as client:
        # 1. Private key files rejected BEFORE sending any HTTP call
        with pytest.raises(ValueError, match="SSH_PRIVATE_KEY_REJECTED"):
            run_cli(["clusters", "ssh-keys", "set", "clu_01", "--keys-file", str(priv_file)], client_override=client)
        with pytest.raises(ValueError, match="SSH_PRIVATE_KEY_REJECTED"):
            run_cli(["clusters", "ssh-keys", "add", "clu_01", "--key-file", str(priv_file)], client_override=client)

        # 2. CIDR-only `node-access update` without explicit `--remote-access` rejected by CLI parser (no silent wipe)
        with pytest.raises(SystemExit):
            run_cli(
                ["clusters", "node-access", "update", "clu_01", "--cidr", "198.51.100.0/24"], client_override=client
            )
        assert seen == []

        # 3. Empty HTTP 204 DELETE responses handled cleanly
        assert client.delete_cluster_private_link("clu_01", "pl_01")["deleted"] is True
        assert client.delete_cluster_s3_mount("clu_01", "mnt_01")["deleted"] is True
        assert client.delete_cluster("clu_01")["status"] == "DEALLOCATED"

    # 4. LocalForwardServer returns 405 (never IndexError) on unsupported collection methods & preserves compute-nodes
    with LocalForwardServer() as srv:
        headers = {"Authorization": f"Bearer {srv.org_a_owner_key}", "X-Organization-Id": srv.org_a_id}
        r_pl = httpx.delete(f"{srv.base_url}/v1/clusters/clu_local_a_01/private-links", headers=headers)
        assert r_pl.status_code == 405
        r_s3 = httpx.delete(f"{srv.base_url}/v1/clusters/clu_local_a_01/storage/s3-mounts", headers=headers)
        assert r_s3.status_code == 405

        with _make_client(srv, token=srv.org_a_owner_key, org_id=srv.org_a_id) as owner:
            first = owner.assign_cluster_compute_nodes(
                "clu_local_a_01",
                {"cpuComputeNodes": 8, "cpuArchitecture": "arm64", "cpuMachineType": "c4a-highcpu-16"},
            )
            assert first["computeNodes"]["cpuArchitecture"] == "arm64"
            second = owner.assign_cluster_compute_nodes("clu_local_a_01", {"physicalGpuSpotNodes": 2})
            assert second["computeNodes"]["cpuArchitecture"] == "arm64"
            assert second["computeNodes"]["cpuComputeNodes"] == 8
            assert second["computeNodes"]["physicalGpuSpotNodes"] == 2
