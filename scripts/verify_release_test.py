"""Read-only live TEST gate for an isolated Python SDK release wheel. Emit no tenant data."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from typing import Any

import httpx

from fwdi import ForwardClient

GATEWAY = "https://api.test.fwdi.ai"
CONTROL_PLANE = "https://bff.test.fwdi.ai"
CHECKS: tuple[tuple[str, Callable[[ForwardClient], dict[str, Any]]], ...] = (
    ("jobs", lambda c: c.list_training_jobs()),
    ("artifacts", lambda c: c.list_training_artifacts()),
    ("environments", lambda c: c.list_environments()),
    ("runs", lambda c: c.list_hosted_evals()),
    ("traces", lambda c: c.list_traces(limit=1)),
    ("volumes", lambda c: c.list_volumes()),
    ("templates", lambda c: c.list_templates()),
    ("plans", lambda c: c.get_architect_workspace()),
    ("engagements", lambda c: c.get_reimaginer_workspace()),
    ("clusters", lambda c: c.list_clusters()),
    ("regionalCells", lambda c: c.get_cluster_storage_availability()),
)


def verify(*, token: str, organization: str, transport: httpx.BaseTransport | None = None) -> None:
    """Reject unavailable credentials, route drift and successful non-contract responses."""
    if not token.strip() or not organization.strip():
        raise ValueError("Scoped TEST credentials are required")
    # A control-plane token must never be sent to the inference gateway. The
    # installed client's default mapping is itself part of the contract.
    with ForwardClient(
        base_url=GATEWAY, api_key="", grid_token=token, org_id=organization, timeout=30, transport=transport
    ) as client:
        if client.base_url != GATEWAY or client.grid_base_url != CONTROL_PLANE:
            raise ValueError("Unexpected TEST endpoint")
        if client.health().get("status") != "ok":
            raise RuntimeError("Gateway health failed")
        for field, call in CHECKS:
            response = call(client)
            items = response.get(field) if isinstance(response, dict) else None
            if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
                raise ValueError(f"Unexpected {field} response")
            if field == "environments" and not any(item.get("slug") == "forward/enterprise-bench" for item in items):
                raise ValueError("Missing public benchmark in TEST catalog")
            print(f"TEST {field}: passed")


def main() -> int:
    try:
        verify(token=os.getenv("FWDI_TEST_GRID_TOKEN", ""), organization=os.getenv("FWDI_TEST_ORG_ID", ""))
    except (Exception, SystemExit) as exc:
        # Do not log provider bodies, exception messages, profile values or tokens.
        print(f"Live TEST qualification failed ({type(exc).__name__})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
