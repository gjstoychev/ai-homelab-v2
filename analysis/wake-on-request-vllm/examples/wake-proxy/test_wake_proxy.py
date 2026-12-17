#!/usr/bin/env python3
"""Tests for wake-proxy.py (no network): python3 test_wake_proxy.py"""
import asyncio
import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("wp", Path(__file__).with_name("wake-proxy.py"))
wp = importlib.util.module_from_spec(spec); spec.loader.exec_module(wp)


class Parsing(unittest.TestCase):
    def test_awake(self):
        awake = 'vllm:engine_sleep_state{model_name="q",engine="0",sleep_state="awake"} 1\n' \
                'vllm:engine_sleep_state{model_name="q",engine="0",sleep_state="weights_offloaded"} 0\n'
        asleep = awake.replace('"awake"} 1', '"awake"} 0').replace('offloaded"} 0', 'offloaded"} 1')
        self.assertTrue(wp.vllm_awake(awake))
        self.assertFalse(wp.vllm_awake(asleep))
        self.assertFalse(wp.vllm_awake("vllm:num_requests_running 0\n"))   # no sleep metric: not trusted

    def test_magic_packet(self):
        p = wp.magic_packet("00:11:22:33:44:55")
        self.assertEqual(len(p), 102)
        self.assertEqual(p[:6], b"\xff" * 6)
        self.assertEqual(p[6:12], bytes.fromhex("001122334455"))


class SharedWake(unittest.TestCase):
    def test_concurrent_connections_share_one_wake(self):
        node = wp.Node("x", {"upstream": "h:1", "metrics_url": "u", "mac": "00:11:22:33:44:55"})
        calls = {"check": 0, "sent": 0}

        def check():
            calls["check"] += 1
            return calls["sent"] > 0 and calls["check"] > 3   # asleep until a packet went out, then awake
        node._check = check
        node._send_packet = lambda: calls.__setitem__("sent", calls["sent"] + 1)
        wp.asyncio.sleep = lambda s, _real=asyncio.sleep: _real(0)   # no real waiting in the test

        async def run():
            return await asyncio.gather(*(node.ready() for _ in range(5)))
        self.assertEqual(asyncio.run(run()), [True] * 5)
        self.assertEqual(calls["sent"], 1)


if __name__ == "__main__":
    unittest.main()
