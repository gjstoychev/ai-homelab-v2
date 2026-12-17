#!/usr/bin/env bash
# The running vLLM (127.0.0.1:8102) under the agent-shaped load of the parallel agents post: warm-up, 1 and 4 short
# sessions, then 4 long sessions (8 turns, 8K-token tool outputs, ~80K tokens each) twice. One JSON summary per run on
# stdout, then the host's memory. agentload.py: ../../parallel-agents-on-qwen4/tools/agentload.py.
# Usage, on the node: kvoff-bench.sh <label> <corpus dir>...   (directories of real source files for the prompts)
set -eu
label=${1:?label}; shift
A=$(dirname "$0")/../../parallel-agents-on-qwen4/tools/agentload.py
C="--corpus $*"
run() { python3 "$A" "$@" $C 2>/dev/null | python3 -c "
import json,sys; s=json.load(sys.stdin); ks='wall_s aggregate_output_tps decode_tps_median ttft_median_s ttft_max_s prompt_tokens_last_turn_max peak_kv_usage preemptions prefix_cache_hit_rate errors'.split()
print(json.dumps({'label': sys.argv[1], **{k: s.get(k) for k in ks}}))" "${@: -1}"; }
python3 "$A" --sessions 1 --turns 1 $C --label "$label-warmup" > /dev/null 2>&1
run --sessions 1 --turns 8 --label "$label-s1"
run --sessions 4 --turns 8 --label "$label-s4"
run --sessions 4 --turns 8 --tool-tokens 8000 --label "$label-long-a"
run --sessions 4 --turns 8 --tool-tokens 8000 --label "$label-long-b"
grep -E "^(MemAvailable|Shmem|AnonPages|Cached):" /proc/meminfo | tr -s ' ' | paste -sd' '
