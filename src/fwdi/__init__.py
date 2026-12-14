"""Official Python SDK and unified CLI (`fwdi` / `forward`) for Forward Intelligence."""

from fwdi.cli import __version__, run_cli
from fwdi.cli import main as cli_main
from fwdi.client import AsyncForwardClient, ForwardClient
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
    "HelmPreflightFinding",
    "HelmPreflightReport",
    "MANAGED_ADDON_SUMMARY",
    "OutputFormat",
    "SamplingClient",
    "ServiceClient",
    "StructuredCliError",
    "TrainingClient",
    "WorkflowSpec",
    "__version__",
    "analyze_rendered_helm_manifests",
    "analyze_rendered_helm_text",
    "cli_main",
    "compute_coverage_scorecard",
    "format_output",
    "mask_secret",
    "run_cli",
]
