"""Allow `python -m fwdi ...` execution (used by Helm `--post-renderer` and kubeconfig `exec` plugins)."""

from __future__ import annotations

import sys

from fwdi.cli import main

if __name__ == "__main__":
    sys.exit(main())
