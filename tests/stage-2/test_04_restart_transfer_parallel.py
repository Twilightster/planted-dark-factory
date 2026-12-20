"""Group 4: the stage-2 records survive a hard kill and an export followed by an import, a
stage-1 export is accepted, and parallel requests keep the rules.

RULES.md rows: S2-33, S2-45, S2-47, S2-48.

The restart tests start the stage-2 service themselves, from source, on a free port with a
fresh data folder (`python -m app` in SERVICE_SRC, or `stage-2` at the top of the repo). The
stage-1 import tests start the finished stage-1 service the same way (STAGE1_SRC, or
`stage-1` at the top of the repo), build records there with stage-1 requests, export, stop
it, and import the document into the stage-2 service at BASE_URL. Only processes started
here are stopped, by their own handle.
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

from api import (FEED, OPS, SCANNER, T1, Case, advise, call, change, exposures, flag, freeze,
                 get, give_token, plan, release, reset, rng, s1, scan, up, yank)

HERE = pathlib.Path(__file__).resolve().parent
SRC = pathlib.Path(os.environ.get("SERVICE_SRC") or HERE.parents[1] / "stage-2")
SRC_1 = pathlib.Path(os.environ.get("STAGE1_SRC") or HERE.parents[1] / "stage-1")
SLOW_LIMIT = s1.SLOW_LIMIT
ALL_DAYS = [0, 1, 2, 3, 4, 5, 6]


def in_order(upgrades):
    return sorted(upgrades, key=lambda u: (u["deployment_id"], u["ecosystem"], u["package"]))


def libz(ecosystem, version):
    return {"ecosystem": ecosystem, "package": "libz", "version": version}


def exposure(deployment_id, advisory_id, ecosystem, version, opened_day, fix_by, exploited=False,
             overdue=False):
    return {"deployment_id": deployment_id, "advisory_id": advisory_id, "ecosystem": ecosystem,
            "package": "libz", "version": version, "opened_day": opened_day, "fix_by": fix_by,
            "exploited": exploited, "overdue": overdue}


def advisory(advisory_id, ecosystem, introduced, fixed, severity, exploited_day=None):
    return {"advisory_id": advisory_id, "ecosystem": ecosystem, "package": "libz",
            "ranges": [{"introduced": introduced, "fixed": fixed}], "severity": severity,
            "likelihood": 120, "published_day": 1, "exploited_day": exploited_day}


class Service:
    """A service started from source in `src`. Only this object stops it."""

    def __init__(self, src, module="app"):
        self.src, self.module = src, module
        self.work = tempfile.mkdtemp(prefix="c10-st2-")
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


# ---- one of every kind of record a stage-2 service keeps (fleet F, up to day 8) -------------
#
# day 0  releases: plain libz 1.0.0 1.2.0; heron libz 1.0 2.0 2.1; wren libz 1.0.0 1.1.0;
#        crane libz 1:1.0-1 1:1.0-2
# day 1  A1 plain [1.0.0, 1.2.0) 75; H1 heron [-, 2.0) 95; W1 wren [1.0.0, 1.1.0) 50;
#        C1 crane [-, 1:1.0-2) 30
# day 2  scans: d1 all four at the old version; d2 heron 1.0; d3 heron 1.0
# day 3  scan d3 heron 2.0 (d3/H1 closes); d1 becomes criticality 4, windows [1, 5]
# day 4  H1 exploited          day 5  tokens t1-b, t1-c, feed-b, scan-b
# day 6  heron libz 2.0 yanked (written 2.0.0); a second yank refused
# day 7  d2 frozen 9..10 (ops); d1 frozen 12..12 (its team); a freeze from day 6 refused
# day 8  plan, 5 slots

D1_RUNS = [libz("crane", "1:1.0-1"), libz("heron", "1.0"), libz("plain", "1.0.0"),
           libz("wren", "1.0.0")]
OPEN = [exposure("d1", "A1", "plain", "1.0.0", 2, 32),            # 75: +30
        exposure("d1", "C1", "crane", "1:1.0-1", 2, 182),         # 30: +180
        exposure("d1", "H1", "heron", "1.0", 2, 9, True),         # 95: +7
        exposure("d1", "W1", "wren", "1.0.0", 2, 92),             # 50: +90
        exposure("d2", "H1", "heron", "1.0", 2, 9, True)]
WANT = {
    "/deployments/d1": {"deployment": {"deployment_id": "d1", "team_id": "t1", "criticality": 4,
                                       "windows": [1, 5], "packages": D1_RUNS,
                                       "last_scan_day": 2}},
    "/deployments/d2": {"deployment": {"deployment_id": "d2", "team_id": "t2", "criticality": 5,
                                       "windows": ALL_DAYS, "packages": [libz("heron", "1.0")],
                                       "last_scan_day": 2}},
    "/deployments/d3": {"deployment": {"deployment_id": "d3", "team_id": "t1", "criticality": 1,
                                       "windows": [2], "packages": [libz("heron", "2.0")],
                                       "last_scan_day": 3}},
    "/advisories/A1": {"advisory": advisory("A1", "plain", "1.0.0", "1.2.0", 75)},
    "/advisories/H1": {"advisory": advisory("H1", "heron", None, "2.0", 95, 4)},
    "/advisories/W1": {"advisory": advisory("W1", "wren", "1.0.0", "1.1.0", 50)},
    "/advisories/C1": {"advisory": advisory("C1", "crane", None, "1:1.0-2", 30)},
    "/exposures": {"exposures": OPEN, "has_more": False},
    "/exposures?ecosystem=heron": {"exposures": [OPEN[2], OPEN[4]], "has_more": False},
    "/exposures?ecosystem=crane&limit=1": {"exposures": [OPEN[1]], "has_more": False},
    "/exposures?deployment_id=d1&limit=3": {"exposures": OPEN[:3], "has_more": True},
    # d1 (4): 4x75 + 4x30 + 4x95x10 + 4x50 = 4420; d2 (5): 5x95x10 = 4750
    "/summary": {"day": 8, "open_exposures": 5, "overdue": 0, "exploited_open": 2, "risk": 9170},
}
YANKED = {"yank": {"ecosystem": "heron", "package": "libz", "version": "2.0", "day": 6}}
FROZEN = {"freeze": {"deployment_id": "d2", "from": 9, "until": 10, "day": 7}}
DAY_8 = [up("d1", "crane", "libz", "1:1.0-2"), up("d1", "heron", "libz", "2.1"),
         up("d1", "plain", "libz", "1.2.0"), up("d1", "wren", "libz", "1.1.0"),
         up("d2", "heron", "libz", "2.1")]       # 4 slots of 5: nothing may be left out


def scan_d1(day, token, key):
    return scan("d1", day, [("wren", "libz", "1.0.0"), (None, "libz", "1.0.0"),
                            ("heron", "libz", "1.0"), ("crane", "libz", "1:1.0-1")],
                token=token, key=key)


def keyed():
    """The requests sent with a key of their own: key -> a call that repeats it."""
    return {
        "REL": lambda: release(None, "libz", "1.0.0", 0, token="feed-b", key="REL"),
        "RELH": lambda: release("heron", "libz", "2.0", 0, token="feed-b", key="RELH"),
        "ADV": lambda: advise("A1", None, "libz", [rng("1.0.0", "1.2.0")], 1, token="feed-b",
                              key="ADV"),
        "ADVH": lambda: advise("H1", "heron", "libz", [rng(None, "2.0")], 1, severity=95,
                               token="feed-b", key="ADVH"),
        "SCAN": lambda: scan_d1(2, "scan-b", "SCAN"),
        "CHG": lambda: change("d1", 3, criticality=4, windows=[1, 5], key="CHG"),
        "FLAG": lambda: flag("H1", 4, token="feed-b", key="FLAG"),
        "TOK": lambda: give_token(5, "t1-b", team_id="t1", key="TOK"),
        "YANK": lambda: yank("heron", "libz", "2.0.0", 6, token="feed-b", key="YANK"),
        "YREF": lambda: yank("heron", "libz", "2.0", 6, token="feed-b", key="YREF"),
        "FRZ": lambda: freeze("d2", 9, 10, 7, key="FRZ"),
        "FRZT": lambda: freeze("d1", 12, 12, 7, token="t1-c", key="FRZT"),
        "FREF": lambda: freeze("d2", 6, 9, 7, key="FREF"),
        "PLAN": lambda: plan(8, 5, key="PLAN"),
    }


def build(test):
    """One of every kind of record, up to day 8. Returns the first responses by key."""
    first = {}
    test.status(reset(), 204)
    first["REL"] = test.status(release(None, "libz", "1.0.0", 0, key="REL"), 201)
    test.status(release("plain", "libz", "1.2.0", 0), 201)
    first["RELH"] = test.status(release("heron", "libz", "2.0", 0, key="RELH"), 201)
    for ecosystem, version in (("heron", "1.0"), ("heron", "2.1"), ("wren", "1.0.0"),
                               ("wren", "1.1.0"), ("crane", "1:1.0-1"), ("crane", "1:1.0-2")):
        test.status(release(ecosystem, "libz", version, 0), 201)
    first["ADV"] = test.status(advise("A1", None, "libz", [rng("1.0.0", "1.2.0")], 1, key="ADV"),
                               201)
    first["ADVH"] = test.status(advise("H1", "heron", "libz", [rng(None, "2.0")], 1, severity=95,
                                       key="ADVH"), 201)
    test.status(advise("W1", "wren", "libz", [rng("1.0.0", "1.1.0")], 1, severity=50), 201)
    test.status(advise("C1", "crane", "libz", [rng(None, "1:1.0-2")], 1, severity=30), 201)
    first["SCAN"] = test.status(scan_d1(2, SCANNER, "SCAN"), 200)
    test.status(scan("d2", 2, [("heron", "libz", "1.0")]), 200)
    test.status(scan("d3", 2, [("heron", "libz", "1.0")]), 200)      # opens d3/H1 ...
    test.status(scan("d3", 3, [("heron", "libz", "2.0")]), 200)      # ... and closes it
    first["CHG"] = test.status(change("d1", 3, criticality=4, windows=[1, 5], key="CHG"), 200)
    first["FLAG"] = test.status(flag("H1", 4, key="FLAG"), 200)
    first["TOK"] = test.status(give_token(5, "t1-b", team_id="t1", key="TOK"), 200)
    test.status(give_token(5, "t1-c", team_id="t1"), 200)            # t1-b is now a token once held
    test.status(give_token(5, "feed-b", role="feed"), 200)
    test.status(give_token(5, "scan-b", role="scanner"), 200)
    first["YANK"] = test.status(yank("heron", "libz", "2.0.0", 6, token="feed-b", key="YANK"), 200)
    test.assertEqual(first["YANK"].json, YANKED)
    first["YREF"] = test.error(yank("heron", "libz", "2.0", 6, token="feed-b", key="YREF"), 409,
                               "already_yanked")
    first["FRZ"] = test.status(freeze("d2", 9, 10, 7, key="FRZ"), 201)
    test.assertEqual(first["FRZ"].json, FROZEN)
    first["FRZT"] = test.status(freeze("d1", 12, 12, 7, token="t1-c", key="FRZT"), 201)
    first["FREF"] = test.error(freeze("d2", 6, 9, 7, key="FREF"), 422, "validation_failed")
    first["PLAN"] = test.status(plan(8, 5, key="PLAN"), 201)
    # day 8 is weekday 1: a window of d1 (since its change) and of d2, not of d3; no freeze yet
    test.assertEqual(in_order(first["PLAN"].json["plan"]["upgrades"]), DAY_8)
    return first


def check(test, first, where):
    """Everything `build` made is there. Sends only reads and requests that are refused or
    repeated, so it can run any number of times."""
    for path, want in WANT.items():
        got = test.status(get(path, OPS), 200, f"{where}: GET {path}")
        test.assertEqual(got.json, want, f"{where}: GET {path}")
    mine = test.status(exposures("t1-c"), 200, f"{where}: t1 with its last token")
    test.assertEqual(mine.json, {"exposures": OPEN[:4], "has_more": False})
    for old in (T1, "t1-b"):
        test.error(get("/deployments/d1", old), 401, "unauthenticated", f"{where}: token {old}")
    test.error(yank("heron", "libz", "2.1", 8, token=FEED), 401, "unauthenticated", where)
    for held in (T1, "t1-b", "t1-c", FEED, "feed-b", SCANNER, "scan-b", OPS):
        test.error(give_token(8, held, team_id="t2"), 409, "token_taken", f"{where}: {held}")
    # the highest accepted day
    test.error(release("heron", "libz", "5.0", 7, token="feed-b"), 409, "stale_time", where)
    test.error(yank("heron", "libz", "2.1", 7, token="feed-b"), 409, "stale_time", where)
    test.error(freeze("d3", 7, 7, 7), 409, "stale_time", where)
    # every keyed request is still recognised, the refusals too
    for key, again in keyed().items():
        got = again()
        test.assertEqual((got.status, got.raw), (first[key].status, first[key].raw),
                         f"{where}: repeat of {key}: {got!r}")
    test.error(yank("heron", "libz", "2.1", 8, token="feed-b", key="YANK"), 409,
               "idempotency_key_reuse", where)
    test.error(freeze("d2", 9, 11, 8, key="FRZ"), 409, "idempotency_key_reuse", where)
    # the records themselves
    test.error(release("heron", "libz", "2.0.0", 8, token="feed-b"), 409, "already_released",
               f"{where}: a yanked release is still released, however it is written")
    test.error(release("crane", "libz", "1:1.0-1", 8, token="feed-b"), 409, "already_released",
               where)
    test.error(yank("heron", "libz", "0!2.0", 8, token="feed-b"), 409, "already_yanked", where)
    test.error(advise("H1", "heron", "libz", [rng(None, "2.0")], 8, token="feed-b"), 409,
               "already_exists", where)
    test.error(flag("H1", 8, token="feed-b"), 409, "already_exploited", where)
    test.error(scan("d1", 8, [("heron", "libz", "5.0")], token="scan-b"), 409, "unknown_release",
               where)
    test.error(plan(8, 1), 409, "already_planned", where)
    test.assertEqual(test.status(get("/summary", OPS), 200).json, WANT["/summary"],
                     f"{where}: the checks themselves change nothing")


AFTER = OPEN + [exposure("d3", "H1", "heron", "1.0", 9, 16, True)]


def carry_on(test, where):
    """The restored service goes on as the first one would have: the yank and both freezes
    still hold."""
    test.status(scan("d3", 9, [("heron", "libz", "1.0")], token="scan-b"), 200)
    test.assertEqual(test.status(exposures(OPS), 200).json, {"exposures": AFTER, "has_more": False},
                     f"{where}: d3 opens a new exposure on day 9; fix_by 9 is not overdue on day 9")
    test.assertEqual(test.status(get("/summary", OPS), 200).json,
                     {"day": 9, "open_exposures": 6, "overdue": 0, "exploited_open": 3,
                      "risk": 10120}, where)                       # 9170 + 1x95x10
    # day 9, weekday 2: d3 has a window; d2 has one too but is frozen 9..10; 2.0 is yanked
    got = test.status(plan(9, 5), 201).json["plan"]
    test.assertEqual(got, {"day": 9, "slots": 5, "upgrades": [up("d3", "heron", "libz", "2.1")]},
                     where)
    # day 12, weekday 5: d1 has a window but is frozen 12..12; d2 is no longer frozen
    got = test.status(plan(12, 5), 201).json["plan"]
    test.assertEqual(got, {"day": 12, "slots": 5, "upgrades": [up("d2", "heron", "libz", "2.1")]},
                     where)


# d1 (4): 300 + 120 + 4x95x10x5 + 200 = 19620; d2 (5): 5x95x10x5 = 23750; d3 (1): 950
DAY_12 = {"day": 12, "open_exposures": 6, "overdue": 2, "exploited_open": 3, "risk": 44320}


class OwnService(Case):
    """Runs its own stage-2 service instead of the one at BASE_URL."""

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
    def test_every_stage_2_record_survives_a_hard_kill(self):               # S2-45 HR
        first = build(self)
        self.again()                      # killed right after the last answer
        check(self, first, "after the first kill")
        self.again()
        check(self, first, "after the second kill")
        carry_on(self, "after two kills")
        self.again()
        self.assertEqual(self.summary(), DAY_12)
        self.error(plan(12, 1), 409, "already_planned")
        self.error(plan(9, 1), 409, "stale_time")

    def test_yanks_and_freezes_answered_before_a_kill_in_the_middle(self):  # S2-45 HR
        self.status(reset(), 204)
        for at in range(1, 201):
            self.status(release("heron", "libz", f"1.{at}", 0), 201)
        sent, stop = [], threading.Event()

        def write():
            for at in range(1, 201):
                if stop.is_set():
                    return
                try:
                    one = yank("heron", "libz", f"1.{at}.0", at, key=f"Y{at}")
                    two = freeze("d2", at + 1, at + 1, at, key=f"F{at}")
                except Exception:
                    return
                if (one.status, two.status) != (200, 201):
                    return
                sent.append((at, one, two))

        writer = threading.Thread(target=write, daemon=True)
        writer.start()
        deadline = time.monotonic() + 20
        while len(sent) < 25 and time.monotonic() < deadline and writer.is_alive():
            time.sleep(0.01)
        self.service.kill()               # while the writer is still sending
        stop.set()
        writer.join(timeout=15)
        self.assertGreaterEqual(len(sent), 25, "the service answered too few yanks and freezes")
        s1.BASE_URL = self.service.start()
        last = sent[-1][0]
        self.assertIn(self.summary()["day"], (last, last + 1), "the highest accepted day")
        for at, one, two in sent:
            again = yank("heron", "libz", f"1.{at}.0", at, key=f"Y{at}")
            self.assertEqual((again.status, again.raw), (one.status, one.raw), f"repeat of Y{at}")
            again = freeze("d2", at + 1, at + 1, at, key=f"F{at}")
            self.assertEqual((again.status, again.raw), (two.status, two.raw), f"repeat of F{at}")
            self.error(yank("heron", "libz", f"1.{at}", last + 1), 409, "already_yanked",
                       f"the yank of 1.{at} was answered 200 before the kill")
        # d2 runs 1.0 (released now, not yanked), exposed to [-, 1.{last}); the only versions
        # that close it are 1.{last} (yanked) and the ones after it that were never yanked
        self.status(release("heron", "libz", "1.0", last + 1), 201)
        self.status(advise("H1", "heron", "libz", [rng(None, f"1.{last}")], last + 1), 201)
        self.status(scan("d2", last + 1, [("heron", "libz", "1.0")]), 200)
        # d2 has a window every day; its freezes end on day last + 1, or on last + 2 if the
        # kill cut off a freeze that was already accepted
        day = last + 3
        got = self.status(plan(day, 1), 201).json["plan"]["upgrades"]
        self.assertEqual([(u["deployment_id"], u["ecosystem"], u["package"]) for u in got],
                         [("d2", "heron", "libz")])
        self.assertGreater(int(got[0]["version"].split(".")[1]), last,
                           f"an upgrade to {got[0]['version']}: yanked before the kill, "
                           "or it does not close the exposure")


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
        self.status(release("heron", "libz", "2.0", 50, token="x-feed", key="REL"), 201)
        self.status(release("heron", "libz", "2.1", 50, token="x-feed", key="RELH"), 201)
        self.status(scan("x-dep", 50, [("heron", "libz", "2.0")], token="x-scan", key="SCAN"), 200)
        self.status(yank("heron", "libz", "2.1", 50, token="x-feed", key="YANK"), 200)
        self.status(freeze("x-dep", 60, 70, 50, token="x-ops", key="FRZ"), 201)
        self.status(plan(50, 1, token="x-ops", key="PLAN"), 201)
        self.error(get("/summary", OPS), 401, "unauthenticated")

    def gone(self, where):
        self.error(get("/deployments/x-dep", OPS), 404, "not_found", f"{where}: the other fleet")
        self.error(get("/summary", "x-ops"), 401, "unauthenticated", where)


class Transfer(Moves):
    def test_an_import_restores_a_stage_2_service(self):                    # S2-47
        first = build(self)
        document = self.export()
        check(self, first, "after the export")
        self.elsewhere()
        got = self.status(self.bring(document.raw), 204, "POST /_test/import")
        self.assertEqual(got.raw, b"")
        check(self, first, "after the import")
        self.gone("after the import")
        second = self.export()            # an export of the imported state, imported again
        self.elsewhere()
        self.status(self.bring(second.raw), 204)
        check(self, first, "after the second import")
        carry_on(self, "after two imports")
        self.assertEqual(self.summary(), DAY_12)

    def test_an_export_holds_what_came_after_an_import(self):               # S2-47
        build(self)
        document = self.export()
        self.elsewhere()
        self.status(self.bring(document.raw), 204)
        carry_on(self, "after the import")
        later = self.export()
        self.elsewhere()
        self.status(self.bring(later.raw), 204)
        self.assertEqual(self.summary(), DAY_12)
        self.assertEqual(self.status(exposures(OPS), 200).json["exposures"],
                         [dict(e, overdue=e["fix_by"] < 12) for e in AFTER])
        self.error(plan(12, 1), 409, "already_planned")
        self.error(yank("heron", "libz", "2.0", 12, token="feed-b"), 409, "already_yanked")
        # day 13, weekday 6: only d2 has a window; no freeze holds any more
        got = self.status(plan(13, 5), 201).json["plan"]["upgrades"]
        self.assertEqual(got, [up("d2", "heron", "libz", "2.1")])


# ---- a stage-1 export (S2-33) ------------------------------------------------------------------
#
# Built on the stage-1 service with stage-1 requests (no ecosystem anywhere), up to day 9:
# day 0  libz 1.0.0, 1.2.0     day 1  A1 [1.0.0, 1.2.0) 75; A2 the same range, 95
# day 2  d1, d2, d3 run libz 1.0.0   day 3  d3 runs 1.2.0; d1 becomes criticality 4, windows [1, 5]
# day 4  A1 exploited   day 5  tokens t1-b, t1-c, feed-b, scan-b
# day 6  a scan of unreleased 9.9.9 refused, then 9.9.9 released   day 9  plan, 5 slots

def old(deployment_id, advisory_id, opened_day, fix_by, exploited, overdue=False):
    return exposure(deployment_id, advisory_id, "plain", "1.0.0", opened_day, fix_by, exploited,
                    overdue)


OLD_OPEN = [old("d1", "A1", 2, 32, True), old("d1", "A2", 2, 9, False),
            old("d2", "A1", 2, 32, True), old("d2", "A2", 2, 9, False)]
WANT_1 = {
    "/deployments/d1": {"deployment": {"deployment_id": "d1", "team_id": "t1", "criticality": 4,
                                       "windows": [1, 5], "packages": [libz("plain", "1.0.0")],
                                       "last_scan_day": 2}},
    "/deployments/d2": {"deployment": {"deployment_id": "d2", "team_id": "t2", "criticality": 5,
                                       "windows": ALL_DAYS, "packages": [libz("plain", "1.0.0")],
                                       "last_scan_day": 2}},
    "/deployments/d3": {"deployment": {"deployment_id": "d3", "team_id": "t1", "criticality": 1,
                                       "windows": [2], "packages": [libz("plain", "1.2.0")],
                                       "last_scan_day": 3}},
    "/advisories/A1": {"advisory": advisory("A1", "plain", "1.0.0", "1.2.0", 75, 4)},
    "/advisories/A2": {"advisory": advisory("A2", "plain", "1.0.0", "1.2.0", 95)},
    "/exposures": {"exposures": OLD_OPEN, "has_more": False},
    "/exposures?ecosystem=plain": {"exposures": OLD_OPEN, "has_more": False},
    "/exposures?ecosystem=heron": {"exposures": [], "has_more": False},
    "/exposures?deployment_id=d2&limit=1": {"exposures": [OLD_OPEN[2]], "has_more": True},
    # 4x75x10 + 4x95 + 5x75x10 + 5x95
    "/summary": {"day": 9, "open_exposures": 4, "overdue": 0, "exploited_open": 2, "risk": 7605},
}


def keyed_1():
    """The stage-1 requests that carried a key, as the stage-1 client sent them."""
    return {
        "REL": lambda: s1.release("libz", "1.0.0", 0, token="feed-b", key="REL"),
        "ADV": lambda: s1.advise("A1", 1, token="feed-b", key="ADV"),
        "FLAG": lambda: s1.flag("A1", 4, token="feed-b", key="FLAG"),
        "SCAN": lambda: s1.scan("d1", 2, {"libz": "1.0.0"}, token="scan-b", key="SCAN"),
        "REF": lambda: s1.scan("d3", 6, {"libz": "9.9.9"}, token="scan-b", key="REF"),
        "CHG": lambda: s1.change("d1", 3, criticality=4, windows=[1, 5], key="CHG"),
        "TOK": lambda: s1.give_token(5, "t1-b", team_id="t1", key="TOK"),
        "PLAN": lambda: s1.plan(9, 5, key="PLAN"),
    }


def build_1(test):
    """On the stage-1 service. Returns the first responses by key."""
    first = {}
    test.status(reset(), 204)
    first["REL"] = test.status(s1.release("libz", "1.0.0", 0, key="REL"), 201)
    test.assertEqual(first["REL"].json,
                     {"release": {"package": "libz", "version": "1.0.0", "day": 0}},
                     "the stage-1 service's answer to a release")
    test.status(s1.release("libz", "1.2.0", 0), 201)
    first["ADV"] = test.status(s1.advise("A1", 1, key="ADV"), 201)
    test.status(s1.advise("A2", 1, severity=95), 201)
    first["SCAN"] = test.status(s1.scan("d1", 2, {"libz": "1.0.0"}, key="SCAN"), 200)
    test.status(s1.scan("d2", 2, {"libz": "1.0.0"}), 200)
    test.status(s1.scan("d3", 2, {"libz": "1.0.0"}), 200)
    test.status(s1.scan("d3", 3, {"libz": "1.2.0"}), 200)
    first["CHG"] = test.status(s1.change("d1", 3, criticality=4, windows=[1, 5], key="CHG"), 200)
    first["FLAG"] = test.status(s1.flag("A1", 4, key="FLAG"), 200)
    first["TOK"] = test.status(s1.give_token(5, "t1-b", team_id="t1", key="TOK"), 200)
    test.status(s1.give_token(5, "t1-c", team_id="t1"), 200)
    test.status(s1.give_token(5, "feed-b", role="feed"), 200)
    test.status(s1.give_token(5, "scan-b", role="scanner"), 200)
    first["REF"] = test.error(s1.scan("d3", 6, {"libz": "9.9.9"}, token="scan-b", key="REF"), 409,
                              "unknown_release")
    test.status(s1.release("libz", "9.9.9", 6, token="feed-b"), 201)
    first["PLAN"] = test.status(s1.plan(9, 5, key="PLAN"), 201)
    for one in first["PLAN"].json["plan"]["upgrades"]:
        test.assertEqual(sorted(one), ["deployment_id", "package", "version"],
                         "an upgrade of a stage-1 plan")
    return first


def check_1(test, first, where):
    """What the stage-1 service held is in the stage-2 service, every package in `plain`."""
    for path, want in WANT_1.items():
        got = test.status(get(path, OPS), 200, f"{where}: GET {path}")
        test.assertEqual(got.json, want, f"{where}: GET {path}")
    mine = test.status(exposures("t1-c"), 200, f"{where}: t1 with its last token")
    test.assertEqual(mine.json, {"exposures": OLD_OPEN[:2], "has_more": False})
    for gone in (T1, "t1-b"):
        test.error(get("/deployments/d1", gone), 401, "unauthenticated", f"{where}: token {gone}")
    for held in (T1, "t1-b", "t1-c", FEED, "feed-b", SCANNER, "scan-b", OPS):
        test.error(give_token(9, held, team_id="t2"), 409, "token_taken", f"{where}: {held}")
    # the quarter continues from where the export left it
    test.error(release("heron", "libz", "5.0", 8, token="feed-b"), 409, "stale_time", where)
    test.error(yank(None, "libz", "1.2.0", 8, token="feed-b"), 409, "stale_time", where)
    test.error(freeze("d1", 8, 8, 8), 409, "stale_time", where)
    test.error(plan(9, 1), 409, "already_planned", where)
    # a response completed before the export is repeated exactly as it was
    for key, again in keyed_1().items():
        got = again()
        test.assertEqual((got.status, got.raw), (first[key].status, first[key].raw),
                         f"{where}: repeat of {key}: {got!r}")
    test.error(s1.release("libz", "5.0.0", 9, token="feed-b", key="REL"), 409,
               "idempotency_key_reuse", where)
    # the records, all in plain
    test.error(release(None, "libz", "1.0.0", 9, token="feed-b"), 409, "already_released", where)
    test.error(release("plain", "libz", "1.2.0", 9, token="feed-b"), 409, "already_released",
               where)
    test.error(advise("A1", None, "libz", [rng("1.0.0", "1.2.0")], 9, token="feed-b"), 409,
               "already_exists", where)
    test.error(flag("A1", 9, token="feed-b"), 409, "already_exploited", where)
    test.error(scan("d1", 9, [("heron", "libz", "1.0.0")], token="scan-b"), 409,
               "unknown_release", f"{where}: libz 1.0.0 was released in plain, not in heron")
    test.error(yank("wren", "libz", "1.0.0", 9, token="feed-b"), 409, "unknown_release", where)
    test.assertEqual(test.status(get("/summary", OPS), 200).json, WANT_1["/summary"],
                     f"{where}: the checks themselves change nothing")


def carry_on_1(test, where):
    """The stage-2 service goes on from day 9 with what stage 2 adds."""
    got = test.status(release("wren", "libz", "1.0.0", 9, token="feed-b"), 201)
    test.assertEqual(got.json, {"release": libz("wren", "1.0.0") | {"day": 9}},
                     f"{where}: wren libz is another package than the imported libz")
    got = test.status(yank(None, "libz", "1.2.0", 10, token="feed-b"), 200)
    test.assertEqual(got.json, {"yank": libz("plain", "1.2.0") | {"day": 10}}, where)
    test.status(scan("d3", 10, [(None, "libz", "1.0.0")], token="scan-b"), 200)
    test.assertEqual(test.status(exposures(OPS), 200).json, {"exposures": [
        old("d1", "A1", 2, 32, True), old("d1", "A2", 2, 9, False, overdue=True),
        old("d2", "A1", 2, 32, True), old("d2", "A2", 2, 9, False, overdue=True),
        old("d3", "A1", 10, 40, True), old("d3", "A2", 10, 17, False),
    ], "has_more": False}, f"{where}: fix_by stays as it was set on the stage-1 service")
    # 3000 + 380x5 + 3750 + 475x5 + 1x75x10 + 1x95
    test.assertEqual(test.status(get("/summary", OPS), 200).json,
                     {"day": 10, "open_exposures": 6, "overdue": 2, "exploited_open": 3,
                      "risk": 11870}, where)
    # day 10, weekday 3: a window of d2 only (d1 has [1, 5], d3 has [2]); 1.2.0 is yanked
    got = test.status(plan(10, 5), 201).json["plan"]
    test.assertEqual(got, {"day": 10, "slots": 5, "upgrades": [up("d2", "plain", "libz", "9.9.9")]},
                     where)
    test.status(freeze("d2", 11, 11, 10), 201)
    got = test.status(plan(11, 5), 201).json["plan"]["upgrades"]
    test.assertEqual(got, [], f"{where}: day 11 is a window of d2 only, and d2 is frozen")
    # day 12, weekday 5: d1 and d2; each plain upgrade a slot of its own, 2 of 5
    got = test.status(plan(12, 5), 201).json["plan"]["upgrades"]
    test.assertEqual(in_order(got), [up("d1", "plain", "libz", "9.9.9"),
                                     up("d2", "plain", "libz", "9.9.9")], where)


class FromStage1(Moves):
    def stage_1(self, make):
        """Start the stage-1 service, let `make` fill it, return (make's result, its export)."""
        self.assertTrue((SRC_1 / "app").exists(), f"no stage-1 source in {SRC_1} (set STAGE1_SRC)")
        service = Service(SRC_1)
        before = s1.BASE_URL
        try:
            s1.BASE_URL = service.start()
            made = make(self)
            return made, self.export().raw
        finally:
            s1.BASE_URL = before
            service.kill()

    def test_a_stage_1_export_is_accepted(self):                            # S2-33 HR
        first, document = self.stage_1(build_1)
        self.elsewhere()
        got = self.status(self.bring(document), 204, "POST /_test/import of a stage-1 export")
        self.assertEqual(got.raw, b"")
        check_1(self, first, "after the import")
        self.gone("after the import")
        again = self.export()             # now a stage-2 export of the same records
        self.elsewhere()
        self.status(self.bring(again.raw), 204)
        check_1(self, first, "after a stage-2 export and import")
        carry_on_1(self, "after the imports")

    def test_a_stage_1_export_twice_and_on(self):                           # S2-33 HR
        first, document = self.stage_1(build_1)
        self.status(self.bring(document), 204)
        carry_on_1(self, "after the import")
        self.status(self.bring(document), 204)       # the same document again: back to day 9
        check_1(self, first, "after the second import")
        carry_on_1(self, "after the second import")

    def test_a_stage_1_export_of_a_fresh_fleet(self):                       # S2-33
        _, document = self.stage_1(lambda test: test.status(reset(), 204))
        self.elsewhere()
        self.status(self.bring(document), 204)
        self.assertEqual(self.summary(), {"day": 0, "open_exposures": 0, "overdue": 0,
                                          "exploited_open": 0, "risk": 0})
        self.assertEqual(self.deployment("d3", T1),
                         {"deployment_id": "d3", "team_id": "t1", "criticality": 1, "windows": [2],
                          "packages": [], "last_scan_day": None})
        self.gone("after the import")
        self.status(release("heron", "libz", "1.0", 0, key="REL"), 201)
        self.status(release("heron", "libz", "2.0", 0), 201)
        self.status(advise("H1", "heron", "libz", [rng(None, "2.0")], 0), 201)
        self.status(scan("d1", 0, [("heron", "libz", "1.0")]), 200)
        got = self.status(plan(0, 1), 201).json["plan"]["upgrades"]
        self.assertEqual(got, [up("d1", "heron", "libz", "2.0")])


# ---- parallel requests (S2-48) -----------------------------------------------------------------

SPELLINGS = ["2", "2.0", "2.0.0", "2.0.0.0", "2.0.0.0.0",
             "0!2", "0!2.0", "0!2.0.0", "0!2.0.0.0", "0!2.0.0.0.0"]      # one heron version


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

    def test_20_spellings_of_one_release_at_once(self):                     # S2-48 HR, S2-08
        out = self.together([lambda text=text: release("heron", "libz", text, 0)
                             for text in SPELLINGS * 2])
        self.assertEqual(self.statuses(out), [201] + [409] * 19)
        for got, _ in out:
            if got.status == 409:
                self.error(got, 409, "already_released")
        self.in_time(out)
        kept = [got.json["release"]["version"] for got, _ in out if got.status == 201][0]
        got = self.status(yank("heron", "libz", "2.0.0", 0), 200)
        self.assertEqual(got.json, {"yank": libz("heron", kept) | {"day": 0}},
                         "the release kept is the one that was answered 201, as it was written")

    def test_two_writings_of_one_version_at_once(self):                     # S2-48 HR, S2-08, S2-43
        # three packages in each of wren, heron and crane; every pair is one version written
        # two ways: wren ignores the build, heron `2.0` = `0!2.0.0`, crane no revision = `-0`
        races = (("wren", "1.0.0", ("1.4.0", "1.4.0+exp.7")), ("heron", "1.0", ("2.0", "0!2.0.0")),
                 ("crane", "1.0", ("1.2", "1.2-0")))
        kept, running = {}, []
        for ecosystem, old, texts in races:
            for package in ("race0", "race1", "race2"):
                self.status(release(ecosystem, package, old, 0), 201)
                out = self.together([lambda text=text: release(ecosystem, package, text, 0)
                                     for text in texts])
                self.assertEqual(self.statuses(out), [201, 409], f"{ecosystem} {package} {texts}")
                for (got, _), text in zip(out, texts):
                    if got.status == 409:
                        self.error(got, 409, "already_released")
                    else:
                        self.assertEqual(got.json, {"release": {
                            "ecosystem": ecosystem, "package": package, "version": text, "day": 0}})
                        kept[ecosystem, package] = text
                self.in_time(out)
                # every version below the pair is in the range; the pair itself is outside it
                self.status(advise(f"R-{ecosystem}-{package}", ecosystem, package,
                                   [rng(None, texts[0])], 0), 201)
                running.append((ecosystem, package, old))
        self.status(scan("d1", 0, running), 200)
        # nine exposures on d1, nine slots: each package moves to its one newer release, named
        # as the request that got the 201 wrote it
        got = self.status(plan(0, 9), 201)
        self.assertEqual(in_order(got.json["plan"]["upgrades"]),
                         [up("d1", ecosystem, package, kept[ecosystem, package])
                          for ecosystem, package in sorted(kept)])
        for ecosystem, old, texts in races:
            for package in ("race0", "race1", "race2"):
                was = kept[ecosystem, package]
                other = texts[1] if was == texts[0] else texts[0]
                got = self.status(yank(ecosystem, package, other, 0), 200)
                self.assertEqual(got.json, {"yank": {"ecosystem": ecosystem, "package": package,
                                                     "version": was, "day": 0}})

    def test_20_yanks_of_one_release_at_once(self):                         # S2-48 HR, S2-25
        self.status(release("heron", "libz", "2.0", 0), 201)
        out = self.together([lambda text=text: yank("heron", "libz", text, 1)
                             for text in SPELLINGS * 2])
        self.assertEqual(self.statuses(out), [200] + [409] * 19)
        for got, _ in out:
            if got.status == 409:
                self.error(got, 409, "already_yanked")
            else:
                self.assertEqual(got.json, {"yank": libz("heron", "2.0") | {"day": 1}})
        self.in_time(out)
        self.assertEqual(self.summary()["day"], 1)

    def test_20_times_the_same_yank_key_and_the_same_freeze_key(self):      # S2-48, S2-26, S2-31
        self.status(release("heron", "libz", "2.0", 0), 201)
        out = self.together([lambda: yank("heron", "libz", "2.0", 1, key="ONE-Y")
                             for _ in range(20)]
                            + [lambda: freeze("d1", 3, 3, 1, key="ONE-F") for _ in range(20)])
        self.assertEqual(self.statuses(out), [200] * 20 + [201] * 20)
        self.assertEqual(len({got.raw for got, _ in out}), 2, "one answer per key")
        self.in_time(out)
        self.error(yank("heron", "libz", "2.0", 1), 409, "already_yanked")

    def test_50_yanks_freezes_releases_and_reads_at_once(self):             # S2-48 HR
        for version in ["1.0", "2.0"] + [f"3.{at}" for at in range(10)]:
            self.status(release("heron", "libz", version, 0), 201)
        self.status(advise("H1", "heron", "libz", [rng(None, "2.0")], 0), 201)
        self.status(scan("d1", 0, [("heron", "libz", "1.0")]), 200)
        jobs = []
        for at in range(10):
            jobs += [lambda: get("/exposures?ecosystem=heron", OPS),
                     lambda: get("/deployments/d1", T1),
                     lambda at=at: yank("heron", "libz", f"3.{at}", 0),
                     lambda at=at: release("crane", "libq", f"1.{at}", 0),
                     lambda at=at: freeze("d1", at, at, 0)]
        out = self.together(jobs)
        self.assertEqual(self.statuses(out), [200] * 30 + [201] * 20)
        self.in_time(out)
        for got, _ in out[0::5]:
            self.assertEqual(got.json, {"exposures": [exposure("d1", "H1", "heron", "1.0", 0, 30)],
                                        "has_more": False})
        # d1 (windows 0 and 3) is frozen on days 0..9; day 10 is weekday 3; every 3.x is yanked
        self.assertEqual(self.status(plan(0, 5), 201).json["plan"]["upgrades"], [])
        self.assertEqual(self.status(plan(10, 5), 201).json["plan"]["upgrades"],
                         [up("d1", "heron", "libz", "2.0")])


if __name__ == "__main__":
    import unittest
    unittest.main()
