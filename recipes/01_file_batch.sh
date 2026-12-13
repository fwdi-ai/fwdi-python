#!/usr/bin/env bash
# Replayable CI Recipe 01 (FCLI-14 / FCLI-06): File -> Batch Inference -> Output Download -> Cleanup
set -euo pipefail

: "${FORWARD_API_KEY:?Export FORWARD_API_KEY or FORLEX_API_KEY before running}"
INPUT_FILE="${1:?Usage: $0 <requests.jsonl> <out_dir>}"
OUT_DIR="${2:-./batch-out}"
IDEM_KEY="${FORWARD_IDEMPOTENCY_KEY:-ci-batch-$(sha256sum "$INPUT_FILE" | awk '{print $1}' | cut -c1-16)}"

mkdir -p "$OUT_DIR"
FILE_ID="$(forward files upload "$INPUT_FILE" --purpose batch | python3 -c "import json,sys; print(json.load(sys.stdin)['id'])")"
BATCH_JSON="$(forward --idempotency-key "$IDEM_KEY" batch submit --input-file "$FILE_ID" --endpoint /v1/chat/completions --follow)"
OUTPUT_FILE_ID="$(printf '%s' "$BATCH_JSON" | python3 -c "import json,sys; print(json.load(sys.stdin).get('output_file_id', ''))")"

if [[ -n "$OUTPUT_FILE_ID" ]]; then
  forward files download "$OUTPUT_FILE_ID" --out "$OUT_DIR/results.jsonl"
fi
forward usage summary --output json > "$OUT_DIR/usage-receipt.json"
forward files delete "$FILE_ID"
