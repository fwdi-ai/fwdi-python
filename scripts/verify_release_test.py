"""Read-only live TEST gate for an isolated release wheel. Emit no tenant data."""

from __future__ import annotations

import os
import sys

import httpx

from fwdi import ForwardClient, run_cli

GATEWAY = "https://api.test.fwdi.ai"
CONTROL_PLANE = "https://bff.test.fwdi.ai"
CHECKS = (
    (("train", "list"), "jobs"),
    (("train", "artifacts", "list"), "artifacts"),
    (("env", "list"), "environments"),
    (("eval", "list"), "runs"),
    (("traces", "list", "--limit", "1"), "traces"),
    (("volumes", "list"), "volumes"),
    (("templates", "list"), "templates"),
    (("architect", "workspace"), "plans"),
    (("reimaginer", "workspace"), "engagements"),
    (("clusters", "list"), "clusters"),
    (("clusters", "storage", "availability"), "regionalCells"),
)


def verify(*, token: str, organization: str, transport: httpx.BaseTransport | None = None) -> None:
    """Reject unavailable credentials, route drift and successful non-contract responses."""
    if not token.strip() or not organization.strip():
        raise ValueError("Scoped TEST credentials are required")
    # A control-plane token must never be sent to the inference gateway. The
    # installed client's default mapping is itself part of the contract.
    with ForwardClient(
        base_url=GATEWAY, api_key="", grid_token=token, org_id=organization, timeout=15, transport=transport
    ) as client:
        if client.base_url != GATEWAY or client.grid_base_url != CONTROL_PLANE:
            raise ValueError("Unexpected TEST endpoint")
        if client.health().get("status") != "ok":
            raise RuntimeError("Gateway health failed")
        for args, field in CHECKS:
            response = run_cli(args, client_override=client)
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
