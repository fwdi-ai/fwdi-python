"""Official Python SDK and unified CLI (`fwdi` / `forward`) for Forward Intelligence."""

from fwdi.cli import __version__, run_cli
from fwdi.cli import main as cli_main
from fwdi.client import AsyncForwardClient, ForwardClient

__all__ = [
    "AsyncForwardClient",
    "ForwardClient",
    "__version__",
    "cli_main",
    "run_cli",
]
