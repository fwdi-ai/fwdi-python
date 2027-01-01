"""Release and nightly live-TEST qualification must detect route and credential drift."""

from __future__ import annotations

import runpy
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
_LIVE_GATE = runpy.run_path(str(REPO_ROOT / "scripts" / "verify_release_test.py"))
verify = _LIVE_GATE["verify"]
main_entry = _LIVE_GATE["main"]


def test_release_smoke_uses_read_only_test_routes_and_scopes_only_the_control_plane(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("FWDI_API_KEY", "unrelated")
    paths: list[str] = []

    def serve(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        if request.url.host == "api.test.fwdi.ai":
            assert request.url.path == "/health" and "Authorization" not in request.headers
            return httpx.Response(200, json={"status": "ok"})
        assert request.url.host == "bff.test.fwdi.ai"
        assert request.headers["Authorization"] == "Bearer scoped-test"
        assert request.headers["X-Organization-Id"] == "org_qa"
        paths.append(request.url.path)
        if request.url.path == "/v1/traces":
            assert request.url.params["limit"] == "1"
        data = {
            "/v1/training/jobs": {"jobs": []},
            "/v1/training/artifacts": {"artifacts": []},
            "/v1/environments": {"environments": [{"slug": "forward/enterprise-bench"}]},
            "/v1/evaluations/hosted": {"runs": []},
            "/v1/traces": {"traces": [{"prompt": "private example"}]},
            "/v1/volumes": {"volumes": []},
            "/v1/templates": {"templates": []},
            "/v1/agents/architect/workspace": {"plans": [], "apps": []},
            "/v1/agents/reimaginer/workspace": {"engagements": []},
            "/v1/clusters": {"clusters": []},
            "/v1/clusters/storage-availability": {"regionalCells": []},
        }
        return httpx.Response(200, json=data[request.url.path])

    verify(token="scoped-test", organization="org_qa", transport=httpx.MockTransport(serve))
    assert len(set(paths)) == 11
    output = capsys.readouterr()
    assert all(v not in output.out + output.err for v in ("private example", "org_qa", "scoped-test"))


def test_live_qualification_rejects_missing_scope_or_redirected_origin(monkeypatch: pytest.MonkeyPatch) -> None:
    never = httpx.MockTransport(lambda _: pytest.fail("must fail before any network request"))
    with pytest.raises(ValueError, match="credentials"):
        verify(token="scoped-test", organization=" ", transport=never)
    monkeypatch.setenv("FWDI_GRID_URL", "https://bff.fwdi.ai")
    with pytest.raises(ValueError, match="endpoint"):
        verify(token="scoped-test", organization="org_qa", transport=never)


def test_success_status_with_invalid_api_payload_blocks_publication() -> None:
    def serve(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"status": "ok"})

    with pytest.raises(ValueError, match="jobs"):
        verify(token="scoped-test", organization="org_qa", transport=httpx.MockTransport(serve))


def test_environments_check_requires_public_benchmark_and_object_items() -> None:
    def serve(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.test.fwdi.ai":
            return httpx.Response(200, json={"status": "ok"})
        data = {
            "/v1/training/jobs": {"jobs": []},
            "/v1/training/artifacts": {"artifacts": []},
            "/v1/environments": {"environments": [{"slug": "other/env"}]},
        }
        return httpx.Response(200, json=data[request.url.path])

    with pytest.raises(ValueError, match="benchmark"):
        verify(token="scoped-test", organization="org_qa", transport=httpx.MockTransport(serve))


def test_main_redacts_failure_details_and_returns_nonzero(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("FWDI_TEST_GRID_TOKEN", "secret-token-should-not-leak")
    monkeypatch.setenv("FWDI_TEST_ORG_ID", "")
    rc = main_entry()
    assert rc == 1
    captured = capsys.readouterr()
    assert "Live TEST qualification failed (ValueError)" in captured.err
    assert "secret-token-should-not-leak" not in captured.out + captured.err


def test_nightly_live_test_workflow_matches_release_gate_invariants() -> None:
    workflow_path = REPO_ROOT / ".github" / "workflows" / "live-test-nightly.yml"
    raw = workflow_path.read_text(encoding="utf-8")
    doc: dict[Any, Any] = yaml.safe_load(raw)

    triggers = doc.get(True) or doc.get("on")
    assert isinstance(triggers, dict)
    assert "schedule" in triggers
    assert any(item.get("cron") == "42 6 * * *" for item in triggers["schedule"])
    assert "workflow_dispatch" in triggers

    jobs = doc["jobs"]
    assert set(jobs.keys()) == {"build-wheel", "qualify-live-test"}

    build_job = jobs["build-wheel"]
    assert build_job["if"] == "github.repository == 'fwdi-ai/fwdi-python'"
    build_runs = "\n".join(str(step.get("run", "")) for step in build_job["steps"])
    assert 'test "$GITHUB_REF" = refs/heads/test || test "$GITHUB_REF" = refs/heads/main' in build_runs
    assert "scripts/scan_dist_artifacts.py dist/fwdi" in build_runs

    qualify_job = jobs["qualify-live-test"]
    assert qualify_job["environment"] == "sdk-live-test"
    assert qualify_job["needs"] == "build-wheel"
    qualify_runs = "\n".join(str(step.get("run", "")) for step in qualify_job["steps"])
    assert '"$RUNNER_TEMP/candidate/bin/python" -I scripts/verify_release_test.py' in qualify_runs
