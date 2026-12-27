"""Zero-dependency in-process local Forward API contract emulator (`FCLI-22a`).

Usage in pytest / SDK development::

    from fwdi import ForwardClient
    from fwdi.testing import LocalForwardServer

    with LocalForwardServer() as srv:
        client = ForwardClient(
            api_key=srv.org_a_owner_key,
            base_url=srv.base_url,
            grid_url=srv.base_url,
            grid_token=srv.org_a_owner_key,
            org_id=srv.org_a_id,
        )
        assert client.health()["status"] == "ok"

Or launch from the CLI::

    fwdi local server --port 8787
"""

from __future__ import annotations

import copy
import hashlib
import ipaddress
import json
import threading
import uuid
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from fwdi._reimaginer_ops import (
    _ALLOWED_DUAL_SOD_KEYS,
    _ALLOWED_SHADOW_SPEC_KEYS,
    build_dual_sod_sign_off_payload,
    build_shadow_calibration_payload,
)
from fwdi.compute_pods import CreateComputePodRequest, validate_cidr_allowlist
from fwdi.helm_preflight import MANAGED_ADDON_SUMMARY
from fwdi.local_emulator import evaluate_local_guardrails, evaluate_local_roe

_MANAGED_ADDONS_BY_ID: dict[str, dict[str, Any]] = {str(item["addonId"]): item for item in MANAGED_ADDON_SUMMARY}


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _future_iso(seconds: int) -> str:
    return (datetime.now(UTC) + timedelta(seconds=seconds)).isoformat()


_LOCAL_TCP_EDGE_IP = "203.0.113.10"  # RFC 5737 TEST-NET-3 documentation IP


def _local_compute_availability_offers() -> list[dict[str, Any]]:
    expires_at = _future_iso(300)
    return [
        {
            "offerId": "aws:us-east-2:b200:spot",
            "cloud": "aws",
            "region": "us-east-2",
            "residency": "us_only",
            "computeKind": "gpu",
            "skuId": "b200",
            "vramGb": 180,
            "capacityType": "spot",
            "pricingMode": "dynamic_spot",
            "hourlyRateUsd": 5.50,
            "onDemandRateUsd": 8.54,
            "savingsPct": 36,
            "priceQuoteToken": "spq_v1.local_aws_use2_b200_spot",
            "quoteExpiresAt": expires_at,
            "availabilityState": "available",
            "minCountPerLaunch": 1,
            "maxCountPerLaunch": 8,
            "preemptionRisk": "low",
            "preemptionRate15m": 0.018,
            "supportsSsh": True,
            "supportsHttpTunnels": True,
            "supportsTcpPorts": True,
        },
        {
            "offerId": "gcp:us-central1:l4:spot",
            "cloud": "gcp",
            "region": "us-central1",
            "residency": "us_only",
            "computeKind": "gpu",
            "skuId": "l4",
            "vramGb": 24,
            "capacityType": "spot",
            "pricingMode": "dynamic_spot",
            "hourlyRateUsd": 0.48,
            "onDemandRateUsd": 0.85,
            "savingsPct": 44,
            "priceQuoteToken": "spq_v1.local_gcp_usc1_l4_spot",
            "quoteExpiresAt": expires_at,
            "availabilityState": "available",
            "minCountPerLaunch": 1,
            "maxCountPerLaunch": 4,
            "preemptionRisk": "low",
            "preemptionRate15m": 0.022,
            "supportsSsh": True,
            "supportsHttpTunnels": True,
            "supportsTcpPorts": True,
        },
        {
            "offerId": "gcp:us-central1:l4:on_demand",
            "cloud": "gcp",
            "region": "us-central1",
            "residency": "us_only",
            "computeKind": "gpu",
            "skuId": "l4",
            "vramGb": 24,
            "capacityType": "on_demand",
            "pricingMode": "fixed_rate_card",
            "hourlyRateUsd": 0.85,
            "onDemandRateUsd": 0.85,
            "savingsPct": 0,
            "availabilityState": "available",
            "minCountPerLaunch": 1,
            "maxCountPerLaunch": 4,
            "preemptionRisk": "none",
            "preemptionRate15m": 0.0,
            "supportsSsh": True,
            "supportsHttpTunnels": True,
            "supportsTcpPorts": True,
        },
        {
            "offerId": "aws:us-east-2:h100:spot",
            "cloud": "aws",
            "region": "us-east-2",
            "residency": "us_only",
            "computeKind": "gpu",
            "skuId": "h100",
            "vramGb": 80,
            "capacityType": "spot",
            "pricingMode": "dynamic_spot",
            "hourlyRateUsd": 2.95,
            "onDemandRateUsd": 4.50,
            "savingsPct": 34,
            "priceQuoteToken": "spq_v1.local_aws_use2_h100_spot",
            "quoteExpiresAt": expires_at,
            "availabilityState": "available",
            "minCountPerLaunch": 8,
            "maxCountPerLaunch": 8,
            "preemptionRisk": "medium",
            "preemptionRate15m": 0.041,
            "supportsSsh": True,
            "supportsHttpTunnels": True,
            "supportsTcpPorts": True,
        },
        {
            "offerId": "gcp:europe-west4:cpu_arm64:spot",
            "cloud": "gcp",
            "region": "europe-west4",
            "residency": "eu_gdpr",
            "computeKind": "cpu",
            "skuId": "cpu_arm64",
            "capacityType": "spot",
            "pricingMode": "dynamic_spot",
            "hourlyRatePerVcpuUsd": 0.014,
            "hourlyRatePerGibUsd": 0.0022,
            "onDemandRatePerVcpuUsd": 0.038,
            "savingsPct": 63,
            "priceQuoteToken": "spq_v1.local_gcp_ew4_cpu_arm64_spot",
            "quoteExpiresAt": expires_at,
            "availabilityState": "available",
            "preemptionRisk": "low",
            "preemptionRate15m": 0.011,
            "supportsSsh": True,
            "supportsHttpTunnels": True,
            "supportsTcpPorts": True,
        },
        {
            "offerId": "gcp:us-central1:cpu_x86_64:on_demand",
            "cloud": "gcp",
            "region": "us-central1",
            "residency": "us_only",
            "computeKind": "cpu",
            "skuId": "cpu_x86_64",
            "capacityType": "on_demand",
            "pricingMode": "fixed_rate_card",
            "hourlyRatePerVcpuUsd": 0.042,
            "hourlyRatePerGibUsd": 0.0055,
            "onDemandRatePerVcpuUsd": 0.042,
            "savingsPct": 0,
            "availabilityState": "available",
            "preemptionRisk": "none",
            "preemptionRate15m": 0.0,
            "supportsSsh": True,
            "supportsHttpTunnels": True,
            "supportsTcpPorts": True,
        },
        {
            "offerId": "aws:us-east-2:a100:spot",
            "cloud": "aws",
            "region": "us-east-2",
            "residency": "us_only",
            "computeKind": "gpu",
            "skuId": "a100",
            "vramGb": 80,
            "capacityType": "spot",
            "pricingMode": "dynamic_spot",
            "hourlyRateUsd": 2.40,
            "onDemandRateUsd": 3.10,
            "savingsPct": 23,
            "availabilityState": "unavailable_price_spike",
            "preemptionRisk": "high",
            "preemptionRate15m": 0.19,
            "supportsSsh": True,
            "supportsHttpTunnels": True,
            "supportsTcpPorts": True,
        },
    ]


def _canonical_hash(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


class _LocalForwardState:
    """Thread-safe multi-tenant state backing `LocalForwardServer`."""

    def __init__(
        self,
        *,
        record_path: Path | None = None,
        replay_path: Path | None = None,
    ) -> None:
        self.lock = threading.Lock()
        self.record_path = record_path
        self.replay_path = replay_path
        self.replay_entries: list[dict[str, Any]] = []
        if replay_path and replay_path.is_file():
            for line in replay_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    self.replay_entries.append(json.loads(line))
        self.replay_cursor: dict[tuple[str, str], int] = {}

        # Default isolated 2-org synthetic identities for instant local multi-tenant testing.
        self.tokens: dict[str, dict[str, str]] = {
            "fwk_local_org_a_owner": {"org_id": "org_local_a", "user_id": "usr_local_a_owner", "role": "owner"},
            "fwk_local_org_a_member": {"org_id": "org_local_a", "user_id": "usr_local_a_member", "role": "member"},
            "fwk_local_org_b_owner": {"org_id": "org_local_b", "user_id": "usr_local_b_owner", "role": "owner"},
        }

        self.idempotency: dict[tuple[str, str, str, str], tuple[str, int, dict[str, Any]]] = {}
        self.support_requests: dict[str, dict[str, dict[str, Any]]] = {}
        self.files: dict[str, dict[str, dict[str, Any]]] = {}
        self.training_jobs: dict[str, dict[str, dict[str, Any]]] = {}
        self.sandboxes: dict[str, dict[str, dict[str, Any]]] = {}
        self.compute_pods: dict[str, dict[str, dict[str, Any]]] = {}
        self._next_edge_port: int = 30022
        self.clusters: dict[str, dict[str, dict[str, Any]]] = {
            "org_local_a": {
                "clu_local_a_01": {
                    "id": "clu_local_a_01",
                    "name": "local-emulated-b200-a",
                    "region": "us-central1",
                    "status": "ACTIVE",
                    "environment": "test",
                    "organizationId": "org_local_a",
                }
            },
            "org_local_b": {
                "clu_local_b_01": {
                    "id": "clu_local_b_01",
                    "name": "local-emulated-b200-b",
                    "region": "us-central1",
                    "status": "ACTIVE",
                    "environment": "test",
                    "organizationId": "org_local_b",
                }
            },
        }
        self.cluster_addons: dict[str, dict[tuple[str, str], dict[str, Any]]] = {}
        self.cluster_delegations: dict[str, dict[str, dict[str, Any]]] = {}
        self.deployments: dict[str, dict[str, dict[str, Any]]] = {}

        # Agent Factory + Reimaginer state per tenant
        self.architect_plans: dict[str, list[dict[str, Any]]] = {}
        self.architect_apps: dict[str, list[dict[str, Any]]] = {}
        self.studio_flows: dict[str, dict[str, dict[str, Any]]] = {}
        self.studio_versions: dict[str, dict[str, dict[str, Any]]] = {}
        self.studio_connectors: dict[str, dict[str, dict[str, Any]]] = {}
        self.studio_policies: dict[str, dict[str, Any]] = {}
        self.studio_simulations: dict[str, dict[str, dict[str, Any]]] = {}
        self.reimaginer_engagements: dict[str, dict[str, dict[str, Any]]] = {}
        self.reimaginer_workbenches: dict[str, dict[str, dict[str, Any]]] = {}
        self.templates: dict[str, dict[str, dict[str, Any]]] = {}
        self.template_installations: dict[str, dict[str, dict[str, Any]]] = {}
        self.roe_requests: dict[str, dict[str, dict[str, Any]]] = {}
        self.roe_attestations: dict[str, dict[str, dict[str, Any]]] = {}
        self.hosted_apps: dict[str, dict[str, dict[str, Any]]] = {}
        self.app_approvals: dict[str, dict[str, dict[str, Any]]] = {}
        self.app_channels: dict[str, dict[str, dict[str, dict[str, Any]]]] = {}
        self.agent_traces: dict[str, dict[str, dict[str, Any]]] = {}
        self.trace_corrections: dict[str, dict[str, dict[str, Any]]] = {}
        self.vector_map_jobs: dict[str, dict[str, dict[str, Any]]] = {}

        # Phase 2: Model Factory Auto-Training, Artifacts & Compute Validation/Upgrades per tenant
        self.dataset_imports: dict[str, dict[str, dict[str, Any]]] = {}
        self.rl_rollout_receipts: dict[str, dict[str, dict[str, Any]]] = {}
        self.rl_policy_state: dict[tuple[str, str, str], dict[str, Any]] = {}
        self.dataset_generations: dict[str, dict[str, dict[str, Any]]] = {}
        self.dataset_policies: dict[str, dict[str, dict[str, Any]]] = {}
        self.generation_runs: dict[str, dict[str, dict[str, Any]]] = {}
        self.auto_plans: dict[str, dict[str, dict[str, Any]]] = {}
        self.training_artifacts: dict[str, dict[str, dict[str, Any]]] = {}
        self.activation_requests: dict[str, dict[str, dict[str, Any]]] = {}
        self.cluster_validation_runs: dict[str, dict[str, dict[str, Any]]] = {}
        self.cluster_upgrades: dict[str, dict[str, dict[str, Any]]] = {}
        self.cluster_ssh_keys: dict[str, dict[str, list[str]]] = {}
        self.cluster_private_links: dict[str, dict[str, dict[str, Any]]] = {}
        self.cluster_s3_mounts: dict[str, dict[str, dict[str, Any]]] = {}
        self.cluster_grafana: dict[str, dict[str, bool]] = {}
        self.cluster_remediation_policies: dict[str, dict[str, dict[str, Any]]] = {}
        self.cluster_audit_configs: dict[str, dict[str, dict[str, Any]]] = {}
        self.cluster_audit_sinks: dict[str, dict[str, dict[str, Any]]] = {}
        self.cluster_audit_events: dict[str, dict[str, list[dict[str, Any]]]] = {
            "org_local_a": {
                "clu_local_a_01": [
                    {
                        "kind": "Event",
                        "apiVersion": "audit.k8s.io/v1",
                        "auditID": "evt-local-a-001",
                        "level": "RequestResponse",
                        "stage": "ResponseComplete",
                        "stageTimestamp": "2026-12-23T10:00:00Z",
                        "verb": "create",
                        "user": {"username": "ops@example.com"},
                        "objectRef": {"namespace": "ml", "resource": "pods", "name": "train-job-0"},
                        "requestURI": "/api/v1/namespaces/ml/pods",
                        "responseStatus": {"code": 201},
                    },
                    {
                        "kind": "Event",
                        "apiVersion": "audit.k8s.io/v1",
                        "auditID": "evt-local-a-002",
                        "level": "Metadata",
                        "stage": "ResponseComplete",
                        "stageTimestamp": "2026-12-23T10:05:00Z",
                        "verb": "get",
                        "user": {"username": "ops@example.com"},
                        "objectRef": {"namespace": "default", "resource": "secrets", "name": "app-secret"},
                        "requestURI": "/api/v1/namespaces/default/secrets/app-secret",
                        "responseStatus": {"code": 200},
                    },
                ]
            }
        }
        self.cluster_hardware_faults: dict[str, dict[str, list[dict[str, Any]]]] = {
            "org_local_a": {
                "clu_local_a_01": [
                    {
                        "incidentId": "hfi_local_a_xid79",
                        "clusterId": "clu_local_a_01",
                        "nodeName": "gpu-node-01",
                        "bootId": "boot_local_01",
                        "faultCode": "XID_79",
                        "status": "awaiting_drain_approval",
                    }
                ]
            }
        }

    def authenticate(self, headers: Mapping[str, str]) -> dict[str, str] | None:
        auth = headers.get("Authorization") or headers.get("authorization") or ""
        token = ""
        if auth.lower().startswith("bearer "):
            token = auth[7:].strip()
        if not token:
            token = (headers.get("X-Api-Key") or headers.get("x-api-key") or "").strip()
        if not token:
            return None
        identity = self.tokens.get(token)
        if identity is None:
            return None
        requested_org = (headers.get("X-Organization-Id") or headers.get("x-organization-id") or "").strip()
        if requested_org and requested_org != identity["org_id"]:
            return None
        return identity

    def record(self, method: str, path: str, status: int, response: Any) -> None:
        if self.record_path is None:
            return
        self.record_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"timestamp": _now_iso(), "method": method, "path": path, "status": status, "response": response}
        with self.record_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")

    def maybe_replay(self, method: str, path: str) -> tuple[int, Any] | None:
        if not self.replay_entries:
            return None
        matching = [e for e in self.replay_entries if e.get("method") == method and e.get("path") == path]
        if not matching:
            return None
        key = (method, path)
        idx = self.replay_cursor.get(key, 0)
        chosen = matching[min(idx, len(matching) - 1)]
        self.replay_cursor[key] = idx + 1
        return int(chosen.get("status", 200)), chosen.get("response", {})

    def check_idempotency(
        self,
        *,
        org_id: str,
        method: str,
        path: str,
        idem_key: str | None,
        payload: Any,
    ) -> tuple[int, dict[str, Any]] | None:
        if not idem_key:
            return None
        slot = (org_id, method, path, idem_key)
        existing = self.idempotency.get(slot)
        if existing is None:
            return None
        prev_hash, prev_status, prev_body = existing
        if prev_hash != _canonical_hash(payload):
            return 409, {
                "detail": {
                    "code": "IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_PAYLOAD",
                    "message": "Idempotency-Key was already used with a different request payload.",
                }
            }
        replayed = copy.deepcopy(prev_body)
        replayed["idempotentReplay"] = True
        return prev_status, replayed

    def allocate_edge_port(self) -> int:
        port = self._next_edge_port
        self._next_edge_port += 1
        return port

    def store_idempotency(
        self,
        *,
        org_id: str,
        method: str,
        path: str,
        idem_key: str | None,
        payload: Any,
        status: int,
        body: dict[str, Any],
    ) -> None:
        if idem_key:
            self.idempotency[(org_id, method, path, idem_key)] = (
                _canonical_hash(payload),
                status,
                copy.deepcopy(body),
            )


def _default_reimaginer_workbench_state(engagement_id: str) -> dict[str, Any]:
    return {
        "engagementId": engagement_id,
        "dualSodSignOffs": [],
        "shadowMetrics": {
            "shadowDaysObserved": 0,
            "replayedCases": 0,
            "humanAgreementRate": 0.0,
            "minHumanAgreementRate": 0.92,
            "p95LatencyRegressionPct": 0.0,
            "ungroundedSchemaRefs": 0,
            "acceptedOutcomes": 0,
            "totalCostUsd": 0.0,
            "costPerAcceptedOutcomeUsd": None,
            "costPerAcceptedOutcomeDisplay": "N/A",
            "readyForProdCutover": False,
        },
        "disagreementClusters": [],
        "approvedSkillPatches": [],
        "goLiveDossierExportedAtUtc": None,
    }


def _dispatch_fde_reimaginer(
    state: _LocalForwardState,
    *,
    org_id: str,
    user_id: str,
    path: str,
    method: str,
    body: dict[str, Any],
    idem_key: str | None = None,
) -> tuple[int, Any] | None:
    prefix = "/v1/fde/reimaginer/engagements/"
    if not path.startswith(prefix):
        return None
    tail = path[len(prefix) :]
    wb_map = state.reimaginer_workbenches.setdefault(org_id, {})

    if tail.endswith("/workbench"):
        if method != "GET":
            return 405, {"detail": "Method Not Allowed"}
        eid = tail[: -len("/workbench")]
        return 200, copy.deepcopy(wb_map.get(eid) or _default_reimaginer_workbench_state(eid))

    if method == "POST":
        hit = state.check_idempotency(org_id=org_id, method=method, path=path, idem_key=idem_key, payload=body)
        if hit is not None:
            return hit

    if tail.endswith(":dual-sod-sign-off"):
        if method != "POST":
            return 405, {"detail": "Method Not Allowed"}
        eid = tail[: -len(":dual-sod-sign-off")]
        extra_sod = sorted(set(body.keys()) - _ALLOWED_DUAL_SOD_KEYS)
        if extra_sod:
            return 422, {"detail": f"unexpected_fields:{','.join(extra_sod)}"}
        for req_k in ("stage_id", "business_owner_principal", "security_approver_principal"):
            if req_k not in body or body[req_k] is None:
                return 422, {"detail": f"missing_required_field:{req_k}"}
        try:
            validated_sod = build_dual_sod_sign_off_payload(
                stage_id=body["stage_id"],
                business_owner_principal=body["business_owner_principal"],
                security_approver_principal=body["security_approver_principal"],
                callback_channel=body.get("callback_channel", "console"),
                callback_message_ref=body.get("callback_message_ref"),
                notes=body.get("notes", ""),
            )
        except ValueError as exc:
            return 422, {"detail": str(exc)}
        wb = wb_map.setdefault(eid, _default_reimaginer_workbench_state(eid))
        receipt = {
            "signOffId": f"sod_{uuid.uuid4().hex[:10]}",
            "stageId": validated_sod["stage_id"],
            "businessOwnerPrincipal": validated_sod["business_owner_principal"],
            "securityApproverPrincipal": validated_sod["security_approver_principal"],
            "callbackChannel": validated_sod["callback_channel"],
            "callbackMessageRef": validated_sod["callback_message_ref"],
            "notes": validated_sod["notes"],
            "signedAtUtc": _now_iso(),
        }
        wb["dualSodSignOffs"].append(receipt)
        state.store_idempotency(
            org_id=org_id, method=method, path=path, idem_key=idem_key, payload=body, status=200, body=wb
        )
        return 200, copy.deepcopy(wb)

    if tail.endswith("/shadow-calibration"):
        if method != "POST":
            return 405, {"detail": "Method Not Allowed"}
        eid = tail[: -len("/shadow-calibration")]
        extra_sc = sorted(set(body.keys()) - _ALLOWED_SHADOW_SPEC_KEYS)
        if extra_sc:
            return 422, {"detail": f"unexpected_fields:{','.join(extra_sc)}"}
        for req_k in (
            "shadow_days_observed",
            "replayed_cases",
            "human_agreement_rate",
            "accepted_outcomes",
            "total_cost_usd",
        ):
            if req_k not in body or body[req_k] is None:
                return 422, {"detail": f"missing_required_field:{req_k}"}
        if "disagreement_clusters" in body and body["disagreement_clusters"] is None:
            return 422, {"detail": "disagreement_clusters_cannot_be_null"}
        try:
            validated_sc = build_shadow_calibration_payload(
                shadow_days_observed=body["shadow_days_observed"],
                replayed_cases=body["replayed_cases"],
                human_agreement_rate=body["human_agreement_rate"],
                accepted_outcomes=body["accepted_outcomes"],
                total_cost_usd=body["total_cost_usd"],
                min_human_agreement_rate=body.get("min_human_agreement_rate", "0.92"),
                p95_latency_regression_pct=body.get("p95_latency_regression_pct", "0.0"),
                ungrounded_schema_refs=body.get("ungrounded_schema_refs", 0),
                disagreement_clusters=body.get("disagreement_clusters"),
            )
            days = int(validated_sc["shadow_days_observed"])
            replayed = int(validated_sc["replayed_cases"])
            agr = Decimal(validated_sc["human_agreement_rate"])
            min_agr = Decimal(validated_sc["min_human_agreement_rate"])
            p95_reg = Decimal(validated_sc["p95_latency_regression_pct"])
            ungrounded = int(validated_sc["ungrounded_schema_refs"])
            accepted = int(validated_sc["accepted_outcomes"])
            total_cost = Decimal(validated_sc["total_cost_usd"])
        except (InvalidOperation, ValueError, TypeError) as exc:
            return 422, {"detail": str(exc)}
        cpao = (total_cost / Decimal(accepted)) if accepted > 0 else None
        ready = (
            days >= 7
            and replayed >= 50
            and agr >= min_agr
            and p95_reg <= Decimal("15.0")
            and ungrounded == 0
            and accepted > 0
        )
        clusters = [
            {
                "clusterId": c["cluster_id"],
                "title": c["title"],
                "occurrences": c["occurrences"],
                "sampleDiff": c["sample_diff"],
                "proposedSkillPatch": c["proposed_skill_patch"],
                "approved": False,
            }
            for c in validated_sc["disagreement_clusters"]
        ]
        wb = wb_map.setdefault(eid, _default_reimaginer_workbench_state(eid))
        wb["shadowMetrics"] = {
            "shadowDaysObserved": days,
            "replayedCases": replayed,
            "humanAgreementRate": float(agr),
            "minHumanAgreementRate": float(min_agr),
            "p95LatencyRegressionPct": float(p95_reg),
            "ungroundedSchemaRefs": ungrounded,
            "acceptedOutcomes": accepted,
            "totalCostUsd": float(total_cost),
            "costPerAcceptedOutcomeUsd": float(cpao) if cpao is not None else None,
            "costPerAcceptedOutcomeDisplay": f"${cpao:.4f}" if cpao is not None else "N/A",
            "readyForProdCutover": ready,
        }
        wb["disagreementClusters"] = clusters
        state.store_idempotency(
            org_id=org_id, method=method, path=path, idem_key=idem_key, payload=body, status=200, body=wb
        )
        return 200, copy.deepcopy(wb)

    if "/skill-patches/" in tail and tail.endswith(":approve"):
        if method != "POST":
            return 405, {"detail": "Method Not Allowed"}
        eid, rest = tail.split("/skill-patches/", 1)
        cluster_id = rest[: -len(":approve")]
        wb = wb_map.setdefault(eid, _default_reimaginer_workbench_state(eid))
        matched = next((c for c in wb["disagreementClusters"] if c["clusterId"] == cluster_id), None)
        if matched is None:
            return 404, {"detail": f"cluster_not_found:{cluster_id}"}
        matched["approved"] = True
        patch_rec = {
            "clusterId": cluster_id,
            "approvedBy": user_id,
            "approvedAtUtc": _now_iso(),
            "patchDigestSha256": hashlib.sha256(matched["proposedSkillPatch"].encode("utf-8")).hexdigest(),
        }
        wb["approvedSkillPatches"].append(patch_rec)
        state.store_idempotency(
            org_id=org_id, method=method, path=path, idem_key=idem_key, payload=body, status=200, body=wb
        )
        return 200, copy.deepcopy(wb)

    return 404, {"detail": "fde_reimaginer_route_not_found"}


def _dispatch_cluster_day2(
    state: _LocalForwardState,
    *,
    org_id: str,
    is_admin: bool,
    clu_id: str,
    clu: dict[str, Any],
    parts: list[str],
    method: str,
    query: dict[str, list[str]],
    body: dict[str, Any],
    idem_key: str | None = None,
    path: str = "",
) -> tuple[int, Any] | None:
    if len(parts) == 1 and method == "DELETE":
        if not is_admin:
            return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
        removed = state.clusters.get(org_id, {}).pop(clu_id, None)
        if removed is None:
            return 404, {"detail": {"code": "CLUSTER_NOT_FOUND", "message": f"Cluster '{clu_id}' not found."}}
        removed["status"] = "DEALLOCATED"
        return 200, removed
    if len(parts) == 2 and parts[1] == "ssh" and method == "GET":
        keys = state.cluster_ssh_keys.get(org_id, {}).get(clu_id, [])
        return 200, {
            "clusterId": clu_id,
            "enabled": bool(keys),
            "keyCount": len(keys),
            "publicKeys": list(keys),
            "canManageKeys": is_admin,
        }
    if len(parts) == 3 and parts[1] == "ssh" and parts[2] == "keys" and method in {"PUT", "POST"}:
        if not is_admin:
            return 403, {"detail": "Only organization administrators can manage cluster SSH keys"}
        kmap = state.cluster_ssh_keys.setdefault(org_id, {})
        if method == "PUT":
            kmap[clu_id] = list(body.get("publicKeys") or [])
        else:
            existing_keys = list(kmap.get(clu_id) or [])
            pk = str(body.get("publicKey") or "")
            if pk and pk not in existing_keys:
                existing_keys.append(pk)
            kmap[clu_id] = existing_keys
        return 200, {
            "clusterId": clu_id,
            "enabled": bool(kmap[clu_id]),
            "keyCount": len(kmap[clu_id]),
            "publicKeys": list(kmap[clu_id]),
            "canManageKeys": True,
        }
    if len(parts) == 2 and parts[1] == "node-access" and method == "PUT":
        if not is_admin:
            return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
        if bool(body.get("nodeAdminEnabled")) and not bool(body.get("nodeAdminRiskAcknowledged")):
            return 422, {"detail": "nodeAdminRiskAcknowledged must be true when enabling nodeAdminEnabled."}
        level = (
            "customer_node_admin"
            if body.get("nodeAdminEnabled")
            else "customer_ssh_nonroot"
            if body.get("nodeRemoteAccessEnabled")
            else "managed_no_ssh"
        )
        clu["nodeAccessLevel"] = level
        clu["nodeRemoteAccessEnabled"] = bool(body.get("nodeRemoteAccessEnabled", False))
        clu["nodeAdminEnabled"] = bool(body.get("nodeAdminEnabled", False))
        clu["nodeRemoteAccessAuthorizedCidrs"] = body.get("nodeRemoteAccessAuthorizedCidrs")
        clu["requiresReimageOnRelease"] = bool(body.get("nodeAdminEnabled", False))
        return 200, clu
    if len(parts) == 3 and parts[1] == "node-access" and parts[2] == "reimage-complete" and method == "POST":
        if not is_admin:
            return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
        clu["nodeAccessLevel"] = "managed_no_ssh"
        clu["nodeRemoteAccessEnabled"] = False
        clu["nodeAdminEnabled"] = False
        clu["nodeRemoteAccessAuthorizedCidrs"] = []
        clu["requiresReimageOnRelease"] = False
        clu["lastReimageWorkflowId"] = body.get("workflowId")
        return 200, clu
    if len(parts) >= 2 and parts[1] == "private-links":
        plmap = state.cluster_private_links.setdefault(org_id, {})
        if len(parts) == 2 and method == "GET":
            links = [rec for rec in plmap.values() if rec["clusterId"] == clu_id]
            return 200, {"privateLinks": links}
        if len(parts) == 2 and method == "POST":
            if not is_admin:
                return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
            lid = f"pl_{uuid.uuid4().hex[:8]}"
            rec = {
                "id": lid,
                "clusterId": clu_id,
                "connectivityType": body.get("connectivityType") or "aws_privatelink",
                "customerCloudAccountId": body.get("customerCloudAccountId"),
                "customerRegion": body.get("customerRegion") or "us-east-1",
                "customerVpcOrNetwork": body.get("customerVpcOrNetwork"),
                "allowedPrincipals": list(body.get("allowedPrincipals") or []),
                "status": "PROVISIONED",
                "verified": False,
            }
            plmap[lid] = rec
            return 200, rec
        if len(parts) < 3:
            return 405, {"detail": "Method Not Allowed"}
        lid = parts[2]
        link_rec = plmap.get(lid)
        if link_rec is None or link_rec["clusterId"] != clu_id:
            return 404, {"detail": "private_link_not_found"}
        if len(parts) == 4 and parts[3] == "verify" and method == "POST":
            link_rec["verified"] = True
            link_rec["status"] = "VERIFIED"
            return 200, link_rec
        if len(parts) == 3 and method == "DELETE":
            if not is_admin:
                return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
            plmap.pop(lid, None)
            return 200, {"id": lid, "clusterId": clu_id, "deleted": True}
    if len(parts) >= 3 and parts[1] == "storage" and parts[2] == "s3-mounts":
        s3map = state.cluster_s3_mounts.setdefault(org_id, {})
        if len(parts) == 3 and method == "GET":
            mounts = [m for m in s3map.values() if m["clusterId"] == clu_id]
            return 200, {"mounts": mounts}
        if len(parts) == 3 and method == "POST":
            if not is_admin:
                return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
            mid = f"mnt_{uuid.uuid4().hex[:8]}"
            mrec = {
                "id": mid,
                "clusterId": clu_id,
                "mountName": body.get("mountName"),
                "providerType": body.get("providerType") or "aws_s3",
                "bucketName": body.get("bucketName"),
                "region": body.get("region") or "us-east-1",
                "endpointUrl": body.get("endpointUrl"),
                "prefix": body.get("prefix") or "",
                "readOnly": bool(body.get("readOnly", True)),
                "authMode": body.get("authMode") or "aws_iam_role_sts",
                "status": "MOUNTED",
                "verified": False,
            }
            s3map[mid] = mrec
            return 200, mrec
        if len(parts) < 4:
            return 405, {"detail": "Method Not Allowed"}
        mid = parts[3]
        existing_mount = s3map.get(mid)
        if existing_mount is None or existing_mount["clusterId"] != clu_id:
            return 404, {"detail": "s3_mount_not_found"}
        if len(parts) == 5 and parts[4] == "verify" and method == "POST":
            existing_mount["verified"] = True
            existing_mount["status"] = "VERIFIED"
            return 200, existing_mount
        if len(parts) == 4 and method == "DELETE":
            if not is_admin:
                return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
            s3map.pop(mid, None)
            return 200, {"id": mid, "clusterId": clu_id, "deleted": True}
    if len(parts) == 3 and parts[1] == "lustre" and parts[2] == "resize" and method == "POST":
        if not is_admin:
            return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
        new_gib = int(body.get("newCapacityGib") or 0)
        if new_gib < 250:
            return 422, {"detail": "newCapacityGib must be >= 250"}
        clu["lustreEnabled"] = True
        clu.setdefault("lustre", {})["capacityGib"] = new_gib
        if body.get("requestedTierMbpsPerTib") is not None:
            clu["lustre"]["tierMbpsPerTib"] = int(body["requestedTierMbpsPerTib"])
        return 200, clu
    if len(parts) == 3 and parts[1] == "upgrade" and parts[2] == "converge-gpu-nodes" and method == "POST":
        if not is_admin:
            return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
        op_id = f"upg_op_{uuid.uuid4().hex[:8]}"
        conv_rec = {
            "operationId": op_id,
            "clusterId": clu_id,
            "status": "SUCCEEDED",
            "disruptionMode": body.get("disruptionMode") or "checkpoint_gated_maintenance_window",
            "soakDurationSeconds": int(body.get("soakDurationSeconds") or 3600),
        }
        state.cluster_upgrades.setdefault(org_id, {})[op_id] = conv_rec
        return 200, conv_rec
    if len(parts) == 2 and parts[1] == "compute-nodes" and method == "POST":
        if not is_admin:
            return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
        prev_cn = dict(clu.get("computeNodes") or {})
        defaults: dict[str, Any] = {
            "cpuComputeNodes": 4,
            "cpuArchitecture": None,
            "cpuMachineType": None,
            "capacityType": "spot",
            "simulatedGpusPerCpuNode": 64,
            "kwokVirtualGpuNodes": 125,
            "simulatedGpusPerKwokNode": 64,
            "simulatedAcceleratorType": "b200",
            "physicalGpuSpotNodes": 0,
        }
        merged_cn = {**defaults, **prev_cn}
        for key in defaults:
            if key in body and body[key] is not None:
                merged_cn[key] = body[key]
        clu["computeNodes"] = merged_cn
        return 200, clu
    if len(parts) == 2 and parts[1] == "self-heal" and method == "POST":
        if not is_admin:
            return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
        return 200, {
            "clusterId": clu_id,
            "status": "SELF_HEALED",
            "faultedUnitId": body.get("faultedUnitId") or "gpu-unit-01",
            "faultTrigger": body.get("faultTrigger") or "DCGM_FI_DEV_XID_ERRORS=79",
            "replacementUnitId": f"spare_{uuid.uuid4().hex[:6]}",
        }
    if len(parts) == 3 and parts[1] == "contract-delivery" and parts[2] == "reconcile" and method == "POST":
        return 200, {
            "clusterId": clu_id,
            "environment": body.get("environment") or "test",
            "drifted": False,
            "escalationTriggered": False,
            "includeCanonicalPresets": bool(body.get("includeCanonicalPresets", True)),
        }
    if len(parts) == 3 and parts[1] == "prepayment" and parts[2] == "remittance-advice" and method == "POST":
        clu["status"] = "PREPAYMENT_VERIFICATION_PENDING"
        clu["canStageControlPlane"] = True
        clu["bankWireReference"] = body.get("bankWireReference")
        return 200, clu
    if len(parts) == 3 and parts[1] == "observability" and parts[2] == "grafana":
        gmap = state.cluster_grafana.setdefault(org_id, {})
        if method == "GET":
            pub = bool(gmap.get(clu_id, False))
            return 200, {
                "publicGrafana": pub,
                "status": "ready" if pub else "off",
                "url": f"https://grafana.example.test/{clu_id}" if pub else None,
                "canManage": is_admin,
            }
        if method == "PATCH":
            if not is_admin:
                return 403, {"detail": "Only active organization owners and administrators can manage Grafana"}
            pub = bool(body.get("publicGrafana", False))
            gmap[clu_id] = pub
            return 200, {
                "publicGrafana": pub,
                "status": "ready" if pub else "off",
                "url": f"https://grafana.example.test/{clu_id}" if pub else None,
                "canManage": True,
            }
    if len(parts) == 2 and parts[1] == "swap-generation" and method == "POST":
        if not is_admin:
            return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
        clu["acceleratorType"] = str(body.get("targetAccelerator") or clu.get("acceleratorType") or "b200")
        if body.get("targetXpuCount") is not None:
            clu["requestedXpus"] = int(body["targetXpuCount"])
        return 200, clu
    if len(parts) == 2 and parts[1] == "manifests" and method == "GET":
        return 200, {
            "clusterId": clu_id,
            "manifests": [{"kind": "Namespace", "name": f"tenant-{clu_id}"}],
        }
    if len(parts) == 2 and parts[1] == "hardware-faults" and method == "GET":
        incidents = list(state.cluster_hardware_faults.get(org_id, {}).get(clu_id, []))
        status_vals = query.get("status") or []
        status_f = status_vals[0] if status_vals else None
        if status_f:
            incidents = [i for i in incidents if i.get("status") == status_f]
        return 200, {"clusterId": clu_id, "incidents": incidents, "count": len(incidents)}
    if len(parts) == 4 and parts[1] == "hardware-faults" and parts[3] == "approve-drain" and method == "POST":
        if not is_admin:
            return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
        incidents = state.cluster_hardware_faults.get(org_id, {}).get(clu_id, [])
        inc = next((i for i in incidents if i.get("incidentId") == parts[2]), None)
        if inc is None:
            return 404, {"detail": "hardware_fault_incident_not_found"}
        inc["status"] = "drain_approved"
        inc["approvedBootId"] = body.get("bootId")
        inc["approvalReason"] = body.get("reason") or ""
        return 200, inc
    if len(parts) == 2 and parts[1] == "remediation-policy":
        rpmap = state.cluster_remediation_policies.setdefault(org_id, {})
        if method == "GET":
            return 200, rpmap.get(
                clu_id,
                {
                    "clusterId": clu_id,
                    "mode": "notify_only",
                    "fleetCircuitBreakerPct": 20.0,
                    "repeatFaultWindowHours": 72,
                    "repeatFaultMaxCount": 2,
                    "idleGraceSeconds": 60,
                },
            )
        if method == "PUT":
            if not is_admin:
                return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
            rec_rp = {
                "clusterId": clu_id,
                "mode": body.get("mode") or "notify_only",
                "fleetCircuitBreakerPct": float(body.get("fleetCircuitBreakerPct", 20.0)),
                "repeatFaultWindowHours": int(body.get("repeatFaultWindowHours", 72)),
                "repeatFaultMaxCount": int(body.get("repeatFaultMaxCount", 2)),
                "idleGraceSeconds": int(body.get("idleGraceSeconds", 60)),
                "customerOptInReceiptId": body.get("customerOptInReceiptId"),
            }
            rpmap[clu_id] = rec_rp
            return 200, rec_rp
    if len(parts) >= 3 and parts[1] == "audit-logs":
        cfg_map = state.cluster_audit_configs.setdefault(org_id, {})
        sink_map = state.cluster_audit_sinks.setdefault(org_id, {})
        ev_map = state.cluster_audit_events.setdefault(org_id, {})
        sa_digest = hashlib.sha256(f"{org_id}:{clu_id}".encode()).hexdigest()[:12]
        writer_sa = f"sa-vcal-{sa_digest}@example-project.iam.gserviceaccount.com"
        issuer = f"https://{clu_id}.clusters.example.com"
        current_cfg = cfg_map.setdefault(
            clu_id,
            {
                "clusterId": clu_id,
                "tenantId": org_id,
                "enabled": False,
                "policyProfile": "cis_default",
                "deliveryMode": "sidecar_webhook",
                "preserveForwardCisStdout": True,
                "nonBlockingWebhookMode": "batch",
                "flushIntervalSeconds": 30,
                "maxBatchBytes": 5_242_880,
                "writerServiceAccountEmail": writer_sa,
                "oidcIssuer": issuer,
                "oidcDiscoveryRbacEnabled": True,
                "redactionGuarantees": [
                    "secrets_metadata_only",
                    "configmaps_metadata_only",
                    "tokenreviews_metadata_only",
                    "private_jwk_fields_stripped",
                ],
            },
        )
        cluster_sinks = [s for s in sink_map.values() if s["clusterId"] == clu_id]
        if len(parts) == 3 and parts[2] == "config":
            if method == "GET":
                return 200, {
                    **current_cfg,
                    "activeSinkCount": len(cluster_sinks),
                    "verifiedSinkCount": sum(1 for s in cluster_sinks if s.get("verified")),
                    "reconciliationStatus": "reconciled"
                    if (current_cfg["enabled"] and cluster_sinks)
                    else "ready"
                    if current_cfg["enabled"]
                    else "disabled",
                }
            if method == "PUT":
                if not is_admin:
                    return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
                if "enabled" in body and body["enabled"] is not None:
                    current_cfg["enabled"] = bool(body["enabled"])
                if "policyProfile" in body and body["policyProfile"] is not None:
                    prof = str(body["policyProfile"])
                    if prof not in {"cis_default", "metadata_all", "request_all"}:
                        return 422, {"detail": {"code": "INVALID_AUDIT_POLICY_PROFILE"}}
                    current_cfg["policyProfile"] = prof
                if "flushIntervalSeconds" in body and body["flushIntervalSeconds"] is not None:
                    current_cfg["flushIntervalSeconds"] = int(body["flushIntervalSeconds"])
                if "maxBatchBytes" in body and body["maxBatchBytes"] is not None:
                    current_cfg["maxBatchBytes"] = int(body["maxBatchBytes"])
                return 200, {
                    **current_cfg,
                    "activeSinkCount": len(cluster_sinks),
                    "verifiedSinkCount": sum(1 for s in cluster_sinks if s.get("verified")),
                    "reconciliationStatus": "reconciled"
                    if (current_cfg["enabled"] and cluster_sinks)
                    else "ready"
                    if current_cfg["enabled"]
                    else "disabled",
                }
        if len(parts) == 3 and parts[2] == "oidc-identity" and method == "GET":
            kid = hashlib.sha256(f"{org_id}:{clu_id}:kid".encode()).hexdigest()[:16]
            public_jwks = {
                "keys": [
                    {
                        "kty": "EC",
                        "crv": "P-256",
                        "use": "sig",
                        "alg": "ES256",
                        "kid": kid,
                        "x": "f83OJ3D2xF1Bg8vub9tLe1gHMzV76e8Tus9uPHvRVEU",
                        "y": "x_FEzRu9m36HLN_tue659LNpXW6pCyStikYjKIWI5a0",
                    }
                ]
            }
            return 200, {
                "clusterId": clu_id,
                "tenantId": org_id,
                "issuer": issuer,
                "jwksUri": f"{issuer}/openid/v1/jwks",
                "openidConfigurationUri": f"{issuer}/.well-known/openid-configuration",
                "jwks": public_jwks,
                "jwksSha256": hashlib.sha256(
                    json.dumps(public_jwks, sort_keys=True, separators=(",", ":")).encode("utf-8")
                ).hexdigest(),
                "jwksSource": "synthesized_local",
                "writerServiceAccountEmail": writer_sa,
                "kubectlCommands": {
                    "fetchJwks": "kubectl get --raw /openid/v1/jwks",
                    "fetchOpenidConfiguration": "kubectl get --raw /.well-known/openid-configuration",
                },
                "wifSetupGuide": {
                    "gcsPerClusterGsaCommand": (
                        "gcloud storage buckets add-iam-policy-binding gs://<YOUR_AUDIT_BUCKET> "
                        f'--member="serviceAccount:{writer_sa}" --role="roles/storage.objectCreator"'
                    ),
                    "gcpWifCreateOidcProviderCommand": (
                        "gcloud iam workload-identity-pools providers create-oidc <PROVIDER_ID> "
                        "--location=global --workload-identity-pool=<POOL_ID> "
                        f'--issuer-uri="{issuer}" --jwk-json-path=./cluster-jwks.json '
                        '--attribute-mapping="google.subject=assertion.sub"'
                    ),
                    "cliExportJwksCommand": (
                        f"fwdi clusters audit-logs oidc-identity {clu_id} --jwks-out ./cluster-jwks.json"
                    ),
                },
            }
        if len(parts) >= 3 and parts[2] == "sinks":
            if len(parts) == 3 and method == "GET":
                return 200, {"clusterId": clu_id, "sinks": cluster_sinks, "count": len(cluster_sinks)}
            if len(parts) == 3 and method == "POST":
                if not is_admin:
                    return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
                if not idem_key:
                    return 400, {"detail": {"code": "idempotency_key_required"}}
                hit = state.check_idempotency(org_id=org_id, method=method, path=path, idem_key=idem_key, payload=body)
                if hit is not None:
                    return hit
                stype = str(body.get("sinkType") or "").lower()
                if stype not in {"gcs", "s3", "webhook"}:
                    return 422, {"detail": {"code": "INVALID_SINK_TYPE"}}
                cfg_payload: dict[str, Any] = {}
                if stype == "gcs":
                    raw_b = str(body.get("bucket") or "").strip()
                    if raw_b.startswith("gs://"):
                        raw_b = raw_b[5:].strip("/")
                    if not raw_b:
                        return 422, {"detail": {"code": "INVALID_BUCKET"}}
                    amode = str(body.get("authMode") or "per_cluster_gsa")
                    cfg_payload = {
                        "bucket": raw_b,
                        "prefix": str(body.get("prefix") or "k8s-audit-logs").strip("/"),
                        "authMode": amode,
                    }
                    if amode == "customer_wif":
                        aud = str(body.get("wifAudience") or "").strip()
                        if not aud.startswith("//iam.googleapis.com/projects/"):
                            return 422, {"detail": {"code": "INVALID_WIF_AUDIENCE"}}
                        cfg_payload["wifAudience"] = aud
                        if body.get("wifServiceAccountEmail"):
                            cfg_payload["wifServiceAccountEmail"] = str(body["wifServiceAccountEmail"]).strip()
                elif stype == "s3":
                    raw_b = str(body.get("bucket") or "").strip()
                    if raw_b.startswith("s3://"):
                        raw_b = raw_b[5:].strip("/")
                    if not raw_b or not body.get("roleArn") or not body.get("region"):
                        return 422, {"detail": {"code": "INVALID_S3_SINK"}}
                    cfg_payload = {
                        "bucket": raw_b,
                        "prefix": str(body.get("prefix") or "k8s-audit-logs").strip("/"),
                        "region": str(body["region"]),
                        "roleArn": str(body["roleArn"]),
                    }
                else:
                    wurl = str(body.get("url") or "").strip()
                    parsed_w = urlparse(wurl)
                    whost = (parsed_w.hostname or "").rstrip(".").lower()
                    blocked_ip = False
                    if whost:
                        try:
                            ip_obj = ipaddress.ip_address(whost)
                            blocked_ip = (
                                ip_obj.is_private
                                or ip_obj.is_loopback
                                or ip_obj.is_link_local
                                or ip_obj.is_multicast
                                or ip_obj.is_reserved
                                or ip_obj.is_unspecified
                            )
                        except ValueError:
                            blocked_ip = False
                    if (
                        parsed_w.scheme != "https"
                        or not whost
                        or blocked_ip
                        or whost in {"localhost", "metadata.google.internal", "metadata.goog"}
                        or whost.endswith((".internal", ".local", ".cluster.local"))
                    ):
                        return 422, {"detail": {"code": "SSRF_HOST_BLOCKED"}}
                    cfg_payload = {"url": wurl}
                    if body.get("secretRef"):
                        cfg_payload["secretRef"] = str(body["secretRef"])
                sid = f"asnk_{uuid.uuid4().hex[:10]}"
                rec_sink: dict[str, Any] = {
                    "sinkId": sid,
                    "id": sid,
                    "clusterId": clu_id,
                    "tenantId": org_id,
                    "name": str(body.get("name") or sid),
                    "sinkType": stype,
                    "config": cfg_payload,
                    "status": "ACTIVE" if stype == "webhook" else "PENDING_IAM",
                    "verified": False,
                    "writerServiceAccountEmail": writer_sa,
                }
                sink_map[sid] = rec_sink
                current_cfg["enabled"] = True
                state.store_idempotency(
                    org_id=org_id,
                    method=method,
                    path=path,
                    idem_key=idem_key,
                    payload=body,
                    status=201,
                    body=rec_sink,
                )
                return 201, rec_sink
            if len(parts) >= 4:
                sid = parts[3]
                srec = sink_map.get(sid)
                if srec is None or srec["clusterId"] != clu_id:
                    return 404, {"detail": {"code": "SINK_NOT_FOUND"}}
                if len(parts) == 5 and parts[4] == "verify" and method == "POST":
                    if not is_admin:
                        return 403, {
                            "detail": "Organization owner or admin role is required for cluster administration."
                        }
                    srec["verified"] = True
                    srec["status"] = "VERIFIED"
                    return 200, {**srec, "checks": [{"check": "destination_contract", "status": "pass"}]}
                if len(parts) == 4 and method == "DELETE":
                    if not is_admin:
                        return 403, {
                            "detail": "Organization owner or admin role is required for cluster administration."
                        }
                    sink_map.pop(sid, None)
                    return 200, {"sinkId": sid, "id": sid, "clusterId": clu_id, "deleted": True}
        if len(parts) == 3 and parts[2] == "events" and method == "GET":
            items = list(ev_map.get(clu_id, []))
            q_verb = (query.get("verb") or [""])[0] or None
            q_ns = (query.get("namespace") or [""])[0] or None
            q_res = (query.get("resource") or [""])[0] or None
            q_user = (query.get("user") or [""])[0] or None
            q_fmt = (query.get("format") or ["json"])[0]
            if q_verb:
                items = [e for e in items if e.get("verb") == q_verb]
            if q_ns:
                items = [e for e in items if (e.get("objectRef") or {}).get("namespace") == q_ns]
            if q_res:
                items = [e for e in items if (e.get("objectRef") or {}).get("resource") == q_res]
            if q_user:
                items = [e for e in items if (e.get("user") or {}).get("username") == q_user]
            if q_fmt == "ndjson":
                return 200, "".join(json.dumps(e, sort_keys=True) + "\n" for e in items)
            return 200, {
                "clusterId": clu_id,
                "apiVersion": "audit.k8s.io/v1",
                "kind": "EventList",
                "events": items,
                "count": len(items),
            }
    return None


def _dispatch_compute_pods(
    state: _LocalForwardState,
    *,
    org_id: str,
    path: str,
    method: str,
    query: dict[str, list[str]],
    body: dict[str, Any],
    idem_key: str | None = None,
) -> tuple[int, Any] | None:
    if path == "/v1/compute/availability" and method == "GET":
        offers = _local_compute_availability_offers()
        q_kind = ((query.get("computeKind") or [""])[0] or "").strip().lower()
        q_cap = ((query.get("capacityType") or [""])[0] or "").strip().lower()
        q_cloud = ((query.get("cloud") or [""])[0] or "").strip().lower()
        q_res = ((query.get("residency") or [""])[0] or "").strip().lower()
        q_sku = ((query.get("sku") or query.get("sku_id") or [""])[0] or "").strip().lower()
        q_avail_only = ((query.get("availableOnly") or [""])[0] or "").strip().lower() in {"true", "1", "yes"}
        if q_kind and q_kind != "all":
            offers = [o for o in offers if str(o.get("computeKind", "")).lower() == q_kind]
        if q_cap and q_cap != "all":
            offers = [o for o in offers if str(o.get("capacityType", "")).lower() == q_cap]
        if q_cloud and q_cloud != "any":
            offers = [o for o in offers if str(o.get("cloud", "")).lower() == q_cloud]
        if q_res and q_res != "global":
            offers = [o for o in offers if str(o.get("residency", "")).lower() == q_res]
        if q_sku:
            offers = [o for o in offers if str(o.get("skuId", "")).lower() == q_sku]
        if q_avail_only:
            offers = [o for o in offers if o.get("availabilityState") == "available"]
        resp_avail: dict[str, Any] = {
            "asOf": _now_iso(),
            "quoteTtlSeconds": 300,
            "offers": offers,
        }
        if "sku_id" in query or "placement_zone" in query:
            resp_avail["sku_id"] = (query.get("sku_id") or [""])[0]
            resp_avail["placement_zone"] = (query.get("placement_zone") or ["global"])[0]
            resp_avail["reserves_hardware"] = False
            resp_avail["available"] = any(o.get("availabilityState") == "available" for o in offers)
        return 200, resp_avail

    if path == "/v1/compute/pods":
        pmap = state.compute_pods.setdefault(org_id, {})
        if method == "GET":
            items = list(pmap.values())
            q_status = ((query.get("status") or [""])[0] or "").strip().lower()
            q_kind = ((query.get("computeKind") or [""])[0] or "").strip().lower()
            q_cap = ((query.get("capacityType") or [""])[0] or "").strip().lower()
            q_cloud = ((query.get("cloud") or [""])[0] or "").strip().lower()
            q_region = ((query.get("region") or [""])[0] or "").strip().lower()
            q_limit_raw = (query.get("limit") or [""])[0]
            if q_status:
                items = [p for p in items if str(p.get("status", "")).lower() == q_status]
            if q_kind:
                items = [p for p in items if str(p.get("computeKind", "")).lower() == q_kind]
            if q_cap:
                items = [p for p in items if str(p.get("capacityType", "")).lower() == q_cap]
            if q_cloud and q_cloud != "any":
                items = [p for p in items if str(p.get("cloud", "")).lower() == q_cloud]
            if q_region:
                items = [p for p in items if str(p.get("region", "")).lower() == q_region]
            if q_limit_raw:
                try:
                    items = items[: max(0, int(q_limit_raw))]
                except ValueError:
                    return 422, {"detail": {"code": "INVALID_LIMIT", "message": "limit must be an integer."}}
            return 200, {"pods": copy.deepcopy(items), "count": len(items), "hasMore": False, "nextCursor": None}
        if method == "POST":
            hit = state.check_idempotency(org_id=org_id, method=method, path=path, idem_key=idem_key, payload=body)
            if hit is not None:
                return hit
            try:
                req = CreateComputePodRequest.model_validate(body)
            except ValueError as exc:
                return 422, {"detail": {"code": "VALIDATION_ERROR", "message": str(exc)}}
            matched_rate = 0.48
            if req.compute_kind == "cpu":
                matched_rate = 0.05
            else:
                sku_lower = (req.sku_id or "l4").lower()
                for off in _local_compute_availability_offers():
                    if (
                        str(off.get("skuId", "")).lower() == sku_lower
                        and off.get("availabilityState") == "available"
                        and (req.capacity_type == "auto_cheapest" or off.get("capacityType") == req.capacity_type)
                    ):
                        if off.get("hourlyRateUsd") is not None:
                            matched_rate = float(off["hourlyRateUsd"])
                            break
            if (
                req.max_hourly_price_usd is not None
                and req.capacity_type in {"spot", "auto_cheapest"}
                and req.max_hourly_price_usd < matched_rate
            ):
                return 409, {
                    "detail": {
                        "code": "SPOT_PRICE_EXCEEDED_MAX_BID",
                        "message": (
                            f"Live Spot quote ${matched_rate:.2f}/hr exceeds maxHourlyPriceUsd "
                            f"${req.max_hourly_price_usd:.2f}/hr."
                        ),
                    }
                }
            pod_id = f"cpod_local_{uuid.uuid4().hex[:10]}"
            resolved_cloud = req.cloud if req.cloud and req.cloud != "any" else "gcp"
            resolved_region = req.region if req.region and req.region != "auto" else "us-central1"
            resolved_residency = req.residency or "us_only"
            enriched_ports: list[dict[str, Any]] = []
            for p_cfg in req.ports or []:
                p_dict = p_cfg.model_dump(by_alias=True, exclude_none=True)
                if p_cfg.protocol == "http":
                    p_dict["url"] = f"https://{pod_id}-{p_cfg.port}.tunnels.{resolved_region}.example.fwdi.ai"
                    p_dict["status"] = "active"
                else:
                    ext_port = state.allocate_edge_port()
                    p_dict["host"] = _LOCAL_TCP_EDGE_IP
                    p_dict["externalPort"] = ext_port
                    p_dict["endpoint"] = f"{_LOCAL_TCP_EDGE_IP}:{ext_port}"
                    p_dict["status"] = "active"
                enriched_ports.append(p_dict)

            ssh_host: str | None = None
            ssh_port: int | None = None
            ssh_endpoint: str | None = None
            if req.ssh_enabled:
                ssh_host = f"ssh.{resolved_region}.example.fwdi.ai"
                ssh_port = state.allocate_edge_port()
                ssh_endpoint = f"ssh://root@{ssh_host}:{ssh_port}"

            now_ts = _now_iso()
            pod_rec: dict[str, Any] = {
                "id": pod_id,
                "name": req.name or pod_id,
                "organizationId": org_id,
                "status": "running",
                "image": req.image,
                "imagePullSecretRef": req.image_pull_secret_ref,
                "computeKind": req.compute_kind,
                "skuId": req.sku_id,
                "gpuCount": req.gpu_count,
                "vcpus": req.vcpus,
                "memoryGib": req.memory_gib,
                "arch": req.arch,
                "ephemeralDiskGib": req.ephemeral_disk_gib,
                "capacityType": req.capacity_type,
                "interruptionPolicy": req.interruption_policy,
                "maxHourlyPriceUsd": req.max_hourly_price_usd,
                "lockedHourlyRateUsd": matched_rate,
                "allowFallbackToOnDemand": req.allow_fallback_to_on_demand,
                "cloud": resolved_cloud,
                "residency": resolved_residency,
                "region": resolved_region,
                "command": req.command,
                "args": req.args,
                "env": req.env,
                "secretRefs": [s.model_dump(by_alias=True) for s in (req.secret_refs or [])],
                "ports": enriched_ports,
                "volumeMounts": [v.model_dump(by_alias=True) for v in (req.volume_mounts or [])],
                "sshEnabled": req.ssh_enabled,
                "sshAllowedCidrs": list(req.ssh_allowed_cidrs or []),
                "sshHost": ssh_host,
                "sshPort": ssh_port,
                "sshEndpoint": ssh_endpoint,
                "createdAt": now_ts,
                "updatedAt": now_ts,
            }
            pod_rec = {k: v for k, v in pod_rec.items() if v is not None}
            pmap[pod_id] = pod_rec
            state.store_idempotency(
                org_id=org_id,
                method=method,
                path=path,
                idem_key=idem_key,
                payload=body,
                status=201,
                body=pod_rec,
            )
            return 201, copy.deepcopy(pod_rec)

    if path.startswith("/v1/compute/pods/"):
        parts = path[len("/v1/compute/pods/") :].split("/")
        pid = parts[0]
        found_pod = state.compute_pods.get(org_id, {}).get(pid)
        if found_pod is None:
            return 404, {"detail": {"code": "COMPUTE_POD_NOT_FOUND", "message": f"Compute pod '{pid}' not found."}}
        if len(parts) == 1 and method == "GET":
            return 200, copy.deepcopy(found_pod)
        if len(parts) == 1 and method == "DELETE":
            removed_pod = state.compute_pods[org_id].pop(pid)
            removed_pod["status"] = "terminated"
            removed_pod["terminatedAt"] = _now_iso()
            removed_pod["deleted"] = True
            return 200, copy.deepcopy(removed_pod)
        if len(parts) == 2 and parts[1] == "ports" and method == "GET":
            return 200, {
                "podId": pid,
                "ports": copy.deepcopy(found_pod.get("ports") or []),
                "sshEnabled": bool(found_pod.get("sshEnabled", False)),
                "sshHost": found_pod.get("sshHost"),
                "sshPort": found_pod.get("sshPort"),
                "sshEndpoint": found_pod.get("sshEndpoint"),
                "sshAllowedCidrs": list(found_pod.get("sshAllowedCidrs") or []),
            }
        if len(parts) == 2 and parts[1] == "exec" and method == "POST":
            raw_cmd = body.get("command")
            if isinstance(raw_cmd, list):
                cmd_display = " ".join(str(tok) for tok in raw_cmd)
            else:
                cmd_display = str(raw_cmd or "")
            if not cmd_display.strip():
                return 422, {"detail": {"code": "INVALID_COMMAND", "message": "command must be non-empty."}}
            return 200, {
                "podId": pid,
                "exitCode": 0,
                "stdout": f"[local-emulator-pod:{pid}] {cmd_display}\n",
                "stderr": "",
                "durationMs": 12,
            }
        if len(parts) == 2 and parts[1] == "ssh-token" and method == "POST":
            req_cidrs = body.get("allowedCidrs")
            if req_cidrs is not None:
                try:
                    effective_cidrs = validate_cidr_allowlist(req_cidrs, field_name="allowedCidrs", allow_empty=False)
                except ValueError as exc:
                    return 422, {"detail": {"code": "INVALID_CIDR", "message": str(exc)}}
            else:
                pod_cidrs = found_pod.get("sshAllowedCidrs")
                if not pod_cidrs:
                    return 422, {
                        "detail": {
                            "code": "SSH_ALLOWLIST_REQUIRED",
                            "message": "A non-empty CIDR allowlist is required to mint a Compute Pod SSH token.",
                        }
                    }
                effective_cidrs = list(pod_cidrs)
            ttl_sec = int(body.get("ttlSeconds") or 300)
            if ttl_sec < 1:
                return 422, {"detail": {"code": "INVALID_TTL", "message": "ttlSeconds must be >= 1."}}
            region_name = str(found_pod.get("region") or "us-central1")
            ssh_host = str(found_pod.get("sshHost") or f"ssh.{region_name}.example.fwdi.ai")
            ssh_port = int(found_pod.get("sshPort") or state.allocate_edge_port())
            found_pod["sshEnabled"] = True
            found_pod["sshHost"] = ssh_host
            found_pod["sshPort"] = ssh_port
            found_pod["sshEndpoint"] = f"ssh://root@{ssh_host}:{ssh_port}"
            found_pod["sshAllowedCidrs"] = effective_cidrs
            return 200, {
                "podId": pid,
                "host": ssh_host,
                "port": ssh_port,
                "username": "root",
                "endpoint": f"ssh://root@{ssh_host}:{ssh_port}",
                "certificate": f"ssh-ed25519-cert-v01@openssh.com AAAALocalPodCert_{pid}",
                "token": f"sshtok_pod_local_{uuid.uuid4().hex[:12]}",
                "allowedCidrs": effective_cidrs,
                "ttlSeconds": ttl_sec,
                "expiresAt": _future_iso(ttl_sec),
                "sshCommand": f"ssh -p {ssh_port} root@{ssh_host}",
            }
    return None


def _dispatch_sandboxes(
    state: _LocalForwardState,
    *,
    org_id: str,
    path: str,
    method: str,
    body: dict[str, Any],
) -> tuple[int, Any] | None:
    if path == "/v1/sandboxes":
        smap = state.sandboxes.setdefault(org_id, {})
        if method == "GET":
            return 200, {"sandboxes": list(smap.values())}
        if method == "POST":
            sid = f"sbx_local_{uuid.uuid4().hex[:10]}"
            sbx_cidrs: list[str] | None = None
            if "sshAllowedCidrs" in body and body["sshAllowedCidrs"] is not None:
                try:
                    sbx_cidrs = validate_cidr_allowlist(
                        body["sshAllowedCidrs"], field_name="sshAllowedCidrs", allow_empty=False
                    )
                except ValueError as exc:
                    return 422, {"detail": {"code": "INVALID_CIDR", "message": str(exc)}}
            sbx_new: dict[str, Any] = {
                "id": sid,
                "name": body.get("name") or sid,
                "status": "running",
                "organizationId": org_id,
            }
            if sbx_cidrs is not None:
                sbx_new["sshAllowedCidrs"] = sbx_cidrs
            smap[sid] = sbx_new
            return 201, sbx_new
    if path.startswith("/v1/sandboxes/"):
        parts = path[len("/v1/sandboxes/") :].split("/")
        sid = parts[0]
        found_sbx = state.sandboxes.get(org_id, {}).get(sid)
        if found_sbx is None:
            return 404, {"detail": "sandbox_not_found"}
        if len(parts) == 1 and method == "GET":
            return 200, found_sbx
        if len(parts) == 1 and method == "DELETE":
            del state.sandboxes[org_id][sid]
            return 200, {"id": sid, "deleted": True}
        if len(parts) == 2 and parts[1] == "exec" and method == "POST":
            return 200, {
                "sandboxId": sid,
                "exitCode": 0,
                "stdout": f"[local-emulator-sandbox] {body.get('command', '')}\n",
                "stderr": "",
            }
        if len(parts) == 2 and parts[1] == "ssh-token" and method == "POST":
            req_cidrs = body.get("allowedCidrs")
            if req_cidrs is not None:
                try:
                    effective_cidrs = validate_cidr_allowlist(req_cidrs, field_name="allowedCidrs", allow_empty=False)
                except ValueError as exc:
                    return 422, {"detail": {"code": "INVALID_CIDR", "message": str(exc)}}
            else:
                existing_cidrs = found_sbx.get("sshAllowedCidrs")
                if not existing_cidrs:
                    return 422, {
                        "detail": {
                            "code": "SSH_ALLOWLIST_REQUIRED",
                            "message": "A non-empty CIDR allowlist is required to mint a sandbox SSH token.",
                        }
                    }
                effective_cidrs = list(existing_cidrs)
            ttl_sec = int(body.get("ttlSeconds") or 300)
            if ttl_sec < 1:
                return 422, {"detail": {"code": "INVALID_TTL", "message": "ttlSeconds must be >= 1."}}
            ssh_host = str(found_sbx.get("sshHost") or "ssh.us-central1.example.fwdi.ai")
            ssh_port = int(found_sbx.get("sshPort") or state.allocate_edge_port())
            found_sbx["sshHost"] = ssh_host
            found_sbx["sshPort"] = ssh_port
            found_sbx["sshEndpoint"] = f"ssh://root@{ssh_host}:{ssh_port}"
            found_sbx["sshAllowedCidrs"] = effective_cidrs
            return 200, {
                "sandboxId": sid,
                "host": ssh_host,
                "port": ssh_port,
                "username": "root",
                "endpoint": f"ssh://root@{ssh_host}:{ssh_port}",
                "sshEndpoint": f"ssh://root@{ssh_host}:{ssh_port}",
                "certificate": f"ssh-ed25519-cert-v01@openssh.com AAAALocalSandboxCert_{sid}",
                "token": f"sshtok_sbx_local_{uuid.uuid4().hex[:12]}",
                "allowedCidrs": effective_cidrs,
                "ttlSeconds": ttl_sec,
                "expiresAt": _future_iso(ttl_sec),
                "sshCommand": f"ssh -p {ssh_port} root@{ssh_host}",
            }
    return None


def _dispatch(
    state: _LocalForwardState,
    method: str,
    raw_path: str,
    headers: Mapping[str, str],
    body: dict[str, Any],
) -> tuple[int, Any]:
    parsed = urlparse(raw_path)
    path = unquote(parsed.path).rstrip("/") or "/"
    query = parse_qs(parsed.query)

    if path == "/health":
        return 200, {"status": "ok", "service": "fwdi-local-emulator", "mode": "local"}

    replayed = state.maybe_replay(method, path)
    if replayed is not None:
        return replayed

    ident = state.authenticate(headers)
    if ident is None:
        return 401, {"detail": "Authentication required"}
    org_id = ident["org_id"]
    user_id = ident["user_id"]
    role = ident["role"]
    is_admin = role in {"owner", "admin"}
    idem_key = (headers.get("Idempotency-Key") or headers.get("idempotency-key") or "").strip() or None

    # --- Gateway / Inference / Models ---
    if method == "GET" and path == "/v1/models":
        return 200, {
            "object": "list",
            "data": [
                {"id": "open/qwen3.8-flash", "object": "model", "owned_by": "forward-local"},
                {"id": "open/llama-3.3-70b-instruct", "object": "model", "owned_by": "forward-local"},
            ],
        }
    if method == "POST" and path == "/v1/chat/completions":
        msgs = body.get("messages") or []
        last_user = next((m.get("content", "") for m in reversed(msgs) if isinstance(m, dict)), "")
        model = str(body.get("model") or "open/qwen3.8-flash")
        return 200, {
            "id": f"chatcmpl_local_{uuid.uuid4().hex[:10]}",
            "object": "chat.completion",
            "model": model,
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": f"[local-emulator:{model}] Echo: {str(last_user)[:200]}",
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 12, "completion_tokens": 16, "total_tokens": 28},
        }

    # --- Deployments (/v1/deployments) ---
    if path == "/v1/deployments":
        org_deps = state.deployments.setdefault(org_id, {})
        if method == "GET":
            items = list(org_deps.values())
            return 200, {"deployments": items, "hasMore": False, "nextCursor": None}
        if method == "POST":
            hit = state.check_idempotency(org_id=org_id, method=method, path=path, idem_key=idem_key, payload=body)
            if hit is not None:
                return hit
            dep_id = f"dep_local_{uuid.uuid4().hex[:12]}"
            dep_rec: dict[str, Any] = {
                "id": dep_id,
                "tenantId": org_id,
                "name": str(body.get("name") or dep_id),
                "modelId": str(body.get("modelId") or "open/qwen3.8-flash"),
                "tier": str(body.get("tier") or "serverless"),
                "gpuCount": int(body.get("gpuCount") or 1),
                "minReplicas": int(body.get("minReplicas") or 0),
                "maxReplicas": int(body.get("maxReplicas") or 1),
                "status": "running",
                "desiredState": "running",
                "observedState": "running",
                "desiredGeneration": 1,
                "observedGeneration": 1,
                "labels": dict(body.get("labels") or {}) if isinstance(body.get("labels"), dict) else {},
                "createdAt": _now_iso(),
            }
            org_deps[dep_id] = dep_rec
            state.store_idempotency(
                org_id=org_id, method=method, path=path, idem_key=idem_key, payload=body, status=200, body=dep_rec
            )
            return 200, dep_rec
    if path.startswith("/v1/deployments/"):
        org_deps = state.deployments.setdefault(org_id, {})
        rest = path[len("/v1/deployments/") :].strip("/")
        parts = rest.split("/")
        dep_id = parts[0]
        existing_dep = org_deps.get(dep_id)
        if existing_dep is None:
            return 404, {"detail": "Deployment not found", "code": "NOT_FOUND", "message": "Deployment not found"}
        if len(parts) == 1:
            if method == "GET":
                return 200, existing_dep
            if method == "PATCH":
                for k, v in body.items():
                    if k not in {"id", "tenantId"}:
                        existing_dep[k] = v
                existing_dep["desiredGeneration"] = int(existing_dep.get("desiredGeneration") or 1) + 1
                existing_dep["observedGeneration"] = existing_dep["desiredGeneration"]
                return 200, existing_dep
            if method == "DELETE":
                org_deps.pop(dep_id, None)
                return 200, {"id": dep_id, "status": "deleted"}
        if len(parts) == 2 and parts[1] == "reconcile" and method == "POST":
            existing_dep["observedGeneration"] = existing_dep.get("desiredGeneration", 1)
            return 200, existing_dep

    # --- Support Requests (ENG-9252 parity) ---
    if path == "/v1/support/requests":
        org_map = state.support_requests.setdefault(org_id, {})
        if method == "GET":
            items = list(org_map.values())
            return 200, {"requests": items, "count": len(items)}
        if method == "POST":
            hit = state.check_idempotency(org_id=org_id, method=method, path=path, idem_key=idem_key, payload=body)
            if hit is not None:
                return hit
            rid = f"scr_local_{uuid.uuid4().hex[:12]}"
            rec = {
                "id": rid,
                "receiptId": rid,
                "organizationId": org_id,
                "userId": user_id,
                "subject": str(body.get("subject") or ""),
                "message": str(body.get("message") or ""),
                "severity": str(body.get("severity") or "normal"),
                "status": "queued",
                "source": "forward_cli",
                "idempotentReplay": False,
                "createdAt": _now_iso(),
            }
            org_map[rid] = rec
            state.store_idempotency(
                org_id=org_id, method=method, path=path, idem_key=idem_key, payload=body, status=201, body=rec
            )
            return 201, rec
    if method == "GET" and path.startswith("/v1/support/requests/"):
        rid = path.rsplit("/", 1)[-1]
        found_sup = state.support_requests.get(org_id, {}).get(rid)
        if found_sup is None:
            return 404, {"detail": {"code": "support_request_not_found"}}
        return 200, found_sup

    # --- Training Jobs ---
    if path == "/v1/training/jobs":
        tmap = state.training_jobs.setdefault(org_id, {})
        if method == "GET":
            return 200, {"jobs": list(tmap.values())}
        if method == "POST":
            hit = state.check_idempotency(org_id=org_id, method=method, path=path, idem_key=idem_key, payload=body)
            if hit is not None:
                return hit
            jid = f"trn_local_{uuid.uuid4().hex[:10]}"
            job = {
                "id": jid,
                "organizationId": org_id,
                "status": "succeeded",
                "baseModel": body.get("baseModel") or body.get("model") or "open/qwen3.8-flash",
                "method": body.get("method") or "lora",
                "createdAt": _now_iso(),
            }
            tmap[jid] = job
            state.store_idempotency(
                org_id=org_id, method=method, path=path, idem_key=idem_key, payload=body, status=201, body=job
            )
            return 201, job
    if method == "GET" and path.startswith("/v1/training/jobs/"):
        parts = path[len("/v1/training/jobs/") :].split("/")
        jid = parts[0]
        found_job = state.training_jobs.get(org_id, {}).get(jid)
        if found_job is None:
            return 404, {"detail": "Training job not found"}
        if len(parts) == 2 and parts[1] == "scoreboard":
            return 200, {"jobId": jid, "meanScore": 0.91, "metrics": [{"name": "pass_at_1", "score": 0.91}]}
        if len(parts) == 2 and parts[1] == "reward-curve":
            return 200, {"jobId": jid, "points": [{"step": 1, "reward": 0.4}, {"step": 2, "reward": 0.85}]}
        return 200, found_job

    # --- Architect (/v1/agents/architect/*) ---
    if path == "/v1/agents/architect/workspace" and method == "GET":
        return 200, {
            "organizationId": org_id,
            "personas": [{"id": "ops_architect", "name": "Operations Architect"}],
            "plans": state.architect_plans.get(org_id, []),
            "apps": state.architect_apps.get(org_id, []),
        }
    if path == "/v1/agents/architect/plan" and method == "POST":
        plan = {
            "planId": f"archplan_{uuid.uuid4().hex[:10]}",
            "organizationId": org_id,
            "prompt": body.get("prompt") or "",
            "buildMode": body.get("buildMode") or "guided",
            "questions": ["Confirm target SLA and human-approval boundary."],
            "prd": {"title": f"Agent Plan: {str(body.get('prompt') or 'Workflow')[:48]}", "status": "draft"},
            "createdAt": _now_iso(),
        }
        state.architect_plans.setdefault(org_id, []).append(plan)
        return 200, plan
    if path == "/v1/agents/architect/build" and method == "POST":
        flow_id = f"flow_{uuid.uuid4().hex[:8]}"
        app_rec = {
            "appId": f"archapp_{uuid.uuid4().hex[:10]}",
            "flowId": flow_id,
            "organizationId": org_id,
            "name": str(body.get("prompt") or "Architect Built App")[:64],
            "status": "ready",
            "createdAt": _now_iso(),
        }
        state.architect_apps.setdefault(org_id, []).append(app_rec)
        state.studio_flows.setdefault(org_id, {})[flow_id] = {
            "id": flow_id,
            "name": app_rec["name"],
            "nodes": [{"id": "start", "type": "agent", "name": "architect_agent"}],
            "edges": [],
            "origin": "architect",
        }
        return 200, app_rec
    if path == "/v1/agents/architect/admin/insights" and method == "GET":
        apps = state.architect_apps.get(org_id, [])
        return 200, {"organizationId": org_id, "totalApps": len(apps), "opportunities": []}

    # --- Studio (/v1/agents/studio/*) ---
    if path == "/v1/agents/studio/workspace" and method == "GET":
        return 200, {
            "organizationId": org_id,
            "flows": list(state.studio_flows.get(org_id, {}).values()),
            "connectors": list(state.studio_connectors.get(org_id, {}).values()),
            "guardrailPolicy": state.studio_policies.get(org_id)
            or {"name": "enterprise_default_policy", "applyOn": "input_and_output", "enabledGuardrails": {}},
            "simulations": list(state.studio_simulations.get(org_id, {}).values()),
        }
    if path == "/v1/agents/studio/connectors" and method == "GET":
        return 200, list(state.studio_connectors.get(org_id, {}).values())
    if path.startswith("/v1/agents/studio/connectors/") and path.endswith(":connect") and method == "POST":
        provider_id = path[len("/v1/agents/studio/connectors/") : -len(":connect")]
        cid = f"conn_{uuid.uuid4().hex[:10]}"
        conn = {
            "connectionId": cid,
            "providerId": provider_id,
            "status": "pending",
            "state": f"st_{uuid.uuid4().hex[:8]}",
            "scopes": body.get("scopes") or [],
            "organizationId": org_id,
        }
        state.studio_connectors.setdefault(org_id, {})[cid] = conn
        return 200, conn
    if path.startswith("/v1/agents/studio/connectors/") and path.endswith(":complete") and method == "POST":
        cid = path[len("/v1/agents/studio/connectors/") : -len(":complete")]
        found_conn = state.studio_connectors.get(org_id, {}).get(cid)
        if found_conn is None:
            return 404, {"detail": "connector_not_found"}
        found_conn["status"] = "connected"
        found_conn["completedAt"] = _now_iso()
        return 200, found_conn
    if path.startswith("/v1/agents/studio/connectors/") and method == "DELETE":
        cid = path.rsplit("/", 1)[-1]
        if cid not in state.studio_connectors.get(org_id, {}):
            return 404, {"detail": "connector_not_found"}
        del state.studio_connectors[org_id][cid]
        return 200, {"connectionId": cid, "disconnected": True}
    if path == "/v1/agents/studio/flows:generate" and method == "POST":
        fid = str(body.get("flowId") or f"flow_{uuid.uuid4().hex[:8]}")
        flow = {
            "id": fid,
            "name": str(body.get("name") or body.get("prompt") or "Generated Flow")[:64],
            "nodes": [
                {"id": "n1", "type": "agent", "name": "planner"},
                {"id": "n2", "type": "tool", "name": "execute"},
            ],
            "edges": [{"source": "n1", "target": "n2"}],
            "origin": "studio_ai",
        }
        state.studio_flows.setdefault(org_id, {})[fid] = flow
        return 200, flow
    if path == "/v1/agents/studio/flows" and method == "POST":
        fid = str(body.get("id") or f"flow_{uuid.uuid4().hex[:8]}")
        flow = {
            "id": fid,
            "name": str(body.get("name") or fid),
            "nodes": list(body.get("nodes") or []),
            "edges": list(body.get("edges") or []),
            "origin": str(body.get("origin") or "studio"),
            "deploymentTopology": str(body.get("deploymentTopology") or "forward_cloud"),
        }
        state.studio_flows.setdefault(org_id, {})[fid] = flow
        return 200, {"flow": flow, "valid": True}
    if path == "/v1/agents/studio/flows:validate" and method == "POST":
        nodes = list(body.get("nodes") or [])
        return 200, {"valid": len(nodes) > 0, "nodeCount": len(nodes), "warnings": []}
    if path.startswith("/v1/agents/studio/flows/") and path.endswith(":publish") and method == "POST":
        fid = path[len("/v1/agents/studio/flows/") : -len(":publish")]
        found_flow = state.studio_flows.get(org_id, {}).get(fid)
        if found_flow is None:
            return 404, {"detail": f"flow not found: {fid}"}
        ver = "v1"
        published: dict[str, Any] = {
            "flowId": fid,
            "version": ver,
            "simulationRunId": body.get("simulationRunId"),
            "releaseNotes": body.get("releaseNotes"),
            "publishedAt": _now_iso(),
            "flow": found_flow,
        }
        state.studio_versions.setdefault(org_id, {})[f"{fid}:{ver}"] = published
        return 200, published
    if path.startswith("/v1/agents/studio/flows/") and "/versions/" in path and method == "GET":
        rest = path[len("/v1/agents/studio/flows/") :]
        fid, ver = rest.split("/versions/", 1)
        found_ver = state.studio_versions.get(org_id, {}).get(f"{fid}:{ver}")
        if found_ver is None:
            return 404, {"detail": "published_version_not_found"}
        return 200, found_ver
    if path == "/v1/agents/studio/guardrails/policy" and method == "PUT":
        pol: dict[str, Any] = {
            "name": str(body.get("name") or "enterprise_default_policy"),
            "applyOn": str(body.get("applyOn") or "input_and_output"),
            "enabledGuardrails": dict(body.get("enabledGuardrails") or {}),
            "updatedAt": _now_iso(),
        }
        state.studio_policies[org_id] = pol
        return 200, pol
    if path == "/v1/agents/studio/guardrails:test" and method == "POST":
        test_pol = body.get("policy") or state.studio_policies.get(org_id)
        return 200, evaluate_local_guardrails(
            str(body.get("sampleText") or ""),
            policy=test_pol if isinstance(test_pol, Mapping) else None,
            tool_action=body.get("toolAction") if isinstance(body.get("toolAction"), Mapping) else None,
        )
    if path == "/v1/agents/studio/simulations:run" and method == "POST":
        sim_id = f"sim_{uuid.uuid4().hex[:10]}"
        sim: dict[str, Any] = {
            "simulationRunId": sim_id,
            "targetId": body.get("targetId"),
            "targetName": body.get("targetName"),
            "scenarioCount": int(body.get("scenarioCount") or 18),
            "passRate": 1.0,
            "status": "passed",
            "createdAt": _now_iso(),
        }
        state.studio_simulations.setdefault(org_id, {})[sim_id] = sim
        return 200, sim
    if path.startswith("/v1/agents/studio/simulations/") and path.endswith(":harden") and method == "POST":
        sim_id = path[len("/v1/agents/studio/simulations/") : -len(":harden")]
        found_sim = state.studio_simulations.get(org_id, {}).get(sim_id)
        if found_sim is None:
            return 404, {"detail": "simulation_not_found"}
        found_sim["hardened"] = True
        found_sim["hardenedAt"] = _now_iso()
        return 200, found_sim

    # --- Reimaginer (/v1/agents/reimaginer/*) ---
    if path == "/v1/agents/reimaginer/workspace" and method == "GET":
        return 200, {
            "organizationId": org_id,
            "methodology": "RADAR",
            "stages": ["research", "architect", "demonstrate", "activate", "run"],
            "engagements": list(state.reimaginer_engagements.get(org_id, {}).values()),
        }
    if path == "/v1/agents/reimaginer/engagements" and method == "POST":
        eid = f"reim_{uuid.uuid4().hex[:10]}"
        eng: dict[str, Any] = {
            "engagementId": eid,
            "id": eid,
            "organizationId": org_id,
            "processName": str(body.get("processName") or ""),
            "department": str(body.get("department") or "Operations"),
            "businessOwner": str(body.get("businessOwner") or "Operations Owner"),
            "entryRamp": str(body.get("entryRamp") or "prototype_72h"),
            "activeStage": "research",
            "signOffs": [],
            "createdAt": _now_iso(),
        }
        state.reimaginer_engagements.setdefault(org_id, {})[eid] = eng
        return 201, eng
    if path.startswith("/v1/agents/reimaginer/engagements/") and path.endswith(":sign-off") and method == "POST":
        eid = path[len("/v1/agents/reimaginer/engagements/") : -len(":sign-off")]
        found_eng = state.reimaginer_engagements.get(org_id, {}).get(eid)
        if found_eng is None:
            return 404, {"detail": "reimaginer_engagement_not_found"}
        signoff = {
            "stageId": str(body.get("stageId") or "research"),
            "signerName": str(body.get("signerName") or user_id),
            "notes": str(body.get("notes") or ""),
            "signedAt": _now_iso(),
        }
        signoffs: list[dict[str, Any]] = list(found_eng.get("signOffs") or [])
        signoffs.append(signoff)
        found_eng["signOffs"] = signoffs
        return 200, found_eng

    fde_reim_res = _dispatch_fde_reimaginer(
        state, org_id=org_id, user_id=user_id, path=path, method=method, body=body, idem_key=idem_key
    )
    if fde_reim_res is not None:
        return fde_reim_res

    # --- Templates, Installations & RoE (/v1/templates/*) ---
    if path == "/v1/templates":
        tmap = state.templates.setdefault(org_id, {})
        if method == "GET":
            return 200, {"templates": list(tmap.values())}
        if method == "POST":
            spec = dict(body.get("spec") or {})
            tid = str(spec.get("id") or f"org/{org_id}/tpl-{uuid.uuid4().hex[:6]}")
            rec = {
                "id": tid,
                "version": str(spec.get("version") or "1.0.0"),
                "visibility": body.get("visibility") or "tenant_private",
                "spec": spec,
                "revoked": False,
            }
            tmap[tid] = rec
            return 201, rec
    if path == "/v1/templates/installations" and method == "GET":
        return 200, {"installations": list(state.template_installations.get(org_id, {}).values())}
    if path.startswith("/v1/templates/installations/"):
        rest = path[len("/v1/templates/installations/") :]
        if rest.endswith(":upgrade") and method == "POST":
            iid = rest[: -len(":upgrade")]
            inst = state.template_installations.get(org_id, {}).get(iid)
            if inst is None:
                return 404, {"detail": "Template installation not found"}
            inst["previousVersion"] = inst["version"]
            inst["version"] = str(body.get("targetVersion") or inst["version"])
            return 200, inst
        if rest.endswith(":rollback") and method == "POST":
            iid = rest[: -len(":rollback")]
            inst = state.template_installations.get(org_id, {}).get(iid)
            if inst is None:
                return 404, {"detail": "Template installation not found"}
            inst["version"] = inst.get("previousVersion") or inst["version"]
            inst["rolledBackReason"] = body.get("reason")
            return 200, inst
        if rest.endswith("/secops-shadow:feedback") and method == "POST":
            iid = rest[: -len("/secops-shadow:feedback")]
            inst = state.template_installations.get(org_id, {}).get(iid)
            if inst is None:
                return 404, {"detail": "Template installation not found"}
            return 201, {"installationId": iid, "recorded": True, "feedback": body}
        if rest.endswith("/roe") and method == "GET":
            iid = rest[: -len("/roe")]
            att = next(
                (a for a in state.roe_attestations.get(org_id, {}).values() if a.get("installationId") == iid), None
            )
            if att is None:
                return 404, {"detail": "roe_not_found"}
            return 200, att
        if rest.endswith("/roe:request") and method == "POST":
            iid = rest[: -len("/roe:request")]
            req_id = f"roereq_{uuid.uuid4().hex[:10]}"
            rec = {
                "requestId": req_id,
                "installationId": iid,
                "tenantId": org_id,
                "requestedBy": user_id,
                "status": "pending",
                **body,
            }
            state.roe_requests.setdefault(org_id, {})[req_id] = rec
            return 201, rec
        if rest.endswith("/roe:attest") and method == "POST":
            iid = rest[: -len("/roe:attest")]
            check = evaluate_local_roe(
                {
                    **body,
                    "requestedBy": body.get("requestedBy") or "requester@local",
                    "approvedBy": body.get("approvedBy") or user_id,
                }
            )
            if not check["allowed"]:
                return 422, {"detail": {"code": "ROE_VALIDATION_FAILED", "violations": check["violations"]}}
            aid = f"roeatt_{uuid.uuid4().hex[:10]}"
            att = {"attestationId": aid, "installationId": iid, "tenantId": org_id, "active": True, **body}
            state.roe_attestations.setdefault(org_id, {})[aid] = att
            return 201, att
        if rest.endswith("/roe:revoke") and method == "POST":
            iid = rest[: -len("/roe:revoke")]
            att = next(
                (a for a in state.roe_attestations.get(org_id, {}).values() if a.get("installationId") == iid), None
            )
            if att is None:
                return 404, {"detail": "roe_not_found"}
            att["active"] = False
            att["revocationReason"] = body.get("reason")
            return 200, att
        if method == "GET":
            inst = state.template_installations.get(org_id, {}).get(rest)
            if inst is None:
                return 404, {"detail": "Template installation not found"}
            return 200, inst
    if path.startswith("/v1/templates/roe/requests/") and method == "GET":
        rid = path.rsplit("/", 1)[-1]
        found_roe_req = state.roe_requests.get(org_id, {}).get(rid)
        if found_roe_req is None:
            return 404, {"detail": "roe_request_not_found"}
        return 200, found_roe_req
    if path.startswith("/v1/templates/roe/") and path.endswith("/audit-receipts") and method == "GET":
        aid = path[len("/v1/templates/roe/") : -len("/audit-receipts")]
        if aid not in state.roe_attestations.get(org_id, {}):
            return 404, {"detail": "roe_attestation_not_found"}
        return 200, {"attestationId": aid, "receipts": []}
    if path.startswith("/v1/templates/roe/") and path.endswith(":revoke") and method == "POST":
        aid = path[len("/v1/templates/roe/") : -len(":revoke")]
        att = state.roe_attestations.get(org_id, {}).get(aid)
        if att is None:
            return 404, {"detail": "roe_attestation_not_found"}
        att["active"] = False
        att["revocationReason"] = body.get("reason")
        return 200, att
    if path.startswith("/v1/templates/roe/") and method == "GET":
        aid = path.rsplit("/", 1)[-1]
        att = state.roe_attestations.get(org_id, {}).get(aid)
        if att is None:
            return 404, {"detail": "roe_attestation_not_found"}
        return 200, att
    if path.startswith("/v1/templates/"):
        rest = path[len("/v1/templates/") :]
        if rest.endswith(":dry-run") and method == "POST":
            tid = rest[: -len(":dry-run")]
            return 200, {"templateId": tid, "valid": True, "estimatedWorstCaseAcu": 1.25}
        if rest.endswith(":instantiate") and method == "POST":
            tid = rest[: -len(":instantiate")]
            iid = f"inst_{uuid.uuid4().hex[:10]}"
            inst = {
                "installationId": iid,
                "id": iid,
                "templateId": tid,
                "version": str(body.get("version") or "1.0.0"),
                "tenantId": org_id,
                "status": "active",
            }
            state.template_installations.setdefault(org_id, {})[iid] = inst
            return 201, inst
        if rest.endswith(":revoke") and method == "POST":
            tid = rest[: -len(":revoke")]
            return 200, {"templateId": tid, "revoked": True, "version": body.get("version")}
        if rest.endswith(":roe-request") and method == "POST":
            tid = rest[: -len(":roe-request")]
            rid = f"roereq_{uuid.uuid4().hex[:10]}"
            rec = {
                "requestId": rid,
                "templateId": tid,
                "tenantId": org_id,
                "requestedBy": user_id,
                "status": "pending",
                **body,
            }
            state.roe_requests.setdefault(org_id, {})[rid] = rec
            return 201, rec
        if rest.endswith(":roe-attest") and method == "POST":
            tid = rest[: -len(":roe-attest")]
            aid = f"roeatt_{uuid.uuid4().hex[:10]}"
            att = {"attestationId": aid, "templateId": tid, "tenantId": org_id, "active": True, **body}
            state.roe_attestations.setdefault(org_id, {})[aid] = att
            return 201, att
        if method == "GET":
            tpl = state.templates.get(org_id, {}).get(rest)
            if tpl is None:
                return 404, {"detail": "Template not found"}
            return 200, tpl

    # --- Hosted Apps, Channels, Traces, Rollback (/v1/agents/apps*, /v1/agents/traces*, /v1/agents/flows*) ---
    if path == "/v1/agents/apps":
        amap = state.hosted_apps.setdefault(org_id, {})
        if method == "GET":
            return 200, {"apps": list(amap.values())}
        if method == "POST":
            slug = str(body.get("slug") or "")
            if not slug:
                return 422, {"detail": "slug is required"}
            app = {
                "slug": slug,
                "name": str(body.get("name") or slug),
                "organizationId": org_id,
                "status": "active",
                "version": 1,
                **body,
            }
            amap[slug] = app
            return 201, app
    if path.startswith("/v1/agents/apps/guest-hitl/") and path.endswith("/decide") and method == "POST":
        token = path[len("/v1/agents/apps/guest-hitl/") : -len("/decide")]
        return 200, {"token": token, "decision": body.get("decision"), "status": "decided"}
    if path.startswith("/v1/agents/apps/"):
        parts = path[len("/v1/agents/apps/") :].split("/")
        slug = parts[0]
        found_app = state.hosted_apps.get(org_id, {}).get(slug)
        if found_app is None:
            return 404, {"detail": "hosted_app_not_found"}
        if len(parts) == 1 and method == "GET":
            return 200, found_app
        if len(parts) == 2 and parts[1] == "run" and method == "POST":
            tid = f"trc_{uuid.uuid4().hex[:10]}"
            trace = {
                "traceId": tid,
                "slug": slug,
                "organizationId": org_id,
                "prompt": body.get("prompt"),
                "status": "completed",
                "output": f"[local-app:{slug}] ok",
            }
            state.agent_traces.setdefault(org_id, {})[tid] = trace
            if body.get("requireApproval"):
                aid = f"apr_{uuid.uuid4().hex[:8]}"
                state.app_approvals.setdefault(org_id, {})[aid] = {
                    "approvalId": aid,
                    "slug": slug,
                    "status": "pending",
                    "traceId": tid,
                }
                trace["approvalId"] = aid
                trace["status"] = "awaiting_approval"
            return 200, trace
        if len(parts) == 2 and parts[1] == "approvals" and method == "GET":
            items = [a for a in state.app_approvals.get(org_id, {}).values() if a.get("slug") == slug]
            return 200, {"approvals": items}
        if len(parts) == 4 and parts[1] == "approvals" and parts[3] == "decide" and method == "POST":
            aid = parts[2]
            apr = state.app_approvals.get(org_id, {}).get(aid)
            if apr is None:
                return 404, {"detail": "approval_not_found"}
            apr["status"] = "approved" if body.get("decision") == "approve" else "rejected"
            return 200, apr
        if len(parts) == 2 and parts[1] == "guest-hitl-links" and method == "POST":
            return 201, {
                "token": f"ghitl_{uuid.uuid4().hex}",
                "approvalId": body.get("approvalId"),
                "ttlSeconds": body.get("ttlSeconds", 3600),
            }
        if len(parts) == 2 and parts[1] == "channels":
            cmap = state.app_channels.setdefault(org_id, {}).setdefault(slug, {})
            if method == "GET":
                return 200, {"channels": list(cmap.values())}
            if method == "POST":
                ctype = str(body.get("channelType") or "webhook")
                cmap[ctype] = {
                    "channelType": ctype,
                    "enabled": bool(body.get("enabled", True)),
                    "config": dict(body.get("config") or {}),
                }
                return 201, cmap[ctype]
        if (
            len(parts) == 4
            and parts[1] == "channels"
            and parts[2] == "cron"
            and parts[3] == "toggle"
            and method == "POST"
        ):
            return 200, {"slug": slug, "channelType": "cron", "paused": bool(body.get("paused"))}
        if len(parts) == 3 and parts[1] == "channels" and method == "DELETE":
            ctype = parts[2]
            cmap = state.app_channels.get(org_id, {}).get(slug, {})
            cmap.pop(ctype, None)
            return 200, {"slug": slug, "channelType": ctype, "deleted": True}
        if len(parts) == 2 and parts[1] == "embed" and method == "GET":
            return 200, {"slug": slug, "embedEnabled": True}
        if len(parts) == 3 and parts[1] == "embed" and parts[2] == "run" and method == "POST":
            return 200, {
                "runId": f"erun_{uuid.uuid4().hex[:10]}",
                "slug": slug,
                "status": "completed",
                "output": f"[embed:{slug}] ok",
            }
        if len(parts) == 4 and parts[1] == "embed" and parts[2] == "runs" and method == "GET":
            return 200, {"runId": parts[3], "slug": slug, "status": "completed"}
        if len(parts) == 2 and parts[1] == "mcp" and method == "POST":
            return 200, {"jsonrpc": "2.0", "id": body.get("id", 1), "result": {"tools": []}}

    if path == "/v1/agents/traces" and method == "GET":
        return 200, {"traces": list(state.agent_traces.get(org_id, {}).values())}
    if path.startswith("/v1/agents/traces/") and path.endswith("/correct") and method == "POST":
        tid = path[len("/v1/agents/traces/") : -len("/correct")]
        if tid not in state.agent_traces.get(org_id, {}):
            return 404, {"detail": "trace_not_found"}
        cid = f"corr_{uuid.uuid4().hex[:10]}"
        corr = {"correctionId": cid, "traceId": tid, "status": "proposed", **body}
        state.trace_corrections.setdefault(org_id, {})[cid] = corr
        return 201, corr
    if path.startswith("/v1/agents/corrections/") and path.endswith("/promote") and method == "POST":
        cid = path[len("/v1/agents/corrections/") : -len("/promote")]
        found_corr = state.trace_corrections.get(org_id, {}).get(cid)
        if found_corr is None:
            return 404, {"detail": "correction_not_found"}
        found_corr["status"] = "promoted"
        return 200, found_corr
    if path.startswith("/v1/agents/flows/") and path.endswith("/versions") and method == "GET":
        fid = path[len("/v1/agents/flows/") : -len("/versions")]
        return 200, {"flowId": fid, "versions": [{"version": 1, "active": True}]}
    if path.startswith("/v1/agents/flows/") and "/rollback/" in path and method == "POST":
        rest = path[len("/v1/agents/flows/") :]
        fid, tver = rest.split("/rollback/", 1)
        return 200, {"flowId": fid, "rolledBackToVersion": int(tver), "newVersion": int(tver) + 1}

    # --- Vector Maps (/v1/agents/vector-maps/*) ---
    if path == "/v1/agents/vector-maps/jobs" and method == "POST":
        jid = f"vmap_{uuid.uuid4().hex[:10]}"
        job = {
            "jobId": jid,
            "mapId": jid,
            "status": "completed",
            "organizationId": org_id,
            "method": body.get("method", "pca"),
            "pointCount": 2,
        }
        state.vector_map_jobs.setdefault(org_id, {})[jid] = job
        return 202, job
    if path.startswith("/v1/agents/vector-maps/jobs/") and method == "GET":
        jid = path.rsplit("/", 1)[-1]
        found_vm_job = state.vector_map_jobs.get(org_id, {}).get(jid)
        if found_vm_job is None:
            return 404, {"detail": "vector_map_job_not_found"}
        return 200, found_vm_job
    if path.startswith("/v1/agents/vector-maps/") and path.endswith("/points") and method == "GET":
        mid = path[len("/v1/agents/vector-maps/") : -len("/points")]
        if mid not in state.vector_map_jobs.get(org_id, {}):
            return 404, {"detail": "vector_map_not_found"}
        return 200, {
            "mapId": mid,
            "points": [{"id": "p1", "x": 0.1, "y": 0.2, "z": 0.3}, {"id": "p2", "x": -0.1, "y": 0.4, "z": -0.2}],
        }
    if path.startswith("/v1/agents/vector-maps/") and path.endswith("/query-point") and method == "POST":
        mid = path[len("/v1/agents/vector-maps/") : -len("/query-point")]
        if mid not in state.vector_map_jobs.get(org_id, {}):
            return 404, {"detail": "vector_map_not_found"}
        return 200, {
            "mapId": mid,
            "query": body.get("query"),
            "x": 0.05,
            "y": 0.15,
            "z": 0.1,
            "neighbors": [{"id": "p1", "score": 0.94}],
        }

    # --- Clusters, Managed Add-Ons, Validation Runs, Upgrades & Delegations ---
    if path == "/v1/clusters/storage-availability" and method == "GET":
        reg = (query.get("region") or ["us-central1"])[0]
        acc = (query.get("acceleratorType") or ["b200"])[0]
        t1 = ((query.get("tier1NetworkingEnabled") or ["false"])[0]).lower() == "true"
        return 200, {
            "region": reg,
            "acceleratorType": acc,
            "tier1NetworkingEnabled": t1,
            "lustreEnabled": True,
            "regionalCells": [{"cellId": "c01", "env": "test", "region": reg, "providerKind": "gcp_gke"}],
            "tiers": ["rapid_zonal_elastic", "s3_posix_low_cost", "shared_zonal_lustre", "dedicated_spine_lustre"],
        }
    if path == "/v1/clusters":
        cmap = state.clusters.setdefault(org_id, {})
        if method == "GET":
            return 200, {"clusters": list(cmap.values())}
        if method == "POST":
            if not is_admin:
                return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
            cid = f"clu_local_{uuid.uuid4().hex[:8]}"
            term = int(body.get("termMonths", 12))
            sto_tier = str(body.get("storageTier") or "rapid_zonal_elastic")
            lustre_on = bool(body.get("lustreEnabled", False))
            clu_new: dict[str, Any] = {
                "id": cid,
                "name": str(body.get("name") or cid),
                "acceleratorType": str(body.get("acceleratorType") or "b200"),
                "requestedXpus": int(body.get("xpuCount") or 8),
                "termMonths": term,
                "region": str(body.get("region") or "us-central1"),
                "isolationTier": str(body.get("isolationTier") or "dedicated_cluster"),
                "storageTier": sto_tier,
                "lustreEnabled": lustre_on,
                "lustre": {"capacityGib": int(body.get("lustreCapacityGib") or 0) if lustre_on else 0},
                "firewall": {"authorizedCidrs": [], "publicAccessEnabled": False},
                "oikosContractId": f"gclu_contract_{cid}",
                "status": "AWAITING_PREPAYMENT" if term > 0 else "ACTIVE",
                "environment": "test",
                "organizationId": org_id,
            }
            cmap[cid] = clu_new
            return 200, clu_new
    if path.startswith("/v1/clusters/"):
        parts = path[len("/v1/clusters/") :].split("/")
        clu_id = parts[0]
        clu = state.clusters.get(org_id, {}).get(clu_id)
        if clu is None:
            return 404, {"detail": {"code": "CLUSTER_NOT_FOUND", "message": f"Cluster '{clu_id}' not found."}}
        if len(parts) == 1 and method == "GET":
            return 200, clu
        day2_res = _dispatch_cluster_day2(
            state,
            org_id=org_id,
            is_admin=is_admin,
            clu_id=clu_id,
            clu=clu,
            parts=parts,
            method=method,
            query=query,
            body=body,
            idem_key=idem_key,
            path=path,
        )
        if day2_res is not None:
            return day2_res
        if len(parts) == 2 and parts[1] == "storage" and method in {"PATCH", "POST"}:
            if not is_admin:
                return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
            if "storageTier" in body:
                clu["storageTier"] = body["storageTier"]
            if "lustreEnabled" in body:
                clu["lustreEnabled"] = bool(body["lustreEnabled"])
            if "rapidCacheEnabled" in body:
                clu["rapidCacheEnabled"] = bool(body["rapidCacheEnabled"])
            if "lustreCapacityGib" in body:
                clu.setdefault("lustre", {})["capacityGib"] = int(body["lustreCapacityGib"])
            return 200, clu
        if len(parts) == 2 and parts[1] == "firewall" and method in {"PUT", "POST"}:
            if not is_admin:
                return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
            clu["firewall"] = {
                "authorizedCidrs": list(body.get("authorizedCidrs") or []),
                "publicAccessEnabled": bool(body.get("publicAccessEnabled", False)),
                "securityRiskAcknowledged": bool(body.get("securityRiskAcknowledged", False)),
            }
            return 200, {"clusterId": clu_id, "firewall": clu["firewall"], "status": "updated"}
        if len(parts) == 2 and parts[1] == "upgrade-paths" and method == "GET":
            return 200, {
                "clusterId": clu_id,
                "currentKubernetesVersion": "1.32.4",
                "currentVClusterVersion": "0.37.9",
                "paths": [{"track": "lts", "targetKubernetesVersion": "1.33.1", "targetVClusterVersion": "0.37.9"}],
            }
        if len(parts) == 2 and parts[1] == "upgrade" and method == "POST":
            if not is_admin:
                return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
            op_id = f"upg_op_{uuid.uuid4().hex[:8]}"
            upg_id = f"upg_{uuid.uuid4().hex[:8]}"
            upg_rec: dict[str, Any] = {
                "operationId": op_id,
                "upgradeId": upg_id,
                "clusterId": clu_id,
                "status": "SUCCEEDED",
                "targetKubernetesTrack": body.get("targetKubernetesTrack") or "lts",
                "upgradeReceipt": {"upgradeId": upg_id, "snapshotCreated": True},
            }
            state.cluster_upgrades.setdefault(org_id, {})[op_id] = upg_rec
            state.cluster_upgrades.setdefault(org_id, {})[upg_id] = upg_rec
            return 200, upg_rec
        if len(parts) == 4 and parts[1] == "upgrade" and parts[2] == "operations" and method == "GET":
            op = state.cluster_upgrades.get(org_id, {}).get(parts[3])
            if op is None or op["clusterId"] != clu_id:
                return 404, {"detail": "upgrade_operation_not_found"}
            return 200, op
        if len(parts) == 4 and parts[1] == "upgrade" and parts[3] == "rollback" and method == "POST":
            if not is_admin:
                return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
            upg = state.cluster_upgrades.get(org_id, {}).get(parts[2])
            if upg is None or upg["clusterId"] != clu_id:
                return 404, {"detail": "upgrade_not_found"}
            upg["status"] = "ROLLED_BACK"
            return 200, upg
        if len(parts) >= 2 and parts[1] == "validation-runs":
            vmap = state.cluster_validation_runs.setdefault(org_id, {})
            if len(parts) == 2 and method == "GET":
                runs = [r for r in vmap.values() if r["cluster_id"] == clu_id]
                return 200, {"runs": runs, "allowed_actions": ["export", "create", "release", "deliver", "acknowledge"]}
            if len(parts) == 2 and method == "POST":
                if not is_admin:
                    return 403, {"detail": "Validation reviewer authorization required"}
                rid = f"val_{uuid.uuid4().hex[:10]}"
                pkg_sha = hashlib.sha256(rid.encode("utf-8")).hexdigest()
                run_rec: dict[str, Any] = {
                    "run_id": rid,
                    "cluster_id": clu_id,
                    "organization_id": org_id,
                    "customer_reference": body.get("customer_reference"),
                    "contract_reference": body.get("contract_reference"),
                    "status": "completed",
                    "package_sha256": pkg_sha,
                    "artifacts": [
                        {
                            "artifact_id": "art_summary",
                            "name": "summary.json",
                            "sha256": pkg_sha,
                            "size_bytes": 64,
                            "media_type": "application/json",
                            "customer_visible": True,
                        }
                    ],
                    "allowed_actions": ["export", "create", "release", "deliver", "acknowledge"],
                }
                vmap[rid] = run_rec
                return 202, run_rec
            rid = parts[2]
            vrun = vmap.get(rid)
            if vrun is None or vrun["cluster_id"] != clu_id:
                return 404, {"detail": "Validation record not found"}
            if len(parts) == 3 and method == "GET":
                return 200, vrun
            if len(parts) == 4 and parts[3] == "export" and method == "GET":
                fmt = (query.get("format") or ["json"])[0]
                return 200, {
                    "run_id": rid,
                    "cluster_id": clu_id,
                    "format": fmt,
                    "package_sha256": vrun["package_sha256"],
                }
            if len(parts) == 5 and parts[3] == "artifacts" and method == "GET":
                return 200, {"artifact_id": parts[4], "run_id": rid, "verified": True}
            if len(parts) == 4 and parts[3] == "handoff" and method == "POST":
                vrun["handoff_state"] = body.get("action")
                return 200, vrun
            if len(parts) == 4 and parts[3] == "customer-acceptance" and method == "POST":
                vrun["customer_acceptance_imported"] = True
                vrun["imported_artifacts"] = sorted((body.get("artifacts") or {}).keys())
                return 200, vrun
            if len(parts) == 4 and parts[3] == "cancel" and method == "POST":
                vrun["status"] = "cancelled"
                return 200, vrun
        if len(parts) == 2 and parts[1] == "addons" and method == "GET":
            items = []
            for aid, meta in sorted(_MANAGED_ADDONS_BY_ID.items()):
                installed_row = state.cluster_addons.get(org_id, {}).get((clu_id, aid))
                items.append(
                    {
                        "addonId": aid,
                        "displayName": meta.get("displayName", aid),
                        "version": meta["version"],
                        "chartSha256": meta["chartSha256"],
                        "imageDigest": meta["imageDigest"],
                        "verifiedEnvironments": list(meta["verifiedEnvironments"]),
                        "artifactVerified": True,
                        "installed": bool(installed_row and installed_row.get("installed")),
                        "installedVersion": installed_row.get("version") if installed_row else None,
                    }
                )
            return 200, {
                "clusterId": clu_id,
                "organizationId": org_id,
                "targetEnvironment": "test",
                "addons": items,
                "count": len(items),
            }
        if len(parts) == 3 and parts[1] == "addons" and ":" in parts[2] and method == "POST":
            aid, act = parts[2].split(":", 1)
            if act != "preview" and not is_admin:
                return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
            if aid not in _MANAGED_ADDONS_BY_ID:
                return 422, {"detail": {"code": "ADDON_NOT_PREAPPROVED", "addonId": aid}}
            meta = _MANAGED_ADDONS_BY_ID[aid]
            if act in {"enable", "upgrade", "rollback"}:
                state.cluster_addons.setdefault(org_id, {})[(clu_id, aid)] = {
                    "installed": True,
                    "version": str(body.get("targetVersion") or meta["version"]),
                }
            elif act == "disable":
                state.cluster_addons.setdefault(org_id, {})[(clu_id, aid)] = {"installed": False, "version": None}
            return 200, {
                "operationId": f"addonop_{aid}_{uuid.uuid4().hex[:8]}",
                "clusterId": clu_id,
                "addonId": aid,
                "action": act,
                "status": "preview_ready" if act == "preview" else "succeeded",
                "targetVersion": str(body.get("targetVersion") or meta["version"]),
                "artifactVerified": True,
            }
        if len(parts) >= 3 and parts[1] == "access" and parts[2] == "delegations":
            dmap = state.cluster_delegations.setdefault(org_id, {})
            if len(parts) == 3 and method == "GET":
                ns_vals = query.get("namespace")
                ns_filter = ns_vals[0] if ns_vals else None
                delegs = [
                    d
                    for d in dmap.values()
                    if d["clusterId"] == clu_id and (not ns_filter or d["namespace"] == ns_filter)
                ]
                return 200, {
                    "clusterId": clu_id,
                    "organizationId": org_id,
                    "delegations": delegs,
                    "count": len(delegs),
                    "staticKubeconfigExportAllowed": False,
                }
            if len(parts) == 3 and method == "POST":
                if not is_admin:
                    return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
                did = f"del_{uuid.uuid4().hex[:10]}"
                del_rec: dict[str, Any] = {
                    "delegationId": did,
                    "clusterId": clu_id,
                    "subject": body.get("subject"),
                    "namespace": body.get("namespace"),
                    "role": body.get("role", "developer"),
                    "status": "active",
                }
                dmap[did] = del_rec
                return 201, {"delegation": del_rec}
            if len(parts) == 4 and method == "DELETE":
                if not is_admin:
                    return 403, {"detail": "Organization owner or admin role is required for cluster administration."}
                did = parts[3]
                found_del = dmap.get(did)
                if found_del is None:
                    return 404, {"detail": "delegation_not_found"}
                found_del["status"] = "revoked"
                return 200, {"delegation": found_del}

    # --- Own-Trainer RL Rollouts-as-a-Service (`ENG-10787`) ---
    if path == "/v1/rl/rollouts/pool" and method == "GET":
        model_q = (query.get("model", [""])[0] or "").strip() or "nemotron-3.5-bolt-e4b"
        pool_q = (query.get("poolId", [""])[0] or query.get("pool_id", [""])[0] or "").strip() or "local-emulator-pool"
        rl_pool_entry = state.rl_policy_state.get((org_id, pool_q, model_q))
        active_pv = int(rl_pool_entry["policyVersion"]) if rl_pool_entry else 0
        rev_id = str(rl_pool_entry["revisionId"]) if rl_pool_entry else f"rev_v{active_pv}"
        rl_pool_engine = str(rl_pool_entry["engine"]) if rl_pool_entry else "vllm"
        return 200, {
            "configured": True,
            "poolId": pool_q,
            "model": model_q,
            "activePolicyVersion": active_pv,
            "revisionId": rev_id,
            "engine": rl_pool_engine,
        }
    if path == "/v1/rl/rollouts" and method == "POST":
        body_tenant = str(body.get("tenantId") or body.get("tenant_id") or "").strip()
        if body_tenant and body_tenant != org_id:
            return 403, {"detail": "tenant_id in request body does not match authenticated tenant"}
        tasks_in = body.get("tasks")
        if not isinstance(tasks_in, list) or not tasks_in:
            return 422, {"detail": "tasks must be a non-empty list"}
        raw_pv = body.get("policyVersion", body.get("policy_version", 0))
        if isinstance(raw_pv, bool) or not isinstance(raw_pv, int) or raw_pv < 0:
            return 422, {"detail": "policyVersion must be a non-negative integer"}
        pv = int(raw_pv)
        raw_lag = body.get("maxStalenessLag", body.get("max_staleness_lag", 1))
        if isinstance(raw_lag, bool) or not isinstance(raw_lag, int) or raw_lag < 0:
            return 422, {"detail": "maxStalenessLag must be a non-negative integer"}
        max_lag = int(raw_lag)
        block_net = body.get("blockNetwork", body.get("block_network", True))
        if block_net is False:
            return 422, {"detail": "blockNetwork=True is required for RL tool sandboxes"}
        for idx_chk, item in enumerate(tasks_in):
            if not isinstance(item, dict):
                return 422, {"detail": f"tasks[{idx_chk}] must be a JSON object"}
            raw_meta = item.get("metadata")
            task_meta: dict[str, Any] = raw_meta if isinstance(raw_meta, dict) else {}
            vref = str(task_meta.get("verifier_env_ref") or "").strip()
            if not vref:
                return 422, {
                    "detail": (
                        f"missing_real_verifier: task {item.get('taskId') or item.get('task_id')!r} "
                        "requires a registered metadata.verifier_env_ref"
                    )
                }
            raw_sib = item.get("siblingIndex", item.get("sibling_index", idx_chk))
            if isinstance(raw_sib, bool) or not isinstance(raw_sib, int) or raw_sib < 0:
                return 422, {"detail": f"tasks[{idx_chk}].siblingIndex must be a non-negative integer"}
        model_id = str(body.get("model") or "nemotron-3.5-bolt-e4b")
        pool_key = (
            str(body.get("poolId") or body.get("pool_id") or "local-emulator-pool").strip() or "local-emulator-pool"
        )
        active_entry = state.rl_policy_state.get((org_id, pool_key, model_id))
        active_pool_pv = int(active_entry["policyVersion"]) if active_entry else pv
        if pv > active_pool_pv or (active_pool_pv - pv) > max_lag:
            return 409, {"detail": f"Pinned policy_version={pv} violates bounded staleness (active={active_pool_pv})"}
        rev_id = str(body.get("policyRevisionId") or body.get("policy_revision_id") or f"rev_v{pv}")
        run_id = str(body.get("runId") or body.get("run_id") or "run_local")
        sbx_rt = str(body.get("sandboxRuntime") or body.get("sandbox_runtime") or "gke_gvisor")
        batch_id = f"rlb_{uuid.uuid4().hex[:12]}"
        episodes: list[dict[str, Any]] = []
        for idx, item in enumerate(tasks_in):
            tid = str(item.get("taskId") or item.get("task_id") or f"task_{idx}")
            gid = str(item.get("groupId") or item.get("group_id") or "g0")
            sib = int(item.get("siblingIndex", item.get("sibling_index", idx)))
            reward_val = 1.0 if (sib % 2 == 0) else 0.0
            episodes.append(
                {
                    "episodeId": f"ep_{batch_id}_{idx}",
                    "taskId": tid,
                    "groupId": gid,
                    "siblingIndex": sib,
                    "policyRevisionId": rev_id,
                    "policyVersion": pv,
                    "stalenessLag": max(0, active_pool_pv - pv),
                    "status": "completed",
                    "reward": reward_val,
                    "outputText": f"Simulated verified rollout output for {tid} (sibling={sib}).",
                    "promptTokens": 32,
                    "completionTokens": 16,
                    "sandboxRuntime": sbx_rt,
                    "sandboxReceipts": [
                        {
                            "sandboxId": f"sbx_{uuid.uuid4().hex[:8]}",
                            "runtimeClass": sbx_rt,
                            "networkBlocked": True,
                            "exitCode": 0,
                        }
                    ],
                }
            )
        receipt: dict[str, Any] = {
            "batchId": batch_id,
            "runId": run_id,
            "tenantId": org_id,
            "model": model_id,
            "policyRevisionId": rev_id,
            "policyVersion": pv,
            "maxStalenessLag": max_lag,
            "status": "completed",
            "parquetPartitionUris": [f"file:///tmp/fwdi-local-rl/{org_id}/{batch_id}/part-000.parquet"],
            "accounting": {
                "requested": len(tasks_in),
                "completed": len(episodes),
                "failed": 0,
                "droppedStale": 0,
                "stalenessViolations": 0,
                "billablePromptTokens": 32 * len(episodes),
                "billableCompletionTokens": 16 * len(episodes),
            },
            "episodes": episodes,
            "createdAt": _now_iso(),
        }
        receipt["receiptSha256"] = hashlib.sha256(
            json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        state.rl_rollout_receipts.setdefault(org_id, {})[batch_id] = receipt
        return 200, copy.deepcopy(receipt)
    if path.startswith("/v1/rl/rollouts/") and path.endswith("/receipt") and method == "GET":
        parts = path.strip("/").split("/")
        if len(parts) == 5 and parts[3]:
            bid = parts[3]
            found_rcpt = state.rl_rollout_receipts.get(org_id, {}).get(bid)
            if found_rcpt is None:
                return 404, {"detail": "Rollout batch receipt not found"}
            return 200, copy.deepcopy(found_rcpt)
        return 422, {"detail": "Valid batch_id path parameter is required"}
    if path.startswith("/v1/rl/policy-revisions/") and path.endswith("/sync") and method == "POST":
        parts = path.strip("/").split("/")
        if len(parts) != 5 or not parts[3]:
            return 422, {"detail": "Valid revision_id path parameter is required"}
        body_tenant = str(body.get("tenantId") or body.get("tenant_id") or "").strip()
        if body_tenant and body_tenant != org_id:
            return 403, {"detail": "tenant_id in request body does not match authenticated tenant"}
        rid = parts[3]
        weights_uri = str(body.get("weightsUri") or body.get("weights_uri") or "").strip()
        if not weights_uri:
            return 422, {"detail": "weightsUri is required for policy revision sync"}
        raw_pv = body.get("policyVersion", body.get("policy_version"))
        if isinstance(raw_pv, bool) or not isinstance(raw_pv, int) or raw_pv < 0:
            return 422, {"detail": "policyVersion must be a non-negative integer"}
        pv = int(raw_pv)
        model_id = str(body.get("model") or "nemotron-3.5-bolt-e4b")
        pool_key = (
            str(body.get("poolId") or body.get("pool_id") or "local-emulator-pool").strip() or "local-emulator-pool"
        )
        engine = str(body.get("rolloutEngine") or body.get("rollout_engine") or "vllm").strip().lower()
        if engine not in {"vllm", "sglang"}:
            return 422, {"detail": "rolloutEngine must be 'vllm' or 'sglang'"}
        transport = str(body.get("transport") or "object_store").strip() or "object_store"
        state.rl_policy_state[(org_id, pool_key, model_id)] = {
            "revisionId": rid,
            "policyVersion": pv,
            "engine": engine,
        }
        rev_sha = hashlib.sha256(f"{org_id}:{rid}:{weights_uri}:{pv}".encode()).hexdigest()
        sync_resp: dict[str, Any] = {
            "revisionId": rid,
            "tenantId": org_id,
            "runId": str(body.get("runId") or body.get("run_id") or "run_local"),
            "model": model_id,
            "policyVersion": pv,
            "revisionSha256": rev_sha,
            "transport": transport,
            "status": "active",
            "rolledBack": False,
            "replicaAcks": [{"replica": pool_key, "status": "ok"}],
            "syncedAt": _now_iso(),
        }
        sync_resp["receiptSha256"] = hashlib.sha256(
            json.dumps(sync_resp, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        return 200, sync_resp

    # --- Phase 2: Model Factory Auto-Training, Artifacts & Traces Export ---
    if path == "/v1/traces:export-rollouts" and method == "POST":
        return 200, {
            "status": "exported",
            "organizationId": org_id,
            "source": body.get("source") or "inference",
            "rolloutCount": 12,
            "datasetId": f"ds_rollout_{uuid.uuid4().hex[:8]}",
        }
    if path == "/v1/training/dataset-imports/upload-endpoint" and method == "POST":
        did = f"imp_{uuid.uuid4().hex[:8]}"
        return 200, {
            "datasetId": did,
            "uploadUrl": f"https://upload.example.test/{did}",
            "filename": body.get("filename"),
        }
    if path == "/v1/training/dataset-imports/preview" and method == "POST":
        iid = f"imp_{uuid.uuid4().hex[:8]}"
        rec_imp: dict[str, Any] = {
            "importId": iid,
            "organizationId": org_id,
            "sourceUri": body.get("source_uri") or body.get("sourceUri"),
            "status": "preview_ready",
            "acceptedRows": 100,
            "rejectedRows": 0,
        }
        state.dataset_imports.setdefault(org_id, {})[iid] = rec_imp
        return 200, rec_imp
    if path == "/v1/training/dataset-imports" and method == "POST":
        iid = f"imp_{uuid.uuid4().hex[:8]}"
        rec_imp = {
            "importId": iid,
            "datasetId": f"ds_{iid}",
            "organizationId": org_id,
            "sourceUri": body.get("source_uri") or body.get("sourceUri"),
            "status": "registered",
        }
        state.dataset_imports.setdefault(org_id, {})[iid] = rec_imp
        return 200, rec_imp
    if path.startswith("/v1/training/dataset-imports/previews/"):
        parts = path[len("/v1/training/dataset-imports/previews/") :].split("/")
        iid = parts[0]
        imp = state.dataset_imports.get(org_id, {}).get(iid)
        if imp is None:
            return 404, {"detail": "dataset_import_preview_not_found"}
        if len(parts) == 1 and method == "GET":
            return 200, imp
        if len(parts) == 3 and parts[1] == "evidence" and method == "GET":
            return 200, {"importId": iid, "name": parts[2], "rows": [{"rowId": "r1", "accepted": True}], "total": 1}
        if len(parts) == 2 and parts[1] == "extraction-review" and method == "POST":
            imp["extractionReviewed"] = True
            imp["acceptedRowIds"] = list(body.get("accepted_row_ids") or [])
            return 200, imp
    if path.startswith("/v1/training/dataset-imports/") and method == "GET":
        iid = path[len("/v1/training/dataset-imports/") :]
        imp = state.dataset_imports.get(org_id, {}).get(iid)
        if imp is None:
            return 404, {"detail": "dataset_import_not_found"}
        return 200, imp
    if path == "/v1/training/dataset-generations" and method == "POST":
        gid = f"dgen_{uuid.uuid4().hex[:8]}"
        draft: dict[str, Any] = {"generationId": gid, "organizationId": org_id, "status": "draft_ready", "rows": 50}
        draft["draftSha256"] = _canonical_hash(draft)
        state.dataset_generations.setdefault(org_id, {})[gid] = draft
        return 200, draft
    if path.startswith("/v1/training/dataset-generations/"):
        parts = path[len("/v1/training/dataset-generations/") :].split("/")
        gid = parts[0]
        dgen = state.dataset_generations.get(org_id, {}).get(gid)
        if dgen is None:
            return 404, {"detail": "dataset_generation_not_found"}
        if len(parts) == 1 and method == "GET":
            return 200, dgen
        if len(parts) == 2 and parts[1] == "decisions" and method == "POST":
            dgen["status"] = "decided"
            dgen["decisionCount"] = len(body.get("decisions") or [])
            return 200, dgen
    if path == "/v1/training/datasets:upload-endpoint" and method == "POST":
        did = f"ds_{uuid.uuid4().hex[:8]}"
        return 200, {"datasetId": did, "uploadUrl": f"https://upload.example.test/{did}"}
    if path.startswith("/v1/training/datasets/"):
        rest = path[len("/v1/training/datasets/") :]
        if rest.endswith(":complete-upload") and method == "POST":
            did = rest[: -len(":complete-upload")]
            return 200, {"id": did, "organizationId": org_id, "status": "ready"}
        parts = rest.split("/")
        did = parts[0]
        if len(parts) == 2 and parts[1] == "policy":
            pmap = state.dataset_policies.setdefault(org_id, {})
            if method == "POST":
                pol = {"datasetId": did, "organizationId": org_id, **body}
                pmap[did] = pol
                return 200, pol
            if method == "GET":
                return 200, pmap.get(did, {"datasetId": did, "organizationId": org_id, "grants": []})
        if len(parts) == 2 and parts[1] == "card" and method == "GET":
            return 200, {
                "datasetId": did,
                "organizationId": org_id,
                "rowCount": 120,
                "policyHash": _canonical_hash(did),
            }
        if len(parts) == 2 and parts[1] == "render-samples" and method == "GET":
            return 200, {"datasetId": did, "samples": [{"index": 0, "rendered": "User: hi\nAssistant: ok"}]}
    if path == "/v1/training/generation-runs" and method == "POST":
        rid = f"grun_{uuid.uuid4().hex[:8]}"
        run_obj: dict[str, Any] = {
            "runId": rid,
            "organizationId": org_id,
            "status": "awaiting_approval",
            "revision": 1,
            "draft": {"rows": 10},
        }
        run_obj["previewSha256"] = _canonical_hash(run_obj["draft"])
        state.generation_runs.setdefault(org_id, {})[rid] = run_obj
        return 202, run_obj
    if path.startswith("/v1/training/generation-runs/"):
        parts = path[len("/v1/training/generation-runs/") :].split("/")
        rid = parts[0]
        grun = state.generation_runs.get(org_id, {}).get(rid)
        if grun is None:
            return 404, {"detail": "generation_run_not_found"}
        if len(parts) == 1 and method == "GET":
            return 200, grun
        if len(parts) == 2 and parts[1] == "control" and method == "POST":
            grun["revision"] = int(grun.get("revision", 1)) + 1
            grun["status"] = f"action_{body.get('action')}"
            return 200, grun
        if len(parts) == 2 and parts[1] == "publish" and method == "POST":
            grun["status"] = "published"
            grun["datasetId"] = f"ds_pub_{rid}"
            return 200, grun
    if path == "/v1/training/auto/preview" and method == "POST":
        return 200, {
            "organizationId": org_id,
            "datasetId": body.get("dataset_id") or body.get("datasetId"),
            "recommendedRecipeId": "recipe_sft_lora_v1",
            "admitted": True,
        }
    if path == "/v1/training/auto/plans" and method == "POST":
        pid = f"aplan_{uuid.uuid4().hex[:8]}"
        plan_rec: dict[str, Any] = {
            "id": pid,
            "planId": pid,
            "organizationId": org_id,
            "datasetId": body.get("dataset_id") or body.get("datasetId"),
            "status": "pending_approval",
            "trials": [{"jobId": f"job_{pid}", "status": "queued", "version": _canonical_hash(pid)}],
        }
        state.auto_plans.setdefault(org_id, {})[pid] = plan_rec
        return 200, plan_rec
    if path.startswith("/v1/training/auto/plans/"):
        parts = path[len("/v1/training/auto/plans/") :].split("/")
        pid = parts[0]
        auto_plan = state.auto_plans.get(org_id, {}).get(pid)
        if auto_plan is None:
            return 404, {"detail": "auto_plan_not_found"}
        if len(parts) == 1 and method == "GET":
            return 200, auto_plan
        if len(parts) == 2 and parts[1] == "approve" and method == "POST":
            auto_plan["status"] = "approved"
            return 200, auto_plan
        if len(parts) == 2 and parts[1] == "submit" and method == "POST":
            auto_plan["status"] = "submitted"
            return 200, auto_plan
        if len(parts) == 2 and parts[1] == "trials" and method == "GET":
            return 200, {"planId": pid, "trials": auto_plan.get("trials", [])}
        if len(parts) == 4 and parts[1] == "trials" and parts[3] == "control" and method == "POST":
            return 200, {"planId": pid, "jobId": parts[2], "action": body.get("action"), "status": "updated"}
    if path == "/v1/training/artifacts" and method == "GET":
        amap = state.training_artifacts.setdefault(
            org_id,
            {
                "art_local_01": {
                    "id": "art_local_01",
                    "organizationId": org_id,
                    "kind": "lora_adapter",
                    "status": "ready",
                }
            },
        )
        return 200, {"artifacts": list(amap.values())}
    if path.startswith("/v1/training/artifacts/"):
        rest = path[len("/v1/training/artifacts/") :]
        amap = state.training_artifacts.setdefault(
            org_id,
            {
                "art_local_01": {
                    "id": "art_local_01",
                    "organizationId": org_id,
                    "kind": "lora_adapter",
                    "status": "ready",
                }
            },
        )
        if rest.endswith(":promote") and method == "POST":
            aid = rest[: -len(":promote")]
            if aid not in amap:
                return 404, {"detail": "artifact_not_found"}
            req_id = f"act_{uuid.uuid4().hex[:8]}"
            receipt = {
                "requestId": req_id,
                "artifactId": aid,
                "targetProfile": body.get("targetProfile"),
                "status": "activated",
            }
            state.activation_requests.setdefault(org_id, {})[req_id] = receipt
            return 200, receipt
        if method == "GET":
            found_art = amap.get(rest)
            if found_art is None:
                return 404, {"detail": "artifact_not_found"}
            return 200, found_art
    if path == "/v1/training/promote-adapter" and method == "POST":
        req_id = f"act_{uuid.uuid4().hex[:8]}"
        receipt = {"requestId": req_id, "status": "promoted", "spec": body}
        state.activation_requests.setdefault(org_id, {})[req_id] = receipt
        return 200, receipt
    if path.startswith("/v1/training/activation-requests/") and method == "GET":
        req_id = path[len("/v1/training/activation-requests/") :]
        found_act = state.activation_requests.get(org_id, {}).get(req_id)
        if found_act is None:
            return 404, {"detail": "activation_request_not_found"}
        return 200, found_act
    if path == "/v1/training/async-rl/step" and method == "POST":
        return 200, {"runId": body.get("runId") or "arl_local_01", "status": "scored", "meanReward": 0.88}

    # --- Compute Pods & Live Availability (ENG-10100 / RFC 4.1 & 4.2) ---
    pods_handled = _dispatch_compute_pods(
        state,
        org_id=org_id,
        path=path,
        method=method,
        query=query,
        body=body,
        idem_key=idem_key,
    )
    if pods_handled is not None:
        return pods_handled

    # --- Sandboxes ---
    sbx_handled = _dispatch_sandboxes(state, org_id=org_id, path=path, method=method, body=body)
    if sbx_handled is not None:
        return sbx_handled

    return 404, {"detail": f"Route not implemented in LocalForwardServer: {method} {path}"}


class LocalForwardServer:
    """In-process multi-tenant Forward Intelligence API contract emulator for local tests and CI."""

    org_a_id = "org_local_a"
    org_b_id = "org_local_b"
    org_a_owner_key = "fwk_local_org_a_owner"
    org_a_member_key = "fwk_local_org_a_member"
    org_b_owner_key = "fwk_local_org_b_owner"

    def __init__(
        self,
        *,
        host: str = "127.0.0.1",
        port: int = 0,
        record_path: str | Path | None = None,
        replay_path: str | Path | None = None,
    ) -> None:
        self.host = host
        self.requested_port = port
        self.state = _LocalForwardState(
            record_path=Path(record_path) if record_path else None,
            replay_path=Path(replay_path) if replay_path else None,
        )
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def port(self) -> int:
        if self._httpd is None:
            return self.requested_port
        return int(self._httpd.server_address[1])

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def start(self) -> LocalForwardServer:
        state = self.state

        class _Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return

            def _handle(self, method: str) -> None:
                length = int(self.headers.get("Content-Length") or "0")
                raw = self.rfile.read(length) if length > 0 else b""
                payload: dict[str, Any] = {}
                if raw:
                    try:
                        parsed_body = json.loads(raw.decode("utf-8"))
                        if isinstance(parsed_body, dict):
                            payload = parsed_body
                    except Exception:
                        payload = {}
                hdrs = {k: v for k, v in self.headers.items()}
                with state.lock:
                    status, resp_body = _dispatch(state, method, self.path, hdrs, payload)
                    state.record(method, urlparse(self.path).path, status, resp_body)
                if isinstance(resp_body, str):
                    encoded = resp_body.encode("utf-8")
                    content_type = "application/x-ndjson"
                else:
                    encoded = json.dumps(resp_body).encode("utf-8")
                    content_type = "application/json"
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(encoded)))
                self.end_headers()
                self.wfile.write(encoded)

            def do_GET(self) -> None:  # noqa: N802
                self._handle("GET")

            def do_POST(self) -> None:  # noqa: N802
                self._handle("POST")

            def do_PUT(self) -> None:  # noqa: N802
                self._handle("PUT")

            def do_PATCH(self) -> None:  # noqa: N802
                self._handle("PATCH")

            def do_DELETE(self) -> None:  # noqa: N802
                self._handle("DELETE")

        self._httpd = ThreadingHTTPServer((self.host, self.requested_port), _Handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
        if self._thread is not None:
            self._thread.join(timeout=5.0)
            self._thread = None

    def serve_forever(self) -> None:
        """Start and block until KeyboardInterrupt (used by `fwdi local server`)."""
        self.start()
        try:
            while self._thread is not None and self._thread.is_alive():
                self._thread.join(timeout=0.5)
        except KeyboardInterrupt:
            pass
        finally:
            self.stop()

    def __enter__(self) -> LocalForwardServer:
        return self.start()

    def __exit__(self, *_exc: object) -> None:
        self.stop()


__all__ = ["LocalForwardServer"]
