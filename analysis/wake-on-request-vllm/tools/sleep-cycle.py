#!/usr/bin/env python3
"""vLLM sleep/wake cycles on a node, measured. Runs on the node, against vLLM published at 127.0.0.1:8102.

  python3 sleep-cycle.py [--cycles 1] [--suspend] [--no-vllm-sleep] [--idle-before S] [--load N] [--level 1]
                         [--reset-connector false] > x.jsonl

Each cycle: checks while awake (the long prompt, a fixed decode, five questions with known answers); disk
counters (sleep and wake_up through --control: gRPC by default, or dev mode's HTTP); with --idle-before, S seconds without requests first (the real case: a node sleeps after idling); with
--load, N long generations still running when sleep is sent (mode=wait lets them finish first); vLLM sleep (timed; skipped with --no-vllm-sleep, i.e. S3 alone); with --suspend, S3 through
`sudo systemctl suspend` (the user runs this script; sudo is asked for once at the start; wake-node.py on another machine sends
the magic packet) and the journal's timings; disk counters again (what the cycle wrote and read); vLLM wake_up
(timed); the same checks again. One JSON object per line; to-csv.py turns the lines into CSV. Needs vLLM
with --enable-sleep-mode unless --no-vllm-sleep, and VLLM_SERVER_DEV_MODE=1 for --control http, or
--grpc-port 50051 for --control grpc (vllm-control.py is run in the container `lab-coder`). Standard library only.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8102"
MODEL = "qwen4-vllm"
DISKS = re.compile(r"^(nvme\d+n\d+|sd[a-z])$")
# Short questions with one right answer: wrong weights or a broken KV cache show up here.
GOLDEN = [("What is 17 * 23? Reply with the number only.", "391"),
          ("What is the capital of Bulgaria? Reply with one word.", "sofia"),
          ("What is 1000 - 357? Reply with the number only.", "643"),
          ("What is 2 to the power of 10? Reply with the number only.", "1024"),
          ("Which planet is closest to the Sun? Reply with one word.", "mercury")]
LONG_RIGHT = "01040"   # the record with the largest reading in the long prompt below


def out(kind, **kw):
    print(json.dumps({"t": round(time.time(), 3), "kind": kind, **kw}), flush=True)


def http(method, path, body=None, timeout=600):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"content-type": "application/json"})
    t0 = time.monotonic()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        text = r.read().decode()
    return time.monotonic() - t0, r.status, text


def metrics():
    _, _, text = http("GET", "/metrics")
    keep = {}
    for line in text.splitlines():
        m = re.match(r"(vllm:(prefix_cache_hits|external_prefix_cache_hits)_total)\{[^}]*\} ([0-9.e+-]+)$", line)
        if m:
            keep[m.group(1)] = float(m.group(3))
    return keep


def memory(label):
    q = "memory.used,utilization.gpu,temperature.gpu,power.draw,pstate"
    gpu = [dict(zip(q.split(","), (v.strip() for v in row.split(","))))
           for row in subprocess.run(["nvidia-smi", f"--query-gpu={q}", "--format=csv,noheader,nounits"],
                                     capture_output=True, text=True).stdout.strip().splitlines()]
    mi = {}
    for line in open("/proc/meminfo"):
        k, v = line.split(":")
        if k in ("MemAvailable", "Shmem", "AnonPages", "Cached"):
            mi[k] = int(v.split()[0]) // 1024
    out("memory", label=label, gpu=gpu, meminfo_mib=mi)


def disks():
    """Sectors read and written per whole disk, from /proc/diskstats (512-byte units)."""
    d = {}
    for line in open("/proc/diskstats"):
        f = line.split()
        if DISKS.match(f[2]):
            d[f[2]] = (int(f[5]), int(f[9]))
    return d


def chat(prompt, max_tokens, label):
    """Streams one request; returns its text and logs TTFT and decode t/s."""
    body = {"model": MODEL, "messages": [{"role": "user", "content": prompt}], "max_tokens": max_tokens,
            "temperature": 0, "stream": True, "stream_options": {"include_usage": True},
            "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(BASE + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json"})
    t0 = time.monotonic(); first = None; usage = None; text = []
    with urllib.request.urlopen(req, timeout=900) as r:
        for raw in r:
            line = raw.decode().strip()
            if not line.startswith("data: ") or line == "data: [DONE]":
                continue
            ev = json.loads(line[6:])
            if ev.get("usage"):
                usage = ev["usage"]
            for ch in ev.get("choices", []):
                piece = (ch.get("delta") or {}).get("content")
                if piece:
                    first = first or time.monotonic()
                    text.append(piece)
    end = time.monotonic(); text = "".join(text)
    n = (usage or {}).get("completion_tokens", 0)
    out("chat", label=label, ttft_s=round((first or end) - t0, 3), total_s=round(end - t0, 3),
        prompt_tokens=(usage or {}).get("prompt_tokens"), completion_tokens=n,
        decode_tps=round((n - 1) / (end - first), 1) if first and n > 1 and end > first else None,
        sha=hashlib.sha256(text.encode()).hexdigest()[:12], text_head=text[:60])
    return text


def control(a, action, *args):
    """sleep / wake_up through HTTP (dev mode) or the gRPC Control service (vllm-control.py run in the container)."""
    if a.control == "http":
        path = (f"/sleep?level={a.level}&mode=wait&reset_connector={a.reset_connector}" if action == "sleep"
                else "/wake_up")
        dt, st, body = http("POST", path)
        return {"seconds": round(dt, 2), "status": st}
    script = Path(__file__).resolve().parent / "vllm-control.py"
    extra = ["--level", str(a.level), "--mode", "wait", "--reset-connector", a.reset_connector] if action == "sleep" else []
    with open(script) as f:
        r = subprocess.run(["docker", "exec", "-i", "lab-coder", "python3", "-", action, *extra],
                           stdin=f, capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def load_request(i, results):
    """One long generation for --load; records how it ended."""
    body = {"model": MODEL, "max_tokens": 1500, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False},
            "messages": [{"role": "user", "content": f"Write a long, detailed history of computing, part {i}. "
                                                     "Do not stop early."}]}
    req = urllib.request.Request(BASE + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"content-type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            res = json.loads(r.read())
        results.append({"i": i, "start": round(t0, 3), "end": round(time.time(), 3),
                        "finish_reason": res["choices"][0]["finish_reason"],
                        "completion_tokens": res["usage"]["completion_tokens"]})
    except Exception as e:   # an aborted request is a result here, not a crash
        results.append({"i": i, "start": round(t0, 3), "end": round(time.time(), 3), "error": repr(e)[:200]})


def checks(long_prompt, when):
    m0 = metrics()
    long_text = chat(long_prompt, 16, f"long-{when}")
    m1 = metrics()
    decode = chat("Write the numbers from 1 to 200 separated by commas, nothing else.", 512, f"decode-{when}")
    golden = [want in chat(q, 12, f"golden-{when}").lower() for q, want in GOLDEN]
    out("checks", when=when, long_right=LONG_RIGHT in long_text,
        long_prefix_hits={k.split(":")[1]: m1.get(k, 0) - m0.get(k, 0) for k in m1},
        decode_sha=hashlib.sha256(decode.encode()).hexdigest()[:12], golden_right=sum(golden), golden_total=len(golden))


def journal(*args):
    return subprocess.run(["journalctl", *args], capture_output=True, text=True).stdout


EVENTS = {"nvidia_suspend_start": r"Starting nvidia-suspend\.service", "nvidia_suspend_end": r"Finished nvidia-suspend\.service",
          "performing": r"Performing sleep operation", "returned": r"returned from sleep",
          "nvidia_resume_start": r"Starting nvidia-resume\.service", "nvidia_resume_end": r"Finished nvidia-resume\.service",
          "fans_resume_end": r"Finished fans-fixed-resume\.service"}


def suspend_cycle():
    """S3; returns once the system is back and the GPUs are resumed. Records user-space journal times (epoch):
    kernel lines are not used for timing, their clock does not run during S3."""
    cur = journal("-n0", "--show-cursor").split("cursor: ")[-1].strip()
    t_req = time.time()
    out("suspend_requested")
    subprocess.run(["sudo", "-n", "systemctl", "suspend"], check=True)
    while "Finished nvidia-resume.service" not in journal("--after-cursor", cur, "-u", "nvidia-resume.service", "-o", "cat"):
        time.sleep(0.5)
    ev = {}
    for line in journal("--after-cursor", cur, "-o", "short-unix").splitlines():
        for name, pat in EVENTS.items():
            if name not in ev and re.search(pat, line):
                ev[name] = float(line.split()[0])
    kernel = journal("--after-cursor", cur, "-k", "-o", "cat")
    out("suspend", t_request=round(t_req, 3), events={k: round(v, 3) for k, v in ev.items()},
        xid_nvrm=len(re.findall(r"Xid|NVRM", kernel)), warnings=len(re.findall(r"(?m)^WARNING", kernel)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cycles", type=int, default=1)
    ap.add_argument("--suspend", action="store_true")
    ap.add_argument("--no-vllm-sleep", action="store_true")
    ap.add_argument("--level", type=int, default=1)
    ap.add_argument("--reset-connector", default="false", choices=["true", "false"])
    ap.add_argument("--prompt-lines", type=int, default=2000)
    ap.add_argument("--pause", type=float, default=20)
    ap.add_argument("--idle-before", type=float, default=0)
    ap.add_argument("--load", type=int, default=0)
    ap.add_argument("--min-available-gb", type=float, default=0)
    ap.add_argument("--control", default="grpc", choices=["grpc", "http"],
                    help="grpc: the Control service (--grpc-port, no dev mode); http: dev mode's /sleep and /wake_up")
    a = ap.parse_args()

    # A long, fixed prompt: the same text every run, so prefix hits are comparable.
    lines = [f"Record {i:05d}: sensor {i % 97} read {(i * 7919) % 10007} at step {i * 3}." for i in range(a.prompt_lines)]
    long_prompt = "\n".join(lines) + "\n\nWhich record has the largest reading? Answer with its number only."

    if a.suspend:
        subprocess.run(["sudo", "-v"], check=True)   # the one password prompt; later calls use -n
    out("start", **vars(a))
    chat(long_prompt, 16, "long-warm")
    for c in range(1, a.cycles + 1):
        out("cycle", n=c)
        checks(long_prompt, "before")
        memory("after checks")
        if a.idle_before:
            out("idle", seconds=a.idle_before)
            t_end = time.monotonic() + a.idle_before
            while (left := t_end - time.monotonic()) > 0:   # GPU draw and P-state once a minute while idle
                time.sleep(min(60, left)); memory(f"idle {round(a.idle_before - max(left - 60, 0))} s")
        threads, results = [], []
        for i in range(a.load):
            threads.append(threading.Thread(target=load_request, args=(i, results))); threads[-1].start()
        if a.load:
            time.sleep(5)   # the generations are running when sleep is sent
        memory("awake")
        d0 = disks()
        if not a.no_vllm_sleep and a.min_available_gb:
            mi = {l.split(":")[0]: int(l.split()[1]) / 2**20 for l in open("/proc/meminfo")}
            # Before the first sleep the weights' host copy (~27 GB for f14) does not exist yet: it is allocated
            # now and kept. Anon pages under 20 GB = not allocated yet.
            if mi["AnonPages"] < 20 and mi["MemAvailable"] < a.min_available_gb:
                out("guard", msg="not enough host RAM for the weights' copy; no sleep",
                    available_gb=round(mi["MemAvailable"], 1), needed_gb=a.min_available_gb)
                return 2
        if not a.no_vllm_sleep:
            out("sleep", control=a.control, **control(a, "sleep"))
            memory("asleep")
        for t in threads:
            t.join()
        if a.load:
            out("load", requests=sorted(results, key=lambda r: r["i"]))
        if a.suspend:
            subprocess.run(["sudo", "-v"], check=True)   # keeps the cached credentials fresh
            suspend_cycle()
        d1 = disks()
        out("disk", window="sleep to resume", mib={k: {"read": round((d1[k][0] - d0[k][0]) / 2048, 1),
                                                       "written": round((d1[k][1] - d0[k][1]) / 2048, 1)} for k in d1})
        if not a.no_vllm_sleep:
            out("wake_up", control=a.control, **control(a, "wake_up"))
        out("serving")
        memory("woken")
        checks(long_prompt, "after")
        if c < a.cycles:
            time.sleep(a.pause)
    out("done")


if __name__ == "__main__":
    sys.exit(main())
