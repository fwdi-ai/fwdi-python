#!/usr/bin/env bash
# Replayable CI Recipe 04 (FCLI-14 / FCLI-12): Sandbox -> Exec -> Optional Snapshot -> Cleanup
set -euo pipefail

: "${FORWARD_API_KEY:?Export FORWARD_API_KEY before running}"
# Let the control plane select the regional runtime unless the caller supplies an image.
IMAGE="${1:-}"
CMD="${2:-pytest -q}"
INVOCATION_HASH="$(printf '%s|%s' "$IMAGE" "$CMD" | sha256sum | awk '{print $1}' | cut -c1-16)"
IDEM_KEY="${FORWARD_IDEMPOTENCY_KEY:-ci-sbx-${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-1}-${INVOCATION_HASH}}"

image_args=()
if [[ -n "$IMAGE" ]]; then image_args=("$IMAGE"); fi
SBX_ID="$(forward --idempotency-key "$IDEM_KEY" sandbox create "${image_args[@]}" --cpu 2 --mem 4G --disk 20G --tag ci | python3 -c "import json,sys; print(json.load(sys.stdin)['id'])")"
cleanup() {
  forward sandbox terminate "$SBX_ID"
}
trap cleanup EXIT

# Creation can return before the runtime is usable. Only the returned ID qualifies.
for attempt in {1..30}; do
  state="$(forward sandbox list | python3 -c '
import json, sys
rows = json.load(sys.stdin)["sandboxes"]
print(next((row["status"] for row in rows if row["id"] == sys.argv[1]), "missing"))
' "$SBX_ID")"
  if [[ "$state" == running ]]; then break; fi
  if [[ "$state" != creating || "$attempt" == 30 ]]; then
    echo "Sandbox did not become ready (status=$state)." >&2
    exit 1
  fi
  sleep 2
done

EXEC_OUT="$(forward sandbox exec "$SBX_ID" -- "$CMD")"
printf '%s\n' "$EXEC_OUT"
EXEC_CODE="$(printf '%s' "$EXEC_OUT" | python3 -c "import json,sys; d=json.load(sys.stdin); c=d.get('exitCode', d.get('exit_code')); print(1 if c is None else int(c))")"
if [ "$EXEC_CODE" -ne 0 ]; then
  echo "Sandbox command failed with exitCode=${EXEC_CODE}; aborting before snapshot." >&2
  exit "$EXEC_CODE"
fi
# Only enable snapshots on a runtime confirmed to support them.
if [[ "${FWDI_SANDBOX_SNAPSHOT:-0}" == 1 ]]; then
  forward sandbox snapshot "$SBX_ID" --name ci-verified
fi
forward usage summary --output json
