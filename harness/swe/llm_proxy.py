#!/usr/bin/env python3
"""Logujacy proxy HTTP: 127.0.0.1:PORT -> gniazdo unixowe (most do serwera w piaskownicy bez sieci).
Zapisuje na zadanie: czas, tokeny prompt/completion z pola usage. Przepisuje pole model na to, ktore zna backend.
uzycie: llm_proxy.py <sock> <log.jsonl> [port]"""
import sys, json, time, socket, http.client, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SOCK, LOG = sys.argv[1], sys.argv[2]
PORT = int(sys.argv[3]) if len(sys.argv) > 3 else 8080
lock = threading.Lock()
model_id = None

class UConn(http.client.HTTPConnection):
    def __init__(self): super().__init__("localhost", timeout=3600)
    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM); self.sock.settimeout(3600); self.sock.connect(SOCK)

def call(method, path, body=None, headers=None):
    c = UConn(); c.request(method, path, body=body, headers=headers or {}); r = c.getresponse(); data = r.read(); return r.status, r.getheader("Content-Type", "application/json"), data

def backend_model():
    global model_id
    if model_id is None:
        try:
            st, _, d = call("GET", "/v1/models"); model_id = json.loads(d)["data"][0]["id"]
        except Exception: model_id = "default"
    return model_id

class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def _send(self, st, ct, data):
        self.send_response(st); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_GET(self):
        try: st, ct, d = call("GET", self.path)
        except Exception as e: st, ct, d = 502, "text/plain", str(e).encode()
        self._send(st, ct, d)
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); raw = self.rfile.read(n)
        rec = {"t0": time.time(), "path": self.path, "req_bytes": n}
        try:
            j = json.loads(raw); j["model"] = backend_model(); rec["stream"] = bool(j.get("stream")); raw = json.dumps(j).encode()
        except Exception: pass
        try:
            st, ct, d = call("POST", self.path, raw, {"Content-Type": "application/json"})
        except Exception as e:
            st, ct, d = 502, "text/plain", str(e).encode()
        rec["t1"] = time.time(); rec["status"] = st
        try:
            u = json.loads(d).get("usage") or {}; rec["prompt_tokens"] = u.get("prompt_tokens"); rec["completion_tokens"] = u.get("completion_tokens")
            ch = json.loads(d)["choices"][0]; rec["finish"] = ch.get("finish_reason"); rec["tool_calls"] = len(ch["message"].get("tool_calls") or [])
        except Exception: pass
        with lock:
            open(LOG, "a").write(json.dumps(rec) + "\n")
        self._send(st, ct, d)

ThreadingHTTPServer.daemon_threads = True
ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
