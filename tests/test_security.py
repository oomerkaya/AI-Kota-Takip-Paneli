import json
import os
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from fastapi.testclient import TestClient

from app import net
from app.collectors import antigravity, codex
from app.main import create_app
from app.models import CollectorResult, Reading
from app.scheduler import Job, Scheduler
from app.store import Store


def _serve(handler):
    srv = HTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_redirect_not_followed_token_not_forwarded():
    seen = []

    class Target(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.headers.get("Authorization"))
            self.send_response(200); self.end_headers(); self.wfile.write(b"{}")
        def log_message(self, *a): pass

    target = _serve(Target)

    class Redirector(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{target.server_port}/steal")
            self.end_headers()
        def log_message(self, *a): pass

    red = _serve(Redirector)
    status, payload = net.request_json(f"http://127.0.0.1:{red.server_port}/", headers={"Authorization": "Bearer SECRET"})
    assert status == 302 and payload is None
    assert seen == []
    red.shutdown(); target.shutdown()


def test_oversized_response_rejected():
    class Big(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.end_headers()
            self.wfile.write(b'{"a":"' + b"x" * (net.MAX_BYTES + 10) + b'"}')
        def log_message(self, *a): pass

    srv = _serve(Big)
    status, payload = net.request_json(f"http://127.0.0.1:{srv.server_port}/", headers={})
    assert payload is None
    srv.shutdown()


def test_pid_check_requires_antigravity_executable():
    assert antigravity.default_pid_alive(os.getpid()) is False  # python.exe, agy değil
    assert antigravity.default_pid_alive(999999) is False


def _app(tmp_path):
    store = Store(tmp_path / "db")
    s = Scheduler([Job("one", lambda: CollectorResult("one", None, "ok", None, [], {}), 1)], store)
    return TestClient(create_app(s, store), base_url="http://127.0.0.1:8765")


def test_security_headers(tmp_path):
    with _app(tmp_path) as c:
        h = c.get("/api/health").headers
    assert "default-src 'self'" in h["content-security-policy"]
    assert "frame-ancestors 'none'" in h["content-security-policy"]
    assert h["x-content-type-options"] == "nosniff"
    assert h["referrer-policy"] == "no-referrer"
    assert "access-control-allow-origin" not in h


def test_api_docs_disabled(tmp_path):
    with _app(tmp_path) as c:
        assert c.get("/docs").status_code == 404
        assert c.get("/openapi.json").status_code == 404


def test_health_identifies_app(tmp_path):
    with _app(tmp_path) as c:
        assert c.get("/api/health").json() == {"ok": True, "app": "ai-kota-paneli"}


def test_codex_reads_tail_of_large_file(tmp_path):
    day = tmp_path / ".codex" / "sessions" / "2026" / "11" / "29"
    day.mkdir(parents=True)
    rl = {"primary": {"used_percent": 42.0, "window_minutes": 300, "resets_at": 4102444800}, "plan_type": "plus"}
    junk = json.dumps({"type": "x", "payload": {"text": "y" * 1000}}) + "\n"
    (day / "rollout-big.jsonl").write_text(junk * 5000 + json.dumps({"timestamp": "2026-11-29T10:00:00Z", "payload": {"rate_limits": rl}}) + "\n", encoding="utf-8")
    r = codex.collect(tmp_path, datetime(2026, 11, 29, 12, tzinfo=timezone.utc))
    assert r.status == "ok" and r.readings[0].used_percent == 42.0
