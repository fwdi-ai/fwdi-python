"""Release qualification must detect route and credential drift before upload."""

import runpy
from pathlib import Path

import httpx
import pytest

verify = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" / "verify_release_test.py"))["verify"]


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
