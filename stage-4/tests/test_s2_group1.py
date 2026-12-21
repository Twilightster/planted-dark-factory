"""Stage 2 group 1: ecosystems, the four version orders, the same version, the written text."""
import unittest

from helpers import Running, code

from app import orders

FEED, SCAN, OPS, T1 = "tok-feed", "tok-scan", "tok-ops", "tok-t1"


class Orders(unittest.TestCase):
    """Each list is oldest first; entries in one inner tuple are the same version."""

    def ladder(self, parse, steps):
        keys = []
        for step in steps:
            same = step if isinstance(step, tuple) else (step,)
            found = [parse(text) for text in same]
            for text, key in zip(same, found):
                self.assertIsNotNone(key, text)
                self.assertEqual(key, found[0], same)
            keys.append((found[0], same[0]))
        for (low, a), (high, b) in zip(keys, keys[1:]):
            self.assertLess(low, high, "%s should be older than %s" % (a, b))

    def refused(self, parse, texts):
        for text in texts:
            self.assertIsNone(parse(text), text)

    def test_plain(self):
        self.ladder(orders.plain, ["0.0.0", "1.9.0", "1.10.0", "2.0.0", "999999999.0.0"])
        self.refused(orders.plain, ["1.0", "1.0.0-rc.1", "1.0.0+b", "01.0.0", "1234567890.0.0", "1.0.0\n", ""])

    def test_wren(self):
        self.ladder(orders.wren, [
            "1.3.9", "1.4.0-alpha", "1.4.0-alpha.beta", "1.4.0-alpha.1", "1.4.0-beta", "1.4.0-rc",
            "1.4.0-rc.rc", "1.4.0-rc.2", ("1.4.0-rc.10", "1.4.0-rc.10+exp.7"), "1.4.0-rc.10.0", "1.4.0-0",
            "1.4.0-7", ("1.4.0", "1.4.0+exp.7", "1.4.0+007"), "1.4.1-a"])
        self.ladder(orders.wren, ["1.0.0-A", "1.0.0-a", "1.0.0-a-", "1.0.0-b"])   # strings, character by character
        self.refused(orders.wren, ["1.4", "1.4.0-", "1.4.0-01", "1.4.0-a..b", "1.4.0+", "1.4.0+a..b", "1.4.0-a_b",
                                   "1.4.0-1234567890", "1.4.0+a+b", "01.4.0", "1.4.0-rc.", "1.4.0 "])
        for text in ("1.4.0-0a", "1.4.0--", "1.4.0+01", "1.4.0-rc.2+exp.7", "1.4.0-999999999"):
            self.assertIsNotNone(orders.wren(text), text)

    def test_heron(self):
        self.ladder(orders.heron, [
            "1.4.2", "1.10", "2.0.dev0", "2.0.dev1", "2.0a1", "2.0a2", "2.0b1", "2.0rc1", "2.0rc2",
            ("2.0", "2", "2.0.0.0.0", "0!2.0"), "2.0.post0", "2.0.post3", "2.0.0.0.1", "2.0.1", "3.1.dev0", "1!0.3"])
        self.refused(orders.heron, ["2.0.0.0.0.0", "2.0c1", "2.0rc", "2.0.post", "2.0post1", "2.0.rc1", "01.2", "2.0rc01",
                                    "2.0rc1.post1", "!2", "2.", "v2", "1!", "1234567890", "2.0-1", ""])

    def test_crane(self):
        self.ladder(orders.crane, [
            "0.9", "1.2~~", "1.2~", "1.2~rc1-9", ("1.2~rc1-09.0", "1.2~rc1-9.0"), ("1.2", "1.2-0", "1.02", "0:1.2", "1.2-00"),
            "1.2-0.1", "1.2-1", "1.2-1.1", "1.2-3", "1.2A", ("1.2a", "1.2a0"), "1.2ab", "1.2b", ("1.2.", "1.2.0"), "1.2+",
            "1.9+z", "1.10", "1.10+dfsg.1", "1.10+dfsg.2", "1:0.1", "2:0.9~rc1-1"])
        self.refused(orders.crane, ["a1", "1.2-", "1.2-3-4", "1.1234567890", "01:1", ":1", "1.2_3", "-1", "1:",
                                    "1.2-1234567890", "1:a", "1.2 ", ""])
        for text in ("1.000000001", "1.2-a", "1.2-~", "999999999:1"):
            self.assertIsNotNone(orders.crane(text), text)


class Records(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Running()

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def setUp(self):
        self.assertEqual(self.s.reset()[0], 204)

    def release(self, eco, package, version, day=0):
        body = {"package": package, "version": version, "day": day}
        if eco is not None:
            body["ecosystem"] = eco
        return self.s.post("/releases", body, token=FEED)

    def advisory(self, adv_id, eco, package, ranges, severity=50, day=0):
        body = {"advisory_id": adv_id, "ecosystem": eco, "package": package, "severity": severity, "likelihood": 0,
                "day": day, "ranges": [{"introduced": a, "fixed": b} for a, b in ranges]}
        return self.s.post("/advisories", body, token=FEED)

    def scan(self, dep, day, *packages):
        entries = [{"ecosystem": e, "package": p, "version": v} for e, p, v in packages]
        return self.s.post("/deployments/%s/scans" % dep, {"day": day, "packages": entries}, token=SCAN)

    def is422(self, r, note=None):
        self.assertEqual((r[0], code(r)), (422, "validation_failed"), note)

    def test_ecosystem_field_and_default(self):
        self.assertEqual(self.release("heron", "libz", "2.0"),
                         (201, {"release": {"ecosystem": "heron", "package": "libz", "version": "2.0", "day": 0, "requires": []}}))
        self.assertEqual(self.release(None, "libz", "2.0.0"),     # without the field: plain, another package
                         (201, {"release": {"ecosystem": "plain", "package": "libz", "version": "2.0.0", "day": 0, "requires": []}}))
        for eco in ("", "Heron", "npm", 1, None, ["heron"]):
            self.is422(self.release(eco if eco is not None else 0, "libz", "3.0.0"), eco)
            self.is422(self.advisory("A9", eco, "libz", [(None, None)]), eco)
            self.is422(self.scan("d1", 0, (eco, "libz", "2.0.0")), eco)
        self.is422(self.s.post("/releases", {"ecosystem": None, "package": "libz", "version": "3.0.0", "day": 0}, token=FEED))

    def test_version_must_be_of_the_packages_ecosystem(self):
        self.is422(self.release("plain", "libz", "2.0"))              # a heron text, not plain
        self.is422(self.release("heron", "libz", "2.0-1"))            # a crane text, not heron
        self.is422(self.release("wren", "libz", "1.4"))
        self.is422(self.release("crane", "libz", "1!2"))
        self.is422(self.advisory("A1", "wren", "libz", [("1.0", None)]))   # a range's bounds are in its ecosystem
        self.assertEqual(self.release("crane", "libz", "1.2-3")[0], 201)
        self.is422(self.scan("d1", 0, ("crane", "libz", "1.2_3")))

    def test_sixty_four_characters(self):
        long_ok = "1.0.0-" + "a" * 58          # 64 characters
        self.assertEqual(len(long_ok), 64)
        self.assertEqual(self.release("wren", "libz", long_ok)[0], 201)
        self.is422(self.release("wren", "libz", long_ok + "a"))
        self.is422(self.release("crane", "libz", "1." + "a" * 63))
        self.is422(self.advisory("A1", "wren", "libz", [(None, long_ok + "a")]))
        self.is422(self.scan("d1", 0, ("wren", "libz", long_ok + "a")))
        self.assertEqual(self.advisory("A1", "wren", "libz", [(None, long_ok)])[0], 201)

    def test_the_same_version_is_released_once_and_scanned_under_any_text(self):
        self.assertEqual(self.release("heron", "libz", "2.0")[0], 201)
        r = self.release("heron", "libz", "2.0.0")                    # the same version, written differently
        self.assertEqual((r[0], code(r)), (409, "already_released"))
        self.assertEqual(self.release("crane", "libz", "2.0")[0], 201)    # same name, another ecosystem
        r = self.scan("d1", 1, ("heron", "libz", "0!2.0.0"), ("crane", "libz", "2.0-0"))
        self.assertEqual(r[0], 200, r)
        self.assertEqual(r[1]["deployment"]["packages"], [          # as this scan wrote them
            {"ecosystem": "crane", "package": "libz", "version": "2.0-0"},
            {"ecosystem": "heron", "package": "libz", "version": "0!2.0.0"}])
        r = self.scan("d1", 2, ("heron", "libz", "2.0.1"))
        self.assertEqual((r[0], code(r)), (409, "unknown_release"))
        r = self.scan("d1", 2, ("wren", "libz", "2.0.0"))             # released in heron and crane, not in wren
        self.assertEqual((r[0], code(r)), (409, "unknown_release"))
        self.is422(self.scan("d1", 2, ("heron", "libz", "2.0"), ("heron", "libz", "2.0.0")))   # one package twice

    def test_package_order_is_ecosystem_then_name(self):
        for eco, name in (("wren", "abc"), ("crane", "zed"), ("plain", "mid"), ("heron", "abc"), ("crane", "abc")):
            self.assertEqual(self.release(eco, name, "1.0.0")[0], 201)
        r = self.scan("d1", 0, ("wren", "abc", "1.0.0"), ("crane", "zed", "1.0.0"), ("plain", "mid", "1.0.0"),
                      ("heron", "abc", "1.0.0"), ("crane", "abc", "1.0.0"))
        self.assertEqual([(p["ecosystem"], p["package"]) for p in r[1]["deployment"]["packages"]],
                         [("crane", "abc"), ("crane", "zed"), ("heron", "abc"), ("plain", "mid"), ("wren", "abc")])
        self.assertEqual(self.s.call("GET", "/deployments/d1", token=T1)[1]["deployment"], r[1]["deployment"])

    def test_exposure_uses_the_ecosystems_order_and_keeps_the_text(self):
        for version in ("1.4.0-rc.2", "1.4.0"):
            self.assertEqual(self.release("wren", "libz", version)[0], 201)
        for version in ("1.4.0", "1.5.0"):
            self.assertEqual(self.release("plain", "libz", version)[0], 201)
        r = self.advisory("A1", "wren", "libz", [("1.4.0-rc.1", "1.4.0+build.9")], severity=75, day=3)
        self.assertEqual(r, (201, {"advisory": {
            "advisory_id": "A1", "ecosystem": "wren", "package": "libz",
            "ranges": [{"introduced": "1.4.0-rc.1", "fixed": "1.4.0+build.9"}],   # as published
            "severity": 75, "likelihood": 0, "published_day": 3, "exploited_day": None,
            "amended_day": None, "withdrawn_day": None}}))   # stage 4: always on the record
        self.assertEqual(self.s.call("GET", "/advisories/A1", token=OPS), (200, r[1]))
        r = self.scan("d1", 4, ("wren", "libz", "1.4.0-rc.2+exp.7"), ("plain", "libz", "1.4.0"))
        self.assertEqual(r[0], 200, r)
        want = {"deployment_id": "d1", "advisory_id": "A1", "ecosystem": "wren", "package": "libz",
                "version": "1.4.0-rc.2+exp.7", "via": ["libz"], "opened_day": 4, "fix_by": 34, "exploited": False, "overdue": False,
                "accepted_until": None}
        self.assertEqual(self.s.call("GET", "/exposures", token=OPS), (200, {"exposures": [want], "has_more": False}))
        r = self.scan("d1", 5, ("wren", "libz", "1.4.0+exp.7"), ("plain", "libz", "1.4.0"))   # fixed is outside
        self.assertEqual(self.s.call("GET", "/exposures", token=OPS)[1]["exposures"], [])

    def test_exposures_by_ecosystem(self):
        for eco in ("plain", "heron"):
            for version in ("1.0.0", "2.0.0"):
                self.assertEqual(self.release(eco, "libz", version)[0], 201)
        self.assertEqual(self.advisory("A1", "plain", "libz", [(None, "2.0.0")])[0], 201)
        self.assertEqual(self.advisory("A2", "heron", "libz", [(None, "2.0")])[0], 201)
        self.assertEqual(self.scan("d1", 1, ("plain", "libz", "1.0.0"), ("heron", "libz", "1"))[0], 200)

        def listed(query, token=OPS):
            r = self.s.call("GET", "/exposures" + query, token=token)
            self.assertEqual(r[0], 200, r)
            return [(e["advisory_id"], e["ecosystem"], e["version"]) for e in r[1]["exposures"]], r[1]["has_more"]
        self.assertEqual(listed(""), ([("A1", "plain", "1.0.0"), ("A2", "heron", "1")], False))
        self.assertEqual(listed("?ecosystem=heron"), ([("A2", "heron", "1")], False))
        self.assertEqual(listed("?ecosystem=plain&limit=1", T1), ([("A1", "plain", "1.0.0")], False))
        self.assertEqual(listed("?ecosystem=crane"), ([], False))
        self.assertEqual(listed("?ecosystem=heron&after=d1/A1"), ([("A2", "heron", "1")], False))
        for query in ("?ecosystem=", "?ecosystem=npm", "?ecosystem=Heron", "?ecosystem=heron&ecosystem=heron"):
            self.is422(self.s.call("GET", "/exposures" + query, token=OPS), query)

    def test_plan_names_the_ecosystem_and_the_release_as_released(self):
        for version in ("1.0", "2.0", "3.0"):
            self.assertEqual(self.release("heron", "libz", version)[0], 201)
        self.assertEqual(self.advisory("A1", "heron", "libz", [(None, "2.0.0")], severity=80)[0], 201)
        self.assertEqual(self.scan("d1", 0, ("heron", "libz", "1.0.0.0"))[0], 200)
        r = self.s.post("/plans", {"day": 0, "slots": 1}, token=OPS)
        self.assertEqual(r[0], 201, r)
        (upgrade,) = r[1]["plan"]["upgrades"]
        self.assertEqual({k: upgrade[k] for k in ("deployment_id", "ecosystem", "package")},
                         {"deployment_id": "d1", "ecosystem": "heron", "package": "libz"})
        self.assertIn(upgrade["version"], ("2.0", "3.0"))        # a released text, not the scan's or the range's
        self.assertEqual(list(upgrade), ["deployment_id", "ecosystem", "package", "version"])

    def test_restart_and_export_keep_ecosystems(self):
        self.assertEqual(self.release("crane", "libz", "1.2-3")[0], 201)
        self.assertEqual(self.advisory("A1", "crane", "libz", [(None, None)])[0], 201)
        self.assertEqual(self.scan("d1", 1, ("crane", "libz", "1.02-3"))[0], 200)
        before = self.s.call("GET", "/exposures", token=OPS)
        self.s.restart()
        self.assertEqual(self.s.call("GET", "/exposures", token=OPS), before)
        r = self.release("crane", "libz", "1.2-03", day=1)
        self.assertEqual((r[0], code(r)), (409, "already_released"))
        doc = self.s.call("GET", "/_test/export")
        self.assertEqual(doc[0], 200)
        self.assertEqual(self.s.reset()[0], 204)
        self.assertIn(self.s.call("POST", "/_test/import", body=doc[1])[0], (200, 204))
        self.assertEqual(self.s.call("GET", "/exposures", token=OPS), before)


if __name__ == "__main__":
    unittest.main()
