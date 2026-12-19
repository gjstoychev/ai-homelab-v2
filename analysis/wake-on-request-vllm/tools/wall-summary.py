#!/usr/bin/env python3
"""Wall power per state and per load phase, from a directory of plug-log.py output (2026-12-19).

Inputs in <dir>: windows.csv (state, plug file, start, end as HH:MM:SS, the GPUs' W if known, note), events.jsonl
and bench.jsonl (wall-bench.sh: phase start/end, output t/s), wall-gpu-*.csv (nvidia-smi each second during the
phases; summed over both cards), and the plug files. Phases are read from evening.jsonl. The 20 s pauses between
phases, minus 5 s at each edge, make the "right after load" row.

Output: a Markdown table on stdout and wall-power.csv in <dir>. Usage: wall-summary.py <dir>
"""
import csv
import glob
import json
import statistics as st
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path


def epoch(s):
    return datetime.fromisoformat(s).timestamp()


def main():
    d = Path(sys.argv[1])
    plug = {}
    for f in glob.glob(str(d / "*.jsonl")):
        if Path(f).name in ("events.jsonl", "bench.jsonl"):
            continue
        plug[Path(f).name] = [(epoch(r["ts"]), r["ts"][11:19], r["power_w"])
                              for r in map(json.loads, open(f)) if r.get("power_w") is not None]
    day = next(iter(plug.values()))[0]
    gpu = defaultdict(float)
    for f in glob.glob(str(d / "wall-gpu-*.csv")):
        for line in open(f):
            t, _i, _p, w, *_ = [x.strip() for x in line.split(",")]
            try:
                gpu[int(datetime.strptime(t, "%Y/%m/%d %H:%M:%S.%f").timestamp())] += float(w.split()[0])
            except ValueError:
                pass
    rows = []

    def add(state, samples, gpus_w=None, tps=None, note=""):
        w = [p for _, _, p in samples]
        wm = st.mean(w)
        rows.append({"state": state, "seconds": len(w), "wall_w_mean": round(wm, 1),
                     "wall_w_median": round(st.median(w), 1), "wall_w_min": round(min(w), 1),
                     "wall_w_max": round(max(w), 1), "energy_wh": round(sum(w) / 3600, 2),
                     "gpus_w": "" if gpus_w is None else round(gpus_w, 1),
                     "rest_w": "" if gpus_w is None else round(wm - gpus_w, 1),
                     "output_tps": "" if tps is None else tps,
                     "wall_j_per_token": "" if not tps else round(wm / tps, 2), "note": note})

    for r in csv.DictReader(open(d / "windows.csv")):
        s = [x for x in plug[r["file"]] if r["start"] <= x[1] <= r["end"]]
        add(r["state"], s, float(r["gpus_w"]) if r["gpus_w"] else None, note=r["note"])

    starts, phases = {}, []
    for r in map(json.loads, open(d / "events.jsonl")):
        kind, _, label = r["event"].partition(" ")
        if kind == "start":
            starts[label] = epoch(r["ts"])
        elif kind == "end" and label in starts:
            phases.append((label, starts[label], epoch(r["ts"])))
    bench = {r["label"]: r for r in map(json.loads, open(d / "bench.jsonl"))}
    ev = plug["evening.jsonl"]

    def gmean(a, b):
        g = [gpu[s] for s in range(int(a), int(b) + 1) if s in gpu]
        return st.mean(g) if g else None

    for label, a, b in phases:
        add(label, [x for x in ev if a <= x[0] <= b], gmean(a, b), bench[label]["aggregate_output_tps"],
            "agentload.py, mean over the phase incl. prefill and turn gaps")
    gaps = [(e + 5, s2 - 5) for (_, _, e), (_, s2, _) in zip(phases, phases[1:])]
    s = [x for x in ev for a, b in gaps if a <= x[0] <= b]
    g = [gpu[k] for a, b in gaps for k in range(int(a), int(b) + 1) if k in gpu]
    add("Idle right after load (pauses between phases)", s, st.mean(g), note="GPUs still in P1-P2")

    out = d / "wall-power.csv"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    cols = ["state", "seconds", "wall_w_mean", "wall_w_max", "gpus_w", "rest_w", "output_tps", "wall_j_per_token"]
    print("| " + " | ".join(cols) + " |")
    print("|" + "---|" * len(cols))
    for r in rows:
        print("| " + " | ".join(str(r[c]) for c in cols) + " |")
    print(f"\n{out}", file=sys.stderr)


if __name__ == "__main__":
    main()
