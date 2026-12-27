---
title: Forward CLI
navTitle: Forward CLI
description: Install and use the unified fwdi / forward CLI across Inference, Agents, Sandboxes, Environments, Evaluations, Traces, Training, Dedicated Clusters, Elastic Yield, Workspace Servicing, and Qualification.
group: start
order: 25
toc: true
scopeNote: The unified forward CLI rolls out across Forward 2.0 Waves 1 through 3. Account access, enabled model IDs, and training or cluster entitlements are confirmed for your organization in Console or in writing.
---

The `forward` CLI gives developers and coding agents one command-line surface across all four Forward 2.0 pillars: **Model Factory**, **Agents**, **Inference**, and **Compute**. Every command targets `https://api.fwdi.ai/v1` and authenticates against your organization workspace in the [Forward Console](https://console.fwdi.ai).

## Install and authenticate

Install the canonical `fwdi` package as an isolated CLI tool with `uv` (Python 3.11+). It installs both the `fwdi` and `forward` commands. You can also install the equivalent `fwdi-cli` meta-package (which installs `fwdi` and exposes the same `fwdi` and `forward` commands), or add `fwdi` directly as a Python SDK library (`pip install fwdi` / `uv add fwdi`):

```bash
uv tool install fwdi
# Equivalent CLI meta-package alias:
# uv tool install fwdi-cli
fwdi --version
# Alias also installed:
forward --version
```

Authenticate with a scoped organization API key, or export credentials directly in CI and headless shells:

```bash
# Save a scoped local token to ~/.forward/config.json (0600 permissions)
fwdi auth login --key "$FORLEX_API_KEY"
forward auth status
forward doctor

# Non-interactive CI / automation credentials (FORWARD_API_KEY or FORLEX_API_KEY)
export FORLEX_API_KEY="replace-with-your-key"
export FORWARD_API_BASE="https://api.fwdi.ai/v1"

# Inspect enabled scopes and workspace usage
forward capabilities --scorecard
forward usage summary
```

Keep API keys out of repositories and client-side code. Use scoped project keys with explicit spend caps in [Forward Console](https://console.fwdi.ai/keys).

## Discover models and test inference

Never hardcode unverified model IDs. Query your account's enabled catalog first and pin the returned ID in `GRID_MODEL_ID`:

```bash
forward models list
export GRID_MODEL_ID="replace-with-an-enabled-chat-model-id"
```

Run a quick inference smoke test against `https://api.fwdi.ai/v1` using your pinned model ID:

```bash
forward inference test \
  --model "$GRID_MODEL_ID" \
  --prompt "Summarize clause 4.2 and list every statutory reference."
```

You can also inspect whether an enabled model runs first-party on **Forward Hosted** infrastructure or routes through **Forward Gateway**, and verify `x-grid-routed-model` attribution on every response. See [OpenAI compatibility](/docs/openai-compatibility) and [Models](/docs/models) for REST and SDK usage.

## Command reference by pillar

| Command group | Pillar | Primary capabilities | Detailed guide |
| --- | --- | --- | --- |
| `forward login` / `models list` / `inference test` | Inference | Authenticate, list enabled models, test `https://api.fwdi.ai/v1`, inspect hosted vs. gateway plane | [Get started](/docs/get-started) |
| `forward sandbox` / `tunnel` | Compute & Agents | Create, SSH, exec, checkpoint, snapshot, live memory fork, `.sandbox.internal` networks, tunnels | [Forward Sandboxes](/docs/sandboxes) |
| `forward env` / `eval run --hosted` | Model Factory | Author, install, and push `fwdi-verifiers` packages; run Hosted Evaluations and release gates | [Environments & Verifiers](/docs/environments-and-verifiers) |
| `forward traces` | Model Factory & Agents | Inspect redacted `Trace -> Episode -> Run` records and export hard cases into Eval or RL tasksets | [Forward Traces](/docs/traces) |
| `forward volumes` / `train` | Model Factory | Provision persistent volumes, launch Hosted RL/SFT/DPO/CPT runs, and deploy checkpoints or Multi-LoRA | [Training](/docs/training) |
| `forward compute` / `pods` / `yield` | Compute | Launch GPU/CPU Compute Pods (Spot & On-Demand), on-demand multi-XPU allocations, or manage `P0a` idle lending and `Forward Verified` supply | [Elastic Yield & Compute](/docs/elastic-yield) |
| `forward clusters` | Compute | Connect via WorkOS/Google OIDC, run live diagnostics, preflight/install Helm charts, inspect SLA/maintenance, and delegate namespace access | [Get started](/docs/get-started) |
| `forward keys` / `usage` / `policy` / `audit` / `support` | Workspace | Rotate scoped API keys, export decimal-exact UTC usage, diff governance/routing policies, export audit logs, and preview redacted support bundles | [Get started](/docs/get-started) |
| `forward marketplace` / `grants` / `reseller` / `qualify` | Exchange & Governance | Discover listings, preview/confirm authorized server leases, manage AWS IAM grants, operate Mode 2B reseller delegations, and verify release qualification | [Elastic Yield & Compute](/docs/elastic-yield) |

## Sandboxes and tunnels

Launch a tier-free hardware-isolated Linux microVM, open an ephemeral SSH session, branch live memory for parallel rollouts, and expose an authenticated tunnel:

```bash
forward sandbox create python:3.12-slim --cpu 2 --mem 4G --disk 20G --tag agent
forward sandbox ssh sbx_9f2a
forward sandbox ssh sbx_9f2a --allow-cidr 203.0.113.7/32 --print-command
forward sandbox snapshot sbx_9f2a --name step-14
forward sandbox fork sbx_9f2a --with-memory --count 8 --prefix rollout
forward sandbox network create eval-net --rule "tag:agent->tag:db@5432"
forward tunnel start --sandbox sbx_9f2a --port 8000 --auth org
```

See [Forward Sandboxes](/docs/sandboxes) for Envoy L7 `ext_proc` secret injection, per-second billing rules, and one-click upgrade to Dedicated Agent Compute.

## Environments, evaluations, and traces

Package an environment with `fwdi-verifiers`, run a 3-seed Hosted Evaluation with `$0` sandbox compute when targeting Forward Inference, and turn low-reward production runs into new tasks:

```bash
# Push a private environment bundle (wheel + pinned OCI digest)
forward env push ./contract-citation-verifier --visibility private

# Run a hosted evaluation against an enabled Forward Inference model
forward eval run org/contract-citation-verifier@v1.2.0 \
  --model "$GRID_MODEL_ID" \
  --seeds 3 \
  --concurrency 64 \
  --hosted --follow

# Export low-reward or HITL-corrected traces as a versioned taskset
forward traces list --source agentic_os --limit 25
forward traces export-env --filter "reward<0.5" --out ./hard-cases
```

See [Environments & Verifiers](/docs/environments-and-verifiers) and [Forward Traces](/docs/traces) for governance hashes, anti-reward-hacking controls, and `POST /v1/evaluations`.

## Persistent volumes and Model Factory training

Create a persistent volume on Forward's four-tier AI storage (`Zonal Rapid` with `$0` fixed floor through Managed Lustre), start a hosted training run billed per GPU-second from `READY`, and deploy an accepted artifact:

```bash
fwdi volumes create --name legal-rl-v2 --size-gib 200 --tier zonal_rapid
# Specify outputUri in configs/rl.toml (hosted training attaches object storage URIs directly)
fwdi train submit configs/rl.toml
fwdi train status run_84ab
fwdi train deploy run_84ab --step 200 --mode multi_lora
```

Training access is enabled by invitation and confirmed per account. See [Training](/docs/training) and [Agent RL](/docs/agent-rl) for method selection and release gates.

## On-demand compute and Elastic Yield

Inspect live multi-XPU availability, launch on-demand pods with attached volumes, or inspect Elastic Yield opt-in lending and `Forward Verified` certification status:

```bash
# Forward Compute Pods (GPU & CPU Spot / On-Demand containers, distinct from Sandboxes)
fwdi pods availability --kind gpu --capacity spot --available-only
fwdi pods create --name vllm-spot-01 --image vllm/vllm-openai:v0.8.4 --kind gpu --sku l4 --gpu-count 1 --capacity spot --interruption-policy terminate --max-price 0.60 --port 8000:http:org --port 5432:tcp:203.0.113.7/32 --volume vol_01:/data --ssh --ssh-allow-cidr 203.0.113.7/32
fwdi pods create --name worker-cpu-01 --image python:3.12-slim --kind cpu --vcpus 4 --memory-gib 16 --arch arm64 --capacity spot --env WORKERS=4 --command "python -m http.server 8000" --port 8000:http:org
fwdi pods list --kind gpu
fwdi pods get cpod_01
fwdi pods exec cpod_01 -- nvidia-smi
fwdi pods ssh cpod_01 --allow-cidr 203.0.113.7/32 --print-command
fwdi pods ports cpod_01
fwdi pods delete cpod_01
fwdi compute pods list

forward compute list --gpu H200_141GB
forward compute launch --name h200-run-01 --gpu H200_141GB --count 8 --ssh

# Connect to a Dedicated AI Cluster via SSO/OIDC kubeconfig (no Tailscale required)
forward clusters list
forward clusters connect clu_dedicated_01 --merge-kubeconfig
forward clusters doctor clu_dedicated_01 --live
forward clusters helm check rendered.yaml --cluster clu_dedicated_01 --suggest-values --namespace workloads
forward clusters addons list --cluster clu_dedicated_01
forward clusters addons preview kuberay --cluster clu_dedicated_01
forward clusters addons enable tailscale-operator --cluster clu_dedicated_01 --follow
forward clusters health clu_dedicated_01
forward clusters sla clu_dedicated_01
forward clusters maintenance list clu_dedicated_01
forward clusters access invite clu_dedicated_01 --subject dev@customer.example --namespace workloads --role developer --dry-run
forward clusters access invite clu_dedicated_01 --subject dev@customer.example --namespace workloads --role developer
forward clusters access list clu_dedicated_01
forward clusters access revoke clu_dedicated_01 del_0123456789abcdef

# Inspect opt-in P0a Elastic Yield lending credits, eligibility diff, or Mode 2 partner certification
forward yield status --cluster clu_dedicated_01
forward yield diff clu_dedicated_01 --enable --lending-limit 4 --floor-rate 2.25
forward yield cert-report --pool pool_partner_01
```

Sovereign `P0b` enclaves enforce `LendingLimit = 0` and reject Elastic Yield opt-in with `HTTP 422`. See [Elastic Yield & Compute](/docs/elastic-yield) for reclamation SLAs, 4-Gate certification, and Lago credit reconciliation.

## Workspace servicing, marketplace, and qualification

Rotate scoped API keys safely (`create -> verify -> revoke`), export decimal-exact UTC usage, inspect public service health, preview redacted support bundles, and validate CLI documentation parity:

```bash
# Scoped API key rotation (writes one-time secret to a 0600 file; never revokes on failed verification)
forward keys list
forward keys rotate "$OLD_KEY_ID" --name ci-rotated --purpose inference --secret-out ~/.forward/ci-key.json

# Authoritative quota, per-run receipts, decimal-exact UTC usage export, policies, audit, and support bundles
forward usage quota
forward usage export --from 2026-12-01T00:00:00Z --to 2026-12-15T00:00:00Z
forward policy governance get
forward audit export --export-format jsonl
forward status
forward support bundle --request-id "$REQUEST_ID"
forward support create --subject "Inference timeout" --message "Observed 504 on batch job" --request-id "$REQUEST_ID" --preview
forward support create --subject "Inference timeout" --message "Observed 504 on batch job" --request-id "$REQUEST_ID" --confirm
forward support list
forward support get "$SUPPORT_REQUEST_ID"

# Authorized Exchange listings, preview-first server leases, external AWS grants, and Mode 2B reseller allocations
forward marketplace listings
forward marketplace lease "$SERVER_UNIT_ID" --gpu-slices 2 --preview
forward grants aws get "$AWS_CONNECTION_ID"
forward reseller allocations list

# Release qualification scorecard and executable docs parity gate
forward qualify docs-parity
```

## Agent Factory, Reimaginer, and 3D Vector Maps

Operate Forward Architect, Agent Studio, Reimaginer (RADAR), template installations & Dual-Approval Rules of Engagement (RoE), hosted apps, and 3D Vector Maps end to end:

```bash
# Forward Architect & Agent Studio
forward architect workspace
forward architect plan --prompt "Automate AP invoice triage"
forward architect build --prompt "Automate AP invoice triage"
forward architect insights
forward studio workspace
forward studio connectors list
forward studio flows generate --prompt "Triage support escalations"
forward studio flows save --file flow.json
forward studio flows validate --file flow.json
forward studio simulations run --target-id "$FLOW_ID" --target-name "Triage Flow"
forward studio simulations harden "$SIM_RUN_ID"
forward studio flows publish "$FLOW_ID" --simulation-run-id "$SIM_RUN_ID" --release-notes "v1.0"
forward studio guardrails set --name enterprise_default_policy
forward studio guardrails test --text "Contact alice@example.com"

# Forward Reimaginer (RADAR engagements & stage sign-offs)
forward reimaginer workspace
forward reimaginer engagements create --process-name "Invoice Reconciliation" --department Finance --system sap
forward reimaginer engagements sign-off "$ENGAGEMENT_ID" --stage research --signer "VP Finance"
forward reimaginer workbench "$ENGAGEMENT_ID"
forward reimaginer dual-sod-sign-off "$ENGAGEMENT_ID" --stage deploy --business-owner "vp-finance@example.com" --security-approver "ciso@example.com" --callback-channel slack
forward reimaginer shadow-calibration "$ENGAGEMENT_ID" --shadow-days 7 --replayed-cases 100 --agreement-rate 0.96 --accepted-outcomes 96 --total-cost-usd 12.50 --clusters-file clusters.json
forward reimaginer skill-patches approve "$ENGAGEMENT_ID" "$CLUSTER_ID" --confirm

# Templates, Installations, RoE, Hosted Apps & 3D Vector Maps
forward templates get "$TEMPLATE_ID"
forward templates instantiate "$TEMPLATE_ID" --delivery-mode hosted_app
forward templates installations list
forward templates installations upgrade "$INSTALL_ID" --target-version 1.1.0
forward templates installations rollback "$INSTALL_ID" --reason regression
forward templates roe request --installation-id "$INSTALL_ID" --file roe.json
forward templates roe attest --installation-id "$INSTALL_ID" --file roe.json
forward templates roe audit-receipts "$ATTESTATION_ID"
forward apps create --slug triage-bot --name "Triage Bot"
forward apps run triage-bot --prompt "Investigate alert" --require-approval
forward apps channels list triage-bot
forward apps channels set triage-bot --type cron
forward apps channels cron-toggle triage-bot --pause
forward apps embed get triage-bot
forward apps mcp triage-bot --method tools/list
forward agent traces list
forward agent traces correct "$TRACE_ID" --critique "Keep summary concise" --expected "1 sentence"
forward agent corrections promote "$CORRECTION_ID"
forward vector-maps jobs create --scope vault_chunks --method pca
forward vector-maps points "$MAP_ID" --format json
forward vector-maps query "$MAP_ID" --query "indemnity cap"

# Model Factory Auto-Training, Artifacts & Trace Rollouts
forward train dataset-imports upload-endpoint --filename train.jsonl --kind sft
forward train dataset-imports preview --spec-file import_spec.json
forward train dataset-imports create --spec-file import_spec.json
forward train dataset-imports preview-get "$IMPORT_ID"
forward train dataset-imports evidence "$IMPORT_ID" --name train.jsonl --limit 25
forward train dataset-imports review "$IMPORT_ID" --row-id row_1 --note "Verified OCR extraction"
forward train dataset-imports get "$IMPORT_ID"
forward train dataset-generations create --spec-file gen_spec.json
forward train dataset-generations get "$GEN_ID"
forward train dataset-generations decide "$GEN_ID" --draft-sha256 "$DRAFT_SHA" --decisions-file decisions.json
forward train datasets policy-get "$DATASET_ID"
forward train datasets policy-set "$DATASET_ID" --spec-file policy.json
forward train datasets card "$DATASET_ID"
forward train datasets upload-endpoint --filename train.jsonl --kind sft
forward train datasets complete-upload "$DATASET_ID" --spec-file complete.json
forward train datasets render-samples "$DATASET_ID" --limit 5
forward train generation-runs create --spec-file grun_spec.json
forward train generation-runs get "$GRUN_ID"
forward train generation-runs control "$GRUN_ID" --expected-revision 1 --action approve
forward train generation-runs publish "$GRUN_ID"
forward train auto preview --spec-file auto_spec.json
forward train auto plans-create --spec-file auto_spec.json
forward train auto plans-get "$AUTO_PLAN_ID"
forward train auto plans-approve "$AUTO_PLAN_ID" --notes "Approved for test"
forward train auto plans-submit "$AUTO_PLAN_ID"
forward train auto trials-list "$AUTO_PLAN_ID"
forward train auto trials-control "$AUTO_PLAN_ID" "$JOB_ID" --action pause --expected-version "$TRIAL_VER"
forward train artifacts list
forward train artifacts get "$ARTIFACT_ID"
forward train artifacts promote "$ARTIFACT_ID" --target-profile prod-lora
forward train promote-adapter --spec-file adapter_spec.json
forward train activation-requests get "$ACTIVATION_ID"
forward train scoreboard "$JOB_ID"
forward train reward-curve "$JOB_ID"
forward train async-rl step --spec-file async_rl_step.json
forward traces export-rollouts --source inference --target-dataset rl-rollouts-v1

# Dedicated Cluster Lifecycle, Day-2 Maintenance & Validation Runs
forward clusters create --name prod-b200 --gpu b200 --gpus 8 --term-months 12 --region us-central1
forward clusters storage availability --region us-central1 --gpu b200
forward clusters storage update "$CLUSTER_ID" --storage-tier rapid_zonal_elastic --rapid-cache-enabled true
forward clusters storage lustre-resize "$CLUSTER_ID" --capacity-gib 10240 --tier-mbps 250
forward clusters firewall update "$CLUSTER_ID" --cidr 198.51.100.0/24
forward clusters upgrade paths "$CLUSTER_ID" --track lts
forward clusters upgrade trigger "$CLUSTER_ID" --track lts --confirm
forward clusters upgrade status "$CLUSTER_ID" "$UPGRADE_OP_ID"
forward clusters upgrade rollback "$CLUSTER_ID" "$UPGRADE_ID"
forward clusters upgrade converge-gpu-nodes "$CLUSTER_ID" --disruption-mode checkpoint_gated_maintenance_window --confirm
forward clusters hardware-faults "$CLUSTER_ID"
forward clusters approve-drain "$CLUSTER_ID" "$INCIDENT_ID" --boot-id "$BOOT_ID" --reason "Maintenance window approved"
forward clusters remediation-policy "$CLUSTER_ID" --mode notify_only
forward clusters ssh-keys set "$CLUSTER_ID" --key "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIExampleKey ops@example.com"
forward clusters ssh-keys add "$CLUSTER_ID" --key "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIExampleKey ops@example.com"
forward clusters node-access update "$CLUSTER_ID" --remote-access true --cidr 198.51.100.0/24
forward clusters node-access reimage-complete "$CLUSTER_ID" --workflow-id wf_reimage_01 --hardware-erase-file erase.json
forward clusters private-links list "$CLUSTER_ID"
forward clusters private-links create "$CLUSTER_ID" --type aws_privatelink --account-id 123456789012 --vpc vpc-0123456789abcdef0
forward clusters private-links verify "$CLUSTER_ID" "$LINK_ID"
forward clusters private-links delete "$CLUSTER_ID" "$LINK_ID"
forward clusters s3-mounts list "$CLUSTER_ID"
forward clusters s3-mounts create "$CLUSTER_ID" --name datasets --bucket example-training-data --provider aws_s3
forward clusters s3-mounts verify "$CLUSTER_ID" "$MOUNT_ID"
forward clusters s3-mounts delete "$CLUSTER_ID" "$MOUNT_ID"
forward clusters compute-nodes update "$CLUSTER_ID" --cpu-nodes 4 --capacity-type spot --confirm
# Note: lustre-resize, swap-generation, self-heal, and s3-mounts/private-links create|verify are TEST-gated (HTTP 501 in prod).
forward clusters self-heal "$CLUSTER_ID" --fault-trigger DCGM_FI_DEV_XID_ERRORS=79 --confirm
forward clusters sla-reconcile "$CLUSTER_ID" --environment test
forward clusters remittance submit "$CLUSTER_ID" --wire-ref FEDWIRE-20261222-0001
forward clusters grafana get "$CLUSTER_ID"
forward clusters grafana set "$CLUSTER_ID" --public true
forward clusters swap-generation "$CLUSTER_ID" --target-accelerator b200 --target-xpus 8 --confirm
forward clusters manifests "$CLUSTER_ID"
forward clusters delete "$CLUSTER_ID" --confirm
forward clusters validation list "$CLUSTER_ID"
forward clusters validation create "$CLUSTER_ID" --customer-reference REF-001
forward clusters validation get "$CLUSTER_ID" "$VAL_RUN_ID"
forward clusters validation export "$CLUSTER_ID" "$VAL_RUN_ID" --format json
forward clusters validation artifact-download "$CLUSTER_ID" "$VAL_RUN_ID" "$VAL_ARTIFACT_ID" --out summary.json
forward clusters validation handoff "$CLUSTER_ID" "$VAL_RUN_ID" --action acknowledge --package-sha256 "$PKG_SHA"
forward clusters validation customer-acceptance "$CLUSTER_ID" "$VAL_RUN_ID" --metadata-file meta.json --artifact report.json=report.json
forward clusters validation cancel "$CLUSTER_ID" "$VAL_RUN_ID"
```

## Local small-test and remote-parity emulator

Run `$0`-burn local tests across Model Factory, Agent Factory, Reimaginer, and Compute using identical schemas and receipts before promoting to remote `test` or `prod`:

```bash
forward local server --port 8787
forward local dataset validate train.jsonl --task sft
forward local env verify my_verifier.py --episodes 3
forward local train --model open/qwen3.8-flash --method lora --steps 3
forward local eval eval.jsonl --min-score 0.8
forward local flow run flow.json --prompt "Post invoice 101" --hitl auto-approve
forward local guardrails test --text "Contact alice@example.com"
forward local roe-check roe.json --target-host api.staging.example --target-cidr 198.51.100.0/26
forward local reimaginer shadow --baseline baseline.jsonl --candidate candidate.jsonl
forward local sandbox create --name dev-sbx --runtime subprocess
forward local sandbox exec "$LOCAL_SBX_ID" -- echo ready
forward local sandbox snapshot "$LOCAL_SBX_ID" --name snap1
forward local sandbox delete "$LOCAL_SBX_ID"
forward local runs list
forward local promote "$LOCAL_RUN_ID" --target test
```

## Environment variables and troubleshooting

| Variable | Purpose |
| --- | --- |
| `FORLEX_API_KEY` | Scoped bearer API key for `https://api.fwdi.ai/v1` |
| `GRID_MODEL_ID` | Pinned enabled model ID returned by `GET /v1/models` or `forward models list` |
| `FORWARD_API_BASE` | Override API base URL (defaults to `https://api.fwdi.ai/v1`) |
| `FORWARD_ORG_ID` | Explicit organization context when a user belongs to multiple workspaces |

If a serverless model lane is cold, `POST /v1/chat/completions` may return HTTP `503` with a `Retry-After` header. `forward inference test` surfaces the status code and retry interval; production clients should implement bounded retry logic as documented in [Errors and cold start](/docs/errors).
