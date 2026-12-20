"""Stage 2, "Ecosystems": a package is its ecosystem and its name; the field and its default;
every record carries it; package order; GET /exposures?ecosystem=."""
from __future__ import annotations

from api import (Case, FEED, OPS, T1, T2, advise, advisory_body, exposures, get, named, plan,
                 post, release, rng, scan, up)

H1_RANGES = [rng(None, "2.0")]
BAD_ECOSYSTEMS = ("npm", "Heron", "PLAIN", "", " wren", "wren ", 7, True, ["wren"], {"a": 1})


def h1(day=0, **fields):
    return advise("H1", "heron", "libz", H1_RANGES, day, **fields)


class TwoPackages(Case):
    def test_one_name_in_two_ecosystems_is_two_packages(self):                # S2-01
        self.ok(release("wren", "libz", "1.0.0"), 201, "wren libz 1.0.0")
        self.ok(release("crane", "libz", "1.0.0"), 201, "crane libz 1.0.0 is another package")
        self.error(release("wren", "libz", "1.0.0"), 409, "already_released", "wren libz again")
        self.error(release("crane", "libz", "1.0.0"), 409, "already_released", "crane libz again")
        self.ok(release(None, "libz", "1.0.0"), 201, "plain libz 1.0.0 is a third package")
        self.ok(advise("W1", "wren", "libz", [rng(None, "2.0.0")]), 201, "W1 on wren libz")
        got = scan("d1", 0, [("wren", "libz", "1.0.0"), ("crane", "libz", "1.0.0"),
                             (None, "libz", "1.0.0")])
        self.ok(got, 200, "d1 runs libz of three ecosystems")
        self.assertEqual(self.deployment("d1")["packages"], [
            {"ecosystem": "crane", "package": "libz", "version": "1.0.0"},
            {"ecosystem": "plain", "package": "libz", "version": "1.0.0"},
            {"ecosystem": "wren", "package": "libz", "version": "1.0.0"}])
        rows = self.open_exposures()
        self.assertEqual([(r["deployment_id"], r["advisory_id"], r["ecosystem"], r["package"])
                          for r in rows], [("d1", "W1", "wren", "libz")])

    def test_a_release_in_one_ecosystem_is_unknown_in_another(self):          # S2-01
        self.ok(release("wren", "libz", "1.0.0"), 201)
        self.error(scan("d1", 0, [("crane", "libz", "1.0.0")]), 409, "unknown_release",
                   "crane libz 1.0.0 was never released")
        self.error(scan("d1", 0, [(None, "libz", "1.0.0")]), 409, "unknown_release",
                   "plain libz 1.0.0 was never released")
        self.ok(scan("d1", 0, [("wren", "libz", "1.0.0")]), 200)

    def test_an_advisory_touches_its_own_ecosystem_only(self):                # S2-01
        for ecosystem in ("wren", "crane"):
            self.ok(release(ecosystem, "libz", "1.0.0"), 201)
        self.ok(scan("d1", 0, [("wren", "libz", "1.0.0"), ("crane", "libz", "1.0.0")]), 200)
        self.ok(advise("C1", "crane", "libz", [rng(None, None)]), 201, "C1 on crane libz")
        rows = self.open_exposures()
        self.assertEqual([(r["advisory_id"], r["ecosystem"]) for r in rows], [("C1", "crane")])

    def test_a_scan_lists_a_package_once(self):                               # S2-01, S1 §8
        self.ok(release(None, "libz", "1.0.0"), 201)
        self.ok(release(None, "libz", "1.1.0"), 201)
        self.ok(release("heron", "libz", "1.0"), 201)
        self.refused(scan("d1", 0, [(None, "libz", "1.0.0"), ("plain", "libz", "1.1.0")]),
                     "plain libz twice, once by default")
        self.refused(scan("d1", 0, [("heron", "libz", "1.0"), ("heron", "libz", "1.0")]),
                     "heron libz twice")
        self.ok(scan("d1", 0, [("heron", "libz", "1.0"), ("plain", "libz", "1.0.0")]), 200,
                "libz of two ecosystems is two packages")


class TheField(Case):
    def test_without_the_field_the_package_is_plain(self):                    # S2-02
        got = self.ok(release(None, "libz", "1.0.0"), 201)
        self.assertEqual(got.json, {"release": {"ecosystem": "plain", "package": "libz",
                                                "version": "1.0.0", "day": 0}})
        self.error(release("plain", "libz", "1.0.0"), 409, "already_released",
                   "plain by name is the same package")
        got = self.ok(advise("A1", None, "libz", [rng("1.0.0", "1.2.0")]), 201)
        self.assertEqual(got.json["advisory"]["ecosystem"], "plain")
        got = self.ok(scan("d1", 0, [(None, "libz", "1.0.0")]), 200)
        self.assertEqual(got.json["deployment"]["packages"],
                         [{"ecosystem": "plain", "package": "libz", "version": "1.0.0"}])
        self.assertEqual(self.open_exposures()[0]["ecosystem"], "plain")

    def test_each_of_the_four_is_accepted(self):                              # S2-02
        for ecosystem, version in (("plain", "1.0.0"), ("wren", "1.0.0"), ("heron", "1.0"),
                                   ("crane", "1.0")):
            with self.subTest(ecosystem=ecosystem):
                got = self.ok(release(ecosystem, "libz", version), 201)
                self.assertEqual(got.json, {"release": {"ecosystem": ecosystem,
                                                        "package": "libz", "version": version,
                                                        "day": 0}})

    def test_any_other_value_is_422_on_a_release(self):                       # S2-02
        for bad in BAD_ECOSYSTEMS:
            with self.subTest(ecosystem=bad):
                self.refused(release(bad, "libz", "1.0.0"), f"ecosystem {bad!r}")
        self.ok(release(None, "libz", "1.0.0"), 201, "nothing was released by the refusals")

    def test_any_other_value_is_422_on_an_advisory(self):                     # S2-02
        for bad in BAD_ECOSYSTEMS:
            with self.subTest(ecosystem=bad):
                self.refused(advise("A1", bad, "libz", [rng(None, None)]), f"ecosystem {bad!r}")
        self.ok(advise("A1", None, "libz", [rng(None, None)]), 201, "A1 is still free")

    def test_any_other_value_is_422_in_a_scan_entry(self):                    # S2-02
        self.ok(release(None, "libz", "1.0.0"), 201)
        for bad in BAD_ECOSYSTEMS:
            with self.subTest(ecosystem=bad):
                self.refused(scan("d1", 0, [{"ecosystem": bad, "package": "libz",
                                             "version": "1.0.0"}]), f"ecosystem {bad!r}")
        self.assertEqual(self.deployment("d1")["last_scan_day"], None)

    def test_null_is_another_value(self):                                     # S2-02 (reading)
        self.refused(post("/releases", FEED, {"ecosystem": None, "package": "libz",
                                              "version": "1.0.0", "day": 0}), "ecosystem null")
        self.refused(post("/advisories", FEED, dict(advisory_body("A1", None, "libz",
                                                                  [rng(None, None)]),
                                                    ecosystem=None)), "ecosystem null")


class Records(Case):
    def test_every_record_that_names_a_package_carries_its_ecosystem(self):   # S2-03
        got = self.ok(release("heron", "libz", "1.9"), 201)
        self.assertEqual(got.json, {"release": {"ecosystem": "heron", "package": "libz",
                                                "version": "1.9", "day": 0}})
        self.ok(release("heron", "libz", "2.0"), 201)
        advisory = {"advisory_id": "H1", "ecosystem": "heron", "package": "libz",
                    "ranges": [{"introduced": None, "fixed": "2.0"}], "severity": 75,
                    "likelihood": 120, "published_day": 0, "exploited_day": None}
        self.assertEqual(self.ok(h1(), 201).json, {"advisory": advisory})
        self.assertEqual(self.ok(get("/advisories/H1", OPS), 200).json, {"advisory": advisory})
        deployment = {"deployment_id": "d1", "team_id": "t1", "criticality": 3,
                      "windows": [0, 3], "last_scan_day": 0,
                      "packages": [{"ecosystem": "heron", "package": "libz", "version": "1.9"}]}
        self.assertEqual(self.ok(scan("d1", 0, [("heron", "libz", "1.9")]), 200).json,
                         {"deployment": deployment})
        self.assertEqual(self.deployment("d1", T1), deployment)
        self.assertEqual(self.ok(exposures(), 200).json, {"has_more": False, "exposures": [
            {"deployment_id": "d1", "advisory_id": "H1", "ecosystem": "heron",
             "package": "libz", "version": "1.9", "opened_day": 0, "fix_by": 30,
             "exploited": False, "overdue": False}]})
        self.assertEqual(self.ok(plan(0, 1), 201).json, {"plan": {
            "day": 0, "slots": 1, "upgrades": [up("d1", "heron", "libz", "2.0")]}})

    def test_a_plain_package_shows_plain_in_the_same_places(self):            # S2-03
        self.ok(release(None, "libz", "1.0.0"), 201)
        self.ok(release(None, "libz", "1.2.0"), 201)
        got = self.ok(advise("A1", None, "libz", [rng("1.0.0", "1.2.0")]), 201)
        self.assertEqual(got.json["advisory"]["ecosystem"], "plain")
        self.assertEqual(self.ok(get("/advisories/A1", OPS), 200).json["advisory"]["ecosystem"],
                         "plain")
        self.ok(scan("d1", 0, [(None, "libz", "1.0.0")]), 200)
        self.assertEqual(self.deployment("d1")["packages"],
                         [{"ecosystem": "plain", "package": "libz", "version": "1.0.0"}])
        self.assertEqual(self.open_exposures(), [
            {"deployment_id": "d1", "advisory_id": "A1", "ecosystem": "plain",
             "package": "libz", "version": "1.0.0", "opened_day": 0, "fix_by": 30,
             "exploited": False, "overdue": False}])
        self.assertEqual(self.upgrades(plan(0, 1)), [up("d1", "plain", "libz", "1.2.0")])


class PackageOrder(Case):
    def test_packages_are_in_ecosystem_then_package_order(self):              # S2-04
        sent = [("wren", "zlib", "1.0.0"), (None, "zlib", "1.0.0"), ("heron", "abc", "1.0"),
                ("crane", "zz", "1.0"), ("heron", "a-b", "1.0"), ("crane", "0a", "1.0"),
                ("wren", "abc", "1.0.0")]
        for ecosystem, package, version in sent:
            self.ok(release(ecosystem, package, version), 201)
        want = [{"ecosystem": e, "package": p, "version": v} for e, p, v in (
            ("crane", "0a", "1.0"), ("crane", "zz", "1.0"), ("heron", "a-b", "1.0"),
            ("heron", "abc", "1.0"), ("plain", "zlib", "1.0.0"), ("wren", "abc", "1.0.0"),
            ("wren", "zlib", "1.0.0"))]
        got = self.ok(scan("d1", 0, sent), 200)
        self.assertEqual(got.json["deployment"]["packages"], want)
        self.assertEqual(self.deployment("d1")["packages"], want)
        self.ok(scan("d1", 0, list(reversed(sent))), 200)
        self.assertEqual(self.deployment("d1")["packages"], want)


class ExposureFilter(Case):
    def build(self):
        self.ok(release("heron", "libz", "1.9"), 201)
        self.ok(release(None, "app", "1.0.0"), 201)
        self.ok(release("wren", "app", "1.0.0"), 201)
        self.ok(h1(), 201)
        self.ok(advise("P1", None, "app", [rng(None, "1.1.0")]), 201)
        self.ok(advise("W1", "wren", "app", [rng(None, "1.1.0")]), 201)
        running = [("heron", "libz", "1.9"), (None, "app", "1.0.0"), ("wren", "app", "1.0.0")]
        for deployment_id in ("d1", "d2", "d3"):
            self.ok(scan(deployment_id, 0, running), 200)

    def pairs(self, token=OPS, **query):
        return [(r["deployment_id"], r["advisory_id"]) for r in self.open_exposures(token, **query)]

    def test_only_the_exposures_of_that_ecosystem(self):                      # S2-05
        self.build()
        self.assertEqual(self.pairs(), [(d, a) for d in ("d1", "d2", "d3")
                                        for a in ("H1", "P1", "W1")])
        self.assertEqual(self.pairs(ecosystem="heron"), [("d1", "H1"), ("d2", "H1"), ("d3", "H1")])
        self.assertEqual(self.pairs(ecosystem="plain"), [("d1", "P1"), ("d2", "P1"), ("d3", "P1")])
        self.assertEqual(self.pairs(ecosystem="wren"), [("d1", "W1"), ("d2", "W1"), ("d3", "W1")])
        self.assertEqual(self.ok(exposures(ecosystem="crane"), 200).json,
                         {"exposures": [], "has_more": False})
        for row in self.open_exposures(ecosystem="heron"):
            self.assertEqual((row["ecosystem"], row["package"]), ("heron", "libz"))

    def test_it_combines_with_the_other_parameters(self):                     # S2-05
        self.build()
        self.assertEqual(self.pairs(ecosystem="heron", deployment_id="d2"), [("d2", "H1")])
        self.assertEqual(self.pairs(T1, ecosystem="plain"), [("d1", "P1"), ("d3", "P1")])
        self.assertEqual(self.pairs(T2, ecosystem="wren"), [("d2", "W1")])
        first = self.ok(exposures(ecosystem="heron", limit=2), 200).json
        self.assertEqual(([(r["deployment_id"], r["advisory_id"]) for r in first["exposures"]],
                          first["has_more"]), ([("d1", "H1"), ("d2", "H1")], True))
        rest = self.ok(exposures(ecosystem="heron", limit=2, after="d2/H1"), 200).json
        self.assertEqual(([(r["deployment_id"], r["advisory_id"]) for r in rest["exposures"]],
                          rest["has_more"]), ([("d3", "H1")], False))
        self.assertEqual(self.pairs(ecosystem="plain", after="d1/H1", limit=1), [("d1", "P1")])
        self.error(exposures(T1, ecosystem="heron", deployment_id="d2"), 404, "not_found",
                   "another team's deployment")

    def test_any_other_value_is_422(self):                                    # S2-05
        self.build()
        for bad in ("npm", "Heron", "", "plain,wren", " heron"):
            with self.subTest(ecosystem=bad):
                self.refused(exposures(ecosystem=bad), f"?ecosystem={bad!r}")
                self.refused(exposures(T1, ecosystem=bad), f"?ecosystem={bad!r} by a team")

    def test_a_bad_value_beside_another_bad_parameter_is_422(self):           # S2-05, S1-53, S1-54
        # each parameter alone is 422; together the answer is 422 whichever is looked at first
        self.build()
        for query in ({"ecosystem": "npm", "limit": "0"}, {"ecosystem": "", "limit": "501"},
                      {"ecosystem": "Heron", "limit": "abc"}, {"ecosystem": "npm", "after": "d1"},
                      {"ecosystem": "", "after": "d1/H1/x"},
                      {"ecosystem": "npm", "limit": "0", "after": "/H1"},
                      {"ecosystem": "heron", "limit": "0"}, {"ecosystem": "heron", "after": "d1"},
                      {"ecosystem": "npm", "limit": "2"}, {"ecosystem": "npm", "after": "d1/H1"}):
            with self.subTest(query=query):
                self.refused(exposures(**query), f"{query}")
                self.refused(exposures(T1, **query), f"{query} by a team")
