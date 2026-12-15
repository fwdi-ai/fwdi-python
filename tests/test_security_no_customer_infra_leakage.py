"""Security regression guard: prevent real infrastructure IPs or identifiers from entering public packages."""

from __future__ import annotations

import hashlib
import ipaddress
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

SCAN_DIRS = ("src", "meta", "tests", "recipes", "scripts")
SCAN_ROOT_FILES = ("README.md", "AGENTS.md", "pyproject.toml")

_IPV4_RE = re.compile(r"(?<![0-9.])(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})(?![0-9.])")
_GOOGLE_CLIENT_ID_RE = re.compile(r"\b(\d{9,14})-[a-z0-9-]+\.apps\.googleusercontent\.com\b", re.IGNORECASE)
_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_-]{3,40}")

# Only loopback, unspecified, RFC 5737 documentation blocks, and generic 10.0.0.0/24 examples are permitted.
_ALLOWED_IPV4_NETWORKS = (
    ipaddress.IPv4Network("127.0.0.0/8"),
    ipaddress.IPv4Network("0.0.0.0/32"),
    ipaddress.IPv4Network("192.0.2.0/24"),
    ipaddress.IPv4Network("198.51.100.0/24"),
    ipaddress.IPv4Network("203.0.113.0/24"),
    ipaddress.IPv4Network("10.0.0.0/24"),
)

# SHA-256 digests of forbidden internal/customer identifiers (stored hashed so no customer names appear in OSS source).
_FORBIDDEN_TOKEN_SHA256: frozenset[str] = frozenset(
    {
        "19c114de7d291d14f86dbf783289e87463ebf1fe212c4cde206f18e3380c1a63",
        "a45af2f9b6e937287adad3954ff5f05ea6b064627b669a2ace5b2059cbe7ed04",
        "b8f4c28c257fd02fc23fcf9e6b91f8d314fe0520e4f163b10371d542c7abfe07",
        "ed5bc7c6760a5b93ac0897e5ccf05d94fe1db52668525ee3a4dedd0d898a543d",
        "f7f00962bf64839e0ab7d257e404de3fb53d7a073dd082807b6da3592852db51",
    }
)


def _iter_repo_text_files() -> list[Path]:
    files: list[Path] = []
    for name in SCAN_ROOT_FILES:
        candidate = REPO_ROOT / name
        if candidate.is_file():
            files.append(candidate)
    for rel_dir in SCAN_DIRS:
        base = REPO_ROOT / rel_dir
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            if any(
                part in {"__pycache__", ".venv", ".pytest_cache", ".mypy_cache", ".ruff_cache"} for part in path.parts
            ):
                continue
            if path.suffix in {".pyc", ".whl", ".gz", ".png", ".jpg", ".ico"}:
                continue
            files.append(path)
    return files


def test_no_non_documentation_ipv4_or_customer_infra_literals() -> None:
    violations: list[str] = []

    for path in _iter_repo_text_files():
        rel = path.relative_to(REPO_ROOT).as_posix()
        text = path.read_text(encoding="utf-8", errors="ignore")

        for match in _IPV4_RE.finditer(text):
            raw_ip = match.group(1)
            try:
                addr = ipaddress.IPv4Address(raw_ip)
            except ipaddress.AddressValueError:
                continue
            if not any(addr in net for net in _ALLOWED_IPV4_NETWORKS):
                violations.append(
                    f"{rel}: non-documentation IPv4 literal '{raw_ip}' "
                    "(use RFC 5737 TEST-NET 192.0.2.x / 198.51.100.x / 203.0.113.x or 10.0.0.x)"
                )

        for match in _GOOGLE_CLIENT_ID_RE.finditer(text):
            numeric_prefix = match.group(1)
            if set(numeric_prefix) != {"0"}:
                violations.append(
                    f"{rel}: real-looking Google OAuth client numeric prefix '{numeric_prefix}' "
                    "(use all-zero placeholder 000000000000-example.apps.googleusercontent.com)"
                )

        for tok_match in _TOKEN_RE.finditer(text.lower()):
            digest = hashlib.sha256(tok_match.group(0).encode("utf-8")).hexdigest()
            if digest in _FORBIDDEN_TOKEN_SHA256:
                violations.append(f"{rel}: matched forbidden customer/internal identifier digest {digest[:12]}")

    assert not violations, "Customer/internal infrastructure leakage detected:\n" + "\n".join(violations)
