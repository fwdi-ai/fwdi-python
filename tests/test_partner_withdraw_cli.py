"""Unit tests for partner node withdrawal/deregistration (ENG-9122 / CMP-10 / ENG-9319)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from fwdi import (
    CUSTOMER_WORKFLOW_INVENTORY,
    AsyncForwardClient,
    CLIExitCode,
    ForwardClient,
    cli_main,
    run_cli,
    verify_docs_parity,
)
from fwdi.cli import _resolve_client, build_parser

INVALID_NODE_IDS: tuple[str, ...] = (
    "",
    "   ",
    "\t\n",
    " pn_1",
    "pn_1 ",
    "pn 1",
    ".",
    "..",
    "../other",
    "pn_1/../other",
    "pn_1/heartbeat",
    "/pn_1",
    "pn_1\\other",
    "pn_1?force=true",
    "pn_1#fragment",
    "%2e%2e",
    "pn_1%2fother",
    "pn_1\r\nX-Injected: 1",
    "pn_1\x00",
    "-pn_1",
    "a" * 257,
)


def test_sync_client_withdraw_partner_node_json_and_204_and_url_encoding() -> None:
    grid_requests: list[tuple[str, str, bytes]] = []
    api_requests: list[str] = []

    def api_handler(request: httpx.Request) -> httpx.Response:
        api_requests.append(request.url.path)
        return httpx.Response(500)

    def grid_handler(request: httpx.Request) -> httpx.Response:
        grid_requests.append((request.method, request.url.path, request.url.raw_path))
        if request.method == "DELETE" and request.url.raw_path == b"/v1/exchange/partner-nodes/pnode_01":
            return httpx.Response(
                200,
                json={
                    "id": "pnode_01",
                    "status": "withdrawn",
                    "deregisteredAt": "2026-12-19T12:00:00Z",
                },
            )
        if request.method == "DELETE" and request.url.raw_path == b"/v1/exchange/partner-nodes/pnode_no_content":
            return httpx.Response(204)
        if request.method == "DELETE" and request.url.raw_path == b"/v1/exchange/partner-nodes/pnode%3Aus-east%3A01":
            return httpx.Response(200, json={"id": "pnode:us-east:01", "status": "withdrawn"})
        if request.method == "DELETE" and request.url.raw_path == b"/v1/exchange/partner-nodes/pnode%2Brack1%40dc2":
            return httpx.Response(200, json={"id": "pnode+rack1@dc2", "status": "withdrawn"})
        return httpx.Response(404, json={"detail": "Partner node not found"})

    with ForwardClient(
        base_url="https://api.fwdi.ai",
        grid_base_url="https://bff.fwdi.ai",
        api_key="fwk_partner_sync_test_1234",
        org_id="org_partner_a",
        transport=httpx.MockTransport(api_handler),
        grid_transport=httpx.MockTransport(grid_handler),
    ) as client:
        res_200 = client.withdraw_partner_node("pnode_01")
        assert res_200 == {
            "id": "pnode_01",
            "status": "withdrawn",
            "deregisteredAt": "2026-12-19T12:00:00Z",
        }

        res_204 = client.withdraw_partner_node("pnode_no_content")
        assert res_204 == {"id": "pnode_no_content", "status": "withdrawn"}

        res_colon = client.withdraw_partner_node("pnode:us-east:01")
        assert res_colon == {"id": "pnode:us-east:01", "status": "withdrawn"}

        res_plus_at = client.withdraw_partner_node("pnode+rack1@dc2")
        assert res_plus_at == {"id": "pnode+rack1@dc2", "status": "withdrawn"}

    assert api_requests == []
    assert [raw for _m, _p, raw in grid_requests] == [
        b"/v1/exchange/partner-nodes/pnode_01",
        b"/v1/exchange/partner-nodes/pnode_no_content",
        b"/v1/exchange/partner-nodes/pnode%3Aus-east%3A01",
        b"/v1/exchange/partner-nodes/pnode%2Brack1%40dc2",
    ]
    assert all(method == "DELETE" for method, _p, _raw in grid_requests)


def test_async_client_withdraw_partner_node_json_and_204_and_url_encoding() -> None:
    grid_requests: list[tuple[str, bytes]] = []
    api_requests: list[str] = []

    def api_handler(request: httpx.Request) -> httpx.Response:
        api_requests.append(request.url.path)
        return httpx.Response(500)

    def grid_handler(request: httpx.Request) -> httpx.Response:
        grid_requests.append((request.method, request.url.raw_path))
        if request.method == "DELETE" and request.url.raw_path == b"/v1/exchange/partner-nodes/pnode_async_01":
            return httpx.Response(200, json={"id": "pnode_async_01", "status": "withdrawn"})
        if request.method == "DELETE" and request.url.raw_path == b"/v1/exchange/partner-nodes/pnode_async_204":
            return httpx.Response(204)
        if request.method == "DELETE" and request.url.raw_path == b"/v1/exchange/partner-nodes/pnode%3Aus-west%3A02":
            return httpx.Response(200, json={"id": "pnode:us-west:02", "status": "withdrawn"})
        return httpx.Response(404, json={"detail": "Partner node not found"})

    async def _run() -> None:
        async with AsyncForwardClient(
            base_url="https://api.fwdi.ai",
            grid_base_url="https://bff.fwdi.ai",
            api_key="fwk_partner_async_test_1234",
            org_id="org_partner_b",
            transport=httpx.MockTransport(api_handler),
            grid_transport=httpx.MockTransport(grid_handler),
        ) as client:
            assert await client.withdraw_partner_node("pnode_async_01") == {
                "id": "pnode_async_01",
                "status": "withdrawn",
            }
            assert await client.withdraw_partner_node("pnode_async_204") == {
                "id": "pnode_async_204",
                "status": "withdrawn",
            }
            assert await client.withdraw_partner_node("pnode:us-west:02") == {
                "id": "pnode:us-west:02",
                "status": "withdrawn",
            }

    asyncio.run(_run())
    assert api_requests == []
    assert grid_requests == [
        ("DELETE", b"/v1/exchange/partner-nodes/pnode_async_01"),
        ("DELETE", b"/v1/exchange/partner-nodes/pnode_async_204"),
        ("DELETE", b"/v1/exchange/partner-nodes/pnode%3Aus-west%3A02"),
    ]


@pytest.mark.parametrize("bad_node_id", INVALID_NODE_IDS)
def test_sync_and_async_clients_reject_empty_or_unsafe_node_id_fail_closed(bad_node_id: str) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(f"{request.method} {request.url.path}")
        return httpx.Response(200, json={"status": "withdrawn"})

    with ForwardClient(
        base_url="https://api.fwdi.ai",
        grid_base_url="https://bff.fwdi.ai",
        api_key="fwk_invalid_id_sync",
        transport=httpx.MockTransport(handler),
    ) as client:
        with pytest.raises(ValueError, match="INVALID_PARTNER_NODE_ID"):
            client.withdraw_partner_node(bad_node_id)

    async def _run_async() -> None:
        async with AsyncForwardClient(
            base_url="https://api.fwdi.ai",
            grid_base_url="https://bff.fwdi.ai",
            api_key="fwk_invalid_id_async",
            transport=httpx.MockTransport(handler),
        ) as async_client:
            with pytest.raises(ValueError, match="INVALID_PARTNER_NODE_ID"):
                await async_client.withdraw_partner_node(bad_node_id)

    asyncio.run(_run_async())
    assert seen == []


@pytest.mark.parametrize(
    ("status_code", "detail", "expected_exit", "expected_error_code"),
    [
        (404, "Partner node pnode_missing not found", CLIExitCode.NOT_FOUND, "NOT_FOUND"),
        (409, "Partner node pnode_busy has active leased workloads", CLIExitCode.CONFLICT, "CONFLICT"),
        (
            422,
            "Partner node pnode_locked cannot be withdrawn in sovereign enclave",
            CLIExitCode.USAGE,
            "VALIDATION_ERROR",
        ),
    ],
)
def test_http_404_409_422_error_propagation_across_sync_async_and_cli(
    status_code: int,
    detail: str,
    expected_exit: CLIExitCode,
    expected_error_code: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "DELETE"
        assert request.url.path == "/v1/exchange/partner-nodes/pnode_err"
        return httpx.Response(status_code, json={"detail": detail})

    with ForwardClient(
        base_url="https://api.fwdi.ai",
        grid_base_url="https://bff.fwdi.ai",
        api_key="fwk_err_prop_1234",
        transport=httpx.MockTransport(handler),
    ) as client:
        with pytest.raises(httpx.HTTPStatusError) as sync_exc:
            client.withdraw_partner_node("pnode_err")
        assert sync_exc.value.response.status_code == status_code

        rc = cli_main(["yield", "partner", "withdraw", "pnode_err", "--output", "json"], client_override=client)
        assert rc == int(expected_exit)
        captured = capsys.readouterr()
        assert captured.out == ""
        err_doc = json.loads(captured.err)
        assert err_doc["errorDetail"]["code"] == expected_error_code
        assert err_doc["errorDetail"]["httpStatus"] == status_code
        assert err_doc["errorDetail"]["exitCode"] == int(expected_exit)
        assert detail in err_doc["errorDetail"]["message"]

    async def _run_async() -> None:
        async with AsyncForwardClient(
            base_url="https://api.fwdi.ai",
            grid_base_url="https://bff.fwdi.ai",
            api_key="fwk_err_prop_async_1234",
            transport=httpx.MockTransport(handler),
        ) as async_client:
            with pytest.raises(httpx.HTTPStatusError) as async_exc:
                await async_client.withdraw_partner_node("pnode_err")
            assert async_exc.value.response.status_code == status_code

    asyncio.run(_run_async())


def test_cli_yield_partner_withdraw_json_output_and_invalid_node_exit_code(
    capsys: pytest.CaptureFixture[str],
) -> None:
    calls: list[tuple[str, bytes]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.raw_path))
        return httpx.Response(
            200,
            json={
                "id": "pnode_cli_01",
                "status": "withdrawn",
                "deregistered": True,
            },
        )

    with ForwardClient(
        base_url="https://api.fwdi.ai",
        grid_base_url="https://bff.fwdi.ai",
        api_key="fwk_cli_withdraw_1234",
        transport=httpx.MockTransport(handler),
    ) as client:
        # `--output json` after subcommand
        rc_after = cli_main(
            ["yield", "partner", "withdraw", "pnode_cli_01", "--output", "json"],
            client_override=client,
        )
        assert rc_after == int(CLIExitCode.OK)
        out_after = capsys.readouterr()
        assert out_after.err == ""
        parsed_after = json.loads(out_after.out)
        assert parsed_after == {"id": "pnode_cli_01", "status": "withdrawn", "deregistered": True}

        # `--output json` before subcommand
        rc_before = cli_main(
            ["--output", "json", "yield", "partner", "withdraw", "pnode_cli_01"],
            client_override=client,
        )
        assert rc_before == int(CLIExitCode.OK)
        out_before = capsys.readouterr()
        assert out_before.err == ""
        assert json.loads(out_before.out)["status"] == "withdrawn"

        # Direct run_cli helper
        direct = run_cli(["yield", "partner", "withdraw", "pnode_cli_01"], client_override=client)
        assert direct["id"] == "pnode_cli_01"

        # Invalid/empty node IDs fail closed with CLIExitCode.USAGE (2) and emit no HTTP call
        calls_before_invalid = len(calls)
        for bad in ("", "   ", "../escape", "pnode_1/heartbeat", "pnode_1?x=1"):
            rc_bad = cli_main(["yield", "partner", "withdraw", bad, "--output", "json"], client_override=client)
            assert rc_bad == int(CLIExitCode.USAGE)
            captured_bad = capsys.readouterr()
            assert captured_bad.out == ""
            err_payload = json.loads(captured_bad.err)
            assert err_payload["errorDetail"]["code"] == "INVALID_INPUT"
            assert err_payload["errorDetail"]["exitCode"] == int(CLIExitCode.USAGE)
            assert "INVALID_PARTNER_NODE_ID" in err_payload["errorDetail"]["message"]
        assert len(calls) == calls_before_invalid

    assert calls == [
        ("DELETE", b"/v1/exchange/partner-nodes/pnode_cli_01"),
        ("DELETE", b"/v1/exchange/partner-nodes/pnode_cli_01"),
        ("DELETE", b"/v1/exchange/partner-nodes/pnode_cli_01"),
    ]


def test_cli_yield_partner_withdraw_supports_profile_and_auth_flags(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for env_key in (
        "FWDI_API_KEY",
        "FORWARD_API_KEY",
        "FORLEX_API_KEY",
        "FWDI_GRID_TOKEN",
        "FORWARD_GRID_TOKEN",
        "FWDI_ORG_ID",
        "FORWARD_ORG_ID",
        "FWDI_BASE_URL",
        "FORWARD_BASE_URL",
        "FORWARD_API_BASE",
        "FWDI_GRID_URL",
        "FORWARD_GRID_URL",
        "FORWARD_PROFILE",
    ):
        monkeypatch.delenv(env_key, raising=False)

    cfg_path = tmp_path / "config.json"
    cfg_path.write_text(
        json.dumps(
            {
                "active_profile": "default",
                "profiles": {
                    "partner-test": {
                        "api_key": "fwk_profile_partner_secret",
                        "base_url": "https://api.test.fwdi.ai",
                        "grid_base_url": "https://bff.test.fwdi.ai",
                        "grid_token": "tok_profile_grid_secret",
                        "org_id": "org_profile_partner",
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    parser = build_parser()

    # Global profile/auth flags before `yield`
    args_before = parser.parse_args(
        [
            "--profile",
            "partner-test",
            "--org-id",
            "org_before_override",
            "yield",
            "partner",
            "withdraw",
            "pnode_01",
            "--output",
            "json",
        ]
    )
    client_before = _resolve_client(args_before, config_path=cfg_path)
    try:
        assert client_before.grid_base_url == "https://bff.test.fwdi.ai"
        assert client_before._grid_client.headers["Authorization"] == "Bearer tok_profile_grid_secret"
        assert client_before._grid_client.headers["X-Organization-Id"] == "org_before_override"
    finally:
        client_before.close()

    # Profile/auth flags after `yield partner withdraw <node_id>`
    args_after = parser.parse_args(
        [
            "yield",
            "partner",
            "withdraw",
            "pnode_02",
            "--profile",
            "partner-test",
            "--api-key",
            "fwk_flag_override_secret",
            "--grid-url",
            "https://bff.fwdi.ai",
            "--grid-token",
            "tok_flag_grid_override",
            "--org-id",
            "org_after_override",
            "--output",
            "json",
        ]
    )
    client_after = _resolve_client(args_after, config_path=cfg_path)
    try:
        assert client_after.grid_base_url == "https://bff.fwdi.ai"
        assert client_after._client.headers["Authorization"] == "Bearer fwk_flag_override_secret"
        assert client_after._grid_client.headers["Authorization"] == "Bearer tok_flag_grid_override"
        assert client_after._grid_client.headers["X-Organization-Id"] == "org_after_override"
    finally:
        client_after.close()


def test_partner_withdraw_docs_parity_and_workflow_inventory(tmp_path: Path) -> None:
    doc = tmp_path / "partner_withdraw.md"
    doc.write_text(
        "```bash\n"
        "forward yield partner withdraw pnode_01 --output json\n"
        "fwdi --profile test yield partner withdraw pnode_01 --output json\n"
        "forward yield partner withdraw pnode_01 --profile test --org-id org_1 --output json\n"
        "```\n",
        encoding="utf-8",
    )
    report: dict[str, Any] = verify_docs_parity([doc], parser_factory=build_parser)
    assert report["ok"] is True, report["failures"]
    assert report["commandsChecked"] == 3
    assert report["failedCount"] == 0

    e4 = next(wf for wf in CUSTOMER_WORKFLOW_INVENTORY if wf.workflow_id == "E4")
    assert "withdraw" in e4.cli_command
    assert "DELETE /v1/exchange/partner-nodes/{id}" in e4.api_endpoints
