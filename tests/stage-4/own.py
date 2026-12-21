"""Stage 4 acceptance tests: services these tests start themselves, state transfer, and
requests sent at the same moment. Not a test file; test_07 and test_08 use it.

A service is started from source (`python -m app` in its folder) on a free port with a fresh
data folder, and stopped by its own handle. Sources: SERVICE_SRC or `stage-4` for the service
under test, STAGE3_SRC, STAGE2_SRC, STAGE1_SRC or `stage-3`, `stage-2`, `stage-1` at the top
of the repo for the finished earlier services whose exports are imported.
"""
from __future__ import annotations

import http.client
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

import api
from api import OPS, Case, call, get, plan, query, release, reset, scan

s2 = api.s3.s2
s1 = s2.s1
HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
SRC = pathlib.Path(os.environ.get("SERVICE_SRC") or REPO / "stage-4")
SRC_3 = pathlib.Path(os.environ.get("STAGE3_SRC") or REPO / "stage-3")
SRC_2 = pathlib.Path(os.environ.get("STAGE2_SRC") or REPO / "stage-2")
SRC_1 = pathlib.Path(os.environ.get("STAGE1_SRC") or REPO / "stage-1")
SLOW_LIMIT = s1.SLOW_LIMIT


class Service:
    """A service started from source in `src`. Only this object stops it."""

    def __init__(self, src, module="app"):
        self.src, self.module = src, module
        self.work = tempfile.mkdtemp(prefix="c10-st4-")
        self.data = os.path.join(self.work, "data")
        self.process = None
        self.starts = 0

    def start(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        self.starts += 1
        log = open(os.path.join(self.work, f"service-{self.starts}.log"), "wb")
        env = dict(os.environ, PORT=str(port), DATA_DIR=self.data, HOST="127.0.0.1")
        self.process = subprocess.Popen([sys.executable, "-m", self.module], cwd=str(self.src),
                                        env=env, stdout=log, stderr=subprocess.STDOUT)
        log.close()
        base = f"http://127.0.0.1:{port}"
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if self.process.poll() is not None:
                break
            try:
                with urllib.request.urlopen(base + "/health", timeout=2) as got:
                    if got.status == 200:
                        return base
            except (OSError, http.client.HTTPException):
                time.sleep(0.1)
        self.kill()
        raise AssertionError(f"no /health within 60 s after start {self.starts}; log in {self.work}")

    def kill(self):
        """No signal the process can catch: it gets no chance to shut down."""
        if self.process is not None:
            self.process.kill()
            self.process.wait(timeout=10)
            self.process = None


class OwnService(Case):
    """Runs its own service from SRC instead of the one at BASE_URL."""

    def setUp(self):
        self.assertTrue((SRC / "app").exists(), f"no service source in {SRC} (set SERVICE_SRC)")
        self.service = Service(SRC, os.environ.get("SERVICE_MODULE", "app"))
        self.before = s1.BASE_URL
        self.addCleanup(self.put_back)
        s1.BASE_URL = self.service.start()
        super().setUp()

    def put_back(self):
        self.service.kill()
        s1.BASE_URL = self.before

    def again(self):
        """Kill the service and start it on the same data folder."""
        self.service.kill()
        s1.BASE_URL = self.service.start()


def another_fleet() -> dict:
    return {"teams": [{"team_id": "x1", "token": "x1-tok"}],
            "deployments": [{"deployment_id": "x-dep", "team_id": "x1", "criticality": 2,
                             "windows": [6]}],
            "feed_token": "x-feed", "scanner_token": "x-scan", "ops_token": "x-ops"}


class Moves(Case):
    def export(self):
        got = self.status(get("/_test/export"), 200, "GET /_test/export")
        self.assertIsNotNone(got.json, "the export is a JSON document")
        return got

    def bring(self, raw):
        return call("POST", "/_test/import", None, raw=raw, key=None, timeout=SLOW_LIMIT)

    def elsewhere(self, keys=()):
        """Replace everything with another fleet that has gone on to day 50 and has used the
        Idempotency-Keys `keys` for other requests."""
        self.status(reset(another_fleet()), 204)
        self.status(release("wren", "libz", "9.0.0", 50, token="x-feed"), 201)
        for at, key in enumerate(keys):
            self.status(release("wren", "other", f"1.0.{at}", 50, token="x-feed", key=key), 201)
        self.status(scan("x-dep", 50, [("wren", "libz", "9.0.0")], token="x-scan"), 200)
        self.status(plan(50, 1, token="x-ops"), 201)
        self.status(query("/summary", "x-ops", as_of=50), 200)
        self.error(get("/summary", OPS), 401, "unauthenticated")

    def gone(self, where):
        self.error(get("/deployments/x-dep", OPS), 404, "not_found", f"{where}: the other fleet")
        self.error(get("/summary", "x-ops"), 401, "unauthenticated", where)

    def started(self, src, name, make):
        """Start the service in `src`, let `make` fill it, return (make's result, its export)."""
        self.assertTrue((src / "app").exists(), f"no {name} source in {src}")
        service = Service(src)
        before = s1.BASE_URL
        try:
            s1.BASE_URL = service.start()
            made = make(self)
            return made, self.export().raw
        finally:
            s1.BASE_URL = before
            service.kill()


def together(test, jobs):
    """Run the jobs at the same moment; returns [(response or error, seconds)]."""
    gate, out = threading.Barrier(len(jobs)), [None] * len(jobs)

    def run(at, job):
        gate.wait(timeout=20)
        start = time.monotonic()
        try:
            got = job()
        except Exception as error:                     # a refused or hung connection is an answer
            got = error
        out[at] = (got, time.monotonic() - start)

    threads = [threading.Thread(target=run, args=(at, job), daemon=True)
               for at, job in enumerate(jobs)]
    for one in threads:
        one.start()
    for one in threads:
        one.join(timeout=30)
    test.assertNotIn(None, out, "a request never came back")
    return out


def statuses(out) -> list:
    return sorted((got.status if hasattr(got, "status") else repr(got) for got, _ in out), key=str)


def in_time(test, out, limit=1.0):
    slowest = max(seconds for _, seconds in out)
    test.assertLessEqual(slowest, limit,
                         f"slowest of {len(out)} parallel requests: {slowest:.2f} s")
