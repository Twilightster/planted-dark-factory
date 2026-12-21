"""Stage 4: an acceptance of one day, and acceptances beside the closing scans of their day.

Two cases the Reviewer's audit of group 3 tried by hand and found without a test of their own
(reviews/stage-4-audit.md, P-f and P-g): RULES.md S4-32 and S4-33 at the lowest `until`, and
S4-42 with S4-30 for an acceptance sent together with the scan that closes its exposure.

Fleet G (d1 criticality 3, d2 5, d3 1, d4 2), every day a window; A1 is wren libz below
1.1.0, severity 75, published on day 3.
"""
from __future__ import annotations

from api import T1, Case, a1, accept, acceptance, scan, totals, xrow
from own import statuses, together

FLEET = ("d1", "d2", "d3", "d4")
WEIGHT = {"d1": 3 * 75, "d2": 5 * 75, "d3": 1 * 75, "d4": 2 * 75}


class OneDay(Case):
    def test_s4_32_s4_33_an_acceptance_of_the_opening_day_alone(self):
        self.libz()
        self.runs("d1", 1, ("libz", "1.0.0"))
        self.ok(a1(), 201, "A1 on day 3: (d1,A1) opens on day 3, fix_by 3 + 30")
        got = self.ok(accept("d1", "A1", 3, 3, token=T1), 201, "until is the day itself")
        self.assertEqual(got.json, acceptance("d1", "A1", 3, 3))
        accepted, plain = xrow("d1", "1.0.0", 3, 33, accepted_until=3), xrow("d1", "1.0.0", 3, 33)
        self.assertEqual(self.listed(), [accepted], "day 3: from 3 and until 3 cover it")
        self.assertEqual(self.totals(), totals(3, 1, 0, 0, 0), "accepted: its weight is 0")
        self.libz("2.0.0", day=4)
        self.day_is(4)
        self.assertEqual(self.listed(), [plain], "day 4 is after until: accepted_until is null")
        self.assertEqual(self.totals(), totals(4, 1, 0, 0, 225), "3 x 75 again")
        self.assertEqual(self.listed(as_of=4), [plain])
        self.assertEqual(self.totals(as_of=4), totals(4, 1, 0, 0, 225))
        self.assertEqual(self.listed(as_of=3), [accepted], "day 3 is still an accepted day")
        self.assertEqual(self.totals(as_of=3), totals(3, 1, 0, 0, 0))
        self.assertEqual(self.listed(as_of=3, known=3), [accepted], "and it was known on day 3")
        self.assertEqual(self.totals(as_of=3, known=4), totals(3, 1, 0, 0, 0))


class BesideTheClosingScan(Case):
    def test_s4_42_s4_30_acceptances_and_the_closing_scans_of_their_day_at_once(self):
        self.libz()
        for dep in FLEET:
            self.runs(dep, 1, ("libz", "1.0.0"))
        self.ok(a1(), 201, "A1 on day 3: four exposures")
        self.assertEqual(self.listed(), [xrow(dep, "1.0.0", 3, 33) for dep in FLEET])
        accepts = [lambda dep=dep: accept(dep, "A1", 40, 5, key="edge-" + dep) for dep in FLEET]
        scans = [lambda dep=dep: scan(dep, 5, [("wren", "libz", "1.1.0")]) for dep in FLEET]
        out = together(self, accepts + scans)
        self.assertEqual(statuses(out[4:]), [200] * 4, "every closing scan is accepted")
        took = {}
        for dep, (got, _) in zip(FLEET, out):
            self.assertIn(getattr(got, "status", repr(got)), (201, 409), f"{dep}: {got!r}")
            if got.status == 201:
                self.assertEqual(got.json, acceptance(dep, "A1", 5, 40), "before the scan")
            else:
                self.error(got, 409, "not_exposed", f"{dep}: after the scan nothing is open")
            took[dep] = got
        self.assertEqual(self.listed(), [], "all four scans closed their exposures")
        self.assertEqual(self.totals(), totals(5, 0, 0, 0, 0))
        self.assertEqual(self.listed(as_of=5), [], "closed on day 5")
        self.assertEqual(self.listed(as_of=4), [xrow(dep, "1.0.0", 3, 33) for dep in FLEET],
                         "day 4: open, and no acceptance starts before day 5")
        for dep in FLEET:
            again = accept(dep, "A1", 40, 5, key="edge-" + dep)
            self.assertEqual(again.status, took[dep].status, f"{dep}: the same request again")
            if again.status == 201:
                self.assertEqual(again.raw, took[dep].raw, "the kept answer")
            else:
                self.error(again, 409, "not_exposed", f"{dep}: still nothing open")
        for dep in FLEET:
            self.runs(dep, 6, ("libz", "1.0.0"))
        want = [xrow(dep, "1.0.0", 6, 36, accepted_until=40 if took[dep].status == 201 else None)
                for dep in FLEET]
        self.assertEqual(self.listed(), want,
                         "back in A1 on day 6: accepted where the acceptance was taken, and only there")
        risk = sum(WEIGHT[dep] for dep in FLEET if took[dep].status != 201)
        self.assertEqual(self.totals(), totals(6, 4, 0, 0, risk))
