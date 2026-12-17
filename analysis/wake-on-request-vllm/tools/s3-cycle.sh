#!/usr/bin/env bash
# vLLM sleep + S3 + wake cycles on this node, run by the user (sudo is asked once, then systemctl suspend).
# Start wake-node.py on the waker first, with the same --cycles. Args go to sleep-cycle.py, e.g. --cycles 5 or
# --no-vllm-sleep (S3 alone). Output: ./runs/s3-<time>.jsonl
set -euo pipefail
mkdir -p runs
f=runs/s3-$(date +%Y%m%d-%H%M%S).jsonl
python3 "$(dirname "$0")/sleep-cycle.py" --suspend "$@" | tee "$f"
echo "saved: $f"
