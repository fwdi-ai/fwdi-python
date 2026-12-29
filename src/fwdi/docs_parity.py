"""Executable CLI documentation & recipe parity validator (`FCLI-01` / `FCLI-17`).

Extracts every executable ``fwdi`` and ``forward`` command from Markdown docs
(e.g. ``README.md``, ``fwdi.site/content/docs/forward-cli.md``) and shell recipes
(``recipes/*.sh``) and verifies 100% argument parsing parity across both CLI aliases.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import re
import shlex
from collections.abc import Sequence
from pathlib import Path
from typing import Any

_VAR_RE = re.compile(r"\$\{?[A-Za-z_][A-Za-z0-9_]*(?::-[^}]*)?\}?")
# Match a whole JS string before looking for a command. The other quote
# character belongs to the shell, e.g. 'forward train status "$RUN_ID"'.
_VUE_STRING = re.compile(r"""'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*"|`(?:[^`\\]|\\.)*`""")


def extract_cli_commands_from_markdown(text: str) -> list[tuple[int, str]]:
    """Extract logical bash command invocations starting with `forward ` or `fwdi ` from fenced code blocks."""
    commands: list[tuple[int, str]] = []
    in_bash = False
    buf = ""
    buf_line = 0
    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if line.startswith("```"):
            if in_bash and buf:
                commands.append((buf_line, buf))
                buf = ""
            in_bash = line.startswith("```bash") or line.startswith("```sh")
            continue
        if not in_bash or not line or line.startswith("#"):
            continue
        if buf:
            if line.endswith("\\"):
                buf = f"{buf} {line[:-1].strip()}"
            else:
                buf = f"{buf} {line}"
                commands.append((buf_line, buf))
                buf = ""
        elif line.startswith(("forward ", "fwdi ")):
            buf_line = lineno
            if line.endswith("\\"):
                buf = line[:-1].strip()
            else:
                commands.append((lineno, line))
    if buf:
        commands.append((buf_line, buf))
    return commands


def _strip_shell_tail(tokens: list[str]) -> list[str]:
    """Stop parsing at shell pipes/redirections/chaining (`|`, `>`, `&&`, `;`) outside quotes."""
    out: list[str] = []
    for tok in tokens:
        if tok in {"|", "||", "&&", ";"} or tok.startswith((">", "2>", "1>")):
            break
        if tok.startswith("<") and not tok.endswith(">"):
            break
        out.append(tok)
    return out


def _trim_unquoted_pipe(cmd: str) -> str:
    """Return the prefix of a shell command before the first unquoted `|`, `&&`, or `;`."""
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(cmd):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and not in_single:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
            continue
        if not in_single and not in_double:
            if ch in {"|", ";"} or cmd[idx : idx + 2] == "&&":
                return cmd[:idx].strip()
    return cmd.strip()


def extract_cli_commands_from_shell_script(text: str) -> list[tuple[int, str]]:
    """Extract direct `forward`/`fwdi` invocations (including `$(forward ...)`) from shell recipes."""
    commands: list[tuple[int, str]] = []
    buf = ""
    buf_line = 0
    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if buf:
            if line.endswith("\\"):
                buf = f"{buf} {line[:-1].strip()}"
            else:
                buf = f"{buf} {line}"
                commands.append((buf_line, _trim_unquoted_pipe(buf)))
                buf = ""
            continue
        subst = re.search(r'("?)\$\(\s*((?:forward|fwdi)\s+.+)$', line)
        if subst:
            outer_quote = subst.group(1)
            raw_inner = subst.group(2)
            if outer_quote == '"' and raw_inner.endswith(')"'):
                raw_inner = raw_inner[:-2]
            elif raw_inner.endswith(")"):
                raw_inner = raw_inner[:-1]
            inner = _trim_unquoted_pipe(raw_inner).strip()
            if inner:
                commands.append((lineno, inner))
            continue
        if line.startswith(("forward ", "fwdi ")):
            buf_line = lineno
            if line.endswith("\\"):
                buf = line[:-1].strip()
            else:
                commands.append((lineno, _trim_unquoted_pipe(line)))
    if buf:
        commands.append((buf_line, _trim_unquoted_pipe(buf)))
    return commands


_FLOAT_FLAGS: frozenset[str] = frozenset(
    {
        "--min-score",
        "--max-acu",
        "--floor-rate",
        "--floor-price",
        "--max-price",
        "--max-reward",
        "--poll-interval",
        "--timeout",
    }
)
_INT_FLAGS: frozenset[str] = frozenset(
    {
        "--seeds",
        "--gpus",
        "--gpu-count",
        "--gpu-slices",
        "--gpu-index-mask",
        "--lending-limit",
        "--limit",
        "--vcpus",
        "--port",
        "--ttl",
    }
)


def _substitute_placeholders(argv: list[str]) -> list[str]:
    out: list[str] = []
    prev_flag = ""
    for tok in argv:
        if _VAR_RE.fullmatch(tok):
            if prev_flag in _FLOAT_FLAGS:
                out.append("1.0")
            elif prev_flag in _INT_FLAGS:
                out.append("1")
            else:
                out.append("placeholder_val")
        else:
            out.append(_VAR_RE.sub("placeholder_val", tok))
        prev_flag = tok if tok.startswith("-") else ""
    return out


def extract_cli_commands_from_vue(text: str) -> list[tuple[int, str]]:
    """Extract executable `forward`/`fwdi` invocations from Vue `.vue` script snippets and command cards."""
    commands: list[tuple[int, str]] = []
    in_template_literal = False
    buf = ""
    buf_line = 0
    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        stripped = raw_line.strip()
        if not in_template_literal:
            # Template literal blocks such as `const cliSnippet = \`...`
            if re.search(r"=\s*`", stripped) and stripped.count("`") == 1:
                after = stripped.split("`", 1)[1]
                in_template_literal = True
                candidate = after.strip()
                if candidate.startswith(("forward ", "fwdi ")):
                    if candidate.endswith("\\"):
                        buf = candidate[:-1].strip()
                        buf_line = lineno
                    else:
                        commands.append((lineno, candidate))
                continue
            for match in _VUE_STRING.finditer(stripped):
                literal = match[0][1:-1]
                raw_val = re.sub(r"""\\(['"`\\])""", r"\1", literal).strip()
                if raw_val.lower().startswith("action:"):
                    raw_val = raw_val.split(":", 1)[1].strip()
                if raw_val.startswith(("forward ", "fwdi ")):
                    commands.append((lineno, raw_val))
            continue

        # Inside multiline template literal
        closing = "`" in stripped
        line = stripped.split("`", 1)[0].strip() if closing else stripped
        if line and not line.startswith("#"):
            if buf:
                if line.endswith("\\"):
                    buf = f"{buf} {line[:-1].strip()}"
                else:
                    buf = f"{buf} {line}"
                    commands.append((buf_line, buf))
                    buf = ""
            elif line.startswith(("forward ", "fwdi ")):
                buf_line = lineno
                if line.endswith("\\"):
                    buf = line[:-1].strip()
                else:
                    commands.append((lineno, line))
        if closing:
            if buf:
                commands.append((buf_line, buf))
                buf = ""
            in_template_literal = False
    if buf:
        commands.append((buf_line, buf))
    return commands


_TRACE_FILTER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]*\s*(==|!=|>=|<=|>|<)\s*.+$")


def _validate_parsed_runtime_semantics(parsed: argparse.Namespace) -> str | None:
    """Validate runtime-enforced CLI constraints that argparse alone accepts (e.g. trace filters, hidden flags)."""
    cmd = getattr(parsed, "command", None)
    if cmd == "traces":
        raw_filter = getattr(parsed, "reward_filter", None) or getattr(parsed, "filter", None)
        if isinstance(raw_filter, str) and raw_filter.strip() and not _TRACE_FILTER_RE.match(raw_filter.strip()):
            return f"runtime_validation:invalid_trace_filter:{raw_filter}"
    if cmd in {"train", "compute"} and getattr(parsed, "volume", None):
        return "runtime_validation:unsupported_flag:--volume"
    return None


_DOC_FILE_SUFFIXES: frozenset[str] = frozenset({".md", ".mdx", ".sh", ".bash", ".vue"})


def _expand_doc_paths(paths: Sequence[Path]) -> list[Path]:
    """Expand any directory entries recursively into supported Markdown, MDX, Vue, and shell files."""
    expanded: list[Path] = []
    for path in paths:
        if path.is_dir():
            for child in sorted(path.rglob("*")):
                if child.is_file() and child.suffix.lower() in _DOC_FILE_SUFFIXES:
                    expanded.append(child)
        else:
            expanded.append(path)
    return expanded


def verify_docs_parity(
    paths: Sequence[Path],
    *,
    parser_factory: Any,
    validate_runtime: bool = True,
) -> dict[str, Any]:
    """Parse every executable `fwdi`/`forward` command in Markdown, MDX, Vue, and shell files."""
    parser: argparse.ArgumentParser = parser_factory()
    resolved_paths = _expand_doc_paths(paths)
    checked: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    aliases_seen: set[str] = set()

    for path in resolved_paths:
        if not path.is_file():
            failures.append({"file": str(path), "line": 0, "command": "", "error": "file_not_found"})
            continue
        text = path.read_text(encoding="utf-8")
        if path.suffix in {".sh", ".bash"}:
            entries = extract_cli_commands_from_shell_script(text)
        elif path.suffix == ".vue":
            entries = extract_cli_commands_from_vue(text)
        else:
            entries = extract_cli_commands_from_markdown(text)

        for lineno, raw_cmd in entries:
            try:
                tokens = shlex.split(raw_cmd)
            except ValueError as exc:
                failures.append({"file": str(path), "line": lineno, "command": raw_cmd, "error": f"shlex:{exc}"})
                continue
            tokens = _strip_shell_tail(tokens)
            if not tokens or tokens[0] not in {"forward", "fwdi"}:
                continue
            aliases_seen.add(tokens[0])
            argv = _substitute_placeholders(tokens[1:])
            if "--version" in argv or "-V" in argv or "--help" in argv or "-h" in argv:
                try:
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                        parser.parse_args(argv)
                except SystemExit as exc:
                    if exc.code != 0:
                        failures.append(
                            {
                                "file": str(path),
                                "line": lineno,
                                "command": raw_cmd,
                                "error": f"exit_code:{exc.code}",
                            }
                        )
                    else:
                        checked.append({"file": str(path), "line": lineno, "alias": tokens[0], "command": raw_cmd})
                continue
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    parsed = parser.parse_args(argv)
                if validate_runtime:
                    runtime_err = _validate_parsed_runtime_semantics(parsed)
                    if runtime_err is not None:
                        failures.append(
                            {
                                "file": str(path),
                                "line": lineno,
                                "command": raw_cmd,
                                "error": runtime_err,
                            }
                        )
                        continue
                checked.append(
                    {
                        "file": str(path),
                        "line": lineno,
                        "alias": tokens[0],
                        "topCommand": getattr(parsed, "command", None),
                        "command": raw_cmd,
                    }
                )
            except SystemExit as exc:
                failures.append(
                    {
                        "file": str(path),
                        "line": lineno,
                        "command": raw_cmd,
                        "error": f"argparse_exit:{exc.code}",
                    }
                )

    return {
        "ok": len(failures) == 0 and len(checked) > 0,
        "filesChecked": [str(p) for p in resolved_paths],
        "commandsChecked": len(checked),
        "failedCount": len(failures),
        "aliasesObserved": sorted(aliases_seen),
        "failures": failures,
    }
