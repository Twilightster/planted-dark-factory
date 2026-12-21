"""Stage 2 group 2: slots shared by one package and version, yanks, freezes, the starting policy."""
import os
import unittest

from helpers import Running, code

from app import versions
from app.slots import count

FEED, SCAN, OPS, T1, T2 = "tok-feed", "tok-scan", "tok-ops", "tok-t1", "tok-t2"
EVERY_DAY = [0, 1, 2, 3, 4, 5, 6]
FLEET = {
    "teams": [{"team_id": "t1", "token": T1}, {"team_id": "t2", "token": T2}],
    "deployments": [{"deployment_id": "d%d" % n, "team_id": "t1" if n < 4 else "t2", "criticality": 6 - n,
                     "windows": EVERY_DAY} for n in (1, 2, 3, 4)],
    "feed_token": FEED, "scanner_token": SCAN, "ops_token": OPS,
}


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Running()

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def setUp(self):
        self.assertEqual(self.s.reset(FLEET)[0], 204)
        self.addCleanup(os.environ.pop, "PLAN_POLICY", None)

    def release(self, eco, package, *texts, day=0):
        for text in texts:
            r = self.s.post("/releases", {"ecosystem": eco, "package": package, "version": text, "day": day}, token=FEED)
            self.assertEqual(r[0], 201, r)

    def advisory(self, adv_id, eco, package, ranges, severity=50, day=0):
        body = {"advisory_id": adv_id, "ecosystem": eco, "package": package, "severity": severity, "likelihood": 0,
                "day": day, "ranges": [{"introduced": a, "fixed": b} for a, b in ranges]}
        self.assertEqual(self.s.post("/advisories", body, token=FEED)[0], 201)

    def scan(self, dep, day, *packages):
        entries = [{"ecosystem": e, "package": p, "version": v} for e, p, v in packages]
        r = self.s.post("/deployments/%s/scans" % dep, {"day": day, "packages": entries}, token=SCAN)
        self.assertEqual(r[0], 200, r)

    def plan(self, day, slots, policy=None):
        if policy is None:
            os.environ.pop("PLAN_POLICY", None)
        else:
            os.environ["PLAN_POLICY"] = policy
        r = self.s.post("/plans", {"day": day, "slots": slots}, token=OPS)
        self.assertEqual(r[0], 201, r)
        return [(u["deployment_id"], u["ecosystem"], u["package"], u["version"]) for u in r[1]["plan"]["upgrades"]]

    def slots_of(self, upgrades):
        return count([{"package": versions.pkey(e, p), "version": v} for _, e, p, v in upgrades], versions.key)

    def the_text_example(self):
        """d1..d3 behind heron libz 2.0, d4 behind heron libz 2.1 and crane libz 2.0, d1 behind plain liba 1.1.0."""
        self.release("heron", "libz", "1.0", "2.0", "2.1")
        self.release("crane", "libz", "1.0", "2.0")
        self.release("plain", "liba", "1.0.0", "1.1.0")
        self.advisory("A1", "heron", "libz", [(None, "2.0.0")], severity=80)
        self.advisory("A2", "heron", "libz", [("2.0", "2.1")], severity=90)
        self.advisory("A3", "plain", "liba", [(None, "1.1.0")], severity=70)
        self.advisory("A4", "crane", "libz", [(None, "2.0")], severity=60)
        self.scan("d1", 0, ("heron", "libz", "1.0"), ("plain", "liba", "1.0.0"))
        self.scan("d2", 0, ("heron", "libz", "1"))
        self.scan("d3", 0, ("heron", "libz", "1.0.0"))
        self.scan("d4", 0, ("heron", "libz", "2.0.0"), ("crane", "libz", "1.0-0"))


class Plans(Base):
    def test_counting(self):
        up = lambda eco, package, version: {"package": versions.pkey(eco, package), "version": version}
        key = versions.key
        self.assertEqual(count([up("heron", "libz", "2.0")] * 3, key), 1)
        self.assertEqual(count([up("heron", "libz", "2.0"), up("heron", "libz", "2.0.0"), up("heron", "libz", "0!2")], key), 1)
        self.assertEqual(count([up("heron", "libz", "2.0"), up("heron", "libz", "2.1"), up("crane", "libz", "2.0")], key), 3)
        self.assertEqual(count([up("plain", "liba", "1.1.0")] * 3, key), 3)       # plain: one slot each
        self.assertEqual(count([up("wren", "liba", "1.1.0"), up("wren", "liba", "1.1.0+b7")], key), 1)
        self.assertEqual(count([up("wren", "liba", "1.1.0"), up("wren", "libb", "1.1.0")], key), 2)

    def test_starting_policy_shares_slots_and_walks_to_the_end(self):
        self.the_text_example()
        heron = [("d1", "heron", "libz", "2.0"), ("d1", "plain", "liba", "1.1.0"),
                 ("d2", "heron", "libz", "2.0"), ("d3", "heron", "libz", "2.0")]
        self.assertEqual(self.plan(0, 2, "baseline"), heron)      # d4 is passed over, d2 and d3 ride on d1's slot
        self.assertEqual(self.plan(1, 3, "baseline"), heron + [("d4", "heron", "libz", "2.1")])
        self.assertEqual(self.plan(2, 4, "baseline"), heron + [("d4", "heron", "libz", "2.1"), ("d4", "crane", "libz", "2.0")])
        self.assertEqual(self.plan(3, 1, "baseline"), [heron[0], heron[2], heron[3]])
        self.assertEqual(self.plan(4, 0, "baseline"), [])

    def test_starting_policy_takes_the_oldest_version_that_still_fits(self):
        self.release("heron", "libq", "1.0", "1.5", "1.6", "2.0")
        self.advisory("B1", "heron", "libq", [("1.6", "2.0")], severity=80)
        self.advisory("B2", "heron", "libq", [(None, "1.5")], severity=20)
        self.scan("d1", 0, ("heron", "libq", "1.6"))
        self.scan("d2", 0, ("heron", "libq", "1.0"))
        self.assertEqual(self.plan(0, 2, "baseline"), [("d1", "heron", "libq", "2.0"), ("d2", "heron", "libq", "1.5")])
        self.assertEqual(self.plan(1, 1, "baseline"), [("d1", "heron", "libq", "2.0"), ("d2", "heron", "libq", "2.0")])

    def test_default_policy_keeps_rules_3_and_4(self):
        self.the_text_example()
        for day, slots in ((0, 0), (1, 1), (2, 2), (3, 3), (4, 9)):
            got = self.plan(day, slots)
            self.assertLessEqual(self.slots_of(got), slots)
            self.assertEqual(len({u[:3] for u in got}), len(got))             # one upgrade per deployment and package
            if slots == 9:                                                    # slots to spare: nothing closable is left out
                self.assertEqual({u[:3] for u in got}, {("d1", "heron", "libz"), ("d1", "plain", "liba"),
                                                        ("d2", "heron", "libz"), ("d3", "heron", "libz"),
                                                        ("d4", "heron", "libz"), ("d4", "crane", "libz")})
            elif slots:
                self.assertEqual(self.slots_of(got), slots)


class Yanks(Base):
    def yank(self, eco, package, version, day, key="auto"):
        body = {"package": package, "version": version, "day": day}
        if eco is not None:
            body["ecosystem"] = eco
        return self.s.post("/yanks", body, token=FEED, key=key)

    def test_yank_answers_and_errors(self):
        self.release("heron", "libz", "2.0")
        self.release("plain", "libz", "2.0.0")
        r = self.yank("heron", "libz", "2.0.0", 9, key="y1")
        self.assertEqual(r, (200, {"yank": {"ecosystem": "heron", "package": "libz", "version": "2.0", "day": 9}}))
        self.assertEqual(self.yank("heron", "libz", "2.0.0", 9, key="y1"), r)           # the same key: the same answer
        again = self.yank("heron", "libz", "2", 9)
        self.assertEqual((again[0], code(again)), (409, "already_yanked"))
        missing = self.yank("heron", "libz", "2.1", 9)
        self.assertEqual((missing[0], code(missing)), (409, "unknown_release"))
        r = self.yank(None, "libz", "2.0.0", 9)                                          # no ecosystem: plain
        self.assertEqual(r, (200, {"yank": {"ecosystem": "plain", "package": "libz", "version": "2.0.0", "day": 9}}))
        for body in ({"package": "libz", "version": "2.0", "day": 9}, {"ecosystem": "npm", "package": "libz", "version": "2.0", "day": 9},
                     {"ecosystem": "heron", "package": "libz", "day": 9}, {"ecosystem": "heron", "package": "libz", "version": "2.0"},
                     {"ecosystem": None, "package": "libz", "version": "2.0.0", "day": 9}):
            bad = self.s.post("/yanks", body, token=FEED)
            self.assertEqual((bad[0], code(bad)), (422, "validation_failed"), body)
        self.assertEqual(self.s.post("/yanks", {"package": "libz", "version": "2.0.0", "day": 9}, token=OPS)[0], 403)
        stale = self.yank("heron", "libz", "2.0", 8)
        self.assertEqual((stale[0], code(stale)), (409, "stale_time"))
        r = self.s.post("/releases", {"ecosystem": "heron", "package": "libz", "version": "2.0", "day": 9}, token=FEED)
        self.assertEqual((r[0], code(r)), (409, "already_released"))                    # a yanked release is still released
        self.scan("d1", 9, ("heron", "libz", "2.0"))                                     # and a scan may report it
        self.s.restart()
        again = self.yank("heron", "libz", "2.0", 9)
        self.assertEqual((again[0], code(again)), (409, "already_yanked"))

    def test_no_plan_upgrades_to_a_yanked_release(self):
        for policy in ("baseline", None):
            self.assertEqual(self.s.reset(FLEET)[0], 204)
            self.release("heron", "libz", "1.0", "2.0", "3.0")
            self.release("crane", "libz", "1.0", "2.0")
            self.advisory("A1", "heron", "libz", [(None, "2.0")], severity=80)
            self.advisory("A2", "crane", "libz", [(None, "2.0")], severity=80)
            self.scan("d1", 0, ("heron", "libz", "1.0"), ("crane", "libz", "1.0"))
            self.assertEqual(self.yank("heron", "libz", "2.0.0", 1)[0], 200)
            self.assertEqual(self.yank("crane", "libz", "2.0-0", 1)[0], 200)
            self.assertEqual(self.plan(1, 5, policy), [("d1", "heron", "libz", "3.0")], policy)   # crane: nothing left that closes
            self.s.restart()
            self.assertEqual(self.plan(2, 5, policy), [("d1", "heron", "libz", "3.0")], policy)
            self.release("crane", "libz", "2.1", day=2)
            self.assertEqual(sorted(self.plan(3, 5, policy)), [("d1", "crane", "libz", "2.1"), ("d1", "heron", "libz", "3.0")])


class Freezes(Base):
    def freeze(self, dep, first, last, day, token=OPS, key="auto"):
        return self.s.post("/freezes", {"deployment_id": dep, "from": first, "until": last, "day": day}, token=token, key=key)

    def test_freeze_answers_and_errors(self):
        want = (201, {"freeze": {"deployment_id": "d1", "from": 12, "until": 15, "day": 10}})
        self.assertEqual(self.freeze("d1", 12, 15, 10, key="f1"), want)
        self.assertEqual(self.freeze("d1", 12, 15, 10, key="f1"), want)                  # the same key: the same answer
        self.assertEqual(self.freeze("d1", 12, 15, 10, key="f2"), want)                  # an equal freeze is another freeze
        self.assertEqual(self.freeze("d1", 10, 10, 10, token=T1)[0], 201)                # its own team; one day long
        for token, dep in ((T2, "d1"), (T1, "d4"), (OPS, "nope"), (T1, "nope")):
            r = self.freeze(dep, 12, 15, 10, token=token)
            self.assertEqual((r[0], code(r)), (404, "not_found"), (token, dep))
        for token in (FEED, SCAN):
            self.assertEqual(self.freeze("d1", 12, 15, 10, token=token)[0], 403)
        for first, last, day in ((9, 15, 10), (12, 11, 10), ("12", 15, 10), (12, None, 10), (12, 15, -1), (12.0, 15, 10)):
            r = self.freeze("d1", first, last, day)
            self.assertEqual((r[0], code(r)), (422, "validation_failed"), (first, last, day))
        r = self.s.post("/freezes", {"deployment_id": "d1", "from": 12, "day": 10}, token=OPS)
        self.assertEqual((r[0], code(r)), (422, "validation_failed"))
        r = self.freeze("d1", 12, 15, 9)
        self.assertEqual((r[0], code(r)), (409, "stale_time"))

    def test_a_plan_has_no_upgrade_of_a_frozen_deployment(self):
        for policy in ("baseline", None):
            self.assertEqual(self.s.reset(FLEET)[0], 204)
            self.release("plain", "liba", "1.0.0", "1.1.0")
            self.advisory("A1", "plain", "liba", [(None, "1.1.0")], severity=80)
            self.scan("d1", 0, ("plain", "liba", "1.0.0"))
            self.scan("d4", 0, ("plain", "liba", "1.0.0"))
            self.assertEqual(self.freeze("d1", 2, 3, 1, token=T1)[0], 201)
            self.assertEqual(self.freeze("d1", 5, 5, 1)[0], 201)
            both = [("d1", "plain", "liba", "1.1.0"), ("d4", "plain", "liba", "1.1.0")]
            self.assertEqual(self.plan(1, 5, policy), both, policy)                       # the day before `from`
            self.assertEqual(self.plan(2, 5, policy), both[1:], policy)                   # `from`
            self.s.restart()
            self.assertEqual(self.plan(3, 5, policy), both[1:], policy)                   # `until`
            self.assertEqual(self.plan(4, 5, policy), both, policy)
            self.assertEqual(self.plan(5, 5, policy), both[1:], policy)                   # the second freeze
            doc = self.s.call("GET", "/_test/export")
            self.assertEqual(self.s.reset(FLEET)[0], 204)
            self.assertIn(self.s.call("POST", "/_test/import", body=doc[1])[0], (200, 204))
            self.assertEqual(self.plan(6, 5, policy), both, policy)


if __name__ == "__main__":
    unittest.main()
