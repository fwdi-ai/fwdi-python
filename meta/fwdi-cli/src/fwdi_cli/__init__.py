"""Meta-package forwarding `fwdi-cli` imports to canonical `fwdi`."""

from fwdi import AsyncForwardClient, ForwardClient, __version__, cli_main, run_cli

__all__ = [
    "AsyncForwardClient",
    "ForwardClient",
    "__version__",
    "cli_main",
    "run_cli",
]
