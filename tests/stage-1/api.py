"""Stage 1 acceptance tests: the one way these tests reach the service.

Standard library only. The service is reached over HTTP at BASE_URL (default
http://127.0.0.1:8080). Every request carries a time limit, so a hung service fails a test
instead of stalling the run.

Run:  BASE_URL=http://127.0.0.1:<port> python -m unittest discover -s tests/stage-1 -v
"""
from __future__ import annotations

import copy
import errno
import http.client
import itertools
import json
import os
import threading
import time
import unittest
import urllib.parse
import uuid

BASE_URL = os.environ.get("BASE_URL", "http://127.0.0.1:8080").rstrip("/")
REQUEST_LIMIT = float(os.environ.get("REQUEST_LIMIT", "5"))      # seconds, ordinary request
SLOW_LIMIT = float(os.environ.get("SLOW_LIMIT", "10"))           # reset and import (spec §2)

FEED, SCANNER, OPS = "feed-tok", "scan-tok", "ops-tok"
T1, T2 = "tok-t1", "tok-t2"
AUTO = object()          # "give this POST a fresh Idempotency-Key"
_count = itertools.count(1)


def fleet() -> dict:
    """Fleet F of RULES.md, a fresh copy each call."""
    return copy.deepcopy({
        "teams": [{"team_id": "t1", "token": T1}, {"team_id": "t2", "token": T2}],
        "deployments": [
            {"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]},
            {"deployment_id": "d2", "team_id": "t2", "criticality": 5,
             "windows": [0, 1, 2, 3, 4, 5, 6]},
            {"deployment_id": "d3", "team_id": "t1", "criticality": 1, "windows": [2]},
        ],
        "feed_token": FEED, "scanner_token": SCANNER, "ops_token": OPS,
    })


def new_key() -> str:
    return f"k-{next(_count)}-{uuid.uuid4().hex}"


class Resp:
    """A response: `status`, `raw` (bytes), `text`, and `json` (None when it is not JSON)."""

    def __init__(self, status: int, raw: bytes, headers):
        self.status, self.raw, self.headers = status, raw, headers
        self.text = raw.decode("utf-8", "replace")
        try:
            self.json = json.loads(self.text) if self.text.strip() else None
        except ValueError:
            self.json = None

    def __repr__(self):
        return f"<{self.status} {self.text[:300]}>"


REUSE = False            # True while a test sends thousands of requests: one connection a thread
_kept = threading.local()


def connect(host, port, limit) -> http.client.HTTPConnection:
    """A connected connection. This side of a busy Windows machine can run out of client
    ports (error 10048) when thousands of connections were closed a moment ago; nothing has
    reached the service then, so wait and try again, for up to 20 s."""
    deadline = time.monotonic() + 20
    while True:
        conn = http.client.HTTPConnection(host, port, timeout=limit)
        try:
            conn.connect()
            return conn
        except OSError as error:
            conn.close()
            ours = getattr(error, "winerror", None) == 10048 or error.errno == errno.EADDRINUSE
            if not ours or time.monotonic() > deadline:
                raise
            time.sleep(0.25)


def call(method: str, path: str, token=None, body=AUTO, key=AUTO, raw=None, auth=None,
         timeout=None) -> Resp:
    """One request. `body` is sent as JSON; `raw` (bytes) is sent as is instead. A POST gets a
    fresh Idempotency-Key unless `key` is given (None sends no key header). `auth` sets the
    whole Authorization header value instead of `Bearer <token>`."""
    url = urllib.parse.urlsplit(BASE_URL)
    headers = {}
    if auth is not None:
        headers["Authorization"] = auth
    elif token is not None:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if raw is not None:
        data = raw
        headers["Content-Type"] = "application/json"
    elif body is not AUTO:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if method == "POST":
        if key is AUTO:
            key = new_key()
        if key is not None:
            headers["Idempotency-Key"] = key
        if data is None:
            data = b""
    limit = timeout if timeout is not None else REQUEST_LIMIT
    kept = getattr(_kept, "conn", None) if REUSE else None
    _kept.conn = None
    while True:
        conn = kept or connect(url.hostname, url.port or 80, limit)
        try:
            if conn.sock is not None:
                conn.sock.settimeout(limit)
            conn.request(method, path, body=data, headers=headers)
            got = conn.getresponse()
            answer = Resp(got.status, got.read(), dict(got.getheaders()))
        except (http.client.RemoteDisconnected, ConnectionError):
            conn.close()
            if kept is None:
                raise
            kept = None          # the service had closed the kept connection: once more, afresh
            continue
        except BaseException:
            conn.close()
            raise
        if REUSE:
            _kept.conn = conn
        else:
            conn.close()
        return answer


def get(path: str, token=None, **more) -> Resp:
    return call("GET", path, token, **more)


def post(path: str, token=None, body=AUTO, **more) -> Resp:
    return call("POST", path, token, body, **more)


def reset(body=None, **more) -> Resp:
    more.setdefault("timeout", SLOW_LIMIT)
    return call("POST", "/_test/reset", None, fleet() if body is None else body, key=None,
                **more)


# one call per kind of request, with the callers of fleet F ---------------------------------

def release(package, version, day=0, token=FEED, **more):
    return post("/releases", token, {"package": package, "version": version, "day": day}, **more)


def advisory_body(advisory_id="A1", day=0, **fields):
    body = {"advisory_id": advisory_id, "package": "libz",
            "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}],
            "severity": 75, "likelihood": 120, "day": day}
    body.update(fields)
    return body


def advise(advisory_id="A1", day=0, token=FEED, key=AUTO, **fields):
    return post("/advisories", token, advisory_body(advisory_id, day, **fields), key=key)


def flag(advisory_id="A1", day=0, token=FEED, **more):
    return post(f"/advisories/{advisory_id}/exploited", token, {"day": day}, **more)


def scan(deployment_id, day, packages, token=SCANNER, **more):
    """`packages` is a dict {package: version} or a ready list of entries."""
    if isinstance(packages, dict):
        packages = [{"package": p, "version": v} for p, v in packages.items()]
    return post(f"/deployments/{deployment_id}/scans", token,
                {"day": day, "packages": packages}, **more)


def change(deployment_id, day, token=OPS, key=AUTO, **fields):
    return post(f"/deployments/{deployment_id}/changes", token, {"day": day, **fields}, key=key)


def plan(day, slots, token=OPS, **more):
    return post("/plans", token, {"day": day, "slots": slots}, **more)


def give_token(day, new, team_id=None, role=None, token=OPS, **more):
    body = {"token": new, "day": day}
    if team_id is not None:
        body["team_id"] = team_id
    if role is not None:
        body["role"] = role
    return post("/tokens", token, body, **more)


def exposures(token=OPS, **query) -> Resp:
    text = urllib.parse.urlencode(query)
    return get("/exposures" + (f"?{text}" if text else ""), token)


class Case(unittest.TestCase):
    """A test case that starts from fleet F, freshly reset."""

    maxDiff = None

    def setUp(self):
        got = reset()
        self.assertEqual(got.status, 204, f"POST /_test/reset with fleet F answered {got!r}")

    def status(self, got: Resp, want: int, why: str = ""):
        self.assertEqual(got.status, want, f"{why} -> {got!r}")
        return got

    def error(self, got: Resp, status: int, code: str, why: str = ""):
        """The refusal of spec §4: the status, and {"error": {"code": code, "message": text}}."""
        self.assertEqual(got.status, status, f"{why} -> {got!r}")
        self.assertIsInstance(got.json, dict, f"{why}: an error body is a JSON object -> {got!r}")
        self.assertEqual(set(got.json), {"error"}, f"{why} -> {got!r}")
        inner = got.json["error"]
        self.assertIsInstance(inner, dict, f"{why} -> {got!r}")
        self.assertEqual(set(inner), {"code", "message"}, f"{why} -> {got!r}")
        self.assertEqual(inner["code"], code, f"{why} -> {got!r}")
        self.assertIsInstance(inner["message"], str, f"{why} -> {got!r}")
        return got

    def deployment(self, deployment_id="d1", token=OPS) -> dict:
        got = self.status(get(f"/deployments/{deployment_id}", token), 200,
                          f"GET /deployments/{deployment_id}")
        return got.json["deployment"]

    def open_exposures(self, token=OPS, **query) -> list:
        got = self.status(exposures(token, **query), 200, f"GET /exposures {query}")
        return got.json["exposures"]

    def summary(self) -> dict:
        return self.status(get("/summary", OPS), 200, "GET /summary").json
