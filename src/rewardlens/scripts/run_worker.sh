#!/usr/bin/env bash
# Model-level parallelism for two independent A800-80GB workers.
# Not tensor parallel. Each worker writes its own resumable JSONL.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
SHARD="${MODEL_SHARD:-${1:-0}}"
python "$ROOT/inference/run_worker.py" --worker "$SHARD" "$@"
