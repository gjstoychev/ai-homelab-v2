#!/usr/bin/env python3
"""A Claude Code status line for a local model behind a gateway: two lines, like this

    qwen38-27b-nvfp4  61 t/s  effort medium
    ctx ███████████░░░░░░░░░░░░░░░░░░░ 36%  84K / 233K · window 262K

- The model behind the alias (MODEL_LABEL): Claude Code shows the name it sends, an alias such as `auto`.
- The engine's own decode rate, of the last reply or live (blue from 100 t/s, green from 50, yellow from 30, red
  below). Claude Code only knows output tokens and whole request times, prompt reading included, which gives numbers
  several times too low. From METRICS_URL, the engine's /metrics: vLLM's Prometheus text
  (request_time_per_output_token_seconds), or the JSON of Basalt and Strata (live.tok_s, requests[0].decode_tok_s);
  or for llama.cpp from its server log, LLAMA_LOG ("eval time = ... tokens per second", "tg = ... t/s").
- The effort the backend runs at (EFFORT_LABEL).
- A context bar that fills up to where Claude Code compacts (WINDOW less 13K and the output limit,
  CLAUDE_CODE_MAX_OUTPUT_TOKENS), not to the end of the window; the tokens are the backend's own count of the last
  request (Claude Code's /context estimate runs higher). Green, yellow from 61 %, red from 91 %.

Set CLAUDE_CODE_MAX_CONTEXT_TOKENS to the same WINDOW (claude-code-local.sh does): Claude Code then knows the window too.
"""
import json
import os
import re
import sys
import urllib.request

if os.environ.get("NO_COLOR") or os.environ.get("TERM") == "dumb":
    RST = BOLD = DIM = GREEN = YELLOW = RED = CYAN = MAGENTA = BLUE = EMPTY = ""
else:
    RST, BOLD, DIM = "\033[0m", "\033[1m", "\033[2m"
    CYAN, MAGENTA, GREEN, BLUE = "\033[96m", "\033[95m", "\033[32m", "\033[94m"
    if os.environ.get("COLORTERM") in ("truecolor", "24bit"):
        YELLOW, RED, EMPTY = "\033[38;2;255;215;0m", "\033[38;2;255;64;64m", "\033[38;2;74;74;74m"
    else:
        YELLOW, RED, EMPTY = "\033[38;5;220m", "\033[38;5;196m", "\033[38;5;239m"
STATE = os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"), "statusline-tps.json")


def k(n):
    return f"{round(n / 1000)}K"


def decode_rate():
    log = os.environ.get("LLAMA_LOG")
    if log:
        try:
            with open(log, "rb") as f:
                f.seek(max(0, os.path.getsize(log) - 65536))
                tail = f.read().decode(errors="replace")
        except OSError:
            return None
        hits = re.findall(r"(?<!prompt )eval time = .*?([0-9.]+) tokens per second|tg = +([0-9.]+) t/s", tail)
        return float(next(x for x in hits[-1] if x)) if hits else None
    url = os.environ.get("METRICS_URL")
    if not url:
        return None
    try:
        with urllib.request.urlopen(url, timeout=0.4) as r:
            text = r.read().decode(errors="replace")
    except OSError:
        return None
    try:                                   # Basalt, Strata: JSON
        j = json.loads(text)
        return (j.get("live") or {}).get("tok_s") or ((j.get("requests") or [{}])[0] or {}).get("decode_tok_s")
    except ValueError:
        pass
    vals = {}                              # vLLM: Prometheus text; the requests since the last refresh
    for name in ("count", "sum"):
        m = re.search(rf"^vllm:request_time_per_output_token_seconds_{name}(?:{{[^}}]*}})? ([0-9.eE+-]+)$", text, re.M)
        vals[name] = float(m.group(1)) if m else None
    try:
        prev = json.load(open(STATE))
    except (OSError, ValueError):
        prev = {}
    rate = prev.get("rate") or (vals["count"] / vals["sum"] if vals["count"] and vals["sum"] else None)
    if prev.get("sum") is not None and vals["sum"] and vals["sum"] > prev["sum"] and vals["count"] > prev["count"]:
        rate = (vals["count"] - prev["count"]) / (vals["sum"] - prev["sum"])
    try:
        json.dump({"count": vals["count"], "sum": vals["sum"], "rate": rate}, open(STATE, "w"))
    except OSError:
        pass
    return rate


def main():
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        data = {}
    cw = data.get("context_window") or {}
    window = int(os.environ.get("WINDOW") or cw.get("context_window_size") or 0)
    used = cw.get("total_input_tokens")
    usage = cw.get("current_usage")
    if not used and isinstance(usage, dict):
        used = sum(usage.get(f) or 0 for f in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    model = os.environ.get("MODEL_LABEL") or (data.get("model") or {}).get("display_name") or "model"
    line1 = f"{CYAN}{BOLD}{model}{RST}"
    rate = decode_rate()
    if rate:
        rc = BLUE if rate >= 100 else GREEN if rate >= 50 else YELLOW if rate >= 30 else RED
        line1 += f"  {rc}{BOLD}{rate:.0f} t/s{RST}"
    if os.environ.get("EFFORT_LABEL"):
        line1 += f"  {MAGENTA}effort {os.environ['EFFORT_LABEL']}{RST}"
    print(line1)
    if not window:
        print(f"{GREEN}{BOLD}ctx{RST} {GREEN}n/a{RST}")
        return
    compact = max(1, window - 13_000 - int(os.environ.get("CLAUDE_CODE_MAX_OUTPUT_TOKENS") or 16_384))
    width = 30
    if os.environ.get("COLUMNS", "").isdigit():
        width = max(8, min(width, int(os.environ["COLUMNS"]) - 50))
    pct = max(0, min(100, round(100 * used / compact))) if used else 0
    c = RED if pct >= 91 else YELLOW if pct >= 61 else GREEN
    filled = (pct * width + 50) // 100
    bar = f"{c}{'█' * filled}{EMPTY}{'░' * (width - filled)}{RST}"
    shown = f"{c}{pct}%{RST}  {k(used)} / {k(compact)}" if used else f"{GREEN}n/a{RST}  – / {k(compact)}"
    print(f"{c}{BOLD}ctx{RST} {bar} {shown} {GREEN}{DIM}·{RST} window {k(window)}")


if __name__ == "__main__":
    main()
