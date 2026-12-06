#!/usr/bin/env python3
"""A request log for Codex CLI (step 20), Goose (step 21), and Claude Code and Qwen Code (step 22): a local pass-through proxy in front of LiteLLM that writes one JSON line per
request, as Qwen Code's --openai-logging does for it (Codex has no request log of its own).

    scripts/responses-log.py <out.jsonl> [--port 4010] [--upstream http://127.0.0.1:4000]

the codex launcher then runs with LOCAL_CODEX_BASE=http://127.0.0.1:<port>/v1. Every request is forwarded
unchanged (headers too: the key goes through, it is never written) and the answer streamed back as it comes. Per
request: time, method, path, status, seconds; for a JSON body every parameter except the conversation (`input`,
`instructions`, `tools` are replaced by their counts and sizes, so no prompt text is kept); from a Responses stream the
usage and status of `response.completed` (or the error event).

Step 22 (same model, three clients) adds, for every endpoint (Responses, Anthropic Messages, Chat Completions):
`effort_sent` (the effort or thinking fields as the client sent them), `late_system` (a system or developer message
after the first user message: what the llama.cpp templates' late-system fix exists for; Anthropic Messages has no
system role in `messages`, so there it is only set when the body has one) and `roles` (counts); the usage of an
Anthropic stream (message_start, message_delta) and of a non-streamed JSON answer. With --bodies <dir> the first
--max-bodies POST bodies are written whole (headers never: no key), for the policy lab's identity test.
"""
import argparse
import http.client
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

HOP = {"connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade", "proxy-authorization",
       "proxy-authenticate", "host", "content-length"}
lock = threading.Lock()


def summary(body):
    try:
        req = json.loads(body)
    except ValueError:
        return {"body_bytes": len(body)}
    if not isinstance(req, dict):
        return {"body_bytes": len(body)}
    out = {k: v for k, v in req.items() if k not in ("input", "instructions", "tools", "messages")}
    if "input" in req:
        items = req["input"] if isinstance(req["input"], list) else [req["input"]]
        out["input_items"] = len(items)
        out["input_types"] = sorted({i.get("type", "message") for i in items if isinstance(i, dict)})
        out["input_chars"] = len(json.dumps(req["input"]))
    if "instructions" in req:
        out["instructions_chars"] = len(req["instructions"] or "")
    if "tools" in req:
        out["tools"] = sorted(t.get("name") or t.get("type") for t in req["tools"] or [])
    if isinstance(req.get("system"), (str, list)):
        out["system_chars"] = len(json.dumps(req["system"]))  # Anthropic Messages
    out["effort_sent"] = {k: req[k] for k in ("reasoning_effort", "reasoning", "thinking", "output_config",
                                               "chat_template_kwargs", "extra_body") if k in req}
    msgs = req.get("messages") if isinstance(req.get("messages"), list) else (
        req["input"] if isinstance(req.get("input"), list) else [])
    roles, seen_user, late = {}, False, False
    for m in msgs:
        if not isinstance(m, dict):
            continue
        r = m.get("role") or m.get("type", "?")
        roles[r] = roles.get(r, 0) + 1
        if r == "user":
            seen_user = True
        elif r in ("system", "developer") and seen_user:
            late = True
    out["roles"], out["late_system"] = roles, late
    if "messages" in req:
        out["messages_chars"] = len(json.dumps(req["messages"]))
    return out


class Proxy(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def handle_any(self):
        t0 = time.time()
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        rec = {"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0)), "method": self.command,
               "path": self.path}
        if body:
            rec["params"] = summary(body)
            global SAVED
            if BODIES and self.command == "POST" and SAVED < MAX_BODIES:
                with lock:
                    SAVED += 1
                    n = SAVED
                with open(f"{BODIES}/{n:02d}{self.path.replace('/', '_')}.json", "wb") as f:
                    f.write(body)
        up = http.client.HTTPConnection(UP.hostname, UP.port, timeout=900)
        headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
        up.request(self.command, self.path, body=body or None, headers=headers)
        resp = up.getresponse()
        rec["status"] = resp.status
        self.send_response(resp.status)
        for k, v in resp.getheaders():
            if k.lower() not in HOP:
                self.send_header(k, v)
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        tail = b""
        while True:
            chunk = resp.read1(65536)
            if not chunk:
                break
            self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk))
            self.wfile.flush()
            tail = (tail + chunk)[-200000:]
        self.wfile.write(b"0\r\n\r\n")
        rec["seconds"] = round(time.time() - t0, 2)
        for line in tail.decode(errors="replace").splitlines():
            if not line.startswith("data:"):
                continue
            try:
                ev = json.loads(line[5:])
            except ValueError:
                continue
            kind = ev.get("type", "")
            if kind in ("response.completed", "response.incomplete", "response.failed"):
                r = ev.get("response") or {}
                rec["event"] = kind
                rec["usage"] = r.get("usage")
                rec["response_status"] = r.get("status")
                rec["incomplete"] = r.get("incomplete_details")
            elif kind == "error" or "error" in ev and kind == "":
                rec["error"] = str(ev.get("error") or ev)[:500]
            elif kind == "" and ev.get("usage"):
                rec["usage"] = ev["usage"]  # Chat Completions: the stream's last chunk (Goose, step 21)
            elif kind == "message_start":  # Anthropic Messages (step 22)
                rec["usage"] = dict((ev.get("message") or {}).get("usage") or {})
            elif kind == "message_delta" and ev.get("usage"):
                rec.setdefault("usage", {}).update(ev["usage"])
                rec["stop_reason"] = (ev.get("delta") or {}).get("stop_reason")
        if "usage" not in rec and resp.status < 400:
            try:  # a non-streamed JSON answer
                u = json.loads(tail).get("usage")
                if u:
                    rec["usage"] = u
            except (ValueError, AttributeError):
                pass
        if resp.status >= 400 and "error" not in rec:
            rec["error"] = tail[:500].decode(errors="replace")
        with lock, open(OUT, "a") as f:
            f.write(json.dumps(rec) + "\n")

    do_GET = do_POST = do_DELETE = handle_any


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--port", type=int, default=4010)
    ap.add_argument("--upstream", default="http://127.0.0.1:4000")
    ap.add_argument("--bodies", help="directory for whole request bodies (step 22)")
    ap.add_argument("--max-bodies", type=int, default=3)
    a = ap.parse_args()
    OUT, UP = a.out, urlsplit(a.upstream)
    BODIES, MAX_BODIES, SAVED = a.bodies, a.max_bodies, 0
    if BODIES:
        import os
        os.makedirs(BODIES, exist_ok=True)
    ThreadingHTTPServer(("127.0.0.1", a.port), Proxy).serve_forever()
