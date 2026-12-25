# Working in fwdi-ai/fwdi-python

Standalone Apache-2.0 repository for the official Forward Intelligence Python SDK and unified CLI (`fwdi` / `forward`), publishing both `fwdi` (canonical) and `fwdi-cli` (CLI meta-package) to PyPI.

## Branch & Promotion Policy

- Feature PRs target `test` (`--base test`).
- Release PRs promote accepted `test` commits to `main` (`--base main`).
- Keep `main` and `test` aligned with parent superproject gitlinks (`branch = .` in `forlex-ai/forlex.backend` at `libs/fwdi.python`).

## Planning & Estimation

- When planning, creating projects, or estimating timing for projects, initiatives, or work streams, always use **milestones** and their hierarchy (Initiative → Project → Milestone → Parent issue → Sub-issue) as references — never calendar durations such as days or weeks.
- Calendar estimates (days/weeks) are not general and depend heavily on the team and whether execution is human-led or agentic; using the milestone concept and its hierarchy instead of days/weeks favors execution performance.

## Local Quality Gate

```bash
uv sync --all-packages
uv run ruff format --check src meta tests
uv run ruff check src meta tests
uv run mypy src meta/fwdi-cli/src
uv run pyright src meta/fwdi-cli/src tests
uv run pytest -q
```

## Build & Isolated Wheel Smoke

```bash
rm -rf dist
uv build --package fwdi --out-dir dist/fwdi
uv build --package fwdi-cli --out-dir dist/fwdi-cli
uvx twine check --strict dist/fwdi/* dist/fwdi-cli/*
```
