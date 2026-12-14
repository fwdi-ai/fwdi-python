#!/usr/bin/env bash
# Replayable CI Recipe 03 (FCLI-14 / FCLI-10): Estimate -> Delegate Agent -> Verify Receipt
set -euo pipefail

: "${FORWARD_API_KEY:?Export FORWARD_API_KEY before running}"
GOAL="${1:?Usage: $0 <goal> [max_acu]}"
MAX_ACU="${2:-10}"
INVOCATION_HASH="$(printf '%s|%s' "$GOAL" "$MAX_ACU" | sha256sum | awk '{print $1}' | cut -c1-16)"
IDEM_KEY="${FORWARD_IDEMPOTENCY_KEY:-ci-agent-${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-1}-${INVOCATION_HASH}}"

forward agent estimate --goal "$GOAL" --tier-policy flash-first
RUN_JSON="$(forward --idempotency-key "$IDEM_KEY" agent run --goal "$GOAL" --max-acu "$MAX_ACU" --follow)"
printf '%s\n' "$RUN_JSON"
RUN_ID="$(printf '%s' "$RUN_JSON" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d.get('runId') or d.get('id') or '')")"
RUN_STATUS="$(printf '%s' "$RUN_JSON" | python3 -c "import json,sys; print(str(json.load(sys.stdin).get('status', '')).strip().lower())")"

if [[ -n "$RUN_ID" ]]; then
  forward agent receipt "$RUN_ID"
fi
if [[ "$RUN_STATUS" != "completed" && "$RUN_STATUS" != "succeeded" ]]; then
  echo "Agent run ${RUN_ID:-unknown} did not complete successfully (status=${RUN_STATUS:-unknown})." >&2
  exit 1
fi
forward usage summary --output json
