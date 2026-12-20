"""Stage 2, "Plans", "Yanked releases", "Freezes" and "A starting policy".

A plan is pinned exactly where rules 3 and 4 leave one plan only (as a set: the rules give no
order), and by its properties elsewhere. The classes named Baseline pin the plan of the
starting policy, order included; they run only with PLAN_POLICY=baseline in the environment
of both the service and the tests (tests/stage-2/local.py passes it on)."""
from __future__ import annotations

import os
import unittest

from api import (Case, FEED, OPS, SCANNER, T1, T2, advise, fleet_g, freeze, new_key, plan,
                 post, release, rng, scan, up, yank)

BASELINE = os.environ.get("PLAN_POLICY") == "baseline"
baseline_only = unittest.skipUnless(BASELINE, "the starting policy: PLAN_POLICY=baseline only")


def slots_of(upgrades) -> int:
    """Slots a plan takes: one per plain upgrade, one per other package and version."""
    plain = sum(1 for u in upgrades if u["ecosystem"] == "plain")
    shared = {(u["ecosystem"], u["package"], u["version"]) for u in upgrades
              if u["ecosystem"] != "plain"}
    return plain + len(shared)


def in_order(upgrades) -> list:
    return sorted(upgrades, key=lambda u: (u["deployment_id"], u["ecosystem"], u["package"]))


class G(Case):
    FLEET = staticmethod(fleet_g)

    def heron(self, running, versions=("1.0", "2.0", "2.1")):
        """heron libz released in `versions`, H1 = [null, 2.0), and who runs what."""
        for text in versions:
            self.ok(release("heron", "libz", text), 201)
        self.ok(advise("H1", "heron", "libz", [rng(None, "2.0")]), 201)
        for deployment_id, text in running.items():
            self.ok(scan(deployment_id, 0, [("heron", "libz", text)]), 200)


class Slots(G):
    def test_upgrades_of_one_package_to_one_version_share_a_slot(self):       # S2-22
        for ecosystem, old, new in (("heron", "1.0", "2.0"), ("wren", "1.0.0", "1.1.0"),
                                    ("crane", "1.0", "1.0-1")):
            self.ok(release(ecosystem, "libz", old), 201)
            self.ok(release(ecosystem, "libz", new), 201)
            self.ok(advise(f"X-{ecosystem}", ecosystem, "libz", [rng(None, new)]), 201)
        for day, (ecosystem, old, new) in enumerate((("heron", "1.0", "2.0"),
                                                     ("wren", "1.0.0", "1.1.0"),
                                                     ("crane", "1.0", "1.0-1"))):
            with self.subTest(ecosystem=ecosystem):
                for deployment_id in ("d1", "d2", "d3", "d4"):
                    self.ok(scan(deployment_id, day, [(ecosystem, "libz", old)]), 200)
                got = self.upgrades(plan(day, 2), "four upgrades to one version, 2 slots")
                self.assertEqual(in_order(got), [up(d, ecosystem, "libz", new)
                                                 for d in ("d1", "d2", "d3", "d4")])

    def test_each_plain_upgrade_takes_a_slot_of_its_own(self):                # S2-22
        self.ok(release(None, "app", "1.0.0"), 201)
        self.ok(release(None, "app", "1.1.0"), 201)
        self.ok(advise("P1", None, "app", [rng(None, "1.1.0")]), 201)
        for deployment_id in ("d1", "d2", "d3", "d4"):
            self.ok(scan(deployment_id, 0, [(None, "app", "1.0.0")]), 200)
        for day, slots, count in ((0, 2, 2), (1, 3, 3), (2, 1, 1), (3, 0, 0), (4, 4, 4),
                                  (5, 1000, 4)):
            with self.subTest(slots=slots):
                got = self.upgrades(plan(day, slots))
                self.assertEqual(len(got), count)
                self.assertEqual(len({u["deployment_id"] for u in got}), count)
                for one in got:
                    self.assertEqual(one, up(one["deployment_id"], "plain", "app", "1.1.0"))
                if BASELINE:
                    self.assertEqual([u["deployment_id"] for u in got],
                                     ["d2", "d1", "d4", "d3"][:count])

    def both(self):
        """d1, d2, d3 run heron libz 1.0 (H1) and plain app 1.0.0 (P1)."""
        for text in ("1.0", "2.0", "2.1"):
            self.ok(release("heron", "libz", text), 201)
        self.ok(release(None, "app", "1.0.0"), 201)
        self.ok(release(None, "app", "1.1.0"), 201)
        self.ok(advise("H1", "heron", "libz", [rng(None, "2.0")]), 201)
        self.ok(advise("P1", None, "app", [rng(None, "1.1.0")]), 201)
        for deployment_id in ("d1", "d2", "d3"):
            self.ok(scan(deployment_id, 0, [("heron", "libz", "1.0"), (None, "app", "1.0.0")]),
                    200)

    def allowed(self, one):
        self.assertIn(one["deployment_id"], ("d1", "d2", "d3"))
        if one["ecosystem"] == "plain":
            self.assertEqual(one, up(one["deployment_id"], "plain", "app", "1.1.0"))
        else:
            self.assertEqual((one["ecosystem"], one["package"]), ("heron", "libz"))
            self.assertIn(one["version"], ("2.0", "2.1"))

    def test_rule_3_counts_slots(self):                                       # S2-22
        self.both()
        for day, slots in enumerate((1, 2, 3, 0)):
            with self.subTest(slots=slots):
                got = self.upgrades(plan(day, slots))
                for one in got:
                    self.allowed(one)
                pairs = [(u["deployment_id"], u["ecosystem"], u["package"]) for u in got]
                self.assertEqual(len(pairs), len(set(pairs)), "one upgrade per deployment and package")
                self.assertEqual(slots_of(got), slots, f"the plan takes {slots} slots: {got}")

    def test_rule_4_every_exposure_is_closed_when_slots_are_left(self):       # S2-22, S2-23
        self.both()
        got = self.upgrades(plan(0, 6), "at most 5 slots can be taken here, 6 are given")
        self.assertEqual([(u["deployment_id"], u["ecosystem"], u["package"]) for u in in_order(got)],
                         [(d, e, p) for d in ("d1", "d2", "d3")
                          for e, p in (("heron", "libz"), ("plain", "app"))])
        for one in got:
            self.allowed(one)

    def test_one_deployment_gets_one_upgrade_of_a_package(self):              # S2-23
        self.heron({"d1": "1.0"})
        got = self.upgrades(plan(0, 3))
        self.assertEqual(len(got), 1, "one upgrade per deployment and package, slots left over")
        self.assertIn(got[0], (up("d1", "heron", "libz", "2.0"), up("d1", "heron", "libz", "2.1")))

    def test_an_upgrade_names_the_release_as_it_was_released(self):           # S2-43 (ruling R2-b)
        # every policy: the only newer release was written `2.0.0`; the range ends at `2.0`,
        # the same version, so `2.0.0` is outside it and closes the exposure
        self.heron({"d1": "1.0"}, versions=("1.0", "2.0.0"))
        self.assertEqual(self.upgrades(plan(0, 3)), [up("d1", "heron", "libz", "2.0.0")])

    @baseline_only
    def test_baseline_shares_the_slot_and_passes_over_what_does_not_fit(self):   # S2-22, S2-43
        self.both()
        self.assertEqual(self.upgrades(plan(0, 2)), [
            up("d2", "heron", "libz", "2.0"), up("d2", "plain", "app", "1.1.0"),
            up("d1", "heron", "libz", "2.0"), up("d3", "heron", "libz", "2.0")])
        self.assertEqual(self.upgrades(plan(1, 1)), [
            up("d2", "heron", "libz", "2.0"), up("d1", "heron", "libz", "2.0"),
            up("d3", "heron", "libz", "2.0")])
        self.assertEqual(self.upgrades(plan(2, 6)), [
            up("d2", "heron", "libz", "2.0"), up("d2", "plain", "app", "1.1.0"),
            up("d1", "heron", "libz", "2.0"), up("d1", "plain", "app", "1.1.0"),
            up("d3", "heron", "libz", "2.0"), up("d3", "plain", "app", "1.1.0")])

    @baseline_only
    def test_baseline_the_example_of_the_text(self):                          # S2-22, S2-43
        for text in ("1.0", "2.0", "2.1"):
            self.ok(release("heron", "libz", text), 201)
        self.ok(release("crane", "libz", "1.0"), 201)
        self.ok(release("crane", "libz", "2.0"), 201)
        self.ok(advise("H1", "heron", "libz", [rng(None, "2.0")]), 201)
        self.ok(advise("H2", "heron", "libz", [rng("2.0", "2.1")]), 201)
        self.ok(advise("C1", "crane", "libz", [rng(None, "2.0")]), 201)
        self.ok(scan("d1", 0, [("heron", "libz", "1.0"), ("crane", "libz", "1.0")]), 200)
        self.ok(scan("d2", 0, [("heron", "libz", "1.0")]), 200)
        self.ok(scan("d3", 0, [("heron", "libz", "1.0")]), 200)
        self.ok(scan("d4", 0, [("heron", "libz", "2.0")]), 200)
        self.assertEqual(self.upgrades(plan(0, 3)), [
            up("d2", "heron", "libz", "2.0"), up("d1", "crane", "libz", "2.0"),
            up("d1", "heron", "libz", "2.0"), up("d4", "heron", "libz", "2.1"),
            up("d3", "heron", "libz", "2.0")])
        self.assertEqual(self.upgrades(plan(1, 2)), [
            up("d2", "heron", "libz", "2.0"), up("d1", "crane", "libz", "2.0"),
            up("d1", "heron", "libz", "2.0"), up("d3", "heron", "libz", "2.0")])
        self.assertEqual(self.upgrades(plan(2, 1)), [
            up("d2", "heron", "libz", "2.0"), up("d1", "heron", "libz", "2.0"),
            up("d3", "heron", "libz", "2.0")])
        self.assertEqual(self.upgrades(plan(3, 0)), [])


class BaselineVersion(G):
    def two_advisories(self):
        """H1 = [null, 2.0) severity 75, H2 = [2.0, 2.1) severity 90; d2 runs 2.0, d1 1.0."""
        self.heron({"d1": "1.0", "d2": "2.0"})
        self.ok(advise("H2", "heron", "libz", [rng("2.0", "2.1")], severity=90), 201)

    @baseline_only
    def test_the_oldest_version_that_closes_and_fits(self):                   # S2-43
        self.two_advisories()
        self.assertEqual(self.upgrades(plan(0, 1)), [
            up("d2", "heron", "libz", "2.1"), up("d1", "heron", "libz", "2.1")])
        self.assertEqual(self.upgrades(plan(1, 2)), [
            up("d2", "heron", "libz", "2.1"), up("d1", "heron", "libz", "2.0")])

    @baseline_only
    def test_no_yanked_release_and_no_frozen_deployment(self):                # S2-44
        self.two_advisories()
        self.ok(yank("heron", "libz", "2.1", 0), 200)
        self.assertEqual(self.upgrades(plan(0, 1)), [up("d1", "heron", "libz", "2.0")])
        self.ok(freeze("d1", 1, 1, 1), 201)
        self.assertEqual(self.upgrades(plan(1, 1)), [])
        self.assertEqual(self.upgrades(plan(2, 1)), [up("d1", "heron", "libz", "2.0")])

    def test_any_policy_leaves_the_yanked_and_the_frozen_out(self):           # S2-27, S2-32
        self.two_advisories()
        self.ok(yank("heron", "libz", "2.1", 0), 200)
        self.assertEqual(self.upgrades(plan(0, 2)), [up("d1", "heron", "libz", "2.0")])
        self.ok(freeze("d1", 1, 1, 1), 201)
        self.assertEqual(self.upgrades(plan(1, 2)), [])
        self.assertEqual(self.upgrades(plan(2, 2)), [up("d1", "heron", "libz", "2.0")])


class Yanks(G):
    def released(self):
        for text in ("1.0", "2.0", "2.1"):
            self.ok(release("heron", "libz", text), 201)

    def test_the_answer_names_the_release_as_released(self):                  # S2-24
        self.released()
        got = self.ok(post("/yanks", FEED, {"ecosystem": "heron", "package": "libz",
                                            "version": "2.0.0", "day": 9}), 200)
        self.assertEqual(got.json, {"yank": {"ecosystem": "heron", "package": "libz",
                                             "version": "2.0", "day": 9}})
        self.assertEqual(self.summary()["day"], 9)
        self.error(release("heron", "libz", "3.0", day=8), 409, "stale_time",
                   "a yank raises the highest accepted day")

    def test_without_ecosystem_the_package_is_plain(self):                    # S2-24
        self.ok(release(None, "libz", "1.2.0"), 201)
        self.ok(release("wren", "libz", "1.2.0"), 201)
        got = self.ok(post("/yanks", FEED, {"package": "libz", "version": "1.2.0", "day": 0}),
                      200)
        self.assertEqual(got.json, {"yank": {"ecosystem": "plain", "package": "libz",
                                             "version": "1.2.0", "day": 0}})
        self.error(yank("plain", "libz", "1.2.0", 0), 409, "already_yanked")
        self.ok(yank("wren", "libz", "1.2.0", 0), 200, "wren libz is another package")

    def test_only_the_feed_yanks(self):                                       # S2-24
        self.released()
        for token, who in ((OPS, "ops"), (SCANNER, "the scanner"), (T1, "a team")):
            with self.subTest(caller=who):
                self.error(yank("heron", "libz", "2.0", 0, token=token), 403, "forbidden")
                self.error(post("/yanks", token, {"day": "x"}), 403, "forbidden",
                           "permission comes before the body")
        self.error(yank("heron", "libz", "2.0", 0, token=None), 401, "unauthenticated")
        self.error(yank("heron", "libz", "2.0", 0, token="no-such-token"), 401,
                   "unauthenticated")
        self.ok(yank("heron", "libz", "2.0", 0), 200, "nothing was yanked by the refusals")

    def test_a_bad_body_is_422(self):                                         # S2-24
        self.released()
        good = {"ecosystem": "heron", "package": "libz", "version": "2.0", "day": 0}
        for field, bad in (("ecosystem", "npm"), ("ecosystem", None), ("ecosystem", ""),
                           ("package", None), ("package", "Libz"), ("package", 7),
                           ("package", ""), ("version", None), ("version", "2.0-1"),
                           ("version", 2), ("version", "2." + "0" * 63), ("version", ""),
                           ("day", None), ("day", -1), ("day", "0"), ("day", 0.5),
                           ("day", True)):
            with self.subTest(field=field, value=bad):
                self.refused(post("/yanks", FEED, dict(good, **{field: bad})))
        for field in ("package", "version", "day"):
            with self.subTest(missing=field):
                body = {k: v for k, v in good.items() if k != field}
                self.refused(post("/yanks", FEED, body))
        self.refused(post("/yanks", FEED, [good]), "the body is not an object")
        self.refused(post("/yanks", FEED, raw=b'{"ecosystem": "heron", "package"'))
        self.ok(post("/yanks", FEED, good), 200, "nothing was yanked by the refusals")

    def test_a_version_never_released_is_unknown_release(self):               # S2-25
        self.released()
        self.ok(release("crane", "libz", "3.0"), 201)
        self.error(yank("heron", "libz", "3.0", 0), 409, "unknown_release")
        self.error(yank("heron", "other", "2.0", 0), 409, "unknown_release")
        self.error(yank(None, "libz", "2.0.0", 0), 409, "unknown_release",
                   "plain libz 2.0.0 was never released")
        self.error(yank("crane", "libz", "2.0", 0), 409, "unknown_release")
        self.ok(yank("crane", "libz", "3.0", 0), 200)

    def test_a_second_yank_is_already_yanked(self):                           # S2-25
        self.released()
        self.ok(yank("heron", "libz", "2.0", 0), 200)
        self.error(yank("heron", "libz", "2.0", 0), 409, "already_yanked")
        self.error(yank("heron", "libz", "2.0.0", 3), 409, "already_yanked",
                   "the same version, written differently")
        self.error(yank("heron", "libz", "0!2", 3), 409, "already_yanked")
        self.assertEqual(self.summary()["day"], 0, "a refusal does not raise the day")
        self.ok(yank("heron", "libz", "2.1", 3), 200, "2.1 is another release")

    def test_a_yanked_release_is_still_released(self):                        # S2-25 (ruling)
        self.released()
        self.ok(yank("heron", "libz", "2.0", 0), 200)
        self.error(release("heron", "libz", "2.0"), 409, "already_released")
        self.error(release("heron", "libz", "2.0.0"), 409, "already_released")

    def test_the_key(self):                                                   # S2-26
        self.released()
        body = {"ecosystem": "heron", "package": "libz", "version": "2.0.0", "day": 3}
        self.refused(post("/yanks", FEED, body, key=None), "no Idempotency-Key")
        self.refused(post("/yanks", FEED, body, key=""), "an empty key")
        self.refused(post("/yanks", FEED, body, key="k" * 201), "a key of 201 characters")
        key = "k" * 200
        first = self.ok(post("/yanks", FEED, body, key=key), 200)
        self.ok(release("heron", "libz", "3.0", day=5), 201)
        again = self.ok(post("/yanks", FEED, body, key=key), 200,
                        "the repeat: before stale_time, and not already_yanked")
        self.assertEqual(again.raw, first.raw)
        self.assertEqual(self.summary()["day"], 5)
        self.error(post("/yanks", FEED, dict(body, version="2.1"), key=key), 409,
                   "idempotency_key_reuse", "the same key, another body")
        self.error(release("heron", "libz", "4.0", day=5, key=key), 409,
                   "idempotency_key_reuse", "the same key on another path")
        self.error(post("/yanks", FEED, dict(body, day=5), key=new_key()), 409,
                   "already_yanked", "another key is another yank")

    def test_a_refusal_is_repeated_too(self):                                 # S2-26
        self.released()
        key = new_key()
        first = self.error(yank("heron", "libz", "3.0", 0, key=key), 409, "unknown_release")
        self.ok(release("heron", "libz", "3.0"), 201)
        again = self.error(yank("heron", "libz", "3.0", 0, key=key), 409, "unknown_release",
                           "the first response again")
        self.assertEqual(again.raw, first.raw)
        self.ok(yank("heron", "libz", "3.0", 0), 200)

    def test_a_key_of_a_release_is_not_a_key_of_a_yank(self):                 # S2-26
        key = new_key()
        self.ok(release("heron", "libz", "2.0", key=key), 201)
        self.error(yank("heron", "libz", "2.0", 0, key=key), 409, "idempotency_key_reuse")
        self.ok(yank("heron", "libz", "2.0", 0), 200)

    def test_the_order_of_the_checks(self):                                   # S2-46
        self.released()
        self.ok(release("heron", "libz", "3.0", day=5), 201)
        self.refused(post("/yanks", FEED, {"ecosystem": "heron", "package": "libz",
                                           "version": "2.0rc", "day": 1}),
                     "the body comes before stale_time")
        self.error(yank("heron", "libz", "9.9", 1), 409, "stale_time",
                   "stale_time comes before unknown_release")
        self.error(yank("heron", "libz", "2.0", 4), 409, "stale_time")
        self.ok(yank("heron", "libz", "2.0", 5), 200)
        self.error(yank("heron", "libz", "2.0", 4), 409, "stale_time",
                   "stale_time comes before already_yanked")

    def test_no_plan_upgrades_to_a_yanked_release(self):                      # S2-27
        self.heron({"d1": "1.0"})
        self.ok(yank("heron", "libz", "2.0", 1), 200)
        self.assertEqual(self.upgrades(plan(1, 1)), [up("d1", "heron", "libz", "2.1")])
        self.ok(scan("d2", 1, [("heron", "libz", "2.0")]), 200,
                "a scan may still report a yanked release")
        self.assertEqual(self.deployment("d2")["packages"],
                         [{"ecosystem": "heron", "package": "libz", "version": "2.0"}])
        self.ok(yank("heron", "libz", "2.1", 2), 200)
        self.assertEqual(self.upgrades(plan(2, 1)), [], "every newer release is yanked")
        self.assertEqual([(r["deployment_id"], r["advisory_id"]) for r in self.open_exposures()],
                         [("d1", "H1")])

    def test_a_plan_before_the_yank_may_upgrade_to_it(self):                  # S2-27
        self.heron({"d1": "1.0"}, versions=("1.0", "2.0"))
        self.assertEqual(self.upgrades(plan(0, 1)), [up("d1", "heron", "libz", "2.0")])
        self.ok(yank("heron", "libz", "2.0", 1), 200)
        self.assertEqual(self.upgrades(plan(1, 1)), [])
        self.ok(release("heron", "libz", "2.0.post1", day=2), 201)
        self.assertEqual(self.upgrades(plan(2, 1)), [up("d1", "heron", "libz", "2.0.post1")])

    def test_a_yank_of_the_running_version_changes_no_exposure(self):         # S2-27
        self.heron({"d1": "1.0", "d2": "2.0"})
        before = self.open_exposures()
        self.ok(yank("heron", "libz", "1.0", 1), 200)
        self.ok(yank("heron", "libz", "2.0", 1), 200)
        self.assertEqual(self.open_exposures(), before)
        self.assertEqual(self.deployment("d2")["packages"],
                         [{"ecosystem": "heron", "package": "libz", "version": "2.0"}])


class Freezes(Case):
    def exposed(self):
        """d2 (every day a window) runs plain libz 1.0.0 under A1; 1.2.0 closes it."""
        self.ok(release(None, "libz", "1.0.0"), 201)
        self.ok(release(None, "libz", "1.2.0"), 201)
        self.ok(advise("A1", None, "libz", [rng("1.0.0", "1.2.0")]), 201)
        self.ok(scan("d2", 0, [(None, "libz", "1.0.0")]), 200)

    UPGRADE = [up("d2", "plain", "libz", "1.2.0")]

    def test_the_answer(self):                                                # S2-28
        got = self.ok(post("/freezes", OPS, {"deployment_id": "d1", "from": 12, "until": 15,
                                             "day": 10}), 201)
        self.assertEqual(got.json, {"freeze": {"deployment_id": "d1", "from": 12, "until": 15,
                                               "day": 10}})
        self.assertEqual(self.summary()["day"], 10)
        self.error(release(None, "libz", "1.0.0", day=9), 409, "stale_time",
                   "a freeze raises the highest accepted day")

    def test_a_team_freezes_its_own_deployments(self):                        # S2-28, S2-30
        got = self.ok(freeze("d1", 1, 2, 0, token=T1), 201)
        self.assertEqual(got.json, {"freeze": {"deployment_id": "d1", "from": 1, "until": 2,
                                               "day": 0}})
        self.ok(freeze("d2", 1, 2, 0, token=T2), 201)
        self.ok(freeze("d3", 1, 2, 0, token=T1), 201)
        self.error(freeze("d2", 1, 2, 0, token=T1), 404, "not_found", "another team's")
        self.error(freeze("d1", 1, 2, 0, token=T2), 404, "not_found", "another team's")

    def test_an_unknown_deployment_is_404(self):                              # S2-30
        for token in (OPS, T1, T2):
            self.error(freeze("d9", 1, 2, 0, token=token), 404, "not_found")

    def test_feed_and_scanner_may_not_freeze(self):                           # S2-28
        for token in (FEED, SCANNER):
            self.error(freeze("d1", 1, 2, 0, token=token), 403, "forbidden")
            self.error(freeze("d9", 1, 2, 0, token=token), 403, "forbidden",
                       "permission comes before the deployment")
            self.error(post("/freezes", token, {"day": "x"}), 403, "forbidden",
                       "permission comes before the body")
        self.error(freeze("d1", 1, 2, 0, token=None), 401, "unauthenticated")
        self.error(freeze("d1", 1, 2, 0, token="no-such-token"), 401, "unauthenticated")

    def test_from_is_at_least_day_and_until_at_least_from(self):              # S2-29
        self.ok(freeze("d1", 10, 10, 10), 201, "from = day, until = from")
        self.ok(freeze("d1", 10, 11, 10), 201)
        self.ok(freeze("d1", 400, 400, 10), 201, "far ahead")
        self.refused(freeze("d1", 9, 12, 10), "from before day")
        self.refused(freeze("d1", 0, 12, 10), "from before day")
        self.refused(freeze("d1", 12, 11, 10), "until before from")
        self.refused(freeze("d1", 12, 10, 10), "until before from")
        self.refused(freeze("d1", 12, 11, 12), "until before from, from = day")

    def test_a_bad_body_is_422(self):                                         # S2-29
        good = {"deployment_id": "d1", "from": 12, "until": 15, "day": 10}
        for field, bad in (("from", None), ("from", "12"), ("from", 12.5), ("from", True),
                           ("from", -1), ("until", None), ("until", "15"), ("until", 15.5),
                           ("until", False), ("until", -1), ("day", None), ("day", "10"),
                           ("day", -1), ("day", 1.5), ("day", True),
                           ("deployment_id", None), ("deployment_id", 1),
                           ("deployment_id", ["d1"])):
            with self.subTest(field=field, value=bad):
                self.refused(post("/freezes", OPS, dict(good, **{field: bad})))
        for field in ("deployment_id", "from", "until", "day"):
            with self.subTest(missing=field):
                self.refused(post("/freezes", OPS, {k: v for k, v in good.items() if k != field}))
        self.refused(post("/freezes", OPS, [good]), "the body is not an object")
        self.refused(post("/freezes", OPS, raw=b'{"deployment_id": "d1", "from"'))
        self.assertEqual(self.summary()["day"], 0, "no refusal raised the day")

    def test_the_key(self):                                                   # S2-31
        body = {"deployment_id": "d2", "from": 12, "until": 13, "day": 10}
        self.refused(post("/freezes", OPS, body, key=None), "no Idempotency-Key")
        self.refused(post("/freezes", OPS, body, key=""), "an empty key")
        self.refused(post("/freezes", OPS, body, key="k" * 201), "a key of 201 characters")
        key = new_key()
        first = self.ok(post("/freezes", OPS, body, key=key), 201)
        self.ok(release(None, "libz", "1.0.0", day=20), 201)
        again = self.ok(post("/freezes", OPS, body, key=key), 201,
                        "the repeat, recognised before stale_time")
        self.assertEqual(again.raw, first.raw)
        self.assertEqual(self.summary()["day"], 20)
        self.error(post("/freezes", OPS, dict(body, until=14), key=key), 409,
                   "idempotency_key_reuse", "the same key, another body")
        self.error(plan(20, 1, key=key), 409, "idempotency_key_reuse",
                   "the same key on another path")
        self.error(post("/freezes", OPS, body, key=new_key()), 409, "stale_time",
                   "another key is another freeze, and its day is past")

    def test_a_key_belongs_to_its_caller(self):                               # S2-31
        key = new_key()
        body = {"deployment_id": "d1", "from": 1, "until": 2, "day": 0}
        self.ok(post("/freezes", OPS, body, key=key), 201)
        self.ok(post("/freezes", T1, body, key=key), 201, "the team's key, the team's freeze")
        self.error(post("/freezes", T1, dict(body, until=3), key=key), 409,
                   "idempotency_key_reuse")

    def test_a_refusal_is_repeated_too(self):                                 # S2-31
        key = new_key()
        first = self.refused(freeze("d1", 3, 2, 0, key=key))
        again = self.refused(freeze("d1", 3, 2, 0, key=key))
        self.assertEqual(again.raw, first.raw)

    def test_two_equal_freezes_are_two_freezes(self):                         # S2-31 (ruling)
        self.ok(freeze("d1", 12, 15, 10), 201)
        self.ok(freeze("d1", 12, 15, 10), 201, "the same body under another key")
        self.ok(freeze("d1", 13, 14, 10), 201, "inside the first")

    def test_the_order_of_the_checks(self):                                   # S2-46
        self.ok(release(None, "libz", "1.0.0", day=5), 201)
        self.refused(freeze("d1", 3, 2, 1), "the body comes before stale_time")
        self.error(freeze("d1", 6, 7, 4), 409, "stale_time")
        self.ok(freeze("d1", 6, 7, 5), 201)

    def test_no_upgrade_on_a_frozen_day(self):                                # S2-32
        self.exposed()
        self.ok(freeze("d2", 12, 13, 10), 201)
        self.ok(freeze("d2", 15, 15, 10), 201)
        for day, frozen in ((11, False), (12, True), (13, True), (14, False), (15, True),
                            (16, False)):
            with self.subTest(day=day):
                self.assertEqual(self.upgrades(plan(day, 1)), [] if frozen else self.UPGRADE)
        self.assertEqual([(r["deployment_id"], r["advisory_id"]) for r in self.open_exposures()],
                         [("d2", "A1")], "a freeze and a plan close nothing")

    def test_freezes_that_overlap(self):                                      # S2-32
        self.exposed()
        self.ok(freeze("d2", 2, 3, 0), 201)
        self.ok(freeze("d2", 3, 4, 0, token=T2), 201)
        self.ok(freeze("d2", 3, 3, 0), 201)
        for day, frozen in ((1, False), (2, True), (3, True), (4, True), (5, False)):
            with self.subTest(day=day):
                self.assertEqual(self.upgrades(plan(day, 1)), [] if frozen else self.UPGRADE)

    def test_a_freeze_from_its_own_day(self):                                 # S2-32
        self.exposed()
        self.ok(freeze("d2", 0, 0, 0), 201)
        self.assertEqual(self.upgrades(plan(0, 1)), [])
        self.assertEqual(self.upgrades(plan(1, 1)), self.UPGRADE)

    def test_a_freeze_holds_one_deployment_only(self):                        # S2-32
        self.exposed()
        self.ok(scan("d1", 0, [(None, "libz", "1.0.0")]), 200)
        self.ok(freeze("d2", 0, 6, 0), 201)
        self.assertEqual(self.upgrades(plan(0, 2)), [up("d1", "plain", "libz", "1.2.0")],
                         "day 0 is a window of d1; d2 is frozen")
        self.assertEqual(self.upgrades(plan(1, 2)), [], "day 1: d1 has no window, d2 is frozen")
        got = self.upgrades(plan(7, 2))
        self.assertEqual(in_order(got), [up("d1", "plain", "libz", "1.2.0"),
                                         up("d2", "plain", "libz", "1.2.0")],
                         "day 7: a window of both, nothing is frozen")
        if BASELINE:
            self.assertEqual([u["deployment_id"] for u in got], ["d2", "d1"])

    def test_a_refused_freeze_freezes_nothing(self):                          # S2-29, S2-30
        self.exposed()
        self.refused(freeze("d2", 0, -1, 0))
        self.error(freeze("d2", 0, 6, 0, token=T1), 404, "not_found")
        self.error(freeze("d2", 0, 6, 0, token=FEED), 403, "forbidden")
        self.assertEqual(self.upgrades(plan(0, 1)), self.UPGRADE)
