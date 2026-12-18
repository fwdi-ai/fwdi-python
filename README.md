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

### Connection settings in 0.5.4

`ForwardClient`, `AsyncForwardClient` and the training service clients now default
to `https://api.fwdi.ai`. Control-plane operations use `https://bff.fwdi.ai`.
For a local server, pass `base_url="http://127.0.0.1:8080"` explicitly.

The SDK and CLI accept `FWDI_BASE_URL`, `FWDI_API_KEY` and `FWDI_ORG_ID`.
`FORWARD_BASE_URL` / `FORWARD_API_BASE`, `FORWARD_API_KEY` / `FORLEX_API_KEY`
and `FORWARD_ORG_ID` remain supported. A separate `FWDI_GRID_TOKEN` can
authenticate control-plane requests. Explicit arguments override the environment;
an empty `api_key` disables implicit API authentication. No development key is sent.

### Hosted training limits

For prepaid training, set an explicit GPU SKU, count and maximum runtime in the
job spec. For example, these fields request at most six GPU-hours:

```toml
gpuType = "h100"
gpuCount = 2
maxRuntimeSeconds = 10800
```

Use the same fields in `ForwardClient.submit_training_job` under `spec`.
The CLI accepts these fields either at the top level or in `[spec]` and rejects
conflicting settings before submitting the job. The status polling `--timeout`
only limits how long the client waits.

## Release verification

From 0.5.5, `forward qualify docs-parity` checks the public guide, README and
recipes bundled with the installed SDK. It parses the examples without running
them. Pass `--docs PATH` to check your own files instead.

The publishing workflow installs the release wheels in a fresh environment, checks
the CLI examples and verifies the TEST gateway and five read-only Model Factory
routes before uploading. The `sdk-live-test` GitHub environment needs a scoped
`FWDI_TEST_GRID_TOKEN` and its `FWDI_TEST_ORG_ID` for a TEST organization. Limit
that environment to accepted `test` and `main` branches and `pypi-v*` release tags.
Pull requests and build-only dry runs do not receive those credentials. A real
upload fails if the TEST credentials, catalog or API contract are unavailable.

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

# Suggest Plane 2B values overrides, preview managed add-ons, inspect SLA/maintenance, and delegate namespace access
forward clusters helm check rendered.yaml --cluster "$CLUSTER_ID" --suggest-values --namespace workloads
forward clusters addons list --cluster "$CLUSTER_ID"
forward clusters addons preview kuberay --cluster "$CLUSTER_ID"
forward clusters addons enable tailscale-operator --cluster "$CLUSTER_ID" --follow
forward clusters health "$CLUSTER_ID"
forward clusters sla "$CLUSTER_ID"
forward clusters maintenance list "$CLUSTER_ID"
forward clusters access invite "$CLUSTER_ID" --subject dev@customer.example --namespace workloads --role developer --dry-run
forward clusters access invite "$CLUSTER_ID" --subject dev@customer.example --namespace workloads --role developer
forward clusters access list "$CLUSTER_ID"
forward clusters access revoke "$CLUSTER_ID" "$DELEGATION_ID"
```

## Quickstart — Workspace Servicing, Marketplace, Reseller & Qualification

```bash
# Scoped API key rotation (create -> verify -> revoke old) & decimal-exact UTC usage export
forward keys list
forward keys rotate "$OLD_KEY_ID" --name ci-rotated --purpose inference --secret-out ~/.forward/ci-key.json
forward usage quota
forward usage export --from 2026-12-01T00:00:00Z --to 2026-12-15T00:00:00Z
forward policy governance get
forward audit export --export-format jsonl
forward status
forward support bundle --request-id "$REQUEST_ID"

# Elastic Yield diff, Marketplace, External AWS Grants & Mode 2B Reseller delegation
forward yield diff "$CLUSTER_ID" --enable --lending-limit 4 --floor-rate 2.25
forward marketplace listings
forward marketplace lease "$SERVER_UNIT_ID" --gpu-slices 2 --preview
forward grants aws get "$AWS_CONNECTION_ID"
forward reseller allocations list

# Release qualification scorecard & executable docs parity gate
forward qualify docs-parity
```

## Quickstart — Inference, Agents, Model Factory & Compute

```bash
fwdi auth login --key "$FORLEX_API_KEY"
fwdi models list
fwdi inference test --model "$GRID_MODEL_ID" --prompt "Summarize clause 4.2."
fwdi env install forward/enterprise-bench@1.0.0
fwdi eval run --env forward/enterprise-bench --model "$GRID_MODEL_ID" --seeds 3
fwdi compute launch --name h100-dev --sku h100 --gpus 2
```

### Run a command in a sandbox

Omit the image to use your region's configured runtime. Check the status of the
sandbox you created, even if other sandboxes are already running.

```bash
fwdi sandbox create --name eval-worker --vcpus 2 --memory-gib 4
fwdi sandbox list
```

Set `SANDBOX_ID` to the ID returned by `create`. Once its status is `running`,
run a command and release the sandbox:

```bash
fwdi sandbox exec "$SANDBOX_ID" -- echo ready
fwdi sandbox terminate "$SANDBOX_ID"
```

The [CI recipe](https://github.com/fwdi-ai/fwdi-python/blob/main/recipes/04_sandbox_exec_cleanup.sh) waits for that ID and runs
cleanup even if the command fails. It defaults to `pytest -q`; pass an approved
image and command as its two arguments to override them. Set `FWDI_SANDBOX_SNAPSHOT=1`
only on runtimes with snapshot support.

## Python SDK

```python
from fwdi import ForwardClient

with ForwardClient(base_url="https://api.fwdi.ai", api_key="fwk_...") as client:
    models = client.list_models()
    print(models)
```

## License

Apache License 2.0. See [LICENSE](LICENSE).
