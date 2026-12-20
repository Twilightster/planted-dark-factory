"""Group 4: exposures — when they open and close, their fields, and the listing.

RULES.md rows: S1-02, S1-07, S1-15, S1-19, S1-46..S1-54.
"""
import urllib.parse

from api import OPS, T1, T2, Case, advise, change, exposures, flag, fleet, get, release, reset, scan

LIBZ = ("0.9.9", "1.0.0", "1.1.0", "1.1.9", "1.2.0", "3.0.0")


def exposure(deployment_id, advisory_id, version, opened_day, fix_by, exploited=False,
             overdue=False, package="libz"):
    return {"deployment_id": deployment_id, "advisory_id": advisory_id, "package": package,
            "version": version, "opened_day": opened_day, "fix_by": fix_by,
            "exploited": exploited, "overdue": overdue}


def pairs(listed):
    return [(e["deployment_id"], e["advisory_id"]) for e in listed]


class Opening(Case):
    def setUp(self):
        super().setUp()
        for version in LIBZ:
            self.status(release("libz", version, 0), 201)

    def listing(self):
        got = self.status(exposures(OPS), 200)
        self.assertIs(got.json["has_more"], False)
        self.assertEqual(set(got.json), {"exposures", "has_more"})
        return got.json["exposures"]

    def test_a_scan_opens_an_exposure(self):                                # S1-46
        self.status(advise("A1", 3), 201)
        self.assertEqual(self.listing(), [])
        self.status(scan("d1", 4, {"libz": "1.0.0"}), 200)
        got = self.status(exposures(OPS), 200)
        self.assertEqual(got.json, {"exposures": [exposure("d1", "A1", "1.0.0", 4, 34)],
                                    "has_more": False})

    def test_a_publication_opens_an_exposure(self):                         # S1-46
        self.status(scan("d1", 4, {"libz": "1.0.0"}), 200)
        self.assertEqual(self.listing(), [])
        self.status(advise("A1", 6), 201)
        self.assertEqual(self.listing(), [exposure("d1", "A1", "1.0.0", 6, 36)])

    def test_a_publication_opens_one_on_every_deployment_inside(self):      # S1-46, S1-02
        self.status(scan("d1", 1, {"libz": "1.0.0"}), 200)
        self.status(scan("d2", 1, {"libz": "1.1.0"}), 200)
        self.status(scan("d3", 1, {"libz": "1.2.0"}), 200)
        self.status(advise("A1", 2), 201)
        self.assertEqual(self.listing(), [exposure("d1", "A1", "1.0.0", 2, 32),
                                          exposure("d2", "A1", "1.1.0", 2, 32)])

    def test_range_bounds(self):                                            # S1-02 HR
        self.status(advise("A1", 0), 201)                 # [1.0.0, 1.2.0), severity 75
        self.status(scan("d1", 1, {"libz": "0.9.9"}), 200)
        self.assertEqual(self.listing(), [], "0.9.9 is older than introduced")
        self.status(scan("d1", 2, {"libz": "1.0.0"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A1", "1.0.0", 2, 32)],
                         "introduced itself is inside")
        self.status(scan("d1", 3, {"libz": "1.1.9"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A1", "1.1.9", 2, 32)],
                         "still inside: the same exposure, with the version now run")
        self.status(scan("d1", 4, {"libz": "1.2.0"}), 200)
        self.assertEqual(self.listing(), [], "fixed itself is outside")

    def test_null_bounds(self):                                             # S1-02
        self.status(release("libq", "5.0.0", 0), 201)
        self.status(advise("AF", 0, ranges=[{"introduced": None, "fixed": "1.2.0"}]), 201)
        self.status(advise("AI", 0, ranges=[{"introduced": "1.2.0", "fixed": None}]), 201)
        self.status(advise("AN", 0, package="libq", ranges=[{"introduced": None, "fixed": None}]),
                    201)
        self.status(scan("d1", 1, {"libz": "0.9.9"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "AF", "0.9.9", 1, 31)])
        self.status(scan("d1", 2, {"libz": "1.1.9"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "AF", "1.1.9", 1, 31)])
        self.status(scan("d1", 3, {"libz": "1.2.0"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "AI", "1.2.0", 3, 33)])
        self.status(scan("d1", 4, {"libz": "3.0.0", "libq": "5.0.0"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "AI", "3.0.0", 3, 33),
                                          exposure("d1", "AN", "5.0.0", 4, 34, package="libq")])

    def test_several_ranges(self):                                          # S1-02
        ranges = [{"introduced": "1.0.0", "fixed": "1.1.0"}, {"introduced": "1.2.0", "fixed": None}]
        self.status(advise("A3", 0, ranges=ranges), 201)
        self.status(scan("d1", 1, {"libz": "1.0.0"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A3", "1.0.0", 1, 31)])
        self.status(scan("d1", 2, {"libz": "1.1.0"}), 200)
        self.assertEqual(self.listing(), [], "between the two ranges")
        self.status(scan("d1", 3, {"libz": "1.2.0"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A3", "1.2.0", 3, 33)], "a new exposure")
        self.status(scan("d1", 4, {"libz": "3.0.0"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A3", "3.0.0", 3, 33)])

    def test_overlapping_ranges_give_one_exposure(self):                    # §9 one per pair
        ranges = [{"introduced": "1.0.0", "fixed": "1.2.0"}, {"introduced": None, "fixed": "3.0.0"},
                  {"introduced": None, "fixed": None}]
        self.status(advise("A4", 0, ranges=ranges), 201)
        self.status(scan("d1", 1, {"libz": "1.0.0"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A4", "1.0.0", 1, 31)])

    def test_another_package_is_not_exposed(self):                          # S1-02
        self.status(release("libq", "1.0.0", 0), 201)
        self.status(advise("A1", 0), 201)                 # libz
        self.status(scan("d1", 1, {"libq": "1.0.0"}), 200)
        self.assertEqual(self.listing(), [])
        self.status(scan("d1", 2, {"libq": "1.0.0", "libz": "1.0.0"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A1", "1.0.0", 2, 32)])

    def test_versions_compare_as_numbers(self):                             # S1-15 HR
        for version in ("1.9.0", "1.10.0", "9.0.0", "10.0.0", "1.2.9", "1.2.10"):
            self.status(release("num", version, 0), 201)
        self.status(advise("N1", 0, package="num", ranges=[{"introduced": "1.9.5", "fixed": None}]),
                    201)
        self.status(advise("N2", 0, package="num", ranges=[{"introduced": None, "fixed": "1.10.0"}]),
                    201)
        self.status(scan("d1", 1, {"num": "1.10.0"}), 200)
        self.status(scan("d2", 1, {"num": "1.9.0"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "N1", "1.10.0", 1, 31, package="num"),
                                          exposure("d2", "N2", "1.9.0", 1, 31, package="num")])
        self.status(advise("N3", 2, package="num",
                           ranges=[{"introduced": "2.0.0", "fixed": "10.0.0"}]), 201)
        self.status(advise("N4", 2, package="num",
                           ranges=[{"introduced": "1.2.9", "fixed": "1.2.10"}]), 201)
        self.status(scan("d1", 3, {"num": "9.0.0"}), 200)       # inside N3 (9 < 10), and N1
        self.status(scan("d2", 3, {"num": "1.2.10"}), 200)      # outside N4, inside N2 (2 < 10)
        self.status(scan("d3", 3, {"num": "1.2.9"}), 200)       # inside N4 and N2
        self.assertEqual(self.listing(), [exposure("d1", "N1", "9.0.0", 1, 31, package="num"),
                                          exposure("d1", "N3", "9.0.0", 3, 33, package="num"),
                                          exposure("d2", "N2", "1.2.10", 1, 31, package="num"),
                                          exposure("d3", "N2", "1.2.9", 3, 33, package="num"),
                                          exposure("d3", "N4", "1.2.9", 3, 33, package="num")])

    def test_closed_and_open_again_is_a_new_exposure(self):                 # S1-47 HR
        self.status(advise("A1", 3), 201)
        self.status(scan("d1", 4, {"libz": "1.0.0"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A1", "1.0.0", 4, 34)])
        self.status(scan("d1", 8, {"libz": "1.2.0"}), 200)
        self.assertEqual(self.listing(), [])
        self.status(scan("d1", 12, {"libz": "1.0.0"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A1", "1.0.0", 12, 42)])
        self.status(scan("d1", 13, {"libz": "1.0.0"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A1", "1.0.0", 12, 42)],
                         "a scan that reports the same keeps the exposure")
        self.status(scan("d1", 14, []), 200)
        self.assertEqual(self.listing(), [], "it runs nothing")
        self.status(scan("d1", 14, {"libz": "1.1.0"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A1", "1.1.0", 14, 44)])

    def test_fix_by_never_moves(self):                                      # S1-07
        self.status(advise("A1", 3), 201)
        self.status(scan("d1", 4, {"libz": "1.0.0"}), 200)
        self.status(change("d1", 20, criticality=5, windows=[1, 4]), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A1", "1.0.0", 4, 34)])
        self.status(flag("A1", 21), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A1", "1.0.0", 4, 34, exploited=True)])
        self.status(scan("d1", 22, {"libz": "1.1.0"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A1", "1.1.0", 4, 34, exploited=True)])

    def test_fix_by_bands(self):                                            # S1-48 HR
        want = {100: 9, 90: 9, 89: 32, 70: 32, 69: 92, 40: 92, 39: 182, 0: 182}
        for severity in want:
            self.status(advise(f"S{severity}", 1, severity=severity), 201)
        self.status(scan("d1", 2, {"libz": "1.0.0"}), 200)
        got = {e["advisory_id"]: (e["opened_day"], e["fix_by"]) for e in self.listing()}
        self.assertEqual(got, {f"S{severity}": (2, fix_by) for severity, fix_by in want.items()})

    def test_fix_by_bands_when_the_publication_opens(self):                 # S1-48, S1-46
        self.status(scan("d2", 5, {"libz": "1.1.0"}), 200)
        want = {91: 17, 90: 17, 89: 40, 71: 40, 70: 40, 69: 100, 41: 100, 40: 100, 39: 190, 1: 190}
        for severity in want:
            self.status(advise(f"S{severity}", 10, severity=severity), 201)
        got = {e["advisory_id"]: (e["opened_day"], e["fix_by"]) for e in self.listing()}
        self.assertEqual(got, {f"S{severity}": (10, fix_by) for severity, fix_by in want.items()})

    def test_exploited_follows_the_advisory(self):                          # S1-49
        self.status(advise("A1", 0), 201)
        self.status(advise("A2", 0), 201)
        self.status(scan("d1", 1, {"libz": "1.0.0"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A1", "1.0.0", 1, 31),
                                          exposure("d1", "A2", "1.0.0", 1, 31)])
        self.status(flag("A1", 9), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A1", "1.0.0", 1, 31, exploited=True),
                                          exposure("d1", "A2", "1.0.0", 1, 31)])
        self.status(scan("d2", 10, {"libz": "1.1.0"}), 200)      # opened after the flag
        self.assertEqual(self.listing(), [exposure("d1", "A1", "1.0.0", 1, 31, exploited=True),
                                          exposure("d1", "A2", "1.0.0", 1, 31),
                                          exposure("d2", "A1", "1.1.0", 10, 40, exploited=True),
                                          exposure("d2", "A2", "1.1.0", 10, 40)])

    def test_overdue_is_later_than_fix_by(self):                            # S1-50 HR
        self.status(advise("A9", 0, severity=90), 201)
        self.status(scan("d1", 0, {"libz": "1.0.0"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A9", "1.0.0", 0, 7)])
        self.status(release("libz", "7.0.0", 7), 201)                # the highest day is 7
        self.assertEqual(self.listing(), [exposure("d1", "A9", "1.0.0", 0, 7)],
                         "day 7 is the fix-by day: not overdue")
        self.error(release("libz", "7.0.0", 8), 409, "already_released")   # raises nothing
        self.assertEqual(self.listing(), [exposure("d1", "A9", "1.0.0", 0, 7)])
        self.status(release("libz", "8.0.0", 8), 201)                # the highest day is 8
        self.assertEqual(self.listing(), [exposure("d1", "A9", "1.0.0", 0, 7, overdue=True)])
        self.status(scan("d2", 30, {"libz": "1.0.0"}), 200)
        self.assertEqual(self.listing(), [exposure("d1", "A9", "1.0.0", 0, 7, overdue=True),
                                          exposure("d2", "A9", "1.0.0", 30, 37)])

    def test_a_scan_closes_only_its_own_deployment(self):                   # S1-47
        self.status(advise("A1", 0), 201)
        self.status(scan("d1", 1, {"libz": "1.0.0"}), 200)
        self.status(scan("d2", 1, {"libz": "1.0.0"}), 200)
        self.status(scan("d1", 2, []), 200)
        self.assertEqual(self.listing(), [exposure("d2", "A1", "1.0.0", 1, 31)])


class Listing(Case):
    """Six exposures: d1, d2, d3 each exposed to A0 and A1 from day 0."""

    ALL = [("d1", "A0"), ("d1", "A1"), ("d2", "A0"), ("d2", "A1"), ("d3", "A0"), ("d3", "A1")]

    def setUp(self):
        super().setUp()
        self.status(release("libz", "1.0.0", 0), 201)
        for one in ("d3", "d1", "d2"):
            self.status(scan(one, 0, {"libz": "1.0.0"}), 200)
        for one in ("A1", "A0"):
            self.status(advise(one, 0), 201)

    def page(self, token=OPS, **query):
        got = self.status(exposures(token, **query), 200, str(query))
        return pairs(got.json["exposures"]), got.json["has_more"]

    def test_ops_sees_all_in_order(self):                                   # S1-51
        got = self.status(exposures(OPS), 200)
        self.assertEqual(got.json, {"exposures": [exposure(d, a, "1.0.0", 0, 30) for d, a in self.ALL],
                                    "has_more": False})

    def test_a_team_sees_its_own(self):                                     # S1-51
        self.assertEqual(self.page(T1), ([("d1", "A0"), ("d1", "A1"), ("d3", "A0"), ("d3", "A1")],
                                         False))
        self.assertEqual(self.page(T2), ([("d2", "A0"), ("d2", "A1")], False))

    def test_only_one_deployment(self):                                     # S1-52
        self.assertEqual(self.page(deployment_id="d2"), ([("d2", "A0"), ("d2", "A1")], False))
        self.assertEqual(self.page(T1, deployment_id="d3"), ([("d3", "A0"), ("d3", "A1")], False))
        self.assertEqual(self.page(T2, deployment_id="d2"), ([("d2", "A0"), ("d2", "A1")], False))
        self.status(scan("d3", 1, []), 200)
        got = self.status(exposures(OPS, deployment_id="d3"), 200)
        self.assertEqual(got.json, {"exposures": [], "has_more": False})

    def test_unknown_or_foreign_deployment_is_404(self):                    # S1-52
        self.error(exposures(OPS, deployment_id="nope"), 404, "not_found")
        self.error(exposures(T1, deployment_id="nope"), 404, "not_found")
        self.error(exposures(T1, deployment_id="d2"), 404, "not_found")
        self.error(exposures(T2, deployment_id="d1"), 404, "not_found")

    def test_limit(self):                                                   # S1-53
        self.assertEqual(self.page(limit=2), (self.ALL[:2], True))
        self.assertEqual(self.page(limit=1), (self.ALL[:1], True))
        self.assertEqual(self.page(limit=5), (self.ALL[:5], True))
        self.assertEqual(self.page(limit=6), (self.ALL, False))
        self.assertEqual(self.page(limit=7), (self.ALL, False))
        self.assertEqual(self.page(limit=500), (self.ALL, False))
        self.assertEqual(self.page(T1, limit=3), ([("d1", "A0"), ("d1", "A1"), ("d3", "A0")], True))
        self.assertEqual(self.page(T2, limit=2), ([("d2", "A0"), ("d2", "A1")], False))
        self.assertEqual(self.page(deployment_id="d2", limit=1), ([("d2", "A0")], True))
        self.assertEqual(self.page(deployment_id="d3", limit=2), ([("d3", "A0"), ("d3", "A1")], False))

    def test_limit_out_of_range(self):                                      # S1-53
        for limit in ("0", "501", "-1", "abc", "1.5", "", "1000000"):
            with self.subTest(limit):
                self.error(exposures(OPS, limit=limit), 422, "validation_failed", limit)
                self.error(exposures(T1, limit=limit), 422, "validation_failed", limit)

    def test_after(self):                                                   # S1-54
        self.assertEqual(self.page(after="d1/A1"), (self.ALL[2:], False))
        self.assertEqual(self.page(after="d1/A0"), (self.ALL[1:], False))
        self.assertEqual(self.page(after="d3/A1"), ([], False))
        self.assertEqual(self.page(after="d3/A0"), (self.ALL[5:], False))
        self.assertEqual(self.page(after="d1/A1", limit=2), (self.ALL[2:4], True))
        self.assertEqual(self.page(after="d2/A1", limit=2), (self.ALL[4:], False))
        self.assertEqual(self.page(after="d2/A0", limit=2), (self.ALL[3:5], True))
        self.assertEqual(self.page(T1, after="d1/A1"), ([("d3", "A0"), ("d3", "A1")], False))
        self.assertEqual(self.page(T1, after="d1/A0", limit=1), ([("d1", "A1")], True))
        self.assertEqual(self.page(deployment_id="d2", after="d2/A0"), ([("d2", "A1")], False))
        self.assertEqual(self.page(deployment_id="d2", after="d1/A1"),
                         ([("d2", "A0"), ("d2", "A1")], False))
        self.assertEqual(self.page(deployment_id="d2", after="d3/A0"), ([], False))

    def test_after_need_not_name_an_exposure(self):                         # S1-54
        self.assertEqual(self.page(after="d1/A00"), (self.ALL[1:], False), "A0 < A00 < A1")
        self.assertEqual(self.page(after="d1/9"), (self.ALL, False), "9 < A0")
        self.assertEqual(self.page(after="d1/B"), (self.ALL[2:], False), "A1 < B")
        self.assertEqual(self.page(after="d11/A1"), (self.ALL[2:], False), "d1 < d11 < d2")
        self.assertEqual(self.page(after="c/zzz"), (self.ALL, False))
        self.assertEqual(self.page(after="zzz/A1"), ([], False))
        self.assertEqual(self.page(T1, after="d2/A0"), ([("d3", "A0"), ("d3", "A1")], False))

    def test_after_with_a_plain_slash(self):                                # S1-54
        got = self.status(get("/exposures?after=d1/A1&limit=1", OPS), 200)
        self.assertEqual((pairs(got.json["exposures"]), got.json["has_more"]), ([("d2", "A0")], True))
        got = self.status(get("/exposures?limit=1&after=d1%2FA1", OPS), 200)
        self.assertEqual((pairs(got.json["exposures"]), got.json["has_more"]), ([("d2", "A0")], True))

    def test_walking_the_list_one_by_one(self):                             # S1-54
        seen, after = [], None
        for _ in range(10):
            query = {"limit": 1} if after is None else {"limit": 1, "after": after}
            page, more = self.page(**query)
            seen += page
            if not more:
                break
            after = "/".join(page[-1])
        self.assertEqual(seen, self.ALL)

    def test_after_that_is_not_two_ids(self):                               # S1-54
        for after in ("d1", "d1/", "/A1", "/", "", "d1/A1/x", "d 1/A1", "d1/A 1", "d1/A1/",
                      "d1//A1", "d1/" + "A" * 65, "d" * 65 + "/A1", "d1,A1"):
            with self.subTest(after):
                self.error(exposures(OPS, after=after), 422, "validation_failed", after)
                self.error(exposures(T1, after=after), 422, "validation_failed", after)


class Order(Case):
    def test_ids_order_as_strings(self):                                    # S1-19 HR
        body = fleet()
        ids = ["d_1", "d2", "D9", "d10"]
        body["deployments"] = [{"deployment_id": one, "team_id": "t1", "criticality": 2,
                                "windows": [0]} for one in ids]
        self.status(reset(body), 204)
        self.status(release("libz", "1.0.0", 0), 201)
        for one in ("A2", "a1", "A10", "A_", "A-1"):
            self.status(advise(one, 0), 201)
        for one in ids:
            self.status(scan(one, 0, {"libz": "1.0.0"}), 200)
        want = [(d, a) for d in ("D9", "d10", "d2", "d_1")
                for a in ("A-1", "A10", "A2", "A_", "a1")]
        got = self.status(exposures(OPS, limit=500), 200)
        self.assertEqual(pairs(got.json["exposures"]), want)
        got = self.status(exposures(T1, after="d10/A2", limit=4), 200)
        self.assertEqual((pairs(got.json["exposures"]), got.json["has_more"]),
                         ([("d10", "A_"), ("d10", "a1"), ("d2", "A-1"), ("d2", "A10")], True))
        got = self.status(exposures(OPS, after="Z/zz", limit=1), 200)
        self.assertEqual(pairs(got.json["exposures"]), [("d10", "A-1")], "D9 < Z < d10")

    def test_the_order_is_by_pair_not_by_joined_text(self):                 # S1-54
        body = fleet()
        body["deployments"] = [{"deployment_id": one, "team_id": "t1", "criticality": 2,
                                "windows": [0]} for one in ("d.x", "d", "d-x")]
        self.status(reset(body), 204)
        self.status(release("libz", "1.0.0", 0), 201)
        self.status(advise("A1", 0), 201)
        for one in ("d.x", "d", "d-x"):
            self.status(scan(one, 0, {"libz": "1.0.0"}), 200)
        got = self.status(exposures(OPS), 200)
        self.assertEqual(pairs(got.json["exposures"]), [("d", "A1"), ("d-x", "A1"), ("d.x", "A1")])
        got = self.status(exposures(OPS, after="d/A1"), 200)
        self.assertEqual(pairs(got.json["exposures"]), [("d-x", "A1"), ("d.x", "A1")])
        got = self.status(exposures(OPS, after="d-x/A1", limit=1), 200)
        self.assertEqual((pairs(got.json["exposures"]), got.json["has_more"]), ([("d.x", "A1")], False))


class DefaultLimit(Case):
    def test_default_limit_is_100(self):                                    # S1-53
        self.status(release("libz", "1.0.0", 0), 201)
        ids = [f"V{i:02d}" for i in range(50)]
        for one in ids:
            self.status(advise(one, 0), 201)
        self.status(scan("d1", 0, {"libz": "1.0.0"}), 200)
        self.status(scan("d2", 0, {"libz": "1.0.0"}), 200)
        hundred = [(d, a) for d in ("d1", "d2") for a in ids]
        got = self.status(exposures(OPS), 200)
        self.assertEqual((pairs(got.json["exposures"]), got.json["has_more"]), (hundred, False))
        self.status(scan("d3", 0, {"libz": "1.0.0"}), 200)
        got = self.status(exposures(OPS), 200)
        self.assertEqual((pairs(got.json["exposures"]), got.json["has_more"]), (hundred, True))
        got = self.status(exposures(OPS, limit=100, after="d2/V49"), 200)
        self.assertEqual((pairs(got.json["exposures"]), got.json["has_more"]),
                         ([("d3", a) for a in ids], False))
        got = self.status(exposures(OPS, limit=500), 200)
        self.assertEqual((len(got.json["exposures"]), got.json["has_more"]), (150, False))
        got = self.status(exposures(T1), 200)                    # d1 and d3: exactly 100
        self.assertEqual((len(got.json["exposures"]), got.json["has_more"]), (100, False))
        got = self.status(exposures(OPS, limit=149), 200)
        self.assertEqual((len(got.json["exposures"]), got.json["has_more"]), (149, True))


if __name__ == "__main__":
    import unittest
    unittest.main()
