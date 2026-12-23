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

### Agent Factory, Reimaginer & 3D Vector Maps

Operate Forward Architect, Agent Studio, Reimaginer (RADAR), template installations & Rules of Engagement (RoE), hosted apps, and 3D Vector Maps directly from `fwdi` / `forward`:

```bash
# Forward Architect & Agent Studio
fwdi architect workspace
fwdi architect plan --prompt "Automate AP invoice triage with CFO approval"
fwdi studio workspace
fwdi studio flows generate --prompt "Triage support escalations with guardrails"
fwdi studio simulations run --target-id "$FLOW_ID" --target-name "Triage Flow"
fwdi studio flows publish "$FLOW_ID" --simulation-run-id "$SIM_RUN_ID" --release-notes "v1.0"
fwdi studio guardrails test --text "Contact alice@example.com"

# Forward Reimaginer (RADAR FDE engagements & stage sign-offs)
fwdi reimaginer workspace
fwdi reimaginer engagements create --process-name "Invoice Reconciliation" --department Finance --system sap
fwdi reimaginer engagements sign-off "$ENGAGEMENT_ID" --stage research --signer "VP Finance"
fwdi reimaginer workbench "$ENGAGEMENT_ID"
fwdi reimaginer dual-sod-sign-off "$ENGAGEMENT_ID" --stage deploy --business-owner "vp-finance@example.com" --security-approver "ciso@example.com" --callback-channel slack
fwdi reimaginer shadow-calibration "$ENGAGEMENT_ID" --shadow-days 7 --replayed-cases 100 --agreement-rate 0.96 --accepted-outcomes 96 --total-cost-usd 12.50 --clusters-file clusters.json
fwdi reimaginer skill-patches approve "$ENGAGEMENT_ID" "$CLUSTER_ID" --confirm

# Templates, Installations, Rules of Engagement (RoE), Hosted Apps & Vector Maps
fwdi templates installations list
fwdi templates roe request --installation-id "$INSTALL_ID" --file roe.json
fwdi templates roe attest --installation-id "$INSTALL_ID" --file roe.json
fwdi apps run "$APP_SLUG" --prompt "Investigate anomaly" --require-approval
fwdi apps channels list "$APP_SLUG"
fwdi agent traces list
fwdi vector-maps jobs create --scope vault_chunks --method pca
fwdi vector-maps query "$MAP_ID" --query "indemnity cap"

# Model Factory Auto-Training, Artifacts & Compute Validation/Lifecycle
fwdi train dataset-imports preview --spec-file import_spec.json
fwdi train auto preview --spec-file auto_spec.json
fwdi train artifacts list
fwdi train scoreboard "$JOB_ID"
fwdi traces export-rollouts --source inference --target-dataset rl-rollouts-v1
fwdi clusters create --name dedicated-b200 --gpu b200 --gpus 8 --term-months 12
fwdi clusters storage availability --region us-central1 --gpu b200
fwdi clusters storage update "$CLUSTER_ID" --storage-tier rapid_zonal_elastic
fwdi clusters storage lustre-resize "$CLUSTER_ID" --capacity-gib 10240 --tier-mbps 250
fwdi clusters firewall update "$CLUSTER_ID" --cidr 198.51.100.0/24
fwdi clusters upgrade paths "$CLUSTER_ID" --track lts
fwdi clusters upgrade converge-gpu-nodes "$CLUSTER_ID" --disruption-mode checkpoint_gated_maintenance_window --confirm
fwdi clusters validation list "$CLUSTER_ID"
fwdi clusters hardware-faults "$CLUSTER_ID"
fwdi clusters approve-drain "$CLUSTER_ID" "$INCIDENT_ID" --boot-id "$BOOT_ID" --reason "Maintenance window approved"
fwdi clusters remediation-policy "$CLUSTER_ID" --mode notify_only
fwdi clusters ssh-keys add "$CLUSTER_ID" --key "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIExampleKey ops@example.com"
fwdi clusters node-access update "$CLUSTER_ID" --remote-access true --cidr 198.51.100.0/24
fwdi clusters private-links list "$CLUSTER_ID"
fwdi clusters private-links create "$CLUSTER_ID" --type aws_privatelink --account-id 123456789012 --vpc vpc-0123456789abcdef0
fwdi clusters s3-mounts list "$CLUSTER_ID"
fwdi clusters s3-mounts create "$CLUSTER_ID" --name datasets --bucket example-training-data --provider aws_s3
fwdi clusters compute-nodes update "$CLUSTER_ID" --cpu-nodes 4 --capacity-type spot --confirm
# Note: lustre-resize, swap-generation, self-heal, and s3-mounts/private-links create|verify are TEST-gated (HTTP 501 in prod).
fwdi clusters self-heal "$CLUSTER_ID" --fault-trigger DCGM_FI_DEV_XID_ERRORS=79 --confirm
fwdi clusters sla-reconcile "$CLUSTER_ID" --environment test
fwdi clusters remittance submit "$CLUSTER_ID" --wire-ref FEDWIRE-20261222-0001
fwdi clusters grafana get "$CLUSTER_ID"
fwdi clusters grafana set "$CLUSTER_ID" --public true
fwdi clusters audit-logs status "$CLUSTER_ID"
fwdi clusters audit-logs enable "$CLUSTER_ID" --profile cis_default
fwdi clusters audit-logs oidc-identity "$CLUSTER_ID" --jwks-out ./cluster-jwks.json
fwdi clusters audit-logs sinks create "$CLUSTER_ID" --name gcs-audit --type gcs --bucket example-audit-logs --auth-mode per_cluster_gsa
fwdi clusters audit-logs sinks list "$CLUSTER_ID"
fwdi clusters audit-logs events "$CLUSTER_ID" --verb create --limit 25
fwdi clusters swap-generation "$CLUSTER_ID" --target-accelerator b200 --target-xpus 8 --confirm
fwdi clusters manifests "$CLUSTER_ID"
fwdi clusters delete "$CLUSTER_ID" --confirm
```

### Local small-test & remote-parity emulator (`$0` cloud burn)

Test datasets, verifiers, micro-training, Studio flows, guardrails, RoE scopes, Reimaginer shadow diffs, and sandboxes locally — or start the in-process multi-tenant mock server (`fwdi.testing.LocalForwardServer`) — before promoting to remote `test` or `prod`:

```bash
fwdi local server --port 8787
fwdi local dataset validate train.jsonl --task sft
fwdi local env verify my_verifier.py --episodes 3
fwdi local train --model open/qwen3.8-flash --method lora --steps 3
fwdi local eval eval.jsonl --min-score 0.8
fwdi local flow run flow.json --prompt "Post invoice 101" --hitl auto-approve
fwdi local guardrails test --text "Contact alice@example.com"
fwdi local roe-check roe.json --target-host api.staging.example --target-cidr 198.51.100.0/26
fwdi local reimaginer shadow --baseline baseline.jsonl --candidate candidate.jsonl
fwdi local sandbox create --name dev-sbx --runtime subprocess
fwdi local sandbox exec "$LOCAL_SBX_ID" -- echo ready
fwdi local runs list
fwdi local promote "$LOCAL_RUN_ID" --target test
```

## Python SDK

```python
from fwdi import ForwardClient, LocalForwardServer

with LocalForwardServer() as srv:
    with ForwardClient(base_url=srv.base_url, api_key=srv.org_a_owner_key, grid_base_url=srv.base_url, grid_token=srv.org_a_owner_key, org_id=srv.org_a_id) as client:
        print(client.list_models())
```

## License

Apache License 2.0. See [LICENSE](LICENSE).
