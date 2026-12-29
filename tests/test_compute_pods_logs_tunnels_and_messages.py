"""Tests for Compute Pod logs, tunnels, SSH field aliases, and Anthropic /v1/messages SDK helpers."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from fwdi import AsyncForwardClient, ComputePodLogsResponse, ComputePodSshToken, ForwardClient


def test_ssh_token_accepts_canonical_openapi_and_legacy_aliases() -> None:
    tok = ComputePodSshToken.model_validate(
        {
            "podId": "cpod_1",
            "sshHost": "203.0.113.10",
            "sshPort": 22011,
            "sshUser": "root",
            "certificatePem": "ssh-ed25519-cert-v01@openssh.com AAAA...",
            "allowedCidrs": ["203.0.113.7/32"],
        }
    )
    assert tok.host == "203.0.113.10"
    assert tok.port == 22011
    assert tok.username == "root"
    assert tok.certificate == "ssh-ed25519-cert-v01@openssh.com AAAA..."


def test_sync_compute_pods_logs_tunnels_and_messages() -> None:
    seen: list[tuple[str, str, dict[str, Any] | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode()) if request.content else None
        seen.append((request.method, str(request.url.path), body))
        if request.url.path == "/v1/compute/pods/cpod_abc/logs":
            assert request.url.params.get("tailLines") == "50"
            return httpx.Response(
                200,
                json={
                    "podId": "cpod_abc",
                    "container": "workload",
                    "tailLines": 50,
                    "logs": "ok\n",
                    "truncated": False,
                },
            )
        if request.url.path == "/v1/compute/pods/cpod_abc/tunnels" and request.method == "GET":
            return httpx.Response(200, json={"tunnels": [{"id": "tun_1", "containerPort": 8000}]})
        if request.url.path == "/v1/compute/pods/cpod_abc/tunnels" and request.method == "POST":
            return httpx.Response(200, json={"id": "tun_2", "containerPort": 5432, "protocol": "tcp"})
        if request.url.path == "/v1/messages":
            return httpx.Response(200, json={"id": "msg_1", "type": "message", "role": "assistant", "content": []})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    client = ForwardClient(
        api_key="fwdi_test_key", base_url="https://api.test.fwdi.ai", grid_base_url="https://bff.test.fwdi.ai"
    )
    client._client = httpx.Client(base_url="https://api.test.fwdi.ai", transport=transport)
    client._grid_client = httpx.Client(base_url="https://bff.test.fwdi.ai", transport=transport)

    logs = client.compute_pods.logs("cpod_abc", tail_lines=50)
    assert isinstance(logs, ComputePodLogsResponse)
    assert logs.logs == "ok\n"

    tunnels = client.compute_pods.list_tunnels("cpod_abc")
    assert tunnels["tunnels"][0]["id"] == "tun_1"

    with pytest.raises(ValueError, match="allowedCidrs"):
        client.compute_pods.create_tunnel("cpod_abc", container_port=5432, protocol="tcp")

    created = client.compute_pods.create_tunnel(
        "cpod_abc",
        container_port=5432,
        protocol="tcp",
        allowed_cidrs=["203.0.113.7/32"],
    )
    assert created["id"] == "tun_2"

    msg = client.messages(model="grid-auto", max_tokens=64, messages=[{"role": "user", "content": "hi"}])
    assert msg["type"] == "message"
    assert (
        "POST",
        "/v1/messages",
        {"model": "grid-auto", "max_tokens": 64, "messages": [{"role": "user", "content": "hi"}]},
    ) in seen


@pytest.mark.asyncio
async def test_async_compute_pods_logs_tunnels_and_messages() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/compute/pods/cpod_async/logs":
            return httpx.Response(200, json={"podId": "cpod_async", "logs": "async ok\n", "tailLines": 100})
        if request.url.path == "/v1/compute/pods/cpod_async/tunnels":
            return httpx.Response(200, json={"tunnels": []})
        if request.url.path == "/v1/messages":
            return httpx.Response(200, json={"id": "msg_async", "type": "message"})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    client = AsyncForwardClient(
        api_key="fwdi_test_key",
        base_url="https://api.test.fwdi.ai",
        grid_base_url="https://bff.test.fwdi.ai",
    )
    client._client = httpx.AsyncClient(base_url="https://api.test.fwdi.ai", transport=transport)
    client._grid_client = httpx.AsyncClient(base_url="https://bff.test.fwdi.ai", transport=transport)

    logs = await client.compute_pods.logs("cpod_async", tail_lines=100)
    assert logs.logs == "async ok\n"
    tunnels = await client.compute_pods.list_tunnels("cpod_async")
    assert tunnels == {"tunnels": []}
    msg = await client.messages(model="grid-auto", max_tokens=32, messages=[{"role": "user", "content": "hi"}])
    assert msg["id"] == "msg_async"
