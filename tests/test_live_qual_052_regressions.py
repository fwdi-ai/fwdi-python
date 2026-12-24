"""Regression tests for live 2-org TEST qualification findings fixed in fwdi 0.5.2."""

from __future__ import annotations

import json
import stat
from pathlib import Path
from typing import Any

import httpx
import pytest

from fwdi.cli import build_parser, run_cli
from fwdi.client import ForwardClient, _default_grid_base_url
from fwdi.docs_parity import verify_docs_parity


def test_default_grid_base_url_maps_test_gateway_to_test_bff() -> None:
    assert _default_grid_base_url("https://api.test.fwdi.ai") == "https://bff.test.fwdi.ai"
    assert _default_grid_base_url("https://api.test.fwdi.ai/v1") == "https://bff.test.fwdi.ai"
    assert _default_grid_base_url("https://api.fwdi.ai") == "https://bff.fwdi.ai"


def test_keys_create_and_rotate_unwrap_nested_grid_bff_key_envelope(tmp_path: Path) -> None:
    calls: list[tuple[str, str]] = []
    create_secret = "fwk_nested_create_secret_123456"
    rotate_secret = "fwk_nested_rotate_secret_654321"
    seq = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path))
        if request.method == "POST" and request.url.path == "/v1/keys":
            seq["n"] += 1
            body = json.loads(request.content)
            if seq["n"] == 1:
                return httpx.Response(
                    200,
                    json={
                        "key": {
                            "id": "key_nested_01",
                            "name": body["name"],
                            "purpose": body.get("purpose", "inference"),
                            "prefix": "fwk_nested_c",
                        },
                        "secret": create_secret,
                    },
                )
            return httpx.Response(
                200,
                json={
                    "key": {
                        "id": "key_nested_02",
                        "name": body["name"],
                        "purpose": body.get("purpose", "inference"),
                        "prefix": "fwk_nested_r",
                    },
                    "secret": rotate_secret,
                },
            )
        if request.method == "GET" and request.url.path == "/v1/models":
            return httpx.Response(200, json={"object": "list", "data": [{"id": "grid-auto"}]})
        if request.method == "DELETE" and request.url.path == "/v1/keys/key_nested_01":
            return httpx.Response(200, json={"status": "deleted"})
        raise AssertionError(f"Unexpected request: {request.method} {request.url.path}")

    client = ForwardClient(
        base_url="https://api.test.fwdi.ai",
        grid_base_url="https://bff.test.fwdi.ai",
        api_key="fwk_seed_token",
        transport=httpx.MockTransport(handler),
    )
    try:
        create_file = tmp_path / "created.json"
        created = run_cli(
            ["keys", "create", "--name", "qual-a", "--purpose", "inference", "--secret-out", str(create_file)],
            client_override=client,
        )
        assert create_secret not in json.dumps(created)
        assert stat.S_IMODE(create_file.stat().st_mode) == 0o600
        saved_create = json.loads(create_file.read_text(encoding="utf-8"))
        assert saved_create["id"] == "key_nested_01"
        assert saved_create["apiKey"] == create_secret

        rotate_file = tmp_path / "rotated.json"
        rotated = run_cli(
            [
                "keys",
                "rotate",
                "key_nested_01",
                "--name",
                "qual-a-v2",
                "--purpose",
                "inference",
                "--secret-out",
                str(rotate_file),
            ],
            client_override=client,
        )
        assert rotated["status"] == "rotated"
        assert rotated["newKeyId"] == "key_nested_02"
        assert rotated["oldKeyId"] == "key_nested_01"
        assert rotated["oldKeyRevoked"] is True
        assert rotate_secret not in json.dumps(rotated)
        saved_rot = json.loads(rotate_file.read_text(encoding="utf-8"))
        assert saved_rot["id"] == "key_nested_02"
        assert saved_rot["apiKey"] == rotate_secret
        assert ("DELETE", "/v1/keys/key_nested_01") in calls
    finally:
        client.close()


def test_agent_cli_falls_back_to_grid_bff_plural_routes_when_gateway_returns_404() -> None:
    api_calls: list[str] = []
    bff_calls: list[str] = []

    def api_handler(request: httpx.Request) -> httpx.Response:
        api_calls.append(request.url.path)
        return httpx.Response(404, json={"detail": "Not Found"})

    def bff_handler(request: httpx.Request) -> httpx.Response:
        bff_calls.append(f"{request.method} {request.url.path}")
        if request.method == "POST" and request.url.path == "/v1/agents/estimate":
            return httpx.Response(200, json={"p50_acu": 0.36, "p90_acu": 0.58})
        if request.method == "POST" and request.url.path == "/v1/agents/delegate":
            return httpx.Response(
                202,
                json={
                    "run": {
                        "run_id": "run_bff_01",
                        "status": "completed",
                        "output": "OK",
                    }
                },
            )
        if request.method == "GET" and request.url.path == "/v1/agents/runs":
            return httpx.Response(
                200,
                json={"runs": [{"run_id": "run_bff_01", "status": "completed", "output": "OK"}]},
            )
        if request.method == "GET" and request.url.path == "/v1/agents/runs/run_bff_01/receipt":
            return httpx.Response(200, json={"run_id": "run_bff_01", "acu_billed": 0.12})
        return httpx.Response(404, json={"detail": "Not Found"})

    client = ForwardClient(
        base_url="https://api.test.fwdi.ai",
        grid_base_url="https://bff.test.fwdi.ai",
        api_key="fwk_test",
        grid_token="jwt_test",
        transport=httpx.MockTransport(api_handler),
        grid_transport=httpx.MockTransport(bff_handler),
    )
    try:
        est = run_cli(["agent", "estimate", "--goal", "Check notice clause"], client_override=client)
        assert est["p50_acu"] == 0.36

        run_out = run_cli(
            ["agent", "run", "--goal", "Reply OK", "--max-acu", "0.5", "--follow"],
            client_override=client,
        )
        assert run_out["run_id"] == "run_bff_01"
        assert run_out["status"] == "completed"

        st = run_cli(["agent", "status", "run_bff_01"], client_override=client)
        assert st["run_id"] == "run_bff_01"

        rec = run_cli(["agent", "receipt", "run_bff_01"], client_override=client)
        assert rec["run_id"] == "run_bff_01"
        assert rec["acu_billed"] == 0.12
        assert "POST /v1/agents/estimate" in bff_calls
        assert "POST /v1/agents/delegate" in bff_calls
        assert "GET /v1/agents/runs/run_bff_01/receipt" in bff_calls
    finally:
        client.close()


def test_yield_partner_heartbeat_includes_required_nccl_bus_bw_field() -> None:
    captured: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/v1/exchange/partner-nodes/pnode_01/heartbeat"
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": "pnode_01", "status": "pending_certification"})

    client = ForwardClient(
        base_url="https://api.test.fwdi.ai",
        grid_base_url="https://bff.test.fwdi.ai",
        api_key="fwk_test",
        transport=httpx.MockTransport(handler),
    )
    try:
        res = run_cli(
            [
                "yield",
                "partner",
                "heartbeat",
                "pnode_01",
                "--nccl-bus-bw-gbps",
                "482.5",
                "--uncorrectable-ecc-errors",
                "0",
                "--xid-fatal-errors",
                "0",
            ],
            client_override=client,
        )
        assert res["id"] == "pnode_01"
        assert captured["body"]["ncclBusBwGbps"] == 482.5
        assert captured["body"]["uncorrectableEccErrors"] == 0
        assert captured["body"]["xidFatalErrors"] == 0
    finally:
        client.close()


def test_docs_parity_does_not_leak_version_text_to_stdout(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    doc = tmp_path / "sample.md"
    doc.write_text(
        "```bash\nforward --version\nfwdi --version\nforward status\n```\n",
        encoding="utf-8",
    )
    report = verify_docs_parity([doc], parser_factory=build_parser)
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""
    assert report["ok"] is True
    assert report["commandsChecked"] == 3
