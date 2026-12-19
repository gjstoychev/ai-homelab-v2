#!/usr/bin/env bash
# Wall power under load, run from another machine while plug-log.py records the node's plug: the agent-shaped load of
# the parallel agents post on the node's vLLM (127.0.0.1:8102 there) in phases (1 session, 4 sessions, 4 long
# sessions), each phase twice, 20 s idle between phases. Writes an event line before and after each phase to
# events.jsonl and the phase summaries to bench.jsonl in <out dir>, and logs the GPUs' draw (nvidia-smi, 1 s) on the
# node meanwhile, copied to <out dir> at the end. wall-summary.py reads all of it.
# agentload.py must be on the node at <agentload> (../../parallel-agents-on-qwen4/tools/agentload.py).
# Usage: wall-bench.sh <ssh host> <agentload on the node> <out dir> <corpus dir on the node>...
set -eu
node=${1:?ssh host}; A=${2:?agentload.py path on the node}; W=${3:?out dir}; shift 3
C="--corpus $*"; mkdir -p "$W"
ev() { printf '{"ts": "%s", "event": "%s"}\n' "$(date +%Y-%m-%dT%H:%M:%S%z)" "$1" >> "$W/events.jsonl"; echo "$(date +%T) $1"; }
gpu=wall-gpu-$(date +%Y%m%d-%H%M).csv
ssh "$node" "nohup nvidia-smi --query-gpu=timestamp,index,pstate,power.draw,utilization.gpu --format=csv,noheader -l 1 > /tmp/$gpu 2>&1 & echo \$! > /tmp/wall-gpu.pid"
trap 'ssh "$node" "kill \$(cat /tmp/wall-gpu.pid)"; scp -q "$node:/tmp/$gpu" "$W/"' EXIT
phase() {  # label, agentload args
  local label=$1; shift
  ev "start $label"
  ssh "$node" "python3 $A $* $C --label $label" 2>/dev/null \
    | python3 -c 'import json,sys; s=json.load(sys.stdin); print(json.dumps({k: s.get(k) for k in ("label","wall_s","aggregate_output_tps","decode_tps_median","errors")}))' \
    | tee -a "$W/bench.jsonl"
  ev "end $label"
  sleep 20
}
phase wall-warmup --sessions 1 --turns 1
for i in 1 2; do phase wall-s1-$i --sessions 1 --turns 8; done
for i in 1 2; do phase wall-s4-$i --sessions 4 --turns 8; done
for i in 1 2; do phase wall-long4-$i --sessions 4 --turns 8 --tool-tokens 8000; done
ev "bench done"
