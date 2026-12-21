"""Stage 4: the records of stage 4 survive a hard kill (RULES.md S4-40) and an export followed
by an import (S4-41), and requests sent at the same moment keep the rules (S4-42).

The restart tests start the service themselves, from source, on a free port with a fresh data
folder (own.py). Only processes started there are stopped, by their own handle.

Timeline W: timeline V of RULES.md (api.py), then one of every other kind of record, all on
day 16 so that every answer of V stays what it is:
   1  day 0   releases libz 1.0.0, 1.1.0, 1.2.0
   2  day 1   scan d1 [libz 1.0.0]
   3  day 3   A1: libz below 1.1.0, severity 75          -> (d1,A1) opens on day 3
   4  day 10  scan d1 [libz 1.1.0]
   5  day 12  amendment of A1: severity 95                              (key ka)
   6  day 6   late scan d1 [libz 1.2.0]                                 (key ks)
   7  day 13  scan d2 [libz 1.0.0]                       -> (d2,A1) opens on day 13, fix_by 20
   8  day 15  flag A1, since 9                                          (key kf)
   9  day 16  acceptance of (d2,A1) until 18, by team t2                (key kc)
  10  day 16  release zed 1.0.0 requiring libz below 2.0.0 (kr); release old 0.9.0
  11  day 16  A2: zed below 2.0.0, severity 50 (k2); A2 withdrawn (kw)
  12  day 16  change d3: criticality 4 (kg); token t1-b for t1 (kt); old 0.9.0 yanked (ky);
              d4 frozen 20..21 (kz); plan, 1 slot (kp); acceptance of (d3,A1), refused (kn)
"""
from __future__ import annotations

from api import (BASELINE, OPS, T1, T2, Case, a1, a1_record, accept, acceptance, advise, amend,
                 change, flag, flag_since, freeze, get, give_token, new_key, plan, query,
                 release, req, rng, running, scan, totals, withdraw, xrow, yank)
from own import Moves, OwnService, in_time, statuses, together

T1B = "t1-b"
V_KEYS = {"amend": "ka", "late": "ks", "flag": "kf", "accept": "kc"}
D1_ROW = xrow("d1", "1.0.0", 3, 33)                        # severity 75: 3 + 30
D2_ROW = xrow("d2", "1.0.0", 13, 20)                       # severity 95: 13 + 7
D2_HIT = xrow("d2", "1.0.0", 13, 20, exploited=True)
D2_NOW = xrow("d2", "1.0.0", 13, 20, exploited=True, accepted_until=18)
A1_NOW = a1_record(severity=95, amended_day=12, exploited_day=9)
A2_GONE = {"advisory_id": "A2", "ecosystem": "wren", "package": "zed",
           "ranges": [rng(None, "2.0.0")], "severity": 50, "likelihood": 120,
           "published_day": 16, "exploited_day": None, "amended_day": None,
           "withdrawn_day": 16}
ZED_NEEDS = [req("libz", None, "2.0.0")]


def D_OPEN(deployment_id) -> dict:
    """An exposure of timeline Y: opened on day 3, severity 75."""
    return xrow(deployment_id, "1.0.0", 3, 33)


def libz(version) -> list:
    return [("wren", "libz", version)]


def keyed() -> dict:
    """The requests of W sent with a key of their own: key -> a call that repeats it."""
    return {
        "ka": lambda: amend("A1", 12, severity=95, key="ka"),
        "ks": lambda: scan("d1", 6, libz("1.2.0"), key="ks"),
        "kf": lambda: flag_since("A1", 15, 9, key="kf"),
        "kc": lambda: accept("d2", "A1", 18, 16, token=T2, key="kc"),
        "kr": lambda: release("wren", "zed", "1.0.0", 16, ZED_NEEDS, key="kr"),
        "k2": lambda: advise("A2", "wren", "zed", [rng(None, "2.0.0")], 16, severity=50,
                             key="k2"),
        "kw": lambda: withdraw("A2", 16, key="kw"),
        "kg": lambda: change("d3", 16, criticality=4, key="kg"),
        "kt": lambda: give_token(16, T1B, team_id="t1", key="kt"),
        "ky": lambda: yank("wren", "old", "0.9.0", 16, key="ky"),
        "kz": lambda: freeze("d4", 20, 21, 16, key="kz"),
        "kp": lambda: plan(16, 1, key="kp"),
        "kn": lambda: accept("d3", "A1", 40, 16, key="kn"),
    }


def build(test) -> dict:
    """Timeline W on a service freshly reset to fleet G. Returns the first answers by key."""
    again = keyed()
    made = test.timeline_v(V_KEYS)
    first = {"ka": made["amend"], "ks": made["late"], "kf": made["flag"], "kc": made["accept"]}
    test.assertEqual(first["ka"].json, {"advisory": a1_record(severity=95, amended_day=12)})
    # reading R4-a: the answer to a late scan is the deployment record, as it is now
    test.assertEqual(first["ks"].json, {"deployment": running("d1", "t1", 3, 10, "1.1.0")})
    test.assertEqual(first["kf"].json, {"advisory": A1_NOW})
    test.assertEqual(first["kc"].json, acceptance("d2", "A1", 16, 18))
    first["kr"] = test.status(again["kr"](), 201, "W10: zed 1.0.0")
    test.status(release("wren", "old", "0.9.0", 16), 201, "W10: old 0.9.0")
    first["k2"] = test.status(again["k2"](), 201, "W11: A2")
    first["kw"] = test.status(again["kw"](), 200, "W11: A2 withdrawn")
    test.assertEqual(first["kw"].json, {"advisory": A2_GONE})
    first["kg"] = test.status(again["kg"](), 200, "W12: d3 criticality 4")
    first["kt"] = test.status(again["kt"](), 200, "W12: token t1-b")
    first["ky"] = test.status(again["ky"](), 200, "W12: old 0.9.0 yanked")
    first["kz"] = test.status(again["kz"](), 201, "W12: d4 frozen")
    first["kp"] = test.status(again["kp"](), 201, "W12: the plan of day 16")
    if BASELINE:        # the only open exposure is accepted on day 16: nothing on the list
        test.assertEqual(first["kp"].json["plan"]["upgrades"], [])
    first["kn"] = test.error(again["kn"](), 409, "not_exposed", "W12: d3 runs nothing")
    return first


def check_past(test, where, t1=T1B):
    """The days up to 16 read as S4-20, S4-22 and S4-26 say. Sends only reads."""
    def rows(want, **params):
        test.assertEqual(test.listed(**params), want, f"{where}: GET /exposures {params}")

    def total(want, **params):
        test.assertEqual(test.totals(**params), want, f"{where}: GET /summary {params}")

    def d1(want, **params):
        test.assertEqual(test.runs_at("d1", **params), want,
                         f"{where}: GET /deployments/d1 {params}")

    rows([], as_of=2)                                                    # S4-20
    for day in (3, 5):
        rows([D1_ROW], as_of=day)
        total(totals(day, 1, 0, 0, 225), as_of=day)                      # 3 x 75
    test.assertEqual(test.listed(t1, as_of=5), [D1_ROW], f"{where}: team t1, day 5")
    test.assertEqual(test.listed(T2, as_of=5), [], f"{where}: team t2, day 5")
    for day in (6, 9, 10, 12):
        rows([], as_of=day)
        total(totals(day), as_of=day)
    for day in (13, 15):
        rows([D2_HIT], as_of=day)
        total(totals(day, 1, 0, 1, 4750), as_of=day)                     # 5 x 95 x 10
    rows([D2_NOW], as_of=16)
    total(totals(16, 1, 0, 1, 0), as_of=16)
    d1(running("d1", "t1", 3, None), as_of=0)                            # S4-22
    d1(running("d1", "t1", 3, 1, "1.0.0"), as_of=5)
    for day in (6, 9):
        d1(running("d1", "t1", 3, 6, "1.2.0"), as_of=day)
    d1(running("d1", "t1", 3, 10, "1.1.0"), as_of=10)
    d1(running("d1", "t1", 3, 10, "1.1.0"), as_of=16)
    rows([D1_ROW], as_of=6, known=11)                                    # S4-26
    total(totals(6, 1, 0, 0, 225), as_of=6, known=11)
    rows([], as_of=6, known=12)
    total(totals(6), as_of=6, known=12)
    rows([D1_ROW], as_of=6, known=6)
    rows([D1_ROW], as_of=9, known=11)
    rows([], as_of=10, known=10)
    for known in (13, 14):
        rows([D2_ROW], as_of=13, known=known)
        total(totals(13, 1, 0, 0, 475), as_of=13, known=known)           # 5 x 95
    rows([D2_HIT], as_of=13, known=15)
    total(totals(13, 1, 0, 1, 4750), as_of=13, known=15)
    rows([D2_HIT], as_of=15, known=15)
    rows([D2_NOW], as_of=16, known=16)
    total(totals(16, 1, 0, 1, 0), as_of=16, known=16)


def check_now(test, where, t1=T1B):
    """What holds while day 16 is the highest accepted day. Sends only reads."""
    test.assertEqual(test.listed(), [D2_NOW], f"{where}: GET /exposures")
    test.assertEqual(test.listed(t1), [], f"{where}: team t1")
    test.assertEqual(test.listed(T2), [D2_NOW], f"{where}: team t2")
    test.assertEqual(test.totals(), totals(16, 1, 0, 1, 0), f"{where}: GET /summary")
    test.assertEqual(test.runs_at("d1", t1), running("d1", "t1", 3, 10, "1.1.0"), where)
    test.assertEqual(test.runs_at("d2")["last_scan_day"], 13, where)
    for path, params in (("/exposures", dict(as_of=17)), ("/summary", dict(as_of=17)),
                         ("/exposures", dict(as_of=6, known=17)),
                         ("/summary", dict(as_of=6, known=17)),
                         ("/deployments/d1", dict(as_of=17))):
        test.refused(query(path, OPS, **params), f"{where}: GET {path} {params}, highest day 16")


def check_records(test, first, where):
    """Everything `build` made is there. Sends only reads and requests that are refused or
    repeated, so it can run any number of times."""
    for key, again in keyed().items():
        got = again()
        test.assertEqual((got.status, got.raw), (first[key].status, first[key].raw),
                         f"{where}: repeat of {key}: {got!r}")
    other = {
        "ka": lambda: amend("A1", 12, severity=94, key="ka"),
        "ks": lambda: scan("d1", 6, libz("1.1.0"), key="ks"),
        "kf": lambda: flag_since("A1", 15, 8, key="kf"),
        "kc": lambda: accept("d2", "A1", 19, 16, token=T2, key="kc"),
        "kw": lambda: withdraw("A2", 17, key="kw"),
    }
    for key, send in other.items():
        test.error(send(), 409, "idempotency_key_reuse", f"{where}: {key} with another body")
    test.assertEqual(test.advisory("A1"), A1_NOW, f"{where}: A1")
    test.assertEqual(test.advisory("A2"), A2_GONE, f"{where}: A2")
    test.error(withdraw("A2", 16), 409, "withdrawn", f"{where}: a second withdrawal of A2")
    test.error(amend("A2", 16, severity=10), 409, "withdrawn", f"{where}: A2 amended")
    test.error(flag("A2", 16), 409, "withdrawn", f"{where}: A2 flagged")
    test.error(flag("A1", 16), 409, "already_exploited", where)
    test.error(flag_since("A1", 16, 10), 409, "already_exploited", where)
    test.error(accept("d3", "A1", 40, 16), 409, "not_exposed", f"{where}: d3 runs nothing")
    test.error(accept("d1", "A1", 40, 16), 409, "not_exposed", f"{where}: (d1,A1) is closed")
    test.error(release("wren", "zed", "1.0.0", 16), 409, "already_released", where)
    test.error(yank("wren", "old", "0.9.0", 16), 409, "already_yanked", where)
    test.error(give_token(16, T1B, team_id="t2"), 409, "token_taken", where)
    test.error(get("/deployments/d1", T1), 401, "unauthenticated", f"{where}: t1's first token")
    test.error(plan(16, 2), 409, "already_planned", where)
    test.error(release("wren", "zz", "1.0.0", 15), 409, "stale_time",
               f"{where}: the highest accepted day is 16")
    test.error(scan("d4", 1, libz("1.2.0")), 409, "stale_time",
               f"{where}: a scan of day 1 is 15 below day 16")
    test.assertEqual(test.runs_at("d3"), running("d3", "t1", 4, None), f"{where}: d3 now")
    test.assertEqual(test.runs_at("d3", as_of=15), running("d3", "t1", 1, None),
                     f"{where}: d3 on day 15, before the change")
    check_now(test, f"{where}: the checks themselves change nothing")


D3_ROW = xrow("d3", "1.0.0", 17, 24, exploited=True)                   # severity 95: 17 + 7
DAY_17 = [D2_NOW, xrow("d3", "1.0.0", 17, 24, exploited=True, accepted_until=17)]
A1_GONE = a1_record(severity=95, amended_day=12, exploited_day=9, withdrawn_day=18)


def carry_on(test, where):
    """The service goes on as the first one would have, up to day 18."""
    test.ok(scan("d4", 2, libz("1.2.0")), 200, f"{where}: a scan of day 2 is 14 below day 16")
    test.assertEqual(test.runs_at("d4"), running("d4", "t2", 2, 2, "1.2.0"), where)
    test.ok(scan("d3", 17, libz("1.0.0")), 200, f"{where}: d3 on day 17")
    test.assertEqual(test.listed(), [D2_NOW, D3_ROW], f"{where}: (d3,A1) opens on day 17")
    test.assertEqual(test.totals(), totals(17, 2, 0, 2, 3800),         # d3: 4 x 95 x 10
                     f"{where}: d2 is accepted, d3 has criticality 4")
    got = test.ok(accept("d3", "A1", 17, 17, token=T1B), 201, f"{where}: t1's new token")
    test.assertEqual(got.json, acceptance("d3", "A1", 17, 17), where)
    test.assertEqual(test.listed(), DAY_17, where)
    test.assertEqual(test.totals(), totals(17, 2, 0, 2, 0), where)
    got = test.ok(withdraw("A1", 18), 200, f"{where}: A1 withdrawn on day 18")
    test.assertEqual(got.json, {"advisory": A1_GONE}, where)
    check_after(test, where)


def check_after(test, where):
    """What `carry_on` left, and the days up to 16 as they stood. Sends only reads and
    requests that are refused."""
    test.assertEqual(test.listed(), [], f"{where}: nothing is open to a withdrawn advisory")
    test.assertEqual(test.totals(), totals(18), where)
    test.assertEqual(test.advisory("A1"), A1_GONE, where)
    test.assertEqual(test.listed(as_of=17), DAY_17, f"{where}: the day before the withdrawal")
    test.assertEqual(test.totals(as_of=17), totals(17, 2, 0, 2, 0), where)
    test.assertEqual(test.listed(as_of=17, known=17), DAY_17, where)
    test.assertEqual(test.totals(as_of=17, known=17), totals(17, 2, 0, 2, 0),
                     f"{where}: known 17: the withdrawal of day 18 is not known")
    test.assertEqual(test.listed(as_of=18, known=18), [], where)
    test.assertEqual(test.runs_at("d4"), running("d4", "t2", 2, 2, "1.2.0"), where)
    test.assertEqual(test.runs_at("d4", as_of=1), running("d4", "t2", 2, None), where)
    test.assertEqual(test.runs_at("d3"), running("d3", "t1", 4, 17, "1.0.0"), where)
    test.error(withdraw("A1", 18), 409, "withdrawn", where)
    test.error(amend("A1", 18, severity=10), 409, "withdrawn", where)
    test.error(accept("d2", "A1", 30, 18), 409, "not_exposed",
               f"{where}: no open exposure to a withdrawn advisory")
    test.error(scan("d4", 3, libz("1.2.0")), 409, "stale_time",
               f"{where}: a scan of day 3 is 15 below day 18")
    check_past(test, f"{where}, day 18 accepted")


class Restart(OwnService):
    def test_s4_40_the_stage_4_records_survive_a_hard_kill(self):
        first = build(self)
        check_past(self, "before the kill")
        check_now(self, "before the kill")
        self.again()                      # killed right after the last answer
        check_past(self, "after the first kill")
        check_records(self, first, "after the first kill")
        self.again()
        check_past(self, "after the second kill")
        check_records(self, first, "after the second kill")
        carry_on(self, "after two kills")
        self.again()
        check_after(self, "after the third kill")
        for key in ("ka", "ks", "kf", "kc", "kw", "kn"):
            got = keyed()[key]()
            self.assertEqual((got.status, got.raw), (first[key].status, first[key].raw),
                             f"after the third kill: repeat of {key}: {got!r}")

    def test_s4_40_a_kill_in_the_middle_of_the_timeline(self):
        self.libz()
        self.runs("d1", 1, ("libz", "1.0.0"))
        self.ok(a1(), 201, "A1 on day 3")
        self.again()
        self.runs("d1", 10, ("libz", "1.1.0"))
        self.ok(amend("A1", 12, severity=95), 200, "the amendment of day 12")
        self.again()
        self.error(scan("d1", 11, libz("1.3.0")), 409, "unknown_release",
                   "a refused request between two kills")
        self.ok(scan("d1", 6, libz("1.2.0")), 200, "the late scan, after a kill")
        self.again()
        self.runs("d2", 13, ("libz", "1.0.0"))
        self.ok(flag_since("A1", 15, 9), 200, "the flag of day 15")
        self.again()
        self.ok(accept("d2", "A1", 18, 16, token=T2), 201, "the acceptance of day 16")
        check_past(self, "a timeline written across four kills", t1=T1)
        check_now(self, "a timeline written across four kills", t1=T1)
        self.again()
        check_past(self, "and read after a fifth", t1=T1)
        check_now(self, "and read after a fifth", t1=T1)


class Transfer(Moves):
    def test_s4_41_an_import_restores_the_stage_4_records(self):
        first = build(self)
        document = self.export().raw
        self.elsewhere(keys=tuple(keyed()))
        self.status(self.bring(document), 204, "the import")
        self.gone("after the import")
        check_past(self, "after the import")
        check_records(self, first, "after the import")
        carry_on(self, "after the import")

    def test_s4_41_an_export_holds_what_came_after_an_import(self):
        first = build(self)
        document = self.export().raw
        self.elsewhere()
        self.status(self.bring(document), 204, "the first import")
        carry_on(self, "after the first import")
        second = self.export().raw
        self.elsewhere()
        self.status(self.bring(second), 204, "the second import")
        self.gone("after the second import")
        check_after(self, "after the second import")
        for key in ("ka", "ks", "kf", "kc", "kw", "kn"):
            got = keyed()[key]()
            self.assertEqual((got.status, got.raw), (first[key].status, first[key].raw),
                             f"after the second import: repeat of {key}: {got!r}")
        # the first document is still good, and takes the service back to day 16
        self.status(self.bring(document), 204, "the first document again")
        check_past(self, "after the first document again")
        check_records(self, first, "after the first document again")

    def test_s4_41_a_foreign_document_changes_nothing(self):
        first = build(self)
        document = self.export().raw
        foreign = (b"{}", b"[]", b"null", b'{"teams": [], "deployments": []}',
                   document[:len(document) // 2])
        for raw in foreign:
            with self.subTest(document=raw[:40]):
                self.error(self.bring(raw), 422, "validation_failed",
                           "a document the service did not produce")
        check_past(self, "after the refused imports")
        check_records(self, first, "after the refused imports")


class Parallel(Case):
    def test_s4_42_50_reads_of_what_was_known_and_late_scans_at_once(self):
        self.timeline_v()
        reads = [("/exposures", dict(as_of=6, known=11),
                  {"exposures": [D1_ROW], "has_more": False}),
                 ("/summary", dict(as_of=13, known=14), totals(13, 1, 0, 0, 475)),
                 ("/deployments/d1", dict(as_of=6),
                  {"deployment": running("d1", "t1", 3, 6, "1.2.0")})]
        jobs, wants = [], []
        for at in range(38):
            path, params, want = reads[at % 3]
            jobs.append(lambda path=path, params=params: query(path, OPS, **params))
            wants.append(want)
        for at in range(12):                       # late: day 16 is the highest accepted day
            target, day = (("d3", 6), ("d4", 7))[at % 2]
            jobs.append(lambda target=target, day=day: scan(target, day, libz("1.0.0")))
            wants.append(None)
        out = together(self, jobs)
        self.assertEqual(statuses(out), [200] * 50)
        for (got, _), want in zip(out, wants):
            if want is not None:
                self.assertEqual(got.json, want, "a read beside the late scans")
        in_time(self, out)
        # opened on days 6 and 7; severity 95 now, so +7; day 16 is past both; exploited
        self.assertEqual(self.listed(),
                         [D2_NOW, xrow("d3", "1.0.0", 6, 13, exploited=True, overdue=True),
                          xrow("d4", "1.0.0", 7, 14, exploited=True, overdue=True)])
        self.assertEqual(self.totals(), totals(16, 3, 2, 3, 4750 + 9500),
                         "d3: 1 x 95 x 10 x 5; d4: 2 x 95 x 10 x 5; d2 is accepted")
        self.assertEqual(self.listed(as_of=6, known=11), [D1_ROW], "known 11 knows none of them")
        self.assertEqual(self.totals(as_of=13, known=14), totals(13, 1, 0, 0, 475))
        self.assertEqual(self.runs_at("d3"), running("d3", "t1", 1, 6, "1.0.0"))
        self.assertEqual(self.runs_at("d4"), running("d4", "t2", 2, 7, "1.0.0"))
        self.day_is(16, "a late scan does not move the highest day")

    def base(self):
        """Timeline Y of test_05: (d1,A1) and (d2,A1) open on day 3, fix_by 33."""
        self.libz()
        self.runs("d1", 1, ("libz", "1.0.0"))
        self.runs("d2", 1, ("libz", "1.0.0"))
        self.ok(a1(), 201, "A1")

    def test_s4_42_20_acceptances_with_one_key_at_once(self):
        self.base()
        key = new_key()
        out = together(self, [lambda: accept("d2", "A1", 40, 12, token=T2, key=key)] * 20)
        self.assertEqual(statuses(out), [201] * 20)
        self.assertEqual({got.raw for got, _ in out}, {out[0][0].raw}, "twenty times one answer")
        self.assertEqual(out[0][0].json, acceptance("d2", "A1", 12, 40))
        in_time(self, out)
        self.assertEqual(self.listed(),
                         [D_OPEN("d1"), xrow("d2", "1.0.0", 3, 33, accepted_until=40)])
        self.assertEqual(self.totals(), totals(12, 2, 0, 0, 225), "d2 weighs nothing")
        self.day_is(12)

    def test_s4_42_20_acceptances_with_keys_of_their_own_at_once(self):
        self.base()
        jobs = [lambda until=until: accept("d2", "A1", until, 12, token=(T2, OPS)[until % 2])
                for until in range(20, 40)]
        out = together(self, jobs)
        self.assertEqual(statuses(out), [201] * 20)
        for (got, _), until in zip(out, range(20, 40)):
            self.assertEqual(got.json, acceptance("d2", "A1", 12, until))
        in_time(self, out)
        self.assertEqual(self.listed(),
                         [D_OPEN("d1"), xrow("d2", "1.0.0", 3, 33, accepted_until=39)],
                         "the highest until of the twenty")
        self.assertEqual(self.row("d2", "A1", as_of=12, known=12)["accepted_until"], 39)
        self.assertIsNone(self.row("d2", "A1", as_of=11)["accepted_until"])

    def test_s4_42_an_amendment_and_19_withdrawals_at_once(self):
        self.base()
        jobs = [lambda: amend("A1", 12, severity=95)] + [lambda: withdraw("A1", 12)] * 19
        out = together(self, jobs)
        amendment, withdrawals = out[0][0], out[1:]
        self.assertEqual(statuses(withdrawals), [200] + [409] * 18, "one withdrawal is accepted")
        for got, _ in withdrawals:
            if got.status == 409:
                self.error(got, 409, "withdrawn", "every other withdrawal")
        in_time(self, out)
        if amendment.status == 200:               # accepted before the withdrawal
            want = a1_record(severity=95, amended_day=12, withdrawn_day=12)
            self.assertEqual(amendment.json, {"advisory": a1_record(severity=95, amended_day=12)})
        else:
            self.error(amendment, 409, "withdrawn", "the amendment after the withdrawal")
            want = a1_record(withdrawn_day=12)
        self.assertEqual(self.advisory(), want, "the record agrees with the amendment's answer")
        accepted = [got for got, _ in withdrawals if got.status == 200][0]
        self.assertEqual(accepted.json, {"advisory": want},
                         "an accepted amendment came before the withdrawal")
        self.assertEqual(self.listed(), [], "nothing is open to a withdrawn advisory")
        self.assertEqual(self.totals(), totals(12))
        self.assertEqual(self.listed(as_of=11), [D_OPEN("d1"), D_OPEN("d2")],
                         "the day before: severity 75")
        self.day_is(12)
