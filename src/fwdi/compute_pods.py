"""Forward Compute Pods (`fwdi pods` / `fwdi compute pods`) typed SDK models, sync/async sub-clients, and CLI.

Covers RFC Section 4.1 & 4.2 contracts (kept distinct from Forward Sandboxes):
- Live worldwide GPU + CPU dynamic Spot and On-Demand availability (`GET /v1/compute/availability`)
- Compute Pod lifecycle (`POST /v1/compute/pods`, `GET /v1/compute/pods`, `GET /v1/compute/pods/{pod_id}`,
  `DELETE /v1/compute/pods/{pod_id}`)
- Remote command execution (`POST /v1/compute/pods/{pod_id}/exec`)
- Short-lived SSH certificate / endpoint minting (`POST /v1/compute/pods/{pod_id}/ssh-token`)
- Port & tunnel inspection (`GET /v1/compute/pods/{pod_id}/ports` with pod-detail fallback)
- Client-side fail-closed CIDR allowlist validation for SSH and raw TCP ports
"""

from __future__ import annotations

import ipaddress
import json
import os
import re
import shlex
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote, urlparse

import httpx
from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

from fwdi.contracts import parse_size_gib

ComputeKind = Literal["gpu", "cpu"]
ComputeAvailabilityKind = Literal["gpu", "cpu", "all"]
CapacityType = Literal["spot", "on_demand", "flex_start", "auto_cheapest"]
AvailabilityCapacityType = Literal["spot", "on_demand", "flex_start", "all"]
InterruptionPolicy = Literal["terminate", "requeue", "checkpoint_and_requeue"]
ComputeCloud = Literal["any", "gcp", "aws"]
ComputeResidency = Literal["us_only", "eu_gdpr", "br_lgpd", "apac", "global"]
ComputeArch = Literal["amd64", "arm64"]
PortProtocol = Literal["http", "tcp"]
HttpPortAuth = Literal["org", "public"]

_SAFE_RESOURCE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,255}$")
_PORT_SPEC_RE = re.compile(r"^(\d+)(?:[:/](http|tcp)(?::(.*))?)?$", re.IGNORECASE)
_CALLER_IP_ENV_VARS: tuple[str, ...] = ("FWDI_MY_IP", "FWDI_CALLER_IP", "FORWARD_MY_IP")
_PUBLIC_IP_ECHO_URL = "https://api.ipify.org"


def _has_control_chars(value: str) -> bool:
    return any(ord(ch) < 32 or ord(ch) == 127 for ch in value)


def validate_pod_resource_id(value: str, *, field_name: str = "pod_id") -> str:
    """Validate a Compute Pod or Sandbox identifier fail-closed and return its URL-encoded path segment."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"INVALID_{field_name.upper()}: {field_name} must be a non-empty string.")
    if value != value.strip() or _has_control_chars(value):
        raise ValueError(f"INVALID_{field_name.upper()}: {field_name} must not contain whitespace or control chars.")
    if ".." in value or "/" in value or "\\" in value or not _SAFE_RESOURCE_ID_RE.fullmatch(value):
        raise ValueError(f"INVALID_{field_name.upper()}: unsafe or invalid {field_name} {value!r}.")
    return quote(value, safe="")


def validate_cidr_allowlist(
    cidrs: Sequence[str] | None,
    *,
    field_name: str = "allowedCidrs",
    allow_empty: bool = False,
) -> list[str]:
    """Validate a CIDR IP allowlist fail-closed, requiring explicit `/prefix` notation."""
    if cidrs is None:
        if allow_empty:
            return []
        raise ValueError(
            f"ALLOWLIST_REQUIRED: {field_name} must be a non-empty list of valid CIDRs "
            "(for example ['203.0.113.7/32'] or ['198.51.100.0/24'])."
        )
    if isinstance(cidrs, (str, bytes)):
        raise ValueError(f"INVALID_CIDR_ALLOWLIST: {field_name} must be a sequence of CIDR strings, not a bare string.")
    normalized: list[str] = []
    seen: set[str] = set()
    for raw in cidrs:
        if not isinstance(raw, str) or not raw.strip() or _has_control_chars(raw):
            raise ValueError(f"INVALID_CIDR: {field_name} contains an invalid entry {raw!r}.")
        cleaned = raw.strip()
        if "/" not in cleaned:
            raise ValueError(
                f"INVALID_CIDR: {field_name} entry {cleaned!r} must use explicit CIDR notation "
                "(for example '203.0.113.7/32' or '2001:db8::1/128')."
            )
        try:
            network = ipaddress.ip_network(cleaned, strict=False)
        except ValueError as exc:
            raise ValueError(f"INVALID_CIDR: malformed CIDR {cleaned!r} in {field_name}: {exc}") from exc
        canon = str(network)
        if canon not in seen:
            seen.add(canon)
            normalized.append(canon)
    if not normalized and not allow_empty:
        raise ValueError(
            f"ALLOWLIST_REQUIRED: {field_name} must be non-empty and contain valid CIDRs "
            "(for example ['203.0.113.7/32'])."
        )
    return normalized


def format_ip_as_cidr(raw: str) -> str:
    """Convert a bare IPv4/IPv6 address to a single-host CIDR (`/32` or `/128`), or normalize an existing CIDR."""
    if not isinstance(raw, str) or not raw.strip() or _has_control_chars(raw):
        raise ValueError(f"INVALID_IP: caller IP must be a non-empty IP address or CIDR string, got {raw!r}.")
    cleaned = raw.strip()
    if "/" in cleaned:
        return validate_cidr_allowlist([cleaned], field_name="callerIp")[0]
    try:
        addr = ipaddress.ip_address(cleaned)
    except ValueError as exc:
        raise ValueError(f"INVALID_IP: malformed IP address {cleaned!r}: {exc}") from exc
    prefix = 32 if isinstance(addr, ipaddress.IPv4Address) else 128
    return f"{addr}/{prefix}"


def _fetch_caller_public_ip() -> str:
    """Query a public IP echo endpoint to detect the caller's egress IP."""
    resp = httpx.get(_PUBLIC_IP_ECHO_URL, timeout=3.0)
    resp.raise_for_status()
    return resp.text.strip()


def resolve_caller_cidr(
    *,
    explicit_ip: str | None = None,
    env: Mapping[str, str] | None = None,
    fetcher: Callable[[], str] | None = None,
) -> str:
    """Resolve the caller's IP as a `/32` (IPv4) or `/128` (IPv6) CIDR for SSH/TCP allowlists.

    Resolution order:
    1. ``explicit_ip`` if provided directly.
    2. Environment variables ``FWDI_MY_IP``, ``FWDI_CALLER_IP``, or ``FORWARD_MY_IP``.
    3. Public IP lookup via ``fetcher`` (defaults to ``https://api.ipify.org``).
    """
    if explicit_ip is not None and explicit_ip.strip():
        return format_ip_as_cidr(explicit_ip)
    env_map = os.environ if env is None else env
    for var_name in _CALLER_IP_ENV_VARS:
        val = (env_map.get(var_name) or "").strip()
        if val:
            return format_ip_as_cidr(val)
    resolve_fn = fetcher or _fetch_caller_public_ip
    try:
        detected = resolve_fn()
    except Exception as exc:
        raise ValueError(
            "CALLER_IP_RESOLVE_FAILED: could not detect caller public IP automatically; "
            "pass --ssh-allow-cidr <IP>/32 (or --allow-cidr <IP>/32), --my-ip <IP>, or set FWDI_MY_IP."
        ) from exc
    return format_ip_as_cidr(detected)


def resolve_ssh_public_key(raw: str | None, *, fallback_default: bool = False) -> str | None:
    """Resolve an inline SSH public key string or path to a `.pub` file."""
    if raw is not None:
        cleaned = raw.strip()
        if not cleaned:
            raise ValueError("INVALID_SSH_KEY: SSH public key cannot be empty.")
        candidate = Path(cleaned).expanduser()
        if candidate.is_file():
            content = candidate.read_text(encoding="utf-8").strip()
            if not content:
                raise ValueError(f"INVALID_SSH_KEY: SSH public key file '{candidate}' is empty.")
            return content
        if cleaned.startswith(("/", "~/", "./", "../")) or cleaned.endswith(".pub"):
            raise FileNotFoundError(f"SSH public key file not found: {candidate}")
        return cleaned
    if fallback_default:
        for default_path in (Path.home() / ".ssh" / "id_ed25519.pub", Path.home() / ".ssh" / "id_rsa.pub"):
            if default_path.is_file():
                try:
                    content = default_path.read_text(encoding="utf-8").strip()
                    if content:
                        return content
                except OSError:
                    continue
    return None


def parse_env_spec(raw: str) -> tuple[str, str]:
    """Parse a CLI `--env KEY=VALUE` specification."""
    if "=" not in raw:
        raise ValueError(f"INVALID_ENV_SPEC: expected KEY=VALUE, got {raw!r}.")
    key, value = raw.split("=", 1)
    clean_key = key.strip()
    if not clean_key:
        raise ValueError(f"INVALID_ENV_SPEC: environment variable name cannot be empty in {raw!r}.")
    return clean_key, value


def parse_secret_ref_spec(raw: str) -> ComputePodSecretRef:
    """Parse a CLI `--secret-ref ENV_VAR=SECRET_NAME` specification."""
    if "=" not in raw:
        raise ValueError(f"INVALID_SECRET_REF: expected ENV_VAR=SECRET_NAME, got {raw!r}.")
    env_var, secret_name = raw.split("=", 1)
    return ComputePodSecretRef(env_var=env_var.strip(), secret_name=secret_name.strip())


def parse_command_spec(raw: str) -> list[str]:
    """Parse a CLI `--command` string (JSON array or shell-split command line) into argv tokens."""
    cleaned = raw.strip()
    if not cleaned:
        raise ValueError("INVALID_COMMAND: --command must not be empty.")
    if cleaned.startswith("["):
        parsed = json.loads(cleaned)
        if not isinstance(parsed, list) or not parsed or not all(isinstance(tok, str) and tok for tok in parsed):
            raise ValueError("INVALID_COMMAND: JSON --command must be a non-empty list of strings.")
        return list(parsed)
    tokens = shlex.split(cleaned)
    if not tokens:
        raise ValueError("INVALID_COMMAND: --command must contain at least one token.")
    return tokens


def format_ssh_command_from_endpoint(
    endpoint: str | None,
    *,
    host: str | None = None,
    port: int | None = None,
    username: str | None = None,
    identity_file: str | None = None,
    certificate_file: str | None = None,
) -> str | None:
    """Build a copy-pasteable `ssh` command from either structured host/port/user or an `ssh://` URL."""
    resolved_host = host
    resolved_port = port
    resolved_user = username
    if endpoint and (not resolved_host or resolved_port is None or not resolved_user):
        parsed = urlparse(endpoint if "://" in endpoint else f"ssh://{endpoint}")
        if not resolved_host and parsed.hostname:
            resolved_host = parsed.hostname
        if resolved_port is None and parsed.port is not None:
            resolved_port = parsed.port
        if not resolved_user and parsed.username:
            resolved_user = parsed.username
    if not resolved_host:
        return None
    parts = ["ssh"]
    if resolved_port is not None and resolved_port != 22:
        parts.extend(["-p", str(int(resolved_port))])
    if identity_file:
        parts.extend(["-i", identity_file])
    if certificate_file:
        parts.extend(["-o", f"CertificateFile={certificate_file}"])
    target = f"{resolved_user}@{resolved_host}" if resolved_user else resolved_host
    parts.append(target)
    return shlex.join(parts)


class ComputePodSecretRef(BaseModel):
    """Secret reference injected into a Compute Pod environment variable."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    env_var: str = Field(
        ...,
        validation_alias=AliasChoices("env_var", "envVar"),
        serialization_alias="envVar",
        min_length=1,
    )
    secret_name: str = Field(
        ...,
        validation_alias=AliasChoices("secret_name", "secretName"),
        serialization_alias="secretName",
        min_length=1,
    )

    @field_validator("env_var", "secret_name")
    @classmethod
    def _validate_non_empty(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("Secret reference envVar and secretName must be non-empty.")
        return clean


class ComputePodPort(BaseModel):
    """Exposed HTTP/WS or raw TCP port declaration (and observed runtime endpoint) for a Compute Pod."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    port: int = Field(..., ge=1, le=65535)
    protocol: PortProtocol = "http"
    auth: HttpPortAuth | None = None
    allowed_cidrs: list[str] | None = Field(
        default=None,
        validation_alias=AliasChoices("allowed_cidrs", "allowedCidrs"),
        serialization_alias="allowedCidrs",
    )
    url: str | None = None
    host: str | None = None
    external_port: int | None = Field(
        default=None,
        validation_alias=AliasChoices("external_port", "externalPort"),
        serialization_alias="externalPort",
    )
    endpoint: str | None = None
    status: str | None = None

    @model_validator(mode="after")
    def _validate_protocol_and_allowlist(self) -> ComputePodPort:
        if self.protocol == "tcp":
            self.allowed_cidrs = validate_cidr_allowlist(
                self.allowed_cidrs,
                field_name=f"ports[{self.port}].allowedCidrs",
                allow_empty=False,
            )
            if self.auth is not None:
                raise ValueError(
                    f"INVALID_PORT_SPEC: raw TCP port {self.port} uses IP allowlists (allowedCidrs), not HTTP auth."
                )
        else:
            if self.auth is None:
                self.auth = "org"
            if self.allowed_cidrs is not None:
                if len(self.allowed_cidrs) == 0:
                    self.allowed_cidrs = None
                else:
                    self.allowed_cidrs = validate_cidr_allowlist(
                        self.allowed_cidrs,
                        field_name=f"ports[{self.port}].allowedCidrs",
                        allow_empty=False,
                    )
        return self


class ComputePodVolumeMount(BaseModel):
    """Persistent `/v1/volumes` mount attached to a Compute Pod."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    volume_id: str = Field(
        ...,
        validation_alias=AliasChoices("volume_id", "volumeId"),
        serialization_alias="volumeId",
        min_length=1,
    )
    mount_path: str = Field(
        ...,
        validation_alias=AliasChoices("mount_path", "mountPath"),
        serialization_alias="mountPath",
        min_length=1,
    )
    read_only: bool = Field(
        default=False,
        validation_alias=AliasChoices("read_only", "readOnly"),
        serialization_alias="readOnly",
    )

    @field_validator("volume_id")
    @classmethod
    def _validate_volume_id(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("volumeId must be non-empty.")
        return clean

    @field_validator("mount_path")
    @classmethod
    def _validate_mount_path(cls, value: str) -> str:
        clean = value.strip()
        if not clean or not clean.startswith("/"):
            raise ValueError(f"INVALID_VOLUME_MOUNT: mountPath {value!r} must be an absolute container path.")
        return clean


class CreateComputePodRequest(BaseModel):
    """Request payload for `POST /v1/compute/pods` (RFC Section 4.1)."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    name: str | None = None
    image: str = Field(..., min_length=1)
    image_pull_secret_ref: str | None = Field(
        default=None,
        validation_alias=AliasChoices("image_pull_secret_ref", "imagePullSecretRef"),
        serialization_alias="imagePullSecretRef",
    )
    compute_kind: ComputeKind = Field(
        default="gpu",
        validation_alias=AliasChoices("compute_kind", "computeKind"),
        serialization_alias="computeKind",
    )
    sku_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("sku_id", "skuId"),
        serialization_alias="skuId",
    )
    gpu_count: int | None = Field(
        default=None,
        validation_alias=AliasChoices("gpu_count", "gpuCount"),
        serialization_alias="gpuCount",
    )
    vcpus: int | None = Field(default=None, ge=1)
    memory_gib: int | float | None = Field(
        default=None,
        validation_alias=AliasChoices("memory_gib", "memoryGib"),
        serialization_alias="memoryGib",
        gt=0,
    )
    arch: ComputeArch | None = None
    ephemeral_disk_gib: int | None = Field(
        default=None,
        validation_alias=AliasChoices("ephemeral_disk_gib", "ephemeralDiskGib"),
        serialization_alias="ephemeralDiskGib",
        ge=1,
    )
    capacity_type: CapacityType = Field(
        default="spot",
        validation_alias=AliasChoices("capacity_type", "capacityType"),
        serialization_alias="capacityType",
    )
    interruption_policy: InterruptionPolicy = Field(
        default="terminate",
        validation_alias=AliasChoices("interruption_policy", "interruptionPolicy"),
        serialization_alias="interruptionPolicy",
    )
    max_hourly_price_usd: float | None = Field(
        default=None,
        validation_alias=AliasChoices("max_hourly_price_usd", "maxHourlyPriceUsd"),
        serialization_alias="maxHourlyPriceUsd",
        gt=0,
    )
    price_quote_token: str | None = Field(
        default=None,
        validation_alias=AliasChoices("price_quote_token", "priceQuoteToken"),
        serialization_alias="priceQuoteToken",
    )
    allow_fallback_to_on_demand: bool = Field(
        default=False,
        validation_alias=AliasChoices("allow_fallback_to_on_demand", "allowFallbackToOnDemand"),
        serialization_alias="allowFallbackToOnDemand",
    )
    cloud: ComputeCloud | None = None
    residency: ComputeResidency | None = None
    region: str | None = None
    command: list[str] | None = None
    args: list[str] | None = None
    env: dict[str, str] | None = None
    secret_refs: list[ComputePodSecretRef] | None = Field(
        default=None,
        validation_alias=AliasChoices("secret_refs", "secretRefs"),
        serialization_alias="secretRefs",
    )
    ports: list[ComputePodPort] | None = None
    volume_mounts: list[ComputePodVolumeMount] | None = Field(
        default=None,
        validation_alias=AliasChoices("volume_mounts", "volumeMounts"),
        serialization_alias="volumeMounts",
    )
    ssh_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices("ssh_enabled", "sshEnabled"),
        serialization_alias="sshEnabled",
    )
    ssh_public_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("ssh_public_key", "sshPublicKey"),
        serialization_alias="sshPublicKey",
    )
    ssh_allowed_cidrs: list[str] | None = Field(
        default=None,
        validation_alias=AliasChoices("ssh_allowed_cidrs", "sshAllowedCidrs"),
        serialization_alias="sshAllowedCidrs",
    )

    @field_validator("image")
    @classmethod
    def _validate_image(cls, value: str) -> str:
        clean = value.strip()
        if not clean:
            raise ValueError("INVALID_IMAGE: image must be a non-empty OCI image reference.")
        return clean

    @model_validator(mode="after")
    def _validate_pod_invariants(self) -> CreateComputePodRequest:
        if self.compute_kind == "cpu":
            if self.gpu_count is not None and self.gpu_count > 0:
                raise ValueError("INVALID_COMPUTE_SPEC: CPU compute pods (computeKind='cpu') cannot set gpuCount > 0.")
            if self.gpu_count == 0:
                self.gpu_count = None
        else:
            if self.gpu_count is not None and self.gpu_count < 1:
                raise ValueError("INVALID_COMPUTE_SPEC: GPU compute pods require gpuCount >= 1.")

        if self.ssh_enabled:
            self.ssh_allowed_cidrs = validate_cidr_allowlist(
                self.ssh_allowed_cidrs,
                field_name="sshAllowedCidrs",
                allow_empty=False,
            )
        elif self.ssh_allowed_cidrs is not None:
            if len(self.ssh_allowed_cidrs) == 0:
                self.ssh_allowed_cidrs = None
            else:
                self.ssh_allowed_cidrs = validate_cidr_allowlist(
                    self.ssh_allowed_cidrs,
                    field_name="sshAllowedCidrs",
                    allow_empty=False,
                )

        if self.ports:
            seen_ports: set[tuple[int, str]] = set()
            for port_cfg in self.ports:
                key = (port_cfg.port, port_cfg.protocol)
                if key in seen_ports:
                    raise ValueError(
                        f"DUPLICATE_PORT: port {port_cfg.port}/{port_cfg.protocol} declared more than once."
                    )
                seen_ports.add(key)

        return self

    def to_api_payload(self) -> dict[str, Any]:
        """Serialize request to the canonical camelCase wire JSON payload."""
        return self.model_dump(by_alias=True, exclude_none=True)


class ComputePod(BaseModel):
    """Typed Forward Compute Pod record returned by `/v1/compute/pods` endpoints."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    id: str
    name: str | None = None
    organization_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("organization_id", "organizationId"),
        serialization_alias="organizationId",
    )
    status: str = "provisioning"
    image: str | None = None
    image_pull_secret_ref: str | None = Field(
        default=None,
        validation_alias=AliasChoices("image_pull_secret_ref", "imagePullSecretRef"),
        serialization_alias="imagePullSecretRef",
    )
    compute_kind: str = Field(
        default="gpu",
        validation_alias=AliasChoices("compute_kind", "computeKind"),
        serialization_alias="computeKind",
    )
    sku_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("sku_id", "skuId"),
        serialization_alias="skuId",
    )
    gpu_count: int | None = Field(
        default=None,
        validation_alias=AliasChoices("gpu_count", "gpuCount"),
        serialization_alias="gpuCount",
    )
    vcpus: int | None = None
    memory_gib: int | float | None = Field(
        default=None,
        validation_alias=AliasChoices("memory_gib", "memoryGib"),
        serialization_alias="memoryGib",
    )
    arch: str | None = None
    ephemeral_disk_gib: int | None = Field(
        default=None,
        validation_alias=AliasChoices("ephemeral_disk_gib", "ephemeralDiskGib"),
        serialization_alias="ephemeralDiskGib",
    )
    capacity_type: str | None = Field(
        default=None,
        validation_alias=AliasChoices("capacity_type", "capacityType"),
        serialization_alias="capacityType",
    )
    interruption_policy: str = Field(
        default="terminate",
        validation_alias=AliasChoices("interruption_policy", "interruptionPolicy"),
        serialization_alias="interruptionPolicy",
    )
    max_hourly_price_usd: float | None = Field(
        default=None,
        validation_alias=AliasChoices("max_hourly_price_usd", "maxHourlyPriceUsd"),
        serialization_alias="maxHourlyPriceUsd",
    )
    locked_hourly_rate_usd: float | None = Field(
        default=None,
        validation_alias=AliasChoices("locked_hourly_rate_usd", "lockedHourlyRateUsd"),
        serialization_alias="lockedHourlyRateUsd",
    )
    allow_fallback_to_on_demand: bool | None = Field(
        default=None,
        validation_alias=AliasChoices("allow_fallback_to_on_demand", "allowFallbackToOnDemand"),
        serialization_alias="allowFallbackToOnDemand",
    )
    cloud: str | None = None
    residency: str | None = None
    region: str | None = None
    command: list[str] | None = None
    args: list[str] | None = None
    env: dict[str, str] | None = None
    secret_refs: list[ComputePodSecretRef] = Field(
        default_factory=list,
        validation_alias=AliasChoices("secret_refs", "secretRefs"),
        serialization_alias="secretRefs",
    )
    ports: list[ComputePodPort] = Field(default_factory=list)
    volume_mounts: list[ComputePodVolumeMount] = Field(
        default_factory=list,
        validation_alias=AliasChoices("volume_mounts", "volumeMounts"),
        serialization_alias="volumeMounts",
    )
    ssh_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices("ssh_enabled", "sshEnabled"),
        serialization_alias="sshEnabled",
    )
    ssh_allowed_cidrs: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("ssh_allowed_cidrs", "sshAllowedCidrs"),
        serialization_alias="sshAllowedCidrs",
    )
    ssh_host: str | None = Field(
        default=None,
        validation_alias=AliasChoices("ssh_host", "sshHost"),
        serialization_alias="sshHost",
    )
    ssh_port: int | None = Field(
        default=None,
        validation_alias=AliasChoices("ssh_port", "sshPort"),
        serialization_alias="sshPort",
    )
    ssh_endpoint: str | None = Field(
        default=None,
        validation_alias=AliasChoices("ssh_endpoint", "sshEndpoint"),
        serialization_alias="sshEndpoint",
    )
    created_at: str | None = Field(
        default=None,
        validation_alias=AliasChoices("created_at", "createdAt"),
        serialization_alias="createdAt",
    )
    updated_at: str | None = Field(
        default=None,
        validation_alias=AliasChoices("updated_at", "updatedAt"),
        serialization_alias="updatedAt",
    )
    terminated_at: str | None = Field(
        default=None,
        validation_alias=AliasChoices("terminated_at", "terminatedAt"),
        serialization_alias="terminatedAt",
    )


class ComputePodListResponse(BaseModel):
    """Response model for `GET /v1/compute/pods`."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    pods: list[ComputePod] = Field(default_factory=list)
    count: int | None = None
    has_more: bool | None = Field(
        default=None,
        validation_alias=AliasChoices("has_more", "hasMore"),
        serialization_alias="hasMore",
    )
    next_cursor: str | None = Field(
        default=None,
        validation_alias=AliasChoices("next_cursor", "nextCursor"),
        serialization_alias="nextCursor",
    )


class ComputePodAvailabilityOffer(BaseModel):
    """Single regional GPU or CPU capacity offer returned by `GET /v1/compute/availability` (RFC Section 4.2)."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    offer_id: str = Field(
        ...,
        validation_alias=AliasChoices("offer_id", "offerId"),
        serialization_alias="offerId",
    )
    cloud: str
    region: str
    residency: str
    compute_kind: str = Field(
        ...,
        validation_alias=AliasChoices("compute_kind", "computeKind"),
        serialization_alias="computeKind",
    )
    sku_id: str = Field(
        ...,
        validation_alias=AliasChoices("sku_id", "skuId"),
        serialization_alias="skuId",
    )
    vram_gb: int | None = Field(
        default=None,
        validation_alias=AliasChoices("vram_gb", "vramGb"),
        serialization_alias="vramGb",
    )
    capacity_type: str = Field(
        ...,
        validation_alias=AliasChoices("capacity_type", "capacityType"),
        serialization_alias="capacityType",
    )
    pricing_mode: str | None = Field(
        default=None,
        validation_alias=AliasChoices("pricing_mode", "pricingMode"),
        serialization_alias="pricingMode",
    )
    hourly_rate_usd: float | None = Field(
        default=None,
        validation_alias=AliasChoices("hourly_rate_usd", "hourlyRateUsd"),
        serialization_alias="hourlyRateUsd",
    )
    on_demand_rate_usd: float | None = Field(
        default=None,
        validation_alias=AliasChoices("on_demand_rate_usd", "onDemandRateUsd"),
        serialization_alias="onDemandRateUsd",
    )
    hourly_rate_per_vcpu_usd: float | None = Field(
        default=None,
        validation_alias=AliasChoices("hourly_rate_per_vcpu_usd", "hourlyRatePerVcpuUsd"),
        serialization_alias="hourlyRatePerVcpuUsd",
    )
    hourly_rate_per_gib_usd: float | None = Field(
        default=None,
        validation_alias=AliasChoices("hourly_rate_per_gib_usd", "hourlyRatePerGibUsd"),
        serialization_alias="hourlyRatePerGibUsd",
    )
    on_demand_rate_per_vcpu_usd: float | None = Field(
        default=None,
        validation_alias=AliasChoices("on_demand_rate_per_vcpu_usd", "onDemandRatePerVcpuUsd"),
        serialization_alias="onDemandRatePerVcpuUsd",
    )
    savings_pct: float | int | None = Field(
        default=None,
        validation_alias=AliasChoices("savings_pct", "savingsPct"),
        serialization_alias="savingsPct",
    )
    price_quote_token: str | None = Field(
        default=None,
        validation_alias=AliasChoices("price_quote_token", "priceQuoteToken"),
        serialization_alias="priceQuoteToken",
    )
    quote_expires_at: str | None = Field(
        default=None,
        validation_alias=AliasChoices("quote_expires_at", "quoteExpiresAt"),
        serialization_alias="quoteExpiresAt",
    )
    availability_state: str = Field(
        default="available",
        validation_alias=AliasChoices("availability_state", "availabilityState"),
        serialization_alias="availabilityState",
    )
    min_count_per_launch: int | None = Field(
        default=None,
        validation_alias=AliasChoices("min_count_per_launch", "minCountPerLaunch"),
        serialization_alias="minCountPerLaunch",
    )
    max_count_per_launch: int | None = Field(
        default=None,
        validation_alias=AliasChoices("max_count_per_launch", "maxCountPerLaunch"),
        serialization_alias="maxCountPerLaunch",
    )
    preemption_risk: str | None = Field(
        default=None,
        validation_alias=AliasChoices("preemption_risk", "preemptionRisk"),
        serialization_alias="preemptionRisk",
    )
    preemption_rate_15m: float | None = Field(
        default=None,
        validation_alias=AliasChoices("preemption_rate_15m", "preemptionRate15m"),
        serialization_alias="preemptionRate15m",
    )
    supports_ssh: bool = Field(
        default=True,
        validation_alias=AliasChoices("supports_ssh", "supportsSsh"),
        serialization_alias="supportsSsh",
    )
    supports_http_tunnels: bool = Field(
        default=True,
        validation_alias=AliasChoices("supports_http_tunnels", "supportsHttpTunnels"),
        serialization_alias="supportsHttpTunnels",
    )
    supports_tcp_ports: bool = Field(
        default=True,
        validation_alias=AliasChoices("supports_tcp_ports", "supportsTcpPorts"),
        serialization_alias="supportsTcpPorts",
    )


class ComputePodAvailabilityResponse(BaseModel):
    """Response model for `GET /v1/compute/availability` (RFC Section 4.2)."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    as_of: str | None = Field(
        default=None,
        validation_alias=AliasChoices("as_of", "asOf"),
        serialization_alias="asOf",
    )
    quote_ttl_seconds: int | None = Field(
        default=None,
        validation_alias=AliasChoices("quote_ttl_seconds", "quoteTtlSeconds"),
        serialization_alias="quoteTtlSeconds",
    )
    offers: list[ComputePodAvailabilityOffer] = Field(default_factory=list)


class ComputePodExecResult(BaseModel):
    """Response model for `POST /v1/compute/pods/{pod_id}/exec`."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    pod_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("pod_id", "podId"),
        serialization_alias="podId",
    )
    exit_code: int = Field(
        ...,
        validation_alias=AliasChoices("exit_code", "exitCode"),
        serialization_alias="exitCode",
    )
    stdout: str = ""
    stderr: str = ""
    duration_ms: int | None = Field(
        default=None,
        validation_alias=AliasChoices("duration_ms", "durationMs"),
        serialization_alias="durationMs",
    )


class ComputePodSshToken(BaseModel):
    """Short-lived SSH certificate and regional connection target for Compute Pods and Sandboxes."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    pod_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("pod_id", "podId"),
        serialization_alias="podId",
    )
    sandbox_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("sandbox_id", "sandboxId"),
        serialization_alias="sandboxId",
    )
    host: str = Field(
        ...,
        validation_alias=AliasChoices("host", "sshHost", "ssh_host"),
        serialization_alias="host",
    )
    port: int = Field(
        default=22,
        validation_alias=AliasChoices("port", "sshPort", "ssh_port"),
        serialization_alias="port",
    )
    username: str = Field(
        default="root",
        validation_alias=AliasChoices("username", "sshUser", "ssh_user"),
        serialization_alias="username",
    )
    endpoint: str | None = None
    certificate: str | None = Field(
        default=None,
        validation_alias=AliasChoices("certificate", "certificatePem", "certificate_pem"),
        serialization_alias="certificate",
    )
    token: str | None = None
    allowed_cidrs: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("allowed_cidrs", "allowedCidrs"),
        serialization_alias="allowedCidrs",
    )
    ttl_seconds: int | None = Field(
        default=None,
        validation_alias=AliasChoices("ttl_seconds", "ttlSeconds"),
        serialization_alias="ttlSeconds",
    )
    expires_at: str | None = Field(
        default=None,
        validation_alias=AliasChoices("expires_at", "expiresAt"),
        serialization_alias="expiresAt",
    )
    ssh_command: str | None = Field(
        default=None,
        validation_alias=AliasChoices("ssh_command", "sshCommand"),
        serialization_alias="sshCommand",
    )

    def format_ssh_command(
        self,
        *,
        identity_file: str | None = None,
        certificate_file: str | None = None,
    ) -> str:
        """Render a ready-to-run `ssh` command targeting this pod or sandbox."""
        if self.ssh_command and not identity_file and not certificate_file:
            return self.ssh_command
        rendered = format_ssh_command_from_endpoint(
            self.endpoint,
            host=self.host,
            port=self.port,
            username=self.username,
            identity_file=identity_file,
            certificate_file=certificate_file,
        )
        return rendered or f"ssh -p {self.port} {self.username}@{self.host}"


class ComputePodPortsResponse(BaseModel):
    """Exposed HTTP/WS tunnels, raw TCP ports, and SSH endpoint metadata for a Compute Pod."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    pod_id: str = Field(
        ...,
        validation_alias=AliasChoices("pod_id", "podId"),
        serialization_alias="podId",
    )
    ports: list[ComputePodPort] = Field(default_factory=list)
    ssh_enabled: bool = Field(
        default=False,
        validation_alias=AliasChoices("ssh_enabled", "sshEnabled"),
        serialization_alias="sshEnabled",
    )
    ssh_host: str | None = Field(
        default=None,
        validation_alias=AliasChoices("ssh_host", "sshHost"),
        serialization_alias="sshHost",
    )
    ssh_port: int | None = Field(
        default=None,
        validation_alias=AliasChoices("ssh_port", "sshPort"),
        serialization_alias="sshPort",
    )
    ssh_endpoint: str | None = Field(
        default=None,
        validation_alias=AliasChoices("ssh_endpoint", "sshEndpoint"),
        serialization_alias="sshEndpoint",
    )
    ssh_allowed_cidrs: list[str] = Field(
        default_factory=list,
        validation_alias=AliasChoices("ssh_allowed_cidrs", "sshAllowedCidrs"),
        serialization_alias="sshAllowedCidrs",
    )


class ComputePodLogsResponse(BaseModel):
    """Bounded container logs response for `GET /v1/compute/pods/{pod_id}/logs`."""

    model_config = ConfigDict(populate_by_name=True, extra="allow")

    pod_id: str = Field(
        ...,
        validation_alias=AliasChoices("pod_id", "podId"),
        serialization_alias="podId",
    )
    container: str = "workload"
    tail_lines: int = Field(
        default=200,
        validation_alias=AliasChoices("tail_lines", "tailLines"),
        serialization_alias="tailLines",
    )
    logs: str = ""
    truncated: bool = False
    fetched_at: str | None = Field(
        default=None,
        validation_alias=AliasChoices("fetched_at", "fetchedAt"),
        serialization_alias="fetchedAt",
    )


def parse_port_spec(
    raw: str,
    *,
    extra_tcp_cidrs: Sequence[str] | None = None,
) -> ComputePodPort:
    """Parse a CLI `--port` spec into a validated `ComputePodPort`.

    Supported forms:
    - JSON object: ``{"port": 5432, "protocol": "tcp", "allowedCidrs": ["203.0.113.7/32"]}``
    - ``8000`` or ``8000:http`` or ``8000:http:org`` or ``8000:http:public``
    - ``5432:tcp:203.0.113.7/32`` or ``5432:tcp:203.0.113.7/32,198.51.100.0/24``
    - ``5432:tcp`` (only valid when ``extra_tcp_cidrs`` such as ``--allow-my-ip`` is supplied)
    """
    cleaned = raw.strip()
    if not cleaned:
        raise ValueError("INVALID_PORT_SPEC: --port value cannot be empty.")
    if cleaned.startswith("{"):
        parsed_json = json.loads(cleaned)
        if not isinstance(parsed_json, dict):
            raise ValueError("INVALID_PORT_SPEC: JSON --port spec must be an object.")
        if str(parsed_json.get("protocol") or "").lower() == "tcp" and extra_tcp_cidrs:
            existing = list(parsed_json.get("allowedCidrs") or parsed_json.get("allowed_cidrs") or [])
            parsed_json = {**parsed_json, "allowedCidrs": [*existing, *extra_tcp_cidrs]}
        return ComputePodPort.model_validate(parsed_json)

    match = _PORT_SPEC_RE.fullmatch(cleaned)
    if match is None:
        raise ValueError(
            f"INVALID_PORT_SPEC: could not parse {raw!r}; expected e.g. '8000', '8000:http:org', "
            "'8000:http:public', or '5432:tcp:203.0.113.7/32'."
        )
    port_num = int(match.group(1))
    proto_raw = (match.group(2) or "http").lower()
    tail = (match.group(3) or "").strip()

    if proto_raw == "http":
        auth: HttpPortAuth = "org"
        if tail:
            if tail not in {"org", "public"}:
                raise ValueError(f"INVALID_PORT_SPEC: unsupported HTTP port auth {tail!r}; expected 'org' or 'public'.")
            auth = "org" if tail == "org" else "public"
        return ComputePodPort(port=port_num, protocol="http", auth=auth)

    cidrs: list[str] = []
    if tail:
        cidrs.extend(part.strip() for part in tail.split(",") if part.strip())
    if extra_tcp_cidrs:
        cidrs.extend(extra_tcp_cidrs)
    return ComputePodPort(port=port_num, protocol="tcp", allowed_cidrs=cidrs or None)


def parse_volume_mount_spec(raw: str) -> ComputePodVolumeMount:
    """Parse a CLI `--volume` spec (`vol_id:/mount/path[:ro|rw]` or JSON object) into a `ComputePodVolumeMount`."""
    cleaned = raw.strip()
    if not cleaned:
        raise ValueError("INVALID_VOLUME_MOUNT: --volume value cannot be empty.")
    if cleaned.startswith("{"):
        parsed_json = json.loads(cleaned)
        if not isinstance(parsed_json, dict):
            raise ValueError("INVALID_VOLUME_MOUNT: JSON --volume spec must be an object.")
        return ComputePodVolumeMount.model_validate(parsed_json)

    parts = cleaned.split(":")
    if len(parts) not in {2, 3}:
        raise ValueError(f"INVALID_VOLUME_MOUNT: expected 'VOLUME_ID:/mount/path[:ro|rw]', got {raw!r}.")
    volume_id = parts[0].strip()
    mount_path = parts[1].strip()
    read_only = False
    if len(parts) == 3:
        mode = parts[2].strip().lower()
        if mode == "ro":
            read_only = True
        elif mode == "rw":
            read_only = False
        else:
            raise ValueError(f"INVALID_VOLUME_MOUNT: unsupported mount mode {parts[2]!r}; expected 'ro' or 'rw'.")
    return ComputePodVolumeMount(volume_id=volume_id, mount_path=mount_path, read_only=read_only)


def _coerce_create_request(
    request: CreateComputePodRequest | Mapping[str, Any] | None,
    *,
    name: str | None,
    image: str | None,
    image_pull_secret_ref: str | None,
    compute_kind: ComputeKind,
    sku_id: str | None,
    gpu_count: int | None,
    vcpus: int | None,
    memory_gib: int | float | None,
    arch: ComputeArch | None,
    ephemeral_disk_gib: int | None,
    capacity_type: CapacityType,
    interruption_policy: InterruptionPolicy,
    max_hourly_price_usd: float | None,
    price_quote_token: str | None,
    allow_fallback_to_on_demand: bool,
    cloud: ComputeCloud | None,
    residency: ComputeResidency | None,
    region: str | None,
    command: Sequence[str] | None,
    args: Sequence[str] | None,
    env: Mapping[str, str] | None,
    secret_refs: Sequence[ComputePodSecretRef | Mapping[str, Any]] | None,
    ports: Sequence[ComputePodPort | Mapping[str, Any]] | None,
    volume_mounts: Sequence[ComputePodVolumeMount | Mapping[str, Any]] | None,
    ssh_enabled: bool,
    ssh_public_key: str | None,
    ssh_allowed_cidrs: Sequence[str] | None,
) -> CreateComputePodRequest:
    if isinstance(request, CreateComputePodRequest):
        return request
    if request is not None:
        return CreateComputePodRequest.model_validate(dict(request))
    if not image or not image.strip():
        raise ValueError("INVALID_IMAGE: image is required to create a Compute Pod.")
    parsed_secrets = (
        [s if isinstance(s, ComputePodSecretRef) else ComputePodSecretRef.model_validate(dict(s)) for s in secret_refs]
        if secret_refs is not None
        else None
    )
    parsed_ports = (
        [p if isinstance(p, ComputePodPort) else ComputePodPort.model_validate(dict(p)) for p in ports]
        if ports is not None
        else None
    )
    parsed_volumes = (
        [
            v if isinstance(v, ComputePodVolumeMount) else ComputePodVolumeMount.model_validate(dict(v))
            for v in volume_mounts
        ]
        if volume_mounts is not None
        else None
    )
    return CreateComputePodRequest(
        name=name,
        image=image,
        image_pull_secret_ref=image_pull_secret_ref,
        compute_kind=compute_kind,
        sku_id=sku_id,
        gpu_count=gpu_count,
        vcpus=vcpus,
        memory_gib=memory_gib,
        arch=arch,
        ephemeral_disk_gib=ephemeral_disk_gib,
        capacity_type=capacity_type,
        interruption_policy=interruption_policy,
        max_hourly_price_usd=max_hourly_price_usd,
        price_quote_token=price_quote_token,
        allow_fallback_to_on_demand=allow_fallback_to_on_demand,
        cloud=cloud,
        residency=residency,
        region=region,
        command=list(command) if command is not None else None,
        args=list(args) if args is not None else None,
        env=dict(env) if env is not None else None,
        secret_refs=parsed_secrets,
        ports=parsed_ports,
        volume_mounts=parsed_volumes,
        ssh_enabled=ssh_enabled,
        ssh_public_key=ssh_public_key,
        ssh_allowed_cidrs=list(ssh_allowed_cidrs) if ssh_allowed_cidrs is not None else None,
    )


def _build_availability_params(
    *,
    compute_kind: ComputeAvailabilityKind | None,
    capacity_type: AvailabilityCapacityType | None,
    cloud: ComputeCloud | None,
    residency: ComputeResidency | None,
    sku: str | None,
    available_only: bool | None,
) -> dict[str, Any] | None:
    params: dict[str, Any] = {}
    if compute_kind is not None:
        params["computeKind"] = compute_kind
    if capacity_type is not None:
        params["capacityType"] = capacity_type
    if cloud is not None:
        params["cloud"] = cloud
    if residency is not None:
        params["residency"] = residency
    if sku is not None and sku.strip():
        params["sku"] = sku.strip()
    if available_only is not None:
        params["availableOnly"] = "true" if available_only else "false"
    return params or None


def _build_list_pods_params(
    *,
    status: str | None,
    compute_kind: ComputeKind | None,
    capacity_type: CapacityType | None,
    cloud: ComputeCloud | None,
    region: str | None,
    limit: int | None,
) -> dict[str, Any] | None:
    params: dict[str, Any] = {}
    if status:
        params["status"] = status.strip()
    if compute_kind is not None:
        params["computeKind"] = compute_kind
    if capacity_type is not None:
        params["capacityType"] = capacity_type
    if cloud is not None:
        params["cloud"] = cloud
    if region:
        params["region"] = region.strip()
    if limit is not None:
        params["limit"] = int(limit)
    return params or None


def _build_exec_payload(
    command: str | Sequence[str],
    *,
    workdir: str | None,
    env: Mapping[str, str] | None,
    timeout_seconds: int,
) -> dict[str, Any]:
    if timeout_seconds < 1:
        raise ValueError("INVALID_TIMEOUT: timeout_seconds must be >= 1.")
    if isinstance(command, str):
        if not command.strip():
            raise ValueError("INVALID_COMMAND: command must be non-empty.")
        cmd_val: str | list[str] = command
    else:
        tokens = [str(tok) for tok in command]
        if not tokens or not any(tok.strip() for tok in tokens):
            raise ValueError("INVALID_COMMAND: command sequence must be non-empty.")
        cmd_val = tokens
    payload: dict[str, Any] = {"command": cmd_val, "timeoutSeconds": int(timeout_seconds)}
    if workdir is not None and workdir.strip():
        payload["workdir"] = workdir.strip()
    if env is not None:
        payload["env"] = dict(env)
    return payload


def _build_ssh_token_payload(
    *,
    allowed_cidrs: Sequence[str] | None,
    public_key: str | None,
    ttl_seconds: int,
) -> dict[str, Any]:
    if ttl_seconds < 1:
        raise ValueError("INVALID_TTL: ttl_seconds must be >= 1.")
    payload: dict[str, Any] = {"ttlSeconds": int(ttl_seconds)}
    if allowed_cidrs is not None:
        payload["allowedCidrs"] = validate_cidr_allowlist(allowed_cidrs, field_name="allowedCidrs", allow_empty=False)
    if public_key is not None:
        cleaned_key = public_key.strip()
        if not cleaned_key:
            raise ValueError("INVALID_SSH_KEY: public_key cannot be empty.")
        payload["publicKey"] = cleaned_key
    return payload


def _normalize_pod_list(raw: Any) -> ComputePodListResponse:
    if isinstance(raw, list):
        return ComputePodListResponse.model_validate({"pods": raw, "count": len(raw)})
    if isinstance(raw, Mapping):
        if "pods" not in raw and "items" in raw and isinstance(raw["items"], list):
            return ComputePodListResponse.model_validate({**dict(raw), "pods": raw["items"]})
        return ComputePodListResponse.model_validate(dict(raw))
    return ComputePodListResponse()


def _ports_from_pod(pod: ComputePod) -> ComputePodPortsResponse:
    return ComputePodPortsResponse(
        pod_id=pod.id,
        ports=list(pod.ports),
        ssh_enabled=pod.ssh_enabled,
        ssh_host=pod.ssh_host,
        ssh_port=pod.ssh_port,
        ssh_endpoint=pod.ssh_endpoint,
        ssh_allowed_cidrs=list(pod.ssh_allowed_cidrs),
    )


class ComputePodsClient:
    """Synchronous Forward Compute Pods (`POST /v1/compute/pods`, `GET /v1/compute/availability`) client."""

    def __init__(self, grid_client: httpx.Client) -> None:
        self._grid = grid_client

    def availability(
        self,
        *,
        compute_kind: ComputeAvailabilityKind | None = None,
        capacity_type: AvailabilityCapacityType | None = None,
        cloud: ComputeCloud | None = None,
        residency: ComputeResidency | None = None,
        sku: str | None = None,
        available_only: bool | None = None,
    ) -> ComputePodAvailabilityResponse:
        """Query live worldwide GPU & CPU Spot and On-Demand availability (`GET /v1/compute/availability`)."""
        params = _build_availability_params(
            compute_kind=compute_kind,
            capacity_type=capacity_type,
            cloud=cloud,
            residency=residency,
            sku=sku,
            available_only=available_only,
        )
        r = self._grid.get("/v1/compute/availability", params=params)
        r.raise_for_status()
        return ComputePodAvailabilityResponse.model_validate(r.json())

    def create(
        self,
        request: CreateComputePodRequest | Mapping[str, Any] | None = None,
        *,
        name: str | None = None,
        image: str | None = None,
        image_pull_secret_ref: str | None = None,
        compute_kind: ComputeKind = "gpu",
        sku_id: str | None = None,
        gpu_count: int | None = None,
        vcpus: int | None = None,
        memory_gib: int | float | None = None,
        arch: ComputeArch | None = None,
        ephemeral_disk_gib: int | None = None,
        capacity_type: CapacityType = "spot",
        interruption_policy: InterruptionPolicy = "terminate",
        max_hourly_price_usd: float | None = None,
        price_quote_token: str | None = None,
        allow_fallback_to_on_demand: bool = False,
        cloud: ComputeCloud | None = None,
        residency: ComputeResidency | None = None,
        region: str | None = None,
        command: Sequence[str] | None = None,
        args: Sequence[str] | None = None,
        env: Mapping[str, str] | None = None,
        secret_refs: Sequence[ComputePodSecretRef | Mapping[str, Any]] | None = None,
        ports: Sequence[ComputePodPort | Mapping[str, Any]] | None = None,
        volume_mounts: Sequence[ComputePodVolumeMount | Mapping[str, Any]] | None = None,
        ssh_enabled: bool = False,
        ssh_public_key: str | None = None,
        ssh_allowed_cidrs: Sequence[str] | None = None,
        idempotency_key: str | None = None,
    ) -> ComputePod:
        """Launch a GPU or CPU Compute Pod (`POST /v1/compute/pods`) with fail-closed allowlist validation."""
        spec = _coerce_create_request(
            request,
            name=name,
            image=image,
            image_pull_secret_ref=image_pull_secret_ref,
            compute_kind=compute_kind,
            sku_id=sku_id,
            gpu_count=gpu_count,
            vcpus=vcpus,
            memory_gib=memory_gib,
            arch=arch,
            ephemeral_disk_gib=ephemeral_disk_gib,
            capacity_type=capacity_type,
            interruption_policy=interruption_policy,
            max_hourly_price_usd=max_hourly_price_usd,
            price_quote_token=price_quote_token,
            allow_fallback_to_on_demand=allow_fallback_to_on_demand,
            cloud=cloud,
            residency=residency,
            region=region,
            command=command,
            args=args,
            env=env,
            secret_refs=secret_refs,
            ports=ports,
            volume_mounts=volume_mounts,
            ssh_enabled=ssh_enabled,
            ssh_public_key=ssh_public_key,
            ssh_allowed_cidrs=ssh_allowed_cidrs,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid.post("/v1/compute/pods", json=spec.to_api_payload(), headers=headers)
        r.raise_for_status()
        return ComputePod.model_validate(r.json())

    def list(
        self,
        *,
        status: str | None = None,
        compute_kind: ComputeKind | None = None,
        capacity_type: CapacityType | None = None,
        cloud: ComputeCloud | None = None,
        region: str | None = None,
        limit: int | None = None,
    ) -> ComputePodListResponse:
        """List Compute Pods scoped to the authenticated organization (`GET /v1/compute/pods`)."""
        params = _build_list_pods_params(
            status=status,
            compute_kind=compute_kind,
            capacity_type=capacity_type,
            cloud=cloud,
            region=region,
            limit=limit,
        )
        r = self._grid.get("/v1/compute/pods", params=params)
        r.raise_for_status()
        return _normalize_pod_list(r.json())

    def get(self, pod_id: str) -> ComputePod:
        """Fetch a single Compute Pod record (`GET /v1/compute/pods/{pod_id}`)."""
        pid = validate_pod_resource_id(pod_id, field_name="pod_id")
        r = self._grid.get(f"/v1/compute/pods/{pid}")
        r.raise_for_status()
        return ComputePod.model_validate(r.json())

    def delete(self, pod_id: str) -> ComputePod:
        """Terminate and delete a Compute Pod (`DELETE /v1/compute/pods/{pod_id}`)."""
        pid = validate_pod_resource_id(pod_id, field_name="pod_id")
        r = self._grid.delete(f"/v1/compute/pods/{pid}")
        r.raise_for_status()
        if not r.content.strip():
            return ComputePod(id=pod_id, status="terminated")
        return ComputePod.model_validate(r.json())

    def exec(
        self,
        pod_id: str,
        command: str | Sequence[str],
        *,
        workdir: str | None = None,
        env: Mapping[str, str] | None = None,
        timeout_seconds: int = 120,
    ) -> ComputePodExecResult:
        """Execute a command inside a running Compute Pod (`POST /v1/compute/pods/{pod_id}/exec`)."""
        pid = validate_pod_resource_id(pod_id, field_name="pod_id")
        payload = _build_exec_payload(command, workdir=workdir, env=env, timeout_seconds=timeout_seconds)
        r = self._grid.post(f"/v1/compute/pods/{pid}/exec", json=payload)
        r.raise_for_status()
        return ComputePodExecResult.model_validate(r.json())

    def ssh_token(
        self,
        pod_id: str,
        *,
        allowed_cidrs: Sequence[str] | None = None,
        public_key: str | None = None,
        ttl_seconds: int = 300,
    ) -> ComputePodSshToken:
        """Mint a short-lived SSH certificate and endpoint (`POST /v1/compute/pods/{pod_id}/ssh-token`)."""
        pid = validate_pod_resource_id(pod_id, field_name="pod_id")
        payload = _build_ssh_token_payload(
            allowed_cidrs=allowed_cidrs,
            public_key=public_key,
            ttl_seconds=ttl_seconds,
        )
        r = self._grid.post(f"/v1/compute/pods/{pid}/ssh-token", json=payload)
        r.raise_for_status()
        return ComputePodSshToken.model_validate(r.json())

    def ports(self, pod_id: str) -> ComputePodPortsResponse:
        """Inspect exposed HTTP/TCP ports and SSH endpoint (`GET /v1/compute/pods/{pod_id}/ports`)."""
        pid = validate_pod_resource_id(pod_id, field_name="pod_id")
        r = self._grid.get(f"/v1/compute/pods/{pid}/ports")
        if r.status_code == 404:
            return _ports_from_pod(self.get(pod_id))
        r.raise_for_status()
        return ComputePodPortsResponse.model_validate(r.json())

    def logs(
        self,
        pod_id: str,
        *,
        tail_lines: int = 200,
        since_seconds: int | None = None,
        timestamps: bool = False,
        container: str = "workload",
    ) -> ComputePodLogsResponse:
        """Fetch bounded container logs for a Compute Pod (`GET /v1/compute/pods/{pod_id}/logs`)."""
        pid = validate_pod_resource_id(pod_id, field_name="pod_id")
        params: dict[str, Any] = {
            "tailLines": max(1, min(5000, int(tail_lines))),
            "timestamps": bool(timestamps),
            "container": container,
        }
        if since_seconds is not None:
            params["sinceSeconds"] = max(1, int(since_seconds))
        r = self._grid.get(f"/v1/compute/pods/{pid}/logs", params=params)
        r.raise_for_status()
        return ComputePodLogsResponse.model_validate(r.json())

    def list_tunnels(self, pod_id: str) -> dict[str, Any]:
        """List active HTTPS/TCP tunnels for a Compute Pod (`GET /v1/compute/pods/{pod_id}/tunnels`)."""
        pid = validate_pod_resource_id(pod_id, field_name="pod_id")
        r = self._grid.get(f"/v1/compute/pods/{pid}/tunnels")
        r.raise_for_status()
        return dict(r.json())

    def create_tunnel(
        self,
        pod_id: str,
        *,
        container_port: int,
        protocol: Literal["http", "https", "tcp"] = "http",
        require_auth: bool = True,
        allowed_cidrs: Sequence[str] | None = None,
    ) -> dict[str, Any]:
        """Expose an HTTPS or CIDR-allowlisted TCP tunnel on a running Compute Pod."""
        pid = validate_pod_resource_id(pod_id, field_name="pod_id")
        proto = str(protocol).strip().lower()
        normalized_cidrs = validate_cidr_allowlist(
            allowed_cidrs,
            field_name="allowedCidrs",
            allow_empty=(proto != "tcp"),
        )
        payload: dict[str, Any] = {
            "containerPort": int(container_port),
            "protocol": proto,
            "requireAuth": bool(require_auth),
        }
        if normalized_cidrs:
            payload["allowedCidrs"] = normalized_cidrs
        r = self._grid.post(f"/v1/compute/pods/{pid}/tunnels", json=payload)
        r.raise_for_status()
        return dict(r.json())


class AsyncComputePodsClient:
    """Asynchronous Forward Compute Pods (`POST /v1/compute/pods`, `GET /v1/compute/availability`) client."""

    def __init__(self, grid_client: httpx.AsyncClient) -> None:
        self._grid = grid_client

    async def availability(
        self,
        *,
        compute_kind: ComputeAvailabilityKind | None = None,
        capacity_type: AvailabilityCapacityType | None = None,
        cloud: ComputeCloud | None = None,
        residency: ComputeResidency | None = None,
        sku: str | None = None,
        available_only: bool | None = None,
    ) -> ComputePodAvailabilityResponse:
        """Query live worldwide GPU & CPU Spot and On-Demand availability (`GET /v1/compute/availability`)."""
        params = _build_availability_params(
            compute_kind=compute_kind,
            capacity_type=capacity_type,
            cloud=cloud,
            residency=residency,
            sku=sku,
            available_only=available_only,
        )
        r = await self._grid.get("/v1/compute/availability", params=params)
        r.raise_for_status()
        return ComputePodAvailabilityResponse.model_validate(r.json())

    async def create(
        self,
        request: CreateComputePodRequest | Mapping[str, Any] | None = None,
        *,
        name: str | None = None,
        image: str | None = None,
        image_pull_secret_ref: str | None = None,
        compute_kind: ComputeKind = "gpu",
        sku_id: str | None = None,
        gpu_count: int | None = None,
        vcpus: int | None = None,
        memory_gib: int | float | None = None,
        arch: ComputeArch | None = None,
        ephemeral_disk_gib: int | None = None,
        capacity_type: CapacityType = "spot",
        interruption_policy: InterruptionPolicy = "terminate",
        max_hourly_price_usd: float | None = None,
        price_quote_token: str | None = None,
        allow_fallback_to_on_demand: bool = False,
        cloud: ComputeCloud | None = None,
        residency: ComputeResidency | None = None,
        region: str | None = None,
        command: Sequence[str] | None = None,
        args: Sequence[str] | None = None,
        env: Mapping[str, str] | None = None,
        secret_refs: Sequence[ComputePodSecretRef | Mapping[str, Any]] | None = None,
        ports: Sequence[ComputePodPort | Mapping[str, Any]] | None = None,
        volume_mounts: Sequence[ComputePodVolumeMount | Mapping[str, Any]] | None = None,
        ssh_enabled: bool = False,
        ssh_public_key: str | None = None,
        ssh_allowed_cidrs: Sequence[str] | None = None,
        idempotency_key: str | None = None,
    ) -> ComputePod:
        """Launch a GPU or CPU Compute Pod (`POST /v1/compute/pods`) with fail-closed allowlist validation."""
        spec = _coerce_create_request(
            request,
            name=name,
            image=image,
            image_pull_secret_ref=image_pull_secret_ref,
            compute_kind=compute_kind,
            sku_id=sku_id,
            gpu_count=gpu_count,
            vcpus=vcpus,
            memory_gib=memory_gib,
            arch=arch,
            ephemeral_disk_gib=ephemeral_disk_gib,
            capacity_type=capacity_type,
            interruption_policy=interruption_policy,
            max_hourly_price_usd=max_hourly_price_usd,
            price_quote_token=price_quote_token,
            allow_fallback_to_on_demand=allow_fallback_to_on_demand,
            cloud=cloud,
            residency=residency,
            region=region,
            command=command,
            args=args,
            env=env,
            secret_refs=secret_refs,
            ports=ports,
            volume_mounts=volume_mounts,
            ssh_enabled=ssh_enabled,
            ssh_public_key=ssh_public_key,
            ssh_allowed_cidrs=ssh_allowed_cidrs,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid.post("/v1/compute/pods", json=spec.to_api_payload(), headers=headers)
        r.raise_for_status()
        return ComputePod.model_validate(r.json())

    async def list(
        self,
        *,
        status: str | None = None,
        compute_kind: ComputeKind | None = None,
        capacity_type: CapacityType | None = None,
        cloud: ComputeCloud | None = None,
        region: str | None = None,
        limit: int | None = None,
    ) -> ComputePodListResponse:
        """List Compute Pods scoped to the authenticated organization (`GET /v1/compute/pods`)."""
        params = _build_list_pods_params(
            status=status,
            compute_kind=compute_kind,
            capacity_type=capacity_type,
            cloud=cloud,
            region=region,
            limit=limit,
        )
        r = await self._grid.get("/v1/compute/pods", params=params)
        r.raise_for_status()
        return _normalize_pod_list(r.json())

    async def get(self, pod_id: str) -> ComputePod:
        """Fetch a single Compute Pod record (`GET /v1/compute/pods/{pod_id}`)."""
        pid = validate_pod_resource_id(pod_id, field_name="pod_id")
        r = await self._grid.get(f"/v1/compute/pods/{pid}")
        r.raise_for_status()
        return ComputePod.model_validate(r.json())

    async def delete(self, pod_id: str) -> ComputePod:
        """Terminate and delete a Compute Pod (`DELETE /v1/compute/pods/{pod_id}`)."""
        pid = validate_pod_resource_id(pod_id, field_name="pod_id")
        r = await self._grid.delete(f"/v1/compute/pods/{pid}")
        r.raise_for_status()
        if not r.content.strip():
            return ComputePod(id=pod_id, status="terminated")
        return ComputePod.model_validate(r.json())

    async def exec(
        self,
        pod_id: str,
        command: str | Sequence[str],
        *,
        workdir: str | None = None,
        env: Mapping[str, str] | None = None,
        timeout_seconds: int = 120,
    ) -> ComputePodExecResult:
        """Execute a command inside a running Compute Pod (`POST /v1/compute/pods/{pod_id}/exec`)."""
        pid = validate_pod_resource_id(pod_id, field_name="pod_id")
        payload = _build_exec_payload(command, workdir=workdir, env=env, timeout_seconds=timeout_seconds)
        r = await self._grid.post(f"/v1/compute/pods/{pid}/exec", json=payload)
        r.raise_for_status()
        return ComputePodExecResult.model_validate(r.json())

    async def ssh_token(
        self,
        pod_id: str,
        *,
        allowed_cidrs: Sequence[str] | None = None,
        public_key: str | None = None,
        ttl_seconds: int = 300,
    ) -> ComputePodSshToken:
        """Mint a short-lived SSH certificate and endpoint (`POST /v1/compute/pods/{pod_id}/ssh-token`)."""
        pid = validate_pod_resource_id(pod_id, field_name="pod_id")
        payload = _build_ssh_token_payload(
            allowed_cidrs=allowed_cidrs,
            public_key=public_key,
            ttl_seconds=ttl_seconds,
        )
        r = await self._grid.post(f"/v1/compute/pods/{pid}/ssh-token", json=payload)
        r.raise_for_status()
        return ComputePodSshToken.model_validate(r.json())

    async def ports(self, pod_id: str) -> ComputePodPortsResponse:
        """Inspect exposed HTTP/TCP ports and SSH endpoint (`GET /v1/compute/pods/{pod_id}/ports`)."""
        pid = validate_pod_resource_id(pod_id, field_name="pod_id")
        r = await self._grid.get(f"/v1/compute/pods/{pid}/ports")
        if r.status_code == 404:
            return _ports_from_pod(await self.get(pod_id))
        r.raise_for_status()
        return ComputePodPortsResponse.model_validate(r.json())

    async def logs(
        self,
        pod_id: str,
        *,
        tail_lines: int = 200,
        since_seconds: int | None = None,
        timestamps: bool = False,
        container: str = "workload",
    ) -> ComputePodLogsResponse:
        """Fetch bounded container logs for a Compute Pod (`GET /v1/compute/pods/{pod_id}/logs`)."""
        pid = validate_pod_resource_id(pod_id, field_name="pod_id")
        params: dict[str, Any] = {
            "tailLines": max(1, min(5000, int(tail_lines))),
            "timestamps": bool(timestamps),
            "container": container,
        }
        if since_seconds is not None:
            params["sinceSeconds"] = max(1, int(since_seconds))
        r = await self._grid.get(f"/v1/compute/pods/{pid}/logs", params=params)
        r.raise_for_status()
        return ComputePodLogsResponse.model_validate(r.json())

    async def list_tunnels(self, pod_id: str) -> dict[str, Any]:
        """List active HTTPS/TCP tunnels for a Compute Pod (`GET /v1/compute/pods/{pod_id}/tunnels`)."""
        pid = validate_pod_resource_id(pod_id, field_name="pod_id")
        r = await self._grid.get(f"/v1/compute/pods/{pid}/tunnels")
        r.raise_for_status()
        return dict(r.json())

    async def create_tunnel(
        self,
        pod_id: str,
        *,
        container_port: int,
        protocol: Literal["http", "https", "tcp"] = "http",
        require_auth: bool = True,
        allowed_cidrs: Sequence[str] | None = None,
    ) -> dict[str, Any]:
        """Expose an HTTPS or CIDR-allowlisted TCP tunnel on a running Compute Pod."""
        pid = validate_pod_resource_id(pod_id, field_name="pod_id")
        proto = str(protocol).strip().lower()
        normalized_cidrs = validate_cidr_allowlist(
            allowed_cidrs,
            field_name="allowedCidrs",
            allow_empty=(proto != "tcp"),
        )
        payload: dict[str, Any] = {
            "containerPort": int(container_port),
            "protocol": proto,
            "requireAuth": bool(require_auth),
        }
        if normalized_cidrs:
            payload["allowedCidrs"] = normalized_cidrs
        r = await self._grid.post(f"/v1/compute/pods/{pid}/tunnels", json=payload)
        r.raise_for_status()
        return dict(r.json())


def _register_pods_subcommands(pods_sub: Any) -> None:
    """Attach the full Compute Pods leaf subcommands to a `pods` subparser group."""
    p_avail = pods_sub.add_parser(
        "availability",
        help="Inspect live worldwide GPU and CPU Spot & On-Demand availability and signed quotes",
    )
    p_avail.add_argument("--kind", choices=["gpu", "cpu", "all"], default=None, help="Filter by compute kind")
    p_avail.add_argument(
        "--capacity",
        choices=["spot", "on_demand", "flex_start", "all"],
        default=None,
        help="Filter by capacity type",
    )
    p_avail.add_argument("--cloud", choices=["any", "gcp", "aws"], default=None, help="Filter by cloud provider")
    p_avail.add_argument(
        "--residency",
        choices=["us_only", "eu_gdpr", "br_lgpd", "apac", "global"],
        default=None,
        help="Filter by residency fence",
    )
    p_avail.add_argument("--sku", default=None, help="Filter by SKU ID (for example l4, b200, h100, cpu_arm64)")
    p_avail.add_argument(
        "--available-only",
        action="store_true",
        default=False,
        help="Return only currently available offers",
    )

    p_create = pods_sub.add_parser(
        "create",
        help="Launch a GPU or CPU Forward Compute Pod (honors native OCI ENTRYPOINT/CMD by default)",
    )
    p_create.add_argument("--name", default=None, help="Optional Compute Pod name")
    p_create.add_argument("--image", required=True, help="OCI container image reference")
    p_create.add_argument(
        "--image-pull-secret",
        dest="image_pull_secret",
        default=None,
        help="Private registry image pull secret reference",
    )
    p_create.add_argument("--kind", choices=["gpu", "cpu"], default="gpu", help="Compute kind (`gpu` or `cpu`)")
    p_create.add_argument("--sku", default=None, help="GPU or CPU SKU ID (for example l4, b200, h100, cpu_arm64)")
    p_create.add_argument("--gpu-count", type=int, default=None, help="Number of GPUs (for `--kind gpu`)")
    p_create.add_argument("--vcpus", type=int, default=None, help="Number of vCPUs")
    p_create.add_argument("--memory-gib", default=None, help="Memory in GiB (for example 16 or 16G)")
    p_create.add_argument("--arch", choices=["amd64", "arm64"], default=None, help="CPU architecture")
    p_create.add_argument(
        "--ephemeral-disk-gib",
        "--disk-gib",
        dest="ephemeral_disk_gib",
        default=None,
        help="Ephemeral scratch disk size in GiB",
    )
    p_create.add_argument(
        "--capacity",
        choices=["spot", "on_demand", "flex_start", "auto_cheapest"],
        default="spot",
        help="Capacity type",
    )
    p_create.add_argument(
        "--interruption-policy",
        choices=["terminate", "requeue", "checkpoint_and_requeue"],
        default="terminate",
        help="Spot preemption interruption policy (default: terminate)",
    )
    p_create.add_argument(
        "--max-price",
        type=float,
        default=None,
        help="Maximum hourly USD price bid (`maxHourlyPriceUsd`)",
    )
    p_create.add_argument(
        "--price-quote-token",
        default=None,
        help="Signed dynamic Spot price quote token from `fwdi pods availability`",
    )
    p_create.add_argument(
        "--allow-fallback-to-on-demand",
        action="store_true",
        default=False,
        help="Allow automatic fallback to On-Demand when Spot capacity is unavailable",
    )
    p_create.add_argument("--cloud", choices=["any", "gcp", "aws"], default=None, help="Preferred cloud provider")
    p_create.add_argument(
        "--residency",
        choices=["us_only", "eu_gdpr", "br_lgpd", "apac", "global"],
        default=None,
        help="Data residency fence",
    )
    p_create.add_argument("--region", default=None, help="Target region or `auto`")
    p_create.add_argument(
        "--command",
        dest="pod_command",
        default=None,
        help="Optional entrypoint override (omit to honor the image's native OCI ENTRYPOINT/CMD)",
    )
    p_create.add_argument(
        "--arg",
        dest="pod_args",
        action="append",
        default=[],
        help="Container argument passed in `args` (repeatable)",
    )
    p_create.add_argument(
        "--env",
        dest="env_vars",
        action="append",
        default=[],
        help="Environment variable `KEY=VAL` (repeatable)",
    )
    p_create.add_argument(
        "--secret-ref",
        dest="secret_refs",
        action="append",
        default=[],
        help="Secret reference `ENV_VAR=SECRET_NAME` (repeatable)",
    )
    p_create.add_argument(
        "--port",
        dest="ports",
        action="append",
        default=[],
        help=(
            "Port spec (repeatable): `8000`, `8000:http:org`, `8000:http:public`, "
            "or `5432:tcp:203.0.113.7/32` (`5432:tcp` requires `--allow-my-ip`)"
        ),
    )
    p_create.add_argument(
        "--volume",
        dest="volumes",
        action="append",
        default=[],
        help="Persistent volume mount `VOLUME_ID:/mount/path[:ro|rw]` (repeatable)",
    )
    p_create.add_argument(
        "--ssh",
        action="store_true",
        default=False,
        help="Enable dedicated regional SSH access (requires `--ssh-allow-cidr` or `--allow-my-ip`)",
    )
    p_create.add_argument(
        "--ssh-key",
        default=None,
        help="SSH public key string or `.pub` file path (implies `--ssh`)",
    )
    p_create.add_argument(
        "--ssh-allow-cidr",
        dest="ssh_allow_cidrs",
        action="append",
        default=[],
        help="Allowed client CIDR for SSH access (repeatable, for example `203.0.113.7/32`)",
    )
    p_create.add_argument(
        "--allow-my-ip",
        action="store_true",
        default=False,
        help="Resolve caller's IP as a `/32` CIDR (or `/128` for IPv6) and add to SSH/TCP allowlists",
    )
    p_create.add_argument(
        "--my-ip",
        default=None,
        help="Explicit caller IP address converted to `/32` CIDR for SSH/TCP allowlists (implies `--allow-my-ip`)",
    )

    p_list = pods_sub.add_parser("list", help="List Forward Compute Pods in the active organization")
    p_list.add_argument("--status", default=None, help="Filter by pod status")
    p_list.add_argument("--kind", choices=["gpu", "cpu"], default=None, help="Filter by compute kind")
    p_list.add_argument(
        "--capacity",
        choices=["spot", "on_demand", "flex_start", "auto_cheapest"],
        default=None,
        help="Filter by capacity type",
    )
    p_list.add_argument("--cloud", choices=["any", "gcp", "aws"], default=None, help="Filter by cloud provider")
    p_list.add_argument("--region", default=None, help="Filter by region")
    p_list.add_argument("--limit", type=int, default=None, help="Maximum pods to return")

    p_get = pods_sub.add_parser("get", help="Get details for a Forward Compute Pod")
    p_get.add_argument("pod_id", help="Compute Pod identifier")

    p_exec = pods_sub.add_parser("exec", help="Execute a command inside a running Forward Compute Pod")
    p_exec.add_argument("pod_id", help="Compute Pod identifier")
    p_exec.add_argument("--workdir", default=None, help="Working directory inside the container")
    p_exec.add_argument("--timeout", type=int, default=120, help="Command timeout in seconds")
    p_exec.add_argument(
        "--env",
        dest="env_vars",
        action="append",
        default=[],
        help="Environment variable `KEY=VAL` (repeatable)",
    )
    p_exec.add_argument("cmd", nargs="+", help="Command to execute (separate flags with `--`)")

    p_ssh = pods_sub.add_parser(
        "ssh",
        help="Mint a short-lived SSH certificate and connection command for a Forward Compute Pod",
    )
    p_ssh.add_argument("pod_id", help="Compute Pod identifier")
    p_ssh.add_argument(
        "--allow-cidr",
        dest="allow_cidrs",
        action="append",
        default=[],
        help="Allowed client CIDR for SSH access (repeatable, for example `203.0.113.7/32`)",
    )
    p_ssh.add_argument(
        "--allow-my-ip",
        action="store_true",
        default=False,
        help="Resolve caller's IP as a `/32` CIDR (or `/128` for IPv6) for the SSH allowlist",
    )
    p_ssh.add_argument(
        "--my-ip",
        default=None,
        help="Explicit caller IP converted to `/32` CIDR for SSH allowlist (implies `--allow-my-ip`)",
    )
    p_ssh.add_argument("--ssh-key", default=None, help="Optional SSH public key string or `.pub` file path")
    p_ssh.add_argument("--ttl", type=int, default=300, help="Short-lived SSH certificate TTL in seconds")
    p_ssh.add_argument(
        "--print-command",
        action="store_true",
        default=False,
        help="Print ready-to-run `ssh` command metadata without launching an interactive shell",
    )

    p_ports = pods_sub.add_parser("ports", help="Inspect HTTP/WS tunnels, raw TCP ports, and SSH endpoint for a pod")
    p_ports.add_argument("pod_id", help="Compute Pod identifier")

    p_del = pods_sub.add_parser("delete", help="Terminate and delete a Forward Compute Pod")
    p_del.add_argument("pod_id", help="Compute Pod identifier")


def register_compute_pods_parsers(sub: Any, *, cmp_sub: Any | None = None) -> None:
    """Register `fwdi pods ...` and the `fwdi compute pods ...` alias."""
    p_pods = sub.add_parser(
        "pods",
        help="Manage Forward Compute Pods (GPU and CPU Spot & On-Demand containers)",
    )
    pods_sub = p_pods.add_subparsers(dest="pods_action", required=True)
    _register_pods_subcommands(pods_sub)

    if cmp_sub is not None:
        p_cmp_pods = cmp_sub.add_parser(
            "pods",
            help="Manage Forward Compute Pods (alias for `fwdi pods`)",
        )
        cmp_pods_sub = p_cmp_pods.add_subparsers(dest="pods_action", required=True)
        _register_pods_subcommands(cmp_pods_sub)


def handle_compute_pods_command(args: Any, *, client: Any, idem_key: str | None = None) -> dict[str, Any] | None:
    """Execute `fwdi pods ...` and `fwdi compute pods ...` commands; returns `None` for other commands."""
    cmd = getattr(args, "command", None)
    is_pods = cmd == "pods" or (cmd == "compute" and getattr(args, "action", None) == "pods")
    if not is_pods:
        return None

    pods_client: ComputePodsClient = client.compute_pods
    action = getattr(args, "pods_action", None)

    if action == "availability":
        resp = pods_client.availability(
            compute_kind=args.kind,
            capacity_type=args.capacity,
            cloud=args.cloud,
            residency=args.residency,
            sku=args.sku,
            available_only=True if args.available_only else None,
        )
        return resp.model_dump(by_alias=True, exclude_none=True)

    if action == "create":
        caller_cidrs: list[str] = []
        if args.allow_my_ip or args.my_ip:
            caller_cidrs.append(resolve_caller_cidr(explicit_ip=args.my_ip))

        ssh_enabled = bool(args.ssh or args.ssh_key)
        ssh_cidrs: list[str] | None = None
        if args.ssh_allow_cidrs or (ssh_enabled and caller_cidrs):
            ssh_cidrs = [*list(args.ssh_allow_cidrs), *caller_cidrs]
        elif ssh_enabled:
            ssh_cidrs = []

        ssh_pub_key = resolve_ssh_public_key(args.ssh_key, fallback_default=ssh_enabled)

        memory_gib_val: int | float | None = None
        if args.memory_gib is not None:
            parsed_mem = parse_size_gib(args.memory_gib)
            memory_gib_val = int(parsed_mem) if parsed_mem.is_integer() else parsed_mem

        disk_gib_val: int | None = None
        if args.ephemeral_disk_gib is not None:
            disk_gib_val = max(1, int(round(parse_size_gib(args.ephemeral_disk_gib))))

        command_tokens = parse_command_spec(args.pod_command) if args.pod_command is not None else None
        env_map: dict[str, str] | None = None
        if args.env_vars:
            env_map = {}
            for raw_env in args.env_vars:
                k, v = parse_env_spec(raw_env)
                env_map[k] = v

        secret_refs = [parse_secret_ref_spec(s) for s in args.secret_refs] if args.secret_refs else None
        parsed_ports = (
            [parse_port_spec(p, extra_tcp_cidrs=caller_cidrs or None) for p in args.ports] if args.ports else None
        )
        parsed_volumes = [parse_volume_mount_spec(v) for v in args.volumes] if args.volumes else None

        created = pods_client.create(
            name=args.name,
            image=args.image,
            image_pull_secret_ref=args.image_pull_secret,
            compute_kind=args.kind,
            sku_id=args.sku,
            gpu_count=args.gpu_count,
            vcpus=args.vcpus,
            memory_gib=memory_gib_val,
            arch=args.arch,
            ephemeral_disk_gib=disk_gib_val,
            capacity_type=args.capacity,
            interruption_policy=args.interruption_policy,
            max_hourly_price_usd=args.max_price,
            price_quote_token=args.price_quote_token,
            allow_fallback_to_on_demand=bool(args.allow_fallback_to_on_demand),
            cloud=args.cloud,
            residency=args.residency,
            region=args.region,
            command=command_tokens,
            args=list(args.pod_args) if args.pod_args else None,
            env=env_map,
            secret_refs=secret_refs,
            ports=parsed_ports,
            volume_mounts=parsed_volumes,
            ssh_enabled=ssh_enabled,
            ssh_public_key=ssh_pub_key,
            ssh_allowed_cidrs=ssh_cidrs,
            idempotency_key=idem_key,
        )
        return created.model_dump(by_alias=True, exclude_none=True)

    if action == "list":
        listed = pods_client.list(
            status=args.status,
            compute_kind=args.kind,
            capacity_type=args.capacity,
            cloud=args.cloud,
            region=args.region,
            limit=args.limit,
        )
        return listed.model_dump(by_alias=True, exclude_none=True)

    if action == "get":
        pod = pods_client.get(args.pod_id)
        return pod.model_dump(by_alias=True, exclude_none=True)

    if action == "exec":
        cmd_tokens = list(args.cmd)
        if cmd_tokens and cmd_tokens[0] == "--":
            cmd_tokens = cmd_tokens[1:]
        if not cmd_tokens:
            raise ValueError("A non-empty command is required for `fwdi pods exec`.")
        cmd_str = cmd_tokens[0] if len(cmd_tokens) == 1 else shlex.join(cmd_tokens)
        exec_env: dict[str, str] | None = None
        if args.env_vars:
            exec_env = {}
            for raw_env in args.env_vars:
                k, v = parse_env_spec(raw_env)
                exec_env[k] = v
        exec_res = pods_client.exec(
            args.pod_id,
            cmd_str,
            workdir=args.workdir,
            env=exec_env,
            timeout_seconds=args.timeout,
        )
        return exec_res.model_dump(by_alias=True, exclude_none=True)

    if action == "ssh":
        cidrs: list[str] | None = None
        if args.allow_cidrs or args.allow_my_ip or args.my_ip:
            combined = list(args.allow_cidrs)
            if args.allow_my_ip or args.my_ip:
                combined.append(resolve_caller_cidr(explicit_ip=args.my_ip))
            cidrs = validate_cidr_allowlist(combined, field_name="allowedCidrs", allow_empty=False)
        pub_key = resolve_ssh_public_key(args.ssh_key, fallback_default=False)
        tok = pods_client.ssh_token(
            args.pod_id,
            allowed_cidrs=cidrs,
            public_key=pub_key,
            ttl_seconds=args.ttl,
        )
        out = tok.model_dump(by_alias=True, exclude_none=True)
        out["sshCommand"] = tok.format_ssh_command()
        if args.print_command:
            out["printCommand"] = True
        return out

    if action == "ports":
        ports_res = pods_client.ports(args.pod_id)
        return ports_res.model_dump(by_alias=True, exclude_none=True)

    if action == "delete":
        deleted = pods_client.delete(args.pod_id)
        return deleted.model_dump(by_alias=True, exclude_none=True)

    raise ValueError(f"Unsupported pods CLI subcommand: {action!r}")


__all__ = [
    "AvailabilityCapacityType",
    "AsyncComputePodsClient",
    "CapacityType",
    "ComputeArch",
    "ComputeAvailabilityKind",
    "ComputeCloud",
    "ComputeKind",
    "ComputePod",
    "ComputePodAvailabilityOffer",
    "ComputePodAvailabilityResponse",
    "ComputePodExecResult",
    "ComputePodListResponse",
    "ComputePodPort",
    "ComputePodPortsResponse",
    "ComputePodSecretRef",
    "ComputePodSshToken",
    "ComputePodVolumeMount",
    "ComputePodsClient",
    "ComputeResidency",
    "CreateComputePodRequest",
    "HttpPortAuth",
    "InterruptionPolicy",
    "PortProtocol",
    "format_ip_as_cidr",
    "format_ssh_command_from_endpoint",
    "handle_compute_pods_command",
    "parse_command_spec",
    "parse_env_spec",
    "parse_port_spec",
    "parse_secret_ref_spec",
    "parse_volume_mount_spec",
    "register_compute_pods_parsers",
    "resolve_caller_cidr",
    "resolve_ssh_public_key",
    "validate_cidr_allowlist",
    "validate_pod_resource_id",
]
