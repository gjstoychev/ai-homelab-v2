#!/usr/bin/env python3
"""Agent-shaped load for an OpenAI-compatible server.

N sessions run at once. Every session shares one long system prompt (an agent's instructions and tool definitions),
has its own task, then runs T turns: each turn sends the whole conversation so far plus a new "tool output" and gets
a fixed-length answer back. Like a coding agent, the context grows every turn and the shared part can be served from
the prefix cache. Thinking is off and the answer length is fixed (ignore_eos), so runs are comparable.

Per request it records TTFT, decode t/s and prompt tokens; while it runs it samples the server's /metrics (running,
waiting, KV cache usage) and diffs the counters (preemptions, prefix cache queries/hits, spec decode).

Usage: agentload.py --sessions 2 --turns 8 --label f10-s2 [--base http://127.0.0.1:8102] [--model qwen4-vllm]
       [--prefix-tokens 20000] [--task-tokens 500] [--tool-tokens 2000] [--out-tokens 400] [--think 0]
Writes runs/<label>.jsonl (one line per request) and runs/<label>.summary.json; prints the summary.
Standard library only.
"""
import argparse, json, os, random, re, statistics, sys, threading, time, urllib.request

WORDS = ("the of and to in is for that with on as by this be are from or at an it not which can if will all "
         "function return value error file path line test config server request response build module import "
         "class method string list dict index buffer cache token model memory thread process status output "
         "input result check update create delete read write open close start stop parse format debug log "
         "time size count limit offset query table column row key node host port user group mode level").split()


def text_of(n_tokens, rng):
    """About n_tokens of text: a slice of the corpus if one is loaded, else word salad (calibrated per run)."""
    if CORPUS:
        return corpus_text(n_tokens, rng)
    out, words = [], max(1, int(n_tokens / TOKENS_PER_WORD))
    for i in range(words):
        out.append(rng.choice(WORDS))
        if i % 14 == 13:
            out.append(rng.choice(["\n", f" = {rng.randint(0, 9999)}\n", "();\n", ":\n    "]))
    return " ".join(out)


TOKENS_PER_WORD = 1.3
CORPUS = None          # real text (source files) for prompts, when --corpus is given
CHARS_PER_TOKEN = 3.5


def load_corpus(dirs):
    exts = (".py", ".md", ".sh", ".yaml", ".yml", ".json", ".ts", ".js")
    chunks = []
    for d in dirs:
        for root, subdirs, files in os.walk(os.path.expanduser(d)):
            subdirs[:] = sorted(x for x in subdirs if not x.startswith(".") and x not in
                                ("node_modules", "work", "runs", "__pycache__", "venv", ".venv"))
            for f in sorted(files):
                if f.endswith(exts):
                    try:
                        t = open(os.path.join(root, f), errors="ignore").read()
                    except OSError:
                        continue
                    if len(t) > 2000:
                        chunks.append(f"--- {f} ---\n" + t)
    return "\n".join(chunks)


def corpus_text(n_tokens, rng):
    n = int(n_tokens * CHARS_PER_TOKEN)
    start = rng.randrange(0, max(1, len(CORPUS) - n))
    return CORPUS[start:start + n]


def post(base, path, payload, timeout=900):
    req = urllib.request.Request(base + path, json.dumps(payload).encode(), {"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=timeout)


def calibrate(base, model):
    global TOKENS_PER_WORD, CHARS_PER_TOKEN
    sample = text_of(4000, random.Random(1))
    try:
        with post(base, "/tokenize", {"model": model, "prompt": sample}) as r:
            count = json.load(r)["count"]
        if CORPUS:
            CHARS_PER_TOKEN = len(sample) / count
        else:
            TOKENS_PER_WORD = count / len(sample.split())
    except Exception as e:  # llama.cpp has /tokenize with another shape; fall back to the default ratio
        print(f"calibration skipped ({e}); assuming {TOKENS_PER_WORD} tokens per word", file=sys.stderr)


def metrics(base):
    try:
        with urllib.request.urlopen(base + "/metrics", timeout=5) as r:
            body = r.read().decode()
    except Exception:
        return {}
    vals = {}
    for line in body.splitlines():
        m = re.match(r'^((?:vllm|llamacpp):[a-z_]+)(\{[^}]*\})? ([0-9.eE+-]+)$', line)
        if m and 'position=' not in (m.group(2) or '') and 'reason=' not in (m.group(2) or ''):
            for k in LLAMACPP_AS_VLLM.get(m.group(1), (m.group(1),)):
                vals[k] = vals.get(k, 0.0) + float(m.group(3))
    return vals


# llama-server --metrics under the vLLM names used below. Its prompt_tokens_total excludes cached tokens, so the
# cached count goes into both hits and queries: prefix hit = cached / (processed + cached).
# llama.cpp has no KV usage or preemption counter, so those stay None.
LLAMACPP_AS_VLLM = {
    "llamacpp:requests_processing": ("vllm:num_requests_running",),
    "llamacpp:requests_deferred": ("vllm:num_requests_waiting",),
    "llamacpp:prompt_tokens_total": ("vllm:prefix_cache_queries_total",),
    "llamacpp:prompt_tokens_cached_total": ("vllm:prefix_cache_hits_total", "vllm:prefix_cache_queries_total"),
    "llamacpp:spec_decode_num_draft_tokens_total": ("vllm:spec_decode_num_draft_tokens_total",),
    "llamacpp:spec_decode_num_accepted_tokens_total": ("vllm:spec_decode_num_accepted_tokens_total",),
}


def stream_chat(base, model, messages, out_tokens):
    body = {"model": model, "messages": messages, "stream": True, "stream_options": {"include_usage": True},
            "temperature": 0, "max_tokens": out_tokens, "ignore_eos": True,
            "chat_template_kwargs": {"enable_thinking": False}}
    t0 = time.perf_counter(); ttft = None; usage = None; parts = []; reasoning = 0
    with post(base, "/v1/chat/completions", body) as r:
        for raw in r:
            line = raw.decode().strip()
            if not line.startswith("data: ") or line == "data: [DONE]":
                continue
            d = json.loads(line[6:])
            if d.get("error"):  # llama.cpp reports a full KV pool ("Context size has been exceeded") in the stream
                raise RuntimeError(f"stream error: {str(d['error'])[:200]}")
            if d.get("usage"):
                usage = d["usage"]
            if d.get("choices"):
                delta = d["choices"][0].get("delta", {})
                c, rc = delta.get("content"), delta.get("reasoning_content") or delta.get("reasoning")
                if (c or rc) and ttft is None:  # first generated token of either kind
                    ttft = time.perf_counter() - t0
                if c:
                    parts.append(c)
                if rc:  # should stay 0: thinking is off (llama.cpp's template may still emit reasoning)
                    reasoning += len(rc)
    total = time.perf_counter() - t0
    out = usage["completion_tokens"] if usage else len(parts)
    decode = (out - 1) / (total - ttft) if ttft is not None and total > ttft and out > 1 else None
    return {"ttft": ttft, "total": total, "prompt_tokens": usage["prompt_tokens"] if usage else None,
            "completion_tokens": out, "decode_tps": decode, "text": "".join(parts), "reasoning_chars": reasoning}


def session(idx, a, shared_prefix, results, lock, start_evt):
    rng = random.Random(1000 + idx)
    messages = [{"role": "system", "content": shared_prefix},
                {"role": "user", "content": f"Task {idx}: " + text_of(a.task_tokens, rng)}]
    start_evt.wait()
    for turn in range(1, a.turns + 1):
        t_start = time.time()
        try:
            res = stream_chat(a.base, a.model, messages, a.out_tokens)
            err = None
        except Exception as e:
            res, err = {}, repr(e)
        rec = {"session": idx, "turn": turn, "t_start": t_start, "error": err,
               **{k: v for k, v in res.items() if k != "text"}}
        with lock:
            results.append(rec)
        if err:
            return
        messages.append({"role": "assistant", "content": res["text"]})
        messages.append({"role": "user", "content": "Tool output:\n" + text_of(a.tool_tokens, rng)})
        if a.think:
            time.sleep(a.think)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="http://127.0.0.1:8102")
    p.add_argument("--model", default="qwen4-vllm")
    p.add_argument("--sessions", type=int, default=1)
    p.add_argument("--turns", type=int, default=8)
    p.add_argument("--prefix-tokens", type=int, default=20000)
    p.add_argument("--task-tokens", type=int, default=500)
    p.add_argument("--tool-tokens", type=int, default=2000)
    p.add_argument("--out-tokens", type=int, default=400)
    p.add_argument("--think", type=float, default=0.0, help="seconds between turns (tool time)")
    p.add_argument("--corpus", nargs="*", default=[], help="directories of source files to draw prompt text from")
    p.add_argument("--label", required=True)
    a = p.parse_args()

    global CORPUS
    if a.corpus:
        CORPUS = load_corpus(a.corpus)
        print(f"corpus: {len(CORPUS) / 1e6:.1f} M characters", file=sys.stderr)

    calibrate(a.base, a.model)
    shared_prefix = "You are a coding agent. Tools and rules follow.\n" + text_of(a.prefix_tokens, random.Random(7))
    runs = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "runs")
    os.makedirs(runs, exist_ok=True)

    samples, stop = [], threading.Event()

    def sampler():
        while not stop.is_set():
            m = metrics(a.base)
            if m:
                samples.append((time.time(), m))
            stop.wait(0.5)

    m0 = metrics(a.base)
    results, lock, start_evt = [], threading.Lock(), threading.Event()
    threads = [threading.Thread(target=session, args=(i, a, shared_prefix, results, lock, start_evt))
               for i in range(a.sessions)]
    for t in threads:
        t.start()
    st = threading.Thread(target=sampler, daemon=True); st.start()
    t0 = time.time(); start_evt.set()
    for t in threads:
        t.join()
    wall = time.time() - t0
    stop.set(); st.join(timeout=2)
    m1 = metrics(a.base)

    ok = [r for r in results if not r["error"]]
    def delta(k):
        return m1.get(k, 0) - m0.get(k, 0) if m0 and m1 else None
    def peak(k):
        return max((m.get(k, 0) for _, m in samples), default=None)
    by_turn = {}
    for r in ok:
        by_turn.setdefault(r["turn"], []).append(r)
    q, h = delta("vllm:prefix_cache_queries_total"), delta("vllm:prefix_cache_hits_total")
    dr, ac = delta("vllm:spec_decode_num_draft_tokens_total"), delta("vllm:spec_decode_num_accepted_tokens_total")
    summary = {
        "label": a.label, "args": vars(a), "tokens_per_word": round(TOKENS_PER_WORD, 3), "chars_per_token": round(CHARS_PER_TOKEN, 3),
        "requests": len(results), "errors": len(results) - len(ok), "wall_s": round(wall, 1),
        "output_tokens": sum(r["completion_tokens"] for r in ok),
        "aggregate_output_tps": round(sum(r["completion_tokens"] for r in ok) / wall, 1),
        "decode_tps_median": round(statistics.median([r["decode_tps"] for r in ok if r["decode_tps"]]), 1) if ok else None,
        "ttft_median_s": round(statistics.median([r["ttft"] for r in ok if r["ttft"] is not None]), 2) if ok else None,
        "ttft_max_s": round(max(r["ttft"] for r in ok if r["ttft"] is not None), 2) if ok else None,
        "ttft_median_by_turn": {t: round(statistics.median(v), 2) for t, rs in sorted(by_turn.items())
                                if (v := [r["ttft"] for r in rs if r["ttft"] is not None])},
        "no_output_requests": sum(1 for r in ok if r["ttft"] is None),
        "reasoning_requests": sum(1 for r in ok if r.get("reasoning_chars")),
        "prompt_tokens_last_turn_max": max((r["prompt_tokens"] or 0) for r in ok) if ok else None,
        "peak_running": peak("vllm:num_requests_running"), "peak_waiting": peak("vllm:num_requests_waiting"),
        "peak_kv_usage": peak("vllm:kv_cache_usage_perc"),
        "preemptions": delta("vllm:num_preemptions_total"),
        "prefix_cache_hit_rate": round(h / q, 3) if q else None,
        "spec_accept_rate": round(ac / dr, 3) if dr else None,
    }
    with open(os.path.join(runs, a.label + ".jsonl"), "w") as f:
        for r in sorted(results, key=lambda r: (r["session"], r["turn"])):
            f.write(json.dumps(r) + "\n")
    with open(os.path.join(runs, a.label + ".summary.json"), "w") as f:
        json.dump(summary, f, indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
