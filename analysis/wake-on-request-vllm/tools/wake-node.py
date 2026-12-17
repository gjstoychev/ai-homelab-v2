#!/usr/bin/env python3
"""The waker's side of S3 cycles, run on another machine on the same LAN: per cycle, wait until the node leaves the
network, wait, send the magic packet, time its return.

  python3 wake-node.py <node> --mac <aa:bb:cc:dd:ee:ff> --port <tcp port> [--iface eno1] [--cycles 1]
                       [--asleep-for 30] > waker.jsonl

The packet goes to the interface's broadcast address, UDP port 9 (no root needed). Up and down are judged by a TCP
connect to --port on the node (here a socket-activated forwarder in front of vLLM: it answers once the node's user
space runs, whether vLLM is ready or not). Standard library only.
"""
import argparse
import json
import socket
import subprocess
import sys
import time


def out(kind, **kw):
    print(json.dumps({"t": round(time.time(), 3), "kind": kind, **kw}), flush=True)


def tcp(ip, port):
    try:
        socket.create_connection((ip, port), timeout=1).close()
        return True
    except OSError:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("node")
    ap.add_argument("--mac", required=True)
    ap.add_argument("--iface", default="eno1")
    ap.add_argument("--cycles", type=int, default=1)
    ap.add_argument("--asleep-for", type=float, default=30)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--wait-down", type=float, default=1200)
    a = ap.parse_args()

    mac = a.mac
    ip = socket.gethostbyname(a.node)
    addr = subprocess.run(["ip", "-4", "addr", "show", a.iface], capture_output=True, text=True).stdout.split()
    brd = addr[addr.index("brd") + 1]
    packet = b"\xff" * 6 + bytes.fromhex(mac.replace(":", "")) * 16
    out("armed", node=a.node, cycles=a.cycles)

    for c in range(1, a.cycles + 1):
        t0 = time.monotonic(); misses = 0
        while misses < 3:
            if time.monotonic() - t0 > a.wait_down:
                out("error", cycle=c, msg="node did not go down"); return 1
            misses = 0 if tcp(ip, a.port) else misses + 1
            time.sleep(0.5)
        out("down", cycle=c)
        time.sleep(a.asleep_for)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            s.sendto(packet, (brd, 9))
        t_wol = time.monotonic(); out("magic_packet", cycle=c)
        while not tcp(ip, a.port):
            if time.monotonic() - t_wol > 180:
                out("error", cycle=c, msg="no answer 180 s after the packet"); return 1
            time.sleep(0.2)
        out("port", cycle=c, seconds_after_packet=round(time.monotonic() - t_wol, 1))
    out("done")


if __name__ == "__main__":
    sys.exit(main())
