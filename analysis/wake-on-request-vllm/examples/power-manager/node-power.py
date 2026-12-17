#!/usr/bin/env python3
"""The node's power manager: it sleeps (S3) when nothing uses it, with vLLM asleep first.

  node-power.py            # the service (root): every TICK_SECONDS, decide and act
  node-power.py --once     # one look, no action: what it sees and what it would do (any user in `docker`)

Managed only while the vLLM container (CONTAINER) runs with `--enable-sleep-mode` and `--grpc-port` in its args;
with any other profile, or no stack, it does nothing. The node is busy while any of these holds:
vLLM has running or waiting requests or its token counters moved since the last look; a login session of class
`user` is active or online (SSH included; a logged-out one left `closing` by a process it started does not count); a process of a user in ACTIVE_USERS runs; a GPU process outside the container runs;
apt/dpkg/unattended-upgrade runs; a `block` inhibitor for sleep is held. After IDLE_MINUTES without any, and at least
MIN_AWAKE_MINUTES after the last wake, it (MODE=on) checks that the container is alone on its Docker networks,
puts vLLM to sleep over gRPC (level 1, wait, the KV offload kept), checks again for requests, then `systemctl
suspend`; after the resume, once nvidia-resume has run, it wakes vLLM. MODE=dry-run only looks and logs ("would
sleep", what it would heal): it never acts, so manual tests are not disturbed. With MODE=on, every look also wakes a vLLM found asleep while the node is up (e.g. resumed by the power button) and, if the
HTTP API's /checkpoint/status is not `running`, restores it (that route is open to every client of the port).

Config: /etc/node-power/power.conf, then /etc/node-power/power.d/*.conf (KEY=VALUE; ACTIVE_USERS adds up). Logs go to
stdout (the journal, tag node-power); state to /run/node-power/state.json. Standard library only; the
gRPC client (vllm-control.py) runs inside the container, which has grpcio.
"""
import argparse
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULTS = {"MODE": "dry-run", "IDLE_MINUTES": "15", "MIN_AWAKE_MINUTES": "15", "TICK_SECONDS": "15",
            "CONTAINER": "lab-coder", "HTTP_BASE": "http://127.0.0.1:8102", "GRPC_TARGET": "127.0.0.1:50051",
            "CHECKPOINT_RESTORE": "1", "RESUME_TIMEOUT_SECONDS": "180", "ACTIVE_USERS": ""}


def log(msg, **kw):
    print(msg + "".join(f" {k}={v}" for k, v in kw.items()), flush=True)


def load_config(main="/etc/node-power/power.conf", dropins="/etc/node-power/power.d"):
    cfg = dict(DEFAULTS); users = []
    files = [Path(main)] + sorted(Path(dropins).glob("*.conf")) if Path(dropins).is_dir() else [Path(main)]
    for f in files:
        if not f.is_file():
            continue
        for line in f.read_text().splitlines():
            line = line.split("#", 1)[0].strip()
            if "=" not in line:
                continue
            k, v = (x.strip() for x in line.split("=", 1))
            if k == "ACTIVE_USERS":
                users += v.split()
            elif k in DEFAULTS:
                cfg[k] = v
    cfg["ACTIVE_USERS"] = " ".join(dict.fromkeys(users))
    return cfg


def sh(*cmd, timeout=30, stdin=None):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, stdin=stdin)
    return r.returncode, r.stdout


# --- what the node is doing -------------------------------------------------------------------------------------

def parse_metrics(text):
    """running and waiting requests, and a token counter that moves with any request (prompt + generation)."""
    out = {"running": 0.0, "waiting": 0.0, "tokens": 0.0}
    for line in text.splitlines():
        m = re.match(r"(vllm:[a-z_]+)(\{[^}]*\})? ([0-9.e+-]+)$", line)
        if not m:
            continue
        name, value = m.group(1), float(m.group(3))
        if name == "vllm:num_requests_running":
            out["running"] += value
        elif name == "vllm:num_requests_waiting":
            out["waiting"] += value
        elif name in ("vllm:prompt_tokens_total", "vllm:generation_tokens_total"):
            out["tokens"] += value
    return out


def parse_sessions(text):
    """loginctl list-sessions --no-legend: (session, user, class) for class `user` (SSH and console logins)."""
    rows = []
    for line in text.splitlines():
        f = line.split()
        if len(f) >= 6 and f[5] == "user":
            rows.append((f[0], f[2], f[5]))
    return rows


def live_session(state):
    """loginctl's State: `active` or `online` is a login in use; `closing` is one already logged out."""
    return state.strip() in ("active", "online")


def parse_block_inhibitors(text):
    """systemd-inhibit --list --no-legend: lines whose mode is `block` and whose `what` includes sleep."""
    return [l.strip() for l in text.splitlines() if l.rstrip().endswith(" block") and "sleep" in l]


def package_manager_running(ps_text):
    """ps -eo comm=,args=: apt, dpkg or an unattended upgrade (not its always-running shutdown helper)."""
    for line in ps_text.splitlines():
        f = line.split(None, 1)
        if not f:
            continue
        comm, args = f[0], (f[1] if len(f) > 1 else "")
        if comm in ("apt", "apt-get", "aptitude", "dpkg") or (comm == "unattended-upgr" and "shutdown" not in args):
            return True
    return False


def container(name):
    """id, args, networks of a running container, or None."""
    rc, out = sh("docker", "inspect", name)
    if rc != 0:
        return None
    c = json.loads(out)[0]
    if not c["State"]["Running"]:
        return None
    return {"id": c["Id"], "args": c["Args"], "networks": list(c["NetworkSettings"]["Networks"])}


def managed(info):
    if info is None:
        return False, "no coder container"
    if "--enable-sleep-mode" not in info["args"] or "--grpc-port" not in info["args"]:
        return False, "the running profile has no sleep mode or gRPC control"
    return True, ""


def network_peers(info):
    """Other containers on the container's Docker networks (they could reach the gRPC port)."""
    peers = []
    for net in info["networks"]:
        rc, out = sh("docker", "network", "inspect", net, "--format", "{{json .Containers}}")
        if rc == 0:
            peers += [v["Name"] for k, v in (json.loads(out) or {}).items() if k != info["id"]]
    return peers


def busy_reasons(cfg, info, last_tokens):
    """Why the node is not idle (empty list: idle), and the token counter for the next look."""
    reasons = []
    try:
        with urllib.request.urlopen(cfg["HTTP_BASE"] + "/metrics", timeout=10) as r:
            m = parse_metrics(r.read().decode())
        if m["running"] or m["waiting"]:
            reasons.append(f"vllm running={m['running']:.0f} waiting={m['waiting']:.0f}")
        if last_tokens is not None and m["tokens"] != last_tokens:
            reasons.append("vllm tokens moved")
        tokens = m["tokens"]
    except OSError as e:
        reasons.append(f"vllm metrics unreadable ({e.__class__.__name__})"); tokens = last_tokens
    _, out = sh("loginctl", "list-sessions", "--no-legend")
    for sid, user, _ in parse_sessions(out):
        # a logged-out session stays `closing` while processes it started live on (e.g. a backend started with
        # setsid nohup from an SSH login): only `active` and `online` sessions are someone working
        _, state = sh("loginctl", "show-session", sid, "-p", "State", "--value")
        if live_session(state):
            reasons.append(f"session {sid} of {user}")
    for user in cfg["ACTIVE_USERS"].split():
        rc, out = sh("ps", "-u", user, "-o", "comm=")
        procs = [p for p in out.split() if p not in ("systemd", "(sd-pam)")]
        if procs:
            reasons.append(f"{len(procs)} processes of {user}")
    _, out = sh("nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader")
    for pid in out.split():
        try:
            if info["id"] not in Path(f"/proc/{pid}/cgroup").read_text():
                reasons.append(f"GPU process {pid} outside {cfg['CONTAINER']}")
        except OSError:
            pass
    _, out = sh("ps", "-eo", "comm=,args=")
    if package_manager_running(out):
        reasons.append("apt/dpkg running")
    _, out = sh("systemd-inhibit", "--list", "--no-legend")
    reasons += [f"inhibitor: {l[:60]}" for l in parse_block_inhibitors(out)]
    return reasons, tokens


# --- acting ----------------------------------------------------------------------------------------------------

def control(cfg, action, *args):
    """vllm-control.py inside the container (it has grpcio)."""
    with open(HERE / "vllm-control.py") as f:
        rc, out = sh("docker", "exec", "-i", cfg["CONTAINER"], "python3", "-", action, "--target", cfg["GRPC_TARGET"],
                     *args, stdin=f, timeout=900)
    if rc != 0:
        raise RuntimeError(f"vllm-control {action} failed")
    return json.loads(out)


def vllm_ready(cfg):
    """/health answers 200 once vLLM serves, asleep or not; before that (loading) the gRPC calls fail too."""
    try:
        with urllib.request.urlopen(cfg["HTTP_BASE"] + "/health", timeout=10) as r:
            return r.status == 200
    except OSError:
        return False


def checkpoint_state(cfg):
    try:
        with urllib.request.urlopen(cfg["HTTP_BASE"] + "/checkpoint/status", timeout=10) as r:
            return json.loads(r.read()).get("state")
    except urllib.error.HTTPError as e:   # it answers 503 while running, with the state in the body
        return json.loads(e.read() or b"{}").get("state")
    except OSError:
        return None


def checkpoint_restore(cfg):
    req = urllib.request.Request(cfg["HTTP_BASE"] + "/checkpoint/restore", method="POST")
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def suspend_and_resume(cfg):
    """systemctl suspend; returns once nvidia-resume has finished (or a timeout of awake time passes)."""
    _, out = sh("journalctl", "-n0", "--show-cursor")
    cursor = out.split("cursor: ")[-1].strip()
    rc, _ = sh("systemctl", "suspend")
    if rc != 0:
        return False, "systemctl suspend failed"
    t0 = time.monotonic()   # does not count time in S3
    while time.monotonic() - t0 < float(cfg["RESUME_TIMEOUT_SECONDS"]):
        _, out = sh("journalctl", "--after-cursor", cursor, "-u", "nvidia-resume.service", "-o", "cat")
        if "Finished nvidia-resume.service" in out:
            return True, "resumed"
        time.sleep(0.5)
    return False, "no resume seen (suspend blocked or failed?)"


def go_to_sleep(cfg, info):
    peers = network_peers(info)
    if peers:
        log("refuse: other containers share the coder's network", peers=",".join(peers))
        return False
    t0 = time.monotonic()
    control(cfg, "sleep", "--level", "1", "--mode", "wait", "--reset-connector", "false")
    t_sleep = time.monotonic() - t0
    with urllib.request.urlopen(cfg["HTTP_BASE"] + "/metrics", timeout=10) as r:
        m = parse_metrics(r.read().decode())
    if m["running"] or m["waiting"]:
        control(cfg, "wake_up")
        log("abort: a request came in while vLLM went to sleep", running=m["running"], waiting=m["waiting"])
        return False
    log("vllm asleep, suspending", vllm_sleep_s=f"{t_sleep:.2f}")
    ok, why = suspend_and_resume(cfg)
    t1 = time.monotonic()
    control(cfg, "wake_up")
    log("resumed" if ok else f"woke without a seen resume: {why}", vllm_wake_s=f"{time.monotonic() - t1:.2f}")
    return True


# --- deciding --------------------------------------------------------------------------------------------------

class Decider:
    """Idle long enough, and awake long enough since the last wake? Times are time.monotonic() seconds."""

    def __init__(self, idle_s, min_awake_s, now):
        self.idle_s, self.min_awake_s = idle_s, min_awake_s
        self.last_busy = self.last_wake = now

    def tick(self, now, busy):
        if busy:
            self.last_busy = now
            return False
        return now - self.last_busy >= self.idle_s and now - self.last_wake >= self.min_awake_s

    def woke(self, now):
        self.last_wake = self.last_busy = now


def look(cfg, decider, state):
    """One look: heal (wake a sleeping vLLM, restore a checkpoint), then decide. Returns what it saw."""
    now = time.monotonic()
    info = container(cfg["CONTAINER"])
    ok, why = managed(info)
    seen = {"mode": cfg["MODE"], "managed": ok, "why_not": why}
    if not ok:
        decider.woke(now); state["tokens"] = None
        return seen, False
    if not vllm_ready(cfg):   # still loading: an awake node with nothing to ask yet, not an error
        seen["why_not"] = "vllm not ready (loading?)"
        decider.woke(now); state["tokens"] = None
        return seen, False
    if control(cfg, "is_sleeping").get("sleeping"):
        seen["healed"] = "vllm asleep with the node up" + ("" if state["act"] else " (not acting)")
        if state["act"]:
            control(cfg, "wake_up"); decider.woke(now)
    cp = checkpoint_state(cfg)
    if cp not in (None, "running") and cfg["CHECKPOINT_RESTORE"] == "1":
        seen["healed"] = f"checkpoint {cp} not started here" + ("" if state["act"] else " (not acting)")
        if state["act"]:
            seen["restore_status"] = checkpoint_restore(cfg)
    reasons, state["tokens"] = busy_reasons(cfg, info, state["tokens"])
    seen["busy"] = reasons
    seen["idle_for_s"] = round(now - decider.last_busy) if not reasons else 0
    return seen, decider.tick(now, reasons)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true", help="one look, no action, print what it sees")
    ap.add_argument("--config", default="/etc/node-power/power.conf")
    ap.add_argument("--dropins", default="/etc/node-power/power.d")
    a = ap.parse_args()
    cfg = load_config(a.config, a.dropins)
    idle_s, awake_s = float(cfg["IDLE_MINUTES"]) * 60, float(cfg["MIN_AWAKE_MINUTES"]) * 60
    decider = Decider(idle_s, awake_s, time.monotonic())
    state = {"tokens": None, "act": not a.once and cfg["MODE"] == "on"}

    if a.once:
        seen, _ = look(cfg, decider, state)          # first look sets the token counter
        time.sleep(2)
        seen, _ = look(cfg, decider, state)
        print(json.dumps({**seen, "config": cfg}, indent=1))
        return 0

    log("start", mode=cfg["MODE"], idle_min=cfg["IDLE_MINUTES"], min_awake_min=cfg["MIN_AWAKE_MINUTES"],
        active_users=cfg["ACTIVE_USERS"] or "-")
    run_dir = Path("/run/node-power"); run_dir.mkdir(exist_ok=True)
    last_note = None; told_idle = False
    while True:
        try:
            seen, due = look(cfg, decider, state)
            note = seen.get("why_not") or seen.get("healed")
            if note and note != last_note:
                log("note: " + note)
            last_note = note
            if seen.get("busy"):
                told_idle = False
            if due and cfg["MODE"] == "dry-run" and not told_idle:
                log("dry-run: would sleep now", idle_min=cfg["IDLE_MINUTES"]); told_idle = True
            elif due and cfg["MODE"] == "on":
                if go_to_sleep(cfg, container(cfg["CONTAINER"])):
                    decider.woke(time.monotonic())
                else:
                    decider.last_busy = time.monotonic()   # back off a whole idle period
            (run_dir / "state.json").write_text(json.dumps({**seen, "t": time.time()}))
        except Exception as e:   # keep running; the next look starts over
            log("error: " + repr(e)[:300])
        time.sleep(float(cfg["TICK_SECONDS"]))


if __name__ == "__main__":
    sys.exit(main())
