# fwdi (`fwdi-cli`)

[![PyPI](https://img.shields.io/pypi/v/fwdi.svg)](https://pypi.org/project/fwdi/)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Docs](https://img.shields.io/badge/docs-fwdi.ai%2Fdocs-0C6DFF.svg)](https://fwdi.ai/docs)

Official Python SDK (`ForwardClient` / `AsyncForwardClient`) and unified CLI (`fwdi` / `forward`) for **Forward Intelligence**. Operate Agent Factory, Model Factory, Inference, and Compute from one typed Python client and CLI.

## Install

```bash
# CLI (installs both `fwdi` and `forward` commands)
uv tool install fwdi

# Python SDK library
pip install fwdi
```

Prefer a single native binary with zero Python runtime? Install the Rust CLI via Homebrew (`brew install fwdi-ai/tap/fwdi`).

## 60-Second Quickstart

### 1. Authenticate & run inference

```bash
fwdi auth login --key "$FWDI_API_KEY"
fwdi models list
fwdi inference test --model "$GRID_MODEL_ID" --prompt "Summarize clause 4.2."
fwdi pods availability --kind gpu --capacity spot --available-only
```

### 2. Validate locally at `$0` cloud burn (`fwdi local`)

Test datasets, verifiers, micro-training, guardrails, and sandboxes locally before promoting to remote `test` or `prod`:

```bash
fwdi local dataset validate train.jsonl --task sft
fwdi local eval eval.jsonl --min-score 0.8
fwdi local sandbox create --name dev-sbx --runtime subprocess
```

### 3. Python SDK (`ForwardClient`, `AsyncForwardClient` & `LocalForwardServer`)

```python
from fwdi import ForwardClient, LocalForwardServer

with LocalForwardServer() as srv:
    with ForwardClient(
        base_url=srv.base_url,
        api_key=srv.org_a_owner_key,
        grid_base_url=srv.base_url,
        grid_token=srv.org_a_owner_key,
        org_id=srv.org_a_id,
    ) as client:
        print(client.list_models())
```

### 4. Verify CLI docs parity

```bash
forward qualify docs-parity
```

## Connection & Auth Defaults

- Inference & Agent API: `https://api.fwdi.ai` (`FWDI_BASE_URL`)
- Control Plane API: `https://bff.fwdi.ai` (`FWDI_GRID_URL`)
- Machine Identity / OAuth 2.1: `https://auth.fwdi.ai` (`FWDI_AUTH_URL`)
- Dedicated Cluster OIDC Resource URN: `urn:fwdi:cluster:<id>`
- Credentials: `FWDI_API_KEY` (or scoped service accounts via `FWDI_CLIENT_ID` / `FWDI_CLIENT_SECRET` / keyless OIDC). Legacy `FORWARD_*` aliases remain supported.

## Documentation

| Resource | Link |
| :--- | :--- |
| **Quickstart & Platform Guides** | [fwdi.ai/docs/guides/quickstart](https://fwdi.ai/docs/guides/quickstart) |
| **CLI Reference (45 command groups, 400+ commands)** | [fwdi.ai/docs/cli/overview](https://fwdi.ai/docs/cli/overview) |
| **Python SDK Reference (sync & async)** | [fwdi.ai/docs/sdk/python/overview](https://fwdi.ai/docs/sdk/python/overview) |
| **Interactive API Reference (OpenAPI 3.1)** | [fwdi.ai/docs/api-reference/overview](https://fwdi.ai/docs/api-reference/overview) |
| **Local `$0`-Burn Emulator Guide** | [fwdi.ai/docs/guides/local-emulator](https://fwdi.ai/docs/guides/local-emulator) |
| **Coding Agent Skill & Docs MCP** | [fwdi.ai/skill.md](https://fwdi.ai/skill.md) · `https://fwdi.ai/docs/mcp` |

## License

Apache License 2.0. See [LICENSE](LICENSE).
