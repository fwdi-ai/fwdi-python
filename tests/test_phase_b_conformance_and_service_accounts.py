"""Phase B shared conformance suite runner (`FCLI-29n`) and Service Account SDK/CLI tests (`FCLI-30i`)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from fwdi.cli import run_cli
from fwdi.client import ForwardClient
from fwdi.contracts import redact_text
from fwdi.service_accounts import (
    ForwardApiError,
    ServiceAccountTokenProvider,
    download_stream,
    paginate_cursor,
    request_with_contract_retry,
    stream_sse,
    wait_for_lifecycle,
)

SUITE_PATH = Path(__file__).resolve().parent / "fixtures" / "conformance_v1_suite.json"


def _load_suite() -> dict[str, Any]:
    return json.loads(SUITE_PATH.read_text(encoding="utf-8"))


def test_phase_b_shared_conformance_suite_all_vectors() -> None:
    """Execute 100% of `contracts/conformance/v1/suite.json` vectors against the Python SDK."""
    suite = _load_suite()
    vectors = suite["vectors"]
    assert len(vectors) >= 12

    for vec in vectors:
        vid = vec["id"]
        category = vec["category"]
        expected = vec["expected"]

        if category == "security":
            for raw in vec["inputs"]:
                redacted = redact_text(raw)
                for forbidden in expected["mustNotContainSubstrings"]:
                    assert forbidden not in redacted, f"Vector {vid} leaked {forbidden!r} in {redacted!r}"
            continue

        if category == "streaming":
            req_spec = vec["request"]
            sse_payload = "".join(vec["sseChunks"]).encode("utf-8")

            def _sse_handler(request: httpx.Request, *, _payload=sse_payload) -> httpx.Response:
                return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=_payload)

            sse_client = httpx.Client(base_url="https://api.fwdi.ai", transport=httpx.MockTransport(_sse_handler))
            try:
                events = list(
                    stream_sse(sse_client, req_spec["method"], req_spec["path"], json_body=req_spec.get("body"))
                )
                assert len(events) == expected["chunkCount"], vid
                text = "".join(
                    ((ev.get("choices") or [{}])[0].get("delta") or {}).get("content") or "" for ev in events
                )
                assert text == expected["concatenatedText"], vid
            finally:
                sse_client.close()
            continue

        if category == "download":
            import base64
            import hashlib

            req_spec = vec["request"]
            raw_bytes = base64.b64decode(vec["binaryPayloadBase64"])
            dl_ctype = str(vec.get("contentType", "application/octet-stream"))

            def _dl_handler(request: httpx.Request, *, _raw=raw_bytes, _ct=dl_ctype) -> httpx.Response:
                return httpx.Response(
                    200, headers={"content-type": _ct, "content-length": str(len(_raw))}, content=_raw
                )

            dl_client = httpx.Client(base_url="https://api.fwdi.ai", transport=httpx.MockTransport(_dl_handler))
            try:
                collected = b"".join(download_stream(dl_client, req_spec["path"], chunk_size=7))
                assert len(collected) == expected["byteLength"], vid
                assert hashlib.sha256(collected).hexdigest() == expected["sha256"], vid
            finally:
                dl_client.close()
            continue

        responses = list(vec["responses"])
        req_spec = vec["request"]
        seen_requests: list[httpx.Request] = []
        sleeps: list[float] = []

        def _handler(request: httpx.Request, *, _resps=responses, _seen=seen_requests) -> httpx.Response:
            _seen.append(request)
            idx = min(len(_seen) - 1, len(_resps) - 1)
            spec = _resps[idx]
            return httpx.Response(
                status_code=int(spec["status"]),
                headers=spec.get("headers") or {},
                json=spec.get("body"),
            )

        client = httpx.Client(base_url="https://bff.fwdi.ai", transport=httpx.MockTransport(_handler))
        try:
            if category == "pagination":
                items, pages = paginate_cursor(
                    client,
                    req_spec["path"],
                    items_key="deployments",
                    limit=int((req_spec.get("query") or {}).get("limit", 2)),
                    sleep_fn=sleeps.append,
                )
                assert [item["id"] for item in items] == expected["collectedIds"]
                assert pages == expected["pagesFetched"]
                continue

            if category == "lifecycle":
                lc_cfg = req_spec.get("lifecycle") or {}
                lc_kwargs: dict[str, Any] = {"sleep_fn": sleeps.append}
                if lc_cfg.get("terminalStates"):
                    lc_kwargs["terminal_states"] = tuple(lc_cfg["terminalStates"])
                if lc_cfg.get("awaitingHumanStates"):
                    lc_kwargs["awaiting_human_states"] = tuple(lc_cfg["awaitingHumanStates"])
                final, polls = wait_for_lifecycle(
                    client,
                    req_spec["path"],
                    **lc_kwargs,
                )
                assert final["status"] == expected["terminalStatus"]
                assert polls == expected["polls"]
                continue

            if expected.get("succeeded") or expected.get("parsedWithoutError"):
                resp = request_with_contract_retry(
                    client,
                    req_spec["method"],
                    req_spec["path"],
                    json_body=req_spec.get("body"),
                    headers=req_spec.get("headers"),
                    idempotent=bool(req_spec.get("idempotent", False)),
                    sleep_fn=sleeps.append,
                )
                body = resp.json()
                if "attempts" in expected:
                    assert len(seen_requests) == expected["attempts"], vid
                if expected.get("identicalIdempotencyKeyAcrossAttempts"):
                    keys = [r.headers.get("Idempotency-Key") for r in seen_requests]
                    assert all(keys) and len(set(keys)) == 1, vid
                if expected.get("requiresContentLengthZero"):
                    assert seen_requests[0].headers.get("content-length") == "0", vid
                if "honoredRetryAfterMinSeconds" in expected:
                    assert sleeps and sleeps[0] >= expected["honoredRetryAfterMinSeconds"], vid
                if "resultId" in expected:
                    assert body["id"] == expected["resultId"], vid
                if "resultStatus" in expected:
                    assert body["status"] == expected["resultStatus"], vid
                continue

            with pytest.raises(ForwardApiError) as exc_info:
                request_with_contract_retry(
                    client,
                    req_spec["method"],
                    req_spec["path"],
                    json_body=req_spec.get("body"),
                    headers=req_spec.get("headers"),
                    idempotent=bool(req_spec.get("idempotent", False)),
                    sleep_fn=sleeps.append,
                )
            err = exc_info.value
            assert err.code == expected["errorCode"], vid
            assert int(err.cli_exit_code) == expected["cliExitCode"], vid
            assert err.retryable == expected["retryable"], vid
            assert len(seen_requests) == expected["attempts"], vid
            if "missingScope" in expected:
                assert err.missing_scope == expected["missingScope"], vid
            if "requestId" in expected:
                assert err.request_id == expected["requestId"], vid
        finally:
            client.close()


def test_service_account_audience_separated_token_provider_and_client_credentials() -> None:
    """`ForwardClient` mints distinct RS256 tokens per audience (`bff.fwdi.ai` vs `api.fwdi.ai`)."""
    token_calls: list[dict[str, Any]] = []
    seen_auth_headers: list[tuple[str, str]] = []

    def _mock_transport(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/oauth/token":
            body = json.loads(request.content.decode("utf-8"))
            token_calls.append(body)
            aud = body["resource"]
            return httpx.Response(
                200,
                json={
                    "access_token": f"jwt_for_{aud}",
                    "token_type": "Bearer",
                    "expires_in": 900,
                },
            )
        seen_auth_headers.append((str(request.url.host), request.headers.get("Authorization", "")))
        if request.url.path == "/v1/deployments":
            return httpx.Response(200, json={"deployments": []})
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": []})
        return httpx.Response(404, json={"detail": "not found"})

    transport = httpx.MockTransport(_mock_transport)
    client = ForwardClient(
        base_url="https://api.fwdi.ai",
        grid_base_url="https://bff.fwdi.ai",
        auth_url="https://auth.fwdi.ai",
        client_id="svc_01demo",
        client_secret="fwsa_secret_value_0123456789abcdef",
        transport=transport,
    )
    assert client.list_deployments() == {"deployments": []}
    assert client.list_models() == {"data": []}
    # Second call reuses cached token for bff.fwdi.ai without hitting /v1/oauth/token again.
    assert client.list_deployments() == {"deployments": []}
    assert len(token_calls) == 2
    assert {c["resource"] for c in token_calls} == {"https://bff.fwdi.ai", "https://api.fwdi.ai"}
    assert ("bff.fwdi.ai", "Bearer jwt_for_https://bff.fwdi.ai") in seen_auth_headers
    assert ("api.fwdi.ai", "Bearer jwt_for_https://api.fwdi.ai") in seen_auth_headers
    # Provider repr never leaks secret.
    assert "fwsa_secret_value" not in repr(client._token_provider)


def test_service_account_keyless_oidc_exchange_and_cli_commands(tmp_path: Path) -> None:
    """Test keyless OIDC federation token exchange, `auth login --client-id`, and `service-accounts` CLI."""
    # 1. Keyless Kubernetes projected SA token exchange.
    k8s_tok_file = tmp_path / "k8s-sa.jwt"
    k8s_tok_file.write_text("eyJ.k8s.projected", encoding="utf-8")

    def _oidc_transport(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/oauth/token":
            body = json.loads(request.content.decode("utf-8"))
            assert body["grant_type"] == "urn:ietf:params:oauth:grant-type:token-exchange"
            assert body["subject_token"] == "eyJ.k8s.projected"
            return httpx.Response(200, json={"access_token": "jwt_keyless_k8s", "expires_in": 900})
        if request.url.path == "/v1/organizations/org_demo/service-accounts" and request.method == "POST":
            return httpx.Response(
                201,
                json={
                    "service_account": {"service_account_id": "svc_01cli", "name": "ci-bot", "status": "active"},
                    "credential": {"credential_id": "sac_01cli"},
                    "client_secret": "fwsa_super_secret_one_time_value_xyz",
                },
            )
        if request.url.path == "/v1/organizations/org_demo/service-accounts" and request.method == "GET":
            return httpx.Response(200, json={"service_accounts": [{"service_account_id": "svc_01cli"}]})
        return httpx.Response(404, json={"detail": "not found"})

    transport = httpx.MockTransport(_oidc_transport)
    provider = ServiceAccountTokenProvider(
        client_id="svc_01cli",
        oidc_provider="kubernetes",
        subject_token_path=k8s_tok_file,
        auth_url="https://auth.fwdi.ai",
        transport=transport,
    )
    assert provider.get_token(audience="https://bff.fwdi.ai") == "jwt_keyless_k8s"

    # 2. `fwdi auth login --client-id ... --client-secret ...` masks secret in output.
    cfg_path = tmp_path / "config.json"
    login_data = run_cli(
        [
            "auth",
            "login",
            "--client-id",
            "svc_01cli",
            "--client-secret",
            "fwsa_login_secret_9999999999",
            "--org-id",
            "org_demo",
        ],
        config_path=cfg_path,
    )
    assert "fwsa_login_secret_9999999999" not in json.dumps(login_data)
    assert login_data["clientId"] == "svc_01cli"
    assert login_data["authMode"] == "client_credentials"

    # 3. `fwdi service-accounts create --issue-secret --secret-out ...` writes 0600 file and masks stdout!
    secret_file = tmp_path / "sa-secret.json"
    client = ForwardClient(
        base_url="https://api.fwdi.ai",
        grid_base_url="https://bff.fwdi.ai",
        auth_url="https://auth.fwdi.ai",
        grid_token="human_jwt_token",
        org_id="org_demo",
        transport=transport,
    )
    created_data = run_cli(
        [
            "service-accounts",
            "create",
            "--name",
            "ci-bot",
            "--owner-contact",
            "ops@example.com",
            "--scope",
            "deployments:read",
            "--issue-secret",
            "--secret-out",
            str(secret_file),
        ],
        client_override=client,
        config_path=cfg_path,
    )
    assert "fwsa_super_secret_one_time_value_xyz" not in json.dumps(created_data)
    assert secret_file.is_file()
    assert "fwsa_super_secret_one_time_value_xyz" in secret_file.read_text(encoding="utf-8")
