#!/usr/bin/env bash
# Replayable CI Recipe 02 (FCLI-14 / FCLI-07 / FCLI-09): Governed Dataset -> Hosted Training -> Eval Gate
set -euo pipefail

: "${FORWARD_API_KEY:?Export FORWARD_API_KEY before running}"
TRAIN_TOML="${1:?Usage: $0 <train.toml> <env_slug> <model_id> [min_score]}"
ENV_SLUG="${2:?Environment slug required}"
MODEL_ID="${3:?Model ID required}"
MIN_SCORE="${4:-0.85}"

forward train datasets list --output json
JOB_ID="$(forward --idempotency-key "ci-train-${GITHUB_RUN_ID:-local}" train submit "$TRAIN_TOML" | python3 -c "import json,sys; print(json.load(sys.stdin)['id'])")"
forward train status "$JOB_ID"
forward train checkpoints "$JOB_ID"
forward eval run "$ENV_SLUG" --model "$MODEL_ID" --seeds 3 --hosted --follow --min-score "$MIN_SCORE"
forward usage summary --output json
