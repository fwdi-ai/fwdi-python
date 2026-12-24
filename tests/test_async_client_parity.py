"""Tests enforcing 100% AsyncForwardClient parity, async service-account auth, and auth.fwdi.ai OIDC routing."""

from __future__ import annotations

import inspect
import json
from typing import Any

import httpx
import pytest

from fwdi import (
    AsyncForwardClient,
    AsyncServiceAccountsClient,
    AsyncServiceAccountTokenProvider,
    ForwardClient,
    async_paginate_cursor,
    async_wait_for_lifecycle,
)
from fwdi.cluster_ops import (
    DEFAULT_OIKOS_OIDC_ISSUER,
    DEFAULT_OIKOS_OIDC_TEST_ISSUER,
    is_oikos_oidc_issuer,
)


def test_async_forward_client_matches_sync_public_api_100_percent() -> None:
    """Every public method and property on ForwardClient must exist on AsyncForwardClient with matching params."""
    sync_attrs = {
        name: getattr(ForwardClient, name)
        for name in dir(ForwardClient)
        if not name.startswith("_") and name != "close"
    }
    async_attrs = {
        name: getattr(AsyncForwardClient, name)
        for name in dir(AsyncForwardClient)
        if not name.startswith("_") and name != "aclose"
    }

    assert set(sync_attrs) == set(async_attrs), (
        f"Sync-only={sorted(set(sync_attrs) - set(async_attrs))}, "
        f"Async-only={sorted(set(async_attrs) - set(sync_attrs))}"
    )

    for name, sync_obj in sorted(sync_attrs.items()):
        async_obj = async_attrs[name]
        if isinstance(sync_obj, property):
            assert isinstance(async_obj, property), f"{name} is a property on ForwardClient but not AsyncForwardClient"
            continue
        assert inspect.iscoroutinefunction(async_obj), f"AsyncForwardClient.{name} must be an async def"
        sync_params = list(inspect.signature(sync_obj).parameters.keys())
        async_params = list(inspect.signature(async_obj).parameters.keys())
        assert sync_params == async_params, f"Parameter mismatch on {name}: sync={sync_params} vs async={async_params}"


def test_auth_fwdi_ai_oidc_issuer_recognition_and_defaults() -> None:
    """Canonical auth.fwdi.ai and auth.test.fwdi.ai hosts are default OIDC issuers and recognized as first-party."""
    assert DEFAULT_OIKOS_OIDC_ISSUER == "https://auth.fwdi.ai"
    assert DEFAULT_OIKOS_OIDC_TEST_ISSUER == "https://auth.test.fwdi.ai"
    for host in (
        "https://auth.fwdi.ai",
        "https://auth.test.fwdi.ai",
        "https://auth.forlex.ai",
        "https://auth.test.forlex.ai",
    ):
        assert is_oikos_oidc_issuer(host) is True, f"Expected first-party issuer recognition for {host}"
    assert is_oikos_oidc_issuer("https://accounts.google.com") is False
    assert is_oikos_oidc_issuer("https://evil.example.com") is False


@pytest.mark.asyncio
async def test_async_forward_client_audience_separated_service_account_auth_and_refresh() -> None:
    """AsyncForwardClient mints separate RS256 tokens per RFC 8707 audience and force-refreshes once on 401."""
    token_requests: list[dict[str, Any]] = []
    api_calls: list[tuple[str, str | None]] = []
    grid_calls: list[tuple[str, str | None]] = []
    token_seq = 0

    def auth_handler(request: httpx.Request) -> httpx.Response:
        nonlocal token_seq
        payload = json.loads(request.content.decode("utf-8"))
        token_requests.append(payload)
        token_seq += 1
        return httpx.Response(200, json={"access_token": f"tok-{token_seq}-{payload['resource']}", "expires_in": 900})

    def api_handler(request: httpx.Request) -> httpx.Response:
        auth = request.headers.get("Authorization")
        api_calls.append((request.url.path, auth))
        if len(api_calls) == 1:
            return httpx.Response(401, json={"code": "TOKEN_EXPIRED", "message": "Expired"})
        return httpx.Response(200, json={"data": [{"id": "fwdi/test-model"}]})

    def grid_handler(request: httpx.Request) -> httpx.Response:
        auth = request.headers.get("Authorization")
        grid_calls.append((request.url.path, auth))
        return httpx.Response(200, json={"files": [{"id": "file_1"}]})

    async with AsyncForwardClient(
        base_url="https://api.test.fwdi.ai",
        grid_base_url="https://bff.test.fwdi.ai",
        auth_url="https://auth.test.fwdi.ai",
        client_id="svc_async_test",
        client_secret="fwsa_secret_test_value",
        org_id="org_async",
        transport=httpx.MockTransport(api_handler),
        grid_transport=httpx.MockTransport(grid_handler),
        auth_transport=httpx.MockTransport(auth_handler),
    ) as client:
        assert isinstance(client._token_provider, AsyncServiceAccountTokenProvider)
        models = await client.list_models()
        files = await client.list_files()

    assert models["data"][0]["id"] == "fwdi/test-model"
    assert files["files"][0]["id"] == "file_1"
    assert len(token_requests) == 3  # api initial + api 401 refresh + grid separate audience
    assert token_requests[0]["resource"] == "https://api.test.fwdi.ai"
    assert token_requests[1]["resource"] == "https://api.test.fwdi.ai"
    assert token_requests[2]["resource"] == "https://bff.test.fwdi.ai"
    assert api_calls[0][1] == "Bearer tok-1-https://api.test.fwdi.ai"
    assert api_calls[1][1] == "Bearer tok-2-https://api.test.fwdi.ai"
    assert grid_calls[0][1] == "Bearer tok-3-https://bff.test.fwdi.ai"


@pytest.mark.asyncio
async def test_async_service_accounts_client_and_helpers() -> None:
    """AsyncServiceAccountsClient, async_paginate_cursor, and async_wait_for_lifecycle work end-to-end."""
    seen: list[tuple[str, str]] = []
    polls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal polls
        seen.append((request.method, request.url.path))
        if request.url.path == "/v1/organizations/org_1/service-accounts" and request.method == "GET":
            return httpx.Response(200, json={"service_accounts": [{"id": "svc_1"}]})
        if request.url.path == "/v1/organizations/org_1/service-accounts" and request.method == "POST":
            return httpx.Response(201, json={"service_account": {"id": "svc_2"}})
        if request.url.path == "/v1/organizations/org_1/service-accounts/svc_2/disable":
            return httpx.Response(200, json={"id": "svc_2", "status": "disabled"})
        if request.url.path == "/v1/items":
            if request.url.params.get("after") == "cur_2":
                return httpx.Response(200, json={"items": [{"id": "b"}], "hasMore": False})
            return httpx.Response(200, json={"items": [{"id": "a"}], "hasMore": True, "nextCursor": "cur_2"})
        if request.url.path == "/v1/jobs/job_1":
            polls += 1
            if polls == 1:
                return httpx.Response(200, json={"id": "job_1", "status": "running"}, headers={"X-Poll-After": "0"})
            return httpx.Response(200, json={"id": "job_1", "status": "succeeded"})
        return httpx.Response(404, json={"code": "NOT_FOUND", "message": "missing"})

    async with AsyncForwardClient(
        base_url="https://api.test.fwdi.ai",
        grid_base_url="https://bff.test.fwdi.ai",
        auth_url="https://auth.test.fwdi.ai",
        api_key="tok_owner",
        org_id="org_1",
        auth_transport=httpx.MockTransport(handler),
    ) as client:
        sa_client = client.service_accounts
        assert isinstance(sa_client, AsyncServiceAccountsClient)
        async with sa_client:
            listed = await sa_client.list()
            created = await sa_client.create(
                name="ci-bot", owner_contact="ops@example.com", scopes=["deployments:read"]
            )
            disabled = await sa_client.disable("svc_2")

    assert listed["service_accounts"][0]["id"] == "svc_1"
    assert created["service_account"]["id"] == "svc_2"
    assert disabled["status"] == "disabled"
    assert ("POST", "/v1/organizations/org_1/service-accounts/svc_2/disable") in seen

    async with httpx.AsyncClient(base_url="https://bff.test.fwdi.ai", transport=httpx.MockTransport(handler)) as http:
        items, pages = await async_paginate_cursor(http, "/v1/items", items_key="items")
        assert [it["id"] for it in items] == ["a", "b"]
        assert pages == 2

        final_job, poll_count = await async_wait_for_lifecycle(
            http, "/v1/jobs/job_1", terminal_states=("succeeded", "failed")
        )
        assert final_job["status"] == "succeeded"
        assert poll_count == 2
