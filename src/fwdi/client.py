"""Official Python SDK for Forward Intelligence (`api.fwdi.ai` and `bff.fwdi.ai`)."""

from __future__ import annotations

import asyncio
import re
import time
import urllib.parse
import uuid
from collections.abc import Awaitable, Callable, Mapping, Sequence
from decimal import Decimal
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

import httpx

if TYPE_CHECKING:
    from fwdi.compute_pods import AsyncComputePodsClient, ComputePodsClient

from fwdi import _connection
from fwdi._generated import GeneratedAsyncOperationsMixin, GeneratedSyncOperationsMixin
from fwdi._generated.models import CreateScheduledIdleWindowRequest, UpdateElasticYieldPolicyRequest
from fwdi._reimaginer_ops import (
    build_dual_sod_sign_off_payload,
    build_shadow_calibration_payload,
    validate_reimaginer_path_id,
)
from fwdi.cluster_ops import (
    build_add_ssh_key_payload,
    build_approve_drain_payload,
    build_converge_gpu_nodes_payload,
    build_list_hardware_faults_params,
    build_lustre_resize_payload,
    build_node_access_payload,
    build_node_access_reimage_payload,
    build_private_link_payload,
    build_remediation_policy_payload,
    build_remittance_advice_payload,
    build_s3_mount_payload,
    build_self_heal_payload,
    build_ssh_keys_payload,
    build_swap_generation_payload,
    validate_cluster_id,
    validate_cluster_resource_id,
    validate_hardware_fault_cluster_id,
    validate_hardware_fault_incident_id,
)

_SAFE_PARTNER_NODE_ID_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._:@+~-]{0,255}$")


def _encode_rl_path_id(value: str, *, field_name: str) -> str:
    """Validate an RL path identifier (`batch_id` / `revision_id`) fail-closed against traversal."""
    code = f"INVALID_{field_name.upper()}"
    if not isinstance(value, str) or not value or not value.strip() or value != value.strip():
        raise ValueError(f"{code}: {field_name} must be a non-empty string without surrounding whitespace.")
    if ".." in value or not _SAFE_PARTNER_NODE_ID_RE.fullmatch(value):
        raise ValueError(f"{code}: unsafe or invalid {field_name} {value!r}.")
    return urllib.parse.quote(value, safe="")


def _encode_partner_node_id(node_id: str) -> str:
    """Validate a partner node identifier fail-closed and return its URL-encoded path segment."""
    if not isinstance(node_id, str):
        raise ValueError("INVALID_PARTNER_NODE_ID: node_id must be a non-empty string.")
    if not node_id or not node_id.strip():
        raise ValueError("INVALID_PARTNER_NODE_ID: node_id must be non-empty.")
    if node_id != node_id.strip():
        raise ValueError("INVALID_PARTNER_NODE_ID: node_id must not contain leading or trailing whitespace.")
    if ".." in node_id or not _SAFE_PARTNER_NODE_ID_RE.fullmatch(node_id):
        raise ValueError(f"INVALID_PARTNER_NODE_ID: unsafe or invalid partner node ID {node_id!r}.")
    return urllib.parse.quote(node_id, safe="")


def _raise_for_cluster_control_plane_status(resp: httpx.Response, *, feature_name: str) -> None:
    """Raise an actionable error if an older environment returns an unmatched 404 or 501."""
    if resp.status_code == 501:
        raise RuntimeError(
            f"{feature_name}_NOT_IMPLEMENTED: target Grid API returned HTTP 501; "
            "upgrade the target environment or inspect `forward status`."
        )
    if resp.status_code == 404:
        try:
            body = resp.json()
        except ValueError:
            body = None
        if isinstance(body, Mapping) and body.get("detail") == "Not Found":
            raise RuntimeError(
                f"{feature_name}_ROUTE_UNAVAILABLE: target Grid API returned unmatched HTTP 404 for "
                f"{resp.request.method} {resp.request.url.path}; this environment does not yet expose the "
                "signed Plane 2B control-plane endpoint."
            )
    resp.raise_for_status()


def _build_estimate_payload(
    *,
    goal: str,
    tools: Sequence[str] = (),
    tier_policy: str = "flash_first",
    history_length: int = 0,
) -> dict[str, Any]:
    return {
        "goal": goal,
        "tools": list(tools),
        "tier_policy": tier_policy.replace("-", "_"),
        "history_length": history_length,
    }


def _build_agent_payload(
    *,
    goal: str,
    agent_id: str = "forward_triage",
    tools: Sequence[str] = (),
    budget: dict[str, Any] | None = None,
    max_acu: float | None = None,
    grounding: str = "strict",
    latency_class: str = "standard",
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "agent_id": agent_id,
        "goal": goal,
        "tools": list(tools),
        "grounding": grounding,
        "latency_class": latency_class,
    }
    if budget is not None:
        merged_budget = dict(budget)
        if max_acu is not None:
            merged_budget["max_acu"] = float(max_acu)
            merged_budget.pop("max_credits", None)
        payload["budget"] = merged_budget
    elif max_acu is not None:
        payload["budget"] = {"max_acu": float(max_acu)}
    if context is not None:
        payload["context"] = dict(context)
    return payload


def _default_grid_base_url(base_url: str) -> str:
    return _connection.default_control_plane(base_url)


class _AudienceBearerAuth(httpx.Auth):
    """httpx Auth handler that attaches audience-separated Service-Account JWTs on demand."""

    def __init__(self, provider: Any, *, audience: str) -> None:
        self._provider = provider
        self._audience = audience

    def sync_auth_flow(self, request: httpx.Request) -> Any:
        token = self._provider.get_token(audience=self._audience)
        request.headers["Authorization"] = f"Bearer {token}"
        response = yield request
        if response.status_code == 401:
            token = self._provider.get_token(audience=self._audience, force_refresh=True)
            request.headers["Authorization"] = f"Bearer {token}"
            yield request

    async def async_auth_flow(self, request: httpx.Request) -> Any:
        if hasattr(self._provider, "aget_token"):
            token = await self._provider.aget_token(audience=self._audience)
        else:
            token = await asyncio.to_thread(self._provider.get_token, audience=self._audience)
        request.headers["Authorization"] = f"Bearer {token}"
        response = yield request
        if response.status_code == 401:
            if hasattr(self._provider, "aget_token"):
                token = await self._provider.aget_token(audience=self._audience, force_refresh=True)
            else:
                token = await asyncio.to_thread(self._provider.get_token, audience=self._audience, force_refresh=True)
            request.headers["Authorization"] = f"Bearer {token}"
            yield request


class ForwardClient(GeneratedSyncOperationsMixin):
    """Synchronous client for Forward Inference (`api.fwdi.ai`) and Control Plane (`bff.fwdi.ai`)."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout: float = 600.0,
        *,
        grid_base_url: str | None = None,
        grid_token: str | None = None,
        org_id: str | None = None,
        client_id: str | None = None,
        client_secret: str | None = None,
        oidc_provider: str | None = None,
        subject_token: str | None = None,
        auth_url: str | None = None,
        token_provider: Any = None,
        transport: httpx.BaseTransport | None = None,
        grid_transport: httpx.BaseTransport | None = None,
        auth_transport: httpx.BaseTransport | None = None,
        act_for_org: str | None = None,
        action_request_id: str | None = None,
        home_region: str | None = None,
        endpoint_region: str | None = None,
        target_region: str | None = None,
        placement_zone: str | None = None,
    ) -> None:
        from fwdi.service_accounts import ServiceAccountTokenProvider, default_auth_url

        self.base_url, self.grid_base_url, self._target_region = _connection.resolve_client_endpoints(
            base_url=base_url,
            grid_base_url=grid_base_url,
            auth_url=auth_url,
            home_region=home_region,
            endpoint_region=endpoint_region,
            target_region=target_region,
            placement_zone=placement_zone,
        )
        self.auth_url = (auth_url or default_auth_url(self.base_url)).rstrip("/")
        self._last_residency_headers: dict[str, str | None] = {
            "execution_region": None,
            "residency_mode": None,
        }
        api_key = _connection.api_credential(api_key)
        org_id = _connection.organization(org_id)
        resolved_client_id = (client_id if client_id is not None else _connection.env_value("FWDI_CLIENT_ID")) or ""
        resolved_client_secret = (
            client_secret if client_secret is not None else _connection.env_value("FWDI_CLIENT_SECRET")
        ) or None
        resolved_provider = token_provider
        if (
            resolved_provider is None
            and resolved_client_id
            and (resolved_client_secret or oidc_provider or subject_token)
        ):
            resolved_provider = ServiceAccountTokenProvider(
                client_id=resolved_client_id,
                client_secret=resolved_client_secret,
                oidc_provider=oidc_provider,
                subject_token=subject_token,
                auth_url=self.auth_url,
                transport=auth_transport or transport,
            )
        self._token_provider = resolved_provider
        self._auth_transport = auth_transport or transport
        headers = _connection.headers(
            "" if resolved_provider is not None else api_key,
            org_id,
            target_region=self._target_region,
        )
        grid_credential = _connection.grid_credential(grid_token, api_key)
        self._grid_credential = grid_credential
        grid_headers = _connection.headers(
            "" if resolved_provider is not None else grid_credential,
            org_id,
            target_region=self._target_region,
        )
        api_auth = (
            _AudienceBearerAuth(resolved_provider, audience=self.base_url) if resolved_provider is not None else None
        )
        grid_auth = (
            _AudienceBearerAuth(resolved_provider, audience=self.grid_base_url)
            if resolved_provider is not None
            else None
        )

        def _capture_residency(response: httpx.Response) -> None:
            exec_reg = response.headers.get(_connection.EXECUTION_REGION_HEADER)
            res_mode = response.headers.get(_connection.RESIDENCY_MODE_HEADER)
            if exec_reg or res_mode:
                self._last_residency_headers = {
                    "execution_region": exec_reg,
                    "residency_mode": res_mode,
                }

        self._client = httpx.Client(
            base_url=self.base_url,
            headers=headers,
            auth=api_auth,
            timeout=timeout,
            transport=transport,
            event_hooks={"response": [_capture_residency]},
        )
        self._api_key = api_key
        self._org_id = org_id
        self._grid_client = httpx.Client(
            base_url=self.grid_base_url,
            headers=grid_headers,
            auth=grid_auth,
            timeout=timeout,
            transport=grid_transport if grid_transport is not None else transport,
            event_hooks={"response": [_capture_residency]},
        )
        self.set_acting_for(act_for_org, action_request_id=action_request_id)

    @property
    def target_region(self) -> str | None:
        """Explicit `X-Fwdi-Target-Region` override configured on this client (`ENG-11160`)."""
        return self._target_region

    @property
    def last_residency_headers(self) -> dict[str, str | None]:
        """Last observed `X-Fwdi-Execution-Region` and `X-Fwdi-Residency-Mode` response headers (`ENG-11160`)."""
        return dict(self._last_residency_headers)

    def set_acting_for(
        self,
        owner_org_id: str | None = None,
        *,
        action_request_id: str | None = None,
    ) -> None:
        """Bind or clear cross-organization acting-for headers (`X-Fwdi-Act-For-Org`, `X-Fwdi-Action-Request-Id`)."""
        clean_owner = owner_org_id.strip() if isinstance(owner_org_id, str) and owner_org_id.strip() else None
        clean_req = (
            action_request_id.strip() if isinstance(action_request_id, str) and action_request_id.strip() else None
        )
        if clean_owner is not None:
            self._grid_client.headers["X-Fwdi-Act-For-Org"] = clean_owner
        else:
            self._grid_client.headers.pop("X-Fwdi-Act-For-Org", None)
        if clean_req is not None:
            self._grid_client.headers["X-Fwdi-Action-Request-Id"] = clean_req
        else:
            self._grid_client.headers.pop("X-Fwdi-Action-Request-Id", None)

    @property
    def service_accounts(self) -> Any:
        """Return a `ServiceAccountsClient` bound to this client's identity host, token, and org."""
        from fwdi.service_accounts import ServiceAccountsClient

        return ServiceAccountsClient(
            auth_url=self.auth_url,
            bearer_token=self._grid_credential,
            org_id=self._org_id,
            transport=self._auth_transport,
        )

    @property
    def training(self) -> Any:
        """Return a ``fwdi.training.ServiceClient`` sharing this client's connection & credentials."""
        from fwdi.training.client import ServiceClient

        return ServiceClient(
            base_url=self.base_url,
            api_key=self._api_key,
            org_id=self._org_id,
            client=self._client,
        )

    @property
    def secops(self) -> Any:
        """Return a ``fwdi.secops.SecOpsClient`` sharing this client's Grid control-plane connection."""
        from fwdi.secops import SecOpsClient

        return SecOpsClient(self._grid_client)

    @property
    def compute_pods(self) -> ComputePodsClient:
        """Return a ``fwdi.compute_pods.ComputePodsClient`` sharing this client's Grid control-plane connection."""
        from fwdi.compute_pods import ComputePodsClient

        return ComputePodsClient(self._grid_client)

    def health(self) -> dict[str, str]:
        r = self._client.get("/health")
        r.raise_for_status()
        return r.json()

    def list_models(self, *, hosting_provider: str | None = None) -> dict[str, Any]:
        if hosting_provider is not None:
            r = self._grid_client.get("/v1/models", params={"hostingProvider": hosting_provider})
        else:
            r = self._client.get("/v1/models")
        r.raise_for_status()
        return r.json()

    def chat_completions(self, **kwargs: Any) -> dict[str, Any]:
        r = self._client.post("/v1/chat/completions", json=kwargs)
        r.raise_for_status()
        return r.json()

    def messages(self, **kwargs: Any) -> dict[str, Any]:
        """Invoke Anthropic Messages API compatible Serverless Inference (`POST /v1/messages`)."""
        r = self._client.post("/v1/messages", json=kwargs)
        r.raise_for_status()
        return r.json()

    def submit_sft_job(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/training/sft", json=spec)
        r.raise_for_status()
        return r.json()

    def submit_rl_job(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/training/rl", json=spec)
        r.raise_for_status()
        return r.json()

    def submit_agentic_rl_job(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/training/agentic-rl", json=spec)
        r.raise_for_status()
        return r.json()

    def submit_pretrain_job(
        self,
        spec: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._grid_client.post("/v1/training/pretrain", json=spec, headers=headers)
        r.raise_for_status()
        return r.json()

    def submit_training_job(
        self,
        spec: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._grid_client.post("/v1/training/jobs", json=spec, headers=headers)
        r.raise_for_status()
        return r.json()

    def get_training_job(self, job_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/jobs/{job_id}")
        r.raise_for_status()
        return r.json()

    def _agent_request(
        self,
        method: str,
        agent_path: str,
        *,
        bff_path: str,
        json: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        """Send an agent-plane request to ``api`` (`/v1/agent/*`), falling back to Grid BFF (`/v1/agents/*`) on 404."""
        r = self._client.request(method, agent_path, json=json, headers=headers)
        if r.status_code == 404:
            r_bff = self._grid_client.request(method, bff_path, json=json, headers=headers)
            if r_bff.status_code != 404:
                return r_bff
        return r

    def estimate_agent_run(
        self,
        *,
        goal: str,
        tools: Sequence[str] = (),
        tier_policy: str = "flash-first",
        history_length: int = 0,
    ) -> dict[str, Any]:
        payload = _build_estimate_payload(
            goal=goal,
            tools=tools,
            tier_policy=tier_policy,
            history_length=history_length,
        )
        r = self._agent_request("POST", "/v1/agent/estimate", bff_path="/v1/agents/estimate", json=payload)
        r.raise_for_status()
        return r.json()

    def delegate_agent_run(
        self,
        *,
        goal: str,
        agent_id: str = "forward_triage",
        tools: Sequence[str] = (),
        budget: dict[str, Any] | None = None,
        max_acu: float | None = None,
        grounding: str = "strict",
        latency_class: str = "standard",
        context: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        payload = _build_agent_payload(
            goal=goal,
            agent_id=agent_id,
            tools=tools,
            budget=budget,
            max_acu=max_acu,
            grounding=grounding,
            latency_class=latency_class,
            context=context,
        )
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._agent_request(
            "POST",
            "/v1/agent/delegate",
            bff_path="/v1/agents/delegate",
            json=payload,
            headers=headers,
        )
        r.raise_for_status()
        return r.json()

    def get_agent_run(self, run_id: str) -> dict[str, Any]:
        r = self._agent_request("GET", f"/v1/agent/runs/{run_id}", bff_path=f"/v1/agents/runs/{run_id}")
        if r.status_code == 404:
            # Grid BFF exposes list + receipt endpoints (`GET /v1/agents/runs` and `/receipt`).
            listed = self._grid_client.get("/v1/agents/runs", params={"limit": 100})
            if listed.status_code == 200:
                payload = listed.json()
                runs = payload.get("runs") if isinstance(payload, dict) else None
                if isinstance(runs, list):
                    for item in runs:
                        if (
                            isinstance(item, dict)
                            and str(item.get("run_id") or item.get("runId") or item.get("id") or "") == run_id
                        ):
                            return item
        r.raise_for_status()
        return r.json()

    def get_agent_receipt(self, run_id: str) -> dict[str, Any]:
        r = self._agent_request(
            "GET",
            f"/v1/agent/runs/{run_id}/receipt",
            bff_path=f"/v1/agents/runs/{run_id}/receipt",
        )
        r.raise_for_status()
        return r.json()

    def resume_agent_run(
        self,
        run_id: str,
        *,
        decision: str,
        note: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"decision": decision}
        if note is not None:
            body["note"] = note
        r = self._agent_request(
            "POST",
            f"/v1/agent/runs/{run_id}/resume",
            bff_path=f"/v1/agents/runs/{run_id}/resume",
            json=body,
        )
        r.raise_for_status()
        return r.json()

    def get_agent_catalog(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/agents/catalog")
        r.raise_for_status()
        return r.json()

    def list_agent_runs(self, *, limit: int = 20) -> dict[str, Any]:
        r = self._grid_client.get("/v1/agents/runs", params={"limit": limit})
        r.raise_for_status()
        return r.json()

    def get_agent_run_by_idempotency_key(self, idempotency_key: str) -> dict[str, Any]:
        encoded = urllib.parse.quote(idempotency_key, safe="")
        r = self._agent_request(
            "GET",
            f"/v1/agent/runs/by-idempotency/{encoded}",
            bff_path=f"/v1/agents/runs/by-idempotency/{encoded}",
        )
        r.raise_for_status()
        return r.json()

    def cancel_agent_run(self, run_id: str) -> dict[str, Any]:
        encoded = urllib.parse.quote(run_id, safe="")
        r = self._agent_request(
            "POST",
            f"/v1/agent/runs/{encoded}/cancel",
            bff_path=f"/v1/agents/runs/{encoded}/cancel",
        )
        r.raise_for_status()
        return r.json()

    # --- MCP Connections & Agent Vaults (FCLI-10) ---

    def list_mcp_servers(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/agents/mcp-servers")
        r.raise_for_status()
        return r.json()

    def verify_mcp_server(self, server_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/agents/mcp-servers/{server_id}:verify")
        r.raise_for_status()
        return r.json()

    def disconnect_mcp_server(self, server_id: str) -> dict[str, Any]:
        r = self._grid_client.delete(f"/v1/agents/mcp-servers/{server_id}")
        r.raise_for_status()
        return r.json()

    def list_vaults(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/agents/vaults")
        r.raise_for_status()
        return r.json()

    def get_vault(self, vault_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/agents/vaults/{vault_id}")
        r.raise_for_status()
        return r.json()

    def list_vault_files(self, vault_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/agents/vaults/{vault_id}/files")
        r.raise_for_status()
        return r.json()

    def presign_vault_upload(
        self,
        vault_id: str,
        *,
        filename: str,
        content_type: str = "application/octet-stream",
        ttl_seconds: int = 900,
    ) -> dict[str, Any]:
        r = self._grid_client.post(
            f"/v1/agents/vaults/{vault_id}/presign-upload",
            json={"filename": filename, "contentType": content_type, "ttlSeconds": ttl_seconds},
        )
        r.raise_for_status()
        return r.json()

    def upload_vault_file(
        self,
        vault_id: str,
        file_path: str | Path,
        *,
        content_type: str = "application/octet-stream",
        max_bytes: int = 50 * 1024 * 1024,
    ) -> dict[str, Any]:
        import base64
        import hashlib

        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"Vault upload file not found: {path}")
        size = path.stat().st_size
        if size > max_bytes:
            raise ValueError(
                f"VAULT_UPLOAD_TOO_LARGE: file {path.name!r} is {size} bytes, "
                f"exceeding bounded limit {max_bytes} bytes."
            )
        content = path.read_bytes()
        sha256_hex = hashlib.sha256(content).hexdigest()
        # Use TUS 1.0.0 creation-with-upload so the server persists the file into vault metadata
        # (visible in `vault files` and removable via `vault delete-file`) without exposing presigned URLs.
        tus_payload = {
            "filename": path.name,
            "contentType": content_type,
            "sizeBytes": len(content),
            "contentBase64": base64.b64encode(content).decode("ascii"),
        }
        try:
            r = self._grid_client.post(
                f"/v1/agents/vaults/{vault_id}/tus",
                json=tus_payload,
                headers={"Tus-Resumable": "1.0.0"},
            )
            r.raise_for_status()
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code
            raise RuntimeError(
                f"VAULT_UPLOAD_FAILED: vault upload rejected with HTTP {status_code} (details redacted)."
            ) from None
        except httpx.HTTPError as exc:
            raise RuntimeError(f"VAULT_UPLOAD_FAILED: transport error ({type(exc).__name__}).") from None

        data = r.json()
        file_rec = data.get("file") if isinstance(data, dict) else None
        upload_id = str(data.get("uploadId") or "") if isinstance(data, dict) else ""
        if file_rec is None and upload_id and not bool(data.get("completed")):
            # Finalize zero-byte or unfinalized TUS sessions cleanly so vault metadata is persisted.
            try:
                p_resp = self._grid_client.patch(
                    f"/v1/agents/vaults/{vault_id}/tus/{upload_id}",
                    json={"offset": int(data.get("offset") or 0), "chunkBase64": ""},
                    headers={"Tus-Resumable": "1.0.0", "Upload-Offset": str(int(data.get("offset") or 0))},
                )
                p_resp.raise_for_status()
            except httpx.HTTPStatusError as exc:
                raise RuntimeError(
                    f"VAULT_UPLOAD_FAILED: vault finalization rejected with HTTP {exc.response.status_code} "
                    "(details redacted)."
                ) from None
            except httpx.HTTPError as exc:
                raise RuntimeError(f"VAULT_UPLOAD_FAILED: transport error ({type(exc).__name__}).") from None
            if p_resp.content:
                p_data = p_resp.json()
                if isinstance(p_data, dict):
                    file_rec = p_data.get("file") or file_rec

        file_id = (
            str(file_rec.get("fileId") or file_rec.get("id") or "")
            if isinstance(file_rec, dict)
            else str(r.headers.get("X-Vault-File-Id") or "")
        )
        return {
            "status": "uploaded",
            "vaultId": str(data.get("vaultId") or vault_id) if isinstance(data, dict) else vault_id,
            "uploadId": upload_id,
            "fileId": file_id or None,
            "filename": path.name,
            "objectKey": (file_rec.get("s3Key") or file_rec.get("objectKey")) if isinstance(file_rec, dict) else None,
            "uri": (file_rec.get("s3Uri") or file_rec.get("uri")) if isinstance(file_rec, dict) else None,
            "bytes": len(content),
            "sha256": sha256_hex,
        }

    def delete_vault_file(self, vault_id: str, file_id: str) -> dict[str, Any]:
        r = self._grid_client.delete(f"/v1/agents/vaults/{vault_id}/files/{file_id}")
        r.raise_for_status()
        return r.json()

    # --- Forward 2.0 Sandboxes (Control Plane) ---

    def list_sandboxes(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/sandboxes")
        r.raise_for_status()
        return r.json()

    def get_sandbox(self, sandbox_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/sandboxes/{sandbox_id}")
        r.raise_for_status()
        return r.json()

    def create_sandbox(
        self,
        spec: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._grid_client.post("/v1/sandboxes", json=spec, headers=headers)
        r.raise_for_status()
        return r.json()

    def exec_sandbox(self, sandbox_id: str, command: str, *, workdir: str = "/workspace") -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/sandboxes/{sandbox_id}/exec", json={"command": command, "workdir": workdir})
        r.raise_for_status()
        return r.json()

    def pause_sandbox(self, sandbox_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/sandboxes/{sandbox_id}/pause")
        r.raise_for_status()
        return r.json()

    def resume_sandbox(self, sandbox_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/sandboxes/{sandbox_id}/resume")
        r.raise_for_status()
        return r.json()

    def checkpoint_sandbox(self, sandbox_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/sandboxes/{sandbox_id}/checkpoint")
        r.raise_for_status()
        return r.json()

    def snapshot_sandbox(self, sandbox_id: str, *, name: str | None = None) -> dict[str, Any]:
        body = {"name": name} if name else None
        r = self._grid_client.post(f"/v1/sandboxes/{sandbox_id}/snapshot", json=body)
        r.raise_for_status()
        return r.json()

    def fork_sandbox(
        self,
        sandbox_id: str,
        *,
        count: int = 1,
        with_memory: bool = True,
        name: str | None = None,
        prefix: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"count": count, "withMemory": with_memory}
        resolved_name = name or prefix
        if resolved_name:
            body["name"] = resolved_name
        if prefix:
            body["prefix"] = prefix
        r = self._grid_client.post(f"/v1/sandboxes/{sandbox_id}/fork", json=body)
        r.raise_for_status()
        return r.json()

    def upgrade_sandbox_openshell(
        self, sandbox_id: str, *, target_tier: str = "dedicated_openshell_c4a"
    ) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/sandboxes/{sandbox_id}/upgrade-openshell", json={"targetTier": target_tier})
        r.raise_for_status()
        return r.json()

    def create_sandbox_network(self, name: str, *, rules: Sequence[dict[str, Any]] = ()) -> dict[str, Any]:
        r = self._grid_client.post("/v1/sandboxes/networks", json={"name": name, "rules": list(rules)})
        r.raise_for_status()
        return r.json()

    def create_sandbox_tunnel(
        self,
        sandbox_id: str,
        target_port: int,
        *,
        require_auth: bool = True,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"targetPort": target_port, "requireAuth": require_auth}
        r = self._grid_client.post(
            f"/v1/sandboxes/{sandbox_id}/tunnels",
            json=body,
        )
        r.raise_for_status()
        return r.json()

    def create_sandbox_ssh_token(
        self,
        sandbox_id: str,
        *,
        allowed_cidrs: Sequence[str] | None = None,
        public_key: str | None = None,
        ttl_seconds: int = 300,
    ) -> dict[str, Any]:
        """Mint a short-lived SSH certificate and endpoint (`POST /v1/sandboxes/{sandbox_id}/ssh-token`)."""
        from fwdi.compute_pods import _build_ssh_token_payload, validate_pod_resource_id

        sid = validate_pod_resource_id(sandbox_id, field_name="sandbox_id")
        payload = _build_ssh_token_payload(
            allowed_cidrs=allowed_cidrs,
            public_key=public_key,
            ttl_seconds=ttl_seconds,
        )
        r = self._grid_client.post(f"/v1/sandboxes/{sid}/ssh-token", json=payload)
        r.raise_for_status()
        return r.json()

    def terminate_sandbox(self, sandbox_id: str) -> dict[str, Any]:
        r = self._grid_client.delete(f"/v1/sandboxes/{sandbox_id}")
        r.raise_for_status()
        return r.json()

    # --- Forward 2.0 Environments & Verifiers ---

    def list_environments(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/environments")
        r.raise_for_status()
        return r.json()

    def get_environment(self, env_id_or_slug: str, *, version: str | None = None) -> dict[str, Any]:
        cleaned = env_id_or_slug.lstrip("/")
        params = {"version": version} if version else None
        r = self._grid_client.get(f"/v1/environments/{cleaned}", params=params)
        r.raise_for_status()
        return r.json()

    def register_environment(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/environments", json=spec)
        r.raise_for_status()
        return r.json()

    # --- Forward 2.0 Evaluations ---

    def score_non_generative(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/evaluations", json=spec)
        r.raise_for_status()
        return r.json()

    def list_hosted_evals(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/evaluations/hosted")
        r.raise_for_status()
        return r.json()

    def run_hosted_eval(
        self,
        spec: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._grid_client.post("/v1/evaluations/hosted", json=spec, headers=headers)
        r.raise_for_status()
        return r.json()

    def get_hosted_eval(self, run_id: str) -> dict[str, Any]:
        """Look up a hosted evaluation run status from `GET /v1/evaluations/hosted`."""
        listing = self.list_hosted_evals()
        runs = listing.get("runs", listing.get("items", []))
        if isinstance(runs, list):
            for item in runs:
                if isinstance(item, dict) and str(item.get("id") or item.get("runId") or "") == run_id:
                    return item
        raise KeyError(f"Hosted evaluation run '{run_id}' not found")

    def get_eval_leaderboard(self, *, environment_slug: str | None = None) -> dict[str, Any]:
        params = {"environmentSlug": environment_slug} if environment_slug else None
        r = self._grid_client.get("/v1/evaluations/leaderboard", params=params)
        r.raise_for_status()
        return r.json()

    # --- Forward 2.0 Traces ---

    def list_traces(
        self,
        *,
        source: str | None = None,
        max_reward: float | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if source is not None:
            params["source"] = source
        if max_reward is not None:
            params["maxReward"] = max_reward
        if limit is not None:
            params["limit"] = int(limit)
        r = self._grid_client.get("/v1/traces", params=params or None)
        r.raise_for_status()
        data = r.json()
        if limit is not None and isinstance(data, dict):
            if isinstance(data.get("traces"), list):
                data = {**data, "traces": data["traces"][: int(limit)]}
            elif isinstance(data.get("items"), list):
                data = {**data, "items": data["items"][: int(limit)]}
        return data

    def ingest_trace(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/traces", json=spec)
        r.raise_for_status()
        return r.json()

    def promote_trace(self, trace_id: str, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/traces/{trace_id}/promote", json=spec)
        r.raise_for_status()
        return r.json()

    # --- Forward 2.0 Training Volumes & Lifecycle ---

    def list_volumes(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/volumes")
        r.raise_for_status()
        return r.json()

    def create_volume(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/volumes", json=spec)
        r.raise_for_status()
        return r.json()

    def delete_volume(self, volume_id: str) -> dict[str, Any]:
        r = self._grid_client.delete(f"/v1/volumes/{volume_id}")
        r.raise_for_status()
        return r.json()

    def pause_training_job(self, job_id: str, *, reason: str | None = None) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/training/jobs/{job_id}:pause", json={"reason": reason})
        r.raise_for_status()
        return r.json()

    def resume_training_job(self, job_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/training/jobs/{job_id}:resume")
        r.raise_for_status()
        return r.json()

    def deploy_training_checkpoint(
        self,
        job_id: str,
        *,
        step: int,
        mode: str = "multi_lora",
        adapter_name: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"step": step, "mode": mode}
        if adapter_name:
            body["adapterName"] = adapter_name
        r = self._grid_client.post(f"/v1/training/jobs/{job_id}:deploy", json=body)
        r.raise_for_status()
        return r.json()

    # --- Forward 2.0 On-Demand Compute & Elastic Yield ---

    def list_on_demand_skus(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/clusters/on-demand/skus")
        r.raise_for_status()
        return r.json()

    def list_on_demand_allocations(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/clusters/on-demand")
        r.raise_for_status()
        return r.json()

    def launch_on_demand(
        self,
        spec: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._grid_client.post("/v1/clusters/on-demand/launch", json=spec, headers=headers)
        r.raise_for_status()
        return r.json()

    def exec_on_demand(
        self,
        allocation_id: str,
        command: str,
        *,
        node_index: int = 0,
        timeout_seconds: int = 120,
    ) -> dict[str, Any]:
        r = self._grid_client.post(
            f"/v1/clusters/on-demand/{allocation_id}/exec",
            json={
                "command": command,
                "nodeIndex": node_index,
                "timeoutSeconds": timeout_seconds,
            },
        )
        r.raise_for_status()
        return r.json()

    def terminate_on_demand(self, allocation_id: str) -> dict[str, Any]:
        r = self._grid_client.delete(f"/v1/clusters/on-demand/{allocation_id}")
        r.raise_for_status()
        return r.json()

    def get_elastic_yield_policy(self, cluster_id: str) -> dict[str, Any]:
        encoded_cluster = validate_cluster_id(cluster_id)
        r = self._grid_client.get(f"/v1/exchange/elastic-yield/clusters/{encoded_cluster}")
        r.raise_for_status()
        return r.json()

    def update_elastic_yield_policy(
        self,
        cluster_id: str,
        spec: Mapping[str, Any] | UpdateElasticYieldPolicyRequest,
    ) -> dict[str, Any]:
        encoded_cluster = validate_cluster_id(cluster_id)
        payload = (
            spec.model_dump(by_alias=True, exclude_none=True)
            if isinstance(spec, UpdateElasticYieldPolicyRequest)
            else dict(spec)
        )
        r = self._grid_client.put(f"/v1/exchange/elastic-yield/clusters/{encoded_cluster}", json=payload)
        r.raise_for_status()
        return r.json()

    def reclaim_elastic_yield_cluster(
        self,
        cluster_id: str,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        encoded_cluster = validate_cluster_id(cluster_id)
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.post(f"/v1/exchange/elastic-yield/clusters/{encoded_cluster}/reclaim", headers=headers)
        r.raise_for_status()
        return r.json()

    def list_elastic_yield_scheduled_windows(self, cluster_id: str) -> dict[str, Any]:
        """List Mode 1B scheduled idle lending windows for a Dedicated AI Cluster."""
        encoded_cluster = validate_cluster_id(cluster_id)
        r = self._grid_client.get(f"/v1/exchange/elastic-yield/clusters/{encoded_cluster}/windows")
        r.raise_for_status()
        return r.json()

    def create_elastic_yield_scheduled_window(
        self,
        cluster_id: str,
        spec: Mapping[str, Any] | CreateScheduledIdleWindowRequest,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Schedule a Mode 1B fixed idle lending window on a Dedicated AI Cluster."""
        encoded_cluster = validate_cluster_id(cluster_id)
        payload = (
            spec.model_dump(by_alias=True, exclude_none=True)
            if isinstance(spec, CreateScheduledIdleWindowRequest)
            else dict(spec)
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.post(
            f"/v1/exchange/elastic-yield/clusters/{encoded_cluster}/windows",
            json=payload,
            headers=headers,
        )
        r.raise_for_status()
        return r.json()

    def cancel_elastic_yield_scheduled_window(
        self,
        cluster_id: str,
        window_id: str,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Cancel a Mode 1B scheduled idle lending window on a Dedicated AI Cluster."""
        encoded_cluster = validate_cluster_id(cluster_id)
        encoded_window = validate_cluster_resource_id(window_id, field_name="window_id")
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.delete(
            f"/v1/exchange/elastic-yield/clusters/{encoded_cluster}/windows/{encoded_window}",
            headers=headers,
        )
        r.raise_for_status()
        return r.json()

    def trigger_elastic_yield_cluster_kill_switch(
        self,
        cluster_id: str,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Trigger the one-click Elastic Yield kill switch for a Dedicated AI Cluster."""
        encoded_cluster = validate_cluster_id(cluster_id)
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.post(
            f"/v1/exchange/elastic-yield/clusters/{encoded_cluster}/kill-switch",
            headers=headers,
        )
        r.raise_for_status()
        return r.json()

    def list_partner_nodes(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/exchange/partner-nodes")
        r.raise_for_status()
        return r.json()

    def enroll_partner_node(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/exchange/partner-nodes", json=spec)
        r.raise_for_status()
        return r.json()

    def certify_partner_node(self, node_id: str, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/exchange/partner-nodes/{node_id}/certify", json=spec)
        r.raise_for_status()
        return r.json()

    def heartbeat_partner_node(self, node_id: str, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/exchange/partner-nodes/{node_id}/heartbeat", json=spec)
        r.raise_for_status()
        return r.json()

    def withdraw_partner_node(self, node_id: str) -> dict[str, Any]:
        """Withdraw and deregister an enrolled Mode 2 partner supply node."""
        encoded_id = _encode_partner_node_id(node_id)
        r = self._grid_client.delete(f"/v1/exchange/partner-nodes/{encoded_id}")
        r.raise_for_status()
        return r.json() if r.content.strip() else {"id": node_id, "status": "withdrawn"}

    # --- Workspace Entitlements, Usage & Dedicated AI Clusters (ENG-9105 / DAC-17) ---

    def get_entitlements_summary(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/access-control/entitlements/summary")
        r.raise_for_status()
        return r.json()

    def get_usage_summary(
        self,
        *,
        from_ts: str | None = None,
        to_ts: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, str] = {}
        if from_ts:
            params["from"] = from_ts
        if to_ts:
            params["to"] = to_ts
        r = self._grid_client.get("/v1/usage", params=params or None)
        r.raise_for_status()
        return r.json()

    def get_usage_alerts(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/usage/alerts")
        r.raise_for_status()
        return r.json()

    def list_clusters(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/clusters")
        r.raise_for_status()
        return r.json()

    def get_cluster(self, cluster_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}")
        r.raise_for_status()
        return r.json()

    def get_cluster_kubeconfig(
        self,
        cluster_id: str,
        *,
        auth_mode: str = "workos_oidc",
    ) -> dict[str, Any]:
        api_auth_mode = "token" if auth_mode == "bearer" else auth_mode
        params = {"authMode": api_auth_mode} if api_auth_mode else None
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/kubeconfig", params=params)
        r.raise_for_status()
        return r.json()

    def get_cluster_ssh(self, cluster_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/ssh")
        r.raise_for_status()
        return r.json()

    def quote_cluster(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/clusters/quote", json=spec)
        r.raise_for_status()
        return r.json()

    def scheduler_quote(
        self,
        *,
        sku_id: str,
        workload_kind: str = "sandboxes",
        units_requested: int = 1,
        gpus_per_unit: int | None = None,
        vcpus_per_unit: int | None = None,
        zone: str = "global",
        regions: list[str] | tuple[str, ...] | None = None,
        zone_pin: str | None = None,
        cloud: str = "any",
        objective: str = "lowest_cost_to_finish",
        estimated_runtime_hours: float = 1.0,
        completion_deadline_hours: float | None = None,
        max_attempts: int = 3,
        max_hourly_price_usd: str | float | None = None,
        max_rtt_ms: float | None = None,
        allow_spot: bool = True,
        sovereign_p0b: bool = False,
        explain: bool = True,
    ) -> dict[str, Any]:
        """Request a multi-cloud placement quote (`POST /v1/scheduler/quote`) without reserving capacity."""
        placement: dict[str, Any] = {
            "zone": zone,
            "cloud": cloud,
        }
        if regions:
            placement["regions"] = list(regions)
        if zone_pin:
            placement["zone_pin"] = zone_pin
        payload: dict[str, Any] = {
            "sku_id": sku_id,
            "workload_kind": workload_kind,
            "units_requested": units_requested,
            "objective": objective,
            "estimated_runtime_hours": estimated_runtime_hours,
            "max_attempts": max_attempts,
            "allow_spot": allow_spot,
            "sovereign_p0b": sovereign_p0b,
            "explain": explain,
            "placement": placement,
        }
        if gpus_per_unit is not None:
            payload["gpus_per_unit"] = gpus_per_unit
        if vcpus_per_unit is not None:
            payload["vcpus_per_unit"] = vcpus_per_unit
        if completion_deadline_hours is not None:
            payload["completion_deadline_hours"] = completion_deadline_hours
        if max_hourly_price_usd is not None:
            payload["max_hourly_price_usd"] = str(max_hourly_price_usd)
        if max_rtt_ms is not None:
            payload["max_rtt_ms"] = max_rtt_ms
        r = self._grid_client.post("/v1/scheduler/quote", json=payload)
        r.raise_for_status()
        return r.json()

    def compute_availability(
        self,
        *,
        sku_id: str,
        zone: str = "global",
        regions: list[str] | tuple[str, ...] | None = None,
        cloud: str = "any",
        objective: str = "lowest_cost_to_finish",
        workload_kind: str = "sandboxes",
        units_requested: int = 1,
        gpus_per_unit: int | None = None,
        vcpus_per_unit: int | None = None,
        allow_spot: bool = True,
        sovereign_p0b: bool = False,
        max_rtt_ms: float | None = None,
    ) -> dict[str, Any]:
        """Inspect multi-cloud compute availability (`GET /v1/compute/availability`) without reserving capacity."""
        params: dict[str, Any] = {
            "sku_id": sku_id,
            "placement_zone": zone,
            "cloud": cloud,
            "objective": objective,
            "workload_kind": workload_kind,
            "units_requested": units_requested,
            "allow_spot": allow_spot,
            "sovereign_p0b": sovereign_p0b,
        }
        if regions:
            params["regions"] = ",".join(regions)
        if gpus_per_unit is not None:
            params["gpus_per_unit"] = gpus_per_unit
        if vcpus_per_unit is not None:
            params["vcpus_per_unit"] = vcpus_per_unit
        if max_rtt_ms is not None:
            params["max_rtt_ms"] = max_rtt_ms
        r = self._grid_client.get("/v1/compute/availability", params=params)
        r.raise_for_status()
        return r.json()

    def list_cluster_validation_runs(self, cluster_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/validation-runs")
        r.raise_for_status()
        return r.json()

    def get_cluster_logs(self, cluster_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/logs")
        r.raise_for_status()
        return r.json()

    def get_cluster_vcluster(self, cluster_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/vcluster")
        r.raise_for_status()
        return r.json()

    def get_cluster_provisioning_status(self, cluster_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/provisioning-status")
        r.raise_for_status()
        return r.json()

    # --- Files, File-Backed Batches & Dedicated Inference Deployments (FCLI-06) ---

    def upload_file(self, filename: str, content: bytes, *, purpose: str = "batch") -> dict[str, Any]:
        r = self._grid_client.post(
            "/v1/files",
            files={"file": (filename, content)},
            data={"purpose": purpose},
        )
        r.raise_for_status()
        return r.json()

    def list_files(self, *, purpose: str | None = None) -> dict[str, Any]:
        params = {"purpose": purpose} if purpose else None
        r = self._grid_client.get("/v1/files", params=params)
        r.raise_for_status()
        return r.json()

    def get_file(self, file_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/files/{file_id}")
        r.raise_for_status()
        return r.json()

    def download_file_bytes(self, file_id: str) -> bytes:
        r = self._grid_client.get(f"/v1/files/{file_id}/content")
        r.raise_for_status()
        return bytes(r.content)

    def delete_file(self, file_id: str) -> dict[str, Any]:
        r = self._grid_client.delete(f"/v1/files/{file_id}")
        r.raise_for_status()
        return r.json()

    def create_batch(
        self,
        *,
        input_file_id: str,
        endpoint: str = "/v1/chat/completions",
        completion_window: str = "24h",
        metadata: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "input_file_id": input_file_id,
            "endpoint": endpoint,
            "completion_window": completion_window,
        }
        if metadata:
            payload["metadata"] = dict(metadata)
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._grid_client.post("/v1/batches", json=payload, headers=headers)
        r.raise_for_status()
        return r.json()

    def list_batches(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/batches")
        r.raise_for_status()
        return r.json()

    def get_batch(self, batch_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/batches/{batch_id}")
        r.raise_for_status()
        return r.json()

    def cancel_batch(self, batch_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/batches/{batch_id}/cancel")
        r.raise_for_status()
        return r.json()

    def list_deployments(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/deployments")
        r.raise_for_status()
        return r.json()

    def get_deployment(self, deployment_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/deployments/{deployment_id}")
        r.raise_for_status()
        return r.json()

    def create_deployment(
        self,
        spec: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._grid_client.post("/v1/deployments", json=spec, headers=headers)
        r.raise_for_status()
        return r.json()

    def reconcile_deployment(self, deployment_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/deployments/{deployment_id}/reconcile")
        r.raise_for_status()
        return r.json()

    def delete_deployment(self, deployment_id: str) -> dict[str, Any]:
        r = self._grid_client.delete(f"/v1/deployments/{deployment_id}")
        r.raise_for_status()
        return r.json()

    # --- Training Lifecycle, Datasets, Auto-Training Plans & Native Sessions (FCLI-07 / FCLI-08) ---

    def list_training_jobs(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/training/jobs")
        r.raise_for_status()
        return r.json()

    def cancel_training_job(self, job_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/training/jobs/{job_id}:cancel")
        r.raise_for_status()
        return r.json()

    def get_training_report(self, job_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/jobs/{job_id}/report")
        r.raise_for_status()
        return r.json()

    def get_training_events(self, job_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/jobs/{job_id}/events")
        r.raise_for_status()
        return r.json()

    def get_training_checkpoints(self, job_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/jobs/{job_id}/checkpoints")
        r.raise_for_status()
        return r.json()

    def list_datasets(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/training/datasets")
        r.raise_for_status()
        return r.json()

    def get_dataset(self, dataset_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/datasets/{dataset_id}")
        r.raise_for_status()
        return r.json()

    def list_training_plans(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/training/plans")
        r.raise_for_status()
        return r.json()

    def get_training_plan(self, plan_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/plans/{plan_id}")
        r.raise_for_status()
        return r.json()

    def approve_training_plan(self, plan_id: str, *, notes: str | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {"notes": notes} if notes is not None else {}
        r = self._grid_client.post(f"/v1/training/plans/{plan_id}:approve", json=body)
        r.raise_for_status()
        return r.json()

    def submit_training_plan(self, plan_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/training/plans/{plan_id}:submit")
        r.raise_for_status()
        return r.json()

    def get_training_primitive_capabilities(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/training/primitives/capabilities")
        r.raise_for_status()
        return r.json()

    def list_training_sessions(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/training/primitives/sessions")
        r.raise_for_status()
        return r.json()

    def get_training_session(self, session_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/primitives/sessions/{session_id}")
        r.raise_for_status()
        return r.json()

    def list_training_session_futures(self, session_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/primitives/sessions/{session_id}/futures")
        r.raise_for_status()
        return r.json()

    def list_training_session_checkpoints(self, session_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/primitives/sessions/{session_id}/checkpoints")
        r.raise_for_status()
        return r.json()

    def park_training_session(self, session_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/training/primitives/sessions/{session_id}:park")
        r.raise_for_status()
        return r.json()

    def resume_training_session(self, session_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/training/primitives/sessions/{session_id}:resume")
        r.raise_for_status()
        return r.json()

    def close_training_session(self, session_id: str) -> dict[str, Any]:
        r = self._grid_client.delete(f"/v1/training/primitives/sessions/{session_id}")
        r.raise_for_status()
        return r.json()

    # --- Agent Templates, Hosted Apps & Sandbox Networks/Tunnels (FCLI-11 / FCLI-12) ---

    def list_sandbox_networks(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/sandboxes/networks")
        r.raise_for_status()
        return r.json()

    def list_sandbox_tunnels(self, sandbox_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/sandboxes/{sandbox_id}/tunnels")
        r.raise_for_status()
        return r.json()

    def list_templates(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/templates")
        r.raise_for_status()
        return r.json()

    def dry_run_template(self, template_id: str, spec: dict[str, Any] | None = None) -> dict[str, Any]:
        cleaned = template_id.lstrip("/")
        r = self._grid_client.post(f"/v1/templates/{cleaned}:dry-run", json=spec or {})
        r.raise_for_status()
        return r.json()

    def list_hosted_apps(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/agents/apps")
        r.raise_for_status()
        return r.json()

    def get_hosted_app(self, slug: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/agents/apps/{slug}")
        r.raise_for_status()
        return r.json()

    def list_hosted_app_approvals(self, slug: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/agents/apps/{slug}/approvals")
        r.raise_for_status()
        return r.json()

    def decide_hosted_app_approval(
        self,
        slug: str,
        approval_id: str,
        *,
        decision: str,
        note: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"decision": decision}
        if note is not None:
            body["notes"] = note
        r = self._grid_client.post(f"/v1/agents/apps/{slug}/approvals/{approval_id}/decide", json=body)
        r.raise_for_status()
        return r.json()

    # --- Workspace Keys, Onboarding, Settings, Usage Export, Governance, Audit, Webhooks & Status (FCLI-15) ---

    def list_keys(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/keys")
        r.raise_for_status()
        return r.json()

    def create_key(
        self,
        name: str,
        *,
        purpose: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        valid_purposes = {"inference", "agent", "agent_run", "agent_read", "reimaginer_approve"}
        if purpose is not None and purpose not in valid_purposes:
            raise ValueError(f"Unsupported key purpose {purpose!r}; valid: {sorted(valid_purposes)}")
        body: dict[str, Any] = {"name": name}
        if purpose is not None:
            body["purpose"] = purpose
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._grid_client.post("/v1/keys", json=body, headers=headers)
        r.raise_for_status()
        return r.json()

    def revoke_key(self, key_id: str) -> dict[str, Any]:
        r = self._grid_client.delete(f"/v1/keys/{key_id}")
        r.raise_for_status()
        return r.json() if r.content else {"id": key_id, "status": "revoked"}

    def get_onboarding_status(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/onboarding/status")
        r.raise_for_status()
        return r.json()

    def complete_onboarding(self, *, invite_code: str | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {}
        if invite_code is not None:
            body["inviteCode"] = invite_code
        r = self._grid_client.post("/v1/onboarding/complete", json=body)
        r.raise_for_status()
        return r.json()

    def get_organization_settings(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/settings/organization")
        r.raise_for_status()
        return r.json()

    def update_organization_settings(self, *, name: str) -> dict[str, Any]:
        r = self._grid_client.patch("/v1/settings/organization", json={"name": name})
        r.raise_for_status()
        return r.json()

    def get_usage_quota(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/usage/quota")
        r.raise_for_status()
        return r.json()

    def get_run_usage(self, run_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/usage/runs/{run_id}")
        r.raise_for_status()
        return r.json()

    def export_usage_csv(
        self,
        *,
        from_ts: str | None = None,
        to_ts: str | None = None,
    ) -> str:
        params: dict[str, str] = {"format": "csv"}
        if from_ts:
            params["from"] = from_ts
        if to_ts:
            params["to"] = to_ts
        r = self._grid_client.get("/v1/usage/export", params=params)
        r.raise_for_status()
        return r.text

    def check_usage_authorization(
        self,
        *,
        estimated_acu: float = 1.0,
        estimated_credits: int | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"estimatedAcu": float(estimated_acu)}
        if estimated_credits is not None:
            body["estimatedCredits"] = int(estimated_credits)
        r = self._grid_client.post("/v1/usage/authorization-check", json=body)
        r.raise_for_status()
        return r.json()

    def get_governance_policy(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/governance/policy")
        r.raise_for_status()
        return r.json()

    def update_governance_policy(self, policy: dict[str, Any]) -> dict[str, Any]:
        r = self._grid_client.put("/v1/governance/policy", json=policy)
        r.raise_for_status()
        return r.json()

    def get_routing_policy(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/policies/routing")
        r.raise_for_status()
        return r.json()

    def update_routing_policy(self, policy: dict[str, Any]) -> dict[str, Any]:
        r = self._grid_client.put("/v1/policies/routing", json=policy)
        r.raise_for_status()
        return r.json()

    def export_audit(self, *, fmt: str = "csv") -> str:
        if fmt not in {"csv", "jsonl"}:
            raise ValueError(f"Unsupported audit export format {fmt!r}; expected 'csv' or 'jsonl'.")
        r = self._grid_client.get("/v1/audit/export", params={"format": fmt})
        r.raise_for_status()
        return r.text

    def get_org_audit_logs_config(self) -> dict[str, Any]:
        """Inspect organization-wide Serverless & Control Plane audit log streaming config and IAM setup guide."""
        r = self._grid_client.get("/v1/audit/config")
        r.raise_for_status()
        return r.json()

    def update_org_audit_logs_config(
        self,
        *,
        streaming_enabled: bool | None = None,
        include_categories: list[str] | None = None,
        flush_interval_seconds: int | None = None,
        retention_days: int | None = None,
    ) -> dict[str, Any]:
        """Enable/disable organization-wide audit log streaming or update included categories and retention."""
        payload: dict[str, Any] = {}
        if streaming_enabled is not None:
            payload["streamingEnabled"] = bool(streaming_enabled)
        if include_categories is not None:
            payload["includeCategories"] = list(include_categories)
        if flush_interval_seconds is not None:
            payload["flushIntervalSeconds"] = int(flush_interval_seconds)
        if retention_days is not None:
            payload["retentionDays"] = int(retention_days)
        r = self._grid_client.put("/v1/audit/config", json=payload)
        r.raise_for_status()
        return r.json()

    def list_org_audit_logs_sinks(self) -> dict[str, Any]:
        """List configured organization-wide audit log streaming sinks (GCS, S3, HTTPS Webhook)."""
        r = self._grid_client.get("/v1/audit/sinks")
        r.raise_for_status()
        return r.json()

    def create_org_audit_logs_sink(
        self,
        *,
        name: str,
        sink_type: Literal["gcs", "s3", "webhook"],
        bucket: str | None = None,
        prefix: str | None = "org-audit-logs",
        auth_mode: Literal["per_org_gsa", "customer_wif"] | None = None,
        wif_audience: str | None = None,
        wif_service_account_email: str | None = None,
        region: str | None = None,
        role_arn: str | None = None,
        url: str | None = None,
        secret_ref: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Register an organization-wide GCS, S3 (STS + ExternalId), or HTTPS webhook audit log sink."""
        payload: dict[str, Any] = {"name": name, "sinkType": sink_type}
        if bucket is not None:
            payload["bucket"] = bucket
        if prefix is not None:
            payload["prefix"] = prefix
        if auth_mode is not None:
            payload["authMode"] = auth_mode
        if wif_audience is not None:
            payload["wifAudience"] = wif_audience
        if wif_service_account_email is not None:
            payload["wifServiceAccountEmail"] = wif_service_account_email
        if region is not None:
            payload["region"] = region
        if role_arn is not None:
            payload["roleArn"] = role_arn
        if url is not None:
            payload["url"] = url
        if secret_ref is not None:
            payload["secretRef"] = secret_ref
        idem = (idempotency_key or f"osnk-{uuid.uuid4().hex[:16]}").strip()
        r = self._grid_client.post("/v1/audit/sinks", json=payload, headers={"Idempotency-Key": idem})
        r.raise_for_status()
        return r.json()

    def verify_org_audit_logs_sink(self, sink_id: str) -> dict[str, Any]:
        """Live-probe an organization audit log sink and persist verified status honestly."""
        encoded_sink = urllib.parse.quote(sink_id.strip(), safe="")
        r = self._grid_client.post(f"/v1/audit/sinks/{encoded_sink}/verify")
        r.raise_for_status()
        return r.json()

    def delete_org_audit_logs_sink(self, sink_id: str) -> dict[str, Any]:
        """Delete an organization audit log streaming sink."""
        encoded_sink = urllib.parse.quote(sink_id.strip(), safe="")
        r = self._grid_client.delete(f"/v1/audit/sinks/{encoded_sink}")
        r.raise_for_status()
        return r.json()

    def flush_org_audit_logs_sinks(self) -> dict[str, Any]:
        """Trigger immediate delivery of pending organization & serverless audit events to active sinks."""
        r = self._grid_client.post("/v1/audit/sinks/flush")
        r.raise_for_status()
        return r.json()

    def query_org_audit_logs_events(
        self,
        *,
        category: str | None = None,
        service: str | None = None,
        action: str | None = None,
        actor: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        since: str | None = None,
        until: str | None = None,
        cursor: int | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        """Query tenant-isolated organization & serverless audit events."""
        params: dict[str, Any] = {"limit": int(limit), "format": "json"}
        if category:
            params["category"] = category
        if service:
            params["service"] = service
        if action:
            params["action"] = action
        if actor:
            params["actor"] = actor
        if resource_type:
            params["resourceType"] = resource_type
        if resource_id:
            params["resourceId"] = resource_id
        if since:
            params["since"] = since
        if until:
            params["until"] = until
        if cursor is not None:
            params["cursor"] = int(cursor)
        r = self._grid_client.get("/v1/audit/events", params=params)
        r.raise_for_status()
        return r.json()

    def export_org_audit_logs_events(
        self,
        *,
        fmt: Literal["ndjson", "csv"] = "ndjson",
        category: str | None = None,
        service: str | None = None,
        action: str | None = None,
        actor: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        since: str | None = None,
        until: str | None = None,
        limit: int = 200,
    ) -> str:
        """Export filtered organization & serverless audit events as NDJSON or CSV."""
        params: dict[str, Any] = {"limit": int(limit), "format": fmt}
        if category:
            params["category"] = category
        if service:
            params["service"] = service
        if action:
            params["action"] = action
        if actor:
            params["actor"] = actor
        if resource_type:
            params["resourceType"] = resource_type
        if resource_id:
            params["resourceId"] = resource_id
        if since:
            params["since"] = since
        if until:
            params["until"] = until
        r = self._grid_client.get("/v1/audit/events", params=params)
        r.raise_for_status()
        return r.text

    def register_quota_webhook(self, url: str) -> dict[str, Any]:
        r = self._grid_client.post("/v1/webhooks/quota", json={"url": url})
        r.raise_for_status()
        return r.json()

    def test_quota_webhook(self) -> dict[str, Any]:
        r = self._grid_client.post("/v1/webhooks/quota/test")
        r.raise_for_status()
        return r.json()

    def get_public_status(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/status/public")
        r.raise_for_status()
        return r.json()

    # --- Org-Scoped Durable Support Requests (ENG-9252 / FCLI-19c) ---

    def create_support_request(
        self,
        *,
        subject: str,
        message: str,
        severity: str = "normal",
        cluster_id: str | None = None,
        correlated_request_id: str | None = None,
        bundle_sha256: str | None = None,
        diagnostic_bundle: dict[str, Any] | None = None,
        source: str = "forward_cli",
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Submit an org-scoped support request and require an authoritative ``scr_...`` receipt."""
        if severity not in {"low", "normal", "high", "urgent"}:
            raise ValueError(f"Unsupported support severity {severity!r}; expected low, normal, high, or urgent.")
        from fwdi.workspace_ops import prepare_support_request_payload

        payload, idem = prepare_support_request_payload(
            subject=subject,
            message=message,
            severity=severity,
            cluster_id=cluster_id,
            correlated_request_id=correlated_request_id,
            bundle_sha256=bundle_sha256,
            diagnostic_bundle=diagnostic_bundle,
            source=source,
            idempotency_key=idempotency_key,
        )
        r = self._grid_client.post(
            "/v1/support/requests",
            json=payload,
            headers={"Idempotency-Key": idem},
        )
        r.raise_for_status()
        data = r.json()
        receipt_id = str(data.get("id") or "") if isinstance(data, dict) else ""
        if not receipt_id.startswith("scr_"):
            raise RuntimeError("Support API returned an unverified receipt without an authoritative scr_ ID.")
        return data

    def list_support_requests(self, *, limit: int = 50, offset: int = 0) -> dict[str, Any]:
        """List support requests scoped to the authenticated organization."""
        r = self._grid_client.get("/v1/support/requests", params={"limit": limit, "offset": offset})
        r.raise_for_status()
        return r.json()

    def get_support_request(self, support_request_id: str) -> dict[str, Any]:
        """Fetch a single organization-scoped support request by receipt ID (``scr_...``)."""
        sid = support_request_id.strip()
        if not sid:
            raise ValueError("support_request_id must be non-empty.")
        r = self._grid_client.get(f"/v1/support/requests/{sid}")
        r.raise_for_status()
        return r.json()

    # --- Dedicated AI Cluster M3 Observability, SLA, Upgrades & Maintenance (FCLI-15 / DAC-07 / DAC-08) ---

    def get_cluster_observability(self, cluster_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/observability")
        r.raise_for_status()
        return r.json()

    def get_cluster_grafana_observability(self, cluster_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/observability/grafana")
        r.raise_for_status()
        return r.json()

    def list_cluster_grafana_viewers(self, cluster_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/observability/grafana/viewers")
        r.raise_for_status()
        return r.json()

    def list_cluster_grafana_members(self, cluster_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/observability/grafana/members")
        r.raise_for_status()
        return r.json()

    def grant_cluster_grafana_viewer(self, cluster_id: str, viewer_id: str) -> dict[str, Any]:
        r = self._grid_client.put(f"/v1/clusters/{cluster_id}/observability/grafana/viewers/{viewer_id}")
        r.raise_for_status()
        return r.json() if r.content else {"clusterId": cluster_id, "viewerId": viewer_id, "status": "granted"}

    def revoke_cluster_grafana_viewer(self, cluster_id: str, viewer_id: str) -> dict[str, Any]:
        r = self._grid_client.delete(f"/v1/clusters/{cluster_id}/observability/grafana/viewers/{viewer_id}")
        r.raise_for_status()
        return r.json() if r.content else {"clusterId": cluster_id, "viewerId": viewer_id, "status": "revoked"}

    # --- Cluster Two-Tier Namespace RBAC Delegation (FCLI-19b / ENG-9251 / DAC-07) ---

    def list_cluster_access_delegations(
        self,
        cluster_id: str,
        *,
        child_org_id: str | None = None,
        namespace: str | None = None,
        include_revoked: bool = False,
    ) -> dict[str, Any]:
        """List authoritative namespace-scoped OIDC RBAC delegations for a cluster."""
        params: dict[str, Any] = {}
        if child_org_id:
            params["childOrgId"] = child_org_id
        if namespace:
            params["namespace"] = namespace
        if include_revoked:
            params["includeRevoked"] = "true"
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/access/delegations", params=params or None)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_ACCESS_DELEGATION")
        return r.json()

    def create_cluster_access_delegation(
        self,
        cluster_id: str,
        *,
        subject: str,
        namespace: str,
        role: str = "developer",
        subject_kind: str = "User",
        tier: str = "direct_customer",
        child_org_id: str | None = None,
        child_delegation_envelope: dict[str, Any] | str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Create and reconcile an authoritative namespace-scoped OIDC RBAC delegation."""
        from fwdi.workspace_ops import build_cluster_namespace_delegation

        # Fail closed locally on invalid/protected namespaces or disallowed roles.
        build_cluster_namespace_delegation(
            cluster_id=cluster_id,
            subject=subject,
            namespace=namespace,
            role=role,
            subject_kind=subject_kind,
            tier=tier,
            child_org_id=child_org_id,
            apply_live=False,
            write_ledger=False,
        )
        effective_idem = (idempotency_key or "").strip() or f"del-{uuid.uuid4().hex[:16]}"
        body: dict[str, Any] = {
            "subject": subject.strip(),
            "subjectKind": subject_kind,
            "namespace": namespace.strip(),
            "role": role.strip().lower(),
            "tier": tier,
        }
        if child_org_id:
            body["childOrgId"] = child_org_id.strip()
        if child_delegation_envelope is not None:
            body["childDelegationEnvelope"] = child_delegation_envelope
        r = self._grid_client.post(
            f"/v1/clusters/{cluster_id}/access/delegations",
            json=body,
            headers={"Idempotency-Key": effective_idem},
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_ACCESS_DELEGATION")
        return r.json()

    def revoke_cluster_access_delegation(
        self,
        cluster_id: str,
        delegation_id: str,
        *,
        child_org_id: str | None = None,
    ) -> dict[str, Any]:
        """Revoke an authoritative namespace-scoped OIDC RBAC delegation idempotently."""
        params = {"childOrgId": child_org_id.strip()} if child_org_id and child_org_id.strip() else None
        r = self._grid_client.delete(
            f"/v1/clusters/{cluster_id}/access/delegations/{delegation_id}",
            params=params,
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_ACCESS_DELEGATION")
        return r.json()

    # --- Cluster Platform-Managed Add-ons Lifecycle (FCLI-19a / ENG-9253 / DAC-22) ---

    def list_cluster_addons(self, cluster_id: str) -> dict[str, Any]:
        """Read authoritative digest-pinned managed add-ons catalog and installed state for a cluster."""
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/addons")
        _raise_for_cluster_control_plane_status(r, feature_name="MANAGED_ADDONS")
        return r.json()

    def run_cluster_addon_action(
        self,
        cluster_id: str,
        addon_id: str,
        action: str,
        *,
        target_version: str | None = None,
        values: Mapping[str, Any] | None = None,
        active_dependent_cr_count: int = 0,
        allow_compatible_rollback: bool = False,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Execute a digest-pinned managed add-on lifecycle action (`preview|enable|upgrade|rollback|disable`)."""
        from fwdi.workspace_ops import resolve_managed_addon_id, validate_addon_override_values

        valid_actions = {"preview", "enable", "upgrade", "rollback", "disable"}
        if action not in valid_actions:
            raise ValueError(f"Unsupported add-on action {action!r}; valid: {sorted(valid_actions)}")
        canonical_addon = resolve_managed_addon_id(addon_id)
        sanitized_values = validate_addon_override_values(values)

        body: dict[str, Any] = {
            "values": sanitized_values,
            "activeDependentCrCount": int(active_dependent_cr_count),
            "allowCompatibleRollback": bool(allow_compatible_rollback),
        }
        if target_version:
            body["targetVersion"] = target_version.strip()

        headers: dict[str, str] | None = None
        if action != "preview":
            effective_idem = (
                idempotency_key or ""
            ).strip() or f"addon-{canonical_addon}-{action}-{uuid.uuid4().hex[:12]}"
            headers = {"Idempotency-Key": effective_idem}

        r = self._grid_client.post(
            f"/v1/clusters/{cluster_id}/addons/{canonical_addon}:{action}",
            json=body,
            headers=headers,
        )
        _raise_for_cluster_control_plane_status(r, feature_name="MANAGED_ADDONS")
        return r.json()

    def get_cluster_addon_operation(self, cluster_id: str, operation_id: str) -> dict[str, Any]:
        """Poll a managed add-on lifecycle operation receipt."""
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/addons/operations/{operation_id}")
        _raise_for_cluster_control_plane_status(r, feature_name="MANAGED_ADDONS")
        return r.json()

    def wait_cluster_addon_operation(
        self,
        cluster_id: str,
        operation_id: str,
        *,
        poll_interval: float = 2.0,
        timeout: float = 300.0,
        sleep_fn: Callable[[float], None] | None = None,
    ) -> dict[str, Any]:
        """Poll a managed add-on operation until terminal (`succeeded`, `failed`, `preview_ready`)."""
        sleeper = sleep_fn or time.sleep
        deadline = time.monotonic() + max(timeout, 0.0)
        terminal = {"succeeded", "failed", "preview_ready", "completed", "cancelled"}
        while True:
            receipt = self.get_cluster_addon_operation(cluster_id, operation_id)
            if str(receipt.get("status") or "").strip().lower() in terminal:
                return receipt
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f"Timed out after {timeout:.1f}s waiting for add-on operation '{operation_id}' on '{cluster_id}'."
                )
            sleeper(max(poll_interval, 0.05))

    def get_cluster_contract_delivery_snapshot(
        self,
        cluster_id: str,
        *,
        environment: str | None = None,
    ) -> dict[str, Any]:
        params = {"environment": environment} if environment else None
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/contract-delivery/snapshot", params=params)
        r.raise_for_status()
        return r.json()

    def get_cluster_contract_delivery_reconciliation(
        self,
        cluster_id: str,
        *,
        environment: str | None = None,
    ) -> dict[str, Any]:
        params = {"environment": environment} if environment else None
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/contract-delivery/reconciliation", params=params)
        r.raise_for_status()
        return r.json()

    def get_cluster_upgrade_paths(
        self,
        cluster_id: str,
        *,
        target_kubernetes_track: str | None = None,
        target_kubernetes_version: str | None = None,
        target_vcluster_version: str | None = None,
        disruption_mode: str | None = None,
        allow_multi_hop: bool = True,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"allowMultiHop": str(allow_multi_hop).lower()}
        if target_kubernetes_track:
            params["targetKubernetesTrack"] = target_kubernetes_track
        if target_kubernetes_version:
            params["targetKubernetesVersion"] = target_kubernetes_version
        if target_vcluster_version:
            params["targetVClusterVersion"] = target_vcluster_version
        if disruption_mode:
            params["disruptionMode"] = disruption_mode
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/upgrade-paths", params=params)
        r.raise_for_status()
        return r.json()

    def submit_cluster_upgrade(
        self,
        cluster_id: str,
        spec: dict[str, Any] | None = None,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._grid_client.post(f"/v1/clusters/{cluster_id}/upgrade", json=spec or {}, headers=headers)
        r.raise_for_status()
        return r.json()

    def get_cluster_upgrade_operation(self, cluster_id: str, operation_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/upgrade/operations/{operation_id}")
        r.raise_for_status()
        return r.json()

    def rollback_cluster_upgrade(self, cluster_id: str, upgrade_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/clusters/{cluster_id}/upgrade/{upgrade_id}/rollback")
        r.raise_for_status()
        return r.json()

    def update_cluster_maintenance_policy(self, cluster_id: str, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._grid_client.put(f"/v1/clusters/{cluster_id}/maintenance-policy", json=spec)
        r.raise_for_status()
        return r.json()

    # --- Cluster GPU Hardware Fault Incident Ledger & Remediation Policy (DAC-23/25 / ENG-9379) ---

    def list_hardware_faults(
        self,
        cluster_id: str,
        *,
        status: str | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        """List GPU hardware fault incidents for a Dedicated AI Cluster."""
        encoded_cluster_id = validate_hardware_fault_cluster_id(cluster_id)
        params = build_list_hardware_faults_params(status=status, limit=limit)
        r = self._grid_client.get(f"/v1/clusters/{encoded_cluster_id}/hardware-faults", params=params)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_HARDWARE_FAULTS")
        return r.json()

    def approve_hardware_fault_drain(
        self,
        cluster_id: str,
        incident_id: str,
        *,
        boot_id: str,
        reason: str = "",
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Record Level-2 customer drain approval for a GPU hardware fault incident."""
        encoded_cluster_id = validate_hardware_fault_cluster_id(cluster_id)
        encoded_incident_id = validate_hardware_fault_incident_id(incident_id)
        payload = build_approve_drain_payload(boot_id=boot_id, reason=reason)
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.post(
            f"/v1/clusters/{encoded_cluster_id}/hardware-faults/{encoded_incident_id}/approve-drain",
            json=payload,
            headers=headers,
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_HARDWARE_FAULTS")
        return r.json()

    def get_remediation_policy(self, cluster_id: str) -> dict[str, Any]:
        """Fetch the active automated hardware-fault remediation policy for a cluster."""
        encoded_cluster_id = validate_hardware_fault_cluster_id(cluster_id)
        r = self._grid_client.get(f"/v1/clusters/{encoded_cluster_id}/remediation-policy")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_REMEDIATION_POLICY")
        return r.json()

    def update_remediation_policy(
        self,
        cluster_id: str,
        *,
        mode: Literal["notify_only", "quarantine_and_idle_reboot"],
        fleet_circuit_breaker_pct: float = 20.0,
        repeat_fault_window_hours: int = 72,
        repeat_fault_max_count: int = 2,
        idle_grace_seconds: int = 60,
        customer_opt_in_receipt_id: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Update the automated hardware-fault remediation policy for a cluster."""
        encoded_cluster_id, payload = build_remediation_policy_payload(
            cluster_id,
            mode=mode,
            fleet_circuit_breaker_pct=fleet_circuit_breaker_pct,
            repeat_fault_window_hours=repeat_fault_window_hours,
            repeat_fault_max_count=repeat_fault_max_count,
            idle_grace_seconds=idle_grace_seconds,
            customer_opt_in_receipt_id=customer_opt_in_receipt_id,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.put(
            f"/v1/clusters/{encoded_cluster_id}/remediation-policy",
            json=payload,
            headers=headers,
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_REMEDIATION_POLICY")
        return r.json()

    # --- Marketplace, External AWS Grants & Reseller Delegation (FCLI-16) ---

    def list_exchange_listings(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/exchange/listings")
        r.raise_for_status()
        return r.json()

    def create_exchange_access_request(self, listing_id: str) -> dict[str, Any]:
        r = self._grid_client.post("/v1/exchange/access-requests", json={"listingId": listing_id})
        r.raise_for_status()
        return r.json()

    def list_exchange_access_requests(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/exchange/access-requests")
        r.raise_for_status()
        return r.json()

    def list_marketplace_servers(self, *, grant_envelope: str | None = None) -> dict[str, Any]:
        headers = {"X-Fwdi-Grant-Envelope": grant_envelope} if grant_envelope else None
        r = self._grid_client.get("/v1/marketplace/servers", headers=headers)
        r.raise_for_status()
        return r.json()

    def lease_marketplace_server(
        self,
        server_unit_id: str,
        spec: dict[str, Any],
        *,
        grant_envelope: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers: dict[str, str] = {}
        if grant_envelope:
            headers["X-Fwdi-Grant-Envelope"] = grant_envelope
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        r = self._grid_client.post(
            f"/v1/marketplace/servers/{server_unit_id}/lease",
            json=spec,
            headers=headers or None,
        )
        r.raise_for_status()
        return r.json()

    def request_aws_grant(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/aws-connections/grants", json=spec)
        r.raise_for_status()
        return r.json()

    def get_aws_grant(self, connection_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/aws-connections/{connection_id}/grant")
        r.raise_for_status()
        return r.json()

    def download_aws_grant_template(self, connection_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/aws-connections/{connection_id}/grant/template")
        r.raise_for_status()
        return r.json()

    def register_aws_grant(self, connection_id: str, *, role_arn: str) -> dict[str, Any]:
        r = self._grid_client.post(
            f"/v1/aws-connections/{connection_id}/grant/register",
            json={"roleArn": role_arn},
        )
        r.raise_for_status()
        return r.json()

    def create_reseller_sub_org(
        self,
        spec: dict[str, Any],
        *,
        grant_envelope: str | None = None,
        child_delegation_envelope: str | None = None,
    ) -> dict[str, Any]:
        headers: dict[str, str] = {}
        if grant_envelope:
            headers["X-Fwdi-Grant-Envelope"] = grant_envelope
        if child_delegation_envelope:
            headers["X-Fwdi-Child-Delegation-Envelope"] = child_delegation_envelope
        r = self._grid_client.post("/v1/reseller/sub-organizations", json=spec, headers=headers or None)
        r.raise_for_status()
        return r.json()

    def list_reseller_allocations(self, *, grant_envelope: str | None = None) -> dict[str, Any]:
        headers = {"X-Fwdi-Grant-Envelope": grant_envelope} if grant_envelope else None
        r = self._grid_client.get("/v1/reseller/allocations", headers=headers)
        r.raise_for_status()
        return r.json()

    def create_reseller_allocation(
        self,
        child_org_id: str,
        spec: dict[str, Any],
        *,
        grant_envelope: str | None = None,
        child_delegation_envelope: str | None = None,
    ) -> dict[str, Any]:
        headers: dict[str, str] = {}
        if grant_envelope:
            headers["X-Fwdi-Grant-Envelope"] = grant_envelope
        if child_delegation_envelope:
            headers["X-Fwdi-Child-Delegation-Envelope"] = child_delegation_envelope
        r = self._grid_client.post(
            f"/v1/reseller/sub-organizations/{child_org_id}/allocations",
            json=spec,
            headers=headers or None,
        )
        r.raise_for_status()
        return r.json()

    def suspend_reseller_sub_org(
        self,
        child_org_id: str,
        *,
        reason: str = "reseller_initiated_suspension",
        grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        headers = {"X-Fwdi-Grant-Envelope": grant_envelope} if grant_envelope else None
        r = self._grid_client.post(
            f"/v1/reseller/sub-organizations/{child_org_id}/suspend",
            json={"reason": reason},
            headers=headers,
        )
        r.raise_for_status()
        return r.json()

    # --- Owner-Approved Cluster Company Access, Shared Clusters & Commissions (`ENG-10181` / `RSL-03` / `RSL-07`) ---

    def list_shared_clusters(self, *, assigned_to_me: bool = False) -> dict[str, Any]:
        params = {"assignedToMe": "true"} if assigned_to_me else None
        r = self._grid_client.get("/v1/clusters/shared", params=params)
        r.raise_for_status()
        return r.json()

    def get_cluster_connection_info(
        self,
        cluster_id: str,
        *,
        owner_org_id: str | None = None,
    ) -> dict[str, Any]:
        params = {"ownerOrgId": owner_org_id.strip()} if owner_org_id and owner_org_id.strip() else None
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/connection-info", params=params)
        r.raise_for_status()
        return r.json()

    def get_cluster_action_authority(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/clusters/action-authority")
        r.raise_for_status()
        return r.json()

    def list_cluster_action_requests(
        self,
        cluster_id: str,
        *,
        status: str | None = None,
    ) -> dict[str, Any]:
        params = {"status": status.strip().upper()} if status and status.strip() else None
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/action-requests", params=params)
        r.raise_for_status()
        return r.json()

    def get_cluster_action_request(self, cluster_id: str, request_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/action-requests/{request_id}")
        r.raise_for_status()
        return r.json()

    def create_cluster_action_request(
        self,
        cluster_id: str,
        *,
        action: str,
        summary: str,
        reason: str,
        owner_org_id: str | None = None,
        machine_ids: list[str] | None = None,
        operation_id: str = "",
        requested_window_start: str | None = None,
        requested_window_end: str | None = None,
        expires_at: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "action": action,
            "summary": summary,
            "reason": reason,
            "machineIds": list(machine_ids or []),
            "operationId": operation_id,
        }
        headers: dict[str, str] = {}
        if owner_org_id and owner_org_id.strip():
            body["ownerOrgId"] = owner_org_id.strip()
            headers["X-Fwdi-Act-For-Org"] = owner_org_id.strip()
        if requested_window_start:
            body["requestedWindowStart"] = requested_window_start
        if requested_window_end:
            body["requestedWindowEnd"] = requested_window_end
        if expires_at:
            body["expiresAt"] = expires_at
        r = self._grid_client.post(f"/v1/clusters/{cluster_id}/action-requests", json=body, headers=headers or None)
        r.raise_for_status()
        return r.json()

    def decide_cluster_action_request(
        self,
        cluster_id: str,
        request_id: str,
        *,
        decision: str,
        decision_note: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"decision": decision}
        if decision_note:
            body["decisionNote"] = decision_note
        r = self._grid_client.post(f"/v1/clusters/{cluster_id}/action-requests/{request_id}/decide", json=body)
        r.raise_for_status()
        return r.json()

    def list_cluster_maintenance_windows(
        self,
        cluster_id: str,
        *,
        include_inactive: bool = False,
    ) -> dict[str, Any]:
        params = {"includeInactive": "true"} if include_inactive else None
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/maintenance-windows", params=params)
        r.raise_for_status()
        return r.json()

    def create_cluster_maintenance_window(
        self,
        cluster_id: str,
        *,
        approved_org_id: str,
        allowed_actions: list[str],
        starts_at: str,
        ends_at: str,
        allowed_machine_ids: list[str] | None = None,
        reason: str = "",
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "approvedOrgId": approved_org_id,
            "allowedActions": list(allowed_actions),
            "allowedMachineIds": list(allowed_machine_ids or []),
            "startsAt": starts_at,
            "endsAt": ends_at,
            "reason": reason,
        }
        r = self._grid_client.post(f"/v1/clusters/{cluster_id}/maintenance-windows", json=body)
        r.raise_for_status()
        return r.json()

    def revoke_cluster_maintenance_window(self, cluster_id: str, window_id: str) -> dict[str, Any]:
        r = self._grid_client.delete(f"/v1/clusters/{cluster_id}/maintenance-windows/{window_id}")
        r.raise_for_status()
        return r.json()

    def list_cluster_company_approvals(
        self,
        cluster_id: str,
        *,
        include_inactive: bool = False,
    ) -> dict[str, Any]:
        params = {"includeInactive": "true"} if include_inactive else None
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/access/approvals", params=params)
        r.raise_for_status()
        return r.json()

    def grant_cluster_company_approval(
        self,
        cluster_id: str,
        *,
        approved_org_id: str,
        access_level: str,
        scope_kind: str,
        expires_at: str,
        allowed_namespaces: list[str] | None = None,
        shell_data_access_acknowledged: bool = False,
        allow_service_accounts: bool = False,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "approvedOrgId": approved_org_id,
            "accessLevel": access_level,
            "scopeKind": scope_kind,
            "allowedNamespaces": list(allowed_namespaces or []),
            "expiresAt": expires_at,
            "shellDataAccessAcknowledged": shell_data_access_acknowledged,
            "allowServiceAccounts": allow_service_accounts,
        }
        r = self._grid_client.post(f"/v1/clusters/{cluster_id}/access/approvals", json=body)
        r.raise_for_status()
        return r.json()

    def revoke_cluster_company_approval(
        self,
        cluster_id: str,
        approval_id: str,
        *,
        reason: str = "",
    ) -> dict[str, Any]:
        r = self._grid_client.request(
            "DELETE",
            f"/v1/clusters/{cluster_id}/access/approvals/{approval_id}",
            json={"reason": reason} if reason else None,
        )
        r.raise_for_status()
        return r.json()

    def assign_cluster_approval_member(
        self,
        cluster_id: str,
        approval_id: str,
        *,
        user_id: str | None = None,
        user_email: str | None = None,
        display_name: str | None = None,
        principal_type: str = "user",
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"principalType": principal_type}
        if user_id:
            body["userId"] = user_id
        if user_email:
            body["userEmail"] = user_email
        if display_name:
            body["displayName"] = display_name
        r = self._grid_client.post(f"/v1/clusters/{cluster_id}/access/approvals/{approval_id}/members", json=body)
        r.raise_for_status()
        return r.json()

    def remove_cluster_approval_member(
        self,
        cluster_id: str,
        approval_id: str,
        member_user_id: str,
    ) -> dict[str, Any]:
        r = self._grid_client.delete(
            f"/v1/clusters/{cluster_id}/access/approvals/{approval_id}/members/{member_user_id}"
        )
        r.raise_for_status()
        return r.json()

    def list_reseller_links(self, *, include_inactive: bool = False) -> dict[str, Any]:
        params = {"include_inactive": "true"} if include_inactive else None
        r = self._grid_client.get("/v1/reseller/links", params=params)
        r.raise_for_status()
        return r.json()

    def upsert_reseller_link(
        self,
        *,
        client_org_id: str,
        earning_model: str,
        operating_role: str,
        parent_contract_id: str | None = None,
        starts_at: str | None = None,
        ends_at: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "clientOrgId": client_org_id,
            "earningModel": earning_model,
            "operatingRole": operating_role,
        }
        if parent_contract_id:
            body["parentContractId"] = parent_contract_id
        if starts_at:
            body["startsAt"] = starts_at
        if ends_at:
            body["endsAt"] = ends_at
        r = self._grid_client.post("/v1/reseller/links", json=body)
        r.raise_for_status()
        return r.json()

    def reconcile_reseller_allocations(self, *, grant_envelope: str | None = None) -> dict[str, Any]:
        headers = {"X-Fwdi-Grant-Envelope": grant_envelope} if grant_envelope else None
        r = self._grid_client.get("/v1/reseller/allocations/reconcile", headers=headers)
        r.raise_for_status()
        return r.json()

    def get_reseller_commission_statement(self, *, currency: str | None = None) -> dict[str, Any]:
        params = {"currency": currency} if currency else None
        r = self._grid_client.get("/v1/reseller/commissions/statement", params=params)
        r.raise_for_status()
        return r.json()

    # --- Forward Architect, Agent Studio & Reimaginer (`FCLI-20a` / `managed_agents_suite.py`) ---

    def get_architect_workspace(self, *, persona_id: str | None = None, demo: bool = False) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if persona_id:
            params["personaId"] = persona_id
        if demo:
            params["demo"] = "true"
        r = self._grid_client.get("/v1/agents/architect/workspace", params=params or None)
        r.raise_for_status()
        return r.json()

    def create_architect_plan(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/agents/architect/plan", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def build_architect_app(self, spec: Mapping[str, Any], *, idempotency_key: str | None = None) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._grid_client.post("/v1/agents/architect/build", json=dict(spec), headers=headers)
        r.raise_for_status()
        return r.json()

    def get_architect_admin_insights(self, *, demo: bool = False) -> dict[str, Any]:
        params = {"demo": "true"} if demo else None
        r = self._grid_client.get("/v1/agents/architect/admin/insights", params=params)
        r.raise_for_status()
        return r.json()

    def get_studio_workspace(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/agents/studio/workspace")
        r.raise_for_status()
        return r.json()

    def list_studio_connectors(self) -> list[dict[str, Any]]:
        r = self._grid_client.get("/v1/agents/studio/connectors")
        r.raise_for_status()
        data = r.json()
        return data if isinstance(data, list) else list(data.get("connectors") or [])

    def connect_studio_connector(
        self,
        provider_id: str,
        *,
        scopes: list[str] | None = None,
        redirect_uri: str | None = None,
        broker_tier: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {}
        if scopes is not None:
            body["scopes"] = scopes
        if redirect_uri:
            body["redirectUri"] = redirect_uri
        if broker_tier:
            body["brokerTier"] = broker_tier
        r = self._grid_client.post(f"/v1/agents/studio/connectors/{provider_id}:connect", json=body)
        r.raise_for_status()
        return r.json()

    def complete_studio_connector(self, connection_id: str, *, state: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/agents/studio/connectors/{connection_id}:complete", json={"state": state})
        r.raise_for_status()
        return r.json()

    def disconnect_studio_connector(self, connection_id: str) -> dict[str, Any]:
        r = self._grid_client.delete(f"/v1/agents/studio/connectors/{connection_id}")
        r.raise_for_status()
        return r.json()

    def generate_studio_flow(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/agents/studio/flows:generate", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def save_studio_flow(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/agents/studio/flows", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def validate_studio_flow(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/agents/studio/flows:validate", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def publish_studio_flow(
        self,
        flow_id: str,
        *,
        simulation_run_id: str,
        release_notes: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"simulationRunId": simulation_run_id}
        if release_notes:
            body["releaseNotes"] = release_notes
        r = self._grid_client.post(f"/v1/agents/studio/flows/{flow_id}:publish", json=body)
        r.raise_for_status()
        return r.json()

    def get_studio_flow_version(self, flow_id: str, version: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/agents/studio/flows/{flow_id}/versions/{version}")
        r.raise_for_status()
        return r.json()

    def update_studio_guardrail_policy(
        self,
        *,
        name: str = "enterprise_default_policy",
        apply_on: str = "input_and_output",
        enabled_guardrails: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        body = {
            "name": name,
            "applyOn": apply_on,
            "enabledGuardrails": dict(enabled_guardrails or {}),
        }
        r = self._grid_client.put("/v1/agents/studio/guardrails/policy", json=body)
        r.raise_for_status()
        return r.json()

    def test_studio_guardrails(
        self,
        sample_text: str,
        *,
        policy: Mapping[str, Any] | None = None,
        tool_action: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"sampleText": sample_text}
        if policy is not None:
            body["policy"] = dict(policy)
        if tool_action is not None:
            body["toolAction"] = dict(tool_action)
        r = self._grid_client.post("/v1/agents/studio/guardrails:test", json=body)
        r.raise_for_status()
        return r.json()

    def run_studio_simulation(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/agents/studio/simulations:run", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def harden_studio_simulation(self, simulation_run_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/agents/studio/simulations/{simulation_run_id}:harden")
        r.raise_for_status()
        return r.json()

    def get_reimaginer_workspace(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/agents/reimaginer/workspace")
        r.raise_for_status()
        return r.json()

    def create_reimaginer_engagement(
        self,
        spec: Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._grid_client.post("/v1/agents/reimaginer/engagements", json=dict(spec), headers=headers)
        r.raise_for_status()
        return r.json()

    def sign_off_reimaginer_stage(
        self,
        engagement_id: str,
        *,
        stage_id: str,
        signer_name: str,
        notes: str = "",
    ) -> dict[str, Any]:
        body = {"stageId": stage_id, "signerName": signer_name, "notes": notes}
        r = self._grid_client.post(f"/v1/agents/reimaginer/engagements/{engagement_id}:sign-off", json=body)
        r.raise_for_status()
        return r.json()

    # --- FDE Hybrid Reimaginer Workbench (`FCLI-26` / `ENG-9765` / `fde.py`) ---

    def get_reimaginer_workbench(self, engagement_id: str) -> dict[str, Any]:
        """Fetch Hybrid Human + Digital FDE Workbench state for a Reimaginer engagement."""
        encoded_id = validate_reimaginer_path_id(engagement_id, field_name="engagement_id")
        r = self._grid_client.get(f"/v1/fde/reimaginer/engagements/{encoded_id}/workbench")
        r.raise_for_status()
        return r.json()

    def record_reimaginer_dual_sod_sign_off(
        self,
        engagement_id: str,
        *,
        stage_id: str,
        business_owner_principal: str,
        security_approver_principal: str,
        callback_channel: str = "console",
        callback_message_ref: str | None = None,
        notes: str = "",
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Record named Business Owner + Security Approver Dual-SoD RADAR sign-off."""
        encoded_id = validate_reimaginer_path_id(engagement_id, field_name="engagement_id")
        payload = build_dual_sod_sign_off_payload(
            stage_id=stage_id,
            business_owner_principal=business_owner_principal,
            security_approver_principal=security_approver_principal,
            callback_channel=callback_channel,
            callback_message_ref=callback_message_ref,
            notes=notes,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.post(
            f"/v1/fde/reimaginer/engagements/{encoded_id}:dual-sod-sign-off",
            json=payload,
            headers=headers,
        )
        r.raise_for_status()
        return r.json()

    def update_reimaginer_shadow_calibration(
        self,
        engagement_id: str,
        *,
        shadow_days_observed: int,
        replayed_cases: int,
        human_agreement_rate: Decimal | int | float | str,
        accepted_outcomes: int,
        total_cost_usd: Decimal | int | float | str,
        min_human_agreement_rate: Decimal | int | float | str = Decimal("0.92"),
        p95_latency_regression_pct: Decimal | int | float | str = Decimal("0.0"),
        ungrounded_schema_refs: int = 0,
        disagreement_clusters: Sequence[Mapping[str, Any]] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Update Shadow-Mode agreement curve, disagreement clusters, and Cost per Accepted Outcome."""
        encoded_id = validate_reimaginer_path_id(engagement_id, field_name="engagement_id")
        payload = build_shadow_calibration_payload(
            shadow_days_observed=shadow_days_observed,
            replayed_cases=replayed_cases,
            human_agreement_rate=human_agreement_rate,
            accepted_outcomes=accepted_outcomes,
            total_cost_usd=total_cost_usd,
            min_human_agreement_rate=min_human_agreement_rate,
            p95_latency_regression_pct=p95_latency_regression_pct,
            ungrounded_schema_refs=ungrounded_schema_refs,
            disagreement_clusters=disagreement_clusters,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.post(
            f"/v1/fde/reimaginer/engagements/{encoded_id}/shadow-calibration",
            json=payload,
            headers=headers,
        )
        r.raise_for_status()
        return r.json()

    def approve_reimaginer_skill_patch(
        self,
        engagement_id: str,
        cluster_id: str,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Approve a Teach-by-Correcting SKILL.md patch from a Shadow-Mode disagreement cluster."""
        encoded_id = validate_reimaginer_path_id(engagement_id, field_name="engagement_id")
        encoded_cluster = validate_reimaginer_path_id(cluster_id, field_name="cluster_id")
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.post(
            f"/v1/fde/reimaginer/engagements/{encoded_id}/skill-patches/{encoded_cluster}:approve",
            headers=headers,
        )
        r.raise_for_status()
        return r.json()

    # --- Templates, Installations, Packs & Rules of Engagement (`FCLI-20b` / `templates.py`) ---

    def get_template(self, template_id: str, *, version: str | None = None) -> dict[str, Any]:
        cleaned = template_id.lstrip("/")
        params = {"version": version} if version else None
        r = self._grid_client.get(f"/v1/templates/{cleaned}", params=params)
        r.raise_for_status()
        return r.json()

    def publish_template(
        self,
        spec: Mapping[str, Any],
        *,
        visibility: str = "tenant_private",
        run_eval_gate: bool = True,
    ) -> dict[str, Any]:
        body = {"spec": dict(spec), "visibility": visibility, "runEvalGate": bool(run_eval_gate)}
        r = self._grid_client.post("/v1/templates", json=body)
        r.raise_for_status()
        return r.json()

    def instantiate_template(
        self,
        template_id: str,
        spec: Mapping[str, Any] | None = None,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        cleaned = template_id.lstrip("/")
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._grid_client.post(f"/v1/templates/{cleaned}:instantiate", json=dict(spec or {}), headers=headers)
        r.raise_for_status()
        return r.json()

    def revoke_template_version(self, template_id: str, *, version: str, reason: str) -> dict[str, Any]:
        cleaned = template_id.lstrip("/")
        r = self._grid_client.post(f"/v1/templates/{cleaned}:revoke", json={"version": version, "reason": reason})
        r.raise_for_status()
        return r.json()

    def list_template_installations(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/templates/installations")
        r.raise_for_status()
        return r.json()

    def get_template_installation(self, installation_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/templates/installations/{installation_id}")
        r.raise_for_status()
        return r.json()

    def upgrade_template_installation(
        self,
        installation_id: str,
        *,
        target_version: str,
        parameter_overrides: Mapping[str, Any] | None = None,
        guardrail_overrides: Mapping[str, Any] | None = None,
        roe_attestation_id: str | None = None,
        run_eval_gate: bool = True,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "targetVersion": target_version,
            "parameterOverrides": dict(parameter_overrides or {}),
            "runEvalGate": bool(run_eval_gate),
        }
        if guardrail_overrides is not None:
            body["guardrailOverrides"] = dict(guardrail_overrides)
        if roe_attestation_id:
            body["roeAttestationId"] = roe_attestation_id
        r = self._grid_client.post(f"/v1/templates/installations/{installation_id}:upgrade", json=body)
        r.raise_for_status()
        return r.json()

    def rollback_template_installation(
        self,
        installation_id: str,
        *,
        reason: str = "operator_requested_rollback",
    ) -> dict[str, Any]:
        r = self._grid_client.post(
            f"/v1/templates/installations/{installation_id}:rollback",
            json={"reason": reason},
        )
        r.raise_for_status()
        return r.json()

    def submit_secops_shadow_feedback(self, installation_id: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post(
            f"/v1/templates/installations/{installation_id}/secops-shadow:feedback",
            json=dict(payload),
        )
        r.raise_for_status()
        return r.json()

    def get_installation_roe(self, installation_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/templates/installations/{installation_id}/roe")
        r.raise_for_status()
        return r.json()

    def request_installation_roe(self, installation_id: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post(
            f"/v1/templates/installations/{installation_id}/roe:request",
            json=dict(payload),
        )
        r.raise_for_status()
        return r.json()

    def attest_installation_roe(self, installation_id: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post(
            f"/v1/templates/installations/{installation_id}/roe:attest",
            json=dict(payload),
        )
        r.raise_for_status()
        return r.json()

    def revoke_installation_roe(self, installation_id: str, *, reason: str) -> dict[str, Any]:
        r = self._grid_client.post(
            f"/v1/templates/installations/{installation_id}/roe:revoke",
            json={"reason": reason},
        )
        r.raise_for_status()
        return r.json()

    def request_template_roe(self, template_id: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        cleaned = template_id.lstrip("/")
        r = self._grid_client.post(f"/v1/templates/{cleaned}:roe-request", json=dict(payload))
        r.raise_for_status()
        return r.json()

    def attest_template_roe(self, template_id: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        cleaned = template_id.lstrip("/")
        r = self._grid_client.post(f"/v1/templates/{cleaned}:roe-attest", json=dict(payload))
        r.raise_for_status()
        return r.json()

    def get_roe_request(self, request_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/templates/roe/requests/{request_id}")
        r.raise_for_status()
        return r.json()

    def get_roe_attestation(self, attestation_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/templates/roe/{attestation_id}")
        r.raise_for_status()
        return r.json()

    def revoke_roe_attestation(self, attestation_id: str, *, reason: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/templates/roe/{attestation_id}:revoke", json={"reason": reason})
        r.raise_for_status()
        return r.json()

    def list_roe_audit_receipts(
        self,
        attestation_id: str,
        *,
        run_id: str | None = None,
        temporal_workflow_id: str | None = None,
        limit: int = 200,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": limit}
        if run_id:
            params["runId"] = run_id
        if temporal_workflow_id:
            params["temporalWorkflowId"] = temporal_workflow_id
        r = self._grid_client.get(f"/v1/templates/roe/{attestation_id}/audit-receipts", params=params)
        r.raise_for_status()
        return r.json()

    # --- Hosted Apps Channels, Guest HITL, Embed, MCP, Traces & Rollback (`FCLI-20b` / `hosted_apps.py`) ---

    def create_hosted_app(self, spec: Mapping[str, Any], *, idempotency_key: str | None = None) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._grid_client.post("/v1/agents/apps", json=dict(spec), headers=headers)
        r.raise_for_status()
        return r.json()

    def run_hosted_app(
        self,
        slug: str,
        *,
        prompt: str,
        thread_id: str | None = None,
        parameters: Mapping[str, Any] | None = None,
        requested_tool: str | None = None,
        require_approval: bool = False,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "prompt": prompt,
            "parameters": dict(parameters or {}),
            "requireApproval": bool(require_approval),
        }
        if thread_id:
            body["threadId"] = thread_id
        if requested_tool:
            body["requestedTool"] = requested_tool
        r = self._grid_client.post(f"/v1/agents/apps/{slug}/run", json=body)
        r.raise_for_status()
        return r.json()

    def mint_guest_hitl_link(
        self,
        slug: str,
        *,
        approval_id: str,
        ttl_seconds: int = 3600,
        reviewer_email: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"approvalId": approval_id, "ttlSeconds": ttl_seconds}
        if reviewer_email:
            body["reviewerEmail"] = reviewer_email
        r = self._grid_client.post(f"/v1/agents/apps/{slug}/guest-hitl-links", json=body)
        r.raise_for_status()
        return r.json()

    def decide_guest_hitl(
        self,
        token: str,
        *,
        decision: str,
        note: str | None = None,
        decided_by: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"decision": decision}
        if note is not None:
            body["notes"] = note
        if decided_by:
            body["decidedBy"] = decided_by
        r = self._grid_client.post(f"/v1/agents/apps/guest-hitl/{token}/decide", json=body)
        r.raise_for_status()
        return r.json()

    def list_app_channels(self, slug: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/agents/apps/{slug}/channels")
        r.raise_for_status()
        return r.json()

    def upsert_app_channel(
        self,
        slug: str,
        *,
        channel_type: str,
        enabled: bool = True,
        config: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        body = {"channelType": channel_type, "enabled": bool(enabled), "config": dict(config or {})}
        r = self._grid_client.post(f"/v1/agents/apps/{slug}/channels", json=body)
        r.raise_for_status()
        return r.json()

    def toggle_app_cron_channel(self, slug: str, *, paused: bool) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/agents/apps/{slug}/channels/cron/toggle", json={"paused": bool(paused)})
        r.raise_for_status()
        return r.json()

    def delete_app_channel(self, slug: str, channel_type: str) -> dict[str, Any]:
        r = self._grid_client.delete(f"/v1/agents/apps/{slug}/channels/{channel_type}")
        r.raise_for_status()
        return r.json()

    def get_app_embed_metadata(
        self,
        slug: str,
        *,
        embed_token: str | None = None,
        origin: str | None = None,
    ) -> dict[str, Any]:
        headers: dict[str, str] = {}
        if embed_token:
            headers["X-Forward-Embed-Token"] = embed_token
        if origin:
            headers["Origin"] = origin
        r = self._grid_client.get(f"/v1/agents/apps/{slug}/embed", headers=headers or None)
        r.raise_for_status()
        return r.json()

    def run_app_embed(
        self,
        slug: str,
        *,
        prompt: str,
        embed_token: str | None = None,
        origin: str | None = None,
    ) -> dict[str, Any]:
        headers: dict[str, str] = {}
        if embed_token:
            headers["X-Forward-Embed-Token"] = embed_token
        if origin:
            headers["Origin"] = origin
        r = self._grid_client.post(
            f"/v1/agents/apps/{slug}/embed/run",
            json={"prompt": prompt},
            headers=headers or None,
        )
        r.raise_for_status()
        return r.json()

    def get_app_embed_run(
        self,
        slug: str,
        run_id: str,
        *,
        embed_token: str | None = None,
        origin: str | None = None,
    ) -> dict[str, Any]:
        headers: dict[str, str] = {}
        if embed_token:
            headers["X-Forward-Embed-Token"] = embed_token
        if origin:
            headers["Origin"] = origin
        r = self._grid_client.get(f"/v1/agents/apps/{slug}/embed/runs/{run_id}", headers=headers or None)
        r.raise_for_status()
        return r.json()

    def call_app_mcp(self, slug: str, rpc_payload: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/agents/apps/{slug}/mcp", json=dict(rpc_payload))
        r.raise_for_status()
        return r.json()

    def list_agent_traces(
        self,
        *,
        artifact_id: str | None = None,
        artifact_kind: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if artifact_id:
            params["artifactId"] = artifact_id
        if artifact_kind:
            params["artifactKind"] = artifact_kind
        r = self._grid_client.get("/v1/agents/traces", params=params or None)
        r.raise_for_status()
        return r.json()

    def propose_trace_correction(self, trace_id: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/agents/traces/{trace_id}/correct", json=dict(payload))
        r.raise_for_status()
        return r.json()

    def promote_trace_correction(
        self,
        correction_id: str,
        payload: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/agents/corrections/{correction_id}/promote", json=dict(payload or {}))
        r.raise_for_status()
        return r.json()

    def list_flow_versions(self, flow_id: str, *, artifact_kind: str | None = None) -> dict[str, Any]:
        params = {"artifactKind": artifact_kind} if artifact_kind else None
        r = self._grid_client.get(f"/v1/agents/flows/{flow_id}/versions", params=params)
        r.raise_for_status()
        return r.json()

    def rollback_flow_version(
        self,
        flow_id: str,
        target_version: int,
        *,
        artifact_kind: str | None = None,
    ) -> dict[str, Any]:
        params = {"artifactKind": artifact_kind} if artifact_kind else None
        r = self._grid_client.post(f"/v1/agents/flows/{flow_id}/rollback/{target_version}", params=params)
        r.raise_for_status()
        return r.json()

    # --- 3D Vector Maps (`FCLI-20b` / `vector_maps.py`) ---

    def create_vector_map_job(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/agents/vector-maps/jobs", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def get_vector_map_job(self, job_id: str, *, source_backend: str | None = None) -> dict[str, Any]:
        params = {"source_backend": source_backend} if source_backend else None
        r = self._grid_client.get(f"/v1/agents/vector-maps/jobs/{job_id}", params=params)
        r.raise_for_status()
        return r.json()

    def get_vector_map_points(self, map_id: str, *, response_format: str = "json") -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/agents/vector-maps/{map_id}/points", params={"format": response_format})
        r.raise_for_status()
        if response_format == "binary":
            return {"mapId": map_id, "format": "binary", "byteLength": len(r.content)}
        return r.json()

    def query_vector_map_point(self, map_id: str, *, query: str, top_k: int = 10) -> dict[str, Any]:
        r = self._grid_client.post(
            f"/v1/agents/vector-maps/{map_id}/query-point",
            json={"query": query, "top_k": int(top_k)},
        )
        r.raise_for_status()
        return r.json()

    # --- Phase 2: Model Factory Auto-Training, Artifacts & Traces (`FCLI-21a`) ---

    def create_dataset_import_upload_endpoint(
        self,
        *,
        filename: str,
        kind: str,
        content_type: str = "application/octet-stream",
    ) -> dict[str, Any]:
        r = self._grid_client.post(
            "/v1/training/dataset-imports/upload-endpoint",
            json={"filename": filename, "kind": kind, "contentType": content_type},
        )
        r.raise_for_status()
        return r.json()

    def preview_dataset_import(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/training/dataset-imports/preview", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def create_dataset_import(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/training/dataset-imports", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def get_dataset_import_preview(self, import_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/dataset-imports/previews/{import_id}")
        r.raise_for_status()
        return r.json()

    def get_dataset_import_preview_evidence(
        self,
        import_id: str,
        name: str,
        *,
        offset: int = 0,
        limit: int = 25,
        uncertain_only: bool = False,
    ) -> dict[str, Any]:
        r = self._grid_client.get(
            f"/v1/training/dataset-imports/previews/{import_id}/evidence/{name}",
            params={"offset": int(offset), "limit": int(limit), "uncertain_only": str(bool(uncertain_only)).lower()},
        )
        r.raise_for_status()
        return r.json()

    def review_dataset_import_extraction(
        self,
        import_id: str,
        *,
        accepted_row_ids: list[str],
        note: str,
        accept_rejections: bool = False,
    ) -> dict[str, Any]:
        r = self._grid_client.post(
            f"/v1/training/dataset-imports/previews/{import_id}/extraction-review",
            json={
                "accepted_row_ids": list(accepted_row_ids),
                "note": note,
                "accept_rejections": bool(accept_rejections),
            },
        )
        r.raise_for_status()
        return r.json()

    def get_dataset_import(self, import_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/dataset-imports/{import_id}")
        r.raise_for_status()
        return r.json()

    def create_dataset_generation(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/training/dataset-generations", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def get_dataset_generation(self, generation_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/dataset-generations/{generation_id}")
        r.raise_for_status()
        return r.json()

    def decide_dataset_generation(
        self,
        generation_id: str,
        *,
        draft_sha256: str,
        decisions: list[Mapping[str, Any]],
    ) -> dict[str, Any]:
        r = self._grid_client.post(
            f"/v1/training/dataset-generations/{generation_id}/decisions",
            json={"draft_sha256": draft_sha256, "decisions": [dict(d) for d in decisions]},
        )
        r.raise_for_status()
        return r.json()

    def set_dataset_policy(self, dataset_id: str, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/training/datasets/{dataset_id}/policy", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def get_dataset_policy(self, dataset_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/datasets/{dataset_id}/policy")
        r.raise_for_status()
        return r.json()

    def get_dataset_card(self, dataset_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/datasets/{dataset_id}/card")
        r.raise_for_status()
        return r.json()

    def create_dataset_upload_endpoint(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/training/datasets:upload-endpoint", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def complete_dataset_upload(self, dataset_id: str, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/training/datasets/{dataset_id}:complete-upload", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def render_dataset_samples(
        self,
        dataset_id: str,
        *,
        limit: int = 5,
        base_model: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": int(limit)}
        if base_model:
            params["base_model"] = base_model
        r = self._grid_client.get(f"/v1/training/datasets/{dataset_id}/render-samples", params=params)
        r.raise_for_status()
        return r.json()

    def create_generation_run(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/training/generation-runs", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def get_generation_run(self, run_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/generation-runs/{run_id}")
        r.raise_for_status()
        return r.json()

    def control_generation_run(
        self,
        run_id: str,
        *,
        expected_revision: int,
        action: str,
        preview_sha256: str | None = None,
        reason: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"expected_revision": int(expected_revision), "action": action}
        if preview_sha256:
            payload["preview_sha256"] = preview_sha256
        if reason:
            payload["reason"] = reason
        r = self._grid_client.post(f"/v1/training/generation-runs/{run_id}/control", json=payload)
        r.raise_for_status()
        return r.json()

    def publish_generation_run(self, run_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/training/generation-runs/{run_id}/publish")
        r.raise_for_status()
        return r.json()

    def preview_auto_training(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/training/auto/preview", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def create_auto_training_plan(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/training/auto/plans", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def get_auto_training_plan(self, plan_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/auto/plans/{plan_id}")
        r.raise_for_status()
        return r.json()

    def approve_auto_training_plan(self, plan_id: str, *, notes: str = "") -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/training/auto/plans/{plan_id}/approve", json={"notes": notes})
        r.raise_for_status()
        return r.json()

    def submit_auto_training_plan(self, plan_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/training/auto/plans/{plan_id}/submit")
        r.raise_for_status()
        return r.json()

    def list_auto_training_trials(self, plan_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/auto/plans/{plan_id}/trials")
        r.raise_for_status()
        return r.json()

    def control_auto_training_trial(
        self,
        plan_id: str,
        job_id: str,
        *,
        action: str,
        expected_version: str,
    ) -> dict[str, Any]:
        r = self._grid_client.post(
            f"/v1/training/auto/plans/{plan_id}/trials/{job_id}/control",
            json={"action": action, "expected_version": expected_version},
        )
        r.raise_for_status()
        return r.json()

    def list_training_artifacts(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/training/artifacts")
        r.raise_for_status()
        return r.json()

    def get_training_artifact(self, artifact_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/artifacts/{artifact_id}")
        r.raise_for_status()
        return r.json()

    def promote_training_artifact(
        self,
        artifact_id: str,
        *,
        target_profile: str,
        mode: str = "lora_adapter",
        adapter_name: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "artifactId": artifact_id,
            "targetProfile": target_profile,
            "mode": mode,
        }
        if adapter_name:
            payload["adapterName"] = adapter_name
        r = self._grid_client.post(f"/v1/training/artifacts/{artifact_id}:promote", json=payload)
        r.raise_for_status()
        return r.json()

    def promote_training_adapter(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/training/promote-adapter", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def get_training_activation_request(self, request_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/activation-requests/{request_id}")
        r.raise_for_status()
        return r.json()

    def get_training_scoreboard(self, job_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/jobs/{job_id}/scoreboard")
        r.raise_for_status()
        return r.json()

    def get_training_reward_curve(self, job_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/training/jobs/{job_id}/reward-curve")
        r.raise_for_status()
        return r.json()

    def execute_async_rl_step(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/training/async-rl/step", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def export_traces_to_rollouts(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/traces:export-rollouts", json=dict(spec))
        r.raise_for_status()
        return r.json()

    # --- Own-Trainer RL Rollouts-as-a-Service (`api.fwdi.ai`, ENG-10787) ---

    def execute_rl_rollouts(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        """Execute a policy-pinned RL rollout batch (`POST /v1/rl/rollouts`) for an external trainer."""
        r = self._client.post("/v1/rl/rollouts", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def get_rl_rollout_receipt(self, batch_id: str) -> dict[str, Any]:
        """Retrieve an immutable RL rollout batch receipt (`GET /v1/rl/rollouts/{batch_id}/receipt`)."""
        safe_batch = _encode_rl_path_id(batch_id, field_name="batch_id")
        r = self._client.get(f"/v1/rl/rollouts/{safe_batch}/receipt")
        r.raise_for_status()
        return r.json()

    def get_rl_rollout_pool(
        self,
        *,
        model: str | None = None,
        pool_id: str | None = None,
    ) -> dict[str, Any]:
        """Query the configured RL rollout pool status and active policy version (`GET /v1/rl/rollouts/pool`)."""
        params: dict[str, str] = {}
        if model:
            params["model"] = model
        if pool_id:
            params["poolId"] = pool_id
        r = self._client.get("/v1/rl/rollouts/pool", params=params or None)
        r.raise_for_status()
        return r.json()

    def sync_rl_policy_revision(self, revision_id: str, spec: Mapping[str, Any]) -> dict[str, Any]:
        """Sync a trained policy revision to the rollout pool (`POST /v1/rl/policy-revisions/{revision_id}/sync`)."""
        safe_rev = _encode_rl_path_id(revision_id, field_name="revision_id")
        r = self._client.post(f"/v1/rl/policy-revisions/{safe_rev}/sync", json=dict(spec))
        r.raise_for_status()
        return r.json()

    # --- Phase 2: Compute Cluster Validation & Lifecycle Mutations (`FCLI-21b`) ---

    def create_cluster(
        self,
        spec: Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._grid_client.post("/v1/clusters", json=dict(spec), headers=headers)
        r.raise_for_status()
        return r.json()

    def update_cluster_storage(self, cluster_id: str, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.patch(f"/v1/clusters/{cluster_id}/storage", json=dict(spec))
        r.raise_for_status()
        return r.json()

    def update_cluster_firewall(
        self,
        cluster_id: str,
        *,
        authorized_cidrs: list[str] | None = None,
        public_access_enabled: bool = False,
        security_risk_acknowledged: bool = False,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "publicAccessEnabled": bool(public_access_enabled),
            "securityRiskAcknowledged": bool(security_risk_acknowledged),
        }
        if authorized_cidrs is not None:
            payload["authorizedCidrs"] = list(authorized_cidrs)
        r = self._grid_client.put(f"/v1/clusters/{cluster_id}/firewall", json=payload)
        r.raise_for_status()
        return r.json()

    def create_cluster_validation_run(
        self,
        cluster_id: str,
        *,
        customer_reference: str,
        contract_reference: str | None = None,
        supersedes_run_id: str | None = None,
        profile: str = "standard",
        baseline_id: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "customer_reference": customer_reference,
            "profile": profile,
        }
        if contract_reference:
            payload["contract_reference"] = contract_reference
        if supersedes_run_id:
            payload["supersedes_run_id"] = supersedes_run_id
        if baseline_id:
            payload["baseline_id"] = baseline_id
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._grid_client.post(f"/v1/clusters/{cluster_id}/validation-runs", json=payload, headers=headers)
        r.raise_for_status()
        return r.json()

    def get_cluster_validation_run(self, cluster_id: str, run_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/validation-runs/{run_id}")
        r.raise_for_status()
        return r.json()

    def export_cluster_validation_run(
        self,
        cluster_id: str,
        run_id: str,
        *,
        export_format: str = "json",
    ) -> bytes:
        r = self._grid_client.get(
            f"/v1/clusters/{cluster_id}/validation-runs/{run_id}/export",
            params={"format": export_format},
        )
        r.raise_for_status()
        return bytes(r.content)

    def download_cluster_validation_artifact(self, cluster_id: str, run_id: str, artifact_id: str) -> bytes:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/validation-runs/{run_id}/artifacts/{artifact_id}")
        r.raise_for_status()
        return bytes(r.content)

    def handoff_cluster_validation_run(
        self,
        cluster_id: str,
        run_id: str,
        *,
        action: str,
        package_sha256: str,
    ) -> dict[str, Any]:
        r = self._grid_client.post(
            f"/v1/clusters/{cluster_id}/validation-runs/{run_id}/handoff",
            json={"action": action, "package_sha256": package_sha256},
        )
        r.raise_for_status()
        return r.json()

    def import_cluster_customer_acceptance(
        self,
        cluster_id: str,
        run_id: str,
        *,
        metadata: Mapping[str, Any],
        artifacts: Mapping[str, str],
    ) -> dict[str, Any]:
        r = self._grid_client.post(
            f"/v1/clusters/{cluster_id}/validation-runs/{run_id}/customer-acceptance",
            json={"metadata": dict(metadata), "artifacts": dict(artifacts)},
        )
        r.raise_for_status()
        return r.json()

    def cancel_cluster_validation_run(self, cluster_id: str, run_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/clusters/{cluster_id}/validation-runs/{run_id}/cancel")
        r.raise_for_status()
        return r.json()

    def get_cluster_validation_attestation(self, cluster_id: str, run_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/validation-runs/{run_id}/attestation")
        r.raise_for_status()
        return r.json()

    def verify_cluster_validation_attestation(
        self, cluster_id: str, run_id: str, envelope: Mapping[str, Any]
    ) -> dict[str, Any]:
        r = self._grid_client.post(
            f"/v1/clusters/{cluster_id}/validation-runs/{run_id}/attestation/verify",
            json=dict(envelope),
        )
        r.raise_for_status()
        return r.json()

    def get_cluster_attestation(self, cluster_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/attestation")
        r.raise_for_status()
        return r.json()

    def get_cluster_health_check_catalog(self, cluster_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/health-checks/catalog")
        r.raise_for_status()
        return r.json()

    def list_cluster_health_checks(
        self,
        cluster_id: str,
        *,
        limit: int | None = None,
        after: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if limit is not None:
            params["limit"] = limit
        if after:
            params["after"] = after
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/health-checks", params=params or None)
        r.raise_for_status()
        return r.json()

    def create_cluster_health_check(
        self,
        cluster_id: str,
        *,
        check_type: str,
        profile: str = "standard",
        node_aliases: Sequence[str] | None = None,
        params: Mapping[str, Any] | None = None,
        force: bool = False,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "checkType": check_type,
            "profile": profile,
            "nodeAliases": list(node_aliases) if node_aliases else [],
            "params": dict(params) if params else {},
            "force": force,
        }
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._grid_client.post(f"/v1/clusters/{cluster_id}/health-checks", json=payload, headers=headers)
        r.raise_for_status()
        return r.json()

    def get_cluster_health_check(self, cluster_id: str, check_run_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/health-checks/{check_run_id}")
        r.raise_for_status()
        return r.json()

    def get_cluster_health_check_node_output(
        self, cluster_id: str, check_run_id: str, node_alias: str
    ) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/clusters/{cluster_id}/health-checks/{check_run_id}/nodes/{node_alias}/output")
        r.raise_for_status()
        return r.json()

    def cancel_cluster_health_check(self, cluster_id: str, check_run_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/clusters/{cluster_id}/health-checks/{check_run_id}/cancel")
        r.raise_for_status()
        return r.json()

    def export_cluster_health_check(self, cluster_id: str, check_run_id: str, *, export_format: str = "json") -> bytes:
        r = self._grid_client.get(
            f"/v1/clusters/{cluster_id}/health-checks/{check_run_id}/export",
            params={"format": export_format},
        )
        r.raise_for_status()
        return bytes(r.content)

    def list_benchmark_baselines(self) -> dict[str, Any]:
        r = self._grid_client.get("/v1/benchmarks/baselines")
        r.raise_for_status()
        return r.json()

    def verify_benchmark_report(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post("/v1/benchmarks/verify", json=dict(payload))
        r.raise_for_status()
        return r.json()

    def create_benchmark_run(self, payload: Mapping[str, Any], *, idempotency_key: str | None = None) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = self._grid_client.post("/v1/benchmarks/runs", json=dict(payload), headers=headers)
        r.raise_for_status()
        return r.json()

    def list_benchmark_runs(
        self,
        *,
        cluster_id: str | None = None,
        limit: int | None = None,
        after: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if cluster_id:
            params["cluster_id"] = cluster_id
        if limit is not None:
            params["limit"] = limit
        if after:
            params["after"] = after
        r = self._grid_client.get("/v1/benchmarks/runs", params=params or None)
        r.raise_for_status()
        return r.json()

    def get_benchmark_run(self, run_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/benchmarks/runs/{run_id}")
        r.raise_for_status()
        return r.json()

    def get_benchmark_run_attestation(self, run_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/benchmarks/runs/{run_id}/attestation")
        r.raise_for_status()
        return r.json()

    def verify_benchmark_run_attestation(self, run_id: str, envelope: Mapping[str, Any]) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/benchmarks/runs/{run_id}/attestation/verify", json=dict(envelope))
        r.raise_for_status()
        return r.json()

    def list_reservations(
        self,
        *,
        status: str | None = None,
        region: str | None = None,
        accelerator_type: str | None = None,
        limit: int | None = None,
        after: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if status:
            params["status"] = status
        if region:
            params["region"] = region
        if accelerator_type:
            params["accelerator_type"] = accelerator_type
        if limit is not None:
            params["limit"] = limit
        if after:
            params["after"] = after
        r = self._grid_client.get("/v1/reservations", params=params or None)
        r.raise_for_status()
        return r.json()

    def get_reservation(self, reservation_id: str) -> dict[str, Any]:
        r = self._grid_client.get(f"/v1/reservations/{reservation_id}")
        r.raise_for_status()
        return r.json()

    def check_reservation_capacity(
        self,
        reservation_id: str,
        *,
        gpu_count: int,
        accelerator_type: str | None = None,
        region: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"gpuCount": gpu_count}
        if accelerator_type:
            payload["acceleratorType"] = accelerator_type
        if region:
            payload["region"] = region
        r = self._grid_client.post(f"/v1/reservations/{reservation_id}/check", json=payload)
        r.raise_for_status()
        return r.json()

    # --- Dedicated AI Cluster Day-2 Maintenance & Implementation Pack (FCLI-25 / ENG-9760) ---

    def set_cluster_ssh_keys(
        self,
        cluster_id: str,
        public_keys: Sequence[str],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Replace the authorized SSH public key set for a Dedicated AI Cluster (empty list disables login)."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_ssh_keys_payload(public_keys)
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.put(f"/v1/clusters/{encoded_id}/ssh/keys", json=payload, headers=headers)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_SSH_KEYS")
        return r.json()

    def add_cluster_ssh_key(
        self,
        cluster_id: str,
        public_key: str,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Append one SSH public key to a Dedicated AI Cluster's authorized key set."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_add_ssh_key_payload(public_key)
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.post(f"/v1/clusters/{encoded_id}/ssh/keys", json=payload, headers=headers)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_SSH_KEYS")
        return r.json()

    def update_cluster_node_access(
        self,
        cluster_id: str,
        *,
        node_remote_access_enabled: bool,
        node_admin_enabled: bool = False,
        node_admin_risk_acknowledged: bool = False,
        authorized_cidrs: Sequence[str] | None = None,
        reimage_workflow_requested: bool = False,
    ) -> dict[str, Any]:
        """Update Dedicated AI Cluster 3-level Node Remote Access posture."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_node_access_payload(
            node_remote_access_enabled=node_remote_access_enabled,
            node_admin_enabled=node_admin_enabled,
            node_admin_risk_acknowledged=node_admin_risk_acknowledged,
            authorized_cidrs=authorized_cidrs,
            reimage_workflow_requested=reimage_workflow_requested,
        )
        r = self._grid_client.put(f"/v1/clusters/{encoded_id}/node-access", json=payload)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_NODE_ACCESS")
        return r.json()

    def complete_cluster_node_access_reimage(
        self,
        cluster_id: str,
        *,
        workflow_id: str,
        hardware_erase_evidence: Mapping[str, Any],
        provider_reimage_evidence: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Complete a Level-2 Node Admin reimage downgrade with hardware scrub & provider evidence."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_node_access_reimage_payload(
            workflow_id=workflow_id,
            hardware_erase_evidence=hardware_erase_evidence,
            provider_reimage_evidence=provider_reimage_evidence,
        )
        r = self._grid_client.post(f"/v1/clusters/{encoded_id}/node-access/reimage-complete", json=payload)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_NODE_ACCESS")
        return r.json()

    def list_cluster_private_links(self, cluster_id: str) -> dict[str, Any]:
        """List AWS PrivateLink / GCP PSC / cross-cloud VPN endpoints attached to a cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        r = self._grid_client.get(f"/v1/clusters/{encoded_id}/private-links")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_PRIVATE_LINKS")
        return r.json()

    def create_cluster_private_link(
        self,
        cluster_id: str,
        *,
        connectivity_type: str = "aws_privatelink",
        customer_cloud_account_id: str,
        customer_vpc_or_network: str,
        customer_region: str = "us-east-1",
        allowed_principals: Sequence[str] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Provision a PrivateLink / PSC / cross-cloud VPN endpoint for a Dedicated AI Cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_private_link_payload(
            connectivity_type=connectivity_type,
            customer_cloud_account_id=customer_cloud_account_id,
            customer_vpc_or_network=customer_vpc_or_network,
            customer_region=customer_region,
            allowed_principals=allowed_principals,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.post(f"/v1/clusters/{encoded_id}/private-links", json=payload, headers=headers)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_PRIVATE_LINKS")
        return r.json()

    def verify_cluster_private_link(self, cluster_id: str, link_id: str) -> dict[str, Any]:
        """Verify PrivateLink / PSC connectivity for a cluster endpoint."""
        encoded_id = validate_cluster_id(cluster_id)
        encoded_link = validate_cluster_resource_id(link_id, field_name="link_id")
        r = self._grid_client.post(f"/v1/clusters/{encoded_id}/private-links/{encoded_link}/verify")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_PRIVATE_LINKS")
        return r.json()

    def delete_cluster_private_link(self, cluster_id: str, link_id: str) -> dict[str, Any]:
        """Delete a PrivateLink / PSC endpoint from a cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        encoded_link = validate_cluster_resource_id(link_id, field_name="link_id")
        r = self._grid_client.delete(f"/v1/clusters/{encoded_id}/private-links/{encoded_link}")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_PRIVATE_LINKS")
        return r.json() if r.content else {"id": link_id, "clusterId": cluster_id, "deleted": True}

    def list_cluster_s3_mounts(self, cluster_id: str) -> dict[str, Any]:
        """List external S3 / GCS / R2 / MinIO / Wasabi bucket mounts configured for a cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        r = self._grid_client.get(f"/v1/clusters/{encoded_id}/storage/s3-mounts")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_S3_MOUNTS")
        return r.json()

    def create_cluster_s3_mount(
        self,
        cluster_id: str,
        *,
        mount_name: str,
        bucket_name: str,
        provider_type: str = "aws_s3",
        region: str = "us-east-1",
        endpoint_url: str | None = None,
        prefix: str = "",
        read_only: bool = True,
        auth_mode: str = "aws_iam_role_sts",
        iam_role_arn: str | None = None,
        kms_secret_ref: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Create an external object-storage bucket mount for a Dedicated AI Cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_s3_mount_payload(
            mount_name=mount_name,
            bucket_name=bucket_name,
            provider_type=provider_type,
            region=region,
            endpoint_url=endpoint_url,
            prefix=prefix,
            read_only=read_only,
            auth_mode=auth_mode,
            iam_role_arn=iam_role_arn,
            kms_secret_ref=kms_secret_ref,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.post(f"/v1/clusters/{encoded_id}/storage/s3-mounts", json=payload, headers=headers)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_S3_MOUNTS")
        return r.json()

    def verify_cluster_s3_mount(self, cluster_id: str, mount_id: str) -> dict[str, Any]:
        """Verify access and connectivity for an external cluster bucket mount."""
        encoded_id = validate_cluster_id(cluster_id)
        encoded_mount = validate_cluster_resource_id(mount_id, field_name="mount_id")
        r = self._grid_client.post(f"/v1/clusters/{encoded_id}/storage/s3-mounts/{encoded_mount}/verify")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_S3_MOUNTS")
        return r.json()

    def delete_cluster_s3_mount(self, cluster_id: str, mount_id: str) -> dict[str, Any]:
        """Remove an external object-storage bucket mount from a cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        encoded_mount = validate_cluster_resource_id(mount_id, field_name="mount_id")
        r = self._grid_client.delete(f"/v1/clusters/{encoded_id}/storage/s3-mounts/{encoded_mount}")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_S3_MOUNTS")
        return r.json() if r.content else {"id": mount_id, "clusterId": cluster_id, "deleted": True}

    def get_cluster_storage_availability(
        self,
        *,
        region: str = "us-central1",
        accelerator_type: str = "b200",
        tier1_networking_enabled: bool = False,
    ) -> dict[str, Any]:
        """Return live 4-tier AI storage availability and network throughput physics."""
        params = {
            "region": region,
            "acceleratorType": accelerator_type,
            "tier1NetworkingEnabled": str(bool(tier1_networking_enabled)).lower(),
        }
        r = self._grid_client.get("/v1/clusters/storage-availability", params=params)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_STORAGE")
        return r.json()

    def resize_cluster_lustre(
        self,
        cluster_id: str,
        *,
        new_capacity_gib: int,
        requested_tier_mbps_per_tib: int | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Perform an online Managed Lustre capacity/throughput resize with contract amendment."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_lustre_resize_payload(
            new_capacity_gib=new_capacity_gib,
            requested_tier_mbps_per_tib=requested_tier_mbps_per_tib,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.post(f"/v1/clusters/{encoded_id}/lustre/resize", json=payload, headers=headers)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_LUSTRE_RESIZE")
        return r.json()

    def converge_cluster_gpu_nodes(
        self,
        cluster_id: str,
        *,
        disruption_mode: str = "checkpoint_gated_maintenance_window",
        soak_duration_seconds: int = 3600,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Converge deferred physical GPU node pools up to the Plane-1 host Kubernetes version."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_converge_gpu_nodes_payload(
            disruption_mode=disruption_mode,
            soak_duration_seconds=soak_duration_seconds,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.post(
            f"/v1/clusters/{encoded_id}/upgrade/converge-gpu-nodes",
            json=payload,
            headers=headers,
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_GPU_CONVERGENCE")
        return r.json()

    def assign_cluster_compute_nodes(
        self,
        cluster_id: str,
        spec: Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Assign or scale compute node pools on a Managed AI Cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.post(f"/v1/clusters/{encoded_id}/compute-nodes", json=dict(spec), headers=headers)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_COMPUTE_NODES")
        return r.json()

    def trigger_cluster_self_heal(
        self,
        cluster_id: str,
        *,
        faulted_unit_id: str | None = None,
        fault_trigger: str = "DCGM_FI_DEV_XID_ERRORS=79",
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Trigger an automated hot-spare self-healing replacement on a cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_self_heal_payload(faulted_unit_id=faulted_unit_id, fault_trigger=fault_trigger)
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.post(f"/v1/clusters/{encoded_id}/self-heal", json=payload, headers=headers)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_SELF_HEAL")
        return r.json()

    def reconcile_cluster_contract_delivery(
        self,
        cluster_id: str,
        spec: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Run a dry-run SLA / contract-delivery drift reconciliation for a cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        r = self._grid_client.post(
            f"/v1/clusters/{encoded_id}/contract-delivery/reconcile",
            json=dict(spec) if spec else {},
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_SLA_RECONCILE")
        return r.json()

    def submit_cluster_remittance_advice(
        self,
        cluster_id: str,
        *,
        bank_wire_reference: str,
        invoice_id: str | None = None,
        remitter_bank_name: str | None = None,
        remitted_amount_usd: float | None = None,
        submitted_by: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Submit bank wire remittance advice to unlock control-plane staging during prepayment verification."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_remittance_advice_payload(
            bank_wire_reference=bank_wire_reference,
            invoice_id=invoice_id,
            remitter_bank_name=remitter_bank_name,
            remitted_amount_usd=remitted_amount_usd,
            submitted_by=submitted_by,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.post(
            f"/v1/clusters/{encoded_id}/prepayment/remittance-advice",
            json=payload,
            headers=headers,
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_REMITTANCE_ADVICE")
        return r.json()

    def update_cluster_grafana_observability(
        self,
        cluster_id: str,
        *,
        public_grafana: bool,
    ) -> dict[str, Any]:
        """Enable or disable public Grafana dashboard exposure for a cluster."""
        if not isinstance(public_grafana, bool):
            raise ValueError("INVALID_PUBLIC_GRAFANA: public_grafana must be a boolean.")
        encoded_id = validate_cluster_id(cluster_id)
        r = self._grid_client.patch(
            f"/v1/clusters/{encoded_id}/observability/grafana",
            json={"publicGrafana": public_grafana},
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_GRAFANA")
        return r.json()

    def swap_cluster_generation(
        self,
        cluster_id: str,
        *,
        target_accelerator: str,
        target_xpu_count: int | None = None,
        elapsed_hours: int | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Swap cluster hardware generation with contract amendment."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_swap_generation_payload(
            target_accelerator=target_accelerator,
            target_xpu_count=target_xpu_count,
            elapsed_hours=elapsed_hours,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = self._grid_client.post(f"/v1/clusters/{encoded_id}/swap-generation", json=payload, headers=headers)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_SWAP_GENERATION")
        return r.json()

    def get_cluster_manifests(self, cluster_id: str) -> dict[str, Any]:
        """Fetch rendered supercluster infrastructure manifests for a cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        r = self._grid_client.get(f"/v1/clusters/{encoded_id}/manifests")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_MANIFESTS")
        return r.json()

    def delete_cluster(self, cluster_id: str) -> dict[str, Any]:
        """Deallocate and decommission a Dedicated AI Cluster (requires org owner/admin)."""
        encoded_id = validate_cluster_id(cluster_id)
        r = self._grid_client.delete(f"/v1/clusters/{encoded_id}")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_DELETE")
        return r.json() if r.content else {"id": cluster_id, "status": "DEALLOCATED"}

    def get_cluster_audit_logs_config(self, cluster_id: str) -> dict[str, Any]:
        """Inspect Kubernetes API audit log streaming configuration for a Dedicated AI Cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        r = self._grid_client.get(f"/v1/clusters/{encoded_id}/audit-logs/config")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.json()

    def update_cluster_audit_logs_config(
        self,
        cluster_id: str,
        *,
        enabled: bool | None = None,
        policy_profile: Literal["cis_default", "metadata_all", "request_all"] | None = None,
        flush_interval_seconds: int | None = None,
        max_batch_bytes: int | None = None,
        query_ingest_enabled: bool | None = None,
    ) -> dict[str, Any]:
        """Enable/disable audit log streaming or update the cluster Kubernetes audit policy profile."""
        encoded_id = validate_cluster_id(cluster_id)
        payload: dict[str, Any] = {}
        if enabled is not None:
            payload["enabled"] = bool(enabled)
        if policy_profile is not None:
            payload["policyProfile"] = policy_profile
        if flush_interval_seconds is not None:
            payload["flushIntervalSeconds"] = int(flush_interval_seconds)
        if max_batch_bytes is not None:
            payload["maxBatchBytes"] = int(max_batch_bytes)
        if query_ingest_enabled is not None:
            payload["queryIngestEnabled"] = bool(query_ingest_enabled)
        r = self._grid_client.put(f"/v1/clusters/{encoded_id}/audit-logs/config", json=payload)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.json()

    def get_cluster_audit_logs_oidc_identity(self, cluster_id: str) -> dict[str, Any]:
        """Fetch cluster OIDC issuer, public-only JWKS (`/openid/v1/jwks`), writer GSA, and WIF setup guide."""
        encoded_id = validate_cluster_id(cluster_id)
        r = self._grid_client.get(f"/v1/clusters/{encoded_id}/audit-logs/oidc-identity")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.json()

    def list_cluster_audit_logs_sinks(self, cluster_id: str) -> dict[str, Any]:
        """List configured Kubernetes audit log streaming sinks for a Dedicated AI Cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        r = self._grid_client.get(f"/v1/clusters/{encoded_id}/audit-logs/sinks")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.json()

    def create_cluster_audit_logs_sink(
        self,
        cluster_id: str,
        *,
        name: str,
        sink_type: Literal["gcs", "s3", "webhook"],
        bucket: str | None = None,
        prefix: str | None = None,
        auth_mode: Literal["per_cluster_gsa", "customer_wif"] | None = None,
        wif_audience: str | None = None,
        wif_service_account_email: str | None = None,
        region: str | None = None,
        role_arn: str | None = None,
        url: str | None = None,
        secret_ref: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Register a GCS (GSA or customer WIF), S3, or HTTPS webhook audit log streaming sink."""
        encoded_id = validate_cluster_id(cluster_id)
        payload: dict[str, Any] = {"name": name, "sinkType": sink_type}
        if bucket is not None:
            payload["bucket"] = bucket
        if prefix is not None:
            payload["prefix"] = prefix
        if auth_mode is not None:
            payload["authMode"] = auth_mode
        if wif_audience is not None:
            payload["wifAudience"] = wif_audience
        if wif_service_account_email is not None:
            payload["wifServiceAccountEmail"] = wif_service_account_email
        if region is not None:
            payload["region"] = region
        if role_arn is not None:
            payload["roleArn"] = role_arn
        if url is not None:
            payload["url"] = url
        if secret_ref is not None:
            payload["secretRef"] = secret_ref
        idem = (idempotency_key or "").strip() or f"audit-sink-{uuid.uuid4().hex[:16]}"
        r = self._grid_client.post(
            f"/v1/clusters/{encoded_id}/audit-logs/sinks",
            json=payload,
            headers={"Idempotency-Key": idem},
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.json()

    def verify_cluster_audit_logs_sink(self, cluster_id: str, sink_id: str) -> dict[str, Any]:
        """Verify IAM, TLS, and SSRF policy checks for a configured cluster audit log sink."""
        encoded_id = validate_cluster_id(cluster_id)
        encoded_sink = validate_cluster_resource_id(sink_id, field_name="sink_id")
        r = self._grid_client.post(f"/v1/clusters/{encoded_id}/audit-logs/sinks/{encoded_sink}/verify")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.json()

    def delete_cluster_audit_logs_sink(self, cluster_id: str, sink_id: str) -> dict[str, Any]:
        """Remove a configured Kubernetes audit log streaming sink from a cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        encoded_sink = validate_cluster_resource_id(sink_id, field_name="sink_id")
        r = self._grid_client.delete(f"/v1/clusters/{encoded_id}/audit-logs/sinks/{encoded_sink}")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.json()

    def query_cluster_audit_logs_events(
        self,
        cluster_id: str,
        *,
        verb: str | None = None,
        namespace: str | None = None,
        resource: str | None = None,
        user: str | None = None,
        min_status_code: int | None = None,
        since: str | None = None,
        until: str | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        """Query recent Kubernetes `audit.k8s.io/v1` events for a Dedicated AI Cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        params: dict[str, Any] = {"limit": int(limit), "format": "json"}
        if verb:
            params["verb"] = verb
        if namespace:
            params["namespace"] = namespace
        if resource:
            params["resource"] = resource
        if user:
            params["user"] = user
        if min_status_code is not None:
            params["minStatusCode"] = int(min_status_code)
        if since:
            params["since"] = since
        if until:
            params["until"] = until
        r = self._grid_client.get(f"/v1/clusters/{encoded_id}/audit-logs/events", params=params)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.json()

    def export_cluster_audit_logs_events_ndjson(
        self,
        cluster_id: str,
        *,
        verb: str | None = None,
        namespace: str | None = None,
        resource: str | None = None,
        user: str | None = None,
        min_status_code: int | None = None,
        since: str | None = None,
        until: str | None = None,
        limit: int = 100,
    ) -> str:
        """Export recent Kubernetes `audit.k8s.io/v1` events as NDJSON text."""
        encoded_id = validate_cluster_id(cluster_id)
        params: dict[str, Any] = {"limit": int(limit), "format": "ndjson"}
        if verb:
            params["verb"] = verb
        if namespace:
            params["namespace"] = namespace
        if resource:
            params["resource"] = resource
        if user:
            params["user"] = user
        if min_status_code is not None:
            params["minStatusCode"] = int(min_status_code)
        if since:
            params["since"] = since
        if until:
            params["until"] = until
        r = self._grid_client.get(f"/v1/clusters/{encoded_id}/audit-logs/events", params=params)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.text

    def close(self) -> None:
        self._client.close()
        self._grid_client.close()

    def __enter__(self) -> ForwardClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


class AsyncForwardClient(GeneratedAsyncOperationsMixin):
    """Asynchronous client for Forward Intelligence (`https://api.fwdi.ai` and `https://bff.fwdi.ai`)."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout: float = 600.0,
        *,
        grid_base_url: str | None = None,
        grid_token: str | None = None,
        org_id: str | None = None,
        client_id: str | None = None,
        client_secret: str | None = None,
        oidc_provider: str | None = None,
        subject_token: str | None = None,
        auth_url: str | None = None,
        token_provider: Any = None,
        transport: httpx.AsyncBaseTransport | None = None,
        grid_transport: httpx.AsyncBaseTransport | None = None,
        auth_transport: httpx.AsyncBaseTransport | None = None,
        act_for_org: str | None = None,
        action_request_id: str | None = None,
        home_region: str | None = None,
        endpoint_region: str | None = None,
        target_region: str | None = None,
        placement_zone: str | None = None,
    ) -> None:
        from fwdi.service_accounts import AsyncServiceAccountTokenProvider, default_auth_url

        self.base_url, self.grid_base_url, self._target_region = _connection.resolve_client_endpoints(
            base_url=base_url,
            grid_base_url=grid_base_url,
            auth_url=auth_url,
            home_region=home_region,
            endpoint_region=endpoint_region,
            target_region=target_region,
            placement_zone=placement_zone,
        )
        self.auth_url = (auth_url or default_auth_url(self.base_url)).rstrip("/")
        self._last_residency_headers: dict[str, str | None] = {
            "execution_region": None,
            "residency_mode": None,
        }
        api_key = _connection.api_credential(api_key)
        org_id = _connection.organization(org_id)
        resolved_client_id = (client_id if client_id is not None else _connection.env_value("FWDI_CLIENT_ID")) or ""
        resolved_client_secret = (
            client_secret if client_secret is not None else _connection.env_value("FWDI_CLIENT_SECRET")
        ) or None
        resolved_provider = token_provider
        if (
            resolved_provider is None
            and resolved_client_id
            and (resolved_client_secret or oidc_provider or subject_token)
        ):
            resolved_provider = AsyncServiceAccountTokenProvider(
                client_id=resolved_client_id,
                client_secret=resolved_client_secret,
                oidc_provider=oidc_provider,
                subject_token=subject_token,
                auth_url=self.auth_url,
                transport=auth_transport or transport,
            )
        self._token_provider = resolved_provider
        self._auth_transport = auth_transport or transport
        headers = _connection.headers(
            "" if resolved_provider is not None else api_key,
            org_id,
            target_region=self._target_region,
        )
        grid_credential = _connection.grid_credential(grid_token, api_key)
        self._grid_credential = grid_credential
        grid_headers = _connection.headers(
            "" if resolved_provider is not None else grid_credential,
            org_id,
            target_region=self._target_region,
        )
        api_auth = (
            _AudienceBearerAuth(resolved_provider, audience=self.base_url) if resolved_provider is not None else None
        )
        grid_auth = (
            _AudienceBearerAuth(resolved_provider, audience=self.grid_base_url)
            if resolved_provider is not None
            else None
        )
        self._api_key = api_key
        self._org_id = org_id

        async def _capture_residency(response: httpx.Response) -> None:
            exec_reg = response.headers.get(_connection.EXECUTION_REGION_HEADER)
            res_mode = response.headers.get(_connection.RESIDENCY_MODE_HEADER)
            if exec_reg or res_mode:
                self._last_residency_headers = {
                    "execution_region": exec_reg,
                    "residency_mode": res_mode,
                }

        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers=headers,
            auth=api_auth,
            timeout=timeout,
            transport=transport,
            event_hooks={"response": [_capture_residency]},
        )
        self._grid_client = httpx.AsyncClient(
            base_url=self.grid_base_url,
            headers=grid_headers,
            auth=grid_auth,
            timeout=timeout,
            transport=grid_transport if grid_transport is not None else transport,
            event_hooks={"response": [_capture_residency]},
        )
        self._apply_acting_for(act_for_org, action_request_id=action_request_id)

    @property
    def target_region(self) -> str | None:
        """Explicit `X-Fwdi-Target-Region` override configured on this async client (`ENG-11160`)."""
        return self._target_region

    @property
    def last_residency_headers(self) -> dict[str, str | None]:
        """Last observed `X-Fwdi-Execution-Region` and `X-Fwdi-Residency-Mode` response headers (`ENG-11160`)."""
        return dict(self._last_residency_headers)

    def _apply_acting_for(
        self,
        owner_org_id: str | None = None,
        *,
        action_request_id: str | None = None,
    ) -> None:
        clean_owner = owner_org_id.strip() if isinstance(owner_org_id, str) and owner_org_id.strip() else None
        clean_req = (
            action_request_id.strip() if isinstance(action_request_id, str) and action_request_id.strip() else None
        )
        if clean_owner is not None:
            self._grid_client.headers["X-Fwdi-Act-For-Org"] = clean_owner
        else:
            self._grid_client.headers.pop("X-Fwdi-Act-For-Org", None)
        if clean_req is not None:
            self._grid_client.headers["X-Fwdi-Action-Request-Id"] = clean_req
        else:
            self._grid_client.headers.pop("X-Fwdi-Action-Request-Id", None)

    async def set_acting_for(
        self,
        owner_org_id: str | None = None,
        *,
        action_request_id: str | None = None,
    ) -> None:
        """Bind or clear cross-organization acting-for headers (`X-Fwdi-Act-For-Org`, `X-Fwdi-Action-Request-Id`)."""
        self._apply_acting_for(owner_org_id, action_request_id=action_request_id)

    @property
    def service_accounts(self) -> Any:
        """Return an `AsyncServiceAccountsClient` bound to this client's identity host, token, and org."""
        from fwdi.service_accounts import AsyncServiceAccountsClient

        return AsyncServiceAccountsClient(
            auth_url=self.auth_url,
            bearer_token=self._grid_credential,
            org_id=self._org_id,
            transport=self._auth_transport,
        )

    @property
    def training(self) -> Any:
        """Return an ``fwdi.training.AsyncServiceClient`` sharing this client's connection & credentials."""
        from fwdi.training.client import AsyncServiceClient

        return AsyncServiceClient(
            base_url=self.base_url,
            api_key=self._api_key,
            org_id=self._org_id,
            client=self._client,
        )

    @property
    def secops(self) -> Any:
        """Return an ``fwdi.secops.AsyncSecOpsClient`` sharing this client's Grid control-plane connection."""
        from fwdi.secops import AsyncSecOpsClient

        return AsyncSecOpsClient(self._grid_client)

    @property
    def compute_pods(self) -> AsyncComputePodsClient:
        """Return an ``AsyncComputePodsClient`` sharing this client's Grid control-plane connection."""
        from fwdi.compute_pods import AsyncComputePodsClient

        return AsyncComputePodsClient(self._grid_client)

    async def health(self) -> dict[str, str]:
        r = await self._client.get("/health")
        r.raise_for_status()
        return r.json()

    async def list_models(self, *, hosting_provider: str | None = None) -> dict[str, Any]:
        if hosting_provider is not None:
            r = await self._grid_client.get("/v1/models", params={"hostingProvider": hosting_provider})
        else:
            r = await self._client.get("/v1/models")
        r.raise_for_status()
        return r.json()

    async def chat_completions(self, **kwargs: Any) -> dict[str, Any]:
        r = await self._client.post("/v1/chat/completions", json=kwargs)
        r.raise_for_status()
        return r.json()

    async def messages(self, **kwargs: Any) -> dict[str, Any]:
        """Invoke Anthropic Messages API compatible Serverless Inference (`POST /v1/messages`)."""
        r = await self._client.post("/v1/messages", json=kwargs)
        r.raise_for_status()
        return r.json()

    async def _agent_request(
        self,
        method: str,
        agent_path: str,
        *,
        bff_path: str,
        json: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        r = await self._client.request(method, agent_path, json=json, headers=headers)
        if r.status_code == 404:
            r_bff = await self._grid_client.request(method, bff_path, json=json, headers=headers)
            if r_bff.status_code != 404:
                return r_bff
        return r

    async def estimate_agent_run(
        self,
        *,
        goal: str,
        tools: Sequence[str] = (),
        tier_policy: str = "flash-first",
        history_length: int = 0,
    ) -> dict[str, Any]:
        payload = _build_estimate_payload(
            goal=goal,
            tools=tools,
            tier_policy=tier_policy,
            history_length=history_length,
        )
        r = await self._agent_request("POST", "/v1/agent/estimate", bff_path="/v1/agents/estimate", json=payload)
        r.raise_for_status()
        return r.json()

    async def delegate_agent_run(
        self,
        *,
        goal: str,
        agent_id: str = "forward_triage",
        tools: Sequence[str] = (),
        budget: dict[str, Any] | None = None,
        max_acu: float | None = None,
        grounding: str = "strict",
        latency_class: str = "standard",
        context: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        payload = _build_agent_payload(
            goal=goal,
            agent_id=agent_id,
            tools=tools,
            budget=budget,
            max_acu=max_acu,
            grounding=grounding,
            latency_class=latency_class,
            context=context,
        )
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._agent_request(
            "POST",
            "/v1/agent/delegate",
            bff_path="/v1/agents/delegate",
            json=payload,
            headers=headers,
        )
        r.raise_for_status()
        return r.json()

    async def get_agent_run(self, run_id: str) -> dict[str, Any]:
        r = await self._agent_request("GET", f"/v1/agent/runs/{run_id}", bff_path=f"/v1/agents/runs/{run_id}")
        if r.status_code == 404:
            listed = await self._grid_client.get("/v1/agents/runs", params={"limit": 100})
            if listed.status_code == 200:
                payload = listed.json()
                runs = payload.get("runs") if isinstance(payload, dict) else None
                if isinstance(runs, list):
                    for item in runs:
                        if (
                            isinstance(item, dict)
                            and str(item.get("run_id") or item.get("runId") or item.get("id") or "") == run_id
                        ):
                            return item
        r.raise_for_status()
        return r.json()

    async def get_agent_receipt(self, run_id: str) -> dict[str, Any]:
        r = await self._agent_request(
            "GET",
            f"/v1/agent/runs/{run_id}/receipt",
            bff_path=f"/v1/agents/runs/{run_id}/receipt",
        )
        r.raise_for_status()
        return r.json()

    async def resume_agent_run(
        self,
        run_id: str,
        *,
        decision: str,
        note: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"decision": decision}
        if note is not None:
            body["note"] = note
        r = await self._agent_request(
            "POST",
            f"/v1/agent/runs/{run_id}/resume",
            bff_path=f"/v1/agents/runs/{run_id}/resume",
            json=body,
        )
        r.raise_for_status()
        return r.json()

    # --- Model Factory Training, Plans, Datasets & Native Sessions (ENG-9281 async parity) ---

    async def submit_sft_job(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/training/sft", json=spec)
        r.raise_for_status()
        return r.json()

    async def submit_rl_job(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/training/rl", json=spec)
        r.raise_for_status()
        return r.json()

    async def submit_agentic_rl_job(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/training/agentic-rl", json=spec)
        r.raise_for_status()
        return r.json()

    async def submit_pretrain_job(
        self,
        spec: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._grid_client.post("/v1/training/pretrain", json=spec, headers=headers)
        r.raise_for_status()
        return r.json()

    async def submit_training_job(
        self,
        spec: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._grid_client.post("/v1/training/jobs", json=spec, headers=headers)
        r.raise_for_status()
        return r.json()

    async def list_training_jobs(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/training/jobs")
        r.raise_for_status()
        return r.json()

    async def get_training_job(self, job_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/jobs/{job_id}")
        r.raise_for_status()
        return r.json()

    async def pause_training_job(self, job_id: str, *, reason: str | None = None) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/training/jobs/{job_id}:pause", json={"reason": reason})
        r.raise_for_status()
        return r.json()

    async def resume_training_job(self, job_id: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/training/jobs/{job_id}:resume")
        r.raise_for_status()
        return r.json()

    async def cancel_training_job(self, job_id: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/training/jobs/{job_id}:cancel")
        r.raise_for_status()
        return r.json()

    async def deploy_training_checkpoint(
        self,
        job_id: str,
        *,
        step: int,
        mode: str = "multi_lora",
        adapter_name: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"step": step, "mode": mode}
        if adapter_name:
            body["adapterName"] = adapter_name
        r = await self._grid_client.post(f"/v1/training/jobs/{job_id}:deploy", json=body)
        r.raise_for_status()
        return r.json()

    async def get_training_report(self, job_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/jobs/{job_id}/report")
        r.raise_for_status()
        return r.json()

    async def get_training_events(self, job_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/jobs/{job_id}/events")
        r.raise_for_status()
        return r.json()

    async def get_training_checkpoints(self, job_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/jobs/{job_id}/checkpoints")
        r.raise_for_status()
        return r.json()

    async def list_datasets(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/training/datasets")
        r.raise_for_status()
        return r.json()

    async def get_dataset(self, dataset_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/datasets/{dataset_id}")
        r.raise_for_status()
        return r.json()

    async def list_training_plans(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/training/plans")
        r.raise_for_status()
        return r.json()

    async def get_training_plan(self, plan_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/plans/{plan_id}")
        r.raise_for_status()
        return r.json()

    async def approve_training_plan(self, plan_id: str, *, notes: str | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {"notes": notes} if notes is not None else {}
        r = await self._grid_client.post(f"/v1/training/plans/{plan_id}:approve", json=body)
        r.raise_for_status()
        return r.json()

    async def submit_training_plan(self, plan_id: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/training/plans/{plan_id}:submit")
        r.raise_for_status()
        return r.json()

    async def get_training_primitive_capabilities(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/training/primitives/capabilities")
        r.raise_for_status()
        return r.json()

    async def list_training_sessions(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/training/primitives/sessions")
        r.raise_for_status()
        return r.json()

    async def get_training_session(self, session_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/primitives/sessions/{session_id}")
        r.raise_for_status()
        return r.json()

    async def list_training_session_futures(self, session_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/primitives/sessions/{session_id}/futures")
        r.raise_for_status()
        return r.json()

    async def list_training_session_checkpoints(self, session_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/primitives/sessions/{session_id}/checkpoints")
        r.raise_for_status()
        return r.json()

    async def park_training_session(self, session_id: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/training/primitives/sessions/{session_id}:park")
        r.raise_for_status()
        return r.json()

    async def resume_training_session(self, session_id: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/training/primitives/sessions/{session_id}:resume")
        r.raise_for_status()
        return r.json()

    async def close_training_session(self, session_id: str) -> dict[str, Any]:
        r = await self._grid_client.delete(f"/v1/training/primitives/sessions/{session_id}")
        r.raise_for_status()
        return r.json()

    # --- Forward 2.0 Volumes, Traces, Evaluations, Environments & Sandboxes ---

    async def list_volumes(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/volumes")
        r.raise_for_status()
        return r.json()

    async def create_volume(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/volumes", json=spec)
        r.raise_for_status()
        return r.json()

    async def delete_volume(self, volume_id: str) -> dict[str, Any]:
        r = await self._grid_client.delete(f"/v1/volumes/{volume_id}")
        r.raise_for_status()
        return r.json()

    async def list_traces(
        self,
        *,
        source: str | None = None,
        max_reward: float | None = None,
        limit: int | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if source is not None:
            params["source"] = source
        if max_reward is not None:
            params["maxReward"] = max_reward
        if limit is not None:
            params["limit"] = int(limit)
        r = await self._grid_client.get("/v1/traces", params=params or None)
        r.raise_for_status()
        data = r.json()
        if limit is not None and isinstance(data, dict):
            if isinstance(data.get("traces"), list):
                data = {**data, "traces": data["traces"][: int(limit)]}
            elif isinstance(data.get("items"), list):
                data = {**data, "items": data["items"][: int(limit)]}
        return data

    async def ingest_trace(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/traces", json=spec)
        r.raise_for_status()
        return r.json()

    async def promote_trace(self, trace_id: str, spec: dict[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/traces/{trace_id}/promote", json=spec)
        r.raise_for_status()
        return r.json()

    async def list_environments(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/environments")
        r.raise_for_status()
        return r.json()

    async def get_environment(self, env_id_or_slug: str, *, version: str | None = None) -> dict[str, Any]:
        cleaned = env_id_or_slug.lstrip("/")
        params = {"version": version} if version else None
        r = await self._grid_client.get(f"/v1/environments/{cleaned}", params=params)
        r.raise_for_status()
        return r.json()

    async def register_environment(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/environments", json=spec)
        r.raise_for_status()
        return r.json()

    async def score_non_generative(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/evaluations", json=spec)
        r.raise_for_status()
        return r.json()

    async def list_hosted_evals(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/evaluations/hosted")
        r.raise_for_status()
        return r.json()

    async def run_hosted_eval(
        self,
        spec: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._grid_client.post("/v1/evaluations/hosted", json=spec, headers=headers)
        r.raise_for_status()
        return r.json()

    async def get_hosted_eval(self, run_id: str) -> dict[str, Any]:
        listing = await self.list_hosted_evals()
        runs = listing.get("runs", listing.get("items", []))
        if isinstance(runs, list):
            for item in runs:
                if isinstance(item, dict) and str(item.get("id") or item.get("runId") or "") == run_id:
                    return item
        raise KeyError(f"Hosted evaluation run '{run_id}' not found")

    async def get_eval_leaderboard(self, *, environment_slug: str | None = None) -> dict[str, Any]:
        params = {"environmentSlug": environment_slug} if environment_slug else None
        r = await self._grid_client.get("/v1/evaluations/leaderboard", params=params)
        r.raise_for_status()
        return r.json()

    async def list_sandboxes(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/sandboxes")
        r.raise_for_status()
        return r.json()

    async def get_sandbox(self, sandbox_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/sandboxes/{sandbox_id}")
        r.raise_for_status()
        return r.json()

    async def create_sandbox(
        self,
        spec: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._grid_client.post("/v1/sandboxes", json=spec, headers=headers)
        r.raise_for_status()
        return r.json()

    async def exec_sandbox(self, sandbox_id: str, command: str, *, workdir: str = "/workspace") -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/sandboxes/{sandbox_id}/exec", json={"command": command, "workdir": workdir}
        )
        r.raise_for_status()
        return r.json()

    async def pause_sandbox(self, sandbox_id: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/sandboxes/{sandbox_id}/pause")
        r.raise_for_status()
        return r.json()

    async def resume_sandbox(self, sandbox_id: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/sandboxes/{sandbox_id}/resume")
        r.raise_for_status()
        return r.json()

    async def snapshot_sandbox(self, sandbox_id: str, *, name: str | None = None) -> dict[str, Any]:
        body = {"name": name} if name else None
        r = await self._grid_client.post(f"/v1/sandboxes/{sandbox_id}/snapshot", json=body)
        r.raise_for_status()
        return r.json()

    async def fork_sandbox(
        self,
        sandbox_id: str,
        *,
        count: int = 1,
        with_memory: bool = True,
        name: str | None = None,
        prefix: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"count": count, "withMemory": with_memory}
        resolved_name = name or prefix
        if resolved_name:
            body["name"] = resolved_name
        if prefix:
            body["prefix"] = prefix
        r = await self._grid_client.post(f"/v1/sandboxes/{sandbox_id}/fork", json=body)
        r.raise_for_status()
        return r.json()

    async def terminate_sandbox(self, sandbox_id: str) -> dict[str, Any]:
        r = await self._grid_client.delete(f"/v1/sandboxes/{sandbox_id}")
        r.raise_for_status()
        return r.json()

    # --- Deployments, Entitlements & Status ---

    async def list_deployments(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/deployments")
        r.raise_for_status()
        return r.json()

    async def get_deployment(self, deployment_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/deployments/{deployment_id}")
        r.raise_for_status()
        return r.json()

    async def create_deployment(
        self,
        spec: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._grid_client.post("/v1/deployments", json=spec, headers=headers)
        r.raise_for_status()
        return r.json()

    async def delete_deployment(self, deployment_id: str) -> dict[str, Any]:
        r = await self._grid_client.delete(f"/v1/deployments/{deployment_id}")
        r.raise_for_status()
        return r.json()

    async def get_entitlements_summary(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/access-control/entitlements/summary")
        r.raise_for_status()
        return r.json()

    async def get_public_status(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/status")
        r.raise_for_status()
        return r.json()

    async def create_support_request(
        self,
        *,
        subject: str,
        message: str,
        severity: str = "normal",
        cluster_id: str | None = None,
        correlated_request_id: str | None = None,
        bundle_sha256: str | None = None,
        diagnostic_bundle: dict[str, Any] | None = None,
        source: str = "forward_cli",
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Submit an org-scoped support request asynchronously and require an ``scr_...`` receipt."""
        if severity not in {"low", "normal", "high", "urgent"}:
            raise ValueError(f"Unsupported support severity {severity!r}; expected low, normal, high, or urgent.")
        from fwdi.workspace_ops import prepare_support_request_payload

        payload, idem = prepare_support_request_payload(
            subject=subject,
            message=message,
            severity=severity,
            cluster_id=cluster_id,
            correlated_request_id=correlated_request_id,
            bundle_sha256=bundle_sha256,
            diagnostic_bundle=diagnostic_bundle,
            source=source,
            idempotency_key=idempotency_key,
        )
        r = await self._grid_client.post(
            "/v1/support/requests",
            json=payload,
            headers={"Idempotency-Key": idem},
        )
        r.raise_for_status()
        data = r.json()
        receipt_id = str(data.get("id") or "") if isinstance(data, dict) else ""
        if not receipt_id.startswith("scr_"):
            raise RuntimeError("Support API returned an unverified receipt without an authoritative scr_ ID.")
        return data

    async def list_support_requests(self, *, limit: int = 50, offset: int = 0) -> dict[str, Any]:
        """List support requests scoped to the authenticated organization."""
        r = await self._grid_client.get("/v1/support/requests", params={"limit": limit, "offset": offset})
        r.raise_for_status()
        return r.json()

    async def get_support_request(self, support_request_id: str) -> dict[str, Any]:
        """Fetch a single organization-scoped support request by receipt ID (``scr_...``)."""
        sid = support_request_id.strip()
        if not sid:
            raise ValueError("support_request_id must be non-empty.")
        r = await self._grid_client.get(f"/v1/support/requests/{sid}")
        r.raise_for_status()
        return r.json()

    async def list_cluster_access_delegations(
        self,
        cluster_id: str,
        *,
        child_org_id: str | None = None,
        namespace: str | None = None,
        include_revoked: bool = False,
    ) -> dict[str, Any]:
        """List authoritative namespace-scoped OIDC RBAC delegations for a cluster."""
        params: dict[str, Any] = {}
        if child_org_id:
            params["childOrgId"] = child_org_id
        if namespace:
            params["namespace"] = namespace
        if include_revoked:
            params["includeRevoked"] = "true"
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/access/delegations", params=params or None)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_ACCESS_DELEGATION")
        return r.json()

    async def create_cluster_access_delegation(
        self,
        cluster_id: str,
        *,
        subject: str,
        namespace: str,
        role: str = "developer",
        subject_kind: str = "User",
        tier: str = "direct_customer",
        child_org_id: str | None = None,
        child_delegation_envelope: dict[str, Any] | str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Create and reconcile an authoritative namespace-scoped OIDC RBAC delegation."""
        from fwdi.workspace_ops import build_cluster_namespace_delegation

        build_cluster_namespace_delegation(
            cluster_id=cluster_id,
            subject=subject,
            namespace=namespace,
            role=role,
            subject_kind=subject_kind,
            tier=tier,
            child_org_id=child_org_id,
            apply_live=False,
            write_ledger=False,
        )
        effective_idem = (idempotency_key or "").strip() or f"del-{uuid.uuid4().hex[:16]}"
        body: dict[str, Any] = {
            "subject": subject.strip(),
            "subjectKind": subject_kind,
            "namespace": namespace.strip(),
            "role": role.strip().lower(),
            "tier": tier,
        }
        if child_org_id:
            body["childOrgId"] = child_org_id.strip()
        if child_delegation_envelope is not None:
            body["childDelegationEnvelope"] = child_delegation_envelope
        r = await self._grid_client.post(
            f"/v1/clusters/{cluster_id}/access/delegations",
            json=body,
            headers={"Idempotency-Key": effective_idem},
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_ACCESS_DELEGATION")
        return r.json()

    async def revoke_cluster_access_delegation(
        self,
        cluster_id: str,
        delegation_id: str,
        *,
        child_org_id: str | None = None,
    ) -> dict[str, Any]:
        """Revoke an authoritative namespace-scoped OIDC RBAC delegation idempotently."""
        params = {"childOrgId": child_org_id.strip()} if child_org_id and child_org_id.strip() else None
        r = await self._grid_client.delete(
            f"/v1/clusters/{cluster_id}/access/delegations/{delegation_id}",
            params=params,
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_ACCESS_DELEGATION")
        return r.json()

    async def list_cluster_addons(self, cluster_id: str) -> dict[str, Any]:
        """Read authoritative digest-pinned managed add-ons catalog and installed state for a cluster."""
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/addons")
        _raise_for_cluster_control_plane_status(r, feature_name="MANAGED_ADDONS")
        return r.json()

    async def run_cluster_addon_action(
        self,
        cluster_id: str,
        addon_id: str,
        action: str,
        *,
        target_version: str | None = None,
        values: Mapping[str, Any] | None = None,
        active_dependent_cr_count: int = 0,
        allow_compatible_rollback: bool = False,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Execute a digest-pinned managed add-on lifecycle action (`preview|enable|upgrade|rollback|disable`)."""
        from fwdi.workspace_ops import resolve_managed_addon_id, validate_addon_override_values

        valid_actions = {"preview", "enable", "upgrade", "rollback", "disable"}
        if action not in valid_actions:
            raise ValueError(f"Unsupported add-on action {action!r}; valid: {sorted(valid_actions)}")
        canonical_addon = resolve_managed_addon_id(addon_id)
        sanitized_values = validate_addon_override_values(values)

        body: dict[str, Any] = {
            "values": sanitized_values,
            "activeDependentCrCount": int(active_dependent_cr_count),
            "allowCompatibleRollback": bool(allow_compatible_rollback),
        }
        if target_version:
            body["targetVersion"] = target_version.strip()

        headers: dict[str, str] | None = None
        if action != "preview":
            effective_idem = (
                idempotency_key or ""
            ).strip() or f"addon-{canonical_addon}-{action}-{uuid.uuid4().hex[:12]}"
            headers = {"Idempotency-Key": effective_idem}

        r = await self._grid_client.post(
            f"/v1/clusters/{cluster_id}/addons/{canonical_addon}:{action}",
            json=body,
            headers=headers,
        )
        _raise_for_cluster_control_plane_status(r, feature_name="MANAGED_ADDONS")
        return r.json()

    async def get_cluster_addon_operation(self, cluster_id: str, operation_id: str) -> dict[str, Any]:
        """Poll a managed add-on lifecycle operation receipt."""
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/addons/operations/{operation_id}")
        _raise_for_cluster_control_plane_status(r, feature_name="MANAGED_ADDONS")
        return r.json()

    # --- Forward 2.0 Elastic Yield Partner Supply ---

    async def withdraw_partner_node(self, node_id: str) -> dict[str, Any]:
        """Withdraw and deregister an enrolled Mode 2 partner supply node."""
        encoded_id = _encode_partner_node_id(node_id)
        r = await self._grid_client.delete(f"/v1/exchange/partner-nodes/{encoded_id}")
        r.raise_for_status()
        return r.json() if r.content.strip() else {"id": node_id, "status": "withdrawn"}

    # --- Forward Architect, Agent Studio, Reimaginer, Templates/RoE, Hosted Apps & Vector Maps (`FCLI-20`) ---

    async def get_architect_workspace(self, *, persona_id: str | None = None, demo: bool = False) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if persona_id:
            params["personaId"] = persona_id
        if demo:
            params["demo"] = "true"
        r = await self._grid_client.get("/v1/agents/architect/workspace", params=params or None)
        r.raise_for_status()
        return r.json()

    async def create_architect_plan(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/agents/architect/plan", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def build_architect_app(
        self, spec: Mapping[str, Any], *, idempotency_key: str | None = None
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._grid_client.post("/v1/agents/architect/build", json=dict(spec), headers=headers)
        r.raise_for_status()
        return r.json()

    async def get_architect_admin_insights(self, *, demo: bool = False) -> dict[str, Any]:
        params = {"demo": "true"} if demo else None
        r = await self._grid_client.get("/v1/agents/architect/admin/insights", params=params)
        r.raise_for_status()
        return r.json()

    async def get_studio_workspace(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/agents/studio/workspace")
        r.raise_for_status()
        return r.json()

    async def list_studio_connectors(self) -> list[dict[str, Any]]:
        r = await self._grid_client.get("/v1/agents/studio/connectors")
        r.raise_for_status()
        data = r.json()
        return data if isinstance(data, list) else list(data.get("connectors") or [])

    async def connect_studio_connector(
        self,
        provider_id: str,
        *,
        scopes: list[str] | None = None,
        redirect_uri: str | None = None,
        broker_tier: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {}
        if scopes is not None:
            body["scopes"] = scopes
        if redirect_uri:
            body["redirectUri"] = redirect_uri
        if broker_tier:
            body["brokerTier"] = broker_tier
        r = await self._grid_client.post(f"/v1/agents/studio/connectors/{provider_id}:connect", json=body)
        r.raise_for_status()
        return r.json()

    async def complete_studio_connector(self, connection_id: str, *, state: str) -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/agents/studio/connectors/{connection_id}:complete", json={"state": state}
        )
        r.raise_for_status()
        return r.json()

    async def disconnect_studio_connector(self, connection_id: str) -> dict[str, Any]:
        r = await self._grid_client.delete(f"/v1/agents/studio/connectors/{connection_id}")
        r.raise_for_status()
        return r.json()

    async def generate_studio_flow(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/agents/studio/flows:generate", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def save_studio_flow(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/agents/studio/flows", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def validate_studio_flow(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/agents/studio/flows:validate", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def publish_studio_flow(
        self, flow_id: str, *, simulation_run_id: str, release_notes: str | None = None
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"simulationRunId": simulation_run_id}
        if release_notes:
            body["releaseNotes"] = release_notes
        r = await self._grid_client.post(f"/v1/agents/studio/flows/{flow_id}:publish", json=body)
        r.raise_for_status()
        return r.json()

    async def get_studio_flow_version(self, flow_id: str, version: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/agents/studio/flows/{flow_id}/versions/{version}")
        r.raise_for_status()
        return r.json()

    async def update_studio_guardrail_policy(
        self,
        *,
        name: str = "enterprise_default_policy",
        apply_on: str = "input_and_output",
        enabled_guardrails: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        body = {"name": name, "applyOn": apply_on, "enabledGuardrails": dict(enabled_guardrails or {})}
        r = await self._grid_client.put("/v1/agents/studio/guardrails/policy", json=body)
        r.raise_for_status()
        return r.json()

    async def test_studio_guardrails(
        self,
        sample_text: str,
        *,
        policy: Mapping[str, Any] | None = None,
        tool_action: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"sampleText": sample_text}
        if policy is not None:
            body["policy"] = dict(policy)
        if tool_action is not None:
            body["toolAction"] = dict(tool_action)
        r = await self._grid_client.post("/v1/agents/studio/guardrails:test", json=body)
        r.raise_for_status()
        return r.json()

    async def run_studio_simulation(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/agents/studio/simulations:run", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def harden_studio_simulation(self, simulation_run_id: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/agents/studio/simulations/{simulation_run_id}:harden")
        r.raise_for_status()
        return r.json()

    async def get_reimaginer_workspace(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/agents/reimaginer/workspace")
        r.raise_for_status()
        return r.json()

    async def create_reimaginer_engagement(
        self, spec: Mapping[str, Any], *, idempotency_key: str | None = None
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._grid_client.post("/v1/agents/reimaginer/engagements", json=dict(spec), headers=headers)
        r.raise_for_status()
        return r.json()

    async def sign_off_reimaginer_stage(
        self, engagement_id: str, *, stage_id: str, signer_name: str, notes: str = ""
    ) -> dict[str, Any]:
        body = {"stageId": stage_id, "signerName": signer_name, "notes": notes}
        r = await self._grid_client.post(f"/v1/agents/reimaginer/engagements/{engagement_id}:sign-off", json=body)
        r.raise_for_status()
        return r.json()

    async def get_reimaginer_workbench(self, engagement_id: str) -> dict[str, Any]:
        """Fetch Hybrid Human + Digital FDE Workbench state for a Reimaginer engagement."""
        encoded_id = validate_reimaginer_path_id(engagement_id, field_name="engagement_id")
        r = await self._grid_client.get(f"/v1/fde/reimaginer/engagements/{encoded_id}/workbench")
        r.raise_for_status()
        return r.json()

    async def record_reimaginer_dual_sod_sign_off(
        self,
        engagement_id: str,
        *,
        stage_id: str,
        business_owner_principal: str,
        security_approver_principal: str,
        callback_channel: str = "console",
        callback_message_ref: str | None = None,
        notes: str = "",
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Record named Business Owner + Security Approver Dual-SoD RADAR sign-off."""
        encoded_id = validate_reimaginer_path_id(engagement_id, field_name="engagement_id")
        payload = build_dual_sod_sign_off_payload(
            stage_id=stage_id,
            business_owner_principal=business_owner_principal,
            security_approver_principal=security_approver_principal,
            callback_channel=callback_channel,
            callback_message_ref=callback_message_ref,
            notes=notes,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.post(
            f"/v1/fde/reimaginer/engagements/{encoded_id}:dual-sod-sign-off",
            json=payload,
            headers=headers,
        )
        r.raise_for_status()
        return r.json()

    async def update_reimaginer_shadow_calibration(
        self,
        engagement_id: str,
        *,
        shadow_days_observed: int,
        replayed_cases: int,
        human_agreement_rate: Decimal | int | float | str,
        accepted_outcomes: int,
        total_cost_usd: Decimal | int | float | str,
        min_human_agreement_rate: Decimal | int | float | str = Decimal("0.92"),
        p95_latency_regression_pct: Decimal | int | float | str = Decimal("0.0"),
        ungrounded_schema_refs: int = 0,
        disagreement_clusters: Sequence[Mapping[str, Any]] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Update Shadow-Mode agreement curve, disagreement clusters, and Cost per Accepted Outcome."""
        encoded_id = validate_reimaginer_path_id(engagement_id, field_name="engagement_id")
        payload = build_shadow_calibration_payload(
            shadow_days_observed=shadow_days_observed,
            replayed_cases=replayed_cases,
            human_agreement_rate=human_agreement_rate,
            accepted_outcomes=accepted_outcomes,
            total_cost_usd=total_cost_usd,
            min_human_agreement_rate=min_human_agreement_rate,
            p95_latency_regression_pct=p95_latency_regression_pct,
            ungrounded_schema_refs=ungrounded_schema_refs,
            disagreement_clusters=disagreement_clusters,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.post(
            f"/v1/fde/reimaginer/engagements/{encoded_id}/shadow-calibration",
            json=payload,
            headers=headers,
        )
        r.raise_for_status()
        return r.json()

    async def approve_reimaginer_skill_patch(
        self,
        engagement_id: str,
        cluster_id: str,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Approve a Teach-by-Correcting SKILL.md patch from a Shadow-Mode disagreement cluster."""
        encoded_id = validate_reimaginer_path_id(engagement_id, field_name="engagement_id")
        encoded_cluster = validate_reimaginer_path_id(cluster_id, field_name="cluster_id")
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.post(
            f"/v1/fde/reimaginer/engagements/{encoded_id}/skill-patches/{encoded_cluster}:approve",
            headers=headers,
        )
        r.raise_for_status()
        return r.json()

    async def get_template(self, template_id: str, *, version: str | None = None) -> dict[str, Any]:
        cleaned = template_id.lstrip("/")
        params = {"version": version} if version else None
        r = await self._grid_client.get(f"/v1/templates/{cleaned}", params=params)
        r.raise_for_status()
        return r.json()

    async def publish_template(
        self, spec: Mapping[str, Any], *, visibility: str = "tenant_private", run_eval_gate: bool = True
    ) -> dict[str, Any]:
        r = await self._grid_client.post(
            "/v1/templates",
            json={"spec": dict(spec), "visibility": visibility, "runEvalGate": bool(run_eval_gate)},
        )
        r.raise_for_status()
        return r.json()

    async def instantiate_template(
        self, template_id: str, spec: Mapping[str, Any] | None = None, *, idempotency_key: str | None = None
    ) -> dict[str, Any]:
        cleaned = template_id.lstrip("/")
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._grid_client.post(f"/v1/templates/{cleaned}:instantiate", json=dict(spec or {}), headers=headers)
        r.raise_for_status()
        return r.json()

    async def list_template_installations(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/templates/installations")
        r.raise_for_status()
        return r.json()

    async def get_template_installation(self, installation_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/templates/installations/{installation_id}")
        r.raise_for_status()
        return r.json()

    async def create_hosted_app(self, spec: Mapping[str, Any], *, idempotency_key: str | None = None) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._grid_client.post("/v1/agents/apps", json=dict(spec), headers=headers)
        r.raise_for_status()
        return r.json()

    async def run_hosted_app(
        self,
        slug: str,
        *,
        prompt: str,
        thread_id: str | None = None,
        parameters: Mapping[str, Any] | None = None,
        requested_tool: str | None = None,
        require_approval: bool = False,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "prompt": prompt,
            "parameters": dict(parameters or {}),
            "requireApproval": bool(require_approval),
        }
        if thread_id:
            body["threadId"] = thread_id
        if requested_tool:
            body["requestedTool"] = requested_tool
        r = await self._grid_client.post(f"/v1/agents/apps/{slug}/run", json=body)
        r.raise_for_status()
        return r.json()

    async def create_vector_map_job(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/agents/vector-maps/jobs", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def get_vector_map_job(self, job_id: str, *, source_backend: str | None = None) -> dict[str, Any]:
        params = {"source_backend": source_backend} if source_backend else None
        r = await self._grid_client.get(f"/v1/agents/vector-maps/jobs/{job_id}", params=params)
        r.raise_for_status()
        return r.json()

    async def query_vector_map_point(self, map_id: str, *, query: str, top_k: int = 10) -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/agents/vector-maps/{map_id}/query-point",
            json={"query": query, "top_k": int(top_k)},
        )
        r.raise_for_status()
        return r.json()

    # --- Phase 2 Async: Model Factory Auto-Training, Artifacts & Compute Validation (`FCLI-21`) ---

    async def create_dataset_import_upload_endpoint(
        self,
        *,
        filename: str,
        kind: str,
        content_type: str = "application/octet-stream",
    ) -> dict[str, Any]:
        r = await self._grid_client.post(
            "/v1/training/dataset-imports/upload-endpoint",
            json={"filename": filename, "kind": kind, "contentType": content_type},
        )
        r.raise_for_status()
        return r.json()

    async def preview_dataset_import(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/training/dataset-imports/preview", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def create_dataset_import(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/training/dataset-imports", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def get_dataset_import_preview(self, import_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/dataset-imports/previews/{import_id}")
        r.raise_for_status()
        return r.json()

    async def get_dataset_import(self, import_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/dataset-imports/{import_id}")
        r.raise_for_status()
        return r.json()

    async def create_dataset_generation(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/training/dataset-generations", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def get_dataset_generation(self, generation_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/dataset-generations/{generation_id}")
        r.raise_for_status()
        return r.json()

    async def decide_dataset_generation(
        self,
        generation_id: str,
        *,
        draft_sha256: str,
        decisions: list[Mapping[str, Any]],
    ) -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/training/dataset-generations/{generation_id}/decisions",
            json={"draft_sha256": draft_sha256, "decisions": [dict(d) for d in decisions]},
        )
        r.raise_for_status()
        return r.json()

    async def set_dataset_policy(self, dataset_id: str, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/training/datasets/{dataset_id}/policy", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def get_dataset_policy(self, dataset_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/datasets/{dataset_id}/policy")
        r.raise_for_status()
        return r.json()

    async def get_dataset_card(self, dataset_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/datasets/{dataset_id}/card")
        r.raise_for_status()
        return r.json()

    async def create_generation_run(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/training/generation-runs", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def get_generation_run(self, run_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/generation-runs/{run_id}")
        r.raise_for_status()
        return r.json()

    async def control_generation_run(
        self,
        run_id: str,
        *,
        expected_revision: int,
        action: str,
        preview_sha256: str | None = None,
        reason: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"expected_revision": int(expected_revision), "action": action}
        if preview_sha256:
            payload["preview_sha256"] = preview_sha256
        if reason:
            payload["reason"] = reason
        r = await self._grid_client.post(f"/v1/training/generation-runs/{run_id}/control", json=payload)
        r.raise_for_status()
        return r.json()

    async def publish_generation_run(self, run_id: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/training/generation-runs/{run_id}/publish")
        r.raise_for_status()
        return r.json()

    async def preview_auto_training(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/training/auto/preview", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def create_auto_training_plan(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/training/auto/plans", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def get_auto_training_plan(self, plan_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/auto/plans/{plan_id}")
        r.raise_for_status()
        return r.json()

    async def approve_auto_training_plan(self, plan_id: str, *, notes: str = "") -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/training/auto/plans/{plan_id}/approve", json={"notes": notes})
        r.raise_for_status()
        return r.json()

    async def submit_auto_training_plan(self, plan_id: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/training/auto/plans/{plan_id}/submit")
        r.raise_for_status()
        return r.json()

    async def list_auto_training_trials(self, plan_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/auto/plans/{plan_id}/trials")
        r.raise_for_status()
        return r.json()

    async def control_auto_training_trial(
        self,
        plan_id: str,
        job_id: str,
        *,
        action: str,
        expected_version: str,
    ) -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/training/auto/plans/{plan_id}/trials/{job_id}/control",
            json={"action": action, "expected_version": expected_version},
        )
        r.raise_for_status()
        return r.json()

    async def list_training_artifacts(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/training/artifacts")
        r.raise_for_status()
        return r.json()

    async def get_training_artifact(self, artifact_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/artifacts/{artifact_id}")
        r.raise_for_status()
        return r.json()

    async def promote_training_artifact(
        self,
        artifact_id: str,
        *,
        target_profile: str,
        mode: str = "lora_adapter",
        adapter_name: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "artifactId": artifact_id,
            "targetProfile": target_profile,
            "mode": mode,
        }
        if adapter_name:
            payload["adapterName"] = adapter_name
        r = await self._grid_client.post(f"/v1/training/artifacts/{artifact_id}:promote", json=payload)
        r.raise_for_status()
        return r.json()

    async def promote_training_adapter(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/training/promote-adapter", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def get_training_activation_request(self, request_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/activation-requests/{request_id}")
        r.raise_for_status()
        return r.json()

    async def get_training_scoreboard(self, job_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/jobs/{job_id}/scoreboard")
        r.raise_for_status()
        return r.json()

    async def get_training_reward_curve(self, job_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/training/jobs/{job_id}/reward-curve")
        r.raise_for_status()
        return r.json()

    async def execute_async_rl_step(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/training/async-rl/step", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def export_traces_to_rollouts(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/traces:export-rollouts", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def execute_rl_rollouts(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        """Execute a policy-pinned RL rollout batch (`POST /v1/rl/rollouts`) for an external trainer."""
        r = await self._client.post("/v1/rl/rollouts", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def get_rl_rollout_receipt(self, batch_id: str) -> dict[str, Any]:
        """Retrieve an immutable RL rollout batch receipt (`GET /v1/rl/rollouts/{batch_id}/receipt`)."""
        safe_batch = _encode_rl_path_id(batch_id, field_name="batch_id")
        r = await self._client.get(f"/v1/rl/rollouts/{safe_batch}/receipt")
        r.raise_for_status()
        return r.json()

    async def get_rl_rollout_pool(
        self,
        *,
        model: str | None = None,
        pool_id: str | None = None,
    ) -> dict[str, Any]:
        """Query the configured RL rollout pool status and active policy version (`GET /v1/rl/rollouts/pool`)."""
        params: dict[str, str] = {}
        if model:
            params["model"] = model
        if pool_id:
            params["poolId"] = pool_id
        r = await self._client.get("/v1/rl/rollouts/pool", params=params or None)
        r.raise_for_status()
        return r.json()

    async def sync_rl_policy_revision(self, revision_id: str, spec: Mapping[str, Any]) -> dict[str, Any]:
        """Sync a trained policy revision to the rollout pool (`POST /v1/rl/policy-revisions/{revision_id}/sync`)."""
        safe_rev = _encode_rl_path_id(revision_id, field_name="revision_id")
        r = await self._client.post(f"/v1/rl/policy-revisions/{safe_rev}/sync", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def create_cluster(
        self,
        spec: Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._grid_client.post("/v1/clusters", json=dict(spec), headers=headers)
        r.raise_for_status()
        return r.json()

    async def update_cluster_storage(self, cluster_id: str, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.patch(f"/v1/clusters/{cluster_id}/storage", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def update_cluster_firewall(
        self,
        cluster_id: str,
        *,
        authorized_cidrs: list[str] | None = None,
        public_access_enabled: bool = False,
        security_risk_acknowledged: bool = False,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "publicAccessEnabled": bool(public_access_enabled),
            "securityRiskAcknowledged": bool(security_risk_acknowledged),
        }
        if authorized_cidrs is not None:
            payload["authorizedCidrs"] = list(authorized_cidrs)
        r = await self._grid_client.put(f"/v1/clusters/{cluster_id}/firewall", json=payload)
        r.raise_for_status()
        return r.json()

    async def list_cluster_validation_runs(self, cluster_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/validation-runs")
        r.raise_for_status()
        return r.json()

    async def create_cluster_validation_run(
        self,
        cluster_id: str,
        *,
        customer_reference: str,
        contract_reference: str | None = None,
        supersedes_run_id: str | None = None,
        profile: str = "standard",
        baseline_id: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "customer_reference": customer_reference,
            "profile": profile,
        }
        if contract_reference:
            payload["contract_reference"] = contract_reference
        if supersedes_run_id:
            payload["supersedes_run_id"] = supersedes_run_id
        if baseline_id:
            payload["baseline_id"] = baseline_id
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._grid_client.post(f"/v1/clusters/{cluster_id}/validation-runs", json=payload, headers=headers)
        r.raise_for_status()
        return r.json()

    async def get_cluster_validation_run(self, cluster_id: str, run_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/validation-runs/{run_id}")
        r.raise_for_status()
        return r.json()

    async def export_cluster_validation_run(
        self,
        cluster_id: str,
        run_id: str,
        *,
        export_format: str = "json",
    ) -> bytes:
        r = await self._grid_client.get(
            f"/v1/clusters/{cluster_id}/validation-runs/{run_id}/export",
            params={"format": export_format},
        )
        r.raise_for_status()
        return bytes(r.content)

    async def download_cluster_validation_artifact(self, cluster_id: str, run_id: str, artifact_id: str) -> bytes:
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/validation-runs/{run_id}/artifacts/{artifact_id}")
        r.raise_for_status()
        return bytes(r.content)

    async def handoff_cluster_validation_run(
        self,
        cluster_id: str,
        run_id: str,
        *,
        action: str,
        package_sha256: str,
    ) -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/clusters/{cluster_id}/validation-runs/{run_id}/handoff",
            json={"action": action, "package_sha256": package_sha256},
        )
        r.raise_for_status()
        return r.json()

    async def import_cluster_customer_acceptance(
        self,
        cluster_id: str,
        run_id: str,
        *,
        metadata: Mapping[str, Any],
        artifacts: Mapping[str, str],
    ) -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/clusters/{cluster_id}/validation-runs/{run_id}/customer-acceptance",
            json={"metadata": dict(metadata), "artifacts": dict(artifacts)},
        )
        r.raise_for_status()
        return r.json()

    async def cancel_cluster_validation_run(self, cluster_id: str, run_id: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/clusters/{cluster_id}/validation-runs/{run_id}/cancel")
        r.raise_for_status()
        return r.json()

    async def get_cluster_validation_attestation(self, cluster_id: str, run_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/validation-runs/{run_id}/attestation")
        r.raise_for_status()
        return r.json()

    async def verify_cluster_validation_attestation(
        self, cluster_id: str, run_id: str, envelope: Mapping[str, Any]
    ) -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/clusters/{cluster_id}/validation-runs/{run_id}/attestation/verify",
            json=dict(envelope),
        )
        r.raise_for_status()
        return r.json()

    async def get_cluster_attestation(self, cluster_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/attestation")
        r.raise_for_status()
        return r.json()

    async def get_cluster_health_check_catalog(self, cluster_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/health-checks/catalog")
        r.raise_for_status()
        return r.json()

    async def list_cluster_health_checks(
        self,
        cluster_id: str,
        *,
        limit: int | None = None,
        after: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if limit is not None:
            params["limit"] = limit
        if after:
            params["after"] = after
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/health-checks", params=params or None)
        r.raise_for_status()
        return r.json()

    async def create_cluster_health_check(
        self,
        cluster_id: str,
        *,
        check_type: str,
        profile: str = "standard",
        node_aliases: Sequence[str] | None = None,
        params: Mapping[str, Any] | None = None,
        force: bool = False,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "checkType": check_type,
            "profile": profile,
            "nodeAliases": list(node_aliases) if node_aliases else [],
            "params": dict(params) if params else {},
            "force": force,
        }
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._grid_client.post(f"/v1/clusters/{cluster_id}/health-checks", json=payload, headers=headers)
        r.raise_for_status()
        return r.json()

    async def get_cluster_health_check(self, cluster_id: str, check_run_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/health-checks/{check_run_id}")
        r.raise_for_status()
        return r.json()

    async def get_cluster_health_check_node_output(
        self, cluster_id: str, check_run_id: str, node_alias: str
    ) -> dict[str, Any]:
        r = await self._grid_client.get(
            f"/v1/clusters/{cluster_id}/health-checks/{check_run_id}/nodes/{node_alias}/output"
        )
        r.raise_for_status()
        return r.json()

    async def cancel_cluster_health_check(self, cluster_id: str, check_run_id: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/clusters/{cluster_id}/health-checks/{check_run_id}/cancel")
        r.raise_for_status()
        return r.json()

    async def export_cluster_health_check(
        self, cluster_id: str, check_run_id: str, *, export_format: str = "json"
    ) -> bytes:
        r = await self._grid_client.get(
            f"/v1/clusters/{cluster_id}/health-checks/{check_run_id}/export",
            params={"format": export_format},
        )
        r.raise_for_status()
        return bytes(r.content)

    async def list_benchmark_baselines(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/benchmarks/baselines")
        r.raise_for_status()
        return r.json()

    async def verify_benchmark_report(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/benchmarks/verify", json=dict(payload))
        r.raise_for_status()
        return r.json()

    async def create_benchmark_run(
        self, payload: Mapping[str, Any], *, idempotency_key: str | None = None
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._grid_client.post("/v1/benchmarks/runs", json=dict(payload), headers=headers)
        r.raise_for_status()
        return r.json()

    async def list_benchmark_runs(
        self,
        *,
        cluster_id: str | None = None,
        limit: int | None = None,
        after: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if cluster_id:
            params["cluster_id"] = cluster_id
        if limit is not None:
            params["limit"] = limit
        if after:
            params["after"] = after
        r = await self._grid_client.get("/v1/benchmarks/runs", params=params or None)
        r.raise_for_status()
        return r.json()

    async def get_benchmark_run(self, run_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/benchmarks/runs/{run_id}")
        r.raise_for_status()
        return r.json()

    async def get_benchmark_run_attestation(self, run_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/benchmarks/runs/{run_id}/attestation")
        r.raise_for_status()
        return r.json()

    async def verify_benchmark_run_attestation(self, run_id: str, envelope: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/benchmarks/runs/{run_id}/attestation/verify", json=dict(envelope))
        r.raise_for_status()
        return r.json()

    async def list_reservations(
        self,
        *,
        status: str | None = None,
        region: str | None = None,
        accelerator_type: str | None = None,
        limit: int | None = None,
        after: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if status:
            params["status"] = status
        if region:
            params["region"] = region
        if accelerator_type:
            params["accelerator_type"] = accelerator_type
        if limit is not None:
            params["limit"] = limit
        if after:
            params["after"] = after
        r = await self._grid_client.get("/v1/reservations", params=params or None)
        r.raise_for_status()
        return r.json()

    async def get_reservation(self, reservation_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/reservations/{reservation_id}")
        r.raise_for_status()
        return r.json()

    async def check_reservation_capacity(
        self,
        reservation_id: str,
        *,
        gpu_count: int,
        accelerator_type: str | None = None,
        region: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"gpuCount": gpu_count}
        if accelerator_type:
            payload["acceleratorType"] = accelerator_type
        if region:
            payload["region"] = region
        r = await self._grid_client.post(f"/v1/reservations/{reservation_id}/check", json=payload)
        r.raise_for_status()
        return r.json()

    async def get_cluster_upgrade_paths(
        self,
        cluster_id: str,
        *,
        target_kubernetes_track: str | None = None,
        target_kubernetes_version: str | None = None,
        target_vcluster_version: str | None = None,
        disruption_mode: str | None = None,
        allow_multi_hop: bool = True,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"allowMultiHop": str(allow_multi_hop).lower()}
        if target_kubernetes_track:
            params["targetKubernetesTrack"] = target_kubernetes_track
        if target_kubernetes_version:
            params["targetKubernetesVersion"] = target_kubernetes_version
        if target_vcluster_version:
            params["targetVClusterVersion"] = target_vcluster_version
        if disruption_mode:
            params["disruptionMode"] = disruption_mode
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/upgrade-paths", params=params)
        r.raise_for_status()
        return r.json()

    async def submit_cluster_upgrade(
        self,
        cluster_id: str,
        spec: Mapping[str, Any] | None = None,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._grid_client.post(f"/v1/clusters/{cluster_id}/upgrade", json=dict(spec or {}), headers=headers)
        r.raise_for_status()
        return r.json()

    async def get_cluster_upgrade_operation(self, cluster_id: str, operation_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/upgrade/operations/{operation_id}")
        r.raise_for_status()
        return r.json()

    async def rollback_cluster_upgrade(self, cluster_id: str, upgrade_id: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/clusters/{cluster_id}/upgrade/{upgrade_id}/rollback")
        r.raise_for_status()
        return r.json()

    # --- Cluster GPU Hardware Fault Incident Ledger & Remediation Policy (DAC-23/25 / ENG-9379) ---

    async def list_hardware_faults(
        self,
        cluster_id: str,
        *,
        status: str | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        """List GPU hardware fault incidents for a Dedicated AI Cluster."""
        encoded_cluster_id = validate_hardware_fault_cluster_id(cluster_id)
        params = build_list_hardware_faults_params(status=status, limit=limit)
        r = await self._grid_client.get(f"/v1/clusters/{encoded_cluster_id}/hardware-faults", params=params)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_HARDWARE_FAULTS")
        return r.json()

    async def approve_hardware_fault_drain(
        self,
        cluster_id: str,
        incident_id: str,
        *,
        boot_id: str,
        reason: str = "",
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Record Level-2 customer drain approval for a GPU hardware fault incident."""
        encoded_cluster_id = validate_hardware_fault_cluster_id(cluster_id)
        encoded_incident_id = validate_hardware_fault_incident_id(incident_id)
        payload = build_approve_drain_payload(boot_id=boot_id, reason=reason)
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.post(
            f"/v1/clusters/{encoded_cluster_id}/hardware-faults/{encoded_incident_id}/approve-drain",
            json=payload,
            headers=headers,
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_HARDWARE_FAULTS")
        return r.json()

    async def get_remediation_policy(self, cluster_id: str) -> dict[str, Any]:
        """Fetch the active automated hardware-fault remediation policy for a cluster."""
        encoded_cluster_id = validate_hardware_fault_cluster_id(cluster_id)
        r = await self._grid_client.get(f"/v1/clusters/{encoded_cluster_id}/remediation-policy")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_REMEDIATION_POLICY")
        return r.json()

    async def update_remediation_policy(
        self,
        cluster_id: str,
        *,
        mode: Literal["notify_only", "quarantine_and_idle_reboot"],
        fleet_circuit_breaker_pct: float = 20.0,
        repeat_fault_window_hours: int = 72,
        repeat_fault_max_count: int = 2,
        idle_grace_seconds: int = 60,
        customer_opt_in_receipt_id: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Update the automated hardware-fault remediation policy for a cluster."""
        encoded_cluster_id, payload = build_remediation_policy_payload(
            cluster_id,
            mode=mode,
            fleet_circuit_breaker_pct=fleet_circuit_breaker_pct,
            repeat_fault_window_hours=repeat_fault_window_hours,
            repeat_fault_max_count=repeat_fault_max_count,
            idle_grace_seconds=idle_grace_seconds,
            customer_opt_in_receipt_id=customer_opt_in_receipt_id,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.put(
            f"/v1/clusters/{encoded_cluster_id}/remediation-policy",
            json=payload,
            headers=headers,
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_REMEDIATION_POLICY")
        return r.json()

    # --- Dedicated AI Cluster Day-2 Maintenance & Implementation Pack (FCLI-25 / ENG-9760) ---

    async def set_cluster_ssh_keys(
        self,
        cluster_id: str,
        public_keys: Sequence[str],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Replace the authorized SSH public key set for a Dedicated AI Cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_ssh_keys_payload(public_keys)
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.put(f"/v1/clusters/{encoded_id}/ssh/keys", json=payload, headers=headers)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_SSH_KEYS")
        return r.json()

    async def add_cluster_ssh_key(
        self,
        cluster_id: str,
        public_key: str,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Append one SSH public key to a Dedicated AI Cluster's authorized key set."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_add_ssh_key_payload(public_key)
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.post(f"/v1/clusters/{encoded_id}/ssh/keys", json=payload, headers=headers)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_SSH_KEYS")
        return r.json()

    async def update_cluster_node_access(
        self,
        cluster_id: str,
        *,
        node_remote_access_enabled: bool,
        node_admin_enabled: bool = False,
        node_admin_risk_acknowledged: bool = False,
        authorized_cidrs: Sequence[str] | None = None,
        reimage_workflow_requested: bool = False,
    ) -> dict[str, Any]:
        """Update Dedicated AI Cluster 3-level Node Remote Access posture."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_node_access_payload(
            node_remote_access_enabled=node_remote_access_enabled,
            node_admin_enabled=node_admin_enabled,
            node_admin_risk_acknowledged=node_admin_risk_acknowledged,
            authorized_cidrs=authorized_cidrs,
            reimage_workflow_requested=reimage_workflow_requested,
        )
        r = await self._grid_client.put(f"/v1/clusters/{encoded_id}/node-access", json=payload)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_NODE_ACCESS")
        return r.json()

    async def complete_cluster_node_access_reimage(
        self,
        cluster_id: str,
        *,
        workflow_id: str,
        hardware_erase_evidence: Mapping[str, Any],
        provider_reimage_evidence: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Complete a Level-2 Node Admin reimage downgrade with hardware scrub & provider evidence."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_node_access_reimage_payload(
            workflow_id=workflow_id,
            hardware_erase_evidence=hardware_erase_evidence,
            provider_reimage_evidence=provider_reimage_evidence,
        )
        r = await self._grid_client.post(f"/v1/clusters/{encoded_id}/node-access/reimage-complete", json=payload)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_NODE_ACCESS")
        return r.json()

    async def list_cluster_private_links(self, cluster_id: str) -> dict[str, Any]:
        """List AWS PrivateLink / GCP PSC / cross-cloud VPN endpoints attached to a cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        r = await self._grid_client.get(f"/v1/clusters/{encoded_id}/private-links")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_PRIVATE_LINKS")
        return r.json()

    async def create_cluster_private_link(
        self,
        cluster_id: str,
        *,
        connectivity_type: str = "aws_privatelink",
        customer_cloud_account_id: str,
        customer_vpc_or_network: str,
        customer_region: str = "us-east-1",
        allowed_principals: Sequence[str] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Provision a PrivateLink / PSC / cross-cloud VPN endpoint for a Dedicated AI Cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_private_link_payload(
            connectivity_type=connectivity_type,
            customer_cloud_account_id=customer_cloud_account_id,
            customer_vpc_or_network=customer_vpc_or_network,
            customer_region=customer_region,
            allowed_principals=allowed_principals,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.post(f"/v1/clusters/{encoded_id}/private-links", json=payload, headers=headers)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_PRIVATE_LINKS")
        return r.json()

    async def verify_cluster_private_link(self, cluster_id: str, link_id: str) -> dict[str, Any]:
        """Verify PrivateLink / PSC connectivity for a cluster endpoint."""
        encoded_id = validate_cluster_id(cluster_id)
        encoded_link = validate_cluster_resource_id(link_id, field_name="link_id")
        r = await self._grid_client.post(f"/v1/clusters/{encoded_id}/private-links/{encoded_link}/verify")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_PRIVATE_LINKS")
        return r.json()

    async def delete_cluster_private_link(self, cluster_id: str, link_id: str) -> dict[str, Any]:
        """Delete a PrivateLink / PSC endpoint from a cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        encoded_link = validate_cluster_resource_id(link_id, field_name="link_id")
        r = await self._grid_client.delete(f"/v1/clusters/{encoded_id}/private-links/{encoded_link}")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_PRIVATE_LINKS")
        return r.json() if r.content else {"id": link_id, "clusterId": cluster_id, "deleted": True}

    async def list_cluster_s3_mounts(self, cluster_id: str) -> dict[str, Any]:
        """List external S3 / GCS / R2 / MinIO / Wasabi bucket mounts configured for a cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        r = await self._grid_client.get(f"/v1/clusters/{encoded_id}/storage/s3-mounts")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_S3_MOUNTS")
        return r.json()

    async def create_cluster_s3_mount(
        self,
        cluster_id: str,
        *,
        mount_name: str,
        bucket_name: str,
        provider_type: str = "aws_s3",
        region: str = "us-east-1",
        endpoint_url: str | None = None,
        prefix: str = "",
        read_only: bool = True,
        auth_mode: str = "aws_iam_role_sts",
        iam_role_arn: str | None = None,
        kms_secret_ref: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Create an external object-storage bucket mount for a Dedicated AI Cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_s3_mount_payload(
            mount_name=mount_name,
            bucket_name=bucket_name,
            provider_type=provider_type,
            region=region,
            endpoint_url=endpoint_url,
            prefix=prefix,
            read_only=read_only,
            auth_mode=auth_mode,
            iam_role_arn=iam_role_arn,
            kms_secret_ref=kms_secret_ref,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.post(f"/v1/clusters/{encoded_id}/storage/s3-mounts", json=payload, headers=headers)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_S3_MOUNTS")
        return r.json()

    async def verify_cluster_s3_mount(self, cluster_id: str, mount_id: str) -> dict[str, Any]:
        """Verify access and connectivity for an external cluster bucket mount."""
        encoded_id = validate_cluster_id(cluster_id)
        encoded_mount = validate_cluster_resource_id(mount_id, field_name="mount_id")
        r = await self._grid_client.post(f"/v1/clusters/{encoded_id}/storage/s3-mounts/{encoded_mount}/verify")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_S3_MOUNTS")
        return r.json()

    async def delete_cluster_s3_mount(self, cluster_id: str, mount_id: str) -> dict[str, Any]:
        """Remove an external object-storage bucket mount from a cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        encoded_mount = validate_cluster_resource_id(mount_id, field_name="mount_id")
        r = await self._grid_client.delete(f"/v1/clusters/{encoded_id}/storage/s3-mounts/{encoded_mount}")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_S3_MOUNTS")
        return r.json() if r.content else {"id": mount_id, "clusterId": cluster_id, "deleted": True}

    async def get_cluster_storage_availability(
        self,
        *,
        region: str = "us-central1",
        accelerator_type: str = "b200",
        tier1_networking_enabled: bool = False,
    ) -> dict[str, Any]:
        """Return live 4-tier AI storage availability and network throughput physics."""
        params = {
            "region": region,
            "acceleratorType": accelerator_type,
            "tier1NetworkingEnabled": str(bool(tier1_networking_enabled)).lower(),
        }
        r = await self._grid_client.get("/v1/clusters/storage-availability", params=params)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_STORAGE")
        return r.json()

    async def resize_cluster_lustre(
        self,
        cluster_id: str,
        *,
        new_capacity_gib: int,
        requested_tier_mbps_per_tib: int | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Perform an online Managed Lustre capacity/throughput resize with contract amendment."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_lustre_resize_payload(
            new_capacity_gib=new_capacity_gib,
            requested_tier_mbps_per_tib=requested_tier_mbps_per_tib,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.post(f"/v1/clusters/{encoded_id}/lustre/resize", json=payload, headers=headers)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_LUSTRE_RESIZE")
        return r.json()

    async def converge_cluster_gpu_nodes(
        self,
        cluster_id: str,
        *,
        disruption_mode: str = "checkpoint_gated_maintenance_window",
        soak_duration_seconds: int = 3600,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Converge deferred physical GPU node pools up to the Plane-1 host Kubernetes version."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_converge_gpu_nodes_payload(
            disruption_mode=disruption_mode,
            soak_duration_seconds=soak_duration_seconds,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.post(
            f"/v1/clusters/{encoded_id}/upgrade/converge-gpu-nodes",
            json=payload,
            headers=headers,
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_GPU_CONVERGENCE")
        return r.json()

    async def assign_cluster_compute_nodes(
        self,
        cluster_id: str,
        spec: Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Assign or scale compute node pools on a Managed AI Cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.post(f"/v1/clusters/{encoded_id}/compute-nodes", json=dict(spec), headers=headers)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_COMPUTE_NODES")
        return r.json()

    async def trigger_cluster_self_heal(
        self,
        cluster_id: str,
        *,
        faulted_unit_id: str | None = None,
        fault_trigger: str = "DCGM_FI_DEV_XID_ERRORS=79",
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Trigger an automated hot-spare self-healing replacement on a cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_self_heal_payload(faulted_unit_id=faulted_unit_id, fault_trigger=fault_trigger)
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.post(f"/v1/clusters/{encoded_id}/self-heal", json=payload, headers=headers)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_SELF_HEAL")
        return r.json()

    async def reconcile_cluster_contract_delivery(
        self,
        cluster_id: str,
        spec: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Run a dry-run SLA / contract-delivery drift reconciliation for a cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        r = await self._grid_client.post(
            f"/v1/clusters/{encoded_id}/contract-delivery/reconcile",
            json=dict(spec) if spec else {},
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_SLA_RECONCILE")
        return r.json()

    async def submit_cluster_remittance_advice(
        self,
        cluster_id: str,
        *,
        bank_wire_reference: str,
        invoice_id: str | None = None,
        remitter_bank_name: str | None = None,
        remitted_amount_usd: float | None = None,
        submitted_by: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Submit bank wire remittance advice to unlock control-plane staging during prepayment verification."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_remittance_advice_payload(
            bank_wire_reference=bank_wire_reference,
            invoice_id=invoice_id,
            remitter_bank_name=remitter_bank_name,
            remitted_amount_usd=remitted_amount_usd,
            submitted_by=submitted_by,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.post(
            f"/v1/clusters/{encoded_id}/prepayment/remittance-advice",
            json=payload,
            headers=headers,
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_REMITTANCE_ADVICE")
        return r.json()

    async def get_cluster_grafana_observability(self, cluster_id: str) -> dict[str, Any]:
        """Fetch Grafana exposure configuration and status for a cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        r = await self._grid_client.get(f"/v1/clusters/{encoded_id}/observability/grafana")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_GRAFANA")
        return r.json()

    async def update_cluster_grafana_observability(
        self,
        cluster_id: str,
        *,
        public_grafana: bool,
    ) -> dict[str, Any]:
        """Enable or disable public Grafana dashboard exposure for a cluster."""
        if not isinstance(public_grafana, bool):
            raise ValueError("INVALID_PUBLIC_GRAFANA: public_grafana must be a boolean.")
        encoded_id = validate_cluster_id(cluster_id)
        r = await self._grid_client.patch(
            f"/v1/clusters/{encoded_id}/observability/grafana",
            json={"publicGrafana": public_grafana},
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_GRAFANA")
        return r.json()

    async def swap_cluster_generation(
        self,
        cluster_id: str,
        *,
        target_accelerator: str,
        target_xpu_count: int | None = None,
        elapsed_hours: int | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Swap cluster hardware generation with contract amendment."""
        encoded_id = validate_cluster_id(cluster_id)
        payload = build_swap_generation_payload(
            target_accelerator=target_accelerator,
            target_xpu_count=target_xpu_count,
            elapsed_hours=elapsed_hours,
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.post(f"/v1/clusters/{encoded_id}/swap-generation", json=payload, headers=headers)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_SWAP_GENERATION")
        return r.json()

    async def get_cluster_manifests(self, cluster_id: str) -> dict[str, Any]:
        """Fetch rendered supercluster infrastructure manifests for a cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        r = await self._grid_client.get(f"/v1/clusters/{encoded_id}/manifests")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_MANIFESTS")
        return r.json()

    async def delete_cluster(self, cluster_id: str) -> dict[str, Any]:
        """Deallocate and decommission a Dedicated AI Cluster (requires org owner/admin)."""
        encoded_id = validate_cluster_id(cluster_id)
        r = await self._grid_client.delete(f"/v1/clusters/{encoded_id}")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_DELETE")
        return r.json() if r.content else {"id": cluster_id, "status": "DEALLOCATED"}

    async def get_cluster_audit_logs_config(self, cluster_id: str) -> dict[str, Any]:
        """Inspect Kubernetes API audit log streaming configuration for a Dedicated AI Cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        r = await self._grid_client.get(f"/v1/clusters/{encoded_id}/audit-logs/config")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.json()

    async def update_cluster_audit_logs_config(
        self,
        cluster_id: str,
        *,
        enabled: bool | None = None,
        policy_profile: Literal["cis_default", "metadata_all", "request_all"] | None = None,
        flush_interval_seconds: int | None = None,
        max_batch_bytes: int | None = None,
        query_ingest_enabled: bool | None = None,
    ) -> dict[str, Any]:
        """Enable/disable audit log streaming or update the cluster Kubernetes audit policy profile."""
        encoded_id = validate_cluster_id(cluster_id)
        payload: dict[str, Any] = {}
        if enabled is not None:
            payload["enabled"] = bool(enabled)
        if policy_profile is not None:
            payload["policyProfile"] = policy_profile
        if flush_interval_seconds is not None:
            payload["flushIntervalSeconds"] = int(flush_interval_seconds)
        if max_batch_bytes is not None:
            payload["maxBatchBytes"] = int(max_batch_bytes)
        if query_ingest_enabled is not None:
            payload["queryIngestEnabled"] = bool(query_ingest_enabled)
        r = await self._grid_client.put(f"/v1/clusters/{encoded_id}/audit-logs/config", json=payload)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.json()

    async def get_cluster_audit_logs_oidc_identity(self, cluster_id: str) -> dict[str, Any]:
        """Fetch cluster OIDC issuer, public-only JWKS (`/openid/v1/jwks`), writer GSA, and WIF setup guide."""
        encoded_id = validate_cluster_id(cluster_id)
        r = await self._grid_client.get(f"/v1/clusters/{encoded_id}/audit-logs/oidc-identity")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.json()

    async def list_cluster_audit_logs_sinks(self, cluster_id: str) -> dict[str, Any]:
        """List configured Kubernetes audit log streaming sinks for a Dedicated AI Cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        r = await self._grid_client.get(f"/v1/clusters/{encoded_id}/audit-logs/sinks")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.json()

    async def create_cluster_audit_logs_sink(
        self,
        cluster_id: str,
        *,
        name: str,
        sink_type: Literal["gcs", "s3", "webhook"],
        bucket: str | None = None,
        prefix: str | None = None,
        auth_mode: Literal["per_cluster_gsa", "customer_wif"] | None = None,
        wif_audience: str | None = None,
        wif_service_account_email: str | None = None,
        region: str | None = None,
        role_arn: str | None = None,
        url: str | None = None,
        secret_ref: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Register a GCS (GSA or customer WIF), S3, or HTTPS webhook audit log streaming sink."""
        encoded_id = validate_cluster_id(cluster_id)
        payload: dict[str, Any] = {"name": name, "sinkType": sink_type}
        if bucket is not None:
            payload["bucket"] = bucket
        if prefix is not None:
            payload["prefix"] = prefix
        if auth_mode is not None:
            payload["authMode"] = auth_mode
        if wif_audience is not None:
            payload["wifAudience"] = wif_audience
        if wif_service_account_email is not None:
            payload["wifServiceAccountEmail"] = wif_service_account_email
        if region is not None:
            payload["region"] = region
        if role_arn is not None:
            payload["roleArn"] = role_arn
        if url is not None:
            payload["url"] = url
        if secret_ref is not None:
            payload["secretRef"] = secret_ref
        idem = (idempotency_key or "").strip() or f"audit-sink-{uuid.uuid4().hex[:16]}"
        r = await self._grid_client.post(
            f"/v1/clusters/{encoded_id}/audit-logs/sinks",
            json=payload,
            headers={"Idempotency-Key": idem},
        )
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.json()

    async def verify_cluster_audit_logs_sink(self, cluster_id: str, sink_id: str) -> dict[str, Any]:
        """Verify IAM, TLS, and SSRF policy checks for a configured cluster audit log sink."""
        encoded_id = validate_cluster_id(cluster_id)
        encoded_sink = validate_cluster_resource_id(sink_id, field_name="sink_id")
        r = await self._grid_client.post(f"/v1/clusters/{encoded_id}/audit-logs/sinks/{encoded_sink}/verify")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.json()

    async def delete_cluster_audit_logs_sink(self, cluster_id: str, sink_id: str) -> dict[str, Any]:
        """Remove a configured Kubernetes audit log streaming sink from a cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        encoded_sink = validate_cluster_resource_id(sink_id, field_name="sink_id")
        r = await self._grid_client.delete(f"/v1/clusters/{encoded_id}/audit-logs/sinks/{encoded_sink}")
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.json()

    async def query_cluster_audit_logs_events(
        self,
        cluster_id: str,
        *,
        verb: str | None = None,
        namespace: str | None = None,
        resource: str | None = None,
        user: str | None = None,
        min_status_code: int | None = None,
        since: str | None = None,
        until: str | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        """Query recent Kubernetes `audit.k8s.io/v1` events for a Dedicated AI Cluster."""
        encoded_id = validate_cluster_id(cluster_id)
        params: dict[str, Any] = {"limit": int(limit), "format": "json"}
        if verb:
            params["verb"] = verb
        if namespace:
            params["namespace"] = namespace
        if resource:
            params["resource"] = resource
        if user:
            params["user"] = user
        if min_status_code is not None:
            params["minStatusCode"] = int(min_status_code)
        if since:
            params["since"] = since
        if until:
            params["until"] = until
        r = await self._grid_client.get(f"/v1/clusters/{encoded_id}/audit-logs/events", params=params)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.json()

    async def export_cluster_audit_logs_events_ndjson(
        self,
        cluster_id: str,
        *,
        verb: str | None = None,
        namespace: str | None = None,
        resource: str | None = None,
        user: str | None = None,
        min_status_code: int | None = None,
        since: str | None = None,
        until: str | None = None,
        limit: int = 100,
    ) -> str:
        """Export recent Kubernetes `audit.k8s.io/v1` events as NDJSON text."""
        encoded_id = validate_cluster_id(cluster_id)
        params: dict[str, Any] = {"limit": int(limit), "format": "ndjson"}
        if verb:
            params["verb"] = verb
        if namespace:
            params["namespace"] = namespace
        if resource:
            params["resource"] = resource
        if user:
            params["user"] = user
        if min_status_code is not None:
            params["minStatusCode"] = int(min_status_code)
        if since:
            params["since"] = since
        if until:
            params["until"] = until
        r = await self._grid_client.get(f"/v1/clusters/{encoded_id}/audit-logs/events", params=params)
        _raise_for_cluster_control_plane_status(r, feature_name="CLUSTER_AUDIT_LOGS")
        return r.text

    # --- Full ForwardClient Async Parity Methods ---

    async def get_agent_catalog(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/agents/catalog")
        r.raise_for_status()
        return r.json()

    async def list_agent_runs(self, *, limit: int = 20) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/agents/runs", params={"limit": limit})
        r.raise_for_status()
        return r.json()

    async def get_agent_run_by_idempotency_key(self, idempotency_key: str) -> dict[str, Any]:
        encoded = urllib.parse.quote(idempotency_key, safe="")
        r = await self._agent_request(
            "GET",
            f"/v1/agent/runs/by-idempotency/{encoded}",
            bff_path=f"/v1/agents/runs/by-idempotency/{encoded}",
        )
        r.raise_for_status()
        return r.json()

    async def cancel_agent_run(self, run_id: str) -> dict[str, Any]:
        encoded = urllib.parse.quote(run_id, safe="")
        r = await self._agent_request(
            "POST",
            f"/v1/agent/runs/{encoded}/cancel",
            bff_path=f"/v1/agents/runs/{encoded}/cancel",
        )
        r.raise_for_status()
        return r.json()

    async def list_mcp_servers(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/agents/mcp-servers")
        r.raise_for_status()
        return r.json()

    async def verify_mcp_server(self, server_id: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/agents/mcp-servers/{server_id}:verify")
        r.raise_for_status()
        return r.json()

    async def disconnect_mcp_server(self, server_id: str) -> dict[str, Any]:
        r = await self._grid_client.delete(f"/v1/agents/mcp-servers/{server_id}")
        r.raise_for_status()
        return r.json()

    async def list_vaults(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/agents/vaults")
        r.raise_for_status()
        return r.json()

    async def get_vault(self, vault_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/agents/vaults/{vault_id}")
        r.raise_for_status()
        return r.json()

    async def list_vault_files(self, vault_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/agents/vaults/{vault_id}/files")
        r.raise_for_status()
        return r.json()

    async def presign_vault_upload(
        self,
        vault_id: str,
        *,
        filename: str,
        content_type: str = "application/octet-stream",
        ttl_seconds: int = 900,
    ) -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/agents/vaults/{vault_id}/presign-upload",
            json={"filename": filename, "contentType": content_type, "ttlSeconds": ttl_seconds},
        )
        r.raise_for_status()
        return r.json()

    async def upload_vault_file(
        self,
        vault_id: str,
        file_path: str | Path,
        *,
        content_type: str = "application/octet-stream",
        max_bytes: int = 50 * 1024 * 1024,
    ) -> dict[str, Any]:
        import base64
        import hashlib

        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"Vault upload file not found: {path}")
        size = path.stat().st_size
        if size > max_bytes:
            raise ValueError(
                f"VAULT_UPLOAD_TOO_LARGE: file {path.name!r} is {size} bytes, "
                f"exceeding bounded limit {max_bytes} bytes."
            )
        content = path.read_bytes()
        sha256_hex = hashlib.sha256(content).hexdigest()
        # Use TUS 1.0.0 creation-with-upload so the server persists the file into vault metadata
        # (visible in `vault files` and removable via `vault delete-file`) without exposing presigned URLs.
        tus_payload = {
            "filename": path.name,
            "contentType": content_type,
            "sizeBytes": len(content),
            "contentBase64": base64.b64encode(content).decode("ascii"),
        }
        try:
            r = await self._grid_client.post(
                f"/v1/agents/vaults/{vault_id}/tus",
                json=tus_payload,
                headers={"Tus-Resumable": "1.0.0"},
            )
            r.raise_for_status()
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code
            raise RuntimeError(
                f"VAULT_UPLOAD_FAILED: vault upload rejected with HTTP {status_code} (details redacted)."
            ) from None
        except httpx.HTTPError as exc:
            raise RuntimeError(f"VAULT_UPLOAD_FAILED: transport error ({type(exc).__name__}).") from None

        data = r.json()
        file_rec = data.get("file") if isinstance(data, dict) else None
        upload_id = str(data.get("uploadId") or "") if isinstance(data, dict) else ""
        if file_rec is None and upload_id and not bool(data.get("completed")):
            # Finalize zero-byte or unfinalized TUS sessions cleanly so vault metadata is persisted.
            try:
                p_resp = await self._grid_client.patch(
                    f"/v1/agents/vaults/{vault_id}/tus/{upload_id}",
                    json={"offset": int(data.get("offset") or 0), "chunkBase64": ""},
                    headers={"Tus-Resumable": "1.0.0", "Upload-Offset": str(int(data.get("offset") or 0))},
                )
                p_resp.raise_for_status()
            except httpx.HTTPStatusError as exc:
                raise RuntimeError(
                    f"VAULT_UPLOAD_FAILED: vault finalization rejected with HTTP {exc.response.status_code} "
                    "(details redacted)."
                ) from None
            except httpx.HTTPError as exc:
                raise RuntimeError(f"VAULT_UPLOAD_FAILED: transport error ({type(exc).__name__}).") from None
            if p_resp.content:
                p_data = p_resp.json()
                if isinstance(p_data, dict):
                    file_rec = p_data.get("file") or file_rec

        file_id = (
            str(file_rec.get("fileId") or file_rec.get("id") or "")
            if isinstance(file_rec, dict)
            else str(r.headers.get("X-Vault-File-Id") or "")
        )
        return {
            "status": "uploaded",
            "vaultId": str(data.get("vaultId") or vault_id) if isinstance(data, dict) else vault_id,
            "uploadId": upload_id,
            "fileId": file_id or None,
            "filename": path.name,
            "objectKey": (file_rec.get("s3Key") or file_rec.get("objectKey")) if isinstance(file_rec, dict) else None,
            "uri": (file_rec.get("s3Uri") or file_rec.get("uri")) if isinstance(file_rec, dict) else None,
            "bytes": len(content),
            "sha256": sha256_hex,
        }

    async def delete_vault_file(self, vault_id: str, file_id: str) -> dict[str, Any]:
        r = await self._grid_client.delete(f"/v1/agents/vaults/{vault_id}/files/{file_id}")
        r.raise_for_status()
        return r.json()

    async def checkpoint_sandbox(self, sandbox_id: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/sandboxes/{sandbox_id}/checkpoint")
        r.raise_for_status()
        return r.json()

    async def upgrade_sandbox_openshell(
        self, sandbox_id: str, *, target_tier: str = "dedicated_openshell_c4a"
    ) -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/sandboxes/{sandbox_id}/upgrade-openshell", json={"targetTier": target_tier}
        )
        r.raise_for_status()
        return r.json()

    async def create_sandbox_network(self, name: str, *, rules: Sequence[dict[str, Any]] = ()) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/sandboxes/networks", json={"name": name, "rules": list(rules)})
        r.raise_for_status()
        return r.json()

    async def create_sandbox_tunnel(
        self,
        sandbox_id: str,
        target_port: int,
        *,
        require_auth: bool = True,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"targetPort": target_port, "requireAuth": require_auth}
        r = await self._grid_client.post(
            f"/v1/sandboxes/{sandbox_id}/tunnels",
            json=body,
        )
        r.raise_for_status()
        return r.json()

    async def create_sandbox_ssh_token(
        self,
        sandbox_id: str,
        *,
        allowed_cidrs: Sequence[str] | None = None,
        public_key: str | None = None,
        ttl_seconds: int = 300,
    ) -> dict[str, Any]:
        """Mint a short-lived SSH certificate and endpoint (`POST /v1/sandboxes/{sandbox_id}/ssh-token`)."""
        from fwdi.compute_pods import _build_ssh_token_payload, validate_pod_resource_id

        sid = validate_pod_resource_id(sandbox_id, field_name="sandbox_id")
        payload = _build_ssh_token_payload(
            allowed_cidrs=allowed_cidrs,
            public_key=public_key,
            ttl_seconds=ttl_seconds,
        )
        r = await self._grid_client.post(f"/v1/sandboxes/{sid}/ssh-token", json=payload)
        r.raise_for_status()
        return r.json()

    async def list_on_demand_skus(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/clusters/on-demand/skus")
        r.raise_for_status()
        return r.json()

    async def list_on_demand_allocations(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/clusters/on-demand")
        r.raise_for_status()
        return r.json()

    async def launch_on_demand(
        self,
        spec: dict[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._grid_client.post("/v1/clusters/on-demand/launch", json=spec, headers=headers)
        r.raise_for_status()
        return r.json()

    async def exec_on_demand(
        self,
        allocation_id: str,
        command: str,
        *,
        node_index: int = 0,
        timeout_seconds: int = 120,
    ) -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/clusters/on-demand/{allocation_id}/exec",
            json={
                "command": command,
                "nodeIndex": node_index,
                "timeoutSeconds": timeout_seconds,
            },
        )
        r.raise_for_status()
        return r.json()

    async def terminate_on_demand(self, allocation_id: str) -> dict[str, Any]:
        r = await self._grid_client.delete(f"/v1/clusters/on-demand/{allocation_id}")
        r.raise_for_status()
        return r.json()

    async def get_elastic_yield_policy(self, cluster_id: str) -> dict[str, Any]:
        encoded_cluster = validate_cluster_id(cluster_id)
        r = await self._grid_client.get(f"/v1/exchange/elastic-yield/clusters/{encoded_cluster}")
        r.raise_for_status()
        return r.json()

    async def update_elastic_yield_policy(
        self,
        cluster_id: str,
        spec: Mapping[str, Any] | UpdateElasticYieldPolicyRequest,
    ) -> dict[str, Any]:
        encoded_cluster = validate_cluster_id(cluster_id)
        payload = (
            spec.model_dump(by_alias=True, exclude_none=True)
            if isinstance(spec, UpdateElasticYieldPolicyRequest)
            else dict(spec)
        )
        r = await self._grid_client.put(f"/v1/exchange/elastic-yield/clusters/{encoded_cluster}", json=payload)
        r.raise_for_status()
        return r.json()

    async def reclaim_elastic_yield_cluster(
        self,
        cluster_id: str,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        encoded_cluster = validate_cluster_id(cluster_id)
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.post(
            f"/v1/exchange/elastic-yield/clusters/{encoded_cluster}/reclaim",
            headers=headers,
        )
        r.raise_for_status()
        return r.json()

    async def list_elastic_yield_scheduled_windows(self, cluster_id: str) -> dict[str, Any]:
        """List Mode 1B scheduled idle lending windows for a Dedicated AI Cluster."""
        encoded_cluster = validate_cluster_id(cluster_id)
        r = await self._grid_client.get(f"/v1/exchange/elastic-yield/clusters/{encoded_cluster}/windows")
        r.raise_for_status()
        return r.json()

    async def create_elastic_yield_scheduled_window(
        self,
        cluster_id: str,
        spec: Mapping[str, Any] | CreateScheduledIdleWindowRequest,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Schedule a Mode 1B fixed idle lending window on a Dedicated AI Cluster."""
        encoded_cluster = validate_cluster_id(cluster_id)
        payload = (
            spec.model_dump(by_alias=True, exclude_none=True)
            if isinstance(spec, CreateScheduledIdleWindowRequest)
            else dict(spec)
        )
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.post(
            f"/v1/exchange/elastic-yield/clusters/{encoded_cluster}/windows",
            json=payload,
            headers=headers,
        )
        r.raise_for_status()
        return r.json()

    async def cancel_elastic_yield_scheduled_window(
        self,
        cluster_id: str,
        window_id: str,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Cancel a Mode 1B scheduled idle lending window on a Dedicated AI Cluster."""
        encoded_cluster = validate_cluster_id(cluster_id)
        encoded_window = validate_cluster_resource_id(window_id, field_name="window_id")
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.delete(
            f"/v1/exchange/elastic-yield/clusters/{encoded_cluster}/windows/{encoded_window}",
            headers=headers,
        )
        r.raise_for_status()
        return r.json()

    async def trigger_elastic_yield_cluster_kill_switch(
        self,
        cluster_id: str,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Trigger the one-click Elastic Yield kill switch for a Dedicated AI Cluster."""
        encoded_cluster = validate_cluster_id(cluster_id)
        headers = {"Idempotency-Key": idempotency_key.strip()} if idempotency_key and idempotency_key.strip() else None
        r = await self._grid_client.post(
            f"/v1/exchange/elastic-yield/clusters/{encoded_cluster}/kill-switch",
            headers=headers,
        )
        r.raise_for_status()
        return r.json()

    async def list_partner_nodes(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/exchange/partner-nodes")
        r.raise_for_status()
        return r.json()

    async def enroll_partner_node(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/exchange/partner-nodes", json=spec)
        r.raise_for_status()
        return r.json()

    async def certify_partner_node(self, node_id: str, spec: dict[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/exchange/partner-nodes/{node_id}/certify", json=spec)
        r.raise_for_status()
        return r.json()

    async def heartbeat_partner_node(self, node_id: str, spec: dict[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/exchange/partner-nodes/{node_id}/heartbeat", json=spec)
        r.raise_for_status()
        return r.json()

    async def get_usage_summary(
        self,
        *,
        from_ts: str | None = None,
        to_ts: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, str] = {}
        if from_ts:
            params["from"] = from_ts
        if to_ts:
            params["to"] = to_ts
        r = await self._grid_client.get("/v1/usage", params=params or None)
        r.raise_for_status()
        return r.json()

    async def get_usage_alerts(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/usage/alerts")
        r.raise_for_status()
        return r.json()

    async def list_clusters(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/clusters")
        r.raise_for_status()
        return r.json()

    async def get_cluster(self, cluster_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}")
        r.raise_for_status()
        return r.json()

    async def get_cluster_kubeconfig(
        self,
        cluster_id: str,
        *,
        auth_mode: str = "workos_oidc",
    ) -> dict[str, Any]:
        api_auth_mode = "token" if auth_mode == "bearer" else auth_mode
        params = {"authMode": api_auth_mode} if api_auth_mode else None
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/kubeconfig", params=params)
        r.raise_for_status()
        return r.json()

    async def get_cluster_ssh(self, cluster_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/ssh")
        r.raise_for_status()
        return r.json()

    async def quote_cluster(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/clusters/quote", json=spec)
        r.raise_for_status()
        return r.json()

    async def scheduler_quote(
        self,
        *,
        sku_id: str,
        workload_kind: str = "sandboxes",
        units_requested: int = 1,
        gpus_per_unit: int | None = None,
        vcpus_per_unit: int | None = None,
        zone: str = "global",
        regions: list[str] | tuple[str, ...] | None = None,
        zone_pin: str | None = None,
        cloud: str = "any",
        objective: str = "lowest_cost_to_finish",
        estimated_runtime_hours: float = 1.0,
        completion_deadline_hours: float | None = None,
        max_attempts: int = 3,
        max_hourly_price_usd: str | float | None = None,
        max_rtt_ms: float | None = None,
        allow_spot: bool = True,
        sovereign_p0b: bool = False,
        explain: bool = True,
    ) -> dict[str, Any]:
        """Request a multi-cloud placement quote (`POST /v1/scheduler/quote`) without reserving capacity."""
        placement: dict[str, Any] = {
            "zone": zone,
            "cloud": cloud,
        }
        if regions:
            placement["regions"] = list(regions)
        if zone_pin:
            placement["zone_pin"] = zone_pin
        payload: dict[str, Any] = {
            "sku_id": sku_id,
            "workload_kind": workload_kind,
            "units_requested": units_requested,
            "objective": objective,
            "estimated_runtime_hours": estimated_runtime_hours,
            "max_attempts": max_attempts,
            "allow_spot": allow_spot,
            "sovereign_p0b": sovereign_p0b,
            "explain": explain,
            "placement": placement,
        }
        if gpus_per_unit is not None:
            payload["gpus_per_unit"] = gpus_per_unit
        if vcpus_per_unit is not None:
            payload["vcpus_per_unit"] = vcpus_per_unit
        if completion_deadline_hours is not None:
            payload["completion_deadline_hours"] = completion_deadline_hours
        if max_hourly_price_usd is not None:
            payload["max_hourly_price_usd"] = str(max_hourly_price_usd)
        if max_rtt_ms is not None:
            payload["max_rtt_ms"] = max_rtt_ms
        r = await self._grid_client.post("/v1/scheduler/quote", json=payload)
        r.raise_for_status()
        return r.json()

    async def compute_availability(
        self,
        *,
        sku_id: str,
        zone: str = "global",
        regions: list[str] | tuple[str, ...] | None = None,
        cloud: str = "any",
        objective: str = "lowest_cost_to_finish",
        workload_kind: str = "sandboxes",
        units_requested: int = 1,
        gpus_per_unit: int | None = None,
        vcpus_per_unit: int | None = None,
        allow_spot: bool = True,
        sovereign_p0b: bool = False,
        max_rtt_ms: float | None = None,
    ) -> dict[str, Any]:
        """Inspect multi-cloud compute availability (`GET /v1/compute/availability`) without reserving capacity."""
        params: dict[str, Any] = {
            "sku_id": sku_id,
            "placement_zone": zone,
            "cloud": cloud,
            "objective": objective,
            "workload_kind": workload_kind,
            "units_requested": units_requested,
            "allow_spot": allow_spot,
            "sovereign_p0b": sovereign_p0b,
        }
        if regions:
            params["regions"] = ",".join(regions)
        if gpus_per_unit is not None:
            params["gpus_per_unit"] = gpus_per_unit
        if vcpus_per_unit is not None:
            params["vcpus_per_unit"] = vcpus_per_unit
        if max_rtt_ms is not None:
            params["max_rtt_ms"] = max_rtt_ms
        r = await self._grid_client.get("/v1/compute/availability", params=params)
        r.raise_for_status()
        return r.json()

    async def get_cluster_logs(self, cluster_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/logs")
        r.raise_for_status()
        return r.json()

    async def get_cluster_vcluster(self, cluster_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/vcluster")
        r.raise_for_status()
        return r.json()

    async def get_cluster_provisioning_status(self, cluster_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/provisioning-status")
        r.raise_for_status()
        return r.json()

    async def upload_file(self, filename: str, content: bytes, *, purpose: str = "batch") -> dict[str, Any]:
        r = await self._grid_client.post(
            "/v1/files",
            files={"file": (filename, content)},
            data={"purpose": purpose},
        )
        r.raise_for_status()
        return r.json()

    async def list_files(self, *, purpose: str | None = None) -> dict[str, Any]:
        params = {"purpose": purpose} if purpose else None
        r = await self._grid_client.get("/v1/files", params=params)
        r.raise_for_status()
        return r.json()

    async def get_file(self, file_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/files/{file_id}")
        r.raise_for_status()
        return r.json()

    async def download_file_bytes(self, file_id: str) -> bytes:
        r = await self._grid_client.get(f"/v1/files/{file_id}/content")
        r.raise_for_status()
        return bytes(r.content)

    async def delete_file(self, file_id: str) -> dict[str, Any]:
        r = await self._grid_client.delete(f"/v1/files/{file_id}")
        r.raise_for_status()
        return r.json()

    async def create_batch(
        self,
        *,
        input_file_id: str,
        endpoint: str = "/v1/chat/completions",
        completion_window: str = "24h",
        metadata: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "input_file_id": input_file_id,
            "endpoint": endpoint,
            "completion_window": completion_window,
        }
        if metadata:
            payload["metadata"] = dict(metadata)
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._grid_client.post("/v1/batches", json=payload, headers=headers)
        r.raise_for_status()
        return r.json()

    async def list_batches(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/batches")
        r.raise_for_status()
        return r.json()

    async def get_batch(self, batch_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/batches/{batch_id}")
        r.raise_for_status()
        return r.json()

    async def cancel_batch(self, batch_id: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/batches/{batch_id}/cancel")
        r.raise_for_status()
        return r.json()

    async def reconcile_deployment(self, deployment_id: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/deployments/{deployment_id}/reconcile")
        r.raise_for_status()
        return r.json()

    async def list_sandbox_networks(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/sandboxes/networks")
        r.raise_for_status()
        return r.json()

    async def list_sandbox_tunnels(self, sandbox_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/sandboxes/{sandbox_id}/tunnels")
        r.raise_for_status()
        return r.json()

    async def list_templates(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/templates")
        r.raise_for_status()
        return r.json()

    async def dry_run_template(self, template_id: str, spec: dict[str, Any] | None = None) -> dict[str, Any]:
        cleaned = template_id.lstrip("/")
        r = await self._grid_client.post(f"/v1/templates/{cleaned}:dry-run", json=spec or {})
        r.raise_for_status()
        return r.json()

    async def list_hosted_apps(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/agents/apps")
        r.raise_for_status()
        return r.json()

    async def get_hosted_app(self, slug: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/agents/apps/{slug}")
        r.raise_for_status()
        return r.json()

    async def list_hosted_app_approvals(self, slug: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/agents/apps/{slug}/approvals")
        r.raise_for_status()
        return r.json()

    async def decide_hosted_app_approval(
        self,
        slug: str,
        approval_id: str,
        *,
        decision: str,
        note: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"decision": decision}
        if note is not None:
            body["notes"] = note
        r = await self._grid_client.post(f"/v1/agents/apps/{slug}/approvals/{approval_id}/decide", json=body)
        r.raise_for_status()
        return r.json()

    async def list_keys(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/keys")
        r.raise_for_status()
        return r.json()

    async def create_key(
        self,
        name: str,
        *,
        purpose: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        valid_purposes = {"inference", "agent", "agent_run", "agent_read", "reimaginer_approve"}
        if purpose is not None and purpose not in valid_purposes:
            raise ValueError(f"Unsupported key purpose {purpose!r}; valid: {sorted(valid_purposes)}")
        body: dict[str, Any] = {"name": name}
        if purpose is not None:
            body["purpose"] = purpose
        headers = {"Idempotency-Key": idempotency_key} if idempotency_key else None
        r = await self._grid_client.post("/v1/keys", json=body, headers=headers)
        r.raise_for_status()
        return r.json()

    async def revoke_key(self, key_id: str) -> dict[str, Any]:
        r = await self._grid_client.delete(f"/v1/keys/{key_id}")
        r.raise_for_status()
        return r.json() if r.content else {"id": key_id, "status": "revoked"}

    async def get_onboarding_status(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/onboarding/status")
        r.raise_for_status()
        return r.json()

    async def complete_onboarding(self, *, invite_code: str | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {}
        if invite_code is not None:
            body["inviteCode"] = invite_code
        r = await self._grid_client.post("/v1/onboarding/complete", json=body)
        r.raise_for_status()
        return r.json()

    async def get_organization_settings(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/settings/organization")
        r.raise_for_status()
        return r.json()

    async def update_organization_settings(self, *, name: str) -> dict[str, Any]:
        r = await self._grid_client.patch("/v1/settings/organization", json={"name": name})
        r.raise_for_status()
        return r.json()

    async def get_usage_quota(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/usage/quota")
        r.raise_for_status()
        return r.json()

    async def get_run_usage(self, run_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/usage/runs/{run_id}")
        r.raise_for_status()
        return r.json()

    async def export_usage_csv(
        self,
        *,
        from_ts: str | None = None,
        to_ts: str | None = None,
    ) -> str:
        params: dict[str, str] = {"format": "csv"}
        if from_ts:
            params["from"] = from_ts
        if to_ts:
            params["to"] = to_ts
        r = await self._grid_client.get("/v1/usage/export", params=params)
        r.raise_for_status()
        return r.text

    async def check_usage_authorization(
        self,
        *,
        estimated_acu: float = 1.0,
        estimated_credits: int | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"estimatedAcu": float(estimated_acu)}
        if estimated_credits is not None:
            body["estimatedCredits"] = int(estimated_credits)
        r = await self._grid_client.post("/v1/usage/authorization-check", json=body)
        r.raise_for_status()
        return r.json()

    async def get_governance_policy(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/governance/policy")
        r.raise_for_status()
        return r.json()

    async def update_governance_policy(self, policy: dict[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.put("/v1/governance/policy", json=policy)
        r.raise_for_status()
        return r.json()

    async def get_routing_policy(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/policies/routing")
        r.raise_for_status()
        return r.json()

    async def update_routing_policy(self, policy: dict[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.put("/v1/policies/routing", json=policy)
        r.raise_for_status()
        return r.json()

    async def export_audit(self, *, fmt: str = "csv") -> str:
        if fmt not in {"csv", "jsonl"}:
            raise ValueError(f"Unsupported audit export format {fmt!r}; expected 'csv' or 'jsonl'.")
        r = await self._grid_client.get("/v1/audit/export", params={"format": fmt})
        r.raise_for_status()
        return r.text

    async def get_org_audit_logs_config(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/audit/config")
        r.raise_for_status()
        return r.json()

    async def update_org_audit_logs_config(
        self,
        *,
        streaming_enabled: bool | None = None,
        include_categories: list[str] | None = None,
        flush_interval_seconds: int | None = None,
        retention_days: int | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        if streaming_enabled is not None:
            payload["streamingEnabled"] = bool(streaming_enabled)
        if include_categories is not None:
            payload["includeCategories"] = list(include_categories)
        if flush_interval_seconds is not None:
            payload["flushIntervalSeconds"] = int(flush_interval_seconds)
        if retention_days is not None:
            payload["retentionDays"] = int(retention_days)
        r = await self._grid_client.put("/v1/audit/config", json=payload)
        r.raise_for_status()
        return r.json()

    async def list_org_audit_logs_sinks(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/audit/sinks")
        r.raise_for_status()
        return r.json()

    async def create_org_audit_logs_sink(
        self,
        *,
        name: str,
        sink_type: Literal["gcs", "s3", "webhook"],
        bucket: str | None = None,
        prefix: str | None = "org-audit-logs",
        auth_mode: Literal["per_org_gsa", "customer_wif"] | None = None,
        wif_audience: str | None = None,
        wif_service_account_email: str | None = None,
        region: str | None = None,
        role_arn: str | None = None,
        url: str | None = None,
        secret_ref: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"name": name, "sinkType": sink_type}
        if bucket is not None:
            payload["bucket"] = bucket
        if prefix is not None:
            payload["prefix"] = prefix
        if auth_mode is not None:
            payload["authMode"] = auth_mode
        if wif_audience is not None:
            payload["wifAudience"] = wif_audience
        if wif_service_account_email is not None:
            payload["wifServiceAccountEmail"] = wif_service_account_email
        if region is not None:
            payload["region"] = region
        if role_arn is not None:
            payload["roleArn"] = role_arn
        if url is not None:
            payload["url"] = url
        if secret_ref is not None:
            payload["secretRef"] = secret_ref
        idem = (idempotency_key or f"osnk-{uuid.uuid4().hex[:16]}").strip()
        r = await self._grid_client.post("/v1/audit/sinks", json=payload, headers={"Idempotency-Key": idem})
        r.raise_for_status()
        return r.json()

    async def verify_org_audit_logs_sink(self, sink_id: str) -> dict[str, Any]:
        encoded_sink = urllib.parse.quote(sink_id.strip(), safe="")
        r = await self._grid_client.post(f"/v1/audit/sinks/{encoded_sink}/verify")
        r.raise_for_status()
        return r.json()

    async def delete_org_audit_logs_sink(self, sink_id: str) -> dict[str, Any]:
        encoded_sink = urllib.parse.quote(sink_id.strip(), safe="")
        r = await self._grid_client.delete(f"/v1/audit/sinks/{encoded_sink}")
        r.raise_for_status()
        return r.json()

    async def flush_org_audit_logs_sinks(self) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/audit/sinks/flush")
        r.raise_for_status()
        return r.json()

    async def query_org_audit_logs_events(
        self,
        *,
        category: str | None = None,
        service: str | None = None,
        action: str | None = None,
        actor: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        since: str | None = None,
        until: str | None = None,
        cursor: int | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": int(limit), "format": "json"}
        if category:
            params["category"] = category
        if service:
            params["service"] = service
        if action:
            params["action"] = action
        if actor:
            params["actor"] = actor
        if resource_type:
            params["resourceType"] = resource_type
        if resource_id:
            params["resourceId"] = resource_id
        if since:
            params["since"] = since
        if until:
            params["until"] = until
        if cursor is not None:
            params["cursor"] = int(cursor)
        r = await self._grid_client.get("/v1/audit/events", params=params)
        r.raise_for_status()
        return r.json()

    async def export_org_audit_logs_events(
        self,
        *,
        fmt: Literal["ndjson", "csv"] = "ndjson",
        category: str | None = None,
        service: str | None = None,
        action: str | None = None,
        actor: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        since: str | None = None,
        until: str | None = None,
        limit: int = 200,
    ) -> str:
        params: dict[str, Any] = {"limit": int(limit), "format": fmt}
        if category:
            params["category"] = category
        if service:
            params["service"] = service
        if action:
            params["action"] = action
        if actor:
            params["actor"] = actor
        if resource_type:
            params["resourceType"] = resource_type
        if resource_id:
            params["resourceId"] = resource_id
        if since:
            params["since"] = since
        if until:
            params["until"] = until
        r = await self._grid_client.get("/v1/audit/events", params=params)
        r.raise_for_status()
        return r.text

    async def register_quota_webhook(self, url: str) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/webhooks/quota", json={"url": url})
        r.raise_for_status()
        return r.json()

    async def test_quota_webhook(self) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/webhooks/quota/test")
        r.raise_for_status()
        return r.json()

    async def get_cluster_observability(self, cluster_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/observability")
        r.raise_for_status()
        return r.json()

    async def list_cluster_grafana_viewers(self, cluster_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/observability/grafana/viewers")
        r.raise_for_status()
        return r.json()

    async def list_cluster_grafana_members(self, cluster_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/observability/grafana/members")
        r.raise_for_status()
        return r.json()

    async def grant_cluster_grafana_viewer(self, cluster_id: str, viewer_id: str) -> dict[str, Any]:
        r = await self._grid_client.put(f"/v1/clusters/{cluster_id}/observability/grafana/viewers/{viewer_id}")
        r.raise_for_status()
        return r.json() if r.content else {"clusterId": cluster_id, "viewerId": viewer_id, "status": "granted"}

    async def revoke_cluster_grafana_viewer(self, cluster_id: str, viewer_id: str) -> dict[str, Any]:
        r = await self._grid_client.delete(f"/v1/clusters/{cluster_id}/observability/grafana/viewers/{viewer_id}")
        r.raise_for_status()
        return r.json() if r.content else {"clusterId": cluster_id, "viewerId": viewer_id, "status": "revoked"}

    async def wait_cluster_addon_operation(
        self,
        cluster_id: str,
        operation_id: str,
        *,
        poll_interval: float = 2.0,
        timeout: float = 300.0,
        sleep_fn: Callable[[float], Awaitable[None]] | None = None,
    ) -> dict[str, Any]:
        """Asynchronously poll a managed add-on operation until terminal (`succeeded`, `failed`, `preview_ready`)."""
        sleeper = sleep_fn or asyncio.sleep
        deadline = time.monotonic() + max(timeout, 0.0)
        terminal = {"succeeded", "failed", "preview_ready", "completed", "cancelled"}
        while True:
            receipt = await self.get_cluster_addon_operation(cluster_id, operation_id)
            if str(receipt.get("status") or "").strip().lower() in terminal:
                return receipt
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f"Timed out after {timeout:.1f}s waiting for add-on operation '{operation_id}' on '{cluster_id}'."
                )
            await sleeper(max(poll_interval, 0.05))

    async def get_cluster_contract_delivery_snapshot(
        self,
        cluster_id: str,
        *,
        environment: str | None = None,
    ) -> dict[str, Any]:
        params = {"environment": environment} if environment else None
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/contract-delivery/snapshot", params=params)
        r.raise_for_status()
        return r.json()

    async def get_cluster_contract_delivery_reconciliation(
        self,
        cluster_id: str,
        *,
        environment: str | None = None,
    ) -> dict[str, Any]:
        params = {"environment": environment} if environment else None
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/contract-delivery/reconciliation", params=params)
        r.raise_for_status()
        return r.json()

    async def update_cluster_maintenance_policy(self, cluster_id: str, spec: dict[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.put(f"/v1/clusters/{cluster_id}/maintenance-policy", json=spec)
        r.raise_for_status()
        return r.json()

    async def list_exchange_listings(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/exchange/listings")
        r.raise_for_status()
        return r.json()

    async def create_exchange_access_request(self, listing_id: str) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/exchange/access-requests", json={"listingId": listing_id})
        r.raise_for_status()
        return r.json()

    async def list_exchange_access_requests(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/exchange/access-requests")
        r.raise_for_status()
        return r.json()

    async def list_marketplace_servers(self, *, grant_envelope: str | None = None) -> dict[str, Any]:
        headers = {"X-Fwdi-Grant-Envelope": grant_envelope} if grant_envelope else None
        r = await self._grid_client.get("/v1/marketplace/servers", headers=headers)
        r.raise_for_status()
        return r.json()

    async def lease_marketplace_server(
        self,
        server_unit_id: str,
        spec: dict[str, Any],
        *,
        grant_envelope: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers: dict[str, str] = {}
        if grant_envelope:
            headers["X-Fwdi-Grant-Envelope"] = grant_envelope
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        r = await self._grid_client.post(
            f"/v1/marketplace/servers/{server_unit_id}/lease",
            json=spec,
            headers=headers or None,
        )
        r.raise_for_status()
        return r.json()

    async def request_aws_grant(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/aws-connections/grants", json=spec)
        r.raise_for_status()
        return r.json()

    async def get_aws_grant(self, connection_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/aws-connections/{connection_id}/grant")
        r.raise_for_status()
        return r.json()

    async def download_aws_grant_template(self, connection_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/aws-connections/{connection_id}/grant/template")
        r.raise_for_status()
        return r.json()

    async def register_aws_grant(self, connection_id: str, *, role_arn: str) -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/aws-connections/{connection_id}/grant/register",
            json={"roleArn": role_arn},
        )
        r.raise_for_status()
        return r.json()

    async def create_reseller_sub_org(
        self,
        spec: dict[str, Any],
        *,
        grant_envelope: str | None = None,
        child_delegation_envelope: str | None = None,
    ) -> dict[str, Any]:
        headers: dict[str, str] = {}
        if grant_envelope:
            headers["X-Fwdi-Grant-Envelope"] = grant_envelope
        if child_delegation_envelope:
            headers["X-Fwdi-Child-Delegation-Envelope"] = child_delegation_envelope
        r = await self._grid_client.post("/v1/reseller/sub-organizations", json=spec, headers=headers or None)
        r.raise_for_status()
        return r.json()

    async def list_reseller_allocations(self, *, grant_envelope: str | None = None) -> dict[str, Any]:
        headers = {"X-Fwdi-Grant-Envelope": grant_envelope} if grant_envelope else None
        r = await self._grid_client.get("/v1/reseller/allocations", headers=headers)
        r.raise_for_status()
        return r.json()

    async def create_reseller_allocation(
        self,
        child_org_id: str,
        spec: dict[str, Any],
        *,
        grant_envelope: str | None = None,
        child_delegation_envelope: str | None = None,
    ) -> dict[str, Any]:
        headers: dict[str, str] = {}
        if grant_envelope:
            headers["X-Fwdi-Grant-Envelope"] = grant_envelope
        if child_delegation_envelope:
            headers["X-Fwdi-Child-Delegation-Envelope"] = child_delegation_envelope
        r = await self._grid_client.post(
            f"/v1/reseller/sub-organizations/{child_org_id}/allocations",
            json=spec,
            headers=headers or None,
        )
        r.raise_for_status()
        return r.json()

    async def suspend_reseller_sub_org(
        self,
        child_org_id: str,
        *,
        reason: str = "reseller_initiated_suspension",
        grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        headers = {"X-Fwdi-Grant-Envelope": grant_envelope} if grant_envelope else None
        r = await self._grid_client.post(
            f"/v1/reseller/sub-organizations/{child_org_id}/suspend",
            json={"reason": reason},
            headers=headers,
        )
        r.raise_for_status()
        return r.json()

    async def list_shared_clusters(self, *, assigned_to_me: bool = False) -> dict[str, Any]:
        params = {"assignedToMe": "true"} if assigned_to_me else None
        r = await self._grid_client.get("/v1/clusters/shared", params=params)
        r.raise_for_status()
        return r.json()

    async def get_cluster_connection_info(
        self,
        cluster_id: str,
        *,
        owner_org_id: str | None = None,
    ) -> dict[str, Any]:
        params = {"ownerOrgId": owner_org_id.strip()} if owner_org_id and owner_org_id.strip() else None
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/connection-info", params=params)
        r.raise_for_status()
        return r.json()

    async def get_cluster_action_authority(self) -> dict[str, Any]:
        r = await self._grid_client.get("/v1/clusters/action-authority")
        r.raise_for_status()
        return r.json()

    async def list_cluster_action_requests(
        self,
        cluster_id: str,
        *,
        status: str | None = None,
    ) -> dict[str, Any]:
        params = {"status": status.strip().upper()} if status and status.strip() else None
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/action-requests", params=params)
        r.raise_for_status()
        return r.json()

    async def get_cluster_action_request(self, cluster_id: str, request_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/action-requests/{request_id}")
        r.raise_for_status()
        return r.json()

    async def create_cluster_action_request(
        self,
        cluster_id: str,
        *,
        action: str,
        summary: str,
        reason: str,
        owner_org_id: str | None = None,
        machine_ids: list[str] | None = None,
        operation_id: str = "",
        requested_window_start: str | None = None,
        requested_window_end: str | None = None,
        expires_at: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "action": action,
            "summary": summary,
            "reason": reason,
            "machineIds": list(machine_ids or []),
            "operationId": operation_id,
        }
        headers: dict[str, str] = {}
        if owner_org_id and owner_org_id.strip():
            body["ownerOrgId"] = owner_org_id.strip()
            headers["X-Fwdi-Act-For-Org"] = owner_org_id.strip()
        if requested_window_start:
            body["requestedWindowStart"] = requested_window_start
        if requested_window_end:
            body["requestedWindowEnd"] = requested_window_end
        if expires_at:
            body["expiresAt"] = expires_at
        r = await self._grid_client.post(
            f"/v1/clusters/{cluster_id}/action-requests",
            json=body,
            headers=headers or None,
        )
        r.raise_for_status()
        return r.json()

    async def decide_cluster_action_request(
        self,
        cluster_id: str,
        request_id: str,
        *,
        decision: str,
        decision_note: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"decision": decision}
        if decision_note:
            body["decisionNote"] = decision_note
        r = await self._grid_client.post(f"/v1/clusters/{cluster_id}/action-requests/{request_id}/decide", json=body)
        r.raise_for_status()
        return r.json()

    async def list_cluster_maintenance_windows(
        self,
        cluster_id: str,
        *,
        include_inactive: bool = False,
    ) -> dict[str, Any]:
        params = {"includeInactive": "true"} if include_inactive else None
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/maintenance-windows", params=params)
        r.raise_for_status()
        return r.json()

    async def create_cluster_maintenance_window(
        self,
        cluster_id: str,
        *,
        approved_org_id: str,
        allowed_actions: list[str],
        starts_at: str,
        ends_at: str,
        allowed_machine_ids: list[str] | None = None,
        reason: str = "",
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "approvedOrgId": approved_org_id,
            "allowedActions": list(allowed_actions),
            "allowedMachineIds": list(allowed_machine_ids or []),
            "startsAt": starts_at,
            "endsAt": ends_at,
            "reason": reason,
        }
        r = await self._grid_client.post(f"/v1/clusters/{cluster_id}/maintenance-windows", json=body)
        r.raise_for_status()
        return r.json()

    async def revoke_cluster_maintenance_window(self, cluster_id: str, window_id: str) -> dict[str, Any]:
        r = await self._grid_client.delete(f"/v1/clusters/{cluster_id}/maintenance-windows/{window_id}")
        r.raise_for_status()
        return r.json()

    async def list_cluster_company_approvals(
        self,
        cluster_id: str,
        *,
        include_inactive: bool = False,
    ) -> dict[str, Any]:
        params = {"includeInactive": "true"} if include_inactive else None
        r = await self._grid_client.get(f"/v1/clusters/{cluster_id}/access/approvals", params=params)
        r.raise_for_status()
        return r.json()

    async def grant_cluster_company_approval(
        self,
        cluster_id: str,
        *,
        approved_org_id: str,
        access_level: str,
        scope_kind: str,
        expires_at: str,
        allowed_namespaces: list[str] | None = None,
        shell_data_access_acknowledged: bool = False,
        allow_service_accounts: bool = False,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "approvedOrgId": approved_org_id,
            "accessLevel": access_level,
            "scopeKind": scope_kind,
            "allowedNamespaces": list(allowed_namespaces or []),
            "expiresAt": expires_at,
            "shellDataAccessAcknowledged": shell_data_access_acknowledged,
            "allowServiceAccounts": allow_service_accounts,
        }
        r = await self._grid_client.post(f"/v1/clusters/{cluster_id}/access/approvals", json=body)
        r.raise_for_status()
        return r.json()

    async def revoke_cluster_company_approval(
        self,
        cluster_id: str,
        approval_id: str,
        *,
        reason: str = "",
    ) -> dict[str, Any]:
        r = await self._grid_client.request(
            "DELETE",
            f"/v1/clusters/{cluster_id}/access/approvals/{approval_id}",
            json={"reason": reason} if reason else None,
        )
        r.raise_for_status()
        return r.json()

    async def assign_cluster_approval_member(
        self,
        cluster_id: str,
        approval_id: str,
        *,
        user_id: str | None = None,
        user_email: str | None = None,
        display_name: str | None = None,
        principal_type: str = "user",
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"principalType": principal_type}
        if user_id:
            body["userId"] = user_id
        if user_email:
            body["userEmail"] = user_email
        if display_name:
            body["displayName"] = display_name
        r = await self._grid_client.post(
            f"/v1/clusters/{cluster_id}/access/approvals/{approval_id}/members",
            json=body,
        )
        r.raise_for_status()
        return r.json()

    async def remove_cluster_approval_member(
        self,
        cluster_id: str,
        approval_id: str,
        member_user_id: str,
    ) -> dict[str, Any]:
        r = await self._grid_client.delete(
            f"/v1/clusters/{cluster_id}/access/approvals/{approval_id}/members/{member_user_id}"
        )
        r.raise_for_status()
        return r.json()

    async def list_reseller_links(self, *, include_inactive: bool = False) -> dict[str, Any]:
        params = {"include_inactive": "true"} if include_inactive else None
        r = await self._grid_client.get("/v1/reseller/links", params=params)
        r.raise_for_status()
        return r.json()

    async def upsert_reseller_link(
        self,
        *,
        client_org_id: str,
        earning_model: str,
        operating_role: str,
        parent_contract_id: str | None = None,
        starts_at: str | None = None,
        ends_at: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "clientOrgId": client_org_id,
            "earningModel": earning_model,
            "operatingRole": operating_role,
        }
        if parent_contract_id:
            body["parentContractId"] = parent_contract_id
        if starts_at:
            body["startsAt"] = starts_at
        if ends_at:
            body["endsAt"] = ends_at
        r = await self._grid_client.post("/v1/reseller/links", json=body)
        r.raise_for_status()
        return r.json()

    async def reconcile_reseller_allocations(self, *, grant_envelope: str | None = None) -> dict[str, Any]:
        headers = {"X-Fwdi-Grant-Envelope": grant_envelope} if grant_envelope else None
        r = await self._grid_client.get("/v1/reseller/allocations/reconcile", headers=headers)
        r.raise_for_status()
        return r.json()

    async def get_reseller_commission_statement(self, *, currency: str | None = None) -> dict[str, Any]:
        params = {"currency": currency} if currency else None
        r = await self._grid_client.get("/v1/reseller/commissions/statement", params=params)
        r.raise_for_status()
        return r.json()

    async def revoke_template_version(self, template_id: str, *, version: str, reason: str) -> dict[str, Any]:
        cleaned = template_id.lstrip("/")
        r = await self._grid_client.post(f"/v1/templates/{cleaned}:revoke", json={"version": version, "reason": reason})
        r.raise_for_status()
        return r.json()

    async def upgrade_template_installation(
        self,
        installation_id: str,
        *,
        target_version: str,
        parameter_overrides: Mapping[str, Any] | None = None,
        guardrail_overrides: Mapping[str, Any] | None = None,
        roe_attestation_id: str | None = None,
        run_eval_gate: bool = True,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "targetVersion": target_version,
            "parameterOverrides": dict(parameter_overrides or {}),
            "runEvalGate": bool(run_eval_gate),
        }
        if guardrail_overrides is not None:
            body["guardrailOverrides"] = dict(guardrail_overrides)
        if roe_attestation_id:
            body["roeAttestationId"] = roe_attestation_id
        r = await self._grid_client.post(f"/v1/templates/installations/{installation_id}:upgrade", json=body)
        r.raise_for_status()
        return r.json()

    async def rollback_template_installation(
        self,
        installation_id: str,
        *,
        reason: str = "operator_requested_rollback",
    ) -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/templates/installations/{installation_id}:rollback",
            json={"reason": reason},
        )
        r.raise_for_status()
        return r.json()

    async def submit_secops_shadow_feedback(self, installation_id: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/templates/installations/{installation_id}/secops-shadow:feedback",
            json=dict(payload),
        )
        r.raise_for_status()
        return r.json()

    async def get_installation_roe(self, installation_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/templates/installations/{installation_id}/roe")
        r.raise_for_status()
        return r.json()

    async def request_installation_roe(self, installation_id: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/templates/installations/{installation_id}/roe:request",
            json=dict(payload),
        )
        r.raise_for_status()
        return r.json()

    async def attest_installation_roe(self, installation_id: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/templates/installations/{installation_id}/roe:attest",
            json=dict(payload),
        )
        r.raise_for_status()
        return r.json()

    async def revoke_installation_roe(self, installation_id: str, *, reason: str) -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/templates/installations/{installation_id}/roe:revoke",
            json={"reason": reason},
        )
        r.raise_for_status()
        return r.json()

    async def request_template_roe(self, template_id: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        cleaned = template_id.lstrip("/")
        r = await self._grid_client.post(f"/v1/templates/{cleaned}:roe-request", json=dict(payload))
        r.raise_for_status()
        return r.json()

    async def attest_template_roe(self, template_id: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        cleaned = template_id.lstrip("/")
        r = await self._grid_client.post(f"/v1/templates/{cleaned}:roe-attest", json=dict(payload))
        r.raise_for_status()
        return r.json()

    async def get_roe_request(self, request_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/templates/roe/requests/{request_id}")
        r.raise_for_status()
        return r.json()

    async def get_roe_attestation(self, attestation_id: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/templates/roe/{attestation_id}")
        r.raise_for_status()
        return r.json()

    async def revoke_roe_attestation(self, attestation_id: str, *, reason: str) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/templates/roe/{attestation_id}:revoke", json={"reason": reason})
        r.raise_for_status()
        return r.json()

    async def list_roe_audit_receipts(
        self,
        attestation_id: str,
        *,
        run_id: str | None = None,
        temporal_workflow_id: str | None = None,
        limit: int = 200,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": limit}
        if run_id:
            params["runId"] = run_id
        if temporal_workflow_id:
            params["temporalWorkflowId"] = temporal_workflow_id
        r = await self._grid_client.get(f"/v1/templates/roe/{attestation_id}/audit-receipts", params=params)
        r.raise_for_status()
        return r.json()

    async def mint_guest_hitl_link(
        self,
        slug: str,
        *,
        approval_id: str,
        ttl_seconds: int = 3600,
        reviewer_email: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"approvalId": approval_id, "ttlSeconds": ttl_seconds}
        if reviewer_email:
            body["reviewerEmail"] = reviewer_email
        r = await self._grid_client.post(f"/v1/agents/apps/{slug}/guest-hitl-links", json=body)
        r.raise_for_status()
        return r.json()

    async def decide_guest_hitl(
        self,
        token: str,
        *,
        decision: str,
        note: str | None = None,
        decided_by: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"decision": decision}
        if note is not None:
            body["notes"] = note
        if decided_by:
            body["decidedBy"] = decided_by
        r = await self._grid_client.post(f"/v1/agents/apps/guest-hitl/{token}/decide", json=body)
        r.raise_for_status()
        return r.json()

    async def list_app_channels(self, slug: str) -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/agents/apps/{slug}/channels")
        r.raise_for_status()
        return r.json()

    async def upsert_app_channel(
        self,
        slug: str,
        *,
        channel_type: str,
        enabled: bool = True,
        config: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        body = {"channelType": channel_type, "enabled": bool(enabled), "config": dict(config or {})}
        r = await self._grid_client.post(f"/v1/agents/apps/{slug}/channels", json=body)
        r.raise_for_status()
        return r.json()

    async def toggle_app_cron_channel(self, slug: str, *, paused: bool) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/agents/apps/{slug}/channels/cron/toggle", json={"paused": bool(paused)})
        r.raise_for_status()
        return r.json()

    async def delete_app_channel(self, slug: str, channel_type: str) -> dict[str, Any]:
        r = await self._grid_client.delete(f"/v1/agents/apps/{slug}/channels/{channel_type}")
        r.raise_for_status()
        return r.json()

    async def get_app_embed_metadata(
        self,
        slug: str,
        *,
        embed_token: str | None = None,
        origin: str | None = None,
    ) -> dict[str, Any]:
        headers: dict[str, str] = {}
        if embed_token:
            headers["X-Forward-Embed-Token"] = embed_token
        if origin:
            headers["Origin"] = origin
        r = await self._grid_client.get(f"/v1/agents/apps/{slug}/embed", headers=headers or None)
        r.raise_for_status()
        return r.json()

    async def run_app_embed(
        self,
        slug: str,
        *,
        prompt: str,
        embed_token: str | None = None,
        origin: str | None = None,
    ) -> dict[str, Any]:
        headers: dict[str, str] = {}
        if embed_token:
            headers["X-Forward-Embed-Token"] = embed_token
        if origin:
            headers["Origin"] = origin
        r = await self._grid_client.post(
            f"/v1/agents/apps/{slug}/embed/run",
            json={"prompt": prompt},
            headers=headers or None,
        )
        r.raise_for_status()
        return r.json()

    async def get_app_embed_run(
        self,
        slug: str,
        run_id: str,
        *,
        embed_token: str | None = None,
        origin: str | None = None,
    ) -> dict[str, Any]:
        headers: dict[str, str] = {}
        if embed_token:
            headers["X-Forward-Embed-Token"] = embed_token
        if origin:
            headers["Origin"] = origin
        r = await self._grid_client.get(f"/v1/agents/apps/{slug}/embed/runs/{run_id}", headers=headers or None)
        r.raise_for_status()
        return r.json()

    async def call_app_mcp(self, slug: str, rpc_payload: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/agents/apps/{slug}/mcp", json=dict(rpc_payload))
        r.raise_for_status()
        return r.json()

    async def list_agent_traces(
        self,
        *,
        artifact_id: str | None = None,
        artifact_kind: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if artifact_id:
            params["artifactId"] = artifact_id
        if artifact_kind:
            params["artifactKind"] = artifact_kind
        r = await self._grid_client.get("/v1/agents/traces", params=params or None)
        r.raise_for_status()
        return r.json()

    async def propose_trace_correction(self, trace_id: str, payload: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/agents/traces/{trace_id}/correct", json=dict(payload))
        r.raise_for_status()
        return r.json()

    async def promote_trace_correction(
        self,
        correction_id: str,
        payload: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/agents/corrections/{correction_id}/promote", json=dict(payload or {}))
        r.raise_for_status()
        return r.json()

    async def list_flow_versions(self, flow_id: str, *, artifact_kind: str | None = None) -> dict[str, Any]:
        params = {"artifactKind": artifact_kind} if artifact_kind else None
        r = await self._grid_client.get(f"/v1/agents/flows/{flow_id}/versions", params=params)
        r.raise_for_status()
        return r.json()

    async def rollback_flow_version(
        self,
        flow_id: str,
        target_version: int,
        *,
        artifact_kind: str | None = None,
    ) -> dict[str, Any]:
        params = {"artifactKind": artifact_kind} if artifact_kind else None
        r = await self._grid_client.post(f"/v1/agents/flows/{flow_id}/rollback/{target_version}", params=params)
        r.raise_for_status()
        return r.json()

    async def get_vector_map_points(self, map_id: str, *, response_format: str = "json") -> dict[str, Any]:
        r = await self._grid_client.get(f"/v1/agents/vector-maps/{map_id}/points", params={"format": response_format})
        r.raise_for_status()
        if response_format == "binary":
            return {"mapId": map_id, "format": "binary", "byteLength": len(r.content)}
        return r.json()

    async def get_dataset_import_preview_evidence(
        self,
        import_id: str,
        name: str,
        *,
        offset: int = 0,
        limit: int = 25,
        uncertain_only: bool = False,
    ) -> dict[str, Any]:
        r = await self._grid_client.get(
            f"/v1/training/dataset-imports/previews/{import_id}/evidence/{name}",
            params={"offset": int(offset), "limit": int(limit), "uncertain_only": str(bool(uncertain_only)).lower()},
        )
        r.raise_for_status()
        return r.json()

    async def review_dataset_import_extraction(
        self,
        import_id: str,
        *,
        accepted_row_ids: list[str],
        note: str,
        accept_rejections: bool = False,
    ) -> dict[str, Any]:
        r = await self._grid_client.post(
            f"/v1/training/dataset-imports/previews/{import_id}/extraction-review",
            json={
                "accepted_row_ids": list(accepted_row_ids),
                "note": note,
                "accept_rejections": bool(accept_rejections),
            },
        )
        r.raise_for_status()
        return r.json()

    async def create_dataset_upload_endpoint(self, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post("/v1/training/datasets:upload-endpoint", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def complete_dataset_upload(self, dataset_id: str, spec: Mapping[str, Any]) -> dict[str, Any]:
        r = await self._grid_client.post(f"/v1/training/datasets/{dataset_id}:complete-upload", json=dict(spec))
        r.raise_for_status()
        return r.json()

    async def render_dataset_samples(
        self,
        dataset_id: str,
        *,
        limit: int = 5,
        base_model: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"limit": int(limit)}
        if base_model:
            params["base_model"] = base_model
        r = await self._grid_client.get(f"/v1/training/datasets/{dataset_id}/render-samples", params=params)
        r.raise_for_status()
        return r.json()

    async def aclose(self) -> None:
        await self._client.aclose()
        await self._grid_client.aclose()

    async def __aenter__(self) -> AsyncForwardClient:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()


FwdiClient = ForwardClient
AsyncFwdiClient = AsyncForwardClient
