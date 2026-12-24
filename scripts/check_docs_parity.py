#!/usr/bin/env python3
"""CI release gate verifying 100% executable docs & recipe CLI parity (`FCLI-17`)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from fwdi.cli import build_parser
from fwdi.docs_parity import verify_docs_parity


def main(argv: list[str] | None = None) -> int:
    cli_parser = argparse.ArgumentParser(description="Verify executable CLI docs parity across Markdown/MDX/recipes.")
    cli_parser.add_argument(
        "--docs-dir",
        action="append",
        type=Path,
        default=[],
        help="Additional docs directory (e.g. a Mintlify fwdi-docs checkout) to validate recursively.",
    )
    args = cli_parser.parse_args(argv)

    root = Path(__file__).resolve().parents[1]
    paths: list[Path] = [
        root / "README.md",
        root / "tests" / "fixtures" / "fwdi_site_forward_cli.md",
        *sorted((root / "recipes").glob("*.sh")),
        *args.docs_dir,
    ]
    # Include sibling fwdi.site docs & marketing pages automatically when present.
    if not args.docs_dir:
        for parent in root.parents:
            sibling_site = parent / "fwdi.site"
            sibling_docs = sibling_site / "content" / "docs"
            if sibling_docs.is_dir():
                paths.extend(sorted(sibling_docs.glob("*.md")))
                paths.extend(sorted((sibling_site / "content" / "guides").glob("*/*.md")))
                paths.extend(sorted((sibling_site / "app" / "pages").rglob("*.vue")))
                paths.append(sibling_site / "public" / "skill.md")
                break

    report = verify_docs_parity(paths, parser_factory=build_parser)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
