#!/usr/bin/env python3
"""Tests for node-power.py's parsing and deciding (no host access): python3 test_power.py"""
import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("power", Path(__file__).with_name("node-power.py"))
power = importlib.util.module_from_spec(spec); spec.loader.exec_module(power)


class Parsing(unittest.TestCase):
    def test_metrics(self):
        text = """# HELP x
vllm:num_requests_running{model_name="q",engine="0"} 2
vllm:num_requests_waiting{model_name="q",engine="0"} 1
vllm:num_requests_waiting_by_reason{model_name="q",engine="0",reason="capacity"} 5
vllm:prompt_tokens_total{model_name="q",engine="0"} 100
vllm:generation_tokens_total{model_name="q",engine="0"} 20
vllm:prompt_tokens_cached_total{model_name="q",engine="0"} 999
"""
        self.assertEqual(power.parse_metrics(text), {"running": 2.0, "waiting": 1.0, "tokens": 120.0})

    def test_sessions_only_class_user(self):
        text = """    160 1000 alice -    51798  user    -   no   -
    161 1000 alice -    51803  manager -   no   -
    170 1001 agent -    61000  user    -   no   -"""
        self.assertEqual(power.parse_sessions(text), [("160", "alice", "user"), ("170", "agent", "user")])

    def test_live_session(self):
        self.assertTrue(power.live_session("active\n"))
        self.assertTrue(power.live_session("online"))
        self.assertFalse(power.live_session("closing"))   # logged out, a nohup'ed backend keeps it
        self.assertFalse(power.live_session(""))

    def test_inhibitors_block_sleep_only(self):
        text = """Unattended Upgrades Shutdown 0 root 1824 unattended-upgr shutdown Stop ongoing upgrades delay
backup 1000 alice 4242 systemd-inhibit sleep:idle Backup running block
GNOME 1000 alice 4243 gsd handle-lid-switch Lid block"""
        self.assertEqual(len(power.parse_block_inhibitors(text)), 1)

    def test_package_manager(self):
        helper = "unattended-upgr /usr/bin/python3 /usr/share/unattended-upgrades/unattended-upgrade-shutdown --wait-for-signal"
        self.assertFalse(power.package_manager_running(helper + "\nsshd sshd: alice"))
        self.assertTrue(power.package_manager_running(helper + "\napt-get apt-get install x"))
        self.assertTrue(power.package_manager_running("unattended-upgr /usr/bin/python3 /usr/bin/unattended-upgrade"))

    def test_managed(self):
        self.assertFalse(power.managed(None)[0])
        self.assertFalse(power.managed({"args": ["--model", "/model"]})[0])
        self.assertTrue(power.managed({"args": ["--enable-sleep-mode", "--grpc-port", "50051"]})[0])


class Config(unittest.TestCase):
    def test_dropins_add_users_and_override(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "power.conf").write_text("MODE=dry-run\nIDLE_MINUTES=15  # comment\nACTIVE_USERS=alice\n")
            Path(d, "power.d").mkdir()
            Path(d, "power.d", "50-x.conf").write_text("ACTIVE_USERS=agent\nMODE=on\nUNKNOWN=1\n")
            cfg = power.load_config(Path(d, "power.conf"), Path(d, "power.d"))
        self.assertEqual((cfg["MODE"], cfg["IDLE_MINUTES"], cfg["ACTIVE_USERS"]), ("on", "15", "alice agent"))
        self.assertNotIn("UNKNOWN", cfg)


class Deciding(unittest.TestCase):
    def test_idle_and_min_awake(self):
        d = power.Decider(idle_s=900, min_awake_s=900, now=0)
        self.assertFalse(d.tick(600, []))            # idle 10 min
        self.assertFalse(d.tick(800, ["ssh"]))       # busy: the idle clock restarts
        self.assertFalse(d.tick(1600, []))           # 800 s idle
        self.assertTrue(d.tick(1700, []))            # 900 s idle, 1700 s awake
        d.woke(2000)
        self.assertFalse(d.tick(2800, []))           # idle 800 s after the wake
        self.assertTrue(d.tick(2900, []))

    def test_min_awake_longer_than_idle(self):
        d = power.Decider(idle_s=60, min_awake_s=900, now=0)
        self.assertFalse(d.tick(120, []))
        self.assertTrue(d.tick(900, []))


class Looking(unittest.TestCase):
    def test_loading_is_a_note_not_an_error(self):
        saved = power.container, power.vllm_ready, power.control
        power.container = lambda name: {"id": "x", "args": ["--enable-sleep-mode", "--grpc-port", "50051"],
                                        "networks": []}
        power.vllm_ready = lambda cfg: False
        power.control = lambda *a: self.fail("gRPC asked while vLLM loads")
        try:
            d = power.Decider(idle_s=900, min_awake_s=900, now=0)
            seen, due = power.look({"MODE": "on", "CONTAINER": "lab-coder"}, d, {"tokens": 5, "act": True})
        finally:
            power.container, power.vllm_ready, power.control = saved
        self.assertFalse(due)
        self.assertEqual(seen["why_not"], "vllm not ready (loading?)")


if __name__ == "__main__":
    unittest.main()
