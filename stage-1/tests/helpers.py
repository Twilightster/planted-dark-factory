"""Shared helpers for the unit tests: an in-process service on a free port and a client."""
import http.client
import json
import os
import sys
import tempfile
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.httpd import make_server  # noqa: E402
from app.service import Service  # noqa: E402
from app.store import Store  # noqa: E402

RESET = {
    "teams": [{"team_id": "t1", "token": "tok-t1"}, {"team_id": "t2", "token": "tok-t2"}],
    "deployments": [
        {"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]},
        {"deployment_id": "d2", "team_id": "t2", "criticality": 5, "windows": [1]},
    ],
    "feed_token": "tok-feed", "scanner_token": "tok-scan", "ops_token": "tok-ops",
}


class Running:
    """One service over a data folder; stop() and start() again model a restart."""

    def __init__(self, data_dir=None):
        self.data_dir = data_dir or tempfile.mkdtemp(prefix="exposure-test-")
        self.n = 0
        self.start()

    def start(self):
        self.store = Store(self.data_dir)
        self.service = Service(self.store)
        self.server = make_server(self.service, "127.0.0.1", 0)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.store.close()

    def restart(self):
        self.stop()
        self.start()

    def call(self, method, path, body=None, token=None, key=None, raw=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        h = dict(headers or {})
        if token is not None:
            h["Authorization"] = "Bearer " + token
        if key is not None:
            h["Idempotency-Key"] = key
        data = raw
        if body is not None:
            data = json.dumps(body).encode("utf-8")
        try:
            conn.request(method, path, body=data, headers=h)
            r = conn.getresponse()
            text = r.read()
            return r.status, (json.loads(text) if text else None)
        finally:
            conn.close()

    def post(self, path, body, token=None, key="auto"):
        if key == "auto":
            self.n += 1
            key = "k%d" % self.n
        return self.call("POST", path, body=body, token=token, key=key)

    def reset(self, doc=None):
        return self.call("POST", "/_test/reset", body=doc if doc is not None else RESET)


def code(resp):
    return resp[1]["error"]["code"]
