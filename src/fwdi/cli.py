"""Lightweight Rust CLI launcher shim for the retired Python CLI (ENG-10290 / ENG-10326).

The official Forward Intelligence CLI (`fwdi`) is distributed as a native single-binary
Rust program (`fwdi-ai/fwdi-rs`). The `fwdi` Python package provides the official Python
SDK (`ForwardClient`, `AsyncForwardClient`, 568 generated operations) plus the 17 offline
`fwdi local` commands (`fwdi.local_cli`) that execute customer Python files.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from fwdi.contracts import CLIExitCode
from fwdi.local_cli import build_local_parser, run_local_cli
from fwdi.local_cli import main as local_cli_main

__version__ = "0.12.1"

_INSTALL_GUIDANCE = """\
The Python CLI has been retired in favor of the official native Rust `fwdi` CLI.
Install the native Rust `fwdi` binary via any of:

  Homebrew (macOS & Linux):  brew install fwdi-ai/tap/fwdi
  Cargo (crates.io):         cargo install fwdi-cli
  GitHub Releases:           https://github.com/fwdi-ai/fwdi-rs/releases/latest
  Container (GHCR):          docker run --rm ghcr.io/fwdi-ai/fwdi:latest --version

Authenticate with `FWDI_API_KEY` (or `fwdi auth login`) and cluster OIDC resource URIs
using `urn:fwdi:cluster:<id>`.

Python SDK users (`import fwdi`) are unaffected. Offline `fwdi local ...` commands
continue to run automatically through `python3 -m fwdi.local_cli`.
"""


def _is_python_shim_script(candidate: Path) -> bool:
    """Return True when ``candidate`` is a Python console-script wrapper rather than a native binary."""
    try:
        with candidate.open("rb") as fh:
            head = fh.read(512)
    except OSError:
        return True
    if head.startswith(b"#!") and b"python" in head.lower():
        return True
    return b"fwdi.cli" in head or b"fwdi_cli" in head


def find_native_rust_fwdi_binary(*, path_env: str | None = None) -> str | None:
    """Locate the native Rust `fwdi` binary on ``PATH`` while skipping Python launcher shims."""
    explicit = os.environ.get("FWDI_NATIVE_BIN", "").strip()
    if explicit:
        exp_path = Path(explicit).expanduser()
        if exp_path.is_file() and os.access(exp_path, os.X_OK) and not _is_python_shim_script(exp_path):
            return str(exp_path)

    self_resolved: Path | None = None
    if sys.argv and sys.argv[0]:
        try:
            self_resolved = Path(sys.argv[0]).resolve()
        except OSError:
            self_resolved = None

    search_path = os.environ.get("PATH", "") if path_env is None else path_env
    for directory in search_path.split(os.pathsep):
        if not directory:
            continue
        for name in ("fwdi", "fwdi.exe"):
            cand = Path(directory) / name
            if not cand.is_file() or not os.access(cand, os.X_OK):
                continue
            try:
                if self_resolved is not None and cand.resolve() == self_resolved:
                    continue
            except OSError:
                pass
            if _is_python_shim_script(cand):
                continue
            return str(cand)
    return None


def _is_local_invocation(argv: Sequence[str]) -> bool:
    """Return True when the first non-option subcommand token is ``local``."""
    idx = 0
    while idx < len(argv):
        tok = argv[idx]
        if tok in {"-o", "--output", "--fields"}:
            idx += 2
            continue
        if tok.startswith("-"):
            idx += 1
            continue
        return tok == "local"
    return False


def build_parser() -> Any:
    """Return the `fwdi local` argparse parser (the full platform CLI lives in `fwdi-ai/fwdi-rs`)."""
    return build_local_parser()


def run_cli(argv: Sequence[str], **_kwargs: Any) -> dict[str, Any]:
    """Run offline `fwdi local` commands in-process; direct platform commands to the Rust CLI or SDK."""
    args_list = list(argv)
    if _is_local_invocation(args_list):
        return run_local_cli(args_list)
    raise RuntimeError(
        "The Python CLI has been retired in fwdi 0.11.0. Use `ForwardClient` / `AsyncForwardClient` "
        "from the Python SDK or invoke the native Rust `fwdi` CLI binary (`brew install fwdi-ai/tap/fwdi`)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Console entrypoint (`fwdi` / `forward`) delegating to native Rust `fwdi` or `fwdi.local_cli`."""
    raw = list(sys.argv[1:] if argv is None else argv)

    if raw in (["--version"], ["-V"], ["version"]):
        native = find_native_rust_fwdi_binary()
        if native:
            completed = subprocess.run([native, *raw], check=False)
            return int(completed.returncode)
        print(f"fwdi {__version__} (python-sdk launcher; install native Rust CLI via `brew install fwdi-ai/tap/fwdi`)")
        return int(CLIExitCode.OK)

    if _is_local_invocation(raw):
        return local_cli_main(raw)

    native = find_native_rust_fwdi_binary()
    if native:
        if argv is None and os.name != "nt":
            os.execv(native, [native, *raw])
        completed = subprocess.run([native, *raw], check=False)
        return int(completed.returncode)

    if raw in ([], ["-h"], ["--help"]):
        print(_INSTALL_GUIDANCE.strip(), file=sys.stderr)
        return int(CLIExitCode.OK)

    print(_INSTALL_GUIDANCE.strip(), file=sys.stderr)
    return int(CLIExitCode.USAGE)


if __name__ == "__main__":
    raise SystemExit(main())
