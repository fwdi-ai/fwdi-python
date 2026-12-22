"""Security regression guard: prevent real infrastructure IPs or identifiers from entering public packages."""

from __future__ import annotations

import hashlib
import io
import runpy
import tarfile
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
_SCANNER = runpy.run_path(str(REPO_ROOT / "scripts" / "scan_dist_artifacts.py"))
_scan_text = _SCANNER["scan_text"]
_scan_archive = _SCANNER["scan_archive"]

SCAN_DIRS = ("src", "meta", "tests", "recipes", "scripts")
SCAN_ROOT_FILES = ("README.md", "AGENTS.md", "pyproject.toml")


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
        violations.extend(_scan_text(rel, text, is_python=path.suffix == ".py"))

    assert not violations, "Customer/internal infrastructure leakage detected:\n" + "\n".join(violations)


def test_leak_scanner_catches_fragmented_python_joins_in_source_and_sdist(tmp_path: Path) -> None:
    synthetic_secret = "secret-tenant-999"
    synthetic_hash = frozenset({hashlib.sha256(synthetic_secret.encode("utf-8")).hexdigest()})
    fragmented_py = 'ID = "-".join(("secret", "tenant", "999"))\n'

    # Folded AST scan catches split-fragment reconstruction in Python source
    hits = _scan_text("sample.py", fragmented_py, is_python=True, forbidden=synthetic_hash)
    assert any("folded string expr" in h for h in hits)

    # Archive scanner catches the exact same leak inside a built .tar.gz sdist
    sdist = tmp_path / "demo-0.0.1.tar.gz"
    payload = fragmented_py.encode("utf-8")
    with tarfile.open(sdist, "w:gz") as tf:
        info = tarfile.TarInfo(name="demo-0.0.1/tests/test_leak.py")
        info.size = len(payload)
        tf.addfile(info, io.BytesIO(payload))
    sdist_hits = _scan_archive(sdist, forbidden=synthetic_hash)
    assert any("test_leak.py" in h for h in sdist_hits)

    # Archive scanner also catches the same leak inside a built .whl (ZIP) archive
    wheel = tmp_path / "demo-0.0.1-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as zf:
        zf.writestr("demo/leak.py", fragmented_py)
    wheel_hits = _scan_archive(wheel, forbidden=synthetic_hash)
    assert any("demo/leak.py" in h for h in wheel_hits)
