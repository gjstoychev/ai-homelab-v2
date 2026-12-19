#!/usr/bin/env python3
"""Wall power of a node from its Tapo P110 plug, read over the LAN (python-kasa, KLAP). One JSON line a poll:
local time with offset, power in W, voltage, current, how long the poll took, and a free label for the state.

Credentials: KASA_USERNAME / KASA_PASSWORD in the environment (the Tapo app's TP-Link account; keep them in a file
only you can read and load it with `set -a; . <file>; set +a`). The app's "Third-Party Compatibility" must be on.
Read only: nothing is switched. The plug keeps one local session: run one client at a time.

Usage: plug-log.py <host> [--interval 1] [--label idle] [--seconds N] [--out file.jsonl] [--brief]   Ctrl-C stops.
Needs python-kasa (tested with 0.13.0), e.g. `uv run --with python-kasa==0.13.0 python plug-log.py ...`.
"""
import argparse
import asyncio
import json
import os
import sys
import time
from datetime import datetime

from kasa import Discover, Module


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("host")
    ap.add_argument("--interval", type=float, default=1.0)
    ap.add_argument("--label", default="")
    ap.add_argument("--seconds", type=float, default=0, help="stop after this long; 0 = until Ctrl-C")
    ap.add_argument("--out", help="append JSON lines here as well as to stdout")
    ap.add_argument("--brief", action="store_true", help="stdout: time and watts only, for watching live")
    a = ap.parse_args()
    user, pw = os.environ.get("KASA_USERNAME"), os.environ.get("KASA_PASSWORD")
    if not user or not pw:
        sys.exit("KASA_USERNAME and KASA_PASSWORD must be set")
    dev = await Discover.discover_single(a.host, username=user, password=pw)
    await dev.update()
    energy = dev.modules[Module.Energy]
    out = open(a.out, "a", buffering=1) if a.out else None
    start = time.monotonic()
    try:
        while not a.seconds or time.monotonic() - start < a.seconds:
            t0 = time.monotonic()
            row = {"ts": datetime.now().astimezone().isoformat(timespec="milliseconds"), "label": a.label}
            try:
                s = await energy.get_status()
                row |= {"power_w": s.power, "voltage_v": s.voltage, "current_a": s.current}
            except Exception as e:  # keep logging through a dropped poll
                row["error"] = f"{type(e).__name__}: {e}"
            row["poll_s"] = round(time.monotonic() - t0, 3)
            line = json.dumps(row)
            if a.brief:
                w = row.get("power_w")
                print(row["ts"][11:19], f"{w:7.1f} W" if w is not None else row["error"], flush=True)
            else:
                print(line, flush=True)
            if out:
                out.write(line + "\n")
            await asyncio.sleep(max(0.0, a.interval - (time.monotonic() - t0)))
    finally:
        if out:
            out.close()
        await dev.disconnect()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
