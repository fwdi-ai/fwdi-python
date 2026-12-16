#!/usr/bin/env python3
"""CI release gate verifying 100% executable docs & recipe CLI parity (`FCLI-17`)."""

from __future__ import annotations

import json
from pathlib import Path

from fwdi.cli import build_parser
from fwdi.docs_parity import verify_docs_parity


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    paths: list[Path] = [
        root / "README.md",
        root / "tests" / "fixtures" / "fwdi_site_forward_cli.md",
        *sorted((root / "recipes").glob("*.sh")),
    ]
    # Include sibling fwdi.site docs & marketing pages automatically when mounted inside forlex.backend.
    for parent in root.parents:
        sibling_site = parent / "fwdi.site"
        sibling_docs = sibling_site / "content" / "docs"
        if sibling_docs.is_dir():
            for name in (
                "forward-cli.md",
                "sandboxes.md",
                "elastic-yield.md",
                "traces.md",
                "environments-and-verifiers.md",
            ):
                doc_file = sibling_docs / name
                if doc_file.is_file():
                    paths.append(doc_file)
            mf_vue = sibling_site / "app" / "pages" / "model-factory.vue"
            if mf_vue.is_file():
                paths.append(mf_vue)
            break

    report = verify_docs_parity(paths, parser_factory=build_parser)
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
