#!/usr/bin/env python3
"""Scan source trees and built wheel/sdist archives for customer/internal infrastructure leakage."""

from __future__ import annotations

import ast
import hashlib
import ipaddress
import re
import sys
import tarfile
import zipfile
from collections.abc import Iterable
from pathlib import Path

_IPV4_RE = re.compile(r"(?<![0-9.])(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})(?![0-9.])")
_GOOGLE_CLIENT_ID_RE = re.compile(r"\b(\d{9,14})-[a-z0-9-]+\.apps\.googleusercontent\.com\b", re.IGNORECASE)
_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_-]{3,40}")

_ALLOWED_IPV4_NETWORKS = (
    ipaddress.IPv4Network("127.0.0.0/8"),
    ipaddress.IPv4Network("0.0.0.0/32"),
    ipaddress.IPv4Network("192.0.2.0/24"),
    ipaddress.IPv4Network("198.51.100.0/24"),
    ipaddress.IPv4Network("203.0.113.0/24"),
    ipaddress.IPv4Network("10.0.0.0/24"),
)

# SHA-256 digests of forbidden internal/customer identifiers (stored hashed so no literals appear in OSS source).
FORBIDDEN_TOKEN_SHA256: frozenset[str] = frozenset(
    {
        "03ff8f7b5949e1ac76343683c501e410d125caf886664aef81d5c2a2a96026d5",
        "19c114de7d291d14f86dbf783289e87463ebf1fe212c4cde206f18e3380c1a63",
        "a45af2f9b6e937287adad3954ff5f05ea6b064627b669a2ace5b2059cbe7ed04",
        "b8f4c28c257fd02fc23fcf9e6b91f8d314fe0520e4f163b10371d542c7abfe07",
        "ed5bc7c6760a5b93ac0897e5ccf05d94fe1db52668525ee3a4dedd0d898a543d",
        "f7f00962bf64839e0ab7d257e404de3fb53d7a073dd082807b6da3592852db51",
    }
)


def _eval_const_str(node: ast.AST) -> str | None:
    """Evaluate simple constant string expressions (literals, concatenation, str.join, f-strings)."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _eval_const_str(node.left)
        right = _eval_const_str(node.right)
        if left is not None and right is not None:
            return left + right
    if isinstance(node, ast.JoinedStr):
        parts: list[str] = []
        for val in node.values:
            if isinstance(val, ast.FormattedValue):
                ev = _eval_const_str(val.value)
            else:
                ev = _eval_const_str(val)
            if ev is None:
                return None
            parts.append(ev)
        return "".join(parts)
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "join"
        and len(node.args) == 1
        and not node.keywords
    ):
        sep = _eval_const_str(node.func.value)
        arg = node.args[0]
        if sep is not None and isinstance(arg, (ast.Tuple, ast.List)):
            items: list[str] = []
            for elt in arg.elts:
                ev = _eval_const_str(elt)
                if ev is None:
                    return None
                items.append(ev)
            return sep.join(items)
    return None


def _check_tokens(label: str, text: str, *, forbidden: frozenset[str] = FORBIDDEN_TOKEN_SHA256) -> list[str]:
    violations: list[str] = []
    for tok_match in _TOKEN_RE.finditer(text.lower()):
        norm = tok_match.group(0).replace("_", "-")
        for candidate in {tok_match.group(0), norm}:
            digest = hashlib.sha256(candidate.encode("utf-8")).hexdigest()
            if digest in forbidden:
                violations.append(f"{label}: matched forbidden customer/internal identifier digest {digest[:12]}")
                break
    return violations


def scan_text(
    label: str, text: str, *, is_python: bool = False, forbidden: frozenset[str] = FORBIDDEN_TOKEN_SHA256
) -> list[str]:
    """Scan one text payload for forbidden IPs, OAuth client prefixes, and hashed customer identifiers."""
    violations: list[str] = []

    for match in _IPV4_RE.finditer(text):
        raw_ip = match.group(1)
        try:
            addr = ipaddress.IPv4Address(raw_ip)
        except ipaddress.AddressValueError:
            continue
        if not any(addr in net for net in _ALLOWED_IPV4_NETWORKS):
            violations.append(
                f"{label}: non-documentation IPv4 literal '{raw_ip}' "
                "(use RFC 5737 TEST-NET 192.0.2.x / 198.51.100.x / 203.0.113.x or 10.0.0.x)"
            )

    for match in _GOOGLE_CLIENT_ID_RE.finditer(text):
        numeric_prefix = match.group(1)
        if set(numeric_prefix) != {"0"}:
            violations.append(
                f"{label}: real-looking Google OAuth client numeric prefix '{numeric_prefix}' "
                "(use all-zero placeholder 000000000000-example.apps.googleusercontent.com)"
            )

    violations.extend(_check_tokens(label, text, forbidden=forbidden))

    if is_python:
        try:
            tree = ast.parse(text)
        except SyntaxError:
            tree = None
        if tree is not None:
            for node in ast.walk(tree):
                if isinstance(node, (ast.Call, ast.BinOp, ast.JoinedStr)):
                    evaluated = _eval_const_str(node)
                    if evaluated:
                        violations.extend(
                            _check_tokens(f"{label} (folded string expr)", evaluated, forbidden=forbidden)
                        )
    return violations


def scan_archive(archive_path: Path, *, forbidden: frozenset[str] = FORBIDDEN_TOKEN_SHA256) -> list[str]:
    """Inspect every text entry inside a built .whl or .tar.gz archive."""
    violations: list[str] = []
    name = archive_path.name
    if name.endswith(".whl") or name.endswith(".zip"):
        with zipfile.ZipFile(archive_path) as zf:
            for info in zf.infolist():
                if info.is_dir() or info.filename.endswith((".pyc", ".png", ".jpg", ".ico")):
                    continue
                raw = zf.read(info)
                text = raw.decode("utf-8", errors="ignore")
                violations.extend(
                    scan_text(
                        f"{name}:{info.filename}",
                        text,
                        is_python=info.filename.endswith(".py"),
                        forbidden=forbidden,
                    )
                )
    elif name.endswith((".tar.gz", ".tgz")):
        with tarfile.open(archive_path, "r:gz") as tf:
            for member in tf.getmembers():
                if not member.isfile() or member.name.endswith((".pyc", ".png", ".jpg", ".ico")):
                    continue
                fh = tf.extractfile(member)
                if fh is None:
                    continue
                text = fh.read().decode("utf-8", errors="ignore")
                violations.extend(
                    scan_text(
                        f"{name}:{member.name}",
                        text,
                        is_python=member.name.endswith(".py"),
                        forbidden=forbidden,
                    )
                )
    else:
        raise ValueError(f"Unsupported distribution archive format: {archive_path}")
    return violations


def main(argv: Iterable[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print("Usage: scan_dist_artifacts.py <archive_or_dir> [...]", file=sys.stderr)
        return 2
    archives: list[Path] = []
    for raw in args:
        p = Path(raw)
        if p.is_dir():
            archives.extend(sorted(p.rglob("*.whl")))
            archives.extend(sorted(p.rglob("*.tar.gz")))
        elif p.is_file():
            archives.append(p)
        else:
            print(f"Path not found: {p}", file=sys.stderr)
            return 2
    if not archives:
        print("No .whl or .tar.gz archives found to scan.", file=sys.stderr)
        return 2

    all_violations: list[str] = []
    for arch in archives:
        all_violations.extend(scan_archive(arch))
    if all_violations:
        print("Artifact leakage scan FAILED:", file=sys.stderr)
        for v in all_violations:
            print(f"  - {v}", file=sys.stderr)
        return 1
    print(f"Artifact leakage scan PASSED across {len(archives)} archive(s): {[a.name for a in archives]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
