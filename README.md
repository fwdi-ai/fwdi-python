# fwdi (`fwdi-cli`)

Official Python SDK and unified command-line interface (`fwdi` / `forward`) for **Forward Intelligence** (`https://fwdi.ai`).

Operate all four Forward 2.0 pillars—**Model Factory**, **Agents**, **Inference**, and **Compute / Dedicated AI Clusters**—from one CLI and typed Python client.

## Install

```bash
uv tool install fwdi
# Equivalent CLI meta-package (also installs `fwdi` and `forward` commands):
uv tool install fwdi-cli

fwdi --version
forward --version
```

Or install as a Python library:

```bash
pip install fwdi
```

## Quickstart — Dedicated AI Clusters (Day-2 Kubernetes & Helm)

```bash
# Connect via included FWDI Connect WorkOS SSO (standard L0 clusters)
forward clusters connect <cluster-id> --merge-kubeconfig

# Connect to a Google Workspace OIDC private cluster with automatic `infra-admin` impersonation
# (stock `kubectl` and `helm` then work with zero `--as=infra-admin` flags)
forward clusters connect clu-private-demo \
  --auth-mode google_oidc \
  --api-server https://127.0.0.1:16443 \
  --oidc-client-id "$GOOGLE_OIDC_CLIENT_ID" \
  --impersonate-user infra-admin \
  --bastion 203.0.113.10 --bastion-user cluster-access --api-vip 10.0.0.10 \
  --merge-kubeconfig
forward clusters auth-oidc clu-private-demo
forward clusters tunnel start clu-private-demo

# Run live 11-check diagnostics (DNS, TCP, TLS, token expiry countdown, API, RBAC can-i, identity)
forward clusters doctor clu-private-demo --local-only

# Preflight & safely install official Helm charts (audited built-in post-renderer, preserves stock Helm history)
forward clusters helm install tailscale-operator tailscale/tailscale-operator \
  --version 1.106.5 -n tailscale \
  --set apiServerProxyConfig.mode=false \
  --set apiServerProxyConfig.allowImpersonation=false \
  --adapt tailscale-operator --wait

# Explain any `forward-private-node-*` Kubernetes/Helm error in plain English
forward clusters explain 'ValidatingAdmissionPolicy "forward-private-node-clusterrole-guard" denied request'
```

## Quickstart — Inference, Agents, Model Factory & Compute

```bash
fwdi auth login --key "$FORLEX_API_KEY"
fwdi models list
fwdi inference test --model "$GRID_MODEL_ID" --prompt "Summarize clause 4.2."
fwdi sandbox create --name eval-worker --vcpus 2 --memory-gib 4
fwdi env install forward/enterprise-bench@1.0.0
fwdi eval run --env forward/enterprise-bench --model "$GRID_MODEL_ID" --seeds 3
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
