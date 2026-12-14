"""Official Python SDK and unified CLI (`fwdi` / `forward`) for Forward Intelligence."""

from fwdi.cli import __version__, run_cli
from fwdi.cli import main as cli_main
from fwdi.client import AsyncForwardClient, ForwardClient
from fwdi.cluster_ops import (
    VALID_ADAPTATION_PROFILES,
    HelmAdaptationChange,
    HelmAdaptationResult,
    adapt_rendered_helm_manifests,
    build_exec_kubeconfig,
    explain_policy_error,
    resolve_exec_credential,
    run_live_cluster_doctor_checks,
    run_managed_helm_install,
)
from fwdi.contracts import CLIExitCode, OutputFormat, StructuredCliError, format_output, mask_secret
from fwdi.helm_preflight import (
    MANAGED_ADDON_SUMMARY,
    HelmPreflightFinding,
    HelmPreflightReport,
    analyze_rendered_helm_manifests,
    analyze_rendered_helm_text,
)
from fwdi.operations import CUSTOMER_WORKFLOW_INVENTORY, WorkflowSpec, compute_coverage_scorecard
from fwdi.training import (
    APIFuture,
    AsyncAPIFuture,
    AsyncSamplingClient,
    AsyncServiceClient,
    AsyncTrainingClient,
    SamplingClient,
    ServiceClient,
    TrainingClient,
)

__all__ = [
    "APIFuture",
    "AsyncAPIFuture",
    "AsyncForwardClient",
    "AsyncSamplingClient",
    "AsyncServiceClient",
    "AsyncTrainingClient",
    "CLIExitCode",
    "CUSTOMER_WORKFLOW_INVENTORY",
    "ForwardClient",
    "HelmAdaptationChange",
    "HelmAdaptationResult",
    "HelmPreflightFinding",
    "HelmPreflightReport",
    "MANAGED_ADDON_SUMMARY",
    "OutputFormat",
    "SamplingClient",
    "ServiceClient",
    "StructuredCliError",
    "TrainingClient",
    "VALID_ADAPTATION_PROFILES",
    "WorkflowSpec",
    "__version__",
    "adapt_rendered_helm_manifests",
    "analyze_rendered_helm_manifests",
    "analyze_rendered_helm_text",
    "build_exec_kubeconfig",
    "cli_main",
    "compute_coverage_scorecard",
    "explain_policy_error",
    "format_output",
    "mask_secret",
    "resolve_exec_credential",
    "run_cli",
    "run_live_cluster_doctor_checks",
    "run_managed_helm_install",
]
