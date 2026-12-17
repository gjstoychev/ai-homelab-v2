#!/usr/bin/env python3
"""CSV tables from the raw lines of sleep-cycle.py (the node) and wake-node.py (the waker), joined by cycle number.

  python3 tools/to-csv.py data/raw > data/cycles.csv
  python3 tools/to-csv.py data/raw --samples > data/gpu-memory-samples.csv

cycles.csv: one row per cycle of every run (`<run>-node.jsonl`, plus `<run>-waker.jsonl` when the node was woken by
a magic packet). Times between the two machines use both clocks (NTP on both). gpu-memory-samples.csv: every GPU and
host memory sample the node script took (label = when). Standard library only.
"""
import csv
import json
import sys
from pathlib import Path

COLS = ["run", "cycle", "suspend", "vllm_sleep", "level", "control", "idle_before_s", "load_done_total",
        "vllm_sleep_s", "vram_asleep_mib", "nvidia_suspend_s", "written_mib", "read_mib", "wake_up_s",
        "packet_to_user_space_s", "packet_to_port_s", "packet_to_serving_s", "packet_to_answer_s",
        "ttft_long_after_s", "prefix_tokens_from_offload_after", "decode_before_tps", "decode_after_tps",
        "same_decode", "golden_before", "golden_after", "xid_nvrm"]


def load(path):
    return [json.loads(l) for l in open(path) if l.strip().startswith("{")] if path.exists() else []


def gpus(r):
    """GPU samples; the first runs logged only "index, MiB used" strings."""
    return r.get("gpu") or [{"memory.used": str(v).split(",")[-1].strip()} for v in r.get("gpu_mib", [])]


def cycles(run, node, waker):
    packets = {r.get("cycle", 1): r for r in waker if r["kind"] == "magic_packet"}
    ports = {r.get("cycle", 1): r for r in waker if r["kind"] == "port"}
    start = next((r for r in node if r["kind"] == "start"), {})
    out, cur = [], None
    one_cycle = not any(r["kind"] == "cycle" for r in node)   # the first runs had no cycle lines
    for r in node:
        k = r["kind"]
        if k == "cycle" or (k == "start" and one_cycle):
            cur = {"run": run, "cycle": r.get("n", 1), "suspend": start.get("suspend", any(x["kind"] == "resumed" for x in node)),
                   "vllm_sleep": not start.get("no_vllm_sleep", False), "level": start.get("level"),
                   "control": start.get("control", "http")}
            out.append(cur)
        elif cur is None:
            continue
        elif k == "memory" and r["label"] == "asleep":
            g = gpus(r)
            cur["vram_asleep_mib"] = max(float(x["memory.used"]) for x in g)
        elif k == "idle":
            cur["idle_before_s"] = r["seconds"]
        elif k == "load":
            ok = [q for q in r["requests"] if "finish_reason" in q]
            cur["load_done_total"] = f"{len(ok)}/{len(r['requests'])}"
        elif k == "sleep":
            cur["vllm_sleep_s"] = r["seconds"]
        elif k == "suspend":
            ev = r["events"]
            cur["nvidia_suspend_s"] = round(ev["nvidia_suspend_end"] - ev["nvidia_suspend_start"], 3)
            cur["_returned"] = ev["returned"]; cur["xid_nvrm"] = r["xid_nvrm"]
        elif k == "disk":
            cur["written_mib"] = round(sum(v["written"] for v in r["mib"].values()), 1)
            cur["read_mib"] = round(sum(v["read"] for v in r["mib"].values()), 1)
        elif k == "resumed":   # first runs: the time user space ran again
            cur["_returned"] = r["t"]
        elif k == "wake_up":
            cur["wake_up_s"] = r["seconds"]
        elif k == "serving":
            cur["_serving"] = r["t"]
        elif k == "chat" and r["label"] in ("long-after", "long-after-wake") and "_answer" not in cur:
            cur["_answer"] = r["t"]; cur["ttft_long_after_s"] = r["ttft_s"]
        elif k == "chat" and r["label"] in ("decode-before", "decode-after"):
            cur[r["label"].replace("-", "_") + "_tps"] = r["decode_tps"]
        elif k == "checks":
            cur[f"golden_{r['when']}"] = f'{r["golden_right"]}/{r["golden_total"]}'
            cur[f"_sha_{r['when']}"] = r["decode_sha"]
            if r["when"] == "after":
                cur["prefix_tokens_from_offload_after"] = r["long_prefix_hits"].get("external_prefix_cache_hits_total")
    for c in out:
        p = packets.get(c["cycle"])
        if p:
            for name, key in (("packet_to_user_space_s", "_returned"), ("packet_to_serving_s", "_serving"),
                              ("packet_to_answer_s", "_answer")):
                if key in c:
                    c[name] = round(c[key] - p["t"], 2)
            if c["cycle"] in ports:
                c["packet_to_port_s"] = ports[c["cycle"]]["seconds_after_packet"]
        if "_sha_before" in c and "_sha_after" in c:
            c["same_decode"] = c["_sha_before"] == c["_sha_after"]
    return out


def samples(run, node):
    for r in node:
        if r["kind"] != "memory":
            continue
        mem = r.get("meminfo_mib", {})
        for i, g in enumerate(gpus(r)):
            yield {"run": run, "t": r["t"], "label": r["label"], "gpu": i, "vram_used_mib": g.get("memory.used"),
                   "util_pct": g.get("utilization.gpu"), "temp_c": g.get("temperature.gpu"),
                   "power_w": g.get("power.draw"), "pstate": g.get("pstate"),
                   "host_available_mib": mem.get("MemAvailable"), "host_anon_mib": mem.get("AnonPages"),
                   "host_shmem_mib": mem.get("Shmem"), "host_cached_mib": mem.get("Cached")}


def main(raw, want_samples):
    runs = sorted(p for p in Path(raw).glob("*.jsonl") if not p.name.endswith("-waker.jsonl"))
    rows, cols = [], COLS
    for p in runs:
        run = p.name.removesuffix(".jsonl").removesuffix("-node")
        node = load(p)
        if want_samples:
            rows += list(samples(run, node))
        else:
            rows += cycles(run, node, load(p.with_name(run + "-waker.jsonl")))
    if want_samples:
        cols = list(rows[0])
    w = csv.DictWriter(sys.stdout, fieldnames=cols, extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    w.writerows(rows)


if __name__ == "__main__":
    main(sys.argv[1], "--samples" in sys.argv[2:])
