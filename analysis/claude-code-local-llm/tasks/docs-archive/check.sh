# The agent's last answer (from the run's events.jsonl, $1) must name /mnt/models and the SATA disk.
python3 - "$1/events.jsonl" <<'PY'
import json, re, sys
texts = [e["part"]["text"] for e in map(json.loads, open(sys.argv[1])) if e.get("type") == "text"]
ans = texts[-1] if texts else ""
calls = sum(1 for e in map(json.loads, open(sys.argv[1])) if e.get("type") == "tool_use"
            and "search_docs" in json.dumps(e.get("part", {}).get("tool", "")))
ok = "/mnt/models" in ans and bool(re.search(r"A400|SATA", ans))
print(f"search_docs calls: {calls}; answer names /mnt/models and the SATA disk: {ok}")
print(ans[:600])
PY
