"""Group 8: the limits of spec §2 at the full data volume.

RULES.md rows: S1-10 (50 in flight, 1 s a request, 10 s for reset and import), S1-56 (one plan
a day under parallel requests), S1-67 (export/import), S1-62 (a repeat after an import).

The fleet, built once for the class:
  20 teams team00..team19; 300 deployments dep000..dep299, dep i of team i mod 20,
  criticality 1 + i mod 5, windows every day; 100 packages pkg000..pkg099 with 30 releases
  each, 1.0.0 .. 1.29.0 (3,000 releases, day 0); 600 advisories, six a package,
  A-<ppp>-<j>, j 0..5: one range, introduced null, fixed 1.(4j+5).0, severity 20j (day 0).
  Day 1: dep i is scanned running the 30 packages pkg((i+m) mod 100), m 0..29, at 1.0.0.

Worked out from the text: 1.0.0 is inside every range, so each deployment holds 30 x 6 = 180
exposures, 54,000 in all, opened day 1. The severities of one package sum to 300, so one
deployment weighs 30 x 300 x criticality = 9,000 x criticality; the criticalities sum to
60 x (1+2+3+4+5) = 900; risk 8,100,000. The lowest fix_by is 1 + 7 = 8, so nothing is overdue.

The tests run in the order of their names and each builds on the one before.
"""
import concurrent.futures
import threading
import time
import unittest

import api
from api import (FEED, OPS, SCANNER, SLOW_LIMIT, call, exposures, fleet, get, plan, post,
                 release, reset, scan)

TEAMS, DEPLOYMENTS, PACKAGES, RELEASES, PER_DEPLOYMENT, PER_PACKAGE = 20, 300, 100, 30, 30, 6
FULL = {"day": 1, "open_exposures": 54000, "overdue": 0, "exploited_open": 0, "risk": 8100000}
# after the 50 in flight: dep280..dep284 run 1.29.0 (outside every range) and dep290..dep299
# run nothing: 15 x 180 = 2,700 exposures closed; their criticalities sum to 15 + 30 = 45,
# so the risk falls by 45 x 9,000 = 405,000.
AFTER = {"day": 2, "open_exposures": 51300, "overdue": 0, "exploited_open": 0, "risk": 7695000}


def dep(i):
    return f"dep{i:03d}"


def packages_of(i):
    return [f"pkg{(i + m) % PACKAGES:03d}" for m in range(PER_DEPLOYMENT)]


def pairs_of(i):
    """The (deployment_id, advisory_id) of dep i's exposures, in the order of the listing."""
    return [(dep(i), f"A-{name[3:]}-{j}") for name in sorted(packages_of(i))
            for j in range(PER_PACKAGE)]


def volume():
    body = fleet()
    body["teams"] = [{"team_id": f"team{t:02d}", "token": f"team-tok-{t:02d}"}
                     for t in range(TEAMS)]
    body["deployments"] = [{"deployment_id": dep(i), "team_id": f"team{i % TEAMS:02d}",
                            "criticality": 1 + i % 5, "windows": [0, 1, 2, 3, 4, 5, 6]}
                           for i in range(DEPLOYMENTS)]
    return body


def timed(job):
    start = time.monotonic()
    got = job()
    return got, time.monotonic() - start


class Volume(unittest.TestCase):
    maxDiff = None
    built = None            # None: not tried; str: why the build failed; True: built
    reset_seconds = None
    first_release = None
    stop = threading.Event()

    @classmethod
    def setUpClass(cls):
        got, cls.reset_seconds = timed(lambda: reset(volume()))
        if got.status != 204:
            cls.built = f"reset with the full fleet answered {got!r}"
            return
        cls.first_release = release("pkg000", "1.0.0", 0, key="VOL-REL")
        jobs = [lambda p=p, k=k: release(f"pkg{p:03d}", f"1.{k}.0", 0)
                for p in range(PACKAGES) for k in range(RELEASES) if (p, k) != (0, 0)]
        jobs += [lambda p=p, j=j: post("/advisories", FEED, {
            "advisory_id": f"A-{p:03d}-{j}", "package": f"pkg{p:03d}",
            "ranges": [{"introduced": None, "fixed": f"1.{4 * j + 5}.0"}],
            "severity": 20 * j, "likelihood": 100, "day": 0})
            for p in range(PACKAGES) for j in range(PER_PACKAGE)]
        wrong = cls.run_all(jobs, 201) if cls.first_release.status == 201 else \
            f"the first release answered {cls.first_release!r}"
        if not wrong:
            wrong = cls.run_all([lambda i=i: scan(dep(i), 1, {name: "1.0.0"
                                                              for name in packages_of(i)})
                                 for i in range(DEPLOYMENTS)], 200)
        cls.built = wrong or True

    @classmethod
    def tearDownClass(cls):
        try:
            reset()
        except OSError:
            pass

    @staticmethod
    def run_all(jobs, want):
        """Send the jobs eight at a time; the first answer that is not `want`, or None."""
        deadline = time.monotonic() + 150
        api.REUSE = True            # eight connections for the build, not four thousand
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                for got in pool.map(lambda job: Volume.one(job, deadline), jobs):
                    if isinstance(got, str) or got.status != want:
                        Volume.stop.set()              # the jobs still waiting answer at once
                        return f"building the full volume: wanted {want}, got {got!r}"
        finally:
            api.REUSE = False
        return None

    @staticmethod
    def one(job, deadline):
        if Volume.stop.is_set():
            return "stopped"
        if time.monotonic() > deadline:
            return "the build passed its time limit of 150 s"
        try:
            return job()
        except OSError as error:
            return f"no answer: {error!r}"

    def setUp(self):
        self.assertIs(self.built, True, self.built)

    def together(self, jobs):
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

    def summary(self):
        got = get("/summary", OPS)
        self.assertEqual(got.status, 200, repr(got))
        return got.json

    def test_1_reset_with_the_full_fleet_within_10_s(self):                 # S1-10
        self.assertLessEqual(self.reset_seconds, 10.0, "POST /_test/reset with 300 deployments")

    def test_2_the_full_volume_is_all_there(self):                          # S1-10, S1-59
        got, seconds = timed(lambda: get("/summary", OPS))
        self.assertEqual((got.status, got.json), (200, FULL))
        self.assertLessEqual(seconds, 1.0, "GET /summary over 54,000 open exposures")
        page, seconds = timed(lambda: exposures(limit=500, after="dep150/0"))
        self.assertLessEqual(seconds, 1.0, "GET /exposures, a page of 500")
        self.assertEqual(page.status, 200, repr(page)[:300])
        want = (pairs_of(150) + pairs_of(151) + pairs_of(152))[:500]
        self.assertEqual([(e["deployment_id"], e["advisory_id"]) for e in page.json["exposures"]],
                         want)
        self.assertIs(page.json["has_more"], True)
        # dep150 runs pkg050..pkg079; its first exposure is A-050-0: severity 0, fix_by 1 + 180
        self.assertEqual(page.json["exposures"][0],
                         {"deployment_id": "dep150", "advisory_id": "A-050-0", "package": "pkg050",
                          "version": "1.0.0", "opened_day": 1, "fix_by": 181, "exploited": False,
                          "overdue": False})
        # ... and its sixth is A-050-5: severity 100, fix_by 1 + 7
        self.assertEqual((page.json["exposures"][5]["advisory_id"],
                          page.json["exposures"][5]["fix_by"]), ("A-050-5", 8))

    def test_3_fifty_in_flight_each_within_1_s(self):                       # S1-10, S1-56
        plans = [lambda: plan(2, 1000) for _ in range(6)]
        sums = [lambda: get("/summary", OPS) for _ in range(14)]
        starts = [10 * at for at in range(15)]                    # dep000, dep010 .. dep140
        pages = [lambda i=i: exposures(limit=500, after=f"{dep(i)}/0") for i in starts]
        scans = [lambda i=i: scan(dep(i), 2, {name: "1.29.0" for name in packages_of(i)})
                 for i in range(280, 285)]
        scans += [lambda i=i: scan(dep(i), 2, []) for i in range(290, 300)]
        out = self.together(plans + sums + pages + scans)
        for got, _ in out:
            self.assertTrue(hasattr(got, "status"), f"no answer: {got!r}")
        slowest = max(seconds for _, seconds in out)
        self.assertLessEqual(slowest, 1.0, f"slowest of 50 in flight at full volume: {slowest:.2f} s")

        made = [got for got, _ in out[:6] if got.status == 201]
        self.assertEqual(sorted(got.status for got, _ in out[:6]), [201] + [409] * 5,
                         "six plans for day 2 in flight: one plan, five already_planned")
        for got, _ in out[:6]:
            if got.status == 409:
                self.assertEqual(got.json["error"]["code"], "already_planned")
        listed = made[0].json["plan"]["upgrades"]
        # 285 deployments still run 30 exposed packages each whatever the order of the scans:
        # 8,550 upgrades that close an exposure are left, so rule 4 fills all 1,000 slots.
        self.assertEqual(len(listed), 1000, "rule 4: the plan is full")
        self.assertEqual(len({(u["deployment_id"], u["package"]) for u in listed}), 1000,
                         "rule 3: one upgrade per deployment and package")
        newer = {f"1.{k}.0" for k in range(1, RELEASES)}
        for upgrade in listed:
            self.assertEqual(set(upgrade), {"deployment_id", "package", "version"})
            number = int(upgrade["deployment_id"][3:])
            self.assertIn(upgrade["package"], packages_of(number), "rule 3: a package it runs")
            self.assertIn(upgrade["version"], newer, "rule 3: a released version newer than 1.0.0")
        for got, _ in out[6:20]:
            self.assertEqual(got.status, 200, repr(got))
            self.assertIn(got.json["day"], (1, 2))
        for i, (got, _) in zip(starts, out[20:35]):
            self.assertEqual(got.status, 200, repr(got)[:300])
            want = (pairs_of(i) + pairs_of(i + 1) + pairs_of(i + 2))[:500]
            self.assertEqual([(e["deployment_id"], e["advisory_id"])
                              for e in got.json["exposures"]], want, f"page after {dep(i)}/0")
            self.assertIs(got.json["has_more"], True)
        for got, _ in out[35:]:
            self.assertEqual(got.status, 200, repr(got)[:300])

        self.assertEqual(self.summary(), AFTER)
        again = plan(2, 5)
        self.assertEqual((again.status, again.json["error"]["code"]), (409, "already_planned"))
        emptied = get("/deployments/dep295", OPS).json["deployment"]
        self.assertEqual((emptied["packages"], emptied["last_scan_day"]), ([], 2))
        moved = get("/deployments/dep282", OPS).json["deployment"]
        self.assertEqual(moved["packages"], [{"package": name, "version": "1.29.0"}
                                             for name in sorted(packages_of(282))])
        self.assertEqual(exposures(deployment_id="dep282").json,
                         {"exposures": [], "has_more": False})

    def test_4_export_and_import_in_time(self):                             # S1-10, S1-67, S1-62
        before = self.summary()
        document, seconds = timed(lambda: get("/_test/export"))
        self.assertEqual(document.status, 200, repr(document)[:300])
        self.assertLessEqual(seconds, 1.0, "GET /_test/export at full volume (§2: 1 s a request)")
        self.assertEqual(reset().status, 204)
        got, seconds = timed(lambda: call("POST", "/_test/import", None, raw=document.raw,
                                          key=None, timeout=SLOW_LIMIT))
        self.assertEqual(got.status, 204, repr(got)[:300])
        self.assertLessEqual(seconds, 10.0, "POST /_test/import at full volume")
        self.assertEqual(self.summary(), before)
        page = exposures(limit=3, after="dep299/0")
        self.assertEqual(page.json, {"exposures": [], "has_more": False})
        repeat = release("pkg000", "1.0.0", 0, key="VOL-REL")
        self.assertEqual((repeat.status, repeat.raw),
                         (self.first_release.status, self.first_release.raw),
                         "a repeat of the first request is recognised after the import")
        late = plan(2, 1)
        self.assertEqual((late.status, late.json["error"]["code"]), (409, "already_planned"))

    def test_4b_twenty_plans_a_day_at_once_give_one_plan(self):             # S1-56
        """§10: a day has one plan. At this volume a plan takes long enough to work out that
        twenty requests for one day are all under way together; days 3 to 8, twenty each."""
        for day in range(3, 9):
            out = self.together([lambda: plan(day, 1000) for _ in range(20)])
            for got, _ in out:
                self.assertTrue(hasattr(got, "status"), f"day {day}: no answer: {got!r}")
            self.assertEqual(sorted(got.status for got, _ in out), [201] + [409] * 19,
                             f"twenty plans for day {day} in flight: one plan, nineteen refused")
            for got, _ in out:
                if got.status == 409:
                    self.assertEqual(got.json["error"]["code"], "already_planned", f"day {day}")
                else:
                    self.assertEqual((got.json["plan"]["day"], got.json["plan"]["slots"],
                                      len(got.json["plan"]["upgrades"])), (day, 1000, 1000))
        again = plan(8, 1)
        self.assertEqual((again.status, again.json["error"]["code"]), (409, "already_planned"))
        self.assertEqual(self.summary(), dict(AFTER, day=8))

    def test_5_reset_over_the_full_volume_within_10_s(self):                # S1-10
        got, seconds = timed(reset)
        self.assertEqual(got.status, 204, repr(got))
        self.assertLessEqual(seconds, 10.0, "POST /_test/reset over the full volume")
        self.assertEqual(self.summary(), {"day": 0, "open_exposures": 0, "overdue": 0,
                                          "exploited_open": 0, "risk": 0})


if __name__ == "__main__":
    unittest.main()
