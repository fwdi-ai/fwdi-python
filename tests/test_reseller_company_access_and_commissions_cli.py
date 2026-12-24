"""Unit tests for RSL-03/05/07 SDK & CLI commands (company cluster approvals, shared clusters, commissions)."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from fwdi.cli import run_cli
from fwdi.client import AsyncForwardClient, ForwardClient


def _mock_client(routes: dict[tuple[str, str], dict[str, Any]]) -> tuple[ForwardClient, list[dict[str, Any]]]:
    calls: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode()) if request.content else None
        calls.append(
            {
                "method": request.method,
                "path": request.url.path,
                "query": dict(request.url.params),
                "body": body,
                "headers": dict(request.headers),
            }
        )
        payload = routes.get((request.method, request.url.path))
        if payload is None:
            return httpx.Response(404, json={"detail": f"Unexpected {request.method} {request.url.path}"})
        return httpx.Response(200, json=payload)

    transport = httpx.MockTransport(handler)
    client = ForwardClient(
        api_key="fwk_test_key",
        base_url="https://api.test.fwdi.ai",
        grid_base_url="https://bff.test.fwdi.ai",
    )
    client._grid_client = httpx.Client(base_url="https://bff.test.fwdi.ai", transport=transport)
    return client, calls


def test_cli_company_access_approvals_shared_clusters_and_connection_info() -> None:
    client, calls = _mock_client(
        {
            ("POST", "/v1/clusters/clu_reseller_owned_01/access/approvals"): {
                "approval": {"approvalId": "appr_01", "approvedOrgId": "org_partner_customer", "accessLevel": "operate"}
            },
            ("GET", "/v1/clusters/clu_reseller_owned_01/access/approvals"): {
                "clusterId": "clu_reseller_owned_01",
                "viewerRole": "owner",
                "approvals": [{"approvalId": "appr_01", "approvedOrgId": "org_partner_customer"}],
                "count": 1,
            },
            ("POST", "/v1/clusters/clu_reseller_owned_01/access/approvals/appr_01/members"): {
                "member": {"memberGrantId": "amem_01", "userId": "usr_partner_1", "status": "ACTIVE"}
            },
            ("DELETE", "/v1/clusters/clu_reseller_owned_01/access/approvals/appr_01/members/usr_partner_1"): {
                "member": {"memberGrantId": "amem_01", "userId": "usr_partner_1", "status": "REVOKED"}
            },
            ("DELETE", "/v1/clusters/clu_reseller_owned_01/access/approvals/appr_01"): {
                "approval": {"approvalId": "appr_01", "status": "REVOKED"}
            },
            ("GET", "/v1/clusters/shared"): {
                "clusters": [
                    {"clusterId": "clu_reseller_owned_01", "ownerOrgId": "org_reseller_owner", "accessLevel": "operate"}
                ],
                "count": 1,
            },
            ("GET", "/v1/clusters/clu_reseller_owned_01/connection-info"): {
                "clusterId": "clu_reseller_owned_01",
                "ownerOrgId": "org_reseller_owner",
                "staticCredentialsIncluded": False,
                "authMode": "oikos_oidc",
            },
        }
    )

    res = run_cli(
        [
            "--output",
            "json",
            "clusters",
            "access",
            "companies",
            "approve",
            "clu_reseller_owned_01",
            "--org-id",
            "org_partner_customer",
            "--level",
            "operate",
            "--scope",
            "cluster",
            "--expires-at",
            "2027-06-01T00:00:00Z",
            "--acknowledge-shell-data-access",
        ],
        client_override=client,
    )
    assert res["approval"]["approvalId"] == "appr_01"
    assert calls[-1]["body"]["shellDataAccessAcknowledged"] is True

    listed = run_cli(
        ["--output", "json", "clusters", "access", "companies", "list", "clu_reseller_owned_01"],
        client_override=client,
    )
    assert listed["count"] == 1

    added = run_cli(
        [
            "--output",
            "json",
            "clusters",
            "access",
            "companies",
            "add-member",
            "clu_reseller_owned_01",
            "appr_01",
            "--email",
            "eng@partner.example",
            "--name",
            "Partner Eng",
        ],
        client_override=client,
    )
    assert added["member"]["status"] == "ACTIVE"

    removed = run_cli(
        [
            "--output",
            "json",
            "clusters",
            "access",
            "companies",
            "remove-member",
            "clu_reseller_owned_01",
            "appr_01",
            "usr_partner_1",
        ],
        client_override=client,
    )
    assert removed["member"]["status"] == "REVOKED"

    revoked = run_cli(
        [
            "--output",
            "json",
            "clusters",
            "access",
            "companies",
            "revoke",
            "clu_reseller_owned_01",
            "appr_01",
            "--reason",
            "done",
        ],
        client_override=client,
    )
    assert revoked["approval"]["status"] == "REVOKED"

    shared = run_cli(["--output", "json", "clusters", "shared", "--assigned-to-me"], client_override=client)
    assert shared["clusters"][0]["ownerOrgId"] == "org_reseller_owner"

    conn = run_cli(["--output", "json", "clusters", "connection-info", "clu_reseller_owned_01"], client_override=client)
    assert conn["staticCredentialsIncluded"] is False
    assert conn["authMode"] == "oikos_oidc"


def test_cli_reseller_links_reconcile_and_commissions() -> None:
    client, _ = _mock_client(
        {
            ("POST", "/v1/reseller/links"): {
                "link": {"linkId": "rlnk_01", "earningModel": "commission", "operatingRole": "hands_on"}
            },
            ("GET", "/v1/reseller/links"): {"links": [{"linkId": "rlnk_01"}], "count": 1},
            ("GET", "/v1/reseller/allocations/reconcile"): {"inSync": True, "checkedCount": 2, "driftCount": 0},
            ("GET", "/v1/reseller/commissions/statement"): {
                "resellerOrgId": "org_r",
                "referredClients": ["org_c"],
                "totals": {"accruedNet": "500.0000", "approvedPendingTransfer": "0.0000", "paid": "0.0000"},
                "entries": [],
                "payouts": [],
            },
        }
    )

    res_set = run_cli(
        [
            "--output",
            "json",
            "reseller",
            "links",
            "set",
            "--client-org-id",
            "org_c",
            "--earning-model",
            "commission",
            "--operating-role",
            "hands_on",
        ],
        client_override=client,
    )
    assert res_set["link"]["earningModel"] == "commission"

    res_ls = run_cli(["--output", "json", "reseller", "links", "list"], client_override=client)
    assert res_ls["count"] == 1

    res_rec = run_cli(["--output", "json", "reseller", "allocations", "reconcile"], client_override=client)
    assert res_rec["inSync"] is True

    res_com = run_cli(["--output", "json", "reseller", "commissions", "--currency", "USD"], client_override=client)
    assert res_com["totals"]["accruedNet"] == "500.0000"
    assert res_com["referredClients"] == ["org_c"]


@pytest.mark.asyncio
async def test_async_client_has_reseller_and_company_approval_methods() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True, "path": request.url.path})

    async_client = AsyncForwardClient(
        api_key="fwk_test_key",
        base_url="https://api.test.fwdi.ai",
        grid_base_url="https://bff.test.fwdi.ai",
    )
    async_client._grid_client = httpx.AsyncClient(
        base_url="https://bff.test.fwdi.ai",
        transport=httpx.MockTransport(handler),
    )
    try:
        res_shared = await async_client.list_shared_clusters(assigned_to_me=True)
        assert res_shared["path"] == "/v1/clusters/shared"
        res_conn = await async_client.get_cluster_connection_info("clu_1")
        assert res_conn["path"] == "/v1/clusters/clu_1/connection-info"
        res_comm = await async_client.get_reseller_commission_statement(currency="USD")
        assert res_comm["path"] == "/v1/reseller/commissions/statement"
        res_appr_ls = await async_client.list_cluster_company_approvals("clu_1", include_inactive=True)
        assert res_appr_ls["path"] == "/v1/clusters/clu_1/access/approvals"
        res_appr_gr = await async_client.grant_cluster_company_approval(
            "clu_1",
            approved_org_id="org_p",
            access_level="view",
            scope_kind="cluster",
            expires_at="2027-06-01T00:00:00Z",
        )
        assert res_appr_gr["path"] == "/v1/clusters/clu_1/access/approvals"
        res_mem = await async_client.assign_cluster_approval_member("clu_1", "appr_1", user_email="a@b.example")
        assert res_mem["path"] == "/v1/clusters/clu_1/access/approvals/appr_1/members"
        res_rm = await async_client.remove_cluster_approval_member("clu_1", "appr_1", "usr_1")
        assert res_rm["path"] == "/v1/clusters/clu_1/access/approvals/appr_1/members/usr_1"
        res_rv = await async_client.revoke_cluster_company_approval("clu_1", "appr_1", reason="done")
        assert res_rv["path"] == "/v1/clusters/clu_1/access/approvals/appr_1"
        res_lnk = await async_client.upsert_reseller_link(
            client_org_id="org_c",
            earning_model="commission",
            operating_role="hands_on",
        )
        assert res_lnk["path"] == "/v1/reseller/links"
        res_lnk_ls = await async_client.list_reseller_links(include_inactive=True)
        assert res_lnk_ls["path"] == "/v1/reseller/links"
        res_rec = await async_client.reconcile_reseller_allocations(grant_envelope="env_1")
        assert res_rec["path"] == "/v1/reseller/allocations/reconcile"
    finally:
        await async_client.aclose()


def test_cli_company_access_propagates_403_and_422_errors() -> None:
    def err_handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(422, json={"detail": {"code": "SHELL_DATA_ACCESS_ACK_REQUIRED"}})
        return httpx.Response(403, json={"detail": {"code": "OWNER_APPROVAL_REQUIRED"}})

    client = ForwardClient(
        api_key="fwk_test_key",
        base_url="https://api.test.fwdi.ai",
        grid_base_url="https://bff.test.fwdi.ai",
    )
    client._grid_client = httpx.Client(
        base_url="https://bff.test.fwdi.ai",
        transport=httpx.MockTransport(err_handler),
    )
    with pytest.raises(httpx.HTTPStatusError) as exc_422:
        run_cli(
            [
                "--output",
                "json",
                "clusters",
                "access",
                "companies",
                "approve",
                "clu_1",
                "--org-id",
                "org_p",
                "--level",
                "operate",
                "--scope",
                "cluster",
                "--expires-at",
                "2027-06-01T00:00:00Z",
            ],
            client_override=client,
        )
    assert exc_422.value.response.status_code == 422

    with pytest.raises(httpx.HTTPStatusError) as exc_403:
        run_cli(["--output", "json", "clusters", "connection-info", "clu_1"], client_override=client)
    assert exc_403.value.response.status_code == 403
