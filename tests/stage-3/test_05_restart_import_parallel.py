"""Stage 3: the past and the requirements survive a hard kill and an export followed by an
import; a stage-2 and a stage-1 export are accepted, with the `as_of` floor after them; and
parallel requests keep the rules.

RULES.md rows: S3-37, S3-38, S3-39, S3-40, S3-41.

The restart tests start the stage-3 service themselves, from source, on a free port with a
fresh data folder (`python -m app` in SERVICE_SRC, or `stage-3` at the top of the repo). The
import tests start the finished stage-2 and stage-1 services the same way (STAGE2_SRC and
STAGE1_SRC, or `stage-2` and `stage-1` at the top of the repo), build records there with that
stage's requests, export, stop the service and import the document into the stage-3 service
at BASE_URL. Only processes started here are stopped, by their own handle.

Timeline T of RULES.md with one of every kind of record (wren, fleet G):
  day 0   releases libz 1.0.0 1.0.5 1.1.0; api 1.0.0 requiring libz [-, 2.0.0) (key REQ);
          api 1.1.0; web 1.0.0 requiring core [-, 2.0.0); web 1.1.0 requiring core [2.0.0, -);
          core 1.0.0 2.0.0; old 0.9.0; a release requiring itself, refused (key SELF)
  day 1   scan d1 [api 1.0.0, libz 1.0.0]
  day 2   advisory L9 on libz [-, 1.1.0), severity 95  -> (d1,L9) opens, fix_by 9, via [api]
  day 3   plan, 1 slot
  day 4   scan d1 [api 1.1.0, libz 1.0.5]              -> version 1.0.5, via [libz]
  day 5   L9 flagged exploited
  day 6   change d1: criticality 4, windows [1, 4]; token t1-b for t1; old 0.9.0 yanked;
          d2 frozen 20..21
  day 10  release libz 1.2.0
  day 12  scan d1 [api 1.1.0, libz 1.1.0]              -> (d1,L9) closes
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

from api import (BASELINE, EVERY_DAY, FEED, OPS, SCANNER, T1, Case, advise, call, change, flag,
                 fleet_g, freeze, get, give_token, l1, plan, query, record, release, req, reset,
                 rng, s2, scan, up, ups, yank)

s1 = s2.s1
HERE = pathlib.Path(__file__).resolve().parent
SRC = pathlib.Path(os.environ.get("SERVICE_SRC") or HERE.parents[1] / "stage-3")
SRC_2 = pathlib.Path(os.environ.get("STAGE2_SRC") or HERE.parents[1] / "stage-2")
SRC_1 = pathlib.Path(os.environ.get("STAGE1_SRC") or HERE.parents[1] / "stage-1")
SLOW_LIMIT = s1.SLOW_LIMIT
READS = ("/exposures", "/summary", "/deployments/d1")


class Service:
    """A service started from source in `src`. Only this object stops it."""

    def __init__(self, src, module="app"):
        self.src, self.module = src, module
        self.work = tempfile.mkdtemp(prefix="c10-st3-")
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


# ---- timeline T: what the three reads answer at the end of each day --------------------------

def l9(version, via, exploited=False, overdue=False) -> dict:
    return {"deployment_id": "d1", "advisory_id": "L9", "ecosystem": "wren", "package": "libz",
            "version": version, "via": [via], "opened_day": 2, "fix_by": 9,
            "exploited": exploited, "overdue": overdue}


def summary(day, open_exposures=0, overdue=0, exploited_open=0, risk=0) -> dict:
    return {"day": day, "open_exposures": open_exposures, "overdue": overdue,
            "exploited_open": exploited_open, "risk": risk}


def d1(criticality, windows, last_scan_day, *packages) -> dict:
    return {"deployment": {
        "deployment_id": "d1", "team_id": "t1", "criticality": criticality,
        "windows": list(windows),
        "packages": [{"ecosystem": "wren", "package": p, "version": v} for p, v in packages],
        "last_scan_day": last_scan_day}}


FIRST = (("api", "1.0.0"), ("libz", "1.0.0"))
SECOND = (("api", "1.1.0"), ("libz", "1.0.5"))
THIRD = (("api", "1.1.0"), ("libz", "1.1.0"))
EARLY, LATER = l9("1.0.0", "api"), l9("1.0.5", "libz")
HIT, LATE = l9("1.0.5", "libz", True), l9("1.0.5", "libz", True, True)
# day: (the exposures, the summary, d1); severity 95, criticality 3 until day 5 and 4 from day 6
PAST = {
    0: ([], summary(0), d1(3, EVERY_DAY, None)),
    1: ([], summary(1), d1(3, EVERY_DAY, 1, *FIRST)),
    2: ([EARLY], summary(2, 1, 0, 0, 285), d1(3, EVERY_DAY, 1, *FIRST)),          # 3 x 95
    3: ([EARLY], summary(3, 1, 0, 0, 285), d1(3, EVERY_DAY, 1, *FIRST)),
    4: ([LATER], summary(4, 1, 0, 0, 285), d1(3, EVERY_DAY, 4, *SECOND)),
    5: ([HIT], summary(5, 1, 0, 1, 2850), d1(3, EVERY_DAY, 4, *SECOND)),          # x 10
    6: ([HIT], summary(6, 1, 0, 1, 3800), d1(4, [1, 4], 4, *SECOND)),             # 4 x 95 x 10
    7: ([HIT], summary(7, 1, 0, 1, 3800), d1(4, [1, 4], 4, *SECOND)),
    8: ([HIT], summary(8, 1, 0, 1, 3800), d1(4, [1, 4], 4, *SECOND)),
    9: ([HIT], summary(9, 1, 0, 1, 3800), d1(4, [1, 4], 4, *SECOND)),             # 9 is fix_by
    10: ([LATE], summary(10, 1, 1, 1, 19000), d1(4, [1, 4], 4, *SECOND)),         # x 5
    11: ([LATE], summary(11, 1, 1, 1, 19000), d1(4, [1, 4], 4, *SECOND)),
    12: ([], summary(12), d1(4, [1, 4], 12, *THIRD)),
}
API_NEEDS = [req("libz", None, "2.0.0")]
K1 = {"deployment_id": "d3", "advisory_id": "K1", "ecosystem": "wren", "package": "core",
      "version": "1.0.0", "via": ["web"], "opened_day": 13, "fix_by": 103, "exploited": False,
      "overdue": False}                                                # severity 50: +90


def scan_d1(day, packages, **more):
    return scan("d1", day, [("wren",) + one for one in packages], **more)


def keyed():
    """The requests sent with a key of their own: key -> a call that repeats it."""
    return {
        "REQ": lambda: release("wren", "api", "1.0.0", 0, API_NEEDS, key="REQ"),
        "SELF": lambda: release("wren", "loop", "1.0.0", 0, [req("loop")], key="SELF"),
        "SCAN": lambda: scan_d1(1, FIRST, key="SCAN"),
        "ADV": lambda: advise("L9", "wren", "libz", [rng(None, "1.1.0")], 2, severity=95,
                              key="ADV"),
        "PLAN": lambda: plan(3, 1, key="PLAN"),
        "FLAG": lambda: flag("L9", 5, key="FLAG"),
        "CHG": lambda: change("d1", 6, criticality=4, windows=[1, 4], key="CHG"),
        "TOK": lambda: give_token(6, "t1-b", team_id="t1", key="TOK"),
        "YANK": lambda: yank("wren", "old", "0.9.0", 6, key="YANK"),
        "FRZ": lambda: freeze("d2", 20, 21, 6, key="FRZ"),
    }


def build(test):
    """Timeline T with one of every kind of record. Returns the first responses by key."""
    again, first = keyed(), {}
    test.status(reset(fleet_g()), 204)
    for package, version, requires in (
            ("libz", "1.0.0", None), ("libz", "1.0.5", None), ("libz", "1.1.0", None),
            ("api", "1.1.0", None), ("web", "1.0.0", [req("core", None, "2.0.0")]),
            ("web", "1.1.0", [req("core", "2.0.0", None)]), ("core", "1.0.0", None),
            ("core", "2.0.0", None), ("old", "0.9.0", None)):
        test.status(release("wren", package, version, 0, requires), 201)
    first["REQ"] = test.status(again["REQ"](), 201)
    test.assertEqual(first["REQ"].json, record("wren", "api", "1.0.0", 0, API_NEEDS))
    first["SELF"] = test.error(again["SELF"](), 422, "validation_failed",
                               "a requirement names a package other than the release's own")
    first["SCAN"] = test.status(again["SCAN"](), 200)
    first["ADV"] = test.status(again["ADV"](), 201)
    first["PLAN"] = test.status(again["PLAN"](), 201)
    if BASELINE:        # the oldest version that closes (d1,L9); api 1.0.0 allows it
        test.assertEqual(first["PLAN"].json["plan"]["upgrades"], [up("d1", "wren", "libz", "1.1.0")])
    test.status(scan_d1(4, SECOND), 200)
    first["FLAG"] = test.status(again["FLAG"](), 200)
    first["CHG"] = test.status(again["CHG"](), 200)
    first["TOK"] = test.status(again["TOK"](), 200)
    first["YANK"] = test.status(again["YANK"](), 200)
    first["FRZ"] = test.status(again["FRZ"](), 201)
    test.status(release("wren", "libz", "1.2.0", 10), 201)
    test.status(scan_d1(12, THIRD), 200)
    return first


def check_past(test, where, highest=12):
    """Every day of T reads as it stood. Sends only reads."""
    for day, (rows, total, deployment) in PAST.items():
        want = {"/exposures": {"exposures": rows, "has_more": False}, "/summary": total,
                "/deployments/d1": deployment}
        for path in READS:
            got = test.status(query(path, as_of=day), 200, f"{where}: GET {path}?as_of={day}")
            test.assertEqual(got.json, want[path], f"{where}: GET {path}?as_of={day}")
    for path in READS:
        test.error(query(path, as_of=highest + 1), 422, "validation_failed",
                   f"{where}: GET {path}?as_of={highest + 1}, the highest accepted day is {highest}")


def check_records(test, first, where):
    """Everything `build` made is there. Sends only reads and requests that are refused or
    repeated, so it can run any number of times."""
    for key, again in keyed().items():
        got = again()
        test.assertEqual((got.status, got.raw), (first[key].status, first[key].raw),
                         f"{where}: repeat of {key}: {got!r}")
    test.assertEqual(first["REQ"].json, record("wren", "api", "1.0.0", 0, API_NEEDS))
    test.error(release("wren", "api", "1.0.0", 0, [], key="REQ"), 409, "idempotency_key_reuse",
               f"{where}: the key of the release, with other requirements")
    test.error(release("wren", "api", "1.0.0", 12), 409, "already_released", where)
    test.error(release("wren", "web", "1.0.0", 12, [req("core")]), 409, "already_released", where)
    test.error(release("wren", "zz", "1.0.0", 11), 409, "stale_time",
               f"{where}: the highest accepted day is 12")
    test.error(yank("wren", "old", "0.9.0", 12), 409, "already_yanked", where)
    test.error(flag("L9", 12), 409, "already_exploited", where)
    test.error(give_token(12, "t1-b", team_id="t2"), 409, "token_taken", where)
    test.error(get("/deployments/d1", T1), 401, "unauthenticated", f"{where}: t1's first token")
    mine = test.status(query("/deployments/d1", "t1-b", as_of=5), 200, f"{where}: t1's new token")
    test.assertEqual(mine.json, PAST[5][2])
    test.assertEqual(test.status(get("/summary", OPS), 200).json, summary(12),
                     f"{where}: the checks themselves change nothing")


def carry_on(test, where):
    """The service goes on as the first one would have: web 1.0.0 still requires core below
    2.0.0, and the days up to 12 still read as they stood."""
    test.status(advise("K1", "wren", "core", [rng(None, "2.0.0")], 13, severity=50), 201, where)
    test.status(scan("d3", 13, [("wren", "web", "1.0.0"), ("wren", "core", "1.0.0")]), 200, where)
    got = test.status(query("/exposures"), 200, where)
    test.assertEqual(got.json, {"exposures": [K1], "has_more": False}, where)
    got = test.status(query("/exposures", as_of=13), 200, where)
    test.assertEqual(got.json, {"exposures": [K1], "has_more": False}, where)
    test.assertEqual(test.status(query("/summary", as_of=13), 200).json,
                     summary(13, 1, 0, 0, 50), where)                   # d3: 1 x 50
    check_past(test, f"{where}, day 13 accepted", highest=13)
    # one slot: core 2.0.0 alone leaves web 1.0.0's requirement not holding, web 1.1.0 alone
    # leaves its own not holding, and the two together take two slots
    got = test.status(plan(13, 1), 201, where)
    test.assertEqual(got.json["plan"]["upgrades"], [], f"{where}: one slot")
    got = test.status(plan(14, 2), 201, where)
    test.assertEqual(test.plan_set(got), ups(("d3", "core", "2.0.0"), ("d3", "web", "1.1.0")),
                     f"{where}: two slots, d1 has no window on day 14")


class OwnService(Case):
    """Runs its own stage-3 service instead of the one at BASE_URL."""

    def setUp(self):
        self.assertTrue((SRC / "app").exists(), f"no service source in {SRC} (set SERVICE_SRC)")
        self.service = Service(SRC, os.environ.get("SERVICE_MODULE", "app"))
        self.before = s1.BASE_URL
        self.addCleanup(self.put_back)
        s1.BASE_URL = self.service.start()

    def put_back(self):
        self.service.kill()
        s1.BASE_URL = self.before

    def again(self):
        self.service.kill()
        s1.BASE_URL = self.service.start()


class Restart(OwnService):
    def test_the_past_and_the_requirements_survive_a_hard_kill(self):         # S3-37 HR
        first = build(self)
        check_past(self, "before the kill")
        self.again()                      # killed right after the last answer
        check_past(self, "after the first kill")
        check_records(self, first, "after the first kill")
        self.again()
        check_past(self, "after the second kill")
        check_records(self, first, "after the second kill")
        carry_on(self, "after two kills")
        self.again()
        check_past(self, "after the third kill", highest=14)
        got = self.status(query("/exposures", as_of=13), 200)
        self.assertEqual(got.json, {"exposures": [K1], "has_more": False})
        self.error(plan(14, 1), 409, "already_planned")

    def test_a_kill_in_the_middle_of_the_timeline(self):                      # S3-37 HR
        self.status(reset(fleet_g()), 204)
        for version in ("1.0.0", "1.0.5", "1.1.0"):
            self.status(release("wren", "libz", version, 0), 201)
        self.status(release("wren", "api", "1.0.0", 0, API_NEEDS), 201)
        self.status(release("wren", "api", "1.1.0", 0), 201)
        self.status(scan_d1(1, FIRST), 200)
        self.status(advise("L9", "wren", "libz", [rng(None, "1.1.0")], 2, severity=95), 201)
        self.again()
        self.status(scan_d1(4, SECOND), 200)
        self.status(flag("L9", 5), 200)
        self.again()
        self.status(change("d1", 6, criticality=4, windows=[1, 4]), 200)
        self.status(release("wren", "libz", "1.2.0", 10), 201)
        self.again()
        self.status(scan_d1(12, THIRD), 200)
        check_past(self, "a timeline written across three kills")
        self.again()
        check_past(self, "and read after a fourth")


def another_fleet():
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

    def elsewhere(self):
        """Replace everything with another fleet that has gone on to day 50 and has used the
        same keys for other requests."""
        self.status(reset(another_fleet()), 204)
        self.status(release("wren", "api", "1.0.0", 50, [req("other")], token="x-feed",
                            key="REQ"), 201)
        self.status(release("wren", "libz", "9.0.0", 50, token="x-feed", key="SELF"), 201)
        self.status(scan("x-dep", 50, [("wren", "api", "1.0.0")], token="x-scan", key="SCAN"), 200)
        self.status(plan(50, 1, token="x-ops", key="PLAN"), 201)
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

    def floor(self, lowest, highest, where):
        """`as_of` from `lowest` to `highest` is read; one below and one above are refused."""
        for path in READS:
            for bad in sorted({0, lowest - 1, highest + 1} - {lowest}):
                self.error(query(path, as_of=bad), 422, "validation_failed",
                           f"{where}: GET {path}?as_of={bad}; from {lowest} to {highest}")
            for good in range(lowest, highest + 1):
                self.status(query(path, as_of=good), 200, f"{where}: GET {path}?as_of={good}")


class Transfer(Moves):
    def test_an_import_restores_the_past_and_the_requirements(self):          # S3-37 HR
        first = build(self)
        document = self.export().raw
        self.elsewhere()
        self.status(self.bring(document), 204, "the import")
        self.gone("after the import")
        check_past(self, "after the import")
        check_records(self, first, "after the import")
        carry_on(self, "after the import")

    def test_an_export_holds_what_came_after_an_import(self):                 # S3-37
        first = build(self)
        document = self.export().raw
        self.elsewhere()
        self.status(self.bring(document), 204, "the first import")
        carry_on(self, "after the first import")
        second = self.export().raw
        self.elsewhere()
        self.status(self.bring(second), 204, "the second import")
        self.gone("after the second import")
        check_past(self, "after the second import", highest=14)
        got = self.status(query("/exposures", as_of=13), 200)
        self.assertEqual(got.json, {"exposures": [K1], "has_more": False})
        self.error(plan(14, 1), 409, "already_planned")
        got = first["REQ"]
        again = release("wren", "api", "1.0.0", 0, API_NEEDS, key="REQ")
        self.assertEqual((again.status, again.raw), (got.status, got.raw))
        # the first document is still good, and takes the service back to day 12
        self.status(self.bring(document), 204, "the first document again")
        check_past(self, "after the first document again")


# ---- a stage-2 export: fleet G, heron ---------------------------------------------------------
#   day 0  heron libz 1.9; 2.0 (key KR)      day 3  scan d1 [heron libz 1.9] (key KS)
#   day 5  H1 heron libz [-, 2.0), 75 (KA)   day 9  plan, 1 slot (KP) -> [d1 heron libz 2.0]

H1 = {"deployment_id": "d1", "advisory_id": "H1", "ecosystem": "heron", "package": "libz",
      "version": "1.9", "via": ["libz"], "opened_day": 5, "fix_by": 35, "exploited": False,
      "overdue": False}                                                # severity 75: +30
HERON_D1 = {"deployment": {"deployment_id": "d1", "team_id": "t1", "criticality": 3,
                           "windows": EVERY_DAY,
                           "packages": [{"ecosystem": "heron", "package": "libz",
                                         "version": "1.9"}],
                           "last_scan_day": 3}}


def keyed_2():
    return {
        "KR": lambda: s2.release("heron", "libz", "2.0", 0, key="KR"),
        "KS": lambda: s2.scan("d1", 3, [("heron", "libz", "1.9")], key="KS"),
        "KA": lambda: s2.advise("H1", "heron", "libz", [rng(None, "2.0")], 5, key="KA"),
        "KP": lambda: s2.plan(9, 1, key="KP"),
    }


def build_2(test):
    again, first = keyed_2(), {}
    test.status(reset(fleet_g()), 204)
    test.status(s2.release("heron", "libz", "1.9", 0), 201)
    first["KR"] = test.status(again["KR"](), 201)
    test.assertEqual(first["KR"].json, {"release": {"ecosystem": "heron", "package": "libz",
                                                    "version": "2.0", "day": 0}},
                     "the stage-2 service answers without `requires`")
    first["KS"] = test.status(again["KS"](), 200)
    first["KA"] = test.status(again["KA"](), 201)
    first["KP"] = test.status(again["KP"](), 201)
    test.assertEqual(first["KP"].json["plan"]["upgrades"], [up("d1", "heron", "libz", "2.0")])
    return first


class FromStage2(Moves):
    def moved(self):
        first, document = self.started(SRC_2, "stage-2 (set STAGE2_SRC)", build_2)
        self.elsewhere()
        self.status(self.bring(document), 204, "the import of a stage-2 export")
        self.gone("after the import of a stage-2 export")
        return first

    def test_a_stage_2_export_is_accepted(self):                              # S3-38 HR
        first = self.moved()
        got = self.status(get("/exposures", OPS), 200)
        self.assertEqual(got.json, {"exposures": [H1], "has_more": False},
                         "the package keeps its ecosystem and nothing requires it")
        self.assertEqual(self.summary(), summary(9, 1, 0, 0, 225))          # 3 x 75
        self.assertEqual(self.status(get("/deployments/d1", OPS), 200).json, HERON_D1)
        for key, again in keyed_2().items():
            got = again()
            self.assertEqual((got.status, got.raw), (first[key].status, first[key].raw),
                             f"repeat of {key}, exactly as the stage-2 service answered: {got!r}")
        self.assertNotIn("requires", keyed_2()["KR"]().json["release"])
        self.error(release("heron", "libz", "2.0.0", 9), 409, "already_released")
        self.error(plan(9, 1), 409, "already_planned")
        self.error(release("heron", "app", "1.0", 8), 409, "stale_time",
                   "the quarter continues from day 9")
        got = self.status(release("heron", "app", "1.0", 9), 201)
        self.assertEqual(got.json, record("heron", "app", "1.0", 9),
                         "a release of the stage-3 service shows `requires`")
        # the imported releases require nothing: libz moves to 2.0 on its own
        got = self.status(plan(10, 1), 201)
        self.assertEqual(got.json["plan"]["upgrades"], [up("d1", "heron", "libz", "2.0")])

    def test_after_it_as_of_starts_at_the_highest_day_of_the_document(self):  # S3-39 HR
        self.moved()
        self.floor(9, 9, "after the import")
        got = self.status(query("/exposures", as_of=9), 200)
        self.assertEqual(got.json, {"exposures": [H1], "has_more": False})
        self.assertEqual(self.status(query("/summary", as_of=9), 200).json,
                         summary(9, 1, 0, 0, 225))
        self.assertEqual(self.status(query("/deployments/d1", as_of=9), 200).json, HERON_D1)
        self.status(release("heron", "app", "1.0", 11), 201)
        self.floor(9, 11, "after a release on day 11")
        got = self.status(query("/exposures", as_of=10), 200)
        self.assertEqual(got.json, {"exposures": [H1], "has_more": False})
        self.assertEqual(self.status(query("/summary", as_of=10), 200).json,
                         summary(10, 1, 0, 0, 225))
        self.assertEqual(self.status(query("/deployments/d1", as_of=11), 200).json, HERON_D1)
        # the days after the import are read as they stood
        self.status(scan("d1", 13, [("heron", "libz", "2.0")]), 200)
        self.floor(9, 13, "after a scan on day 13")
        got = self.status(query("/exposures", as_of=12), 200)
        self.assertEqual(got.json, {"exposures": [H1], "has_more": False})
        got = self.status(query("/exposures", as_of=13), 200)
        self.assertEqual(got.json, {"exposures": [], "has_more": False})
        self.assertEqual(self.status(query("/deployments/d1", as_of=12), 200).json, HERON_D1)


# ---- a stage-1 export: fleet F (d1: team t1, criticality 3, windows [0, 3]) ---------------------
#   day 0  libz 1.0.0 (key R1), 1.2.0        day 1  A1 libz [1.0.0, 1.2.0), 75 (key A1K)
#   day 2  scan d1 [libz 1.0.0] (key S1K)    day 3  plan, 5 slots (key P1K)

A1 = {"deployment_id": "d1", "advisory_id": "A1", "ecosystem": "plain", "package": "libz",
      "version": "1.0.0", "via": ["libz"], "opened_day": 2, "fix_by": 32, "exploited": False,
      "overdue": False}
PLAIN_D1 = {"deployment": {"deployment_id": "d1", "team_id": "t1", "criticality": 3,
                           "windows": [0, 3],
                           "packages": [{"ecosystem": "plain", "package": "libz",
                                         "version": "1.0.0"}],
                           "last_scan_day": 2}}


def keyed_1():
    return {
        "R1": lambda: s1.release("libz", "1.0.0", 0, key="R1"),
        "A1K": lambda: s1.advise("A1", 1, key="A1K"),
        "S1K": lambda: s1.scan("d1", 2, {"libz": "1.0.0"}, key="S1K"),
        "P1K": lambda: s1.plan(3, 5, key="P1K"),
    }


def build_1(test):
    again, first = keyed_1(), {}
    test.status(s1.reset(), 204)
    first["R1"] = test.status(again["R1"](), 201)
    test.status(s1.release("libz", "1.2.0", 0), 201)
    first["A1K"] = test.status(again["A1K"](), 201)
    first["S1K"] = test.status(again["S1K"](), 200)
    first["P1K"] = test.status(again["P1K"](), 201)
    return first


class FromStage1(Moves):
    def moved(self):
        first, document = self.started(SRC_1, "stage-1 (set STAGE1_SRC)", build_1)
        self.elsewhere()
        self.status(self.bring(document), 204, "the import of a stage-1 export")
        self.gone("after the import of a stage-1 export")
        return first

    def test_a_stage_1_export_is_accepted(self):                              # S3-40
        first = self.moved()
        got = self.status(get("/exposures", OPS), 200)
        self.assertEqual(got.json, {"exposures": [A1], "has_more": False},
                         "every package is plain and nothing requires it")
        self.assertEqual(self.summary(), summary(3, 1, 0, 0, 225))          # 3 x 75
        self.assertEqual(self.status(get("/deployments/d1", OPS), 200).json, PLAIN_D1)
        for key, again in keyed_1().items():
            got = again()
            self.assertEqual((got.status, got.raw), (first[key].status, first[key].raw),
                             f"repeat of {key}, exactly as the stage-1 service answered: {got!r}")
        self.error(release(None, "libz", "1.2.0", 3), 409, "already_released")
        self.error(release(None, "app", "1.0.0", 2), 409, "stale_time")
        got = self.status(release(None, "app", "1.0.0", 3), 201)
        self.assertEqual(got.json, record("plain", "app", "1.0.0", 3))

    def test_after_it_as_of_starts_at_the_highest_day_of_the_document(self):  # S3-40 (Lead)
        self.moved()
        self.floor(3, 3, "after the import")
        got = self.status(query("/exposures", as_of=3), 200)
        self.assertEqual(got.json, {"exposures": [A1], "has_more": False})
        self.assertEqual(self.status(query("/summary", as_of=3), 200).json,
                         summary(3, 1, 0, 0, 225))
        self.assertEqual(self.status(query("/deployments/d1", as_of=3), 200).json, PLAIN_D1)
        self.status(release(None, "app", "1.0.0", 5), 201)
        self.floor(3, 5, "after a release on day 5")
        self.assertEqual(self.status(query("/summary", as_of=4), 200).json,
                         summary(4, 1, 0, 0, 225))


class Parallel(Case):
    def together(self, jobs):
        """Run the jobs at the same moment; returns [(response or error, seconds)]."""
        gate, out = threading.Barrier(len(jobs)), [None] * len(jobs)

        def run(at, job):
            gate.wait(timeout=20)
            start = time.monotonic()
            try:
                got = job()
            except Exception as error:                 # a refused or hung connection is an answer
                got = error
            out[at] = (got, time.monotonic() - start)

        threads = [threading.Thread(target=run, args=(at, job), daemon=True)
                   for at, job in enumerate(jobs)]
        for one in threads:
            one.start()
        for one in threads:
            one.join(timeout=30)
        self.assertNotIn(None, out, "a request never came back")
        return out

    def statuses(self, out):
        return sorted((got.status if hasattr(got, "status") else repr(got) for got, _ in out),
                      key=str)

    def in_time(self, out):
        slowest = max(seconds for _, seconds in out)
        self.assertLessEqual(slowest, 1.0, f"slowest of {len(out)} parallel requests: {slowest:.2f} s")

    def test_50_reads_of_the_past_and_scans_at_once(self):                    # S3-41 HR
        build(self)
        reads = [("/exposures", 3, {"exposures": PAST[3][0], "has_more": False}),
                 ("/summary", 10, PAST[10][1]), ("/deployments/d1", 5, PAST[5][2])]
        jobs, wants = [], []
        for at in range(38):
            path, day, want = reads[at % 3]
            jobs.append(lambda path=path, day=day: query(path, as_of=day))
            wants.append(want)
        for at in range(12):
            target = ("d2", "d3", "d4")[at % 3]
            jobs.append(lambda target=target: scan(target, 12, [("wren", "libz", "1.0.0")]))
            wants.append(None)
        out = self.together(jobs)
        self.assertEqual(self.statuses(out), [200] * 50)
        for (got, _), want in zip(out, wants):
            if want is not None:
                self.assertEqual(got.json, want, "a read of the past while scans come in")
        self.in_time(out)
        check_past_until = {day: PAST[day] for day in range(12)}
        for day, (rows, total, deployment) in check_past_until.items():
            got = self.status(query("/exposures", as_of=day), 200)
            self.assertEqual(got.json, {"exposures": rows, "has_more": False}, f"as_of={day}")
            self.assertEqual(self.status(query("/summary", as_of=day), 200).json, total)
        # day 12 itself: d1 closed, the three scanned deployments opened; exploited since day 5
        rows = self.status(query("/exposures", as_of=12), 200).json["exposures"]
        self.assertEqual([(r["deployment_id"], r["advisory_id"], r["version"], r["via"],
                           r["opened_day"], r["fix_by"], r["exploited"], r["overdue"])
                          for r in rows],
                         [(d, "L9", "1.0.0", ["libz"], 12, 19, True, False)
                          for d in ("d2", "d3", "d4")])
        # d2 5, d3 1, d4 2: (5 + 1 + 2) x 95 x 10
        self.assertEqual(self.summary(), summary(12, 3, 0, 3, 7600))

    def test_20_releases_of_one_version_with_two_lists_at_once(self):         # S3-41 HR
        self.status(release("wren", "libz", "1.0.0"), 201)
        self.status(l1(), 201)
        lists = [[req("libz")], []]
        out = self.together([lambda at=at: release("wren", "api", "3.0.0", 0, lists[at % 2])
                             for at in range(20)])
        self.assertEqual(self.statuses(out), [201] + [409] * 19)
        kept = None
        for at, (got, _) in enumerate(out):
            if got.status == 201:
                kept = lists[at % 2]
                self.assertEqual(got.json, record("wren", "api", "3.0.0", 0, kept),
                                 "the record shows the list of the request that was accepted")
            else:
                self.error(got, 409, "already_released")
        self.in_time(out)
        self.status(scan("d1", 0, [("wren", "api", "3.0.0"), ("wren", "libz", "1.0.0")]), 200)
        self.assertEqual(self.via("d1", "L1"), ["api"] if kept else ["libz"],
                         "`via` follows the one release that was kept")

    def test_20_times_one_key_and_one_release_with_requirements(self):        # S3-41
        needs = [req("libz", "1.0.0", "2.0.0"), req("core")]
        out = self.together([lambda: release("wren", "api", "3.0.0", 0, needs, key="same-key")
                             for _ in range(20)])
        self.assertEqual(self.statuses(out), [201] * 20)
        for got, _ in out:
            self.assertEqual(got.json, record("wren", "api", "3.0.0", 0, needs))
        self.in_time(out)
        self.error(release("wren", "api", "3.0.0", 0, needs), 409, "already_released")

    def test_plans_and_reads_of_the_past_at_once(self):                       # S3-41
        build(self)
        jobs = [lambda at=at: plan(13, 1) for at in range(10)]
        jobs += [lambda: query("/summary", as_of=10) for _ in range(20)]
        out = self.together(jobs)
        plans = [got for got, _ in out[:10]]
        self.assertEqual(sorted(got.status for got in plans), [201] + [409] * 9)
        for got in plans:
            if got.status == 409:
                self.error(got, 409, "already_planned")
        for got, _ in out[10:]:
            self.assertEqual((got.status, got.json), (200, PAST[10][1]))
        self.in_time(out)
