"""Official Python SDK for Forward Intelligence (`api.fwdi.ai` and `bff.fwdi.ai`)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import httpx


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


def _normalize_api_base(base_url: str) -> str:
    cleaned = base_url.rstrip("/")
    if cleaned.endswith("/v1"):
        cleaned = cleaned[:-3].rstrip("/")
    return cleaned


def _default_grid_base_url(base_url: str) -> str:
    cleaned = _normalize_api_base(base_url)
    if cleaned == "http://127.0.0.1:8080":
        return "http://127.0.0.1:8090"
    if cleaned in {"https://api.fwdi.ai", "https://api.forwardintelligence.ai"}:
        return "https://bff.fwdi.ai"
    return cleaned


class ForwardClient:
    """Synchronous client for Forward Inference (`api.fwdi.ai`) and Control Plane (`bff.fwdi.ai`)."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8080",
        api_key: str = "dev-key-change-me",
        timeout: float = 600.0,
        *,
        grid_base_url: str | None = None,
        grid_token: str | None = None,
        org_id: str | None = None,
        transport: httpx.BaseTransport | None = None,
        grid_transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = _normalize_api_base(base_url)
        self.grid_base_url = _normalize_api_base(grid_base_url or _default_grid_base_url(self.base_url))
        headers: dict[str, str] = {"Authorization": f"Bearer {api_key}"}
        grid_credential = grid_token if grid_token is not None else api_key
        grid_headers: dict[str, str] = {"Authorization": f"Bearer {grid_credential}"}
        if org_id:
            headers["X-Organization-Id"] = org_id
            headers["X-Forward-Org-Id"] = org_id
            grid_headers["X-Organization-Id"] = org_id
            grid_headers["X-Forward-Org-Id"] = org_id
        self._client = httpx.Client(
            base_url=self.base_url,
            headers=headers,
            timeout=timeout,
            transport=transport,
        )
        self._api_key = api_key
        self._org_id = org_id
        self._grid_client = httpx.Client(
            base_url=self.grid_base_url,
            headers=grid_headers,
            timeout=timeout,
            transport=grid_transport if grid_transport is not None else transport,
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

    def submit_sft_job(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._client.post("/v1/admin/training/sft", json=spec)
        r.raise_for_status()
        return r.json()

    def submit_rl_job(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._client.post("/v1/admin/training/rl", json=spec)
        r.raise_for_status()
        return r.json()

    def submit_agentic_rl_job(self, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._client.post("/v1/admin/training/agentic-rl", json=spec)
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
        r = self._client.post("/v1/agent/estimate", json=payload)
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
        r = self._client.post("/v1/agent/delegate", json=payload, headers=headers)
        r.raise_for_status()
        return r.json()

    def get_agent_run(self, run_id: str) -> dict[str, Any]:
        r = self._client.get(f"/v1/agent/runs/{run_id}")
        r.raise_for_status()
        return r.json()

    def get_agent_receipt(self, run_id: str) -> dict[str, Any]:
        r = self._client.get(f"/v1/agent/runs/{run_id}/receipt")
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
        r = self._client.post(f"/v1/agent/runs/{run_id}/resume", json=body)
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
        r = self._client.get(f"/v1/agent/runs/by-idempotency/{idempotency_key}")
        r.raise_for_status()
        return r.json()

    def cancel_agent_run(self, run_id: str) -> dict[str, Any]:
        r = self._client.post(f"/v1/agent/runs/{run_id}/cancel")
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
        r = self._grid_client.get(f"/v1/exchange/elastic-yield/clusters/{cluster_id}")
        r.raise_for_status()
        return r.json()

    def update_elastic_yield_policy(self, cluster_id: str, spec: dict[str, Any]) -> dict[str, Any]:
        r = self._grid_client.put(f"/v1/exchange/elastic-yield/clusters/{cluster_id}", json=spec)
        r.raise_for_status()
        return r.json()

    def reclaim_elastic_yield_cluster(self, cluster_id: str) -> dict[str, Any]:
        r = self._grid_client.post(f"/v1/exchange/elastic-yield/clusters/{cluster_id}/reclaim")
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

    def close(self) -> None:
        self._client.close()
        self._grid_client.close()

    def __enter__(self) -> ForwardClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


class AsyncForwardClient:
    """Asynchronous client for Forward Intelligence (`https://api.fwdi.ai`)."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8080",
        api_key: str = "dev-key-change-me",
        timeout: float = 600.0,
        *,
        org_id: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = _normalize_api_base(base_url)
        headers: dict[str, str] = {"Authorization": f"Bearer {api_key}"}
        if org_id:
            headers["X-Organization-Id"] = org_id
            headers["X-Forward-Org-Id"] = org_id
        self._api_key = api_key
        self._org_id = org_id
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers=headers,
            timeout=timeout,
            transport=transport,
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

    async def health(self) -> dict[str, str]:
        r = await self._client.get("/health")
        r.raise_for_status()
        return r.json()

    async def list_models(self) -> dict[str, Any]:
        r = await self._client.get("/v1/models")
        r.raise_for_status()
        return r.json()

    async def chat_completions(self, **kwargs: Any) -> dict[str, Any]:
        r = await self._client.post("/v1/chat/completions", json=kwargs)
        r.raise_for_status()
        return r.json()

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
        r = await self._client.post("/v1/agent/estimate", json=payload)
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
        r = await self._client.post("/v1/agent/delegate", json=payload, headers=headers)
        r.raise_for_status()
        return r.json()

    async def get_agent_run(self, run_id: str) -> dict[str, Any]:
        r = await self._client.get(f"/v1/agent/runs/{run_id}")
        r.raise_for_status()
        return r.json()

    async def get_agent_receipt(self, run_id: str) -> dict[str, Any]:
        r = await self._client.get(f"/v1/agent/runs/{run_id}/receipt")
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
        r = await self._client.post(f"/v1/agent/runs/{run_id}/resume", json=body)
        r.raise_for_status()
        return r.json()

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> AsyncForwardClient:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()
