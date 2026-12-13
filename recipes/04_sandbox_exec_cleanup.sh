#!/usr/bin/env bash
# Replayable CI Recipe 04 (FCLI-14 / FCLI-12): Sandbox -> Exec -> Snapshot -> Cleanup
set -euo pipefail

: "${FORWARD_API_KEY:?Export FORWARD_API_KEY before running}"
IMAGE="${1:-python:3.12-slim}"
CMD="${2:-pytest -q}"

SBX_ID="$(forward --idempotency-key "ci-sbx-${GITHUB_RUN_ID:-local}" sandbox create "$IMAGE" --cpu 2 --mem 4G --disk 20G --tag ci | python3 -c "import json,sys; print(json.load(sys.stdin)['id'])")"
trap 'forward sandbox terminate "$SBX_ID" || true' EXIT

forward sandbox exec "$SBX_ID" -- "$CMD"
forward sandbox snapshot "$SBX_ID" --name ci-verified
forward usage summary --output json
