#!/usr/bin/env bash
# Replayable CI Recipe 03 (FCLI-14 / FCLI-10): Estimate -> Delegate Agent -> Verify Receipt
set -euo pipefail

: "${FORWARD_API_KEY:?Export FORWARD_API_KEY before running}"
GOAL="${1:?Usage: $0 <goal> [max_acu]}"
MAX_ACU="${2:-10}"

forward agent estimate --goal "$GOAL" --tier-policy flash-first
RUN_ID="$(forward --idempotency-key "ci-agent-${GITHUB_RUN_ID:-local}" agent run --goal "$GOAL" --max-acu "$MAX_ACU" --follow | python3 -c "import json,sys; d=json.load(sys.stdin); print(d.get('runId') or d.get('id'))")"
forward agent receipt "$RUN_ID"
forward usage summary --output json
