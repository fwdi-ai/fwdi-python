#!/usr/bin/env bash
# Replayable CI Recipe 05 (FCLI-14 / FCLI-13 / DAC-15 / DAC-17): Dedicated Cluster SSO Connect & Offline Helm Preflight
set -euo pipefail

CLUSTER_ID="${1:?Usage: $0 <cluster_id> <rendered_manifests.yaml>}"
MANIFESTS="${2:?Rendered Helm YAML file required}"

forward clusters addons list --output json
forward clusters helm preflight "$MANIFESTS" --node-access-level managed_no_ssh --strict
forward clusters connect "$CLUSTER_ID" --auth-mode workos_oidc
forward clusters validation list "$CLUSTER_ID"
