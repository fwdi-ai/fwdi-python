# fwdi

Official Python SDK and unified command-line interface (`fwdi` / `forward`) for **Forward Intelligence** (`https://fwdi.ai`).

Operate all four Forward 2.0 pillars—**Model Factory**, **Agents**, **Inference**, and **Compute**—from one CLI and typed Python client targeting `https://api.fwdi.ai/v1`.

## Install

```bash
uv tool install fwdi
fwdi --version
# Also provides the `forward` alias:
forward --version
```

Or install as a Python library:

```bash
pip install fwdi
```

## Quickstart

```bash
# Authenticate with a scoped workspace API key
fwdi login --key "$FORLEX_API_KEY"

# Inspect Forward Hosted vs. Forward Gateway models
fwdi models list
fwdi models list --hosting forward_hosted

# Run a quick inference probe
fwdi inference test --model "$GRID_MODEL_ID" --prompt "Summarize clause 4.2."

# Manage Sandboxes, Environments, Hosted Evals, Traces, Volumes, Training, Compute & Elastic Yield
fwdi sandbox create --name eval-worker --vcpus 2 --memory-gib 4
fwdi env install forward/enterprise-bench@1.0.0
fwdi eval run --env forward/enterprise-bench --model "$GRID_MODEL_ID" --seeds 3
fwdi traces export-env --max-reward 0.5 --out ./hard-cases
fwdi compute launch --name h100-dev --sku h100 --gpus 2
```

## Python SDK

```python
from fwdi import ForwardClient

with ForwardClient(base_url="https://api.fwdi.ai", api_key="fwk_...") as client:
    models = client.list_models()
    print(models)
```

## License

Apache License 2.0. See [LICENSE](LICENSE).
