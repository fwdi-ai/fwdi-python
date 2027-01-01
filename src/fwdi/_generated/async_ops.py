"""Generated async SDK operations (626 canonical actions) — DO NOT EDIT BY HAND."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote


class GeneratedAsyncOperationsMixin:
    """Contract-generated operations mixed into ForwardClient / AsyncForwardClient."""

    _client: Any
    _grid_client: Any

    @property
    def _generated_auth_client(self) -> Any:
        owner = self

        class _AuthTransport:
            async def request(
                _self,
                method: str,
                path: str,
                *,
                params: dict[str, Any] | None = None,
                json: dict[str, Any] | None = None,
                headers: dict[str, str] | None = None,
            ) -> Any:
                return await owner._gen_auth_request(method, path, params=params, json=json, headers=headers)

        return _AuthTransport()

    async def _gen_auth_request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """Dispatch an identity/auth-host operation through the configured auth base URL."""
        import httpx

        auth_base = str(getattr(self, "auth_url", None) or "https://auth.fwdi.ai").rstrip("/")
        url = f"{auth_base}{path}"
        req_headers = dict(headers or {})
        token = getattr(self, "_auth_token", None) or getattr(self, "api_key", None)
        if token and "Authorization" not in req_headers:
            req_headers["Authorization"] = f"Bearer {token}"
        async with httpx.AsyncClient(timeout=30.0) as client:
            return await client.request(method, url, params=params, json=json, headers=req_headers)

    async def op_approve_shadow_skill_patch(
        self,
        engagement_id: str,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/fde/reimaginer/engagements/{engagement_id}/skill-patches/{cluster_id}:approve` — Approve Shadow Skill Patch"""
        _enc_engagement_id = quote(str(engagement_id), safe="")
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/fde/reimaginer/engagements/{_enc_engagement_id}/skill-patches/{_enc_cluster_id}:approve",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_attest_installation_roe(
        self,
        installation_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates/installations/{installation_id}/roe:attest` — Attest Installation Roe"""
        _enc_installation_id = quote(str(installation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/templates/installations/{_enc_installation_id}/roe:attest",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_attest_template_roe(
        self,
        template_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates/{template_id}:roe-attest` — Attest Template Roe"""
        _enc_template_id = quote(str(template_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/templates/{_enc_template_id}:roe-attest",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_auto_deploy_agent_from_request(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/auto-deploy` — Auto Deploy Agent From Request"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/auto-deploy", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_build_console_architect_app(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/architect/build` — Build Console Architect App"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/architect/build", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_cancel_agent_run(
        self,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/runs/{run_id}/cancel` — Cancel Agent Run"""
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/agents/runs/{_enc_run_id}/cancel", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_commit_vault_file2(
        self,
        vault_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/vaults/{vault_id}/files:commit` — Commit Vault File"""
        _enc_vault_id = quote(str(vault_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/vaults/{_enc_vault_id}/files:commit",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_compile_console_backoffice_sop_flowchart(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/architect/compile-backoffice-sop` — Compile Console Backoffice Sop Flowchart"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/architect/compile-backoffice-sop", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_complete_console_studio_oauth(
        self,
        connection_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/studio/connectors/{connection_id}:complete` — Complete Console Studio Oauth"""
        _enc_connection_id = quote(str(connection_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/studio/connectors/{_enc_connection_id}:complete",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_configure_agent_flywheel2(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PUT /v1/agents/flywheel` — Configure Agent Flywheel"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PUT", "/v1/agents/flywheel", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_connect_console_studio_oauth(
        self,
        provider_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/studio/connectors/{provider_id}:connect` — Connect Console Studio Oauth"""
        _enc_provider_id = quote(str(provider_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/studio/connectors/{_enc_provider_id}:connect",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_agent_deployment(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/deployments` — Create Agent Deployment"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/deployments", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_agent_mcp_server(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/mcp-servers` — Create Agent Mcp Server"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/mcp-servers", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_agent_vault(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/vaults` — Create Agent Vault"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/vaults", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_agent_vector_map_job(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/vector-maps/jobs` — Create a tenant-isolated 3D Vector Map projection job (local Forward or federated Hive)"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/vector-maps/jobs", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_console_architect_plan(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/architect/plan` — Create Console Architect Plan"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/architect/plan", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_console_reimaginer_engagement(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/reimaginer/engagements` — Create Console Reimaginer Engagement"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/reimaginer/engagements", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_grid_hosted_app(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/apps` — Create Grid Hosted App"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/apps", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_vault_tus_upload(
        self,
        vault_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/vaults/{vault_id}/tus` — Create Vault Tus Upload"""
        _enc_vault_id = quote(str(vault_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/agents/vaults/{_enc_vault_id}/tus", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_decide_grid_approval_inbox_item(
        self,
        approval_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/approvals/{approval_id}/decide` — Decide Grid Approval Inbox Item"""
        _enc_approval_id = quote(str(approval_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/approvals/{_enc_approval_id}/decide",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_decide_grid_hosted_app_approval(
        self,
        slug: str,
        approval_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/apps/{slug}/approvals/{approval_id}/decide` — Decide Grid Hosted App Approval"""
        _enc_slug = quote(str(slug), safe="")
        _enc_approval_id = quote(str(approval_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/apps/{_enc_slug}/approvals/{_enc_approval_id}/decide",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delegate_agent_run(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/delegate` — Delegate Agent Run"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/delegate", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_agent_deployment(
        self,
        deployment_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/agents/deployments/{deployment_id}` — Delete Agent Deployment"""
        _enc_deployment_id = quote(str(deployment_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/agents/deployments/{_enc_deployment_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_agent_mcp_server(
        self,
        server_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/agents/mcp-servers/{server_id}` — Delete Agent Mcp Server"""
        _enc_server_id = quote(str(server_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/agents/mcp-servers/{_enc_server_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_agent_vault(
        self,
        vault_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/agents/vaults/{vault_id}` — Delete Agent Vault"""
        _enc_vault_id = quote(str(vault_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/agents/vaults/{_enc_vault_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_grid_app_channel(
        self,
        slug: str,
        channel_type: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/agents/apps/{slug}/channels/{channel_type}` — Delete Grid App Channel"""
        _enc_slug = quote(str(slug), safe="")
        _enc_channel_type = quote(str(channel_type), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE",
            f"/v1/agents/apps/{_enc_slug}/channels/{_enc_channel_type}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_grid_hosted_app_run(
        self,
        slug: str,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/agents/apps/{slug}/runs/{run_id}` — Delete Grid Hosted App Run"""
        _enc_slug = quote(str(slug), safe="")
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/agents/apps/{_enc_slug}/runs/{_enc_run_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_vault_file(
        self,
        vault_id: str,
        file_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/agents/vaults/{vault_id}/files/{file_id}` — Delete Vault File"""
        _enc_vault_id = quote(str(vault_id), safe="")
        _enc_file_id = quote(str(file_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE",
            f"/v1/agents/vaults/{_enc_vault_id}/files/{_enc_file_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_vault_tus_upload(
        self,
        vault_id: str,
        upload_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/agents/vaults/{vault_id}/tus/{upload_id}` — Delete Vault Tus Upload"""
        _enc_vault_id = quote(str(vault_id), safe="")
        _enc_upload_id = quote(str(upload_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE",
            f"/v1/agents/vaults/{_enc_vault_id}/tus/{_enc_upload_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_deploy_console_architect_app(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/architect/deploy` — Deploy Console Architect App"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/architect/deploy", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_disconnect_console_studio_oauth(
        self,
        connection_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/agents/studio/connectors/{connection_id}` — Disconnect Console Studio Oauth"""
        _enc_connection_id = quote(str(connection_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/agents/studio/connectors/{_enc_connection_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_download_partner_fde_cogs_csv(
        self,
        partner_org_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/fde/partner-fleet/{partner_org_id}/cogs.csv` — Download Partner Fde Cogs Csv"""
        _enc_partner_org_id = quote(str(partner_org_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/fde/partner-fleet/{_enc_partner_org_id}/cogs.csv", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_dry_run_template(
        self,
        template_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates/{template_id}:dry-run` — Dry Run Template"""
        _enc_template_id = quote(str(template_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/templates/{_enc_template_id}:dry-run", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_enroll_partner_fde_client(
        self,
        partner_org_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/fde/partner-fleet/{partner_org_id}/clients` — Enroll Partner Fde Client"""
        _enc_partner_org_id = quote(str(partner_org_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/fde/partner-fleet/{_enc_partner_org_id}/clients",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_estimate_agent_run(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/estimate` — Estimate Agent Run"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/estimate", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_generate_console_studio_flow(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/studio/flows:generate` — Generate Console Studio Flow"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/studio/flows:generate", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_agent_catalog(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/catalog` — Get Agent Catalog"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/agents/catalog", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_agent_deployment2(
        self,
        deployment_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/deployments/{deployment_id}` — Get Agent Deployment"""
        _enc_deployment_id = quote(str(deployment_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/deployments/{_enc_deployment_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_agent_flywheel(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/flywheel` — Get Agent Flywheel"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/agents/flywheel", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_agent_permissions(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/permissions` — Get Agent Permissions"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/agents/permissions", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_agent_run(
        self,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/runs/{run_id}` — Get Agent Run"""
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/runs/{_enc_run_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_agent_run_by_idempotency_key(
        self,
        idempotency_key_param: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/runs/by-idempotency/{idempotency_key}` — Get Agent Run By Idempotency"""
        _enc_idempotency_key_param = quote(str(idempotency_key_param), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/agents/runs/by-idempotency/{_enc_idempotency_key_param}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_agent_run_receipt(
        self,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/runs/{run_id}/receipt` — Get Agent Run Receipt"""
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/runs/{_enc_run_id}/receipt", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_agent_vault(
        self,
        vault_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/vaults/{vault_id}` — Get Agent Vault"""
        _enc_vault_id = quote(str(vault_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/vaults/{_enc_vault_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_agent_vector_map_job(
        self,
        job_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/vector-maps/jobs/{job_id}` — Get status and manifest of a tenant-isolated 3D Vector Map projection job"""
        _enc_job_id = quote(str(job_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/vector-maps/jobs/{_enc_job_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_agent_vector_map_points(
        self,
        map_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/vector-maps/{map_id}/points` — Stream 3D Vector Map points as VMAP v1 binary Float32 or JSON"""
        _enc_map_id = quote(str(map_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/vector-maps/{_enc_map_id}/points", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_architect_workspace(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/architect/workspace` — Get Architect Workspace"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/agents/architect/workspace", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_connector_bundle_artifacts(
        self,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/fde/connector-factory/{run_id}/bundle` — Get Connector Bundle Artifacts"""
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/fde/connector-factory/{_enc_run_id}/bundle", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_console_architect_admin_insights(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/architect/admin/insights` — Get Console Architect Admin Insights"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/agents/architect/admin/insights", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_console_studio_published_version(
        self,
        flow_id: str,
        version: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/studio/flows/{flow_id}/versions/{version}` — Get Console Studio Published Version"""
        _enc_flow_id = quote(str(flow_id), safe="")
        _enc_version = quote(str(version), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/agents/studio/flows/{_enc_flow_id}/versions/{_enc_version}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_grid_hosted_app(
        self,
        slug: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/apps/{slug}` — Get Grid Hosted App"""
        _enc_slug = quote(str(slug), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/apps/{_enc_slug}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_grid_hosted_app_run(
        self,
        slug: str,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/apps/{slug}/runs/{run_id}` — Get Grid Hosted App Run"""
        _enc_slug = quote(str(slug), safe="")
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/apps/{_enc_slug}/runs/{_enc_run_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_hybrid_reimaginer_workbench(
        self,
        engagement_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/fde/reimaginer/engagements/{engagement_id}/workbench` — Get Hybrid Reimaginer Workbench"""
        _enc_engagement_id = quote(str(engagement_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/fde/reimaginer/engagements/{_enc_engagement_id}/workbench",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_installation_roe(
        self,
        installation_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/templates/installations/{installation_id}/roe` — Get Installation Roe"""
        _enc_installation_id = quote(str(installation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/templates/installations/{_enc_installation_id}/roe", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_installation_secops_shadow_readiness(
        self,
        installation_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/templates/installations/{installation_id}/secops-shadow:readiness` — Get Installation Secops Shadow Readiness"""
        _enc_installation_id = quote(str(installation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/templates/installations/{_enc_installation_id}/secops-shadow:readiness",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_marketplace_ga_readiness(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/templates/marketplace/readiness` — Get Marketplace Ga Readiness"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/templates/marketplace/readiness", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_openshell_cluster_telemetry(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/openshell/telemetry` — Get Openshell Cluster Telemetry"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/agents/openshell/telemetry", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_openshell_k8s_bundle(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/openshell/k8s-bundle` — Get Openshell K8S Bundle"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/agents/openshell/k8s-bundle", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_partner_fde_fleet_overview(
        self,
        partner_org_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/fde/partner-fleet/{partner_org_id}/overview` — Get Partner Fde Fleet Overview"""
        _enc_partner_org_id = quote(str(partner_org_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/fde/partner-fleet/{_enc_partner_org_id}/overview", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_reimaginer_workspace(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/reimaginer/workspace` — Get Reimaginer Workspace"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/agents/reimaginer/workspace", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_roe_attestation(
        self,
        attestation_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/templates/roe/{attestation_id}` — Get Roe Attestation"""
        _enc_attestation_id = quote(str(attestation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/templates/roe/{_enc_attestation_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_roe_request(
        self,
        request_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/templates/roe/requests/{request_id}` — Get Roe Request"""
        _enc_request_id = quote(str(request_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/templates/roe/requests/{_enc_request_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_studio_workspace(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/studio/workspace` — Get Studio Workspace"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/agents/studio/workspace", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_template(
        self,
        template_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/templates/{template_id}` — Get Template"""
        _enc_template_id = quote(str(template_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/templates/{_enc_template_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_template_installation(
        self,
        installation_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/templates/installations/{installation_id}` — Get Template Installation"""
        _enc_installation_id = quote(str(installation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/templates/installations/{_enc_installation_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_vault_tus_upload(
        self,
        vault_id: str,
        upload_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/vaults/{vault_id}/tus/{upload_id}` — Get Vault Tus Upload"""
        _enc_vault_id = quote(str(vault_id), safe="")
        _enc_upload_id = quote(str(upload_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/vaults/{_enc_vault_id}/tus/{_enc_upload_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_harden_console_studio_simulation(
        self,
        simulation_run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/studio/simulations/{simulation_run_id}:harden` — Harden Console Studio Simulation"""
        _enc_simulation_run_id = quote(str(simulation_run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/studio/simulations/{_enc_simulation_run_id}:harden",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_instantiate_template(
        self,
        template_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates/{template_id}:instantiate` — Instantiate Template"""
        _enc_template_id = quote(str(template_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/templates/{_enc_template_id}:instantiate",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_invoke_deployed_agent(
        self,
        deployment_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/deployed/{deployment_id}` — Invoke Deployed Agent"""
        _enc_deployment_id = quote(str(deployment_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/agents/deployed/{_enc_deployment_id}", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_issue_vault_temporary_credentials2(
        self,
        vault_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/vaults/{vault_id}:temporary-credentials` — Issue Vault Temporary Credentials"""
        _enc_vault_id = quote(str(vault_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/vaults/{_enc_vault_id}:temporary-credentials",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_agent_deployments(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/deployments` — List Agent Deployments"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/agents/deployments", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_agent_mcp_servers(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/mcp-servers` — List Agent Mcp Servers"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/agents/mcp-servers", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_agent_runs(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/runs` — List Agent Runs"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/agents/runs", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_agent_vaults(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/vaults` — List Agent Vaults"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/agents/vaults", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_console_studio_connectors(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/studio/connectors` — List Console Studio Connectors"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/agents/studio/connectors", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_grid_agent_traces(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/traces` — List Grid Agent Traces"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/agents/traces", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_grid_app_channels(
        self,
        slug: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/apps/{slug}/channels` — List Grid App Channels"""
        _enc_slug = quote(str(slug), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/apps/{_enc_slug}/channels", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_grid_approval_inbox(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/approvals` — List Grid Approval Inbox"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/agents/approvals", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_grid_flow_versions(
        self,
        flow_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/flows/{flow_id}/versions` — List Grid Flow Versions"""
        _enc_flow_id = quote(str(flow_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/flows/{_enc_flow_id}/versions", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_grid_hosted_app_approvals(
        self,
        slug: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/apps/{slug}/approvals` — List Grid Hosted App Approvals"""
        _enc_slug = quote(str(slug), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/apps/{_enc_slug}/approvals", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_grid_hosted_apps(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/apps` — List Grid Hosted Apps"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/agents/apps", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_roe_audit_receipts(
        self,
        attestation_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/templates/roe/{attestation_id}/audit-receipts` — List Roe Audit Receipts"""
        _enc_attestation_id = quote(str(attestation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/templates/roe/{_enc_attestation_id}/audit-receipts", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_template_installations(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/templates/installations` — List Template Installations"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/templates/installations", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_templates(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/templates` — List Templates"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/templates", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_vault_files(
        self,
        vault_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/vaults/{vault_id}/files` — List Vault Files"""
        _enc_vault_id = quote(str(vault_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/vaults/{_enc_vault_id}/files", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_mcp_streamable_http(
        self,
        slug: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/apps/{slug}/mcp` — Grid Mcp Streamable Http"""
        _enc_slug = quote(str(slug), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/agents/apps/{_enc_slug}/mcp", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_mint_grid_guest_hitl_link(
        self,
        slug: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/apps/{slug}/guest-hitl-links` — Mint Grid Guest Hitl Link"""
        _enc_slug = quote(str(slug), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/apps/{_enc_slug}/guest-hitl-links",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_patch_vault_tus_upload(
        self,
        vault_id: str,
        upload_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PATCH /v1/agents/vaults/{vault_id}/tus/{upload_id}` — Patch Vault Tus Upload"""
        _enc_vault_id = quote(str(vault_id), safe="")
        _enc_upload_id = quote(str(upload_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PATCH",
            f"/v1/agents/vaults/{_enc_vault_id}/tus/{_enc_upload_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_presign_vault_object_upload(
        self,
        vault_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/vaults/{vault_id}/presign-upload` — Presign Vault Object Upload"""
        _enc_vault_id = quote(str(vault_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/vaults/{_enc_vault_id}/presign-upload",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_project_agent_vector_map_query_point(
        self,
        map_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/vector-maps/{map_id}/query-point` — Project a live semantic query into an existing 3D Vector Map"""
        _enc_map_id = quote(str(map_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/vector-maps/{_enc_map_id}/query-point",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_promote_agent_deployment_artifact(
        self,
        deployment_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/deployments/{deployment_id}:promote-artifact` — Promote Agent Deployment Artifact"""
        _enc_deployment_id = quote(str(deployment_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/deployments/{_enc_deployment_id}:promote-artifact",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_promote_grid_correction(
        self,
        correction_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/corrections/{correction_id}/promote` — Promote Grid Correction"""
        _enc_correction_id = quote(str(correction_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/corrections/{_enc_correction_id}/promote",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_promote_installation_secops_autonomy(
        self,
        installation_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates/installations/{installation_id}/secops-shadow:promote` — Promote Installation Secops Autonomy"""
        _enc_installation_id = quote(str(installation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/templates/installations/{_enc_installation_id}/secops-shadow:promote",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_propose_grid_correction_from_trace(
        self,
        trace_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/traces/{trace_id}/correct` — Propose Grid Correction From Trace"""
        _enc_trace_id = quote(str(trace_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/agents/traces/{_enc_trace_id}/correct", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_delete_private_pack(
        self,
        pack_name: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/agents/packs/private/{pack_name}` — Proxy Delete Private Pack"""
        _enc_pack_name = quote(str(pack_name), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/agents/packs/private/{_enc_pack_name}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_get_private_pack(
        self,
        pack_name: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/packs/private/{pack_name}` — Proxy Get Private Pack"""
        _enc_pack_name = quote(str(pack_name), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/packs/private/{_enc_pack_name}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_list_private_packs(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/packs/private` — Proxy List Private Packs"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/agents/packs/private", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_publish_private_pack(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/packs/private` — Proxy Publish Private Pack"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/packs/private", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_resume_dual_ir_run_stream(
        self,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/workflows/runs/{run_id}/stream` — Proxy Resume Dual Ir Run Stream"""
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/workflows/runs/{_enc_run_id}/stream", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_runtime_a2a_task(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/runtime/a2a/tasks` — Proxy Runtime A2A Task"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/runtime/a2a/tasks", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_runtime_agent_card(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/runtime/.well-known/agent.json` — Proxy Runtime Agent Card"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/agents/runtime/.well-known/agent.json", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_runtime_create_thread(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/runtime/threads` — Proxy Runtime Create Thread"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/runtime/threads", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_runtime_create_thread_run(
        self,
        thread_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/runtime/threads/{thread_id}/runs` — Proxy Runtime Create Thread Run"""
        _enc_thread_id = quote(str(thread_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/runtime/threads/{_enc_thread_id}/runs",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_runtime_get_thread(
        self,
        thread_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/runtime/threads/{thread_id}` — Proxy Runtime Get Thread"""
        _enc_thread_id = quote(str(thread_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/runtime/threads/{_enc_thread_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_runtime_list_assistants(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/runtime/assistants` — Proxy Runtime List Assistants"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/agents/runtime/assistants", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_runtime_mcp_call(
        self,
        tool_name: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/runtime/mcp/tools/{tool_name}:call` — Proxy Runtime Mcp Call"""
        _enc_tool_name = quote(str(tool_name), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/runtime/mcp/tools/{_enc_tool_name}:call",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_runtime_mcp_tools(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/runtime/mcp/tools` — Proxy Runtime Mcp Tools"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/agents/runtime/mcp/tools", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_runtime_responses(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/runtime/responses` — Proxy Runtime Responses"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/runtime/responses", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_runtime_resume_run_stream(
        self,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/runtime/runs/{run_id}/events/stream` — Proxy Runtime Resume Run Stream"""
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/runtime/runs/{_enc_run_id}/events/stream", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_runtime_stream_thread_run(
        self,
        thread_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/runtime/threads/{thread_id}/runs/stream` — Proxy Runtime Stream Thread Run"""
        _enc_thread_id = quote(str(thread_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/runtime/threads/{_enc_thread_id}/runs/stream",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_stream_agent_bundle(
        self,
        agent_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/bundles/{agent_id}:stream` — Proxy Stream Agent Bundle"""
        _enc_agent_id = quote(str(agent_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/agents/bundles/{_enc_agent_id}:stream", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_proxy_stream_workflow_graph(
        self,
        workflow_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/workflows/{workflow_id}:stream` — Proxy Stream Workflow Graph"""
        _enc_workflow_id = quote(str(workflow_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/workflows/{_enc_workflow_id}:stream",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_publish_console_studio_flow(
        self,
        flow_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/studio/flows/{flow_id}:publish` — Publish Console Studio Flow"""
        _enc_flow_id = quote(str(flow_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/studio/flows/{_enc_flow_id}:publish",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_publish_template(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates` — Publish Template"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/templates", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_qualify_fde_lora_rl_batch(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/fde/rl/qualify` — Qualify Fde Lora Rl Batch"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/fde/rl/qualify", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_record_dual_sod_radar_sign_off(
        self,
        engagement_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/fde/reimaginer/engagements/{engagement_id}:dual-sod-sign-off` — Record Dual Sod Radar Sign Off"""
        _enc_engagement_id = quote(str(engagement_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/fde/reimaginer/engagements/{_enc_engagement_id}:dual-sod-sign-off",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_record_partner_canary_observation(
        self,
        partner_org_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/fde/partner-fleet/{partner_org_id}/canary-observations` — Record Partner Canary Observation"""
        _enc_partner_org_id = quote(str(partner_org_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/fde/partner-fleet/{_enc_partner_org_id}/canary-observations",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_record_partner_wave0_dry_run(
        self,
        partner_org_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/fde/partner-fleet/{partner_org_id}/twin-dry-run` — Record Partner Wave0 Dry Run"""
        _enc_partner_org_id = quote(str(partner_org_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/fde/partner-fleet/{_enc_partner_org_id}/twin-dry-run",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_register_connector_staging(
        self,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/fde/connector-factory/{run_id}:register-staging` — Register Connector Staging"""
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/fde/connector-factory/{_enc_run_id}:register-staging",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_request_installation_roe(
        self,
        installation_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates/installations/{installation_id}/roe:request` — Request Installation Roe"""
        _enc_installation_id = quote(str(installation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/templates/installations/{_enc_installation_id}/roe:request",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_request_template_roe(
        self,
        template_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates/{template_id}:roe-request` — Request Template Roe"""
        _enc_template_id = quote(str(template_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/templates/{_enc_template_id}:roe-request",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_resume_agent_run(
        self,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/runs/{run_id}/resume` — Resume Agent Run"""
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/agents/runs/{_enc_run_id}/resume", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_revoke_installation_roe(
        self,
        installation_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates/installations/{installation_id}/roe:revoke` — Revoke Installation Roe"""
        _enc_installation_id = quote(str(installation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/templates/installations/{_enc_installation_id}/roe:revoke",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_revoke_roe_attestation(
        self,
        attestation_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates/roe/{attestation_id}:revoke` — Revoke Roe Attestation"""
        _enc_attestation_id = quote(str(attestation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/templates/roe/{_enc_attestation_id}:revoke",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_revoke_template_version(
        self,
        template_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates/{template_id}:revoke` — Revoke Template Version"""
        _enc_template_id = quote(str(template_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/templates/{_enc_template_id}:revoke", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_rollback_grid_flow_version(
        self,
        flow_id: str,
        target_version: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/flows/{flow_id}/rollback/{target_version}` — Rollback Grid Flow Version"""
        _enc_flow_id = quote(str(flow_id), safe="")
        _enc_target_version = quote(str(target_version), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/flows/{_enc_flow_id}/rollback/{_enc_target_version}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_rollback_partner_fde_fleet(
        self,
        partner_org_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/fde/partner-fleet/{partner_org_id}:rollback` — Rollback Partner Fde Fleet"""
        _enc_partner_org_id = quote(str(partner_org_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/fde/partner-fleet/{_enc_partner_org_id}:rollback",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_rollback_template_installation(
        self,
        installation_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates/installations/{installation_id}:rollback` — Rollback Template Installation"""
        _enc_installation_id = quote(str(installation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/templates/installations/{_enc_installation_id}:rollback",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_run_console_studio_simulation(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/studio/simulations:run` — Run Console Studio Simulation"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/studio/simulations:run", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_run_grid_hosted_app(
        self,
        slug: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/apps/{slug}/run` — Run Grid Hosted App"""
        _enc_slug = quote(str(slug), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/agents/apps/{_enc_slug}/run", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_save_console_studio_flow(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/studio/flows` — Save Console Studio Flow"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/studio/flows", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_sign_off_console_reimaginer_stage(
        self,
        engagement_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/reimaginer/engagements/{engagement_id}:sign-off` — Sign Off Console Reimaginer Stage"""
        _enc_engagement_id = quote(str(engagement_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/reimaginer/engagements/{_enc_engagement_id}:sign-off",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_stream_agent_run(
        self,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/agents/runs/{run_id}/stream` — Stream Agent Run"""
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/agents/runs/{_enc_run_id}/stream", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_submit_installation_secops_shadow_feedback(
        self,
        installation_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates/installations/{installation_id}/secops-shadow:feedback` — Submit Installation Secops Shadow Feedback"""
        _enc_installation_id = quote(str(installation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/templates/installations/{_enc_installation_id}/secops-shadow:feedback",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_synthesize_connector_bundle(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/fde/connector-factory:synthesize` — Synthesize Connector Bundle"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/fde/connector-factory:synthesize", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_test_console_guardrail_policy(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/studio/guardrails:test` — Test Console Guardrail Policy"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/studio/guardrails:test", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_toggle_grid_cron_channel(
        self,
        slug: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/apps/{slug}/channels/cron/toggle` — Toggle Grid Cron Channel"""
        _enc_slug = quote(str(slug), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/agents/apps/{_enc_slug}/channels/cron/toggle",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_transcribe_agent_voice(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/transcribe` — Transcribe Agent Voice"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/transcribe", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_trigger_agent_flywheel_cycle(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/flywheel:trigger` — Trigger Agent Flywheel Cycle"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/flywheel:trigger", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_trigger_fde_roe_kill_switch(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/fde/roe:kill-switch` — Trigger Fde Roe Kill Switch"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/fde/roe:kill-switch", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_agent_deployment(
        self,
        deployment_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PATCH /v1/agents/deployments/{deployment_id}` — Update Agent Deployment"""
        _enc_deployment_id = quote(str(deployment_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PATCH",
            f"/v1/agents/deployments/{_enc_deployment_id}",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_agent_mcp_server(
        self,
        server_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PATCH /v1/agents/mcp-servers/{server_id}` — Update Agent Mcp Server"""
        _enc_server_id = quote(str(server_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PATCH", f"/v1/agents/mcp-servers/{_enc_server_id}", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_agent_vault(
        self,
        vault_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PATCH /v1/agents/vaults/{vault_id}` — Update Agent Vault"""
        _enc_vault_id = quote(str(vault_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PATCH", f"/v1/agents/vaults/{_enc_vault_id}", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_console_guardrail_policy(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PUT /v1/agents/studio/guardrails/policy` — Update Console Guardrail Policy"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PUT", "/v1/agents/studio/guardrails/policy", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_shadow_calibration(
        self,
        engagement_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/fde/reimaginer/engagements/{engagement_id}/shadow-calibration` — Update Shadow Calibration"""
        _enc_engagement_id = quote(str(engagement_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/fde/reimaginer/engagements/{_enc_engagement_id}/shadow-calibration",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_upgrade_partner_fde_fleet_wave(
        self,
        partner_org_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/fde/partner-fleet/{partner_org_id}:upgrade` — Upgrade Partner Fde Fleet Wave"""
        _enc_partner_org_id = quote(str(partner_org_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/fde/partner-fleet/{_enc_partner_org_id}:upgrade",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_upgrade_template_installation(
        self,
        installation_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates/installations/{installation_id}:upgrade` — Upgrade Template Installation"""
        _enc_installation_id = quote(str(installation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/templates/installations/{_enc_installation_id}:upgrade",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_upsert_grid_app_channel(
        self,
        slug: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/apps/{slug}/channels` — Upsert Grid App Channel"""
        _enc_slug = quote(str(slug), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/agents/apps/{_enc_slug}/channels", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_validate_console_studio_flow(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/studio/flows:validate` — Validate Console Studio Flow"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/studio/flows:validate", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_verify_agent_mcp_server(
        self,
        server_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/mcp-servers/{server_id}:verify` — Verify Agent Mcp Server"""
        _enc_server_id = quote(str(server_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/agents/mcp-servers/{_enc_server_id}:verify", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_verify_or_advise_openshell_policy(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/agents/openshell/prover:verify` — Verify Or Advise Openshell Policy"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/agents/openshell/prover:verify", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_add_managed_ssh_key(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/ssh/keys` — Add Managed Ssh Key Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/clusters/{_enc_cluster_id}/ssh/keys", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_add_viewer(
        self,
        cluster_id: str,
        viewer_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PUT /v1/clusters/{cluster_id}/observability/grafana/viewers/{viewer_id}` — Add Viewer"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_viewer_id = quote(str(viewer_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PUT",
            f"/v1/clusters/{_enc_cluster_id}/observability/grafana/viewers/{_enc_viewer_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_approve_cluster_hardware_fault_drain(
        self,
        cluster_id: str,
        incident_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/hardware-faults/{incident_id}/approve-drain` — Approve Cluster Hardware Fault Drain"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_incident_id = quote(str(incident_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/hardware-faults/{_enc_incident_id}/approve-drain",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_artifact(
        self,
        cluster_id: str,
        run_id: str,
        artifact_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/validation-runs/{run_id}/artifacts/{artifact_id}` — Artifact"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_run_id = quote(str(run_id), safe="")
        _enc_artifact_id = quote(str(artifact_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/clusters/{_enc_cluster_id}/validation-runs/{_enc_run_id}/artifacts/{_enc_artifact_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_assign_cluster_approval_member(
        self,
        cluster_id: str,
        approval_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/access/approvals/{approval_id}/members` — Assign Cluster Approval Member Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_approval_id = quote(str(approval_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/access/approvals/{_enc_approval_id}/members",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_assign_cluster_compute_nodes(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/compute-nodes` — Assign Cluster Compute Nodes Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/compute-nodes",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_cancel_health_check(
        self,
        cluster_id: str,
        check_run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/health-checks/{check_run_id}/cancel` — Cancel Health Check"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_check_run_id = quote(str(check_run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/health-checks/{_enc_check_run_id}/cancel",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_cancel_run(
        self,
        cluster_id: str,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/validation-runs/{run_id}/cancel` — Cancel Run"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/validation-runs/{_enc_run_id}/cancel",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_complete_cluster_node_access_reimage_downgrade(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/node-access/reimage-complete` — Complete Cluster Node Access Reimage Downgrade Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/node-access/reimage-complete",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_converge_cluster_gpu_nodes(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/upgrade/converge-gpu-nodes` — Converge Cluster Gpu Nodes Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/upgrade/converge-gpu-nodes",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_audit_log_sink(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/audit-logs/sinks` — Create Audit Log Sink"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/audit-logs/sinks",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_benchmark_run(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/benchmarks/runs` — Create Benchmark Run"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/benchmarks/runs", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_cluster(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters` — Create Cluster"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/clusters", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_cluster_access_delegation(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/access/delegations` — Create Cluster Access Delegation"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/access/delegations",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_cluster_action_request(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/action-requests` — Create Cluster Action Request Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/action-requests",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_cluster_maintenance_window(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/maintenance-windows` — Create Cluster Maintenance Window Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/maintenance-windows",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_cluster_private_link(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/private-links` — Create Cluster Private Link"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/private-links",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_cluster_s3_mount(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/storage/s3-mounts` — Create Cluster S3 Mount"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/storage/s3-mounts",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_health_check(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/health-checks` — Create Health Check"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/health-checks",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_run(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/validation-runs` — Create Run"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/validation-runs",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_decide_cluster_action_request(
        self,
        cluster_id: str,
        request_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/action-requests/{request_id}/decide` — Decide Cluster Action Request Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_request_id = quote(str(request_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/action-requests/{_enc_request_id}/decide",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_audit_log_sink(
        self,
        cluster_id: str,
        sink_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/clusters/{cluster_id}/audit-logs/sinks/{sink_id}` — Delete Audit Log Sink"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_sink_id = quote(str(sink_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE",
            f"/v1/clusters/{_enc_cluster_id}/audit-logs/sinks/{_enc_sink_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_cluster(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/clusters/{cluster_id}` — Delete Cluster"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/clusters/{_enc_cluster_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_cluster_access_delegation(
        self,
        cluster_id: str,
        delegation_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/clusters/{cluster_id}/access/delegations/{delegation_id}` — Delete Cluster Access Delegation"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_delegation_id = quote(str(delegation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE",
            f"/v1/clusters/{_enc_cluster_id}/access/delegations/{_enc_delegation_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_cluster_private_link(
        self,
        cluster_id: str,
        link_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/clusters/{cluster_id}/private-links/{link_id}` — Delete Cluster Private Link"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_link_id = quote(str(link_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE",
            f"/v1/clusters/{_enc_cluster_id}/private-links/{_enc_link_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_cluster_s3_mount(
        self,
        cluster_id: str,
        mount_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/clusters/{cluster_id}/storage/s3-mounts/{mount_id}` — Delete Cluster S3 Mount"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_mount_id = quote(str(mount_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE",
            f"/v1/clusters/{_enc_cluster_id}/storage/s3-mounts/{_enc_mount_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_disable_cluster_addon(
        self,
        cluster_id: str,
        addon_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/addons/{addon_id}:disable` — Disable Cluster Addon"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_addon_id = quote(str(addon_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/addons/{_enc_addon_id}:disable",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_download_dedicated_vcluster_kubeconfig(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/kubeconfig/download` — Download Dedicated Vcluster Kubeconfig Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/kubeconfig/download", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_enable_cluster_addon(
        self,
        cluster_id: str,
        addon_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/addons/{addon_id}:enable` — Enable Cluster Addon"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_addon_id = quote(str(addon_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/addons/{_enc_addon_id}:enable",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_evaluate_cluster_sales_escalation(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/evaluate-sales-escalation` — Evaluate Cluster Sales Escalation"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/clusters/evaluate-sales-escalation", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_export_health_check(
        self,
        cluster_id: str,
        check_run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> bytes:
        """`GET /v1/clusters/{cluster_id}/health-checks/{check_run_id}/export` — Export Health Check"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_check_run_id = quote(str(check_run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/clusters/{_enc_cluster_id}/health-checks/{_enc_check_run_id}/export",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        return resp.content

    async def op_export_run(
        self,
        cluster_id: str,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> bytes:
        """`GET /v1/clusters/{cluster_id}/validation-runs/{run_id}/export` — Export Run"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/clusters/{_enc_cluster_id}/validation-runs/{_enc_run_id}/export",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        return resp.content

    async def op_find_members(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/observability/grafana/members` — Find Members"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/clusters/{_enc_cluster_id}/observability/grafana/members",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_audit_log_config(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/audit-logs/config` — Get Audit Log Config"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/audit-logs/config", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_audit_log_oidc_identity(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/audit-logs/oidc-identity` — Get Audit Log Oidc Identity"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/clusters/{_enc_cluster_id}/audit-logs/oidc-identity",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_benchmark_baselines(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/benchmarks/baselines` — Get Benchmark Baselines"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/benchmarks/baselines", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_benchmark_run(
        self,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/benchmarks/runs/{run_id}` — Get Benchmark Run"""
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/benchmarks/runs/{_enc_run_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_benchmark_run_attestation(
        self,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/benchmarks/runs/{run_id}/attestation` — Get Benchmark Run Attestation"""
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/benchmarks/runs/{_enc_run_id}/attestation", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_cluster(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}` — Get Cluster"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_cluster_action_authority_catalog(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/action-authority` — Get Cluster Action Authority Catalog Route"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/clusters/action-authority", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_cluster_action_request(
        self,
        cluster_id: str,
        request_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/action-requests/{request_id}` — Get Cluster Action Request Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_request_id = quote(str(request_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/clusters/{_enc_cluster_id}/action-requests/{_enc_request_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_cluster_addon_operation(
        self,
        cluster_id: str,
        operation_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/addons/operations/{operation_id}` — Get Cluster Addon Operation"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_operation_id = quote(str(operation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/clusters/{_enc_cluster_id}/addons/operations/{_enc_operation_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_cluster_attestation(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/attestation` — Get Cluster Attestation"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/attestation", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_cluster_connection_info(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/connection-info` — Get Cluster Connection Info Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/connection-info", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_cluster_hardware_remediation_policy(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/remediation-policy` — Get Cluster Hardware Remediation Policy"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/remediation-policy", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_cluster_logs(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/logs` — Get Cluster Logs Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/logs", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_cluster_observability(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/observability` — Get Cluster Observability Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/observability", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_cluster_provisioning_status(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/provisioning-status` — Get Cluster Provisioning Status Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/provisioning-status", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_cluster_storage_availability(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/storage-availability` — Get Cluster Storage Availability Route"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/clusters/storage-availability", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_cluster_supercluster_manifests(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/manifests` — Get Cluster Supercluster Manifests"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/manifests", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_cluster_upgrade_operation(
        self,
        cluster_id: str,
        operation_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/upgrade/operations/{operation_id}` — Get Cluster Upgrade Operation Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_operation_id = quote(str(operation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/clusters/{_enc_cluster_id}/upgrade/operations/{_enc_operation_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_cluster_upgrade_paths(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/upgrade-paths` — Get Cluster Upgrade Paths Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/upgrade-paths", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_customer_custom_pricing(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/custom-pricing` — Get Customer Custom Pricing Route"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/clusters/custom-pricing", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_dedicated_vcluster(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/vcluster` — Get Dedicated Vcluster Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/vcluster", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_dedicated_vcluster_kubeconfig(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/kubeconfig` — Get Dedicated Vcluster Kubeconfig Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/kubeconfig", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_health_check(
        self,
        cluster_id: str,
        check_run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/health-checks/{check_run_id}` — Get Health Check"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_check_run_id = quote(str(check_run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/clusters/{_enc_cluster_id}/health-checks/{_enc_check_run_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_health_check_catalog(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/health-checks/catalog` — Get Health Check Catalog"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/health-checks/catalog", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_health_check_node_output(
        self,
        cluster_id: str,
        check_run_id: str,
        node_alias: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/health-checks/{check_run_id}/nodes/{node_alias}/output` — Get Health Check Node Output"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_check_run_id = quote(str(check_run_id), safe="")
        _enc_node_alias = quote(str(node_alias), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/clusters/{_enc_cluster_id}/health-checks/{_enc_check_run_id}/nodes/{_enc_node_alias}/output",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_managed_ssh_login(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/ssh` — Get Managed Ssh Login Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/ssh", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_observability(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/observability/grafana` — Get Observability"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/observability/grafana", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_run(
        self,
        cluster_id: str,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/validation-runs/{run_id}` — Get Run"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/clusters/{_enc_cluster_id}/validation-runs/{_enc_run_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_run_attestation(
        self,
        cluster_id: str,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/validation-runs/{run_id}/attestation` — Get Run Attestation"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/clusters/{_enc_cluster_id}/validation-runs/{_enc_run_id}/attestation",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_shared_vcluster_runtime_status(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/shared-vcluster/status` — Get Shared Vcluster Runtime Status"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/clusters/shared-vcluster/status", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_spot_test_environment_profile(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/test-spot/profile` — Get Spot Test Environment Profile"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/clusters/test-spot/profile", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_grant_cluster_company_approval(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/access/approvals` — Grant Cluster Company Approval Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/access/approvals",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_handoff(
        self,
        cluster_id: str,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/validation-runs/{run_id}/handoff` — Handoff"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/validation-runs/{_enc_run_id}/handoff",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_import_gcat(
        self,
        cluster_id: str,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/validation-runs/{run_id}/customer-acceptance` — Import Gcat"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/validation-runs/{_enc_run_id}/customer-acceptance",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_ingest_audit_log_events(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/audit-logs/events` — Ingest Audit Log Events"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/audit-logs/events",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_audit_log_sinks(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/audit-logs/sinks` — List Audit Log Sinks"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/audit-logs/sinks", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_benchmark_runs(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/benchmarks/runs` — List Benchmark Runs"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/benchmarks/runs", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_cluster_access_delegations(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/access/delegations` — List Cluster Access Delegations"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/access/delegations", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_cluster_action_requests(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/action-requests` — List Cluster Action Requests Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/action-requests", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_cluster_addons(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/addons` — List Cluster Addons"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/addons", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_cluster_company_approvals(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/access/approvals` — List Cluster Company Approvals Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/access/approvals", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_cluster_hardware_faults(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/hardware-faults` — List Cluster Hardware Faults"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/hardware-faults", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_cluster_maintenance_windows(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/maintenance-windows` — List Cluster Maintenance Windows Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/maintenance-windows", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_cluster_private_links(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/private-links` — List Cluster Private Links"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/private-links", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_cluster_s3_mounts(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/storage/s3-mounts` — List Cluster S3 Mounts"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/storage/s3-mounts", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_clusters(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters` — List Clusters"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/clusters", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_dedicated_vcluster_workloads(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/vcluster/workloads` — List Dedicated Vcluster Workloads Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/vcluster/workloads", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_health_checks(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/health-checks` — List Health Checks"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/health-checks", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_runs(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/validation-runs` — List Runs"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/validation-runs", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_shared_clusters(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/shared` — List Shared Clusters Route"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/clusters/shared", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_viewers(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/observability/grafana/viewers` — List Viewers"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/clusters/{_enc_cluster_id}/observability/grafana/viewers",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_observability_options(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/cluster-observability/options` — Observability Options"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/cluster-observability/options", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_preview_cluster_addon(
        self,
        cluster_id: str,
        addon_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/addons/{addon_id}:preview` — Preview Cluster Addon"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_addon_id = quote(str(addon_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/addons/{_enc_addon_id}:preview",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_provision_dedicated_vcluster(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/vcluster/provision` — Provision Dedicated Vcluster Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/vcluster/provision",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_query_audit_log_events(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/{cluster_id}/audit-logs/events` — Query Audit Log Events"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/clusters/{_enc_cluster_id}/audit-logs/events", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_quote_cluster(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/quote` — Quote Cluster"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/clusters/quote", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_reclaim_cluster_borrowed_p0(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/reclaim-p0` — Reclaim Cluster Borrowed P0"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/clusters/{_enc_cluster_id}/reclaim-p0", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_remove_cluster_approval_member(
        self,
        cluster_id: str,
        approval_id: str,
        member_user_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/clusters/{cluster_id}/access/approvals/{approval_id}/members/{member_user_id}` — Remove Cluster Approval Member Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_approval_id = quote(str(approval_id), safe="")
        _enc_member_user_id = quote(str(member_user_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE",
            f"/v1/clusters/{_enc_cluster_id}/access/approvals/{_enc_approval_id}/members/{_enc_member_user_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_remove_viewer(
        self,
        cluster_id: str,
        viewer_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/clusters/{cluster_id}/observability/grafana/viewers/{viewer_id}` — Remove Viewer"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_viewer_id = quote(str(viewer_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE",
            f"/v1/clusters/{_enc_cluster_id}/observability/grafana/viewers/{_enc_viewer_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_resize_cluster_lustre(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/lustre/resize` — Resize Cluster Lustre"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/lustre/resize",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_revoke_cluster_company_approval(
        self,
        cluster_id: str,
        approval_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/clusters/{cluster_id}/access/approvals/{approval_id}` — Revoke Cluster Company Approval Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_approval_id = quote(str(approval_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE",
            f"/v1/clusters/{_enc_cluster_id}/access/approvals/{_enc_approval_id}",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_revoke_cluster_maintenance_window(
        self,
        cluster_id: str,
        window_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/clusters/{cluster_id}/maintenance-windows/{window_id}` — Revoke Cluster Maintenance Window Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_window_id = quote(str(window_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE",
            f"/v1/clusters/{_enc_cluster_id}/maintenance-windows/{_enc_window_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_rollback_cluster_addon(
        self,
        cluster_id: str,
        addon_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/addons/{addon_id}:rollback` — Rollback Cluster Addon"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_addon_id = quote(str(addon_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/addons/{_enc_addon_id}:rollback",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_rollback_cluster_control_plane_upgrade(
        self,
        cluster_id: str,
        upgrade_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/upgrade/{upgrade_id}/rollback` — Rollback Cluster Control Plane Upgrade Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_upgrade_id = quote(str(upgrade_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/upgrade/{_enc_upgrade_id}/rollback",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_run_cluster_provisioning_pipeline(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/provisioning-pipeline/run` — Run Cluster Provisioning Pipeline Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/provisioning-pipeline/run",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_run_dedicated_vcluster_workload(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/vcluster/workloads` — Run Dedicated Vcluster Workload Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/vcluster/workloads",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_submit_cluster_prepayment_remittance_advice(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/prepayment/remittance-advice` — Submit Cluster Prepayment Remittance Advice"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/prepayment/remittance-advice",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_swap_cluster_generation(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/swap-generation` — Swap Cluster Generation"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/swap-generation",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_trigger_cluster_self_heal(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/self-heal` — Trigger Cluster Self Heal"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/clusters/{_enc_cluster_id}/self-heal", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_audit_log_config(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PUT /v1/clusters/{cluster_id}/audit-logs/config` — Update Audit Log Config"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PUT",
            f"/v1/clusters/{_enc_cluster_id}/audit-logs/config",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_cluster_hardware_remediation_policy(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PUT /v1/clusters/{cluster_id}/remediation-policy` — Update Cluster Hardware Remediation Policy"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PUT",
            f"/v1/clusters/{_enc_cluster_id}/remediation-policy",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_cluster_kubectl_firewall2(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PUT /v1/clusters/{cluster_id}/firewall` — Update Cluster Kubectl Firewall Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PUT", f"/v1/clusters/{_enc_cluster_id}/firewall", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_cluster_maintenance_policy2(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PUT /v1/clusters/{cluster_id}/maintenance-policy` — Update Cluster Maintenance Policy Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PUT",
            f"/v1/clusters/{_enc_cluster_id}/maintenance-policy",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_cluster_node_access_policy(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PUT /v1/clusters/{cluster_id}/node-access` — Update Cluster Node Access Policy Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PUT", f"/v1/clusters/{_enc_cluster_id}/node-access", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_cluster_storage(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PATCH /v1/clusters/{cluster_id}/storage` — Update Cluster Storage Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PATCH", f"/v1/clusters/{_enc_cluster_id}/storage", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_managed_ssh_keys(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PUT /v1/clusters/{cluster_id}/ssh/keys` — Update Managed Ssh Keys Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PUT", f"/v1/clusters/{_enc_cluster_id}/ssh/keys", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_observability(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PATCH /v1/clusters/{cluster_id}/observability/grafana` — Update Observability"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PATCH",
            f"/v1/clusters/{_enc_cluster_id}/observability/grafana",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_upgrade_cluster_addon(
        self,
        cluster_id: str,
        addon_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/addons/{addon_id}:upgrade` — Upgrade Cluster Addon"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_addon_id = quote(str(addon_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/addons/{_enc_addon_id}:upgrade",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_upgrade_cluster_control_plane(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/upgrade` — Upgrade Cluster Control Plane Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/clusters/{_enc_cluster_id}/upgrade", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_verify_audit_log_sink(
        self,
        cluster_id: str,
        sink_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/audit-logs/sinks/{sink_id}/verify` — Verify Audit Log Sink"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_sink_id = quote(str(sink_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/audit-logs/sinks/{_enc_sink_id}/verify",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_verify_benchmark(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/benchmarks/verify` — Verify Benchmark"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/benchmarks/verify", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_verify_benchmark_run_attestation(
        self,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/benchmarks/runs/{run_id}/attestation/verify` — Verify Benchmark Run Attestation"""
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/benchmarks/runs/{_enc_run_id}/attestation/verify",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_verify_cluster_private_link(
        self,
        cluster_id: str,
        link_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/private-links/{link_id}/verify` — Verify Cluster Private Link Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_link_id = quote(str(link_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/private-links/{_enc_link_id}/verify",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_verify_cluster_s3_mount(
        self,
        cluster_id: str,
        mount_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/storage/s3-mounts/{mount_id}/verify` — Verify Cluster S3 Mount"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_mount_id = quote(str(mount_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/storage/s3-mounts/{_enc_mount_id}/verify",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_verify_cluster_vcluster_workload(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/vcluster-workload/verify` — Verify Cluster Vcluster Workload Route"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/vcluster-workload/verify",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_verify_run_attestation(
        self,
        cluster_id: str,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/{cluster_id}/validation-runs/{run_id}/attestation/verify` — Verify Run Attestation"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/{_enc_cluster_id}/validation-runs/{_enc_run_id}/attestation/verify",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_verify_spot_test_environment(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/test-spot/verify` — Verify Spot Test Environment"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/clusters/test-spot/verify", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_cancel_fast_image_build(
        self,
        build_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/compute/images/builds/{build_id}/cancel` — Cancel Fast Image Build"""
        _enc_build_id = quote(str(build_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/compute/images/builds/{_enc_build_id}/cancel", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_convert_fast_image(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/compute/images/convert` — Convert Fast Image"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/compute/images/convert", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_compute_pod(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/compute/pods` — Create Compute Pod"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/compute/pods", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_compute_pod_snapshot(
        self,
        pod_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/compute/pods/{pod_id}/snapshots` — Create Compute Pod Snapshot"""
        _enc_pod_id = quote(str(pod_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/compute/pods/{_enc_pod_id}/snapshots", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_compute_pod_ssh_token(
        self,
        pod_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/compute/pods/{pod_id}/ssh-token` — Create Compute Pod Ssh Token"""
        _enc_pod_id = quote(str(pod_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/compute/pods/{_enc_pod_id}/ssh-token", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_compute_pod_tunnel(
        self,
        pod_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/compute/pods/{pod_id}/tunnels` — Create Compute Pod Tunnel"""
        _enc_pod_id = quote(str(pod_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/compute/pods/{_enc_pod_id}/tunnels", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_fast_image_build(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/compute/images/builds` — Create Fast Image Build"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/compute/images/builds", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_compute_pod(
        self,
        pod_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/compute/pods/{pod_id}` — Delete Compute Pod"""
        _enc_pod_id = quote(str(pod_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/compute/pods/{_enc_pod_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_fast_image(
        self,
        image_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/compute/images/{image_id}` — Delete Fast Image"""
        _enc_image_id = quote(str(image_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/compute/images/{_enc_image_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_exec_compute_pod(
        self,
        pod_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/compute/pods/{pod_id}/exec` — Exec Compute Pod"""
        _enc_pod_id = quote(str(pod_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/compute/pods/{_enc_pod_id}/exec", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_exec_on_demand_allocation(
        self,
        allocation_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/on-demand/{allocation_id}/exec` — Exec On Demand Allocation"""
        _enc_allocation_id = quote(str(allocation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/clusters/on-demand/{_enc_allocation_id}/exec",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_compute_availability(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/compute/availability` — Get Compute Availability"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/compute/availability", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_compute_pod(
        self,
        pod_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/compute/pods/{pod_id}` — Get Compute Pod"""
        _enc_pod_id = quote(str(pod_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/compute/pods/{_enc_pod_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_compute_pod_logs(
        self,
        pod_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/compute/pods/{pod_id}/logs` — Get Compute Pod Logs"""
        _enc_pod_id = quote(str(pod_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/compute/pods/{_enc_pod_id}/logs", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_fast_image(
        self,
        image_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/compute/images/{image_id}` — Get Fast Image"""
        _enc_image_id = quote(str(image_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/compute/images/{_enc_image_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_fast_image_build(
        self,
        build_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/compute/images/builds/{build_id}` — Get Fast Image Build"""
        _enc_build_id = quote(str(build_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/compute/images/builds/{_enc_build_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_omni_scheduler_runtime_status(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/scheduler/runtime-status` — Get Omni Scheduler Runtime Status"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/scheduler/runtime-status", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_launch_on_demand_allocation(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/clusters/on-demand/launch` — Launch On Demand Allocation"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/clusters/on-demand/launch", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_compute_pod_ports(
        self,
        pod_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/compute/pods/{pod_id}/ports` — List Compute Pod Ports"""
        _enc_pod_id = quote(str(pod_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/compute/pods/{_enc_pod_id}/ports", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_compute_pod_tunnels(
        self,
        pod_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/compute/pods/{pod_id}/tunnels` — List Compute Pod Tunnels"""
        _enc_pod_id = quote(str(pod_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/compute/pods/{_enc_pod_id}/tunnels", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_compute_pods(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/compute/pods` — List Compute Pods"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/compute/pods", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_curated_base_images(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/compute/images/bases` — List Curated Base Images"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/compute/images/bases", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_fast_images(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/compute/images` — List Fast Images"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/compute/images", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_on_demand_allocations(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/on-demand` — List On Demand Allocations"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/clusters/on-demand", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_on_demand_skus(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/clusters/on-demand/skus` — List On Demand Skus"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/clusters/on-demand/skus", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_post_scheduler_quote(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/scheduler/quote` — Post Scheduler Quote"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/scheduler/quote", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_replicate_fast_image(
        self,
        image_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/compute/images/{image_id}/replicate` — Replicate Fast Image"""
        _enc_image_id = quote(str(image_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/compute/images/{_enc_image_id}/replicate",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_start_fast_image_build(
        self,
        build_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/compute/images/builds/{build_id}/start` — Start Fast Image Build"""
        _enc_build_id = quote(str(build_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/compute/images/builds/{_enc_build_id}/start",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_stream_fast_image_build_logs(
        self,
        build_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/compute/images/builds/{build_id}/logs` — Stream Fast Image Build Logs"""
        _enc_build_id = quote(str(build_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/compute/images/builds/{_enc_build_id}/logs", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_terminate_on_demand_allocation(
        self,
        allocation_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/clusters/on-demand/{allocation_id}` — Terminate On Demand Allocation"""
        _enc_allocation_id = quote(str(allocation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/clusters/on-demand/{_enc_allocation_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_deployment(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/deployments` — Create Deployment"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/deployments", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_deployment(
        self,
        deployment_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/deployments/{deployment_id}` — Delete Deployment"""
        _enc_deployment_id = quote(str(deployment_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/deployments/{_enc_deployment_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_deployment(
        self,
        deployment_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/deployments/{deployment_id}` — Get Deployment"""
        _enc_deployment_id = quote(str(deployment_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/deployments/{_enc_deployment_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_deployments(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/deployments` — List Deployments"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/deployments", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_reconcile_deployment(
        self,
        deployment_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/deployments/{deployment_id}/reconcile` — Reconcile Deployment"""
        _enc_deployment_id = quote(str(deployment_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/deployments/{_enc_deployment_id}/reconcile", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_deployment(
        self,
        deployment_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PATCH /v1/deployments/{deployment_id}` — Update Deployment"""
        _enc_deployment_id = quote(str(deployment_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PATCH", f"/v1/deployments/{_enc_deployment_id}", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_cancel_batch(
        self,
        batch_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/batches/{batch_id}/cancel` — Cancel Batch"""
        _enc_batch_id = quote(str(batch_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/batches/{_enc_batch_id}/cancel", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_cancel_batch_job(
        self,
        job_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/batch/jobs/{job_id}/cancel` — Cancel Batch Job"""
        _enc_job_id = quote(str(job_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/batch/jobs/{_enc_job_id}/cancel", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_cancel_openai_batch(
        self,
        batch_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/batches/{batch_id}/cancel` — Cancel Openai Batch"""
        _enc_batch_id = quote(str(batch_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "POST", f"/v1/batches/{_enc_batch_id}/cancel", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_batch(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/batches` — Create Batch"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/batches", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_batch_job(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/batch/jobs` — Create Batch Job"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/batch/jobs", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_openai_batch(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/batches` — Create Openai Batch"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request("POST", "/v1/batches", params=params, json=body, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_batch(
        self,
        batch_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/batches/{batch_id}` — Retrieve Batch"""
        _enc_batch_id = quote(str(batch_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/batches/{_enc_batch_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_batch_job(
        self,
        job_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/batch/jobs/{job_id}` — Get Batch Job"""
        _enc_job_id = quote(str(job_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/batch/jobs/{_enc_job_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_batch_jobs(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/batch/jobs` — List Batch Jobs"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/batch/jobs", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_batches(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/batches` — List Batches"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/batches", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_openai_batches(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/batches` — List Openai Batches"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request("GET", "/v1/batches", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_tenant_files(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/files` — List Tenant Files"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request("GET", "/v1/files", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_remove_file(
        self,
        file_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/files/{file_id}` — Remove File"""
        _enc_file_id = quote(str(file_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "DELETE", f"/v1/files/{_enc_file_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_retrieve_file(
        self,
        file_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/files/{file_id}` — Retrieve File"""
        _enc_file_id = quote(str(file_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "GET", f"/v1/files/{_enc_file_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_retrieve_file_content(
        self,
        file_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> bytes:
        """`GET /v1/files/{file_id}/content` — Retrieve File Content"""
        _enc_file_id = quote(str(file_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "GET", f"/v1/files/{_enc_file_id}/content", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        return resp.content

    async def op_retrieve_openai_batch(
        self,
        batch_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/batches/{batch_id}` — Retrieve Openai Batch"""
        _enc_batch_id = quote(str(batch_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "GET", f"/v1/batches/{_enc_batch_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_upload_file2(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/files` — Upload File"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request("POST", "/v1/files", params=params, json=body, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_service_account(
        self,
        organization_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/organizations/{organization_id}/service-accounts` — Create an organization service account"""
        _enc_organization_id = quote(str(organization_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "POST",
            f"/v1/organizations/{_enc_organization_id}/service-accounts",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_service_account_credential(
        self,
        organization_id: str,
        service_account_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/organizations/{organization_id}/service-accounts/{service_account_id}/credentials` — Issue or rotate a client secret or public-key credential for a service account"""
        _enc_organization_id = quote(str(organization_id), safe="")
        _enc_service_account_id = quote(str(service_account_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "POST",
            f"/v1/organizations/{_enc_organization_id}/service-accounts/{_enc_service_account_id}/credentials",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_service_account_federation_rule(
        self,
        organization_id: str,
        service_account_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/organizations/{organization_id}/service-accounts/{service_account_id}/federation-rules` — Add an OIDC workload-identity trust rule to a service account"""
        _enc_organization_id = quote(str(organization_id), safe="")
        _enc_service_account_id = quote(str(service_account_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "POST",
            f"/v1/organizations/{_enc_organization_id}/service-accounts/{_enc_service_account_id}/federation-rules",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_service_account(
        self,
        organization_id: str,
        service_account_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/organizations/{organization_id}/service-accounts/{service_account_id}` — Delete an organization service account"""
        _enc_organization_id = quote(str(organization_id), safe="")
        _enc_service_account_id = quote(str(service_account_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "DELETE",
            f"/v1/organizations/{_enc_organization_id}/service-accounts/{_enc_service_account_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_service_account_federation_rule(
        self,
        organization_id: str,
        service_account_id: str,
        rule_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/organizations/{organization_id}/service-accounts/{service_account_id}/federation-rules/{rule_id}` — Delete an OIDC workload-identity trust rule"""
        _enc_organization_id = quote(str(organization_id), safe="")
        _enc_service_account_id = quote(str(service_account_id), safe="")
        _enc_rule_id = quote(str(rule_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "DELETE",
            f"/v1/organizations/{_enc_organization_id}/service-accounts/{_enc_service_account_id}/federation-rules/{_enc_rule_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_disable_service_account(
        self,
        organization_id: str,
        service_account_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/organizations/{organization_id}/service-accounts/{service_account_id}/disable` — Disable a service account and revoke active tokens"""
        _enc_organization_id = quote(str(organization_id), safe="")
        _enc_service_account_id = quote(str(service_account_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "POST",
            f"/v1/organizations/{_enc_organization_id}/service-accounts/{_enc_service_account_id}/disable",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_enable_service_account(
        self,
        organization_id: str,
        service_account_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/organizations/{organization_id}/service-accounts/{service_account_id}/enable` — Re-enable a disabled service account"""
        _enc_organization_id = quote(str(organization_id), safe="")
        _enc_service_account_id = quote(str(service_account_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "POST",
            f"/v1/organizations/{_enc_organization_id}/service-accounts/{_enc_service_account_id}/enable",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_exchange_o_auth_token(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/oauth/token` — Exchange service-account credentials or OIDC assertion for a short-lived RS256 access token"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "POST", "/v1/oauth/token", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_jwks(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /.well-known/jwks.json` — JSON Web Key Set (JWKS)"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "GET", "/.well-known/jwks.json", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_o_auth_authorization_server_metadata(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /.well-known/oauth-authorization-server` — OAuth 2.0 Authorization Server metadata (RFC 8414)"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "GET", "/.well-known/oauth-authorization-server", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_open_id_configuration(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /.well-known/openid-configuration` — OpenID Connect discovery document"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "GET", "/.well-known/openid-configuration", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_service_account(
        self,
        organization_id: str,
        service_account_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/organizations/{organization_id}/service-accounts/{service_account_id}` — Get a single organization service account"""
        _enc_organization_id = quote(str(organization_id), safe="")
        _enc_service_account_id = quote(str(service_account_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "GET",
            f"/v1/organizations/{_enc_organization_id}/service-accounts/{_enc_service_account_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_token_revocations(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /.well-known/revocations` — Paginated hashed token & service-account revocation feed"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "GET", "/.well-known/revocations", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_service_account_federation_rules(
        self,
        organization_id: str,
        service_account_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/organizations/{organization_id}/service-accounts/{service_account_id}/federation-rules` — List OIDC workload-identity trust rules for a service account"""
        _enc_organization_id = quote(str(organization_id), safe="")
        _enc_service_account_id = quote(str(service_account_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "GET",
            f"/v1/organizations/{_enc_organization_id}/service-accounts/{_enc_service_account_id}/federation-rules",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_service_account_scopes(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/service-accounts/scopes` — List valid service-account scopes"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "GET", "/v1/service-accounts/scopes", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_service_accounts(
        self,
        organization_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/organizations/{organization_id}/service-accounts` — List organization service accounts"""
        _enc_organization_id = quote(str(organization_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "GET",
            f"/v1/organizations/{_enc_organization_id}/service-accounts",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_register_o_auth_client(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/auth/oauth/register` — Dynamically register an OAuth 2.1 public or confidential client (RFC 7591)"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "POST", "/v1/auth/oauth/register", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_revoke_service_account_credential(
        self,
        organization_id: str,
        service_account_id: str,
        credential_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/organizations/{organization_id}/service-accounts/{service_account_id}/credentials/{credential_id}` — Revoke an individual service-account credential"""
        _enc_organization_id = quote(str(organization_id), safe="")
        _enc_service_account_id = quote(str(service_account_id), safe="")
        _enc_credential_id = quote(str(credential_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "DELETE",
            f"/v1/organizations/{_enc_organization_id}/service-accounts/{_enc_service_account_id}/credentials/{_enc_credential_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_service_account(
        self,
        organization_id: str,
        service_account_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PATCH /v1/organizations/{organization_id}/service-accounts/{service_account_id}` — Update a service account's metadata or scopes"""
        _enc_organization_id = quote(str(organization_id), safe="")
        _enc_service_account_id = quote(str(service_account_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._generated_auth_client.request(
            "PATCH",
            f"/v1/organizations/{_enc_organization_id}/service-accounts/{_enc_service_account_id}",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_chat_completions(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/chat/completions` — Chat Completions"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request("POST", "/v1/chat/completions", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_completion(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/completions` — Completions"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request("POST", "/v1/completions", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_embedding(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/embeddings` — Embeddings"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request("POST", "/v1/embeddings", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_hugging_face_model_metadata(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/models/hf-metadata` — Get Hf Model Metadata"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/models/hf-metadata", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_models(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/models` — List Models"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/models", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_models2(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/models` — List Models"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request("GET", "/v1/models", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_provider_models(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/openrouter/provider/models` — List Provider Models"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "GET", "/v1/openrouter/provider/models", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_regional_provider_models(
        self,
        region_scope: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/openrouter/provider/regions/{region_scope}/models` — List Regional Provider Models"""
        _enc_region_scope = quote(str(region_scope), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "GET",
            f"/v1/openrouter/provider/regions/{_enc_region_scope}/models",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_provider_chat_completions(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/openrouter/provider/chat/completions` — Provider Chat Completions"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "POST", "/v1/openrouter/provider/chat/completions", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_regional_provider_chat_completions(
        self,
        region_scope: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/openrouter/provider/regions/{region_scope}/chat/completions` — Regional Provider Chat Completions"""
        _enc_region_scope = quote(str(region_scope), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "POST",
            f"/v1/openrouter/provider/regions/{_enc_region_scope}/chat/completions",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_register_custom_model(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/models/custom` — Register Custom"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/models/custom", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_rerank_documents(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/rerank` — Rerank"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request("POST", "/v1/rerank", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_retrieve_model(
        self,
        model_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/models/{model_id}` — Retrieve Model"""
        _enc_model_id = quote(str(model_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "GET", f"/v1/models/{_enc_model_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_allocate_reseller_sub_organization_capacity(
        self,
        child_org_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/reseller/sub-organizations/{child_org_id}/allocations` — Allocate Reseller Sub Organization Capacity"""
        _enc_child_org_id = quote(str(child_org_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/reseller/sub-organizations/{_enc_child_org_id}/allocations",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_cancel_elastic_yield_scheduled_window(
        self,
        cluster_id: str,
        window_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/exchange/elastic-yield/clusters/{cluster_id}/windows/{window_id}` — Cancel Elastic Yield Scheduled Window"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        _enc_window_id = quote(str(window_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE",
            f"/v1/exchange/elastic-yield/clusters/{_enc_cluster_id}/windows/{_enc_window_id}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_certify_partner_node(
        self,
        node_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/exchange/partner-nodes/{node_id}/certify` — Certify Partner Node"""
        _enc_node_id = quote(str(node_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/exchange/partner-nodes/{_enc_node_id}/certify",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_elastic_yield_scheduled_window(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/exchange/elastic-yield/clusters/{cluster_id}/windows` — Create Elastic Yield Scheduled Window"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/exchange/elastic-yield/clusters/{_enc_cluster_id}/windows",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_grant(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/aws-connections/grants` — Create Grant"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/aws-connections/grants", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_host_enrollment_token(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/marketplace/hosts/enrollment-tokens` — Create Host Enrollment Token"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/marketplace/hosts/enrollment-tokens", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_host_recovery_token(
        self,
        host_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/marketplace/hosts/{host_id}/recovery-tokens` — Create Host Recovery Token"""
        _enc_host_id = quote(str(host_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/marketplace/hosts/{_enc_host_id}/recovery-tokens", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_marketplace_server_collection_lease(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/marketplace/servers/leases` — Create Marketplace Server Collection Lease"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/marketplace/servers/leases", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_reseller_collection_allocation(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/reseller/allocations` — Create Reseller Collection Allocation"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/reseller/allocations", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_reseller_sub_organization(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/reseller/sub-organizations` — Create Reseller Sub Organization"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/reseller/sub-organizations", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_download_grant_template(
        self,
        connection_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/aws-connections/{connection_id}/grant/template` — Download Grant Template"""
        _enc_connection_id = quote(str(connection_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/aws-connections/{_enc_connection_id}/grant/template",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_emit_reseller_sub_customer_usage(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/reseller/usage` — Emit Reseller Sub Customer Usage Route"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/reseller/usage", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_enroll_partner_node(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/exchange/partner-nodes` — Enroll Partner Node"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/exchange/partner-nodes", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_elastic_yield_policy(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/exchange/elastic-yield/clusters/{cluster_id}` — Get Elastic Yield Policy"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/exchange/elastic-yield/clusters/{_enc_cluster_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_grant(
        self,
        connection_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/aws-connections/{connection_id}/grant` — Get Grant"""
        _enc_connection_id = quote(str(connection_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/aws-connections/{_enc_connection_id}/grant", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_marketplace_host_status(
        self,
        host_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/marketplace/hosts/{host_id}` — Get Marketplace Host Status"""
        _enc_host_id = quote(str(host_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/marketplace/hosts/{_enc_host_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_reseller_commission_statement(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/reseller/commissions/statement` — Get Reseller Commission Statement Route"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/reseller/commissions/statement", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_heartbeat_partner_node(
        self,
        node_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/exchange/partner-nodes/{node_id}/heartbeat` — Heartbeat Partner Node"""
        _enc_node_id = quote(str(node_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/exchange/partner-nodes/{_enc_node_id}/heartbeat",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_lease_marketplace_server_unit(
        self,
        server_unit_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/marketplace/servers/{server_unit_id}/lease` — Lease Marketplace Server Unit"""
        _enc_server_unit_id = quote(str(server_unit_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/marketplace/servers/{_enc_server_unit_id}/lease",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_elastic_yield_scheduled_windows(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/exchange/elastic-yield/clusters/{cluster_id}/windows` — List Elastic Yield Scheduled Windows"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/exchange/elastic-yield/clusters/{_enc_cluster_id}/windows",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_listings(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/exchange/listings` — List Listings"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/exchange/listings", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_partner_nodes(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/exchange/partner-nodes` — List Partner Nodes"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/exchange/partner-nodes", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_reseller_allocations(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/reseller/allocations` — List Reseller Allocations"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/reseller/allocations", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_reseller_client_links(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/reseller/links` — List Reseller Client Links Route"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/reseller/links", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_server_marketplace_inventory(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/marketplace/servers` — List Server Marketplace Inventory"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/marketplace/servers", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_my_requests(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/exchange/access-requests` — My Requests"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/exchange/access-requests", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_preview_deal_desk_partner_pool(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/deal-desk/partner-pools/preview` — Preview Deal Desk Partner Pool"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/deal-desk/partner-pools/preview", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_reclaim_elastic_yield_cluster(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/exchange/elastic-yield/clusters/{cluster_id}/reclaim` — Reclaim Elastic Yield Cluster"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/exchange/elastic-yield/clusters/{_enc_cluster_id}/reclaim",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_reconcile_reseller_allocations(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/reseller/allocations/reconcile` — Reconcile Reseller Allocations Route"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/reseller/allocations/reconcile", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_register_grant(
        self,
        connection_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/aws-connections/{connection_id}/grant/register` — Register Grant"""
        _enc_connection_id = quote(str(connection_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/aws-connections/{_enc_connection_id}/grant/register",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_request_access(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/exchange/access-requests` — Request Access"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/exchange/access-requests", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_suspend_reseller_sub_organization(
        self,
        child_org_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/reseller/sub-organizations/{child_org_id}/suspend` — Suspend Reseller Sub Organization"""
        _enc_child_org_id = quote(str(child_org_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/reseller/sub-organizations/{_enc_child_org_id}/suspend",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_trigger_elastic_yield_cluster_kill_switch(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/exchange/elastic-yield/clusters/{cluster_id}/kill-switch` — Trigger Elastic Yield Cluster Kill Switch"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/exchange/elastic-yield/clusters/{_enc_cluster_id}/kill-switch",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_elastic_yield_policy(
        self,
        cluster_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PUT /v1/exchange/elastic-yield/clusters/{cluster_id}` — Update Elastic Yield Policy"""
        _enc_cluster_id = quote(str(cluster_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PUT",
            f"/v1/exchange/elastic-yield/clusters/{_enc_cluster_id}",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_marketplace_host_pricing(
        self,
        host_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PUT /v1/marketplace/hosts/{host_id}/pricing` — Update Marketplace Host Pricing"""
        _enc_host_id = quote(str(host_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PUT",
            f"/v1/marketplace/hosts/{_enc_host_id}/pricing",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_upsert_reseller_client_link(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/reseller/links` — Upsert Reseller Client Link Route"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/reseller/links", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_withdraw_partner_node(
        self,
        node_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/exchange/partner-nodes/{node_id}` — Withdraw Partner Node"""
        _enc_node_id = quote(str(node_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/exchange/partner-nodes/{_enc_node_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_approve_plan(
        self,
        plan_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/auto/plans/{plan_id}/approve` — Approve Plan"""
        _enc_plan_id = quote(str(plan_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/training/auto/plans/{_enc_plan_id}/approve",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_approve_plan2(
        self,
        plan_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/plans/{plan_id}:approve` — Approve Plan"""
        _enc_plan_id = quote(str(plan_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/training/plans/{_enc_plan_id}:approve", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_cancel_job(
        self,
        job_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/jobs/{job_id}:cancel` — Cancel Job"""
        _enc_job_id = quote(str(job_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/training/jobs/{_enc_job_id}:cancel", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_cancel_training_future(
        self,
        future_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/futures/{future_id}/cancel` — Cancel Training Future"""
        _enc_future_id = quote(str(future_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "POST", f"/v1/training/futures/{_enc_future_id}/cancel", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_close_primitive_session(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/training/primitives/sessions/{session_id}` — Close Primitive Session"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/training/primitives/sessions/{_enc_session_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_complete_dataset_upload(
        self,
        dataset_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/datasets/{dataset_id}:complete-upload` — Complete Dataset Upload"""
        _enc_dataset_id = quote(str(dataset_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/training/datasets/{_enc_dataset_id}:complete-upload",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_control_generation_run(
        self,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/generation-runs/{run_id}/control` — Control Generation Run"""
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/training/generation-runs/{_enc_run_id}/control",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_control_trial(
        self,
        plan_id: str,
        job_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/auto/plans/{plan_id}/trials/{job_id}/control` — Control Trial"""
        _enc_plan_id = quote(str(plan_id), safe="")
        _enc_job_id = quote(str(job_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/training/auto/plans/{_enc_plan_id}/trials/{_enc_job_id}/control",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_dataset(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/datasets` — Create Dataset"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/datasets", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_evaluator(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/evaluators` — Create Evaluator"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/evaluators", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_generation_run(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/generation-runs` — Create Generation Run"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/generation-runs", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_plan(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/auto/plans` — Create Plan"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/auto/plans", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_plan2(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/plans` — Create Plan"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/plans", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_training_job(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/jobs` — Submit Job"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/jobs", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_training_session(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/sessions` — Create Training Session"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "POST", "/v1/training/sessions", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_volume(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/volumes` — Create Volume"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/volumes", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_trace(
        self,
        trace_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/traces/{trace_id}` — Delete Trace"""
        _enc_trace_id = quote(str(trace_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/traces/{_enc_trace_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_training_session(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/training/sessions/{session_id}` — Delete Training Session"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "DELETE", f"/v1/training/sessions/{_enc_session_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_volume(
        self,
        volume_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/volumes/{volume_id}` — Delete Volume"""
        _enc_volume_id = quote(str(volume_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/volumes/{_enc_volume_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_deploy_job_checkpoint(
        self,
        job_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/jobs/{job_id}:deploy` — Deploy Job Checkpoint"""
        _enc_job_id = quote(str(job_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/training/jobs/{_enc_job_id}:deploy", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_erase_tenant_traces(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/traces` — Erase Tenant Traces"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("DELETE", "/v1/traces", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_execute_async_rl_step(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/async-rl/step` — Execute Async Rl Step"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/async-rl/step", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_execute_pinned_rollouts(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/rl/rollouts` — Execute Pinned Rollouts"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "POST", "/v1/rl/rollouts", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_export_traces_to_rollouts(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/traces:export-rollouts` — Export Traces To Rollouts"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/traces:export-rollouts", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_generate(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/dataset-generations` — Generate"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/dataset-generations", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_activation_request(
        self,
        request_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/activation-requests/{request_id}` — Get Activation Request"""
        _enc_request_id = quote(str(request_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/activation-requests/{_enc_request_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_artifact(
        self,
        artifact_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/artifacts/{artifact_id}` — Get Artifact"""
        _enc_artifact_id = quote(str(artifact_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/artifacts/{_enc_artifact_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_async_rl_capabilities(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/async-rl/capabilities` — Get Async Rl Capabilities"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/training/async-rl/capabilities", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_card(
        self,
        dataset_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/datasets/{dataset_id}/card` — Get Card"""
        _enc_dataset_id = quote(str(dataset_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/datasets/{_enc_dataset_id}/card", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_dataset(
        self,
        dataset_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/datasets/{dataset_id}` — Get Dataset"""
        _enc_dataset_id = quote(str(dataset_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/datasets/{_enc_dataset_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_dataset_upload_endpoint(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/datasets:upload-endpoint` — Get Dataset Upload Endpoint"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/datasets:upload-endpoint", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_environment(
        self,
        env_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/environments/{env_id}` — Get Environment"""
        _enc_env_id = quote(str(env_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/environments/{_enc_env_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_evaluation_leaderboard(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/evaluations/leaderboard` — Get Evaluation Leaderboard"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/evaluations/leaderboard", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_evaluator(
        self,
        evaluator_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/evaluators/{evaluator_id}` — Get Evaluator"""
        _enc_evaluator_id = quote(str(evaluator_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/evaluators/{_enc_evaluator_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_generation(
        self,
        generation_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/dataset-generations/{generation_id}` — Get Generation"""
        _enc_generation_id = quote(str(generation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/dataset-generations/{_enc_generation_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_generation_run(
        self,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/generation-runs/{run_id}` — Get Generation Run"""
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/generation-runs/{_enc_run_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_hosted_evaluation(
        self,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/evaluations/hosted/{run_id}` — Get Hosted Evaluation"""
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/evaluations/hosted/{_enc_run_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_import(
        self,
        import_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/dataset-imports/{import_id}` — Get Import"""
        _enc_import_id = quote(str(import_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/dataset-imports/{_enc_import_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_job_checkpoints(
        self,
        job_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/jobs/{job_id}/checkpoints` — Get Job Checkpoints"""
        _enc_job_id = quote(str(job_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/jobs/{_enc_job_id}/checkpoints", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_job_events(
        self,
        job_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/jobs/{job_id}/events` — Get Job Events"""
        _enc_job_id = quote(str(job_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/jobs/{_enc_job_id}/events", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_job_report(
        self,
        job_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/jobs/{job_id}/report` — Get Job Report"""
        _enc_job_id = quote(str(job_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/jobs/{_enc_job_id}/report", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_job_reward_curve(
        self,
        job_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/jobs/{job_id}/reward-curve` — Get Job Reward Curve"""
        _enc_job_id = quote(str(job_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/jobs/{_enc_job_id}/reward-curve", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_job_scoreboard(
        self,
        job_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/jobs/{job_id}/scoreboard` — Get Job Scoreboard"""
        _enc_job_id = quote(str(job_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/jobs/{_enc_job_id}/scoreboard", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_plan(
        self,
        plan_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/auto/plans/{plan_id}` — Get Plan"""
        _enc_plan_id = quote(str(plan_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/auto/plans/{_enc_plan_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_plan2(
        self,
        plan_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/plans/{plan_id}` — Get Plan"""
        _enc_plan_id = quote(str(plan_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/plans/{_enc_plan_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_policy(
        self,
        dataset_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/datasets/{dataset_id}/policy` — Get Policy"""
        _enc_dataset_id = quote(str(dataset_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/datasets/{_enc_dataset_id}/policy", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_preview(
        self,
        import_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/dataset-imports/previews/{import_id}` — Get Preview"""
        _enc_import_id = quote(str(import_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/dataset-imports/previews/{_enc_import_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_primitive_capabilities(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/primitives/capabilities` — Get Primitive Capabilities"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/training/primitives/capabilities", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_primitive_session(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/primitives/sessions/{session_id}` — Get Primitive Session"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/primitives/sessions/{_enc_session_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_reports(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/evals/reports` — Get Reports"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/evals/reports", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_rollout_batch_receipt(
        self,
        batch_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/rl/rollouts/{batch_id}/receipt` — Get Rollout Batch Receipt"""
        _enc_batch_id = quote(str(batch_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "GET", f"/v1/rl/rollouts/{_enc_batch_id}/receipt", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_rollout_pool_status(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/rl/rollouts/pool` — Get Rollout Pool Status"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request("GET", "/v1/rl/rollouts/pool", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_trace(
        self,
        trace_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/traces/{trace_id}` — Get Trace"""
        _enc_trace_id = quote(str(trace_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/traces/{_enc_trace_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_training_capabilities(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/capabilities` — Get Training Capabilities"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "GET", "/v1/training/capabilities", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_training_future(
        self,
        future_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/futures/{future_id}` — Get Training Future"""
        _enc_future_id = quote(str(future_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "GET", f"/v1/training/futures/{_enc_future_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_training_job(
        self,
        job_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/jobs/{job_id}` — Get Job"""
        _enc_job_id = quote(str(job_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/jobs/{_enc_job_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_training_session(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/sessions/{session_id}` — Get Training Session"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "GET", f"/v1/training/sessions/{_enc_session_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_grant_policy(
        self,
        dataset_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/datasets/{dataset_id}/policy` — Grant Policy"""
        _enc_dataset_id = quote(str(dataset_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/training/datasets/{_enc_dataset_id}/policy",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_ingest_trace(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/traces` — Ingest Trace"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/traces", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_artifacts(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/artifacts` — List Artifacts"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/training/artifacts", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_datasets(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/datasets` — List Datasets"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/training/datasets", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_environments(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/environments` — List Environments"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/environments", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_evaluators(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/evaluators` — List Evaluators"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/evaluators", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_hosted_evaluations(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/evaluations/hosted` — List Hosted Evaluations"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/evaluations/hosted", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_plans(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/plans` — List Plans"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/training/plans", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_primitive_session_checkpoints(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/primitives/sessions/{session_id}/checkpoints` — List Primitive Session Checkpoints"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/training/primitives/sessions/{_enc_session_id}/checkpoints",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_primitive_session_futures(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/primitives/sessions/{session_id}/futures` — List Primitive Session Futures"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/training/primitives/sessions/{_enc_session_id}/futures",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_primitive_sessions(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/primitives/sessions` — List Primitive Sessions"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/training/primitives/sessions", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_traces(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/traces` — List Traces"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/traces", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_training_jobs(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/jobs` — List Jobs"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/training/jobs", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_training_session_checkpoints(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/sessions/{session_id}/checkpoints` — List Training Session Checkpoints"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "GET", f"/v1/training/sessions/{_enc_session_id}/checkpoints", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_training_session_futures(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/sessions/{session_id}/futures` — List Training Session Futures"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "GET", f"/v1/training/sessions/{_enc_session_id}/futures", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_training_sessions(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/sessions` — List Training Sessions"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request("GET", "/v1/training/sessions", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_trials(
        self,
        plan_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/auto/plans/{plan_id}/trials` — List Trials"""
        _enc_plan_id = quote(str(plan_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/auto/plans/{_enc_plan_id}/trials", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_volumes(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/volumes` — List Volumes"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/volumes", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_park_primitive_session(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/primitives/sessions/{session_id}:park` — Park Primitive Session"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/training/primitives/sessions/{_enc_session_id}:park",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_park_training_session(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/sessions/{session_id}/park` — Park Training Session"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "POST",
            f"/v1/training/sessions/{_enc_session_id}/park",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_pause_job(
        self,
        job_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/jobs/{job_id}:pause` — Pause Job"""
        _enc_job_id = quote(str(job_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/training/jobs/{_enc_job_id}:pause", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_post_report(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/evals/reports` — Post Report"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/evals/reports", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_preview_evidence(
        self,
        import_id: str,
        name: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/dataset-imports/previews/{import_id}/evidence/{name}` — Preview Evidence"""
        _enc_import_id = quote(str(import_id), safe="")
        _enc_name = quote(str(name), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/training/dataset-imports/previews/{_enc_import_id}/evidence/{_enc_name}",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_preview_import(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/dataset-imports/preview` — Preview Import"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/dataset-imports/preview", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_preview_recipes(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/auto/preview` — Preview Recipes"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/auto/preview", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_promote_adapter(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/promote-adapter` — Promote Adapter"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/promote-adapter", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_promote_artifact(
        self,
        artifact_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/artifacts/{artifact_id}:promote` — Promote Artifact"""
        _enc_artifact_id = quote(str(artifact_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/training/artifacts/{_enc_artifact_id}:promote",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_promote_trace(
        self,
        trace_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/traces/{trace_id}/promote` — Promote Trace"""
        _enc_trace_id = quote(str(trace_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/traces/{_enc_trace_id}/promote", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_publish_generation_run(
        self,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/generation-runs/{run_id}/publish` — Publish Generation Run"""
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/training/generation-runs/{_enc_run_id}/publish", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_purge_expired_traces(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/traces:purge-expired` — Purge Expired Traces"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/traces:purge-expired", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_register_environment(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/environments` — Register Environment"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/environments", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_register_import(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/dataset-imports` — Register Import"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/dataset-imports", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_render_dataset_samples(
        self,
        dataset_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/training/datasets/{dataset_id}/render-samples` — Render Dataset Samples"""
        _enc_dataset_id = quote(str(dataset_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/training/datasets/{_enc_dataset_id}/render-samples", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_resume_job(
        self,
        job_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/jobs/{job_id}:resume` — Resume Job"""
        _enc_job_id = quote(str(job_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/training/jobs/{_enc_job_id}:resume", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_resume_primitive_session(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/primitives/sessions/{session_id}:resume` — Resume Primitive Session"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/training/primitives/sessions/{_enc_session_id}:resume",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_resume_training_session(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/sessions/{session_id}/resume` — Resume Training Session"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "POST",
            f"/v1/training/sessions/{_enc_session_id}/resume",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_review_extraction(
        self,
        import_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/dataset-imports/previews/{import_id}/extraction-review` — Review Extraction"""
        _enc_import_id = quote(str(import_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/training/dataset-imports/previews/{_enc_import_id}/extraction-review",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_review_generation(
        self,
        generation_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/dataset-generations/{generation_id}/decisions` — Review Generation"""
        _enc_generation_id = quote(str(generation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/training/dataset-generations/{_enc_generation_id}/decisions",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_run_hosted_evaluation(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/evaluations/hosted` — Run Hosted Evaluation"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/evaluations/hosted", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_score_non_generative(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/evaluations` — Score Non Generative"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/evaluations", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_select_plan_winner(
        self,
        plan_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/plans/{plan_id}:select-winner` — Select Plan Winner"""
        _enc_plan_id = quote(str(plan_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/training/plans/{_enc_plan_id}:select-winner",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_session_forward_backward(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/sessions/{session_id}/forward_backward` — Session Forward Backward"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "POST",
            f"/v1/training/sessions/{_enc_session_id}/forward_backward",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_session_load_state(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/sessions/{session_id}/load_state` — Session Load State"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "POST",
            f"/v1/training/sessions/{_enc_session_id}/load_state",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_session_optim_step(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/sessions/{session_id}/optim_step` — Session Optim Step"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "POST",
            f"/v1/training/sessions/{_enc_session_id}/optim_step",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_session_sample(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/sessions/{session_id}/sample` — Session Sample"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "POST",
            f"/v1/training/sessions/{_enc_session_id}/sample",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_session_save_state(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/sessions/{session_id}/save_state` — Session Save State"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "POST",
            f"/v1/training/sessions/{_enc_session_id}/save_state",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_session_save_weights_for_sampler(
        self,
        session_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/sessions/{session_id}/save_weights_for_sampler` — Session Save Weights For Sampler"""
        _enc_session_id = quote(str(session_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "POST",
            f"/v1/training/sessions/{_enc_session_id}/save_weights_for_sampler",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_submit_agentic_rl(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/agentic-rl` — Submit Agentic Rl"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/agentic-rl", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_submit_by_kind(
        self,
        kind: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/{kind}` — Submit By Kind"""
        _enc_kind = quote(str(kind), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/training/{_enc_kind}", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_submit_cpt(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/cpt` — Submit Cpt"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/cpt", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_submit_plan(
        self,
        plan_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/auto/plans/{plan_id}/submit` — Submit Plan"""
        _enc_plan_id = quote(str(plan_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/training/auto/plans/{_enc_plan_id}/submit", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_submit_plan2(
        self,
        plan_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/plans/{plan_id}:submit` — Submit Plan"""
        _enc_plan_id = quote(str(plan_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/training/plans/{_enc_plan_id}:submit", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_submit_plan_sweep(
        self,
        plan_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/plans/{plan_id}:submit-sweep` — Submit Plan Sweep"""
        _enc_plan_id = quote(str(plan_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/training/plans/{_enc_plan_id}:submit-sweep", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_submit_pretrain(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/pretrain` — Submit Pretrain"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/pretrain", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_submit_rft(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/rft` — Submit Rft"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/rft", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_submit_rl(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/rl` — Submit Rl"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/rl", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_submit_sft(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/sft` — Submit Sft"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/training/sft", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_sync_policy_revision_to_rollout_pool(
        self,
        revision_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/rl/policy-revisions/{revision_id}/sync` — Sync Policy Revision To Rollout Pool"""
        _enc_revision_id = quote(str(revision_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "POST",
            f"/v1/rl/policy-revisions/{_enc_revision_id}/sync",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_trace_consent(
        self,
        trace_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PATCH /v1/traces/{trace_id}/consent` — Update Trace Consent"""
        _enc_trace_id = quote(str(trace_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PATCH", f"/v1/traces/{_enc_trace_id}/consent", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_upload_endpoint(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/training/dataset-imports/upload-endpoint` — Upload Endpoint"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            "/v1/training/dataset-imports/upload-endpoint",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_validate_evaluator(
        self,
        evaluator_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/evaluators/{evaluator_id}:validate` — Validate Evaluator"""
        _enc_evaluator_id = quote(str(evaluator_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/evaluators/{_enc_evaluator_id}:validate",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_check_customer_reservation_capacity(
        self,
        reservation_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/reservations/{reservation_id}/check` — Check Customer Reservation Capacity"""
        _enc_reservation_id = quote(str(reservation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/reservations/{_enc_reservation_id}/check",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_customer_reservation(
        self,
        reservation_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/reservations/{reservation_id}` — Get Customer Reservation"""
        _enc_reservation_id = quote(str(reservation_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/reservations/{_enc_reservation_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_customer_reservations(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/reservations` — List Customer Reservations"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/reservations", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_checkpoint_sandbox(
        self,
        sandbox_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/sandboxes/{sandbox_id}/checkpoint` — Checkpoint Sandbox"""
        _enc_sandbox_id = quote(str(sandbox_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/sandboxes/{_enc_sandbox_id}/checkpoint", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_sandbox(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/sandboxes` — Create Sandbox"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/sandboxes", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_sandbox_network(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/sandboxes/networks` — Create Sandbox Network"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/sandboxes/networks", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_sandbox_ssh_token(
        self,
        sandbox_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/sandboxes/{sandbox_id}/ssh-token` — Create Sandbox Ssh Token"""
        _enc_sandbox_id = quote(str(sandbox_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/sandboxes/{_enc_sandbox_id}/ssh-token", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_sandbox_tunnel(
        self,
        sandbox_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/sandboxes/{sandbox_id}/tunnels` — Create Sandbox Tunnel"""
        _enc_sandbox_id = quote(str(sandbox_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/sandboxes/{_enc_sandbox_id}/tunnels", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_sandbox(
        self,
        sandbox_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/sandboxes/{sandbox_id}` — Terminate Sandbox"""
        _enc_sandbox_id = quote(str(sandbox_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/sandboxes/{_enc_sandbox_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_exec_sandbox(
        self,
        sandbox_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/sandboxes/{sandbox_id}/exec` — Exec Sandbox"""
        _enc_sandbox_id = quote(str(sandbox_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/sandboxes/{_enc_sandbox_id}/exec", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_fork_sandbox(
        self,
        sandbox_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/sandboxes/{sandbox_id}/fork` — Fork Sandbox"""
        _enc_sandbox_id = quote(str(sandbox_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/sandboxes/{_enc_sandbox_id}/fork", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_sandbox(
        self,
        sandbox_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/sandboxes/{sandbox_id}` — Get Sandbox"""
        _enc_sandbox_id = quote(str(sandbox_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/sandboxes/{_enc_sandbox_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_sandbox_capabilities(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/sandboxes/capabilities` — Get Sandbox Capabilities"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/sandboxes/capabilities", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_sandbox_networks(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/sandboxes/networks` — List Sandbox Networks"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/sandboxes/networks", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_sandbox_tunnels(
        self,
        sandbox_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/sandboxes/{sandbox_id}/tunnels` — List Sandbox Tunnels"""
        _enc_sandbox_id = quote(str(sandbox_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/sandboxes/{_enc_sandbox_id}/tunnels", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_sandboxes(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/sandboxes` — List Sandboxes"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/sandboxes", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_pause_sandbox(
        self,
        sandbox_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/sandboxes/{sandbox_id}/pause` — Pause Sandbox"""
        _enc_sandbox_id = quote(str(sandbox_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/sandboxes/{_enc_sandbox_id}/pause", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_resume_sandbox(
        self,
        sandbox_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/sandboxes/{sandbox_id}/resume` — Resume Sandbox"""
        _enc_sandbox_id = quote(str(sandbox_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/sandboxes/{_enc_sandbox_id}/resume", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_snapshot_sandbox(
        self,
        sandbox_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/sandboxes/{sandbox_id}/snapshot` — Snapshot Sandbox"""
        _enc_sandbox_id = quote(str(sandbox_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/sandboxes/{_enc_sandbox_id}/snapshot", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_upgrade_sandbox_openshell(
        self,
        sandbox_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/sandboxes/{sandbox_id}/upgrade-openshell` — Upgrade Sandbox Openshell"""
        _enc_sandbox_id = quote(str(sandbox_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/sandboxes/{_enc_sandbox_id}/upgrade-openshell",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_secops_alert(
        self,
        route_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/secops/alerts/routes/{route_id}` — Delete Secops Alert Route"""
        _enc_route_id = quote(str(route_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/secops/alerts/routes/{_enc_route_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_secops_connector_binding(
        self,
        vendor: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/secops/connectors/{vendor}` — Delete Secops Connector Binding"""
        _enc_vendor = quote(str(vendor), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/secops/connectors/{_enc_vendor}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_dispatch_soc_lora_rl_batch(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/secops/rl/dispatch` — Dispatch Soc Lora Rl Batch"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/secops/rl/dispatch", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_download_mssp_fleet_cogs_csv(
        self,
        partner_org_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/templates/mssp-fleet/{partner_org_id}/cogs.csv` — Download Mssp Fleet Cogs Csv"""
        _enc_partner_org_id = quote(str(partner_org_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/templates/mssp-fleet/{_enc_partner_org_id}/cogs.csv",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_emit_and_dispatch_secops_storage_snapshot(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/secops/lake/metering/snapshot` — Emit And Dispatch Secops Storage Snapshot"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/secops/lake/metering/snapshot", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_mssp_fleet_overview(
        self,
        partner_org_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/templates/mssp-fleet/{partner_org_id}/overview` — Get Mssp Fleet Overview"""
        _enc_partner_org_id = quote(str(partner_org_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/templates/mssp-fleet/{_enc_partner_org_id}/overview",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_mssp_white_label_client_dossier(
        self,
        partner_org_id: str,
        child_org_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/templates/mssp-fleet/{partner_org_id}/clients/{child_org_id}/white-label-dossier` — Get Mssp White Label Client Dossier"""
        _enc_partner_org_id = quote(str(partner_org_id), safe="")
        _enc_child_org_id = quote(str(child_org_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET",
            f"/v1/templates/mssp-fleet/{_enc_partner_org_id}/clients/{_enc_child_org_id}/white-label-dossier",
            params=params,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_secops_lake_metering(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/secops/lake/metering` — Get Secops Lake Metering"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/secops/lake/metering", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_ingest_ai_fleet_telemetry(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/secops/ingest/ai-fleet` — Ingest Ai Fleet Telemetry"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/secops/ingest/ai-fleet", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_ingest_ocsf_events(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/secops/ingest/ocsf` — Ingest Ocsf Events"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/secops/ingest/ocsf", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_secops_alert_dispatches(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/secops/alerts/dispatches` — List Secops Alert Dispatches"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/secops/alerts/dispatches", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_secops_alert_routes(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/secops/alerts/routes` — List Secops Alert Routes"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/secops/alerts/routes", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_secops_connector_bindings(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/secops/connectors` — List Secops Connector Bindings"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/secops/connectors", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_soc_lora_rl_dispatches(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/secops/rl/dispatches` — List Soc Lora Rl Dispatches"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/secops/rl/dispatches", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_publish_mssp_partner_private_template(
        self,
        partner_org_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates/mssp-fleet/{partner_org_id}/templates:publish-private` — Publish Mssp Partner Private Template"""
        _enc_partner_org_id = quote(str(partner_org_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/templates/mssp-fleet/{_enc_partner_org_id}/templates:publish-private",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_pull_ocsf_bucket_jsonl(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/secops/ingest/bucket-pull` — Pull Ocsf Bucket Jsonl"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/secops/ingest/bucket-pull", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_qualify_soc_lora_rl_batch(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/secops/rl/qualify` — Qualify Soc Lora Rl Batch"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/secops/rl/qualify", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_query_secops_lake_alerts(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/secops/lake/alerts` — Query Secops Lake Alerts"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/secops/lake/alerts", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_query_secops_lake_events(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/secops/lake/events` — Query Secops Lake Events"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/secops/lake/events", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_register_mssp_managed_client(
        self,
        partner_org_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates/mssp-fleet/{partner_org_id}/clients` — Register Mssp Managed Client"""
        _enc_partner_org_id = quote(str(partner_org_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/templates/mssp-fleet/{_enc_partner_org_id}/clients",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_replay_secops_alert_dispatches(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/secops/alerts/dispatches:replay` — Replay Secops Alert Dispatches"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/secops/alerts/dispatches:replay", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_replay_secops_lake_lago_outbox(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/secops/lake/metering/replay` — Replay Secops Lake Billing Outbox"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/secops/lake/metering/replay", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_rollback_mssp_fleet_clients(
        self,
        partner_org_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates/mssp-fleet/{partner_org_id}:rollback` — Rollback Mssp Fleet Clients"""
        _enc_partner_org_id = quote(str(partner_org_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/templates/mssp-fleet/{_enc_partner_org_id}:rollback",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_run_secops_purple_team_validation(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/secops/purple-team/validate` — Run Secops Purple Team Validation"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/secops/purple-team/validate", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_test_secops_connector_binding(
        self,
        vendor: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/secops/connectors/{vendor}/test` — Test Secops Connector Binding"""
        _enc_vendor = quote(str(vendor), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/secops/connectors/{_enc_vendor}/test", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_upgrade_mssp_fleet_stage(
        self,
        partner_org_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/templates/mssp-fleet/{partner_org_id}:upgrade` — Upgrade Mssp Fleet Stage"""
        _enc_partner_org_id = quote(str(partner_org_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/templates/mssp-fleet/{_enc_partner_org_id}:upgrade",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_upsert_secops_alert(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/secops/alerts/routes` — Upsert Secops Alert Route"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/secops/alerts/routes", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_upsert_secops_connector_binding(
        self,
        vendor: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PUT /v1/secops/connectors/{vendor}` — Upsert Secops Connector Binding"""
        _enc_vendor = quote(str(vendor), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PUT", f"/v1/secops/connectors/{_enc_vendor}", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_activate_model_factory(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/billing/model-factory/activate` — Activate Model Factory"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/billing/model-factory/activate", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_check_usage_authorization(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/usage/authorization-check` — Post Authorization Check"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/usage/authorization-check", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_complete_onboarding(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/onboarding/complete` — Complete Onboarding"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/onboarding/complete", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_anthropic_message(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/messages` — Anthropic Messages"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request("POST", "/v1/messages", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_api_key(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/keys` — Create Key"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/keys", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_org_audit_log_sink(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/audit/sinks` — Create Org Audit Sink"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/audit/sinks", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_organization(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/organization` — Create Organization"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/organization", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_organization_service_account(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/organization/service-accounts` — Create Organization Service Account"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/organization/service-accounts", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_prepaid_top_up(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/billing/top-ups` — Create Prepaid Top Up"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/billing/top-ups", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_create_support_request(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/support/requests` — Create Support Request"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/support/requests", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_api_key(
        self,
        key_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/keys/{key_id}` — Delete Key"""
        _enc_key_id = quote(str(key_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/keys/{_enc_key_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_org_audit_log_sink(
        self,
        sink_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/audit/sinks/{sink_id}` — Delete Org Audit Sink"""
        _enc_sink_id = quote(str(sink_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/audit/sinks/{_enc_sink_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_delete_organization_service_account_resource(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`DELETE /v1/organization/service-accounts/{path}` — Delete Organization Service Account Resource"""
        _enc_path = quote(str(path), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "DELETE", f"/v1/organization/service-accounts/{_enc_path}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_enroll_hostd(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/hostd/enroll` — Enroll Hostd"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/hostd/enroll", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_export_audit_log(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/audit/export` — Export Audit"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/audit/export", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_export_usage_csv(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/usage/export` — Export Usage"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/usage/export", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_flush_org_audit_log_sinks(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/audit/sinks/flush` — Flush Org Audit Sinks"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/audit/sinks/flush", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_billing_tier_and_credits(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/billing/tier-and-credits` — Get Billing Tier And Credits"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/billing/tier-and-credits", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_bootstrap(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/bootstrap` — Get Bootstrap"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/bootstrap", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_copy_settings(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/settings/copy` — Get Copy Settings"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/settings/copy", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_entitlements_summary(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/access-control/entitlements/summary` — Get Self Entitlement Summary"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/access-control/entitlements/summary", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_governance_policy(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/governance/policy` — Get Governance"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/governance/policy", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_health(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /health` — Health"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/health", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_omni_router_runtime_status(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/router/runtime-status` — Get Omni Router Runtime Status"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request(
            "GET", "/v1/router/runtime-status", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_onboarding_status(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/onboarding/status` — Get Status"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/onboarding/status", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_org_audit_log_config(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/audit/config` — Get Org Audit Config"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/audit/config", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_organization_enrollment_policy(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/organization/enrollment-policy` — Get Organization Enrollment Policy"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/organization/enrollment-policy", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_organization_residency_policy(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/organization/residency-policy` — Get Organization Residency Policy"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/organization/residency-policy", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_organization_service_account_resource(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/organization/service-accounts/{path}` — Get Organization Service Account Resource"""
        _enc_path = quote(str(path), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/organization/service-accounts/{_enc_path}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_organization_settings(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/settings/organization` — Get Organization Settings"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/settings/organization", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_prepaid_billing(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/billing/prepaid` — Get Prepaid Billing"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/billing/prepaid", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_public_cluster_catalog(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/catalog/clusters` — Get Public Cluster Catalog"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/catalog/clusters", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_public_status(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/status/public` — Public Status"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/status/public", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_quota_webhook_status(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/webhooks/quota` — Get Quota Webhook Status"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/webhooks/quota", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_routing_policy(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/policies/routing` — Get Policy"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/policies/routing", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_support_request(
        self,
        support_request_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/support/requests/{support_request_id}` — Get Support Request"""
        _enc_support_request_id = quote(str(support_request_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/support/requests/{_enc_support_request_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_usage_quota(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/usage/quota` — Get Quota Ledger"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/usage/quota", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_usage_run_receipt(
        self,
        run_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/usage/runs/{run_id}` — Get Run Usage"""
        _enc_run_id = quote(str(run_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", f"/v1/usage/runs/{_enc_run_id}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_get_usage_summary(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/usage` — Get Usage"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/usage", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_health(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /health` — Health"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request("GET", "/health", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_ingest_org_audit_log_events(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/audit/events` — Ingest Org Audit Events"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/audit/events", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_api_keys(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/keys` — List Keys"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/keys", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_org_audit_log_sinks(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/audit/sinks` — List Org Audit Sinks"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/audit/sinks", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_organization_service_accounts(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/organization/service-accounts` — List Organization Service Accounts"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/organization/service-accounts", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_support_requests(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/support/requests` — List Support Requests"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "GET", "/v1/support/requests", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_list_usage_alerts(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/usage/alerts` — Get Usage Alerts"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/usage/alerts", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_localize_copy_settings(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/settings/copy/localize` — Localize Copy Settings"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/settings/copy/localize", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_patch_organization_service_account_resource(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PATCH /v1/organization/service-accounts/{path}` — Patch Organization Service Account Resource"""
        _enc_path = quote(str(path), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PATCH", f"/v1/organization/service-accounts/{_enc_path}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_post_organization_service_account_resource(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/organization/service-accounts/{path}` — Post Organization Service Account Resource"""
        _enc_path = quote(str(path), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/organization/service-accounts/{_enc_path}", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_public_status_banner(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/status/banner` — Public Status Banner"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/status/banner", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_query_org_audit_log_events(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/audit/events` — Query Org Audit Events"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/audit/events", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_ready2(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /ready` — Ready"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._client.request("GET", "/ready", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_record_hostd_heartbeat(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/hostd/heartbeat` — Record Hostd Heartbeat"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/hostd/heartbeat", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_recover_hostd_certificate(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/hostd/cert/recover` — Recover Hostd Certificate"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/hostd/cert/recover", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_register_quota_webhook(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/webhooks/quota` — Register Quota Webhook"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/webhooks/quota", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_renew_hostd_certificate(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/hostd/cert/renew` — Renew Hostd Certificate"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/hostd/cert/renew", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_request_hostd_physical_challenge(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/hostd/challenges/request` — Request Hostd Physical Challenge"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/hostd/challenges/request", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_request_hostd_recovery_nonce(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/hostd/cert/recover-nonce` — Request Hostd Recovery Nonce"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/hostd/cert/recover-nonce", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_stream_control_plane_events(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`GET /v1/events/stream` — Stream Control Plane Events"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request("GET", "/v1/events/stream", params=params, headers=req_headers or None)
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_submit_hostd_physical_challenge(
        self,
        challenge_id: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/hostd/challenges/{challenge_id}/submit` — Submit Hostd Physical Challenge"""
        _enc_challenge_id = quote(str(challenge_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST",
            f"/v1/hostd/challenges/{_enc_challenge_id}/submit",
            params=params,
            json=body,
            headers=req_headers or None,
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_test_quota_webhook(
        self,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/webhooks/quota/test` — Test Quota Webhook"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", "/v1/webhooks/quota/test", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_governance_policy(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PUT /v1/governance/policy` — Put Governance"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PUT", "/v1/governance/policy", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_org_audit_log_config(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PUT /v1/audit/config` — Update Org Audit Config"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PUT", "/v1/audit/config", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_organization_residency_policy(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PUT /v1/organization/residency-policy` — Update Organization Residency Policy"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PUT", "/v1/organization/residency-policy", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_organization_settings(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PATCH /v1/settings/organization` — Update Organization Settings"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PATCH", "/v1/settings/organization", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_update_routing_policy(
        self,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`PUT /v1/policies/routing` — Put Policy"""
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "PUT", "/v1/policies/routing", params=params, json=body, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text

    async def op_verify_org_audit_log_sink(
        self,
        sink_id: str,
        *,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        """`POST /v1/audit/sinks/{sink_id}/verify` — Verify Org Audit Sink"""
        _enc_sink_id = quote(str(sink_id), safe="")
        req_headers = dict(headers) if headers else {}
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        resp = await self._grid_client.request(
            "POST", f"/v1/audit/sinks/{_enc_sink_id}/verify", params=params, headers=req_headers or None
        )
        resp.raise_for_status()
        if not resp.content or resp.status_code == 204:
            return {}
        ctype = resp.headers.get("content-type", "")
        return resp.json() if "json" in ctype else resp.text
