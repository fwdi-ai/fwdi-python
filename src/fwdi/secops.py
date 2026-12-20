"""Forward SecOps (`pack:secops`) Python SDK sub-clients and `fwdi secops` CLI subgroup.

Covers:
- OCSF 1.1.0 SIEM-Lite data plane (`ingest_ocsf`, `ingest_ai_fleet`, `query_lake`, `export_lake`,
  `crypto_shred_tenant`)
- AI Fleet containment & rollback (`quarantine_agent`, `unquarantine_agent`)
- Sovereign Security LoRA RL Flywheel qualification (`qualify_soc_rl`)
- Continuous `pack:secops` x `pack:finsec` DORA TLPT / BACEN 4893 Purple-Team validation
  (`validate_purple_team`)
- MSSP multi-tenant fleet control plane (`mssp_overview`, `mssp_register_client`, `mssp_upgrade`,
  `mssp_rollback`, `mssp_cogs_csv`, `mssp_white_label_dossier`, `mssp_publish_private_template`)
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
import yaml

PACK_GRANT_ENVELOPE_HEADER = "X-Fwdi-Pack-Grant-Envelope"
CHILD_DELEGATION_ENVELOPE_HEADER = "X-Fwdi-Mssp-Child-Delegation-Envelope"


def _require_non_empty(name: str, value: str) -> str:
    clean = value.strip()
    if not clean:
        raise ValueError(f"{name} must be a non-empty string.")
    return clean


def _build_secops_headers(
    *,
    idempotency_key: str | None = None,
    pack_grant_envelope: str | None = None,
    child_delegation_envelope: str | None = None,
) -> dict[str, str] | None:
    headers: dict[str, str] = {}
    if idempotency_key and idempotency_key.strip():
        headers["Idempotency-Key"] = idempotency_key.strip()
    if pack_grant_envelope and pack_grant_envelope.strip():
        headers[PACK_GRANT_ENVELOPE_HEADER] = pack_grant_envelope.strip()
    if child_delegation_envelope and child_delegation_envelope.strip():
        headers[CHILD_DELEGATION_ENVELOPE_HEADER] = child_delegation_envelope.strip()
    return headers or None


def _load_payload_arg(path_or_json: str) -> Any:
    raw = path_or_json.strip()
    if raw.startswith(("{", "[")):
        return json.loads(raw)
    p = Path(raw).expanduser()
    if not p.is_file():
        raise FileNotFoundError(f"Input file not found: {p}")
    text = p.read_text(encoding="utf-8")
    return json.loads(text) if p.suffix.lower() == ".json" else yaml.safe_load(text)


class SecOpsClient:
    """Synchronous Forward SecOps (`pack:secops`) control-plane & SIEM-Lite client."""

    def __init__(self, grid_client: httpx.Client) -> None:
        self._grid = grid_client

    # -- OCSF 1.1.0 SIEM-Lite & AI Fleet Data Plane --

    def ingest_ocsf(
        self,
        events: Sequence[Mapping[str, Any]],
        *,
        pipeline_mode: str = "lake_ingest",
        source_tier: str = "cloud_audit",
        idempotency_key: str | None = None,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        payload = {
            "pipeline_mode": pipeline_mode,
            "source_tier": source_tier,
            "events": [dict(ev) for ev in events],
        }
        r = self._grid.post(
            "/v1/secops/ingest/ocsf",
            json=payload,
            headers=_build_secops_headers(
                idempotency_key=idempotency_key,
                pack_grant_envelope=pack_grant_envelope,
            ),
        )
        r.raise_for_status()
        return r.json()

    def ingest_ai_fleet(
        self,
        events: Sequence[Mapping[str, Any]],
        *,
        idempotency_key: str | None = None,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        r = self._grid.post(
            "/v1/secops/ingest/ai-fleet",
            json={"events": [dict(ev) for ev in events]},
            headers=_build_secops_headers(
                idempotency_key=idempotency_key,
                pack_grant_envelope=pack_grant_envelope,
            ),
        )
        r.raise_for_status()
        return r.json()

    def query_lake(
        self,
        sql: str,
        *,
        limit: int = 100,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        r = self._grid.post(
            "/v1/secops/lake/query",
            json={"sql": _require_non_empty("sql", sql), "limit": int(limit)},
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    def export_lake(
        self,
        *,
        export_format: str = "jsonl",
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        r = self._grid.post(
            "/v1/secops/lake/export",
            json={"format": export_format},
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    def crypto_shred_tenant(
        self,
        *,
        confirm_organization_id: str,
        reason: str,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        r = self._grid.post(
            "/v1/secops/lake/crypto-shred",
            json={
                "confirm_organization_id": _require_non_empty("confirm_organization_id", confirm_organization_id),
                "reason": _require_non_empty("reason", reason),
            },
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    def quarantine_agent(
        self,
        deployment_id: str,
        *,
        reason: str,
        roe_attestation_id: str | None = None,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "deployment_id": _require_non_empty("deployment_id", deployment_id),
            "reason": _require_non_empty("reason", reason),
        }
        if roe_attestation_id:
            payload["roe_attestation_id"] = roe_attestation_id.strip()
        r = self._grid.post(
            "/v1/secops/ai-fleet/quarantine",
            json=payload,
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    def unquarantine_agent(
        self,
        deployment_id: str,
        *,
        reason: str,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        r = self._grid.post(
            "/v1/secops/ai-fleet/unquarantine",
            json={
                "deployment_id": _require_non_empty("deployment_id", deployment_id),
                "reason": _require_non_empty("reason", reason),
            },
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    # -- Phase 3: Sovereign SOC LoRA RL Flywheel & Continuous Purple-Team Validation --

    def qualify_soc_rl(
        self,
        payload: Mapping[str, Any],
        *,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        r = self._grid.post(
            "/v1/secops/rl/qualify",
            json=dict(payload),
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    def validate_purple_team(
        self,
        *,
        protected_asset_tags: Sequence[str] | None = None,
        secops_template_id: str | None = None,
        purple_pod_template_id: str | None = None,
        probes: Sequence[Mapping[str, Any]] | None = None,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {}
        if protected_asset_tags is not None:
            body["protected_asset_tags"] = list(protected_asset_tags)
        if secops_template_id is not None:
            body["secops_template_id"] = secops_template_id
        if purple_pod_template_id is not None:
            body["purple_pod_template_id"] = purple_pod_template_id
        if probes is not None:
            body["probes"] = [dict(p) for p in probes]
        r = self._grid.post(
            "/v1/secops/purple-team/validate",
            json=body,
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    # -- Phase 2 & 3: MSSP Multi-Tenant Autonomous SOC Fleet Self-Service --

    def mssp_overview(
        self,
        partner_org_id: str,
        *,
        target_version: str | None = None,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        pid = quote(_require_non_empty("partner_org_id", partner_org_id), safe="")
        params = {"target_version": target_version} if target_version else None
        r = self._grid.get(
            f"/v1/templates/mssp-fleet/{pid}/overview",
            params=params,
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    def mssp_register_client(
        self,
        partner_org_id: str,
        payload: Mapping[str, Any],
        *,
        pack_grant_envelope: str | None = None,
        child_delegation_envelope: str | None = None,
    ) -> dict[str, Any]:
        pid = quote(_require_non_empty("partner_org_id", partner_org_id), safe="")
        r = self._grid.post(
            f"/v1/templates/mssp-fleet/{pid}/clients",
            json=dict(payload),
            headers=_build_secops_headers(
                pack_grant_envelope=pack_grant_envelope,
                child_delegation_envelope=child_delegation_envelope,
            ),
        )
        r.raise_for_status()
        return r.json()

    def mssp_upgrade(
        self,
        partner_org_id: str,
        *,
        target_version: str,
        stage: str = "fleet_batch",
        child_org_ids: Sequence[str] | None = None,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        pid = quote(_require_non_empty("partner_org_id", partner_org_id), safe="")
        body: dict[str, Any] = {
            "target_version": _require_non_empty("target_version", target_version),
            "stage": stage,
        }
        if child_org_ids is not None:
            body["child_org_ids"] = list(child_org_ids)
        r = self._grid.post(
            f"/v1/templates/mssp-fleet/{pid}:upgrade",
            json=body,
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    def mssp_rollback(
        self,
        partner_org_id: str,
        *,
        reason: str,
        child_org_ids: Sequence[str] | None = None,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        pid = quote(_require_non_empty("partner_org_id", partner_org_id), safe="")
        body: dict[str, Any] = {"reason": _require_non_empty("reason", reason)}
        if child_org_ids is not None:
            body["child_org_ids"] = list(child_org_ids)
        r = self._grid.post(
            f"/v1/templates/mssp-fleet/{pid}:rollback",
            json=body,
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    def mssp_cogs_csv(
        self,
        partner_org_id: str,
        *,
        pack_grant_envelope: str | None = None,
    ) -> str:
        pid = quote(_require_non_empty("partner_org_id", partner_org_id), safe="")
        r = self._grid.get(
            f"/v1/templates/mssp-fleet/{pid}/cogs.csv",
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.text

    def mssp_white_label_dossier(
        self,
        partner_org_id: str,
        client_org_id: str,
        *,
        brand_name: str | None = None,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        pid = quote(_require_non_empty("partner_org_id", partner_org_id), safe="")
        cid = quote(_require_non_empty("client_org_id", client_org_id), safe="")
        params = {"brand_name": brand_name} if brand_name else None
        r = self._grid.get(
            f"/v1/templates/mssp-fleet/{pid}/clients/{cid}/white-label-dossier",
            params=params,
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    def mssp_publish_private_template(
        self,
        partner_org_id: str,
        *,
        base_template_id: str,
        partner_template_slug: str,
        version: str,
        display_name: str,
        summary: str,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        pid = quote(_require_non_empty("partner_org_id", partner_org_id), safe="")
        r = self._grid.post(
            f"/v1/templates/mssp-fleet/{pid}/templates:publish-private",
            json={
                "base_template_id": _require_non_empty("base_template_id", base_template_id),
                "partner_template_slug": _require_non_empty("partner_template_slug", partner_template_slug),
                "version": _require_non_empty("version", version),
                "display_name": _require_non_empty("display_name", display_name),
                "summary": _require_non_empty("summary", summary),
            },
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()


class AsyncSecOpsClient:
    """Asynchronous Forward SecOps (`pack:secops`) control-plane & SIEM-Lite client."""

    def __init__(self, grid_client: httpx.AsyncClient) -> None:
        self._grid = grid_client

    async def ingest_ocsf(
        self,
        events: Sequence[Mapping[str, Any]],
        *,
        pipeline_mode: str = "lake_ingest",
        source_tier: str = "cloud_audit",
        idempotency_key: str | None = None,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        r = await self._grid.post(
            "/v1/secops/ingest/ocsf",
            json={
                "pipeline_mode": pipeline_mode,
                "source_tier": source_tier,
                "events": [dict(ev) for ev in events],
            },
            headers=_build_secops_headers(
                idempotency_key=idempotency_key,
                pack_grant_envelope=pack_grant_envelope,
            ),
        )
        r.raise_for_status()
        return r.json()

    async def ingest_ai_fleet(
        self,
        events: Sequence[Mapping[str, Any]],
        *,
        idempotency_key: str | None = None,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        r = await self._grid.post(
            "/v1/secops/ingest/ai-fleet",
            json={"events": [dict(ev) for ev in events]},
            headers=_build_secops_headers(
                idempotency_key=idempotency_key,
                pack_grant_envelope=pack_grant_envelope,
            ),
        )
        r.raise_for_status()
        return r.json()

    async def query_lake(
        self,
        sql: str,
        *,
        limit: int = 100,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        r = await self._grid.post(
            "/v1/secops/lake/query",
            json={"sql": _require_non_empty("sql", sql), "limit": int(limit)},
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    async def quarantine_agent(
        self,
        deployment_id: str,
        *,
        reason: str,
        roe_attestation_id: str | None = None,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "deployment_id": _require_non_empty("deployment_id", deployment_id),
            "reason": _require_non_empty("reason", reason),
        }
        if roe_attestation_id:
            payload["roe_attestation_id"] = roe_attestation_id.strip()
        r = await self._grid.post(
            "/v1/secops/ai-fleet/quarantine",
            json=payload,
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    async def unquarantine_agent(
        self,
        deployment_id: str,
        *,
        reason: str,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        r = await self._grid.post(
            "/v1/secops/ai-fleet/unquarantine",
            json={
                "deployment_id": _require_non_empty("deployment_id", deployment_id),
                "reason": _require_non_empty("reason", reason),
            },
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    async def qualify_soc_rl(
        self,
        payload: Mapping[str, Any],
        *,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        r = await self._grid.post(
            "/v1/secops/rl/qualify",
            json=dict(payload),
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    async def validate_purple_team(
        self,
        *,
        protected_asset_tags: Sequence[str] | None = None,
        secops_template_id: str | None = None,
        purple_pod_template_id: str | None = None,
        probes: Sequence[Mapping[str, Any]] | None = None,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {}
        if protected_asset_tags is not None:
            body["protected_asset_tags"] = list(protected_asset_tags)
        if secops_template_id is not None:
            body["secops_template_id"] = secops_template_id
        if purple_pod_template_id is not None:
            body["purple_pod_template_id"] = purple_pod_template_id
        if probes is not None:
            body["probes"] = [dict(p) for p in probes]
        r = await self._grid.post(
            "/v1/secops/purple-team/validate",
            json=body,
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    async def mssp_overview(
        self,
        partner_org_id: str,
        *,
        target_version: str | None = None,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        pid = quote(_require_non_empty("partner_org_id", partner_org_id), safe="")
        params = {"target_version": target_version} if target_version else None
        r = await self._grid.get(
            f"/v1/templates/mssp-fleet/{pid}/overview",
            params=params,
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    async def mssp_cogs_csv(
        self,
        partner_org_id: str,
        *,
        pack_grant_envelope: str | None = None,
    ) -> str:
        pid = quote(_require_non_empty("partner_org_id", partner_org_id), safe="")
        r = await self._grid.get(
            f"/v1/templates/mssp-fleet/{pid}/cogs.csv",
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.text

    async def mssp_white_label_dossier(
        self,
        partner_org_id: str,
        client_org_id: str,
        *,
        brand_name: str | None = None,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        pid = quote(_require_non_empty("partner_org_id", partner_org_id), safe="")
        cid = quote(_require_non_empty("client_org_id", client_org_id), safe="")
        params = {"brand_name": brand_name} if brand_name else None
        r = await self._grid.get(
            f"/v1/templates/mssp-fleet/{pid}/clients/{cid}/white-label-dossier",
            params=params,
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()

    async def mssp_publish_private_template(
        self,
        partner_org_id: str,
        *,
        base_template_id: str,
        partner_template_slug: str,
        version: str,
        display_name: str,
        summary: str,
        pack_grant_envelope: str | None = None,
    ) -> dict[str, Any]:
        pid = quote(_require_non_empty("partner_org_id", partner_org_id), safe="")
        r = await self._grid.post(
            f"/v1/templates/mssp-fleet/{pid}/templates:publish-private",
            json={
                "base_template_id": _require_non_empty("base_template_id", base_template_id),
                "partner_template_slug": _require_non_empty("partner_template_slug", partner_template_slug),
                "version": _require_non_empty("version", version),
                "display_name": _require_non_empty("display_name", display_name),
                "summary": _require_non_empty("summary", summary),
            },
            headers=_build_secops_headers(pack_grant_envelope=pack_grant_envelope),
        )
        r.raise_for_status()
        return r.json()


def register_secops_parsers(sub: Any) -> None:
    """Register the `fwdi secops` CLI command subgroup."""
    p_sec = sub.add_parser(
        "secops",
        help="Operate Forward SecOps OCSF SIEM-Lite, AI Fleet quarantine, SOC RL, Purple-Team & MSSP fleets",
    )
    p_sec.add_argument(
        "--pack-grant-envelope",
        default=None,
        help="Optional signed X-Fwdi-Pack-Grant-Envelope header token",
    )
    sec_sub = p_sec.add_subparsers(dest="secops_action", required=True)

    p_ing = sec_sub.add_parser("ingest", help="Ingest OCSF 1.1.0 security events into Forward SIEM-Lite")
    p_ing.add_argument("--file", dest="events_file", required=True, help="JSON/YAML file or inline JSON list/object")
    p_ing.add_argument(
        "--mode", dest="pipeline_mode", default="lake_ingest", choices=("lake_ingest", "federated_query")
    )
    p_ing.add_argument("--source-tier", default="cloud_audit")

    p_q = sec_sub.add_parser(
        "query", help="Execute a read-only SQL query against the isolated OCSF lake ($0 query fee)"
    )
    p_q.add_argument("--sql", required=True, help="Read-only SELECT query")
    p_q.add_argument("--limit", type=int, default=100)

    p_ai = sec_sub.add_parser("ai-fleet", help="Ingest AI-Fleet telemetry or quarantine/unquarantine deployments")
    ai_sub = p_ai.add_subparsers(dest="ai_fleet_action", required=True)
    p_ai_ing = ai_sub.add_parser("ingest", help="Ingest AI-Fleet MCP/OpenDetector/Envoy/ACU telemetry batch")
    p_ai_ing.add_argument("--file", dest="events_file", required=True)
    p_ai_quar = ai_sub.add_parser("quarantine", help="Quarantine an AI agent deployment under signed RoE")
    p_ai_quar.add_argument("deployment_id")
    p_ai_quar.add_argument("--reason", required=True)
    p_ai_quar.add_argument("--roe-attestation-id", default=None)
    p_ai_unq = ai_sub.add_parser("unquarantine", help="Restore a quarantined AI agent deployment")
    p_ai_unq.add_argument("deployment_id")
    p_ai_unq.add_argument("--reason", required=True)

    p_rl = sec_sub.add_parser("rl", help="Sovereign Security LoRA RL Flywheel qualification")
    rl_sub = p_rl.add_subparsers(dest="rl_action", required=True)
    p_rl_q = rl_sub.add_parser("qualify", help="Scrub, 13-gram-decontaminate, and qualify a SOC LoRA RL trace batch")
    p_rl_q.add_argument("--file", dest="rl_file", required=True, help="JSON/YAML qualification request payload")

    p_pt = sec_sub.add_parser(
        "purple-team", help="Continuous pack:secops x pack:finsec DORA TLPT / BACEN 4893 validation"
    )
    pt_sub = p_pt.add_subparsers(dest="purple_action", required=True)
    p_pt_val = pt_sub.add_parser("validate", help="Run continuous adversary-emulation purple-team validation")
    p_pt_val.add_argument("--protected-tag", dest="protected_tags", action="append", default=None)

    p_mssp = sec_sub.add_parser("mssp", help="Manage MSSP multi-tenant autonomous SOC client fleets")
    mssp_sub = p_mssp.add_subparsers(dest="mssp_action", required=True)
    p_m_ov = mssp_sub.add_parser("overview", help="Show aggregated MSSP fleet queue & canary readiness")
    p_m_ov.add_argument("partner_org_id")
    p_m_ov.add_argument("--target-version", default=None)

    p_m_up = mssp_sub.add_parser("upgrade", help="Promote canary or wave installations for an MSSP fleet")
    p_m_up.add_argument("partner_org_id")
    p_m_up.add_argument("--target-version", required=True)
    p_m_up.add_argument("--stage", default="fleet_batch", choices=("canary", "fleet_batch"))
    p_m_up.add_argument("--child-org-id", dest="child_org_ids", action="append", default=None)

    p_m_rb = mssp_sub.add_parser("rollback", help="Roll back canary or scoped MSSP client installations")
    p_m_rb.add_argument("partner_org_id")
    p_m_rb.add_argument("--reason", required=True)
    p_m_rb.add_argument("--child-org-id", dest="child_org_ids", action="append", default=None)

    p_m_csv = mssp_sub.add_parser("cogs-csv", help="Download formula-safe RFC 4180 per-client wholesale COGS CSV")
    p_m_csv.add_argument("partner_org_id")
    p_m_csv.add_argument("--out", default=None, help="Optional output file path")

    p_m_dos = mssp_sub.add_parser("dossier", help="Fetch white-label executive dossier for an isolated client org")
    p_m_dos.add_argument("partner_org_id")
    p_m_dos.add_argument("client_org_id")
    p_m_dos.add_argument("--brand-name", default=None)

    p_m_pub = mssp_sub.add_parser("publish-private", help="Publish a partner_private derived pack:secops template")
    p_m_pub.add_argument("partner_org_id")
    p_m_pub.add_argument("--base-template", required=True)
    p_m_pub.add_argument("--slug", required=True)
    p_m_pub.add_argument("--version", required=True)
    p_m_pub.add_argument("--name", required=True)
    p_m_pub.add_argument("--summary", required=True)


def handle_secops_command(args: Any, *, client: Any, idem_key: str | None = None) -> Any | None:
    """Execute `fwdi secops ...` commands; returns ``None`` if ``args.command != 'secops'``."""
    if getattr(args, "command", None) != "secops":
        return None
    secops: SecOpsClient = client.secops
    env_hdr = getattr(args, "pack_grant_envelope", None)
    action = args.secops_action

    if action == "ingest":
        loaded = _load_payload_arg(args.events_file)
        events = loaded.get("events", []) if isinstance(loaded, dict) else loaded
        if not isinstance(events, list):
            raise ValueError("SecOps ingest payload must be a JSON/YAML list of events or object containing 'events'.")
        return secops.ingest_ocsf(
            events,
            pipeline_mode=args.pipeline_mode,
            source_tier=args.source_tier,
            idempotency_key=idem_key,
            pack_grant_envelope=env_hdr,
        )

    if action == "query":
        return secops.query_lake(args.sql, limit=args.limit, pack_grant_envelope=env_hdr)

    if action == "ai-fleet":
        if args.ai_fleet_action == "ingest":
            loaded = _load_payload_arg(args.events_file)
            events = loaded.get("events", []) if isinstance(loaded, dict) else loaded
            if not isinstance(events, list):
                raise ValueError("AI-Fleet ingest payload must be a list of events or object containing 'events'.")
            return secops.ingest_ai_fleet(events, idempotency_key=idem_key, pack_grant_envelope=env_hdr)
        if args.ai_fleet_action == "quarantine":
            return secops.quarantine_agent(
                args.deployment_id,
                reason=args.reason,
                roe_attestation_id=args.roe_attestation_id,
                pack_grant_envelope=env_hdr,
            )
        if args.ai_fleet_action == "unquarantine":
            return secops.unquarantine_agent(
                args.deployment_id,
                reason=args.reason,
                pack_grant_envelope=env_hdr,
            )

    if action == "rl" and args.rl_action == "qualify":
        loaded = _load_payload_arg(args.rl_file)
        if not isinstance(loaded, dict):
            raise ValueError("SOC RL qualification payload must be a JSON/YAML object.")
        return secops.qualify_soc_rl(loaded, pack_grant_envelope=env_hdr)

    if action == "purple-team" and args.purple_action == "validate":
        return secops.validate_purple_team(
            protected_asset_tags=args.protected_tags,
            pack_grant_envelope=env_hdr,
        )

    if action == "mssp":
        m_act = args.mssp_action
        if m_act == "overview":
            return secops.mssp_overview(
                args.partner_org_id,
                target_version=args.target_version,
                pack_grant_envelope=env_hdr,
            )
        if m_act == "upgrade":
            return secops.mssp_upgrade(
                args.partner_org_id,
                target_version=args.target_version,
                stage=args.stage,
                child_org_ids=args.child_org_ids,
                pack_grant_envelope=env_hdr,
            )
        if m_act == "rollback":
            return secops.mssp_rollback(
                args.partner_org_id,
                reason=args.reason,
                child_org_ids=args.child_org_ids,
                pack_grant_envelope=env_hdr,
            )
        if m_act == "cogs-csv":
            csv_text = secops.mssp_cogs_csv(args.partner_org_id, pack_grant_envelope=env_hdr)
            if args.out:
                out_path = Path(args.out).expanduser()
                out_path.write_text(csv_text, encoding="utf-8")
                return {"written_path": str(out_path), "bytes": len(csv_text.encode("utf-8"))}
            return {"partner_org_id": args.partner_org_id, "csv": csv_text}
        if m_act == "dossier":
            return secops.mssp_white_label_dossier(
                args.partner_org_id,
                args.client_org_id,
                brand_name=args.brand_name,
                pack_grant_envelope=env_hdr,
            )
        if m_act == "publish-private":
            return secops.mssp_publish_private_template(
                args.partner_org_id,
                base_template_id=args.base_template,
                partner_template_slug=args.slug,
                version=args.version,
                display_name=args.name,
                summary=args.summary,
                pack_grant_envelope=env_hdr,
            )

    raise ValueError(f"Unsupported secops CLI subcommand: {action!r}")


__all__ = [
    "CHILD_DELEGATION_ENVELOPE_HEADER",
    "PACK_GRANT_ENVELOPE_HEADER",
    "AsyncSecOpsClient",
    "SecOpsClient",
    "handle_secops_command",
    "register_secops_parsers",
]
