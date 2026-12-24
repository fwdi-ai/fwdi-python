"""Canonical 30-workflow Forward Customer CLI & SDK coverage inventory (`FCLI-02` / `ENG-9105`).

Tracks customer-automatable workflows across all 6 Forward Intelligence service scopes:
  - I1..I5: Inference & Models
  - F1..F5: Model Factory (Environments, Evaluations, Traces, Volumes, Training)
  - A1..A5: Agents, Sandboxes & Tunnels
  - C1..C5: Dedicated AI Clusters & On-Demand Compute
  - W1..W5: Workspace Auth, Context, Capabilities, Usage & Diagnostics
  - E1..E5: Elastic Yield & Partner Supply
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

WorkflowScope = Literal["inference", "model_factory", "agents", "compute", "workspace", "elastic_yield"]
WorkflowStatus = Literal["implemented", "partial", "planned"]


@dataclass(frozen=True)
class WorkflowSpec:
    """Single customer workflow tracked by the Forward CLI automation scorecard (`FCLI-02`)."""

    workflow_id: str
    scope: WorkflowScope
    name: str
    critical: bool
    cli_command: str
    sdk_method: str
    api_endpoints: tuple[str, ...]
    required_entitlement_keys: tuple[str, ...]
    status: WorkflowStatus
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "workflowId": self.workflow_id,
            "scope": self.scope,
            "name": self.name,
            "critical": self.critical,
            "cliCommand": self.cli_command,
            "sdkMethod": self.sdk_method,
            "apiEndpoints": list(self.api_endpoints),
            "requiredEntitlementKeys": list(self.required_entitlement_keys),
            "status": self.status,
            "notes": self.notes,
        }


CUSTOMER_WORKFLOW_INVENTORY: tuple[WorkflowSpec, ...] = (
    # --- Inference & Models (I1..I5) ---
    WorkflowSpec(
        workflow_id="I1",
        scope="inference",
        name="Discover enabled Forward Hosted and Gateway models",
        critical=True,
        cli_command="forward models list",
        sdk_method="ForwardClient.list_models",
        api_endpoints=("GET /v1/models",),
        required_entitlement_keys=("ent_fwdi_serverless_inference",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="I2",
        scope="inference",
        name="Run OpenAI-compatible inference smoke test",
        critical=True,
        cli_command="forward inference test --model <id> --prompt <text>",
        sdk_method="ForwardClient.chat_completions",
        api_endpoints=("POST /v1/chat/completions",),
        required_entitlement_keys=("ent_fwdi_serverless_inference",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="I3",
        scope="inference",
        name="Submit and monitor offline file-backed batch inference jobs",
        critical=False,
        cli_command="forward files upload / forward batch submit|list|get|wait|cancel",
        sdk_method="ForwardClient.create_batch",
        api_endpoints=("POST /v1/files", "POST /v1/batches", "GET /v1/batches/{id}", "POST /v1/batches/{id}/cancel"),
        required_entitlement_keys=("ent_fwdi_batch_inference",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="I4",
        scope="inference",
        name="Manage dedicated inference deployments and LoRA adapters",
        critical=False,
        cli_command="forward deployments list|get|create|reconcile|delete",
        sdk_method="ForwardClient.list_deployments",
        api_endpoints=(
            "GET /v1/deployments",
            "POST /v1/deployments",
            "POST /v1/deployments/{id}/reconcile",
            "DELETE /v1/deployments/{id}",
        ),
        required_entitlement_keys=("ent_fwdi_managed_inference_dedicated",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="I5",
        scope="inference",
        name="Run non-generative rubric and detector scoring",
        critical=False,
        cli_command="forward eval score --prompt <p> --candidate <c>",
        sdk_method="ForwardClient.score_non_generative",
        api_endpoints=("POST /v1/evaluations",),
        required_entitlement_keys=("ent_fwdi_serverless_inference",),
        status="implemented",
    ),
    # --- Model Factory (F1..F5) ---
    WorkflowSpec(
        workflow_id="F1",
        scope="model_factory",
        name="Publish and install pinned fwdi-verifiers environment bundles",
        critical=True,
        cli_command="forward env push <dir> / forward env install <slug@ver>",
        sdk_method="ForwardClient.register_environment",
        api_endpoints=("GET /v1/environments", "POST /v1/environments"),
        required_entitlement_keys=("ent_fwdi_serverless_training",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="F2",
        scope="model_factory",
        name="Run and follow Hosted Evaluations & inspect leaderboard",
        critical=True,
        cli_command="forward eval run <env> --model <id> --hosted --follow",
        sdk_method="ForwardClient.run_hosted_eval",
        api_endpoints=("POST /v1/evaluations/hosted", "GET /v1/evaluations/hosted", "GET /v1/evaluations/leaderboard"),
        required_entitlement_keys=("ent_fwdi_serverless_inference",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="F3",
        scope="model_factory",
        name="Inspect Forward Traces and export/promote hard cases to Tasksets",
        critical=True,
        cli_command="forward traces list|export-env|promote",
        sdk_method="ForwardClient.list_traces",
        api_endpoints=("GET /v1/traces", "POST /v1/traces/{id}/promote"),
        required_entitlement_keys=("ent_fwdi_serverless_inference",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="F4",
        scope="model_factory",
        name="Manage persistent training volumes across storage tiers",
        critical=False,
        cli_command="forward volumes list|create|delete",
        sdk_method="ForwardClient.create_volume",
        api_endpoints=("GET /v1/volumes", "POST /v1/volumes", "DELETE /v1/volumes/{id}"),
        required_entitlement_keys=("ent_fwdi_serverless_training",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="F5",
        scope="model_factory",
        name="Submit, monitor, pause/resume, and deploy Hosted Training checkpoints",
        critical=True,
        cli_command="forward train submit|status|pause|resume|deploy",
        sdk_method="ForwardClient.submit_training_job",
        api_endpoints=(
            "POST /v1/training/jobs",
            "GET /v1/training/jobs/{id}",
            "POST /v1/training/jobs/{id}:pause",
            "POST /v1/training/jobs/{id}:resume",
            "POST /v1/training/jobs/{id}:deploy",
        ),
        required_entitlement_keys=("ent_fwdi_serverless_training",),
        status="implemented",
    ),
    # --- Agents, Sandboxes & Tunnels (A1..A5) ---
    WorkflowSpec(
        workflow_id="A1",
        scope="agents",
        name="Create, exec, pause/resume, and terminate Forward Sandboxes",
        critical=True,
        cli_command="forward sandbox create|list|exec|ssh|pause|resume|terminate",
        sdk_method="ForwardClient.create_sandbox",
        api_endpoints=("POST /v1/sandboxes", "POST /v1/sandboxes/{id}/exec", "DELETE /v1/sandboxes/{id}"),
        required_entitlement_keys=("ent_fwdi_managed_agents_shared",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="A2",
        scope="agents",
        name="Snapshot, checkpoint, and live-fork sandbox memory for parallel rollouts",
        critical=True,
        cli_command="forward sandbox snapshot|checkpoint|fork",
        sdk_method="ForwardClient.fork_sandbox",
        api_endpoints=(
            "POST /v1/sandboxes/{id}/snapshot",
            "POST /v1/sandboxes/{id}/checkpoint",
            "POST /v1/sandboxes/{id}/fork",
        ),
        required_entitlement_keys=("ent_fwdi_managed_agents_shared",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="A3",
        scope="agents",
        name="Create Private Sandbox Networks and authenticated Forward Tunnels",
        critical=True,
        cli_command="forward sandbox network create / forward tunnel start",
        sdk_method="ForwardClient.create_sandbox_tunnel",
        api_endpoints=("POST /v1/sandboxes/networks", "POST /v1/sandboxes/{id}/tunnels"),
        required_entitlement_keys=("ent_fwdi_managed_agents_shared",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="A4",
        scope="agents",
        name="Estimate, delegate, inspect receipts, and approve/resume Agent runs",
        critical=True,
        cli_command="forward agent estimate|run|status|receipt|resume",
        sdk_method="ForwardClient.delegate_agent_run",
        api_endpoints=(
            "POST /v1/agent/estimate",
            "POST /v1/agent/delegate",
            "GET /v1/agent/runs/{id}",
            "GET /v1/agent/runs/{id}/receipt",
            "POST /v1/agent/runs/{id}/resume",
        ),
        required_entitlement_keys=("ent_fwdi_managed_agents_shared",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="A5",
        scope="agents",
        name="Upgrade sandboxes to Dedicated OpenShell single-tenant isolation",
        critical=False,
        cli_command="forward sandbox upgrade-openshell <id> --tier <tier>",
        sdk_method="ForwardClient.upgrade_sandbox_openshell",
        api_endpoints=("POST /v1/sandboxes/{id}/upgrade-openshell",),
        required_entitlement_keys=("ent_fwdi_managed_agents_dedicated",),
        status="implemented",
    ),
    # --- Dedicated AI Clusters & On-Demand Compute (C1..C5) ---
    WorkflowSpec(
        workflow_id="C1",
        scope="compute",
        name="Inspect On-Demand GPU/TPU SKUs and launch/exec/terminate allocations",
        critical=True,
        cli_command="forward compute skus|list|launch|exec|terminate",
        sdk_method="ForwardClient.launch_on_demand",
        api_endpoints=(
            "GET /v1/clusters/on-demand/skus",
            "POST /v1/clusters/on-demand/launch",
            "POST /v1/clusters/on-demand/{id}/exec",
            "DELETE /v1/clusters/on-demand/{id}",
        ),
        required_entitlement_keys=("ent_fwdi_ai_cluster_gke_slurm",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="C2",
        scope="compute",
        name="List and inspect Dedicated AI Clusters and contract status",
        critical=True,
        cli_command="forward clusters list|get <id>",
        sdk_method="ForwardClient.list_clusters",
        api_endpoints=("GET /v1/clusters", "GET /v1/clusters/{id}"),
        required_entitlement_keys=("ent_fwdi_ai_cluster_gke_slurm",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="C3",
        scope="compute",
        name="Connect to Dedicated AI Cluster via SSO/OIDC kubeconfig (FWDI Connect)",
        critical=True,
        cli_command="forward clusters connect <id> / forward clusters kubeconfig <id>",
        sdk_method="ForwardClient.get_cluster_kubeconfig",
        api_endpoints=("GET /v1/clusters/{id}/kubeconfig",),
        required_entitlement_keys=("ent_fwdi_ai_cluster_gke_slurm",),
        status="implemented",
        notes="Defaults to workos_oidc SSO without requiring Tailscale (DAC-16 / DAC-17).",
    ),
    WorkflowSpec(
        workflow_id="C4",
        scope="compute",
        name="Inspect Private Node SSH access details & firewall posture",
        critical=False,
        cli_command="forward clusters ssh <id>",
        sdk_method="ForwardClient.get_cluster_ssh",
        api_endpoints=("GET /v1/clusters/{id}/ssh",),
        required_entitlement_keys=("ent_fwdi_ai_cluster_custom_stack",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="C5",
        scope="compute",
        name=(
            "Run Helm compatibility preflight/values diff, managed add-on lifecycle, and cluster health/SLA/maintenance"
        ),
        critical=False,
        cli_command=(
            "forward clusters helm check|post-renderer|install / "
            "forward clusters addons|health|events|sla|maintenance|access|"
            "hardware-faults|approve-drain|remediation-policy"
        ),
        sdk_method="ForwardClient.run_cluster_addon_action",
        api_endpoints=(
            "GET /v1/clusters/{id}/addons",
            "POST /v1/clusters/{id}/addons/{addon}:{action}",
            "GET /v1/clusters/{id}/addons/operations/{op_id}",
            "GET /v1/clusters/{id}/access/delegations",
            "POST /v1/clusters/{id}/access/delegations",
            "DELETE /v1/clusters/{id}/access/delegations/{delegation_id}",
            "GET /v1/clusters/{id}/observability",
            "GET /v1/clusters/{id}/contract-delivery/snapshot",
            "GET /v1/clusters/{id}/upgrade-paths",
            "PUT /v1/clusters/{id}/maintenance-policy",
            "GET /v1/clusters/{id}/hardware-faults",
            "POST /v1/clusters/{id}/hardware-faults/{incident_id}/approve-drain",
            "GET /v1/clusters/{id}/remediation-policy",
            "PUT /v1/clusters/{id}/remediation-policy",
        ),
        required_entitlement_keys=("ent_fwdi_ai_cluster_custom_stack",),
        status="implemented",
    ),
    # --- Workspace Auth, Context, Capabilities, Usage & Diagnostics (W1..W5) ---
    WorkflowSpec(
        workflow_id="W1",
        scope="workspace",
        name="Authenticate, manage profiles, rotate scoped API keys, and inspect onboarding/settings",
        critical=True,
        cli_command=(
            "forward auth login|logout|status|whoami / "
            "forward keys list|create|rotate|revoke / forward onboarding|settings"
        ),
        sdk_method="ForwardClient.list_keys",
        api_endpoints=(
            "GET /health",
            "GET /v1/access-control/entitlements/summary",
            "GET /v1/keys",
            "POST /v1/keys",
            "DELETE /v1/keys/{id}",
            "GET /v1/onboarding/status",
            "GET /v1/settings/organization",
        ),
        required_entitlement_keys=(),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="W2",
        scope="workspace",
        name="Manage named workspace contexts, governance/routing policies, audit export, and quota webhooks",
        critical=True,
        cli_command=(
            "forward context list|current|use|set / forward policy governance|routing / "
            "forward audit status|enable|disable|sinks|events|export / forward webhooks quota"
        ),
        sdk_method="ForwardClient.get_governance_policy",
        api_endpoints=(
            "GET /v1/governance/policy",
            "PUT /v1/governance/policy",
            "GET /v1/policies/routing",
            "PUT /v1/policies/routing",
            "GET /v1/audit/export",
            "GET /v1/audit/config",
            "PUT /v1/audit/config",
            "GET /v1/audit/sinks",
            "POST /v1/audit/sinks",
            "POST /v1/audit/sinks/{sink_id}/verify",
            "DELETE /v1/audit/sinks/{sink_id}",
            "POST /v1/audit/sinks/flush",
            "GET /v1/audit/events",
            "POST /v1/webhooks/quota",
        ),
        required_entitlement_keys=(),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="W3",
        scope="workspace",
        name="Discover enabled account capabilities and CLI automation coverage",
        critical=True,
        cli_command="forward capabilities [--scorecard] / forward qualify scorecard|docs-parity",
        sdk_method="ForwardClient.get_entitlements_summary",
        api_endpoints=("GET /v1/access-control/entitlements/summary",),
        required_entitlement_keys=(),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="W4",
        scope="workspace",
        name="Run end-to-end local/API diagnostics, public service status, and redacted support bundles",
        critical=True,
        cli_command="forward doctor / forward status / forward support bundle|create|list|get",
        sdk_method="ForwardClient.create_support_request",
        api_endpoints=(
            "GET /health",
            "GET /v1/status/public",
            "POST /v1/support/requests",
            "GET /v1/support/requests",
            "GET /v1/support/requests/{id}",
        ),
        required_entitlement_keys=(),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="W5",
        scope="workspace",
        name=(
            "Inspect workspace usage summaries, quota ledger, per-run receipts, alerts, "
            "and decimal-exact CSV/JSON exports"
        ),
        critical=True,
        cli_command="forward usage summary|alerts|quota|run|export|check",
        sdk_method="ForwardClient.get_usage_summary",
        api_endpoints=(
            "GET /v1/usage",
            "GET /v1/usage/alerts",
            "GET /v1/usage/quota",
            "GET /v1/usage/runs/{id}",
            "GET /v1/usage/export",
            "POST /v1/usage/authorization-check",
        ),
        required_entitlement_keys=(),
        status="implemented",
    ),
    # --- Elastic Yield, Marketplace, Reseller & Partner Supply (E1..E5) ---
    WorkflowSpec(
        workflow_id="E1",
        scope="elastic_yield",
        name="Inspect & diff Mode 1 P0a Elastic Yield lending status and sovereign/root-access eligibility",
        critical=True,
        cli_command="forward yield status|diff <cluster_id>",
        sdk_method="ForwardClient.get_elastic_yield_policy",
        api_endpoints=("GET /v1/exchange/elastic-yield/clusters/{id}",),
        required_entitlement_keys=("ent_fwdi_ai_cluster_gke_slurm",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="E2",
        scope="elastic_yield",
        name="Enable or disable opt-in P0a idle lending with floor rate and limit",
        critical=True,
        cli_command="forward yield enable|disable <cluster_id>",
        sdk_method="ForwardClient.update_elastic_yield_policy",
        api_endpoints=("PUT /v1/exchange/elastic-yield/clusters/{id}",),
        required_entitlement_keys=("ent_fwdi_ai_cluster_gke_slurm",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="E3",
        scope="elastic_yield",
        name="Trigger <5s P0 priority capacity reclaim and operate Exchange marketplace listings/leases & AWS grants",
        critical=True,
        cli_command=(
            "forward yield reclaim <cluster_id> / "
            "forward marketplace listings|access-requests|servers|lease / forward grants aws"
        ),
        sdk_method="ForwardClient.reclaim_elastic_yield_cluster",
        api_endpoints=(
            "POST /v1/exchange/elastic-yield/clusters/{id}/reclaim",
            "GET /v1/exchange/listings",
            "POST /v1/exchange/access-requests",
            "GET /v1/marketplace/servers",
            "POST /v1/marketplace/servers/{id}/lease",
            "POST /v1/aws-connections/grants",
        ),
        required_entitlement_keys=("ent_fwdi_ai_cluster_gke_slurm",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="E4",
        scope="elastic_yield",
        name="Enroll and operate Mode 2 external partner supply for 4-Gate certification",
        critical=False,
        cli_command="forward yield enroll-partner / forward yield partner list|heartbeat|certify|withdraw",
        sdk_method="ForwardClient.enroll_partner_node",
        api_endpoints=(
            "POST /v1/exchange/partner-nodes",
            "POST /v1/exchange/partner-nodes/{id}/heartbeat",
            "POST /v1/exchange/partner-nodes/{id}/certify",
            "DELETE /v1/exchange/partner-nodes/{id}",
        ),
        required_entitlement_keys=("ent_fwdi_partner_capacity_lease",),
        status="implemented",
    ),
    WorkflowSpec(
        workflow_id="E5",
        scope="elastic_yield",
        name="Inspect 4-Gate certification reports and operate authorized Mode 2B reseller child delegations",
        critical=False,
        cli_command=(
            "forward yield cert-report / forward reseller sub-orgs|allocations|suspend / forward clusters access"
        ),
        sdk_method="ForwardClient.list_reseller_allocations",
        api_endpoints=(
            "GET /v1/exchange/partner-nodes",
            "POST /v1/reseller/sub-organizations",
            "GET /v1/reseller/allocations",
            "POST /v1/reseller/sub-organizations/{id}/allocations",
            "POST /v1/reseller/sub-organizations/{id}/suspend",
        ),
        required_entitlement_keys=("ent_fwdi_partner_capacity_lease",),
        status="implemented",
    ),
)


def compute_coverage_scorecard(
    granted_entitlement_keys: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Compute the 30-workflow automation scorecard (`ENG-9105` / `FCLI-02`).

    When ``granted_entitlement_keys`` is ``None``, evaluates all 30 workflows across all 6 scopes.
    When supplied, scopes eligibility to workflows whose required entitlement keys are granted
    (or workflows with no entitlement gate).
    """
    granted_set = set(granted_entitlement_keys) if granted_entitlement_keys is not None else None
    eligible: list[WorkflowSpec] = []
    for wf in CUSTOMER_WORKFLOW_INVENTORY:
        if granted_set is None or not wf.required_entitlement_keys:
            eligible.append(wf)
        elif any(k in granted_set for k in wf.required_entitlement_keys):
            eligible.append(wf)

    total_eligible = len(eligible)
    implemented_eligible = sum(1 for wf in eligible if wf.status == "implemented")
    critical_eligible = [wf for wf in eligible if wf.critical]
    critical_implemented = sum(1 for wf in critical_eligible if wf.status == "implemented")

    by_scope: dict[str, dict[str, Any]] = {}
    for scope_name in ("inference", "model_factory", "agents", "compute", "workspace", "elastic_yield"):
        scope_wfs = [wf for wf in eligible if wf.scope == scope_name]
        if not scope_wfs:
            continue
        scope_impl = sum(1 for wf in scope_wfs if wf.status == "implemented")
        pct = round((scope_impl / len(scope_wfs)) * 100.0, 1)
        by_scope[scope_name] = {
            "eligible": len(scope_wfs),
            "implemented": scope_impl,
            "coveragePct": pct,
            "meetsScopeTarget": pct >= 80.0,
        }

    overall_pct = round((implemented_eligible / total_eligible) * 100.0, 1) if total_eligible else 100.0
    critical_pct = round((critical_implemented / len(critical_eligible)) * 100.0, 1) if critical_eligible else 100.0

    return {
        "totalWorkflows": len(CUSTOMER_WORKFLOW_INVENTORY),
        "eligibleWorkflows": total_eligible,
        "implementedWorkflows": implemented_eligible,
        "overallCoveragePct": overall_pct,
        "criticalEligible": len(critical_eligible),
        "criticalImplemented": critical_implemented,
        "criticalCoveragePct": critical_pct,
        "byScope": by_scope,
        "targets": {
            "criticalPct": 100.0,
            "overallEligiblePct": 90.0,
            "perEnabledScopePct": 80.0,
        },
        "meetsCriticalTarget": critical_pct == 100.0,
        "meetsOverallTarget": overall_pct >= 90.0,
        "meetsAllScopeTargets": all(v["meetsScopeTarget"] for v in by_scope.values()),
    }


__all__ = [
    "CUSTOMER_WORKFLOW_INVENTORY",
    "WorkflowScope",
    "WorkflowSpec",
    "WorkflowStatus",
    "compute_coverage_scorecard",
]
