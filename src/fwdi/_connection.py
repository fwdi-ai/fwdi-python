"""Shared connection settings for the Python SDK, training client and CLI."""

from __future__ import annotations

import os
from urllib.parse import urlsplit

DEFAULT_BASE_URL = "https://api.fwdi.ai"
DEFAULT_GRID_BASE_URL = "https://bff.fwdi.ai"
KEY_ENV = ("FWDI_API_KEY", "FORWARD_API_KEY", "FORLEX_API_KEY")
BASE_ENV = ("FWDI_BASE_URL", "FORWARD_BASE_URL", "FORWARD_API_BASE")


def env_value(*names: str) -> str | None:
    return next((v for name in names if (v := os.getenv(name, "").strip())), None)


def normalize_base_url(value: str) -> str:
    url = value.strip().rstrip("/").removesuffix("/v1").rstrip("/")
    parts = urlsplit(url)
    if (
        parts.scheme not in {"http", "https"}
        or not parts.hostname
        or parts.username is not None
        or parts.query
        or parts.fragment
    ):
        raise ValueError("base_url must be a non-empty HTTP(S) URL")
    return url


def api_base(base_url: str | None, *, fallback: str | None = None) -> str:
    return normalize_base_url(
        base_url if base_url is not None else env_value(*BASE_ENV) or fallback or DEFAULT_BASE_URL
    )


def control_plane(base: str, override: str | None = None) -> str:
    configured = override if override is not None else env_value("FWDI_GRID_URL", "FORWARD_GRID_URL")
    if configured is not None:
        return normalize_base_url(configured)
    return default_control_plane(base)


def default_control_plane(base: str) -> str:
    url = normalize_base_url(base)
    return {
        "http://127.0.0.1:8080": "http://127.0.0.1:8090",
        DEFAULT_BASE_URL: DEFAULT_GRID_BASE_URL,
        "https://api.forwardintelligence.ai": DEFAULT_GRID_BASE_URL,
        "https://api.test.fwdi.ai": "https://bff.test.fwdi.ai",
    }.get(url, url)


def grid_credential(grid_token: str | None, key: str) -> str:
    return grid_token.strip() if grid_token is not None else env_value("FWDI_GRID_TOKEN", "FORWARD_GRID_TOKEN") or key


def api_credential(api_key: str | None) -> str:
    # An explicit empty credential disables ambient authentication.
    return api_key.strip() if api_key is not None else env_value(*KEY_ENV) or ""


def organization(org_id: str | None) -> str | None:
    return (org_id.strip() or None) if org_id is not None else env_value("FWDI_ORG_ID", "FORWARD_ORG_ID")


def headers(credential: str, org_id: str | None) -> dict[str, str]:
    result = {"Authorization": f"Bearer {credential.strip()}"} if credential.strip() else {}
    if org_id:
        result.update({"X-Organization-Id": org_id, "X-Forward-Org-Id": org_id})
    return result
