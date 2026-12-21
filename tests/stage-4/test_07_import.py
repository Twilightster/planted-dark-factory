"""Stage 4, "Upgrades": RULES.md S4-37 (a stage-3 export is accepted), S4-38 (the floors after
it) and S4-39 (stage-2 and stage-1 exports are still accepted).

Each test starts the finished earlier service from source (own.py), builds records there with
that stage's requests, exports, stops it, and imports the document into the stage-4 service at
BASE_URL, which holds another fleet at that moment.

The stage-3 document (fleet G, wren):
  day 0  libz 1.0.0; libz 1.1.0 (key KR)     day 3  A1: libz below 1.1.0, severity 75 (key KA)
  day 4  scan d1 [libz 1.0.0] (key KS)       day 9  plan, 1 slot (key KP) -> [d1 libz 1.1.0];
                                                    a second plan for day 9, refused (key KQ)
The highest day the document records is 9; (d1,A1) is open since day 4 with fix_by 34.
"""
from __future__ import annotations

from api import (FEED, OPS, T1, a1, a1_record, accept, acceptance, amend, flag_since, fleet_g,
                 get, plan, query, release, reset, rng, running, scan, totals, up, withdraw,
                 xrow)
from own import SRC_1, SRC_2, SRC_3, Moves, s1, s2

ROW = xrow("d1", "1.0.0", 4, 34)
LIBZ_100 = [("wren", "libz", "1.0.0")]
BOTH = ("/exposures", "/summary")


def keyed_3():
    return {
        "KR": lambda: release("wren", "libz", "1.1.0", 0, key="KR"),
        "KA": lambda: a1(key="KA"),
        "KS": lambda: scan("d1", 4, LIBZ_100, key="KS"),
        "KP": lambda: plan(9, 1, key="KP"),
        "KQ": lambda: plan(9, 2, key="KQ"),
    }


def build_3(test):
    again, first = keyed_3(), {}
    test.status(reset(fleet_g()), 204)
    test.status(release("wren", "libz", "1.0.0", 0), 201)
    first["KR"] = test.status(again["KR"](), 201)
    first["KA"] = test.status(again["KA"](), 201)
    test.assertNotIn("amended_day", first["KA"].json["advisory"],
                     "the stage-3 service answers without the stage-4 fields")
    first["KS"] = test.status(again["KS"](), 200)
    first["KP"] = test.status(again["KP"](), 201)
    test.assertEqual(first["KP"].json["plan"]["upgrades"], [up("d1", "wren", "libz", "1.1.0")])
    first["KQ"] = test.error(again["KQ"](), 409, "already_planned")
    return first


class FromStage3(Moves):
    def moved(self):
        first, document = self.started(SRC_3, "stage-3 (set STAGE3_SRC)", build_3)
        self.elsewhere(keys=("KR", "KA", "KS"))
        self.status(self.bring(document), 204, "the import of a stage-3 export")
        self.gone("after the import of a stage-3 export")
        return first

    def test_s4_37_a_stage_3_export_is_accepted(self):
        first = self.moved()
        self.assertEqual(self.advisory(), a1_record(), "never amended, never withdrawn")
        self.assertEqual(self.listed(), [ROW], "no acceptances")
        self.assertEqual(self.totals(), totals(9, 1, 0, 0, 225))
        self.assertEqual(self.runs_at("d1"), running("d1", "t1", 3, 4, "1.0.0"))
        self.assertEqual(self.listed(as_of=3), [], "the past of the document: day 3")
        self.assertEqual(self.listed(as_of=4), [ROW], "the past of the document: day 4")
        self.assertEqual(self.totals(as_of=5), totals(5, 1, 0, 0, 225))
        self.assertEqual(self.runs_at("d1", as_of=3), running("d1", "t1", 3, None))
        for key, again in keyed_3().items():
            got = again()
            self.assertEqual((got.status, got.raw), (first[key].status, first[key].raw),
                             f"repeat of {key}, exactly as the stage-3 service answered: {got!r}")
        self.assertNotIn("amended_day", keyed_3()["KA"]().json["advisory"])
        self.error(release("wren", "libz", "1.1.0", 9, key="KR"), 409,
                   "idempotency_key_reuse", "a kept key with another body")
        self.error(plan(9, 1), 409, "already_planned", "the plan of day 9 is in the document")
        self.error(release("wren", "libz", "1.2.0", 8), 409, "stale_time",
                   "the quarter continues from day 9")
        self.assertEqual(self.totals(), totals(9, 1, 0, 0, 225), "the checks change nothing")

    def test_s4_37_the_quarter_continues_with_the_stage_4_requests(self):
        self.moved()
        got = self.ok(amend("A1", 9, severity=95), 200, "an amendment on day 9")
        self.assertEqual(got.json, {"advisory": a1_record(severity=95, amended_day=9)})
        self.assertEqual(self.listed(), [xrow("d1", "1.0.0", 4, 11)], "severity 95: 4 + 7")
        self.assertEqual(self.totals(), totals(9, 1, 0, 0, 285))
        self.assertEqual(self.listed(as_of=8), [ROW], "day 8: severity 75 that day")
        self.assertEqual(self.listed(as_of=9, known=9), [xrow("d1", "1.0.0", 4, 11)],
                         "the amendment was accepted before any request above day 9")
        got = self.ok(accept("d1", "A1", 20, 10, token=T1), 201, "an acceptance on day 10")
        self.assertEqual(got.json, acceptance("d1", "A1", 10, 20))
        self.assertEqual(self.listed(), [xrow("d1", "1.0.0", 4, 11, accepted_until=20)])
        self.assertEqual(self.totals(), totals(10, 1, 0, 0, 0))
        self.ok(flag_since("A1", 11, 3), 200, "a flag on day 11, since the published day")
        self.assertEqual(self.listed(as_of=5), [xrow("d1", "1.0.0", 4, 34, exploited=True)])
        got = self.ok(withdraw("A1", 12), 200, "a withdrawal on day 12")
        self.assertEqual(got.json, {"advisory": a1_record(severity=95, amended_day=9,
                                                          exploited_day=3, withdrawn_day=12)})
        self.assertEqual(self.listed(), [])
        self.assertEqual(self.listed(as_of=11),
                         [xrow("d1", "1.0.0", 4, 11, exploited=True, accepted_until=20)])
        self.assertEqual(self.totals(), totals(12))

    def test_s4_38_the_floors_after_the_import(self):
        self.moved()
        self.error(scan("d1", 8, LIBZ_100), 409, "stale_time",
                   "a scan dated before day 9, the highest day of the document")
        self.error(scan("d3", 0, LIBZ_100), 409, "stale_time", "a scan dated day 0")
        for path in BOTH:
            self.ok(query(path, OPS, as_of=9, known=9), 200, f"{path}: as_of 9, known 9")
            self.ok(query(path, OPS, as_of=5, known=9), 200, f"{path}: as_of 5, known 9")
            self.ok(query(path, OPS, as_of=5), 200, f"{path}: as_of 5, the document's past")
            for as_of, known in ((5, 8), (5, 5), (3, 3), (0, 0), (8, 8)):
                self.refused(query(path, OPS, as_of=as_of, known=known),
                             f"{path}: as_of {as_of}, known {known}: known below day 9")
        self.assertEqual(self.listed(as_of=5, known=9), [ROW])
        self.assertEqual(self.totals(as_of=5, known=9), totals(5, 1, 0, 0, 225))
        self.assertEqual(self.listed(as_of=3, known=9), [])
        self.ok(scan("d1", 9, LIBZ_100), 200, "a scan dated day 9")
        self.ok(release("wren", "libz", "1.2.0", 30), 201, "a release on day 30")
        self.ok(scan("d1", 16, LIBZ_100), 200, "day 16 is 14 days below day 30")
        self.error(scan("d1", 15, LIBZ_100), 409, "stale_time", "day 15 is 15 days below")
        for path in BOTH:
            self.refused(query(path, OPS, as_of=5, known=8), f"{path}: still below day 9")
        self.assertEqual(self.listed(as_of=5, known=29), [ROW])
        self.assertEqual(self.listed(as_of=5, known=30), [ROW])
        self.assertEqual(self.listed(), [ROW])
        self.assertEqual(self.runs_at("d1"), running("d1", "t1", 3, 16, "1.0.0"))

    def test_s4_38_the_floor_holds_when_a_late_scan_would_reach_below_it(self):
        self.moved()
        self.ok(release("wren", "libz", "1.2.0", 12), 201, "a release on day 12")
        self.error(scan("d1", 8, LIBZ_100), 409, "stale_time",
                   "day 8 is within 14 days of day 12 and before day 9 of the document")
        self.ok(scan("d1", 9, [("wren", "libz", "1.1.0")]), 200, "a late scan dated day 9")
        self.assertEqual(self.listed(as_of=9), [], "day 9 as known now: fixed that day")
        self.assertEqual(self.listed(as_of=8), [ROW])
        self.assertEqual(self.listed(as_of=9, known=9), [ROW],
                         "the late scan came after the first request above day 9")
        self.assertEqual(self.listed(as_of=9, known=11), [ROW])
        self.assertEqual(self.listed(as_of=9, known=12), [])
        self.assertEqual(self.listed(as_of=5, known=12), [ROW])
        for path in BOTH:
            self.refused(query(path, OPS, as_of=5, known=8), f"{path}: known below day 9")
            self.refused(query(path, OPS, as_of=5, known=13), f"{path}: known above day 12")
        self.assertEqual(self.runs_at("d1"), running("d1", "t1", 3, 9, "1.1.0"))
        self.assertEqual(self.runs_at("d1", as_of=8), running("d1", "t1", 3, 4, "1.0.0"))
        self.assertEqual(self.totals(), totals(12))


# ---- a stage-2 export: fleet G, heron ---------------------------------------------------------
#   day 0  heron libz 1.9; 2.0 (key KR)      day 3  scan d1 [heron libz 1.9] (key KS)
#   day 5  H1 heron libz [-, 2.0), 75 (KA)   day 9  plan, 1 slot (KP) -> [d1 heron libz 2.0]

H1 = {"deployment_id": "d1", "advisory_id": "H1", "ecosystem": "heron", "package": "libz",
      "version": "1.9", "via": ["libz"], "opened_day": 5, "fix_by": 35, "exploited": False,
      "overdue": False, "accepted_until": None}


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
    first["KS"] = test.status(again["KS"](), 200)
    first["KA"] = test.status(again["KA"](), 201)
    first["KP"] = test.status(again["KP"](), 201)
    test.assertEqual(first["KP"].json["plan"]["upgrades"], [up("d1", "heron", "libz", "2.0")])
    return first


class FromStage2(Moves):
    def test_s4_39_a_stage_2_export_is_still_accepted(self):
        first, document = self.started(SRC_2, "stage-2 (set STAGE2_SRC)", build_2)
        self.elsewhere(keys=("KR", "KS"))
        self.status(self.bring(document), 204, "the import of a stage-2 export")
        self.gone("after the import of a stage-2 export")
        self.assertEqual(self.listed(), [H1], "the exposure, with accepted_until null")
        self.assertEqual(self.totals(), totals(9, 1, 0, 0, 225))
        record = self.advisory("H1")
        self.assertEqual((record["published_day"], record["severity"], record["exploited_day"]),
                         (5, 75, None))
        self.assertIsNone(record.get("amended_day", "absent"), "amended_day is null")
        self.assertIsNone(record.get("withdrawn_day", "absent"), "withdrawn_day is null")
        for key, again in keyed_2().items():
            got = again()
            self.assertEqual((got.status, got.raw), (first[key].status, first[key].raw),
                             f"repeat of {key}, exactly as the stage-2 service answered: {got!r}")
        self.error(plan(9, 1), 409, "already_planned")
        for path in ("/exposures", "/summary", "/deployments/d1"):
            self.refused(query(path, OPS, as_of=8),
                         f"GET {path}?as_of=8: below the document's highest day, as in stage 3")
            self.ok(query(path, OPS, as_of=9), 200, f"GET {path}?as_of=9")
        self.assertEqual(self.listed(as_of=9, known=9), [H1])
        got = self.ok(amend("H1", 10, severity=95), 200, "an amendment after the import")
        self.assertEqual((got.json["advisory"]["amended_day"], got.json["advisory"]["severity"]),
                         (10, 95))
        self.assertEqual(self.listed(), [dict(H1, fix_by=12)], "severity 95: 5 + 7")
        self.assertEqual(self.listed(as_of=9), [H1])


# ---- a stage-1 export: fleet F (d1: team t1, criticality 3, windows [0, 3]) ---------------------
#   day 0  libz 1.0.0 (key R1), 1.2.0        day 1  A1 libz [1.0.0, 1.2.0), 75 (key A1K)
#   day 2  scan d1 [libz 1.0.0] (key S1K)    day 3  plan, 5 slots (key P1K)

A1_PLAIN = {"deployment_id": "d1", "advisory_id": "A1", "ecosystem": "plain", "package": "libz",
            "version": "1.0.0", "via": ["libz"], "opened_day": 2, "fix_by": 32,
            "exploited": False, "overdue": False, "accepted_until": None}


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
    def test_s4_39_a_stage_1_export_is_still_accepted(self):
        first, document = self.started(SRC_1, "stage-1 (set STAGE1_SRC)", build_1)
        self.elsewhere(keys=("R1", "S1K"))
        self.status(self.bring(document), 204, "the import of a stage-1 export")
        self.gone("after the import of a stage-1 export")
        self.assertEqual(self.listed(), [A1_PLAIN], "the exposure, with accepted_until null")
        self.assertEqual(self.totals(), totals(3, 1, 0, 0, 225))
        record = self.advisory("A1")
        self.assertEqual((record["published_day"], record["severity"], record["exploited_day"]),
                         (1, 75, None))
        self.assertIsNone(record.get("amended_day", "absent"), "amended_day is null")
        self.assertIsNone(record.get("withdrawn_day", "absent"), "withdrawn_day is null")
        for key, again in keyed_1().items():
            got = again()
            self.assertEqual((got.status, got.raw), (first[key].status, first[key].raw),
                             f"repeat of {key}, exactly as the stage-1 service answered: {got!r}")
        self.refused(query("/exposures", OPS, as_of=2), "as_of below the document's highest day")
        got = self.ok(accept("d1", "A1", 9, 4, token=T1), 201, "an acceptance after the import")
        self.assertEqual(got.json, acceptance("d1", "A1", 4, 9))
        self.assertEqual(self.listed(), [dict(A1_PLAIN, accepted_until=9)])
        self.assertEqual(self.totals(), totals(4, 1, 0, 0, 0))
        self.assertEqual(self.listed(as_of=3), [A1_PLAIN])
        self.ok(withdraw("A1", 5, token=FEED), 200, "a withdrawal after the import")
        self.assertEqual(self.listed(), [])
        self.assertEqual(get("/advisories/A1", OPS).json["advisory"]["withdrawn_day"], 5)
