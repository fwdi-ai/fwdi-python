#!/usr/bin/env python3
"""Auto-generate per-group Mintlify MDX CLI reference pages from `build_parser()` and optional Rust `clap` schema."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from fwdi.cli import __version__, build_parser
from fwdi.contracts import CLIExitCode

_EXIT_CODE_DESCRIPTIONS: dict[CLIExitCode, str] = {
    CLIExitCode.OK: "Command completed successfully.",
    CLIExitCode.ERROR: "General CLI or API error.",
    CLIExitCode.USAGE: "Invalid arguments, validation failure (HTTP 422), or unsupported command handoff.",
    CLIExitCode.AUTH: "Authentication required or invalid/expired credentials (HTTP 401).",
    CLIExitCode.ENTITLEMENT: "Missing scope, role permission, or organization entitlement (HTTP 403).",
    CLIExitCode.NOT_FOUND: "Requested resource not found or outside tenant scope (HTTP 404).",
    CLIExitCode.CONFLICT: "State conflict, precondition mismatch, or idempotency collision (HTTP 409 / 412).",
    CLIExitCode.RATE_LIMITED: "Rate limit exceeded; retry after Retry-After seconds (HTTP 429).",
    CLIExitCode.TRANSIENT: (
        "Network failure or upstream error (HTTP 5xx). Safe to retry with backoff if the command only reads. "
        "Anything else may have taken effect, so check first. This matters most for `exec`, because its command "
        "may have run."
    ),
    CLIExitCode.TIMEOUT: "Client polling or request timeout exceeded.",
    CLIExitCode.AWAITING_OWNER_AGREEMENT: (
        "Disruptive cross-organization cluster action requires the cluster owner's explicit agreement "
        "(submit/poll `forward clusters requests`)."
    ),
}

_PILLAR_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "Core & Authentication",
        ("auth", "login", "context", "doctor", "capabilities", "status", "service-accounts", "keys", "version"),
    ),
    (
        "Inference, Files & Deployments",
        ("models", "inference", "deployments", "files", "batch", "mcp"),
    ),
    (
        "Model Factory, Training & Evals",
        ("train", "env", "eval", "traces", "volumes"),
    ),
    (
        "Agent Factory, Studio & Reimaginer",
        ("agent", "architect", "studio", "reimaginer", "templates", "apps", "vault", "vector-maps"),
    ),
    (
        "Compute, Sandboxes & Dedicated Clusters",
        ("clusters", "compute", "pods", "sandbox", "tunnel", "yield", "marketplace", "grants", "reseller"),
    ),
    (
        "Local Emulator, Governance & Operations",
        ("local", "policy", "audit", "secops", "usage", "settings", "webhooks", "onboarding", "support", "qualify"),
    ),
)

# What a page says about a single command, below the table of its flags.
_COMMAND_NOTES: dict[str, str] = {
    "fwdi compute list": """\
An allocation with `unconfirmedSince` belongs to a launch that is still running or has failed. It costs nothing; after a failed launch any late pods are removed automatically and the allocation ends as `terminated` with `unconfirmedSince: null`. See [When a launch fails](/guides/compute/on-demand-and-elastic-yield#when-a-launch-fails).""",  # noqa: E501
    "fwdi compute exec": """\
The CLI exits with `0` if the command ran. Read `exitCode` in its output for the result of the command itself. Otherwise the error on `stderr` tells you whether you may repeat the command:

| Exit code | `httpStatus` | Meaning | May you repeat the command? |
| :--- | :--- | :--- | :--- |
| `2` | `422` | The request isn't valid, the allocation isn't ready, or the command reached `--timeout`. After a timeout it may still be running. | Only after you checked what it did |
| `6` | `409` | The command may have started, and nobody knows how it ended. | Only after you checked what it did |
| `7` | `429` | Too many of your commands are running. This one didn't start. | Yes, when one of them has ended |
| `8` | `503` | The command didn't start. | Yes, in a moment |
| `8` | Another value, or missing | The service failed or the connection broke. The command may have run. | Only after you checked what it did |
| `9` | Missing | The CLI stopped waiting after 10 minutes. The command may still be running. Keep `--timeout` below `600`. | Only after you checked what it did |

See [What the answer of `exec` tells you](/guides/compute/on-demand-and-elastic-yield#what-the-answer-of-exec-tells-you).""",  # noqa: E501
}

_TEST_GATED_CLUSTER_NOTES: tuple[str, ...] = (
    "`fwdi clusters storage lustre-resize`",
    "`fwdi clusters swap-generation`",
    "`fwdi clusters self-heal`",
    "`fwdi clusters s3-mounts create` / `verify`",
    "`fwdi clusters private-links create` / `verify`",
)


def _escape_mdx(text: str) -> str:
    """Escape bare angle brackets and curly braces outside inline code spans for valid MDX."""
    parts = re.split(r"(`[^`]*`)", text)
    out: list[str] = []
    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            out.append(part)
        else:
            out.append(part.replace("<", "&lt;").replace(">", "&gt;").replace("{", "&#123;").replace("}", "&#125;"))
    return "".join(out)


def _clean_text(raw: str | None) -> str:
    if not raw:
        return ""
    cleaned = raw.replace("%%", "%")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _format_default(action: argparse.Action) -> str:
    default = action.default
    if default is None or default is argparse.SUPPRESS:
        return ""
    if isinstance(default, bool):
        return "true" if default else "false"
    return str(default)


def _extract_actions(parser: argparse.ArgumentParser) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for action in parser._actions:
        if isinstance(action, (argparse._HelpAction, argparse._SubParsersAction, argparse._VersionAction)):
            continue
        if action.help is argparse.SUPPRESS:
            continue
        option_strings = list(action.option_strings)
        positional = len(option_strings) == 0
        if positional:
            label = str(action.metavar or action.dest)
        else:
            label = ", ".join(option_strings)
        choices = [str(c) for c in action.choices] if action.choices else []
        rows.append(
            {
                "label": label,
                "positional": positional,
                "required": bool(getattr(action, "required", False)) or (positional and action.nargs not in {"?", "*"}),
                "default": _format_default(action),
                "choices": choices,
                "help": _clean_text(action.help),
                "metavar": str(action.metavar) if isinstance(action.metavar, str) else "",
                "nargs": str(action.nargs) if action.nargs is not None else "",
            }
        )
    return rows


def _extract_parser_tree(parser: argparse.ArgumentParser, path: tuple[str, ...] = ()) -> dict[str, Any]:
    subparsers_actions = [a for a in parser._actions if isinstance(a, argparse._SubParsersAction)]
    subcommands: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    alias_map: dict[int, list[str]] = {}
    primary_names: dict[int, str] = {}
    help_map: dict[str, str] = {}

    for sp in subparsers_actions:
        for choice_action in sp._choices_actions:
            help_map[choice_action.dest] = _clean_text(choice_action.help)
        for name, subp in sp.choices.items():
            sub_id = id(subp)
            if sub_id not in primary_names:
                primary_names[sub_id] = name
                alias_map[sub_id] = []
            else:
                alias_map[sub_id].append(name)

    for sp in subparsers_actions:
        for name, subp in sp.choices.items():
            sub_id = id(subp)
            if sub_id in seen_ids:
                continue
            seen_ids.add(sub_id)
            child = _extract_parser_tree(subp, path + (name,))
            child["aliases"] = sorted(alias_map.get(sub_id, []))
            if not child["description"] and name in help_map:
                child["description"] = help_map[name]
            subcommands.append(child)

    usage = _clean_text(parser.format_usage().removeprefix("usage:"))
    # Normalize program binary in usage synopsis to `fwdi`
    if usage.startswith("forward "):
        usage = "fwdi " + usage[len("forward ") :]
    elif not usage.startswith("fwdi"):
        usage = " ".join(["fwdi", *path, "[OPTIONS]"]).strip()

    return {
        "name": path[-1] if path else "fwdi",
        "path": list(path),
        "aliases": [],
        "description": _clean_text(parser.description),
        "usage": usage,
        "args": _extract_actions(parser),
        "subcommands": subcommands,
    }


def _collect_leaves(node: dict[str, Any]) -> list[dict[str, Any]]:
    subs = node.get("subcommands", [])
    if not subs:
        return [node]
    leaves: list[dict[str, Any]] = []
    for sub in subs:
        leaves.extend(_collect_leaves(sub))
    return leaves


def _index_rust_schema(rust_schema: dict[str, Any] | None) -> tuple[dict[tuple[str, ...], dict[str, Any]], set[str]]:
    if not rust_schema:
        return {}, set()
    by_path: dict[tuple[str, ...], dict[str, Any]] = {}
    top_groups: set[str] = set()

    def _walk(cmd: dict[str, Any]) -> None:
        path = tuple(str(seg) for seg in cmd.get("path", []))
        if path:
            by_path[path] = cmd
            top_groups.add(path[0])
            for alias in cmd.get("aliases", []):
                alias_path = path[:-1] + (str(alias),)
                by_path[alias_path] = cmd
        for sub in cmd.get("subcommands", []):
            _walk(sub)

    for top in rust_schema.get("commands", []):
        _walk(top)
    return by_path, top_groups


def _rust_support_badge(
    path: tuple[str, ...],
    aliases: list[str],
    rust_by_path: dict[tuple[str, ...], dict[str, Any]],
    *,
    in_python: bool = True,
) -> tuple[str, bool]:
    candidates = [path]
    if path and aliases:
        for alias in aliases:
            candidates.append(path[:-1] + (alias,))
    in_rust = any(cand in rust_by_path for cand in candidates)
    if in_python and in_rust:
        return "`Python` `Rust`", True
    if in_rust:
        return "`Rust`", True
    return "`Python`", False


def _render_args_table(args: list[dict[str, Any]]) -> list[str]:
    if not args:
        return []
    lines = [
        "| Argument / Flag | Required | Default | Description |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for a in args:
        req = "Yes" if a["required"] else "No"
        default = f"`{a['default']}`" if a["default"] else "-"
        desc_parts: list[str] = []
        if a["help"]:
            desc_parts.append(_escape_mdx(a["help"]))
        if a["choices"]:
            choices_str = ", ".join(f"`{c}`" for c in a["choices"])
            desc_parts.append(f"Choices: {choices_str}.")
        desc = " ".join(desc_parts).replace("|", "\\|") or "-"
        label_clean = a["label"].replace("|", "\\|")
        lines.append(f"| `{label_clean}` | {req} | {default} | {desc} |")
    return lines


def _render_rust_only_group(cmd: dict[str, Any], rust_version: str) -> str:
    name = cmd["name"]
    about = _escape_mdx(_clean_text(cmd.get("about"))) or f"Native Rust CLI command `fwdi {name}`."
    lines = [
        "---",
        f'title: "fwdi {name}"',
        f'description: "{about.replace(chr(34), chr(39))}"',
        "---",
        "",
        f"**Runtime support:** `Rust` (`fwdi-cli v{rust_version}`)",
        "",
        about,
        "",
        "## Usage",
        "",
        "```text",
        f"fwdi {name}",
        "```",
        "",
    ]
    return "\n".join(lines)


def _render_group_page(
    group: dict[str, Any],
    rust_by_path: dict[tuple[str, ...], dict[str, Any]],
    rust_version: str | None,
) -> str:
    name = group["name"]
    leaves = _collect_leaves(group)
    group_path = (name,)
    in_rust_group = group_path in rust_by_path

    rust_leaf_hits = 0
    for leaf in leaves:
        _, has_rust = _rust_support_badge(tuple(leaf["path"]), leaf.get("aliases", []), rust_by_path)
        if has_rust:
            rust_leaf_hits += 1

    if in_rust_group and rust_leaf_hits == len(leaves):
        support_label = f"`Python` `Rust` (full parity in `fwdi v{__version__}` and `fwdi-cli v{rust_version}`)"
    elif in_rust_group:
        support_label = (
            f"`Python` (`{len(leaves)}` commands) · `Rust` (`{rust_leaf_hits}` commands in `fwdi-cli v{rust_version}`)"
        )
    else:
        support_label = f"`Python` (`fwdi v{__version__}` — invoke via `uvx fwdi {name} ...` if using the Rust binary)"

    summary = _escape_mdx(group["description"]) or f"CLI command reference for `fwdi {name}`."
    title_desc = summary.replace('"', "'")

    lines = [
        "---",
        f'title: "fwdi {name}"',
        f'description: "{title_desc}"',
        "---",
        "",
        f"**Runtime support:** {support_label}  ",
        f"**Aliases:** `fwdi {name}` / `forward {name}`  ",
        f"**Leaf commands:** {len(leaves)}",
        "",
        summary,
        "",
    ]

    if name == "clusters":
        lines.extend(
            [
                "<Warning>",
                "Seven Dedicated Cluster Day-2 commands currently return HTTP `501` in production "
                "until live-provisioned (TEST-gated): " + ", ".join(_TEST_GATED_CLUSTER_NOTES) + ".",
                "</Warning>",
                "",
            ]
        )

    if len(leaves) > 1:
        lines.extend(
            [
                "## Command Summary",
                "",
                "| Command | Runtime | Description |",
                "| :--- | :--- | :--- |",
            ]
        )
        for leaf in leaves:
            cmd_str = "fwdi " + " ".join(leaf["path"])
            badge, _ = _rust_support_badge(tuple(leaf["path"]), leaf.get("aliases", []), rust_by_path)
            desc = _escape_mdx(leaf["description"]).replace("|", "\\|") or "-"
            lines.append(f"| `{cmd_str}` | {badge} | {desc} |")
        lines.append("")

    # Group-level arguments (if any before subcommands)
    if group["args"] and len(leaves) > 1:
        lines.append("## Group Options")
        lines.append("")
        lines.extend(_render_args_table(group["args"]))
        lines.append("")

    lines.append("## Commands")
    lines.append("")

    for leaf in leaves:
        cmd_str = "fwdi " + " ".join(leaf["path"])
        badge, _ = _rust_support_badge(tuple(leaf["path"]), leaf.get("aliases", []), rust_by_path)
        lines.append(f"### `{cmd_str}`")
        lines.append("")
        alias_suffix = ""
        if leaf.get("aliases"):
            alias_suffix = " · Aliases: " + ", ".join(f"`{a}`" for a in leaf["aliases"])
        lines.append(f"**Runtime:** {badge}{alias_suffix}")
        lines.append("")
        if leaf["description"]:
            lines.append(_escape_mdx(leaf["description"]))
            lines.append("")
        lines.append("```text")
        lines.append(leaf["usage"])
        lines.append("```")
        lines.append("")
        if leaf["args"]:
            lines.extend(_render_args_table(leaf["args"]))
            lines.append("")
        if note := _COMMAND_NOTES.get(cmd_str):
            lines.extend([note, ""])

    return "\n".join(lines)


def _render_overview_page(
    root_tree: dict[str, Any],
    rust_by_path: dict[tuple[str, ...], dict[str, Any]],
    rust_top_groups: set[str],
    rust_version: str | None,
) -> str:
    py_groups = root_tree["subcommands"]
    total_leaves = sum(len(_collect_leaves(g)) for g in py_groups)
    rust_note = f" and native single-binary Rust `fwdi-cli` (`v{rust_version}`)" if rust_version else ""

    lines = [
        "---",
        'title: "CLI Reference Overview"',
        'description: "Auto-generated CLI reference, exit codes, and Python/Rust matrix for fwdi and forward."',
        "---",
        "",
        f"Auto-generated directly from Python `fwdi` (`v{__version__}`, **{len(py_groups)} command groups / "
        f"{total_leaves} leaf commands**){rust_note}. Every executable example in these docs is verified by "
        "`fwdi qualify docs-parity` in CI.",
        "",
        "## Install",
        "",
        "<CodeGroup>",
        "```bash Python CLI (full 400+ command coverage)",
        "uv tool install fwdi",
        "fwdi --version",
        "forward --version",
        "```",
        "",
        "```bash Rust Native Binary (single binary, zero Python runtime)",
        "brew install fwdi-ai/tap/fwdi",
        "fwdi --version",
        "```",
        "",
        "```bash Container Image (Sigstore Cosign signed)",
        "docker run --rm -e FWDI_API_KEY ghcr.io/fwdi-ai/fwdi:latest models list",
        "```",
        "</CodeGroup>",
        "",
        "## Python & Rust CLI Coexistence",
        "",
        "- Both runtimes share the same `~/.forward/config.json` profiles, environment variables "
        "(`FWDI_API_KEY`, `FWDI_CLIENT_ID`, `FWDI_CLIENT_SECRET`, `FWDI_BASE_URL`, `FWDI_GRID_URL`, "
        "`FWDI_AUTH_URL`, `FWDI_ORG_ID`), and exit code table (`0` through `9`).",
        "- Commands available in the native Rust binary are tagged `Python` `Rust` across this reference.",
        "- If you invoke a Python-only command (such as `local`, `reimaginer`, `architect`, `studio`, "
        "or `secops`) on the Rust binary, it exits with code `2` (`USAGE`) and prints the exact "
        "`uvx fwdi ...` handoff.",
        "",
        "## Global Options",
        "",
        *_render_args_table(root_tree["args"]),
        "",
        "## Stable Exit Codes (`0` to `9`)",
        "",
        "Both Python `fwdi` and Rust `fwdi-cli` enforce identical exit codes for CI pipelines and "
        "coding agents. Structured output goes to `stdout`; progress and errors go to `stderr`.",
        "",
        "| Exit Code | Constant | Meaning |",
        "| :--- | :--- | :--- |",
    ]
    for code in CLIExitCode:
        lines.append(f"| `{int(code)}` | `CLIExitCode.{code.name}` | {_EXIT_CODE_DESCRIPTIONS[code]} |")

    lines.extend(
        [
            "",
            "## Command Groups",
            "",
            "| Command Group | Leaf Commands | Runtime Support | Description |",
            "| :--- | :--- | :--- | :--- |",
        ]
    )
    for g in py_groups:
        gname = g["name"]
        leaves = _collect_leaves(g)
        badge = "`Python` `Rust`" if gname in rust_top_groups else "`Python`"
        desc = _escape_mdx(g["description"]).replace("|", "\\|") or "-"
        lines.append(f"| [`fwdi {gname}`](/cli/{gname}) | {len(leaves)} | {badge} | {desc} |")

    if "version" in rust_top_groups and not any(g["name"] == "version" for g in py_groups):
        lines.append("| [`fwdi version`](/cli/version) | 1 | `Rust` | Print CLI version and build metadata. |")

    lines.append("")
    return "\n".join(lines)


def _build_nav_groups(available_pages: set[str]) -> list[dict[str, Any]]:
    nav: list[dict[str, Any]] = [
        {
            "group": "Getting Started",
            "pages": ["cli/overview"],
        }
    ]
    placed: set[str] = {"overview"}
    for title, group_names in _PILLAR_GROUPS:
        pages = [f"cli/{g}" for g in group_names if g in available_pages]
        if pages:
            nav.append({"group": title, "pages": pages})
            placed.update(g for g in group_names if g in available_pages)
    remaining = sorted(available_pages - placed)
    if remaining:
        nav.append({"group": "Additional Commands", "pages": [f"cli/{g}" for g in remaining]})
    return nav


def generate_cli_docs(
    out_dir: Path,
    *,
    rust_schema_path: Path | None = None,
    check: bool = False,
) -> dict[str, Any]:
    """Generate per-group Mintlify CLI MDX pages and `_nav.json`. Fails in `check` mode on drift."""
    parser = build_parser()
    root_tree = _extract_parser_tree(parser)

    rust_schema: dict[str, Any] | None = None
    rust_version: str | None = None
    if rust_schema_path is not None:
        rust_schema = json.loads(rust_schema_path.read_text(encoding="utf-8"))
        rust_version = str(rust_schema.get("version") or "0.2.x")
    rust_by_path, rust_top_groups = _index_rust_schema(rust_schema)

    rendered: dict[str, str] = {}
    rendered["overview.mdx"] = _render_overview_page(root_tree, rust_by_path, rust_top_groups, rust_version)

    available_pages: set[str] = set()
    for group in root_tree["subcommands"]:
        gname = group["name"]
        available_pages.add(gname)
        rendered[f"{gname}.mdx"] = _render_group_page(group, rust_by_path, rust_version)

    # Include Rust-only top-level groups (e.g. `fwdi version`) when present in rust_schema
    if rust_schema is not None:
        for rust_cmd in rust_schema.get("commands", []):
            rname = str(rust_cmd.get("name", ""))
            if rname and rname not in available_pages:
                available_pages.add(rname)
                rendered[f"{rname}.mdx"] = _render_rust_only_group(rust_cmd, rust_version or "0.2.x")

    nav_groups = _build_nav_groups(available_pages)
    rendered["_nav.json"] = json.dumps(nav_groups, indent=2) + "\n"

    drift: list[str] = []
    if check:
        for filename, expected in sorted(rendered.items()):
            target = out_dir / filename
            if not target.is_file() or target.read_text(encoding="utf-8") != expected:
                drift.append(filename)
        if out_dir.is_dir():
            existing = {p.name for p in out_dir.iterdir() if p.is_file() and p.suffix in {".mdx", ".json"}}
            for extra in sorted(existing - set(rendered)):
                drift.append(f"unexpected:{extra}")
        return {
            "ok": len(drift) == 0,
            "mode": "check",
            "pages": len(available_pages) + 1,
            "drift": drift,
        }

    out_dir.mkdir(parents=True, exist_ok=True)
    # Remove stale generated .mdx pages no longer in parser
    for stale in out_dir.glob("*.mdx"):
        if stale.name not in rendered:
            stale.unlink()
    for filename, content in sorted(rendered.items()):
        (out_dir / filename).write_text(content, encoding="utf-8")

    return {
        "ok": True,
        "mode": "write",
        "pages": len(available_pages) + 1,
        "groups": len(available_pages),
        "outDir": str(out_dir),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate per-group Mintlify MDX CLI reference pages.")
    ap.add_argument("--out", type=Path, required=True, help="Output directory (e.g. ../fwdi-docs/cli).")
    ap.add_argument(
        "--rust-schema",
        type=Path,
        default=None,
        help="Optional JSON schema emitted by `fwdi _cli-schema` from fwdi-rs.",
    )
    ap.add_argument(
        "--check",
        action="store_true",
        help="Fail non-zero if generated files differ from existing files in --out.",
    )
    args = ap.parse_args(argv)
    report = generate_cli_docs(args.out, rust_schema_path=args.rust_schema, check=args.check)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
