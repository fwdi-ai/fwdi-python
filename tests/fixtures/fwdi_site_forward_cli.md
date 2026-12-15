---
title: Forward CLI
navTitle: Forward CLI
description: Install and use the unified forward command-line interface across Inference, Sandboxes, Environments, Hosted Evaluations, Traces, Volumes, Training, Compute, and Elastic Yield.
group: start
order: 25
toc: true
scopeNote: The unified forward CLI rolls out across Forward 2.0 Waves 1 through 3. Account access, enabled model IDs, and training or cluster entitlements are confirmed for your organization in Console or in writing.
---

The `forward` CLI gives developers and coding agents one command-line surface across all four Forward 2.0 pillars: **Model Factory**, **Agents**, **Inference**, and **Compute**. Every command targets `https://api.fwdi.ai/v1` and authenticates against your organization workspace in the [Forward Console](https://console.fwdi.ai).

## Install and authenticate

Install `fwdi` as an isolated tool with `uv` (Python 3.11+). The package installs both the `fwdi` and `forward` commands:

```bash
uv tool install fwdi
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
| `forward compute` / `yield` | Compute | Launch 1 to 256 on-demand GPUs/TPUs, manage `P0a` idle lending, or certify `Forward Verified` supply | [Elastic Yield & Compute](/docs/elastic-yield) |

## Sandboxes and tunnels

Launch a tier-free hardware-isolated Linux microVM, open an ephemeral SSH session, branch live memory for parallel rollouts, and expose an authenticated tunnel:

```bash
forward sandbox create python:3.12-slim --cpu 2 --mem 4G --disk 20G --tag agent
forward sandbox ssh sbx_9f2a
forward sandbox snapshot sbx_9f2a --name step-14
forward sandbox fork sbx_9f2a --with-memory --count 8 --prefix rollout
forward sandbox network create eval-net --rule "tag:agent->tag:db@5432"
forward tunnel start --sandbox sbx_9f2a --port 8000 --auth org
```

See [Forward Sandboxes](/docs/sandboxes) for OpenShell L7 secret injection, per-second billing rules, and one-click upgrade to Dedicated OpenShell.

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
forward traces list --source agentic-os --limit 25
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
forward compute list --gpu H200_141GB
forward compute launch --name h200-run-01 --gpu H200_141GB --count 8 --ssh

# Connect to a Dedicated AI Cluster via SSO/OIDC kubeconfig (no Tailscale required)
forward clusters list
forward clusters connect clu_dedicated_01

# Inspect opt-in P0a Elastic Yield lending credits or Mode 2 partner certification
forward yield status --cluster clu_dedicated_01
forward yield cert-report --pool pool_partner_01
```

Sovereign `P0b` enclaves enforce `LendingLimit = 0` and reject Elastic Yield opt-in with `HTTP 422`. See [Elastic Yield & Compute](/docs/elastic-yield) for reclamation SLAs, 4-Gate certification, and Lago credit reconciliation.

## Environment variables and troubleshooting

| Variable | Purpose |
| --- | --- |
| `FORLEX_API_KEY` | Scoped bearer API key for `https://api.fwdi.ai/v1` |
| `GRID_MODEL_ID` | Pinned enabled model ID returned by `GET /v1/models` or `forward models list` |
| `FORWARD_API_BASE` | Override API base URL (defaults to `https://api.fwdi.ai/v1`) |
| `FORWARD_ORG_ID` | Explicit organization context when a user belongs to multiple workspaces |

If a serverless model lane is cold, `POST /v1/chat/completions` may return HTTP `503` with a `Retry-After` header. `forward inference test` surfaces the status code and retry interval; production clients should implement bounded retry logic as documented in [Errors and cold start](/docs/errors).
