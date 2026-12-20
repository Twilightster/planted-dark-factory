"""Stage 3 group 1: `requires` on a release, requires and holds, `via` on every exposure."""
import unittest

from test_s2_group2 import Base, FEED, OPS

from app import requires


def req(package, low=None, high=None):
    return {"package": package, "range": {"introduced": low, "fixed": high}}


NONE = object()   # the field left out


class Posting(Base):
    def post(self, package, version, needs=NONE, eco="wren", day=0):
        body = {"ecosystem": eco, "package": package, "version": version, "day": day}
        if needs is not NONE:
            body["requires"] = needs
        return self.s.post("/releases", body, token=FEED)


class Requirements(Posting):
    def test_the_record_always_shows_requires(self):
        needs = [req("libz", "1.2.0", "2.0.0")]
        status, body = self.post("app", "2.1.0", needs)[:2]
        self.assertEqual(status, 201)
        self.assertEqual(body, {"release": {"ecosystem": "wren", "package": "app", "version": "2.1.0", "day": 0,
                                            "requires": needs}})   # libz has no release yet
        self.assertEqual(self.post("app", "2.2.0")[1]["release"]["requires"], [])
        self.assertEqual(self.post("app", "2.3.0", [])[1]["release"]["requires"], [])
        plain = self.s.post("/releases", {"package": "liba", "version": "1.0.0", "day": 0,
                                          "requires": [req("libb", None, None)]}, token=FEED)
        self.assertEqual(plain[1]["release"]["requires"], [req("libb")])

    def test_up_to_ten_other_packages_once_each(self):
        ten = [req("p%d" % n) for n in range(10)]
        self.assertEqual(self.post("app", "1.0.0", ten)[0], 201)
        self.assertEqual(self.post("app", "1.1.0", ten + [req("p10")])[0], 422)
        self.assertEqual(self.post("app", "1.1.0", [req("app")])[0], 422)                      # its own package
        self.assertEqual(self.post("app", "1.1.0", [req("libz"), req("libz", "1.0.0")])[0], 422)  # twice
        for bad in (None, {}, "libz", [None], ["libz"], [{"package": "libz"}], [{"range": {"introduced": None, "fixed": None}}],
                    [dict(req("libz"), ecosystem="wren")], [req("Libz")], [req("libz", "2.0.0", "1.0.0")],
                    [req("libz", "1.0.0", "1.0.0")], [req("libz", "1.0", None)], [{"package": "libz", "range": None}],
                    [{"package": "libz", "range": {"introduced": None}}]):
            self.assertEqual(self.post("app", "1.1.0", bad)[0], 422, bad)
        self.assertEqual(self.post("app", "1.1.0", [req("libz", "1.0.0", "1.0.1")])[0], 201)   # nothing was taken before

    def test_a_range_is_in_the_order_of_the_releases_ecosystem(self):
        self.assertEqual(self.post("app", "1.0", [req("libz", "1.0", "1.0.post1")], eco="heron")[0], 201)
        self.assertEqual(self.post("app", "1.1", [req("libz", "1.0.post1", "1.0")], eco="heron")[0], 422)
        self.assertEqual(self.post("app", "1.0.0", [req("libz", "1.0.post1", None)], eco="plain")[0], 422)

    def test_requires_and_holds(self):
        self.release("wren", "libz", "1.4.0", "2.0.0")
        self.assertEqual(self.post("app", "2.1.0", [req("libz", "1.2.0", "2.0.0")])[0], 201)
        self.assertEqual(self.post("app", "2.2.0")[0], 201)
        state = self.s.service.state
        listed = requires.of(state, "wren/app", "2.1.0")
        self.assertEqual([r[0] for r in listed], ["wren/libz"])
        self.assertEqual(requires.of(state, "wren/app", "2.2.0"), ())
        self.assertEqual(requires.of(state, "wren/libz", "1.4.0"), ())
        one = listed[0]
        self.assertTrue(requires.holds({"wren/libz": "1.4.0"}, *one))
        self.assertFalse(requires.holds({"wren/libz": "2.0.0"}, *one))     # fixed is outside the range
        self.assertFalse(requires.holds({"plain/libz": "1.4.0"}, *one))    # not run at all

    def test_requirements_survive_a_restart(self):
        needs = [req("libz", "1.2.0", "2.0.0")]
        self.assertEqual(self.post("app", "2.1.0", needs)[0], 201)
        self.s.restart()
        self.assertEqual([r[0] for r in requires.of(self.s.service.state, "wren/app", "2.1.0")], ["wren/libz"])
        again = self.s.post("/releases", {"ecosystem": "wren", "package": "app", "version": "2.1.0", "day": 0,
                                          "requires": needs}, token=FEED)
        self.assertEqual(again[0], 409)


class Via(Posting):
    def via(self, dep="d1"):
        status, body = self.s.call("GET", "/exposures?deployment_id=%s" % dep, token=OPS)[:2]
        self.assertEqual(status, 200)
        return {e["advisory_id"]: e["via"] for e in body["exposures"]}

    def fleet(self):
        self.release("wren", "libz", "1.4.0")
        for client in ("worker", "api"):
            self.assertEqual(self.post(client, "1.0.0", [req("libz", None, "2.0.0")])[0], 201)
        self.assertEqual(self.post("top", "1.0.0", [req("api")])[0], 201)
        self.advisory("A1", "wren", "libz", [(None, "2.0.0")])
        self.advisory("A2", "wren", "api", [(None, "2.0.0")])

    def test_the_top_level_packages_that_reach_it_in_package_order(self):
        self.fleet()
        self.scan("d1", 0, ("wren", "libz", "1.4.0"), ("wren", "worker", "1.0.0"), ("wren", "api", "1.0.0"))
        self.assertEqual(self.via(), {"A1": ["api", "worker"], "A2": ["api"]})
        self.scan("d1", 0, ("wren", "libz", "1.4.0"))
        self.assertEqual(self.via(), {"A1": ["libz"]})                     # top-level itself
        self.scan("d1", 0, ("wren", "libz", "1.4.0"), ("wren", "worker", "1.0.0"), ("wren", "api", "1.0.0"),
                  ("wren", "top", "1.0.0"))
        self.assertEqual(self.via(), {"A1": ["top", "worker"], "A2": ["top"]})   # api is no longer top-level

    def test_a_requirement_counts_whether_or_not_it_holds(self):
        self.release("wren", "libz", "1.4.0")
        self.assertEqual(self.post("api", "1.0.0", [req("libz", "9.0.0", None)])[0], 201)
        self.advisory("A1", "wren", "libz", [(None, "2.0.0")])
        self.scan("d1", 0, ("wren", "libz", "1.4.0"), ("wren", "api", "1.0.0"))
        self.assertEqual(self.via(), {"A1": ["api"]})

    def test_a_circle_has_no_top_level_package(self):
        self.assertEqual(self.post("a", "1.0.0", [req("b")])[0], 201)
        self.assertEqual(self.post("b", "1.0.0", [req("a")])[0], 201)
        self.assertEqual(self.post("c", "1.0.0", [req("zz")])[0], 201)     # zz is not run: it changes nothing
        self.advisory("A1", "wren", "a", [(None, None)])
        self.advisory("A2", "wren", "c", [(None, None)])
        self.scan("d1", 0, ("wren", "a", "1.0.0"), ("wren", "b", "1.0.0"), ("wren", "c", "1.0.0"))
        self.assertEqual(self.via(), {"A1": [], "A2": ["c"]})

    def test_the_same_name_in_another_ecosystem_is_another_package(self):
        self.release("heron", "libz", "1.0")
        self.release("wren", "libz", "1.4.0")
        self.assertEqual(self.post("api", "1.0.0", [req("libz")])[0], 201)
        self.advisory("A1", "heron", "libz", [(None, None)])
        self.scan("d1", 0, ("heron", "libz", "1.0"), ("wren", "libz", "1.4.0"), ("wren", "api", "1.0.0"))
        self.assertEqual(self.via(), {"A1": ["libz"]})


if __name__ == "__main__":
    unittest.main()
