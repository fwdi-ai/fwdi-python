# Working in `fwdi-ai/fwdi-python`

Standalone Apache-2.0 repository for the official **Forward Intelligence Python SDK** (`fwdi`) and transitional Python CLI (`fwdi` / `forward`), publishing `fwdi` and `fwdi-cli` to PyPI.

## Repository Topology & CLI Policy

- **Umbrella superproject:** Mounted at `sdks/python` (`branch = .`) in `fwdi-ai/workspace` (and `packages/fwdi` in `fwdi-ai/axiom`). Keep `test` and `main` aligned with `fwdi-ai/workspace` gitlinks.
- **Public contract source:** `fwdi-ai/fwdi-openapi` (`public/v1/*`, `partner/v1/*`, `conformance/v1/suite.json`). Never diverge from the published OpenAPI v1 contract or shared conformance vectors.
- **Canonical CLI policy (Python CLI frozen for new commands):**
  - **`fwdi-ai/fwdi-rs` (`fwdi-cli`) is the canonical Forward CLI** going forward. Do **not** add new customer CLI commands to `fwdi-ai/fwdi-python` (including standalone GPU/NCCL benchmarking `fwdi bench`, remote `clusters health-checks`, and new cluster validation workflows, which ship Rust-first in `fwdi-ai/fwdi-rs`).
  - `fwdi-ai/fwdi-python` continues to maintain the full **Python SDK** (sync + async clients, typed request/response models, retries, idempotency, cursor pagination, streaming, uploads, and service-account OAuth 2.1), the `$0`-burn **`fwdi local`** Python emulator, and optional PyTorch `torch.distributed` harness helpers invoked by `fwdi bench run --harness pytorch`.
- **Canonical hosts:** `https://api.fwdi.ai` (inference/data plane), `https://bff.fwdi.ai` (control plane), and `https://auth.fwdi.ai` (OAuth 2.1 & service accounts).
- **Public OSS hygiene:** Never commit internal issue IDs, customer identifiers, private infrastructure hostnames, or credentials.

## Branch & Promotion Policy

- Feature PRs target `test` (`--base test`).
- Release PRs promote accepted `test` commits to `main` (`--base main`).

## Planning & Estimation

- When planning, creating projects, or estimating timing for projects, initiatives, or work streams, always use **milestones** and their hierarchy (Initiative → Project → Milestone → Parent issue → Sub-issue) as references — never calendar durations such as days or weeks.

## Local Quality Gate

```bash
uv sync --all-packages
uv run ruff format --check src meta tests
uv run ruff check src meta tests
uv run mypy src meta/fwdi-cli/src
uv run pyright src meta/fwdi-cli/src tests
uv run pytest -q
uv run python scripts/check_docs_parity.py
```

## Build & Isolated Wheel Smoke

```bash
rm -rf dist
uv build --package fwdi --out-dir dist/fwdi
uv build --package fwdi-cli --out-dir dist/fwdi-cli
uvx twine check --strict dist/fwdi/* dist/fwdi-cli/*
uv run --no-project python scripts/scan_dist_artifacts.py dist/fwdi dist/fwdi-cli
```
