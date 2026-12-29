"""Tests for Python CLI retirement, Rust launcher shim, and offline `fwdi.local_cli` (ENG-10290 / ENG-10326)."""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from fwdi import AsyncForwardClient, CLIExitCode, ForwardClient, __version__, cli_main, run_cli
from fwdi.cli import find_native_rust_fwdi_binary
from fwdi.local_cli import main as local_cli_main


def test_python_sdk_exports_all_568_generated_operations_after_cli_retirement() -> None:
    assert __version__ == "0.11.0"
    sync_ops = [name for name in dir(ForwardClient) if name.startswith("op_")]
    async_ops = [name for name in dir(AsyncForwardClient) if name.startswith("op_")]
    assert len(sync_ops) == 568
    assert len(async_ops) == 568


def test_launcher_shim_version_and_missing_rust_binary_guidance(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("FWDI_NATIVE_BIN", raising=False)
    monkeypatch.setenv("PATH", "")

    assert find_native_rust_fwdi_binary() is None
    assert cli_main(["--version"]) == int(CLIExitCode.OK)
    out = capsys.readouterr().out
    assert "0.11.0" in out

    rc = cli_main(["models", "list"])
    assert rc == int(CLIExitCode.USAGE)
    err = capsys.readouterr().err
    assert "brew install fwdi-ai/tap/fwdi" in err
    assert "cargo install fwdi-cli" in err


def test_launcher_shim_delegates_to_native_rust_binary_and_skips_python_shims(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A Python shim script on PATH must be skipped to prevent infinite exec loops.
    py_shim_dir = tmp_path / "pybin"
    py_shim_dir.mkdir()
    py_shim = py_shim_dir / "fwdi"
    py_shim.write_text("#!/usr/bin/env python3\nfrom fwdi.cli import main\nmain()\n", encoding="utf-8")
    py_shim.chmod(py_shim.stat().st_mode | stat.S_IXUSR)

    # A native executable later on PATH must be discovered and invoked with exact arguments.
    rust_dir = tmp_path / "rustbin"
    rust_dir.mkdir()
    marker = tmp_path / "captured.json"
    fake_rust = rust_dir / "fwdi"
    fake_rust.write_text(
        f"#!/bin/sh\nprintf '%s\\n' \"$*\" > '{marker}'\nexit 0\n",
        encoding="utf-8",
    )
    fake_rust.chmod(fake_rust.stat().st_mode | stat.S_IXUSR)

    monkeypatch.delenv("FWDI_NATIVE_BIN", raising=False)
    monkeypatch.setenv("PATH", f"{py_shim_dir}{os.pathsep}{rust_dir}")

    found = find_native_rust_fwdi_binary()
    assert found == str(fake_rust)
    rc = cli_main(["models", "list", "--output", "json"])
    assert rc == 0
    assert marker.read_text(encoding="utf-8").strip() == "models list --output json"


def test_offline_fwdi_local_commands_work_via_launcher_and_local_cli_module(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # 1. `fwdi local guardrails test` via `run_cli`
    res = run_cli(["local", "guardrails", "test", "--text", "Summarize contract clause 4.2."])
    assert isinstance(res, dict)
    assert res.get("allowed") is True

    # 2. `fwdi local dataset validate` via `fwdi.local_cli.main`
    ds = tmp_path / "sft.jsonl"
    ds.write_text(
        json.dumps({"messages": [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]}) + "\n",
        encoding="utf-8",
    )
    rc = local_cli_main(["local", "dataset", "validate", str(ds), "--task", "sft", "--state-dir", str(tmp_path)])
    assert rc == int(CLIExitCode.OK)
    parsed = json.loads(capsys.readouterr().out)
    assert parsed.get("passed") is True

    # 3. `fwdi local runs list` via `fwdi.cli.main`
    rc2 = cli_main(["local", "runs", "list", "--state-dir", str(tmp_path)])
    assert rc2 == int(CLIExitCode.OK)
    runs = json.loads(capsys.readouterr().out)
    assert isinstance(runs.get("runs"), list) and len(runs["runs"]) >= 1

    # 4. Non-local `run_cli` fails cleanly with migration guidance
    with pytest.raises(RuntimeError, match="retired"):
        run_cli(["models", "list"])
