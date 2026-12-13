#!/usr/bin/env bash
# Replayable CI Recipe 02 (FCLI-14 / FCLI-07 / FCLI-09): Governed Dataset -> Hosted Training -> Eval Gate
set -euo pipefail

: "${FORWARD_API_KEY:?Export FORWARD_API_KEY before running}"
TRAIN_TOML="${1:?Usage: $0 <train.toml> <env_slug> <model_id> [min_score]}"
ENV_SLUG="${2:?Environment slug required}"
MODEL_ID="${3:?Model ID required}"
MIN_SCORE="${4:-0.85}"
INVOCATION_HASH="$(sha256sum "$TRAIN_TOML" | awk '{print $1}' | cut -c1-16)"
IDEM_KEY="${FORWARD_IDEMPOTENCY_KEY:-ci-train-${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-1}-${INVOCATION_HASH}}"

forward train datasets list --output json
JOB_ID="$(forward --idempotency-key "$IDEM_KEY" train submit "$TRAIN_TOML" | python3 -c "import json,sys; print(json.load(sys.stdin)['id'])")"
TRAIN_JSON="$(forward train status "$JOB_ID" --follow)"
TRAIN_STATUS="$(printf '%s' "$TRAIN_JSON" | python3 -c "import json,sys; print(str(json.load(sys.stdin).get('status', '')).strip().lower())")"
if [[ "$TRAIN_STATUS" != "completed" && "$TRAIN_STATUS" != "succeeded" ]]; then
  echo "Training job ${JOB_ID} did not succeed (status=${TRAIN_STATUS:-unknown}); skipping eval gate." >&2
  exit 1
fi
forward train checkpoints "$JOB_ID"
forward eval run "$ENV_SLUG" --model "$MODEL_ID" --seeds 3 --hosted --follow --min-score "$MIN_SCORE"
forward usage summary --output json
