"""Group 7: records survive a restart that gives the process no chance to shut down, and
they survive an export followed by an import.

RULES.md rows: S1-09, S1-67, S1-68.

The restart tests start the service themselves, from source, on a free port with a fresh
data folder: `python -m app` in the stage folder with PORT, DATA_DIR and HOST set (RUN.md).
The stage folder is SERVICE_SRC, or `stage-1` at the top of the repo. They stop only the
process they started, by its own handle.
"""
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
from api import (FEED, OPS, SCANNER, SLOW_LIMIT, T1, Case, advise, call, change, exposures, flag,
                 fleet, get, give_token, plan, post, release, reset, scan)

HERE = pathlib.Path(__file__).resolve().parent
SRC = pathlib.Path(os.environ.get("SERVICE_SRC") or HERE.parents[1] / "stage-1")

LIBZ = [{"package": "libz", "version": "1.0.0"}]
ALL_DAYS = [0, 1, 2, 3, 4, 5, 6]


def exposure(deployment_id, advisory_id, opened_day, fix_by, exploited, overdue=False):
    return {"deployment_id": deployment_id, "advisory_id": advisory_id, "package": "libz",
            "version": "1.0.0", "opened_day": opened_day, "fix_by": fix_by,
            "exploited": exploited, "overdue": overdue}


def advisory(advisory_id, severity, exploited_day):
    return {"advisory_id": advisory_id, "package": "libz",
            "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}], "severity": severity,
            "likelihood": 120, "published_day": 1, "exploited_day": exploited_day}


# What the service must answer once `build` is done (highest accepted day 9).
WANT = {
    "/deployments/d1": {"deployment": {"deployment_id": "d1", "team_id": "t1", "criticality": 4,
                                       "windows": [1, 5], "packages": LIBZ, "last_scan_day": 2}},
    "/deployments/d2": {"deployment": {"deployment_id": "d2", "team_id": "t2", "criticality": 5,
                                       "windows": ALL_DAYS, "packages": LIBZ, "last_scan_day": 2}},
    "/deployments/d3": {"deployment": {"deployment_id": "d3", "team_id": "t1", "criticality": 1,
                                       "windows": [2],
                                       "packages": [{"package": "libz", "version": "1.2.0"}],
                                       "last_scan_day": 3}},
    "/advisories/A1": {"advisory": advisory("A1", 75, 4)},
    "/advisories/A2": {"advisory": advisory("A2", 95, None)},
    "/exposures": {"exposures": [exposure("d1", "A1", 2, 32, True), exposure("d1", "A2", 2, 9, False),
                                 exposure("d2", "A1", 2, 32, True), exposure("d2", "A2", 2, 9, False)],
                   "has_more": False},
    "/exposures?deployment_id=d2&limit=1": {"exposures": [exposure("d2", "A1", 2, 32, True)],
                                            "has_more": True},
    # 4x75x10 + 4x95 + 5x75x10 + 5x95
    "/summary": {"day": 9, "open_exposures": 4, "overdue": 0, "exploited_open": 2, "risk": 7605},
}


def keyed():
    """The requests that were sent with a key of their own: key -> a call that repeats it."""
    return {
        "REL": lambda: release("libz", "1.0.0", 0, token="feed-b", key="REL"),
        "ADV": lambda: advise("A1", 1, token="feed-b", key="ADV"),
        "FLAG": lambda: flag("A1", 4, token="feed-b", key="FLAG"),
        "SCAN": lambda: scan("d1", 2, {"libz": "1.0.0"}, token="scan-b", key="SCAN"),
        "REF": lambda: scan("d3", 6, {"libz": "9.9.9"}, token="scan-b", key="REF"),
        "CHG": lambda: change("d1", 3, criticality=4, windows=[1, 5], key="CHG"),
        "TOK": lambda: give_token(5, "t1-b", team_id="t1", key="TOK"),
        "PLAN": lambda: plan(9, 5, key="PLAN"),
    }


def build(test):
    """One of every kind of record, up to day 9. Returns the first responses by key."""
    first = {}
    test.status(reset(), 204)
    first["REL"] = test.status(release("libz", "1.0.0", 0, key="REL"), 201)
    test.status(release("libz", "1.2.0", 0), 201)
    first["ADV"] = test.status(advise("A1", 1, key="ADV"), 201)
    test.status(advise("A2", 1, severity=95), 201)
    first["SCAN"] = test.status(scan("d1", 2, {"libz": "1.0.0"}, key="SCAN"), 200)
    test.status(scan("d2", 2, {"libz": "1.0.0"}), 200)
    test.status(scan("d3", 2, {"libz": "1.0.0"}), 200)          # opens d3/A1 and d3/A2 ...
    test.status(scan("d3", 3, {"libz": "1.2.0"}), 200)          # ... and closes them
    first["CHG"] = test.status(change("d1", 3, criticality=4, windows=[1, 5], key="CHG"), 200)
    first["FLAG"] = test.status(flag("A1", 4, key="FLAG"), 200)
    first["TOK"] = test.status(give_token(5, "t1-b", team_id="t1", key="TOK"), 200)
    test.status(give_token(5, "t1-c", team_id="t1"), 200)       # t1-b is now a token once held
    test.status(give_token(5, "feed-b", role="feed"), 200)
    test.status(give_token(5, "scan-b", role="scanner"), 200)
    first["REF"] = test.error(scan("d3", 6, {"libz": "9.9.9"}, token="scan-b", key="REF"), 409,
                              "unknown_release")
    test.status(release("libz", "9.9.9", 6, token="feed-b"), 201)
    first["PLAN"] = test.status(plan(9, 5, key="PLAN"), 201)
    return first


def check(test, first, where):
    """Everything `build` made is there. Sends only reads and requests that are refused or
    repeated, so it can run any number of times."""
    for path, want in WANT.items():
        got = test.status(get(path, OPS), 200, f"{where}: GET {path}")
        test.assertEqual(got.json, want, f"{where}: GET {path}")
    # tokens: the ones given last act, the earlier ones are unknown but stay taken
    mine = test.status(exposures("t1-c"), 200, f"{where}: t1 with its last token")
    test.assertEqual(mine.json, {"exposures": WANT["/exposures"]["exposures"][:2], "has_more": False})
    for old in (T1, "t1-b"):
        test.error(get("/deployments/d1", old), 401, "unauthenticated", f"{where}: token {old}")
    test.error(release("libz", "5.0.0", 9, token=FEED), 401, "unauthenticated", where)
    test.error(scan("d1", 9, [], token=SCANNER), 401, "unauthenticated", where)
    for held in (T1, "t1-b", "t1-c", FEED, "feed-b", SCANNER, "scan-b", OPS):
        test.error(give_token(9, held, team_id="t2"), 409, "token_taken", f"{where}: {held}")
    # the highest accepted day
    test.error(release("libz", "5.0.0", 8, token="feed-b"), 409, "stale_time", where)
    # every keyed request is still recognised, the refusal too
    for key, again in keyed().items():
        got = again()
        test.assertEqual((got.status, got.raw), (first[key].status, first[key].raw),
                         f"{where}: repeat of {key}: {got!r}")
    test.error(release("libz", "5.0.0", 9, token="feed-b", key="REL"), 409,
               "idempotency_key_reuse", where)
    # the records themselves
    test.error(release("libz", "1.0.0", 9, token="feed-b"), 409, "already_released", where)
    test.error(advise("A1", 9, token="feed-b"), 409, "already_exists", where)
    test.error(flag("A1", 9, token="feed-b"), 409, "already_exploited", where)
    test.error(scan("d1", 9, {"libz": "5.0.0"}, token="scan-b"), 409, "unknown_release", where)
    test.error(plan(9, 1), 409, "already_planned", where)
    test.assertEqual(test.status(get("/summary", OPS), 200).json, WANT["/summary"],
                     f"{where}: the checks themselves change nothing")


def carry_on(test, where):
    """The restored service goes on as the first one would have."""
    test.status(scan("d3", 10, {"libz": "1.0.0"}, token="scan-b"), 200)
    listed = test.status(exposures(OPS), 200).json
    test.assertEqual(listed, {"exposures": [
        exposure("d1", "A1", 2, 32, True), exposure("d1", "A2", 2, 9, False, overdue=True),
        exposure("d2", "A1", 2, 32, True), exposure("d2", "A2", 2, 9, False, overdue=True),
        exposure("d3", "A1", 10, 40, True), exposure("d3", "A2", 10, 17, False),
    ], "has_more": False}, f"{where}: d3 opens new exposures on day 10, not those of day 2")
    # 3000 + 380x5 + 3750 + 475x5 + 1x75x10 + 1x95
    test.assertEqual(test.status(get("/summary", OPS), 200).json,
                     {"day": 10, "open_exposures": 6, "overdue": 2, "exploited_open": 3,
                      "risk": 11870}, where)
    # day 10 is a window of d2 only: d1 has [1, 5] since its change, d3 has [2]
    got = test.status(plan(10, 5), 201).json["plan"]["upgrades"]
    test.assertEqual([(u["deployment_id"], u["package"]) for u in got], [("d2", "libz")], where)
    test.assertIn(got[0]["version"], ("1.2.0", "9.9.9"), where)


class Service:
    """The service under test, started from source. Only this object stops it."""

    def __init__(self):
        self.work = tempfile.mkdtemp(prefix="c10-st-restart-")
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
        self.process = subprocess.Popen([sys.executable, "-m", os.environ.get("SERVICE_MODULE", "app")], cwd=str(SRC), env=env,
                                        stdout=log, stderr=subprocess.STDOUT)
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


class Restart(Case):
    def setUp(self):                      # no reset of BASE_URL: this class runs its own service
        self.assertTrue((SRC / "app").exists(), f"no service source in {SRC} (set SERVICE_SRC)")
        self.service = Service()
        self.before = api.BASE_URL
        self.addCleanup(self.put_back)
        api.BASE_URL = self.service.start()

    def put_back(self):
        self.service.kill()
        api.BASE_URL = self.before

    def again(self):
        self.service.kill()
        api.BASE_URL = self.service.start()

    def test_every_record_survives_a_hard_kill(self):                       # S1-09 HR
        first = build(self)
        self.again()                      # killed right after the last answer
        check(self, first, "after the first kill")
        self.again()
        check(self, first, "after the second kill")
        carry_on(self, "after two kills")
        self.again()
        self.assertEqual(self.summary(), {"day": 10, "open_exposures": 6, "overdue": 2,
                                          "exploited_open": 3, "risk": 11870})
        self.error(plan(10, 1), 409, "already_planned")

    def test_a_fresh_data_folder_starts_empty_and_a_reset_survives(self):   # S1-09, S1-25
        self.error(get("/summary", OPS), 401, "unauthenticated", "no fleet before the first reset")
        self.status(reset(), 204)
        self.again()
        self.assertEqual(self.summary(), {"day": 0, "open_exposures": 0, "overdue": 0,
                                          "exploited_open": 0, "risk": 0})
        self.assertEqual(self.deployment("d1", T1)["last_scan_day"], None)
        build(self)
        self.status(reset(), 204)         # the reset is a record too: nothing of before returns
        self.again()
        self.assertEqual(self.summary(), {"day": 0, "open_exposures": 0, "overdue": 0,
                                          "exploited_open": 0, "risk": 0})
        self.assertEqual(self.deployment("d1", T1)["criticality"], 3)
        self.error(get("/advisories/A1", OPS), 404, "not_found")
        self.status(release("libz", "1.0.0", 0, key="REL"), 201)
        self.status(plan(0, 1), 201)

    def test_answers_sent_before_a_kill_in_the_middle_of_writes(self):      # S1-09 HR
        self.status(reset(), 204)
        sent, stop = [], threading.Event()

        def write():
            for at in range(1, 2000):
                if stop.is_set():
                    return
                try:
                    got = release("libz", f"1.0.{at}", at, key=f"W{at}")
                except Exception:
                    return
                if got.status != 201:
                    return
                sent.append((at, got))

        writer = threading.Thread(target=write, daemon=True)
        writer.start()
        deadline = time.monotonic() + 20
        while len(sent) < 25 and time.monotonic() < deadline and writer.is_alive():
            time.sleep(0.01)
        self.service.kill()               # while the writer is still sending
        stop.set()
        writer.join(timeout=15)
        self.assertGreaterEqual(len(sent), 25, "the service answered too few releases")
        api.BASE_URL = self.service.start()
        last = sent[-1][0]
        self.assertIn(self.summary()["day"], (last, last + 1), "the highest accepted day")
        self.error(release("libz", "7.7.7", last - 1), 409, "stale_time")
        for at, got in sent:
            again = release("libz", f"1.0.{at}", at, key=f"W{at}")
            self.assertEqual((again.status, again.raw), (got.status, got.raw), f"repeat of W{at}")
            self.error(release("libz", f"1.0.{at}", last + 1), 409, "already_released",
                       f"1.0.{at} was answered 201 before the kill")


def another_fleet():
    return {"teams": [{"team_id": "x1", "token": "x1-tok"}],
            "deployments": [{"deployment_id": "x-dep", "team_id": "x1", "criticality": 2,
                             "windows": [6]}],
            "feed_token": "x-feed", "scanner_token": "x-scan", "ops_token": "x-ops"}


class Transfer(Case):
    def export(self):
        got = self.status(get("/_test/export"), 200, "GET /_test/export")
        self.assertIsNotNone(got.json, "the export is a JSON document")
        return got

    def bring(self, raw):
        return call("POST", "/_test/import", None, raw=raw, key=None, timeout=SLOW_LIMIT)

    def elsewhere(self):
        """Replace everything with another fleet that has gone on to day 50."""
        self.status(reset(another_fleet()), 204)
        self.status(release("libz", "1.0.0", 50, token="x-feed", key="REL"), 201)
        self.status(scan("x-dep", 50, {"libz": "1.0.0"}, token="x-scan"), 200)
        self.error(get("/summary", OPS), 401, "unauthenticated")

    def test_an_import_restores_the_exporting_service(self):                # S1-67
        first = build(self)
        document = self.export()
        check(self, first, "after the export")
        self.elsewhere()
        got = self.status(self.bring(document.raw), 204, "POST /_test/import")
        self.assertEqual(got.raw, b"")
        check(self, first, "after the import")
        self.error(get("/deployments/x-dep", OPS), 404, "not_found", "the other fleet is gone")
        self.error(get("/summary", "x-ops"), 401, "unauthenticated")
        second = self.export()            # an export of the imported state, imported again
        self.elsewhere()
        self.status(self.bring(second.raw), 204)
        check(self, first, "after the second import")
        carry_on(self, "after two imports")

    def test_an_import_of_a_fresh_fleet(self):                              # S1-67
        document = self.export()
        self.elsewhere()
        self.status(self.bring(document.raw), 204)
        self.assertEqual(self.summary(), {"day": 0, "open_exposures": 0, "overdue": 0,
                                          "exploited_open": 0, "risk": 0})
        self.assertEqual(self.deployment("d3", T1),
                         {"deployment_id": "d3", "team_id": "t1", "criticality": 1, "windows": [2],
                          "packages": [], "last_scan_day": None})
        self.status(release("libz", "1.0.0", 0, key="REL"), 201)    # no key, no release, day 0
        self.error(scan("x-dep", 0, [], token=SCANNER), 404, "not_found")

    def test_an_export_changes_nothing(self):                               # S1-67
        first = build(self)
        self.export()
        self.export()
        check(self, first, "after two exports")

    def test_a_document_the_service_did_not_produce(self):                  # S1-68
        first = build(self)
        document = self.export()
        foreign = {
            "an empty object": b"{}",
            "a list": b"[]",
            "something else": b'{"hello": "world"}',
            "a reset body": api.json.dumps(fleet()).encode(),
            "a text": b'"export"',
            "null": b"null",
            "a number": b"7",
            "not JSON": b"not json",
            "nothing": b"",
            "half an export": document.raw[:len(document.raw) // 2],
        }
        for name, raw in foreign.items():
            with self.subTest(name):
                self.error(self.bring(raw), 422, "validation_failed", name)
        check(self, first, "after the refused imports")

    def test_its_own_export_with_one_part_altered(self):                    # S1-68
        """An export that was changed on the way is not a document the service produced:
        each top-level part in turn replaced by the text "garbage", and each in turn left out."""
        first = build(self)
        document = self.export()
        whole = document.json
        if isinstance(whole, dict):
            places = list(whole)
        elif isinstance(whole, list):
            places = list(range(len(whole)))[:8]
        else:
            self.skipTest("the export has no top-level parts to alter")
        self.assertTrue(places, "the export of a service with records has parts")
        self.elsewhere()                      # so an import that did go through would show
        other = self.status(get("/summary", "x-ops"), 200).json
        self.assertEqual(other, {"day": 50, "open_exposures": 0, "overdue": 0,
                                 "exploited_open": 0, "risk": 0})
        for place in places:
            altered = dict(whole) if isinstance(whole, dict) else list(whole)
            altered[place] = "garbage"
            dropped = dict(whole) if isinstance(whole, dict) else list(whole)
            del dropped[place]
            for name, changed in ((f"{place!r} replaced by garbage", altered),
                                  (f"{place!r} left out", dropped)):
                with self.subTest(name):
                    self.error(self.bring(api.json.dumps(changed).encode()), 422,
                               "validation_failed", name)
                    self.assertEqual(self.status(get("/summary", "x-ops"), 200, name).json, other,
                                     f"{name}: the refused import changed nothing")
        self.error(release("libz", "1.0.0", 50, token="x-feed"), 409, "already_released")
        self.error(get("/summary", OPS), 401, "unauthenticated", "nothing of the export came in")
        self.status(self.bring(document.raw), 204, "the unaltered export still imports")
        check(self, first, "after the unaltered import")


if __name__ == "__main__":
    import unittest
    unittest.main()
