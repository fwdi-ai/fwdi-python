"""Tests for auto-generated Mintlify CLI/SDK docs scripts and directory-aware docs-parity checks."""

from __future__ import annotations

import json
import runpy
from pathlib import Path
from typing import Any

from fwdi.cli import build_parser
from fwdi.contracts import CLIExitCode
from fwdi.docs_parity import verify_docs_parity

REPO_ROOT = Path(__file__).resolve().parents[1]
_CLI_GEN = runpy.run_path(str(REPO_ROOT / "scripts" / "generate_cli_docs.py"))
_SDK_GEN = runpy.run_path(str(REPO_ROOT / "scripts" / "generate_sdk_docs.py"))
_SCANNER = runpy.run_path(str(REPO_ROOT / "scripts" / "scan_dist_artifacts.py"))


def test_generate_cli_docs_emits_per_group_mdx_with_rust_badges_and_drift_check(tmp_path: Path) -> None:
    rust_schema_path = tmp_path / "cli-schema.rust.json"
    rust_schema_path.write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "runtime": "rust",
                "version": "0.2.2",
                "binary": "fwdi",
                "commands": [
                    {
                        "name": "version",
                        "path": ["version"],
                        "aliases": [],
                        "about": "Print version",
                        "subcommands": [],
                    },
                    {
                        "name": "auth",
                        "path": ["auth"],
                        "aliases": [],
                        "about": "Auth",
                        "subcommands": [
                            {"name": "login", "path": ["auth", "login"], "aliases": [], "subcommands": []},
                            {"name": "status", "path": ["auth", "status"], "aliases": [], "subcommands": []},
                        ],
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    out_dir = tmp_path / "cli"
    res: dict[str, Any] = _CLI_GEN["generate_cli_docs"](out_dir, rust_schema_path=rust_schema_path)
    assert res["ok"] is True
    assert (out_dir / "overview.mdx").is_file()
    assert (out_dir / "clusters.mdx").is_file()
    assert (out_dir / "local.mdx").is_file()
    assert (out_dir / "train.mdx").is_file()
    assert (out_dir / "version.mdx").is_file()
    assert (out_dir / "_nav.json").is_file()

    overview = (out_dir / "overview.mdx").read_text(encoding="utf-8")
    for code in CLIExitCode:
        assert f"`{int(code)}`" in overview
        assert f"CLIExitCode.{code.name}" in overview
    assert "Safe to retry with backoff if the command only reads." in overview
    assert "matters most for `exec`" in overview

    compute_mdx = (out_dir / "compute.mdx").read_text(encoding="utf-8")
    assert "An allocation with `unconfirmedSince` belongs to a launch" in compute_mdx
    assert "ends as `terminated` with `unconfirmedSince: null`" in compute_mdx
    assert "May you repeat the command?" in compute_mdx
    assert "Keep `--timeout` below `600`." in compute_mdx

    # Guard against orphaned _COMMAND_NOTES keys if a CLI subcommand is renamed or removed.
    all_generated_mdx = "\n".join(p.read_text(encoding="utf-8") for p in sorted(out_dir.glob("*.mdx")))
    for cmd_key, note_body in _CLI_GEN["_COMMAND_NOTES"].items():
        assert f"### `{cmd_key}`" in all_generated_mdx, f"Orphaned _COMMAND_NOTES key: {cmd_key}"
        assert note_body.splitlines()[0] in all_generated_mdx

    auth_mdx = (out_dir / "auth.mdx").read_text(encoding="utf-8")
    assert "`Python` `Rust`" in auth_mdx

    clusters_mdx = (out_dir / "clusters.mdx").read_text(encoding="utf-8")
    assert "HTTP `501`" in clusters_mdx

    # Drift check passes immediately after generation and fails if mutated.
    clean_check: dict[str, Any] = _CLI_GEN["generate_cli_docs"](out_dir, rust_schema_path=rust_schema_path, check=True)
    assert clean_check["ok"] is True

    (out_dir / "auth.mdx").write_text("# drifted\n", encoding="utf-8")
    dirty_check: dict[str, Any] = _CLI_GEN["generate_cli_docs"](out_dir, rust_schema_path=rust_schema_path, check=True)
    assert dirty_check["ok"] is False
    assert "auth.mdx" in dirty_check["drift"]

    # Regenerate and verify executable CLI parity and leak cleanliness across all generated MDX files.
    _CLI_GEN["generate_cli_docs"](out_dir, rust_schema_path=rust_schema_path)
    parity = verify_docs_parity([out_dir], parser_factory=build_parser)
    assert parity["ok"] is True, parity["failures"]

    scan_text = _SCANNER["scan_text"]
    leaks: list[str] = []
    for mdx in sorted(out_dir.glob("*.mdx")):
        leaks.extend(scan_text(mdx.name, mdx.read_text(encoding="utf-8"), is_python=False))
    assert not leaks, leaks


def test_generate_sdk_docs_emits_mintlify_mdx_and_passes_leak_scan(tmp_path: Path) -> None:
    out_dir = tmp_path / "sdk" / "python"
    res: dict[str, Any] = _SDK_GEN["generate_sdk_docs"](out_dir)
    assert res["ok"] is True
    for expected in (
        "overview.mdx",
        "client.mdx",
        "service-accounts.mdx",
        "training.mdx",
        "local-and-testing.mdx",
        "cluster-and-workspace.mdx",
        "_nav.json",
    ):
        assert (out_dir / expected).is_file()

    client_mdx = (out_dir / "client.mdx").read_text(encoding="utf-8")
    assert "## `ForwardClient`" in client_mdx
    assert "## `AsyncForwardClient`" in client_mdx

    clean_check: dict[str, Any] = _SDK_GEN["generate_sdk_docs"](out_dir, check=True)
    assert clean_check["ok"] is True

    scan_text = _SCANNER["scan_text"]
    leaks: list[str] = []
    for mdx in sorted(out_dir.glob("*.mdx")):
        leaks.extend(scan_text(mdx.name, mdx.read_text(encoding="utf-8"), is_python=False))
    assert not leaks, leaks


def test_verify_docs_parity_recursively_scans_mdx_directories(tmp_path: Path) -> None:
    guides = tmp_path / "guides"
    guides.mkdir()
    (guides / "good.mdx").write_text("```bash\nfwdi models list\nforward doctor\n```\n", encoding="utf-8")
    ok_rep = verify_docs_parity([tmp_path], parser_factory=build_parser)
    assert ok_rep["ok"] is True
    assert ok_rep["commandsChecked"] == 2

    (guides / "bad.mdx").write_text("```bash\nfwdi nonexistent-subcmd\n```\n", encoding="utf-8")
    bad_rep = verify_docs_parity([tmp_path], parser_factory=build_parser)
    assert bad_rep["ok"] is False
    assert bad_rep["failedCount"] == 1
