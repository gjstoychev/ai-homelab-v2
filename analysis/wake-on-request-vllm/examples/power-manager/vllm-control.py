#!/usr/bin/env python3
"""vLLM's gRPC Control service (Rust frontend, --grpc-port): sleep, wake_up, is_sleeping.

  vllm-control.py [--target 127.0.0.1:50051] is_sleeping
  vllm-control.py sleep [--level 1] [--mode wait] [--reset-connector false]
  vllm-control.py wake_up

Messages from rust/proto/control.proto (package vllm, service Control; read at vLLM main 2026-12-16, the image's
own commit f247de72 is not public): SleepRequest {optional uint32 level = 1; PauseMode mode = 2; optional bool
reset_connector = 3}, WakeUpRequest {repeated string tags = 1}, IsSleepingResponse {bool sleeping = 1}; PauseMode
ABORT 1, WAIT 2, KEEP 3. The few fields are encoded by hand, so no generated code is needed; transport is grpcio
(present in the vLLM image: run it there, e.g. `docker exec -i lab-coder python3 - is_sleeping < vllm-control.py`).
Prints one JSON line.
"""
import argparse
import json
import sys
import time

import grpc

MODES = {"abort": 1, "wait": 2, "keep": 3}


def varint(n):
    out = b""
    while True:
        b = n & 0x7F; n >>= 7
        out += bytes([b | (0x80 if n else 0)])
        if not n:
            return out


def field_varint(num, value):
    return varint(num << 3) + varint(value)


def call(channel, method, request, timeout):
    rpc = channel.unary_unary(f"/vllm.Control/{method}",
                              request_serializer=lambda b: b, response_deserializer=lambda b: b)
    return rpc(request, timeout=timeout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["sleep", "wake_up", "is_sleeping"])
    ap.add_argument("--target", default="127.0.0.1:50051")
    ap.add_argument("--level", type=int, default=1)
    ap.add_argument("--mode", default="wait", choices=MODES)
    ap.add_argument("--reset-connector", default="false", choices=["true", "false"])
    ap.add_argument("--timeout", type=float, default=600)
    a = ap.parse_args()

    with grpc.insecure_channel(a.target) as ch:
        t0 = time.monotonic()
        if a.action == "sleep":
            req = (field_varint(1, a.level) + field_varint(2, MODES[a.mode])
                   + field_varint(3, a.reset_connector == "true"))
            call(ch, "Sleep", req, a.timeout); result = {}
        elif a.action == "wake_up":
            call(ch, "WakeUp", b"", a.timeout); result = {}
        else:
            resp = call(ch, "IsSleeping", b"", a.timeout)
            result = {"sleeping": resp == field_varint(1, 1)}   # false is the empty message
        print(json.dumps({"action": a.action, "seconds": round(time.monotonic() - t0, 3), **result}))


if __name__ == "__main__":
    sys.exit(main())
