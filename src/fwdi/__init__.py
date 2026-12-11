"""Official Python SDK and unified CLI (`fwdi` / `forward`) for Forward Intelligence."""

from fwdi.cli import __version__, run_cli
from fwdi.cli import main as cli_main
from fwdi.client import AsyncForwardClient, ForwardClient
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
    "ForwardClient",
    "SamplingClient",
    "ServiceClient",
    "TrainingClient",
    "__version__",
    "cli_main",
    "run_cli",
]
