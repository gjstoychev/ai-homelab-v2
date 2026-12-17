#!/usr/bin/env python3
"""Wake-on-connect proxy on the control plane: the gateway (LiteLLM) reaches a node's vLLM through it.

  wake-proxy.py [/etc/wake-proxy/wake-proxy.toml]

A plain TCP proxy, one listening port per node. Each new connection is passed on at once when the node's vLLM is
known awake (checked through its /metrics, `vllm:engine_sleep_state{sleep_state="awake"} 1`, cached a few
seconds). Otherwise the connection is held: the magic packet goes out (again every 10 s), the proxy waits until
vLLM reports awake (the node's power manager wakes it right after the resume), then connects and passes the bytes
through. Concurrent connections share one wake. Only the gateway comes this way, so only model requests wake a node;
monitoring reads the node directly. No HTTP is parsed. Standard library only (Python 3.11+).

Config (TOML): listen_host; [nodes.<name>] listen_port, upstream ("host:port", the node's forwarder), mac, iface
(for the broadcast address), metrics_url. Logs to stdout (journal tag wake-proxy).
"""
import asyncio
import re
import socket
import subprocess
import sys
import time
import tomllib
import urllib.request

READY_CACHE_S = 5
WAKE_TIMEOUT_S = 180
RESEND_S = 10


def log(msg, **kw):
    print(msg + "".join(f" {k}={v}" for k, v in kw.items()), flush=True)


def vllm_awake(metrics_text):
    """True when vLLM reports itself awake (sleep_state="awake" is 1)."""
    m = re.search(r'^vllm:engine_sleep_state\{[^}]*sleep_state="awake"[^}]*\} ([0-9.]+)$', metrics_text, re.M)
    return bool(m) and float(m.group(1)) == 1.0


def magic_packet(mac):
    return b"\xff" * 6 + bytes.fromhex(mac.replace(":", "").replace("-", "")) * 16


def broadcast_address(iface):
    f = subprocess.run(["ip", "-4", "addr", "show", iface], capture_output=True, text=True).stdout.split()
    return f[f.index("brd") + 1]


class Node:
    def __init__(self, name, cfg):
        self.name = name
        self.host, port = cfg["upstream"].rsplit(":", 1)
        self.port = int(port)
        self.metrics_url = cfg["metrics_url"]
        self.packet = magic_packet(cfg["mac"])
        self.iface = cfg.get("iface", "eno1")
        self.awake_until = 0.0
        self.waking = None   # the shared wake, while one runs

    def _check(self):
        try:
            with urllib.request.urlopen(self.metrics_url, timeout=2) as r:
                return vllm_awake(r.read().decode())
        except OSError:
            return False

    def _send_packet(self):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            s.sendto(self.packet, (broadcast_address(self.iface), 9))

    async def ready(self):
        if time.monotonic() < self.awake_until:
            return True
        if await asyncio.to_thread(self._check):
            self.awake_until = time.monotonic() + READY_CACHE_S
            return True
        if self.waking is None:
            self.waking = asyncio.ensure_future(self._wake())
        try:
            return await asyncio.shield(self.waking)
        finally:
            if self.waking is not None and self.waking.done():
                self.waking = None

    async def _wake(self):
        t0 = time.monotonic(); last_sent = 0.0
        log("wake", node=self.name)
        while time.monotonic() - t0 < WAKE_TIMEOUT_S:
            if time.monotonic() - last_sent >= RESEND_S:
                await asyncio.to_thread(self._send_packet); last_sent = time.monotonic()
            if await asyncio.to_thread(self._check):
                self.awake_until = time.monotonic() + READY_CACHE_S
                log("awake", node=self.name, after_s=f"{time.monotonic() - t0:.1f}")
                return True
            await asyncio.sleep(1)
        log("wake failed", node=self.name, after_s=WAKE_TIMEOUT_S)
        return False


async def pipe(reader, writer):
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    except (ConnectionError, asyncio.CancelledError):
        pass
    finally:
        try:
            writer.close()
        except Exception:
            pass


def handler(node):
    async def handle(client_r, client_w):
        if not await node.ready():
            client_w.close()   # LiteLLM sees a closed connection and reports the error
            return
        try:
            up_r, up_w = await asyncio.open_connection(node.host, node.port)
        except OSError as e:
            node.awake_until = 0.0
            log("upstream refused", node=node.name, error=e.__class__.__name__)
            client_w.close()
            return
        await asyncio.gather(pipe(client_r, up_w), pipe(up_r, client_w))
    return handle


def listener(host, port):
    """A listening socket that may bind before its address exists (the Docker bridge comes up after us)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.setsockopt(socket.IPPROTO_IP, getattr(socket, "IP_FREEBIND", 15), 1)
    s.bind((host, port)); s.listen(128); s.setblocking(False)
    return s


async def main(path):
    cfg = tomllib.loads(open(path).read())
    servers = []
    for name, ncfg in cfg["nodes"].items():
        node = Node(name, ncfg)
        servers.append(await asyncio.start_server(handler(node), sock=listener(cfg["listen_host"], ncfg["listen_port"])))
        log("listen", node=name, port=ncfg["listen_port"], upstream=ncfg["upstream"])
    await asyncio.gather(*(s.serve_forever() for s in servers))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "/etc/wake-proxy/wake-proxy.toml"))
