#!/usr/bin/env bash
# Replayable CI Recipe 04 (FCLI-14 / FCLI-12): Sandbox -> Exec -> Snapshot -> Cleanup
set -euo pipefail

: "${FORWARD_API_KEY:?Export FORWARD_API_KEY before running}"
IMAGE="${1:-python:3.12-slim}"
CMD="${2:-pytest -q}"
INVOCATION_HASH="$(printf '%s|%s' "$IMAGE" "$CMD" | sha256sum | awk '{print $1}' | cut -c1-16)"
IDEM_KEY="${FORWARD_IDEMPOTENCY_KEY:-ci-sbx-${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-1}-${INVOCATION_HASH}}"

SBX_ID="$(forward --idempotency-key "$IDEM_KEY" sandbox create "$IMAGE" --cpu 2 --mem 4G --disk 20G --tag ci | python3 -c "import json,sys; print(json.load(sys.stdin)['id'])")"
trap 'forward sandbox terminate "$SBX_ID" || true' EXIT

EXEC_OUT="$(forward sandbox exec "$SBX_ID" -- "$CMD")"
printf '%s\n' "$EXEC_OUT"
EXEC_CODE="$(printf '%s' "$EXEC_OUT" | python3 -c "import json,sys; d=json.load(sys.stdin); c=d.get('exitCode', d.get('exit_code')); print(1 if c is None else int(c))")"
if [ "$EXEC_CODE" -ne 0 ]; then
  echo "Sandbox command failed with exitCode=${EXEC_CODE}; aborting before snapshot." >&2
  exit "$EXEC_CODE"
fi
forward sandbox snapshot "$SBX_ID" --name ci-verified
forward usage summary --output json
