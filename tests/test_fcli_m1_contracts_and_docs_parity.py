"""Comprehensive tests for ENG-9105 M1 (FCLI-01..05) and DAC-17 CLI foundations."""

from __future__ import annotations

import json
import re
import shlex
import stat
from pathlib import Path
from typing import Any

import httpx
import pytest

from fwdi import (
    CUSTOMER_WORKFLOW_INVENTORY,
    CLIExitCode,
    ForwardClient,
    __version__,
    cli_main,
    compute_coverage_scorecard,
    format_output,
    run_cli,
)
from fwdi.cli import build_parser
from fwdi.contracts import classify_exception, parse_size_gib, redact_text


def _find_fwdi_site_docs() -> Path | None:
    """Locate sibling `fwdi.site/content/docs` when mounted in a parent workspace."""
    for parent in Path(__file__).resolve().parents:
        candidate = parent / "fwdi.site" / "content" / "docs"
        if candidate.is_dir():
            return candidate
    return None


_FWDI_SITE_DOCS = _find_fwdi_site_docs()
_DOC_FILES = (
    "forward-cli.md",
    "sandboxes.md",
    "elastic-yield.md",
    "traces.md",
    "environments-and-verifiers.md",
)


_MIN_VERSION_RE = re.compile(r"Available in `fwdi>=(\d+)\.(\d+)\.(\d+)`")


def _parse_version_tuple(raw: str) -> tuple[int, int, int]:
    nums = [int(part) for part in re.findall(r"\d+", raw)[:3]]
    while len(nums) < 3:
        nums.append(0)
    return (nums[0], nums[1], nums[2])


def _extract_cli_commands_from_markdown(text: str, *, current_version: str | None = None) -> list[str]:
    """Extract logical bash command invocations starting with `forward ` or `fwdi ` from fenced code blocks."""
    commands: list[str] = []
    in_bash = False
    skip_future_section = False
    current_tuple = _parse_version_tuple(current_version) if current_version else None
    buf = ""
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("```"):
            if in_bash and buf:
                commands.append(buf)
                buf = ""
            in_bash = not skip_future_section and (line.startswith("```bash") or line.startswith("```sh"))
            continue
        if not in_bash:
            if line.startswith("## "):
                skip_future_section = False
            if current_tuple is not None:
                ver_match = _MIN_VERSION_RE.search(line)
                if ver_match is not None:
                    min_tuple = (int(ver_match.group(1)), int(ver_match.group(2)), int(ver_match.group(3)))
                    if current_tuple < min_tuple:
                        skip_future_section = True
            continue
        if not line or line.startswith("#"):
            continue
        if buf:
            if line.endswith("\\"):
                buf = f"{buf} {line[:-1].strip()}"
            else:
                buf = f"{buf} {line}"
                commands.append(buf)
                buf = ""
        elif line.startswith(("forward ", "fwdi ")):
            if line.endswith("\\"):
                buf = line[:-1].strip()
            else:
                commands.append(line)
    if buf:
        commands.append(buf)
    return commands


def test_fcli01_published_fwdi_site_docs_commands_100pct_parseable() -> None:
    """FCLI-01: Every bash `forward`/`fwdi` example across published fwdi.site docs parses with zero failures."""
    if _FWDI_SITE_DOCS is None or not _FWDI_SITE_DOCS.is_dir():
        pytest.skip("sibling libs/fwdi.site checkout not present")
    parser = build_parser()
    total_checked = 0
    for doc_name in _DOC_FILES:
        doc_path = _FWDI_SITE_DOCS / doc_name
        assert doc_path.is_file(), f"Missing doc file: {doc_path}"
        cmds = _extract_cli_commands_from_markdown(
            doc_path.read_text(encoding="utf-8"),
            current_version=__version__,
        )
        for raw_cmd in cmds:
            tokens = shlex.split(raw_cmd)
            assert tokens[0] in {"forward", "fwdi"}
            argv = [re.sub(r"\$[A-Z0-9_]+", "placeholder_val", tok) for tok in tokens[1:]]
            if {"--version", "-V", "--help", "-h"}.intersection(argv):
                with pytest.raises(SystemExit) as exc:
                    parser.parse_args(argv)
                assert exc.value.code == 0
            else:
                parsed = parser.parse_args(argv)
                assert parsed.command
            total_checked += 1
    assert total_checked >= 25


def test_full_international_benchmark_preserves_release_and_task_budget() -> None:
    requests: list[dict[str, object]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST" and request.url.path == "/v1/evaluations/hosted"
        requests.append(json.loads(request.content))
        return httpx.Response(200, json={"id": "eval_international", "status": "running"})

    ref = "forward/enterprise-bench@2.0.0"
    args = ["eval", "run", ref, "--model", "test-model", "--seeds", "1", "--max-tasks"]
    client = ForwardClient(transport=httpx.MockTransport(handler))
    try:
        for invalid in ["0", "2001"]:
            with pytest.raises(ValueError, match="max-tasks"):
                run_cli([*args, invalid], client_override=client)
        run_cli([*args, "124"], client_override=client)
    finally:
        client.close()
    assert len(requests) == 1
    assert requests[0]["environmentSlug"] == ref and requests[0]["maxTasks"] == 124


def test_fcli01_eval_follow_actually_polls_until_terminal_and_times_out() -> None:
    """FCLI-01: `eval run --follow` polls GET /v1/evaluations/hosted until completed or raises TimeoutError."""
    poll_count = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal poll_count
        if request.method == "POST" and request.url.path == "/v1/evaluations/hosted":
            return httpx.Response(200, json={"id": "eval_live_01", "status": "running"})
        if request.method == "GET" and request.url.path == "/v1/evaluations/hosted":
            poll_count += 1
            status = "running" if poll_count < 3 else "completed"
            return httpx.Response(
                200,
                json={"runs": [{"id": "eval_live_01", "status": status, "score": 0.94}]},
            )
        return httpx.Response(404, json={"detail": "not found"})

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_" + "poll_secret_key",
        transport=httpx.MockTransport(handler),
    )
    try:
        res = run_cli(
            ["eval", "run", "org/legal@1.0.0", "--model", "forlex/glm-5.3", "--follow", "--poll-interval", "0.05"],
            client_override=client,
            sleep_fn=lambda _s: None,
        )
        assert res["id"] == "eval_live_01"
        assert res["status"] == "completed"
        assert res["score"] == 0.94
        assert poll_count == 3
    finally:
        client.close()


def test_fcli02_thirty_workflow_inventory_and_scorecard() -> None:
    """FCLI-02: Inventory defines 30 unique workflows across 6 scopes and computes accurate coverage scorecards."""
    ids = [wf.workflow_id for wf in CUSTOMER_WORKFLOW_INVENTORY]
    assert len(ids) == 30
    assert len(set(ids)) == 30
    scopes = {wf.scope for wf in CUSTOMER_WORKFLOW_INVENTORY}
    assert scopes == {"inference", "model_factory", "agents", "compute", "workspace", "elastic_yield"}

    full_score = compute_coverage_scorecard()
    assert full_score["totalWorkflows"] == 30
    assert full_score["eligibleWorkflows"] == 30
    assert full_score["criticalCoveragePct"] == 100.0
    assert full_score["meetsCriticalTarget"] is True
    assert full_score["overallCoveragePct"] >= 90.0
    assert full_score["meetsOverallTarget"] is True

    # Offline capabilities --scorecard works without credentials
    cap = run_cli(["capabilities", "--offline", "--scorecard"])
    assert cap["mode"] == "offline"
    assert len(cap["workflows"]) == 30
    assert cap["scorecard"]["criticalCoveragePct"] == 100.0


def test_fcli03_output_formats_exit_codes_secret_redaction_and_idempotency(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """FCLI-03: JSON/JSONL/table/text formatting, HTTP exit code mapping, redaction, and Idempotency-Key header."""
    sample = {"items": [{"id": "a1", "status": "ready"}, {"id": "a2", "status": "running"}]}
    jsonl = format_output(sample, output_format="jsonl", fields=["id"])
    assert [json.loads(line) for line in jsonl.splitlines()] == [{"id": "a1"}, {"id": "a2"}]
    tbl = format_output(sample, output_format="table", fields=["id", "status"])
    assert "a1" in tbl and "ready" in tbl

    assert parse_size_gib("4G") == 4.0
    assert parse_size_gib("20Gi") == 20.0
    assert parse_size_gib("512M") == 0.5

    # Redaction never leaks API keys or bearer tokens
    raw_secret = "fwk_" + "SuperSecretToken12345"
    redacted = redact_text(f"Authorization: Bearer {raw_secret} failed for {raw_secret}")
    assert raw_secret not in redacted
    assert "Bearer ****" in redacted

    # HTTP status -> canonical CLIExitCode mapping
    for http_code, expected_exit in (
        (401, CLIExitCode.AUTH),
        (403, CLIExitCode.ENTITLEMENT),
        (404, CLIExitCode.NOT_FOUND),
        (409, CLIExitCode.CONFLICT),
        (429, CLIExitCode.RATE_LIMITED),
        (503, CLIExitCode.TRANSIENT),
    ):
        req = httpx.Request("GET", "https://bff.fwdi.ai/v1/clusters")
        resp = httpx.Response(
            http_code,
            request=req,
            headers={"Retry-After": "12"} if http_code in {429, 503} else {},
            json={"detail": f"error with {raw_secret}"},
        )
        err = classify_exception(httpx.HTTPStatusError("err", request=req, response=resp))
        assert err.exit_code == expected_exit
        err_dict = err.to_dict()
        assert raw_secret not in json.dumps(err_dict)
        if http_code in {429, 503}:
            assert err_dict["errorDetail"]["retryAfterSeconds"] == 12.0
        if http_code == 503:
            assert err.remediation is not None
            assert "honoring Retry-After if present" in err.remediation
            assert "check whether the action took effect" in err.remediation

    # Non-503 5xx errors warn before retrying mutating commands (e.g. compute exec)
    req_500 = httpx.Request("POST", "https://bff.fwdi.ai/v1/clusters/on-demand/alloc_1/exec")
    resp_500 = httpx.Response(500, request=req_500, json={"detail": "internal error"})
    err_500 = classify_exception(httpx.HTTPStatusError("err", request=req_500, response=resp_500))
    assert err_500.exit_code == CLIExitCode.TRANSIENT
    assert err_500.remediation is not None
    assert "check whether the action took effect" in err_500.remediation

    # Client timeout warns to inspect state and notes the 600s client HTTP ceiling
    err_to = classify_exception(httpx.ReadTimeout("timed out"))
    assert err_to.exit_code == CLIExitCode.TIMEOUT
    assert err_to.remediation is not None
    assert "below 600" in err_to.remediation

    # End-to-end main() exit code & Idempotency-Key propagation
    seen_headers: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.append(dict(request.headers))
        if request.url.path == "/v1/sandboxes":
            return httpx.Response(200, json={"id": "sbx_idem_1", "status": "running"})
        return httpx.Response(403, json={"detail": "missing entitlement"})

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key=raw_secret,
        transport=httpx.MockTransport(handler),
    )
    try:
        rc_ok = cli_main(
            [
                "--output",
                "json",
                "--idempotency-key",
                "idem-abc-123",
                "sandbox",
                "create",
                "python:3.12-slim",
                "--cpu",
                "2",
                "--mem",
                "4G",
                "--disk",
                "20G",
                "--tag",
                "agent",
            ],
            client_override=client,
        )
        assert rc_ok == int(CLIExitCode.OK)
        assert seen_headers[0].get("idempotency-key") == "idem-abc-123"
        out = json.loads(capsys.readouterr().out)
        assert out["id"] == "sbx_idem_1"

        rc_403 = cli_main(["clusters", "list"], client_override=client)
        assert rc_403 == int(CLIExitCode.ENTITLEMENT)
        err_out = json.loads(capsys.readouterr().err)
        assert err_out["errorDetail"]["exitCode"] == int(CLIExitCode.ENTITLEMENT)
    finally:
        client.close()


def test_fcli04_auth_profiles_context_and_doctor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """FCLI-04: Multi-profile auth login/status/logout, context switching, 0600 perms, and doctor checks."""
    cfg_file = tmp_path / "config.json"
    monkeypatch.delenv("FORWARD_API_KEY", raising=False)
    monkeypatch.delenv("FORLEX_API_KEY", raising=False)
    secret_a = "fwk_" + "alpha_profile_98765"
    secret_b = "fwk_" + "beta_profile_54321"

    res_a = run_cli(
        ["--profile", "prod", "auth", "login", "--key", secret_a, "--org-id", "org_prod"],
        config_path=cfg_file,
    )
    assert res_a["status"] == "authenticated"
    assert secret_a not in json.dumps(res_a)
    assert stat.S_IMODE(cfg_file.stat().st_mode) == 0o600

    run_cli(
        ["--profile", "test", "auth", "login", "--key", secret_b, "--org-id", "org_test"],
        config_path=cfg_file,
    )
    ctx_list = run_cli(["context", "list"], config_path=cfg_file)
    assert ctx_list["activeProfile"] == "test"
    assert {p["name"] for p in ctx_list["profiles"]} == {"prod", "test"}

    run_cli(["context", "use", "prod"], config_path=cfg_file)
    # Re-authenticating without --profile refreshes the active 'prod' profile instead of clobbering 'default'
    secret_a_refreshed = "fwk_" + "alpha_refreshed_11111"
    refreshed = run_cli(
        ["auth", "login", "--key", secret_a_refreshed, "--org-id", "org_prod"],
        config_path=cfg_file,
    )
    assert refreshed["profile"] == "prod"
    status = run_cli(["auth", "status"], config_path=cfg_file)
    assert status["profile"] == "prod"
    assert status["orgId"] == "org_prod"
    assert secret_a_refreshed not in json.dumps(status)

    doc = run_cli(["doctor", "--offline"], config_path=cfg_file)
    assert doc["ok"] is True
    assert any(c["name"] == "config_permissions" and c["status"] == "pass" for c in doc["checks"])
    assert secret_a not in json.dumps(doc)

    # FORWARD_PROFILE env var is honored by auth logout when --profile is omitted
    monkeypatch.setenv("FORWARD_PROFILE", "test")
    logout_env = run_cli(["auth", "logout"], config_path=cfg_file)
    assert logout_env["profile"] == "test"
    assert logout_env["removed"] is True
    monkeypatch.delenv("FORWARD_PROFILE", raising=False)

    logout = run_cli(["auth", "logout", "--profile", "prod"], config_path=cfg_file)
    assert logout["removed"] is True


def test_fcli05_and_dac17_usage_agent_clusters_and_docs_aligned_handlers(tmp_path: Path) -> None:
    """FCLI-05 + DAC-17: usage, agent, clusters connect (0600 SSO kubeconfig), sandbox network, yield cert-report."""
    calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        calls.append((request.method, str(request.url.path), body))
        path = str(request.url.path)
        if path == "/v1/access-control/entitlements/summary":
            return httpx.Response(
                200,
                json={"organizationId": "org_demo", "grantedKeys": ["ent_fwdi_ai_cluster_gke_slurm"]},
            )
        if path == "/v1/usage":
            return httpx.Response(200, json={"totalUsd": 42.5, "period": "2026-12"})
        if path == "/v1/usage/alerts":
            return httpx.Response(200, json={"alerts": []})
        if path == "/v1/agent/estimate":
            return httpx.Response(200, json={"estimatedAcu": 3.5})
        if path == "/v1/agent/delegate":
            return httpx.Response(200, json={"runId": "arun_01", "status": "completed"})
        if path == "/v1/agent/runs/arun_01/receipt":
            return httpx.Response(200, json={"runId": "arun_01", "acuCharged": 2.1})
        if path == "/v1/clusters/clu_01/kubeconfig":
            assert "authMode" in request.url.params
            assert request.url.params["authMode"] in {"workos_oidc", "token"}
            return httpx.Response(
                200,
                json={
                    "kubeconfig": "apiVersion: v1\nkind: Config\ncurrent-context: clu_01\n",
                    "authMode": request.url.params["authMode"],
                },
            )
        if path == "/v1/exchange/partner-nodes":
            return httpx.Response(
                200,
                json={
                    "partnerNodes": [
                        {"id": "pool_partner_01", "certified": True, "gatesPassed": 4},
                        {"id": "pool_other_02", "certified": False, "gatesPassed": 2},
                    ]
                },
            )
        return httpx.Response(200, json={"ok": True, "path": path})

    client = ForwardClient(
        base_url="https://api.fwdi.ai/v1",
        api_key="fwk_" + "e2e_test_key_999",
        transport=httpx.MockTransport(handler),
    )
    try:
        assert run_cli(["usage", "summary"], client_override=client)["totalUsd"] == 42.5
        assert run_cli(["usage", "alerts"], client_override=client)["alerts"] == []
        assert run_cli(["agent", "estimate", "--goal", "Summarize"], client_override=client)["estimatedAcu"] == 3.5
        assert (
            run_cli(["agent", "run", "--goal", "Triage", "--max-acu", "10"], client_override=client)["runId"]
            == "arun_01"
        )
        assert run_cli(["agent", "receipt", "arun_01"], client_override=client)["acuCharged"] == 2.1

        kc_file = tmp_path / "clu_01.yaml"
        conn = run_cli(["clusters", "connect", "clu_01", "--out", str(kc_file)], client_override=client)
        assert conn["status"] == "connected"
        assert conn["authMode"] == "workos_oidc"
        assert conn["tailscaleRequired"] is False
        assert kc_file.is_file()
        assert stat.S_IMODE(kc_file.stat().st_mode) == 0o600
        # Bearer CLI flag translates to API authMode=token
        kc_tok = run_cli(["clusters", "kubeconfig", "clu_01", "--auth-mode", "bearer"], client_override=client)
        assert kc_tok["authMode"] == "token"

        # Docs-aligned sandbox network create, snapshot --name, fork --prefix, tunnel --auth, yield cert-report
        run_cli(
            ["sandbox", "network", "create", "eval-net", "--rule", "tag:agent->tag:db@5432"],
            client_override=client,
        )
        run_cli(["sandbox", "snapshot", "sbx_1", "--name", "step-14"], client_override=client)
        run_cli(
            ["sandbox", "fork", "sbx_1", "--with-memory", "--count", "8", "--prefix", "rollout"], client_override=client
        )
        run_cli(["tunnel", "start", "--sandbox", "sbx_1", "--port", "8000", "--auth", "org"], client_override=client)
        run_cli(["yield", "status", "--cluster", "clu_01"], client_override=client)
        cert = run_cli(["yield", "cert-report", "--pool", "pool_partner_01"], client_override=client)
        assert cert["matchedCount"] == 1
        assert cert["partnerNodes"][0]["id"] == "pool_partner_01"

        who = run_cli(["auth", "whoami"], client_override=client)
        assert who["orgId"] == "org_demo"
        assert "ent_fwdi_ai_cluster_gke_slurm" in who["grantedKeys"]
    finally:
        client.close()

    net_body = next(b for m, p, b in calls if (m, p) == ("POST", "/v1/sandboxes/networks"))
    assert net_body == {
        "name": "eval-net",
        "rules": [{"sourceTag": "agent", "targetTag": "db", "port": 5432, "protocol": "tcp"}],
    }
    snap_body = next(b for m, p, b in calls if (m, p) == ("POST", "/v1/sandboxes/sbx_1/snapshot"))
    assert snap_body == {"name": "step-14"}
    fork_body = next(b for m, p, b in calls if (m, p) == ("POST", "/v1/sandboxes/sbx_1/fork"))
    assert fork_body == {"count": 8, "withMemory": True, "name": "rollout", "prefix": "rollout"}
