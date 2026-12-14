"""Offline tests: a local HTTP server stands in for api.camly.ai."""
import hashlib, hmac, json, threading, time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from camly import Camly, CamlyError, verify_webhook

SEEN = []


class Handler(BaseHTTPRequestHandler):
    calls = {"429": 0}

    def log_message(self, *a):
        pass

    def _send(self, code, body, headers=None):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n) or b"{}")
        SEEN.append((self.command, self.path, self.headers.get("Authorization"), body))
        if self.path == "/v1/runs":
            return self._send(200, {"id": "run_1", "result": {"flagged": True}})
        self._send(404, {"error": {"type": "invalid_request_error", "code": "not_found", "message": "No.", "request_id": "req_1"}})

    def do_GET(self):
        SEEN.append((self.command, self.path, self.headers.get("Authorization"), None))
        if self.path.startswith("/v1/balance"):
            Handler.calls["429"] += 1
            if Handler.calls["429"] == 1:
                return self._send(429, {"error": {"code": "rate_limited", "message": "slow"}}, {"Retry-After": "0"})
            return self._send(200, {"balance_eur": "5"})
        self._send(200, {"object": "list", "data": [], "has_more": False})


@pytest.fixture(scope="module")
def camly():
    srv = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield Camly(api_key="cmly_sk_test_x", base_url=f"http://127.0.0.1:{srv.server_port}")
    srv.shutdown()


def test_check_sends_config_and_base64_image(camly, tmp_path):
    img = tmp_path / "a.jpg"
    img.write_bytes(b"\xff\xd8jpeg")
    run = camly.check(str(img), "Is the door open?")
    assert run["result"]["flagged"] is True
    method, path, auth, body = SEEN[-1]
    assert (method, path, auth) == ("POST", "/v1/runs", "Bearer cmly_sk_test_x")
    assert body["config"] == {"type": "event", "question": "Is the door open?"} and body["image"] == "/9hqcGVn"


def test_rate_limit_is_retried(camly):
    assert camly.balance() == {"balance_eur": "5"}


def test_list_params_and_errors(camly):
    camly.incidents.list(status="open", camera=None)
    assert SEEN[-1][1] == "/v1/incidents?status=open"
    with pytest.raises(CamlyError) as e:
        camly.request("POST", "/v1/nope", json={})
    assert e.value.status == 404 and e.value.code == "not_found" and e.value.request_id == "req_1"


def test_missing_key(monkeypatch):
    monkeypatch.delenv("CAMLY_API_KEY", raising=False)
    with pytest.raises(ValueError):
        Camly()


def test_verify_webhook():
    body, secret, t = b'{"type":"incident.opened"}', "whsec_1", int(time.time())
    sig = hmac.new(secret.encode(), f"{t}.".encode() + body, hashlib.sha256).hexdigest()
    assert verify_webhook(body, f"t={t},v1={sig}", secret)["type"] == "incident.opened"
    with pytest.raises(ValueError):
        verify_webhook(body, f"t={t},v1={'0' * 64}", secret)
    with pytest.raises(ValueError):
        verify_webhook(body, f"t={t - 1000},v1={sig}", secret)
