"""Shared connection settings for the Python SDK, training client and CLI."""

from __future__ import annotations

import os
from urllib.parse import urlsplit

DEFAULT_BASE_URL = "https://api.fwdi.ai"
DEFAULT_GRID_BASE_URL = "https://bff.fwdi.ai"
KEY_ENV = ("FWDI_API_KEY", "FORWARD_API_KEY", "FORLEX_API_KEY")
BASE_ENV = ("FWDI_BASE_URL", "FORWARD_BASE_URL", "FORWARD_API_BASE")
REGION_ENV = ("FWDI_REGION", "FORWARD_REGION")
TARGET_REGION_ENV = ("FWDI_TARGET_REGION", "FWDI_PLACEMENT_ZONE")
TARGET_REGION_HEADER = "X-Fwdi-Target-Region"
EXECUTION_REGION_HEADER = "X-Fwdi-Execution-Region"
RESIDENCY_MODE_HEADER = "X-Fwdi-Residency-Mode"
SDK_VERSION = "0.11.0"
SDK_USER_AGENT = f"fwdi-sdk-python/{SDK_VERSION}"

_REGIONAL_ENDPOINT_MAP: dict[str, tuple[tuple[str, str], tuple[str, str]]] = {
    "eu": (
        ("https://eu.api.fwdi.ai", "https://eu.bff.fwdi.ai"),
        ("https://eu.api.test.fwdi.ai", "https://eu.bff.test.fwdi.ai"),
    ),
    "eu-west-1": (
        ("https://eu.api.fwdi.ai", "https://eu.bff.fwdi.ai"),
        ("https://eu.api.test.fwdi.ai", "https://eu.bff.test.fwdi.ai"),
    ),
    "europe-west4": (
        ("https://eu.api.fwdi.ai", "https://eu.bff.fwdi.ai"),
        ("https://eu.api.test.fwdi.ai", "https://eu.bff.test.fwdi.ai"),
    ),
    "euw4": (
        ("https://eu.api.fwdi.ai", "https://eu.bff.fwdi.ai"),
        ("https://eu.api.test.fwdi.ai", "https://eu.bff.test.fwdi.ai"),
    ),
    "us": (
        ("https://us.api.fwdi.ai", "https://us.bff.fwdi.ai"),
        ("https://api.test.fwdi.ai", "https://bff.test.fwdi.ai"),
    ),
    "us-west-2": (
        ("https://us.api.fwdi.ai", "https://us.bff.fwdi.ai"),
        ("https://api.test.fwdi.ai", "https://bff.test.fwdi.ai"),
    ),
    "us-central1": (
        ("https://us.api.fwdi.ai", "https://us.bff.fwdi.ai"),
        ("https://api.test.fwdi.ai", "https://bff.test.fwdi.ai"),
    ),
    "usc1": (
        ("https://us.api.fwdi.ai", "https://us.bff.fwdi.ai"),
        ("https://api.test.fwdi.ai", "https://bff.test.fwdi.ai"),
    ),
    "br": (
        ("https://br.api.fwdi.ai", "https://br.bff.fwdi.ai"),
        ("https://br.api.test.fwdi.ai", "https://br.bff.test.fwdi.ai"),
    ),
    "sa-east-1": (
        ("https://br.api.fwdi.ai", "https://br.bff.fwdi.ai"),
        ("https://br.api.test.fwdi.ai", "https://br.bff.test.fwdi.ai"),
    ),
    "southamerica-east1": (
        ("https://br.api.fwdi.ai", "https://br.bff.fwdi.ai"),
        ("https://br.api.test.fwdi.ai", "https://br.bff.test.fwdi.ai"),
    ),
    "sae1": (
        ("https://br.api.fwdi.ai", "https://br.bff.fwdi.ai"),
        ("https://br.api.test.fwdi.ai", "https://br.bff.test.fwdi.ai"),
    ),
    "apac": (
        ("https://apac.api.fwdi.ai", "https://apac.bff.fwdi.ai"),
        ("https://apac.api.test.fwdi.ai", "https://apac.bff.test.fwdi.ai"),
    ),
    "ap-northeast-1": (
        ("https://apac.api.fwdi.ai", "https://apac.bff.fwdi.ai"),
        ("https://apac.api.test.fwdi.ai", "https://apac.bff.test.fwdi.ai"),
    ),
    "asia-northeast1": (
        ("https://apac.api.fwdi.ai", "https://apac.bff.fwdi.ai"),
        ("https://apac.api.test.fwdi.ai", "https://apac.bff.test.fwdi.ai"),
    ),
    "asne1": (
        ("https://apac.api.fwdi.ai", "https://apac.bff.fwdi.ai"),
        ("https://apac.api.test.fwdi.ai", "https://apac.bff.test.fwdi.ai"),
    ),
}


def resolve_regional_endpoints(region: str, *, is_test_env: bool = False) -> tuple[str, str] | None:
    """Resolve canonical regional `(api_base_url, grid_base_url)` endpoints (`ENG-11160`)."""
    cleaned = region.strip().lower()
    if cleaned.endswith("-test"):
        cleaned = cleaned[: -len("-test")]
        is_test_env = True
    entry = _REGIONAL_ENDPOINT_MAP.get(cleaned)
    if entry is None:
        return None
    return entry[1] if is_test_env else entry[0]


def resolve_target_region(target_region: str | None = None, placement_zone: str | None = None) -> str | None:
    """Resolve explicit `X-Fwdi-Target-Region` from arguments or ambient env (`ENG-11160`)."""
    for candidate in (target_region, placement_zone):
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return env_value(*TARGET_REGION_ENV)


def resolve_client_endpoints(
    *,
    base_url: str | None = None,
    grid_base_url: str | None = None,
    auth_url: str | None = None,
    home_region: str | None = None,
    endpoint_region: str | None = None,
    target_region: str | None = None,
    placement_zone: str | None = None,
) -> tuple[str, str, str | None]:
    """Resolve `(api_base_url, grid_base_url, effective_target_region)` with EU/US/BR/APAC residency routing."""
    resolved_target = resolve_target_region(target_region, placement_zone)
    explicit_base = base_url if base_url is not None else env_value(*BASE_ENV)
    explicit_grid = grid_base_url if grid_base_url is not None else env_value("FWDI_GRID_URL", "FORWARD_GRID_URL")
    preset_region = (endpoint_region or "").strip() or env_value(*REGION_ENV)

    is_test = any(isinstance(u, str) and "test." in u for u in (explicit_base, explicit_grid, auth_url)) or (
        isinstance(preset_region, str) and preset_region.lower().endswith("-test")
    )

    target_pair = resolve_regional_endpoints(resolved_target, is_test_env=is_test) if resolved_target else None
    preset_pair = resolve_regional_endpoints(preset_region, is_test_env=is_test) if preset_region else None
    home_pair = resolve_regional_endpoints(home_region, is_test_env=is_test) if home_region else None

    if explicit_base is not None:
        api = normalize_base_url(explicit_base)
    elif target_pair is not None:
        api = target_pair[0]
    elif preset_pair is not None:
        api = preset_pair[0]
    elif home_pair is not None:
        api = home_pair[0]
    else:
        api = DEFAULT_BASE_URL

    if explicit_grid is not None:
        grid = normalize_base_url(explicit_grid)
    elif target_pair is not None:
        grid = target_pair[1]
    elif preset_pair is not None:
        grid = preset_pair[1]
    elif home_pair is not None:
        grid = home_pair[1]
    else:
        grid = default_control_plane(api)

    return api, grid, resolved_target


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
        "https://us.api.fwdi.ai": "https://us.bff.fwdi.ai",
        "https://eu.api.fwdi.ai": "https://eu.bff.fwdi.ai",
        "https://eu.api.test.fwdi.ai": "https://eu.bff.test.fwdi.ai",
        "https://br.api.fwdi.ai": "https://br.bff.fwdi.ai",
        "https://br.api.test.fwdi.ai": "https://br.bff.test.fwdi.ai",
        "https://apac.api.fwdi.ai": "https://apac.bff.fwdi.ai",
        "https://apac.api.test.fwdi.ai": "https://apac.bff.test.fwdi.ai",
    }.get(url, url)


def grid_credential(grid_token: str | None, key: str) -> str:
    return grid_token.strip() if grid_token is not None else env_value("FWDI_GRID_TOKEN", "FORWARD_GRID_TOKEN") or key


def api_credential(api_key: str | None) -> str:
    # An explicit empty credential disables ambient authentication.
    return api_key.strip() if api_key is not None else env_value(*KEY_ENV) or ""


def organization(org_id: str | None) -> str | None:
    return (org_id.strip() or None) if org_id is not None else env_value("FWDI_ORG_ID", "FORWARD_ORG_ID")


def headers(
    credential: str,
    org_id: str | None,
    *,
    target_region: str | None = None,
) -> dict[str, str]:
    result: dict[str, str] = {"User-Agent": SDK_USER_AGENT}
    if credential.strip():
        result["Authorization"] = f"Bearer {credential.strip()}"
    if org_id:
        result.update({"X-Organization-Id": org_id, "X-Forward-Org-Id": org_id})
    if target_region and target_region.strip():
        result[TARGET_REGION_HEADER] = target_region.strip()
    return result
