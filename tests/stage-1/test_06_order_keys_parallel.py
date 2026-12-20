"""Group 6: the order of the checks on every route, keys on the seven POSTs, routes the
document does not name, and requests in parallel.

RULES.md rows: S1-10, S1-23, S1-24, S1-61..S1-66, S1-69.
"""
import threading
import time

from api import (FEED, OPS, SCANNER, T1, Case, advise, advisory_body, call, change, flag, fleet,
                 get, give_token, plan, post, release, reset, scan)

ENTRY = [{"package": "libz", "version": "1.0.0"}]


def same(test, again, first):
    test.assertEqual((again.status, again.raw), (first.status, first.raw),
                     "a repeat returns the first response, status and body")


class CheckOrder(Case):
    """Highest day 9; libz 1.0.0 released; A1 published and flagged; a plan for day 9."""

    def setUp(self):
        super().setUp()
        self.status(release("libz", "1.0.0", 0), 201)
        self.status(advise("A1", 0), 201)
        self.status(advise("A2", 0), 201)
        self.status(flag("A1", 9), 200)
        self.status(plan(9, 1), 201)

    def test_token_first(self):                                             # S1-24 a
        for method, path in (("POST", "/releases"), ("POST", "/advisories"),
                             ("POST", "/advisories/NOPE/exploited"), ("GET", "/advisories/NOPE"),
                             ("POST", "/deployments/nope/scans"), ("GET", "/deployments/nope"),
                             ("POST", "/deployments/nope/changes"), ("POST", "/tokens"),
                             ("POST", "/plans"), ("GET", "/summary"),
                             ("GET", "/exposures?limit=0&deployment_id=nope")):
            with self.subTest(path):
                body = {"x": 1} if method == "POST" else None
                more = {"body": body, "key": None} if method == "POST" else {}
                self.error(call(method, path, None, **more), 401, "unauthenticated", "no token")
                self.error(call(method, path, "no-such-token", **more), 401, "unauthenticated")

    def test_permission_before_path_body_and_key(self):                     # S1-24 b, c
        for token, path in ((OPS, "/releases"), (SCANNER, "/advisories"),
                            (OPS, "/advisories/NOPE/exploited"), (FEED, "/deployments/nope/scans"),
                            (T1, "/deployments/nope/changes"), (FEED, "/tokens"), (T1, "/plans"),
                            (SCANNER, "/plans")):
            with self.subTest(path):
                self.error(post(path, token, {"x": 1}, key=None), 403, "forbidden")
        for token, path in ((T1, "/advisories/NOPE"), (FEED, "/deployments/nope"),
                            (SCANNER, "/summary"), (FEED, "/exposures?limit=0")):
            with self.subTest(path):
                self.error(get(path, token), 403, "forbidden")

    def test_path_id_before_body_and_key(self):                             # S1-24 d, S1-23
        self.error(post("/advisories/NOPE/exploited", FEED, {"x": 1}, key=None), 404, "not_found")
        self.error(post("/deployments/nope/scans", SCANNER, {"x": 1}, key=None), 404, "not_found")
        self.error(post("/deployments/nope/changes", OPS, {"x": 1}, key=None), 404, "not_found")
        self.error(flag("NOPE", 3), 404, "not_found", "not stale_time")
        self.error(scan("nope", 3, []), 404, "not_found", "not stale_time")
        self.error(change("nope", 3, criticality=2), 404, "not_found", "not stale_time")
        self.error(get("/advisories/NOPE", OPS), 404, "not_found")
        self.error(get("/exposures?deployment_id=nope", OPS), 404, "not_found")

    def test_body_before_stale_time_and_state(self):                        # S1-24 e
        self.error(post("/releases", FEED, {"package": "BAD", "version": "1.0.0", "day": 3}), 422,
                   "validation_failed")
        self.error(post("/releases", FEED, {"package": "libz", "version": "1.0", "day": 9}), 422,
                   "validation_failed")
        self.error(post("/advisories", FEED, advisory_body("A1", 3, severity=101)), 422,
                   "validation_failed", "not stale_time, not already_exists")
        self.error(post("/advisories/A1/exploited", FEED, {"day": 3, "x": 1}), 422,
                   "validation_failed", "not stale_time, not already_exploited")
        self.error(post("/deployments/d1/scans", SCANNER, {"day": 3, "packages": ENTRY + ENTRY}),
                   422, "validation_failed", "a package twice")
        self.error(post("/deployments/d1/changes", OPS, {"day": 3}), 422, "validation_failed",
                   "neither criticality nor windows")
        self.error(post("/plans", OPS, {"day": 9, "slots": 1001}), 422, "validation_failed",
                   "not already_planned")
        self.error(post("/tokens", OPS, {"team_id": "t1", "role": "feed", "token": "n", "day": 3}),
                   422, "validation_failed", "two callers named")

    def test_a_missing_key_before_stale_time_and_state(self):               # S1-24, S1-61
        self.error(release("libz", "1.0.0", 3, key=None), 422, "validation_failed")
        self.error(advise("A1", 3, key=None), 422, "validation_failed")
        self.error(flag("A1", 3, key=None), 422, "validation_failed")
        self.error(scan("d1", 3, {"libz": "9.9.9"}, key=None), 422, "validation_failed")
        self.error(change("d1", 3, criticality=2, key=None), 422, "validation_failed")
        self.error(plan(9, 1, key=None), 422, "validation_failed")
        self.error(give_token(3, OPS, team_id="t1", key=None), 422, "validation_failed")

    def test_stale_time_before_the_state(self):                             # S1-24 g
        self.error(release("libz", "1.0.0", 3), 409, "stale_time", "not already_released")
        self.error(advise("A1", 8), 409, "stale_time", "not already_exists")
        self.error(flag("A1", 8), 409, "stale_time", "not already_exploited")
        self.error(scan("d1", 3, {"libz": "9.9.9"}), 409, "stale_time", "not unknown_release")
        self.error(plan(8, 1), 409, "stale_time")
        self.error(change("d1", 8, criticality=2), 409, "stale_time")
        self.error(give_token(8, FEED, team_id="t1"), 409, "stale_time", "not token_taken")
        self.assertEqual(self.deployment("d1")["criticality"], 3)

    def test_the_state_last(self):                                          # S1-24
        self.error(release("libz", "1.0.0", 9), 409, "already_released")
        self.error(advise("A1", 9), 409, "already_exists")
        self.error(flag("A1", 9), 409, "already_exploited")
        self.error(scan("d1", 9, {"libz": "9.9.9"}), 409, "unknown_release")
        self.error(plan(9, 1), 409, "already_planned")
        self.error(give_token(9, FEED, team_id="t1"), 409, "token_taken")
        self.assertEqual(self.summary()["day"], 9)

    def test_tokens_stale_then_unknown_team_then_taken(self):               # ruling in DECISIONS.md
        self.error(give_token(3, "fresh", team_id="nope"), 409, "stale_time")
        self.error(give_token(9, "fresh", team_id="nope"), 404, "not_found")
        self.error(give_token(9, FEED, team_id="nope"), 404, "not_found", "not token_taken")
        self.error(give_token(3, FEED, team_id="t1"), 409, "stale_time")
        self.error(give_token(9, FEED, team_id="t1"), 409, "token_taken")
        self.status(give_token(9, "fresh", team_id="t1"), 200)

    def test_a_used_key_before_stale_time(self):                            # S1-24 f, S1-66
        first = self.status(release("libz", "2.0.0", 9, key="K"), 201)
        self.status(release("libz", "2.0.1", 30), 201)
        same(self, release("libz", "2.0.0", 9, key="K"), first)
        self.error(release("libz", "2.0.2", 3, key="K"), 409, "idempotency_key_reuse",
                   "not stale_time")
        self.error(release("libz", "2.0.2", 3), 409, "stale_time", "a new key")
        self.error(post("/releases", FEED, {"package": "BAD", "version": "1.0.0", "day": 3},
                        key="K"), 422, "validation_failed", "the body before the key")


class Keys(Case):
    def setUp(self):
        super().setUp()
        self.status(release("libz", "1.0.0", 0), 201)
        self.status(advise("A1", 0), 201)
        self.status(advise("A2", 0), 201)

    def requests(self):
        """Two valid requests for each of the seven POSTs: (path, token, body, status)."""
        return [
            ("/releases", FEED, {"package": "libz", "version": "2.0.0", "day": 0}, 201),
            ("/releases", FEED, {"package": "libz", "version": "2.0.1", "day": 0}, 201),
            ("/advisories", FEED, advisory_body("B1", 0), 201),
            ("/advisories", FEED, advisory_body("B2", 0), 201),
            ("/advisories/A1/exploited", FEED, {"day": 0}, 200),
            ("/advisories/A2/exploited", FEED, {"day": 0}, 200),
            ("/deployments/d1/scans", SCANNER, {"day": 0, "packages": ENTRY}, 200),
            ("/deployments/d2/scans", SCANNER, {"day": 0, "packages": ENTRY}, 200),
            ("/deployments/d1/changes", OPS, {"day": 0, "criticality": 2}, 200),
            ("/deployments/d2/changes", OPS, {"day": 0, "criticality": 2}, 200),
            ("/tokens", OPS, {"team_id": "t1", "token": "n1", "day": 0}, 200),
            ("/tokens", OPS, {"team_id": "t2", "token": "n2", "day": 0}, 200),
            ("/plans", OPS, {"day": 0, "slots": 0}, 201),
            ("/plans", OPS, {"day": 1, "slots": 0}, 201),
        ]

    def test_every_post_needs_a_key_of_1_to_200_characters(self):           # S1-61
        for at, (path, token, body, want) in enumerate(self.requests()):
            with self.subTest(path=path, at=at):
                self.error(post(path, token, body, key=None), 422, "validation_failed", "no key")
                self.error(post(path, token, body, key=""), 422, "validation_failed", "empty key")
                self.error(post(path, token, body, key="k" * 201), 422, "validation_failed",
                           "201 characters")
                # nothing was carried out: the same body now gets its first answer
                key = chr(ord("a") + at) if at % 2 else chr(ord("a") + at) * 200
                self.status(post(path, token, body, key=key), want, f"key of {len(key)}")

    def test_a_get_needs_no_key(self):                                      # S1-61
        for path in ("/summary", "/exposures", "/deployments/d1", "/advisories/A1"):
            self.status(get(path, OPS), 200, path)

    def test_a_repeat_on_every_post(self):                                  # S1-62 HR
        for at, (path, token, body, want) in enumerate(self.requests()):
            with self.subTest(path=path, at=at):
                first = self.status(post(path, token, body, key=f"R{at}"), want)
                same(self, post(path, token, body, key=f"R{at}"), first)
        # carried out once each
        got = self.status(get("/advisories/A1", OPS), 200).json["advisory"]
        self.assertEqual(got["exploited_day"], 0)
        self.assertEqual(self.deployment("d1", "n1")["criticality"], 2)
        self.error(plan(1, 0), 409, "already_planned")
        self.error(release("libz", "2.0.0", 1), 409, "already_released")
        self.error(advise("B1", 1), 409, "already_exists")

    def test_a_repeated_scan_changes_nothing(self):                         # S1-62 HR
        first = self.status(scan("d1", 1, {"libz": "1.0.0"}, key="K3"), 200)
        self.status(scan("d1", 2, [], key="K4"), 200)
        same(self, scan("d1", 1, {"libz": "1.0.0"}, key="K3"), first)
        now = self.deployment("d1")
        self.assertEqual((now["packages"], now["last_scan_day"]), ([], 2))
        self.assertEqual(self.open_exposures(), [])

    def test_a_repeated_change_changes_nothing(self):                       # S1-62
        first = self.status(change("d1", 1, criticality=5, key="C1"), 200)
        self.status(change("d1", 2, criticality=2, windows=[6], key="C2"), 200)
        same(self, change("d1", 1, criticality=5, key="C1"), first)
        now = self.deployment("d1")
        self.assertEqual((now["criticality"], now["windows"]), (2, [6]))

    def test_a_repeated_plan_is_the_first_plan(self):                       # S1-62
        self.status(release("libz", "1.2.0", 0), 201)
        self.status(scan("d2", 0, {"libz": "1.0.0"}), 200)
        first = self.status(plan(0, 1, key="P1"), 201)
        self.assertEqual(first.json["plan"]["upgrades"],
                         [{"deployment_id": "d2", "package": "libz", "version": "1.2.0"}])
        self.status(scan("d2", 0, {"libz": "1.2.0"}), 200)       # now nothing to upgrade
        same(self, plan(0, 1, key="P1"), first)
        self.error(plan(0, 1), 409, "already_planned")

    def test_a_refusal_is_repeated_too(self):                               # S1-63
        first = self.error(scan("d1", 1, {"libz": "9.9.9"}, key="K5"), 409, "unknown_release")
        self.status(release("libz", "9.9.9", 1), 201)
        same(self, scan("d1", 1, {"libz": "9.9.9"}, key="K5"), first)
        now = self.deployment("d1")
        self.assertEqual((now["packages"], now["last_scan_day"]), ([], None))
        self.status(scan("d1", 1, {"libz": "9.9.9"}), 200, "a new key carries it out")
        first = self.error(release("libz", "3.0.0", 0, key="K6"), 409, "stale_time")
        same(self, release("libz", "3.0.0", 0, key="K6"), first)
        first = self.error(release("libz", "1.0.0", 1, key="K7"), 409, "already_released")
        same(self, release("libz", "1.0.0", 1, key="K7"), first)
        first = self.error(advise("A1", 1, key="K8"), 409, "already_exists")
        same(self, advise("A1", 1, key="K8"), first)
        self.status(flag("A1", 1), 200)
        first = self.error(flag("A1", 1, key="K9"), 409, "already_exploited")
        same(self, flag("A1", 1, key="K9"), first)
        self.status(plan(1, 0), 201)
        first = self.error(plan(1, 0, key="K10"), 409, "already_planned")
        same(self, plan(1, 0, key="K10"), first)
        self.error(scan("d1", 1, {"libz": "8.8.8"}, key="K5"), 409, "idempotency_key_reuse",
                   "a key that got a refusal is used all the same")

    def test_a_key_with_another_body(self):                                 # S1-64
        first = self.status(release("libz", "1.1.0", 0, key="K1"), 201)
        self.error(release("libz", "1.3.0", 0, key="K1"), 409, "idempotency_key_reuse")
        self.error(release("libz", "1.1.0", 1, key="K1"), 409, "idempotency_key_reuse",
                   "another day is another body")
        self.error(scan("d1", 0, {"libz": "1.3.0"}), 409, "unknown_release", "1.3.0 not released")
        self.assertEqual(self.summary()["day"], 0, "a refused reuse raises no day")
        same(self, release("libz", "1.1.0", 0, key="K1"), first)

    def test_a_key_on_another_path(self):                                   # S1-64
        self.status(flag("A1", 9, key="K7"), 200)
        self.error(flag("A2", 9, key="K7"), 409, "idempotency_key_reuse")
        got = self.status(get("/advisories/A2", OPS), 200).json["advisory"]
        self.assertIsNone(got["exploited_day"])
        self.error(advise("B1", 9, key="K7"), 409, "idempotency_key_reuse")
        self.error(get("/advisories/B1", OPS), 404, "not_found")
        self.status(scan("d1", 9, {"libz": "1.0.0"}, key="S1"), 200)
        self.error(scan("d2", 9, {"libz": "1.0.0"}, key="S1"), 409, "idempotency_key_reuse")
        self.assertEqual(self.deployment("d2")["last_scan_day"], None)
        self.status(change("d1", 9, criticality=4, key="O1"), 200)
        self.error(change("d2", 9, criticality=4, key="O1"), 409, "idempotency_key_reuse")
        self.assertEqual(self.deployment("d2")["criticality"], 5)
        self.error(plan(9, 0, key="O1"), 409, "idempotency_key_reuse")
        self.error(give_token(9, "n1", team_id="t1", key="O1"), 409, "idempotency_key_reuse")
        self.status(plan(9, 0), 201, "the refused reuse made no plan")
        self.assertEqual(self.deployment("d1", T1)["criticality"], 4, "t1 keeps its token")

    def test_keys_belong_to_the_caller(self):                               # S1-65
        first = self.status(release("libz", "1.1.0", 0, key="K"), 201)
        self.status(plan(0, 1, key="K"), 201, "ops with the feed's key: another caller")
        seen = self.status(scan("d1", 0, {"libz": "1.0.0"}, key="K"), 200, "the scanner too")
        self.status(give_token(0, "feed-2", role="feed", key="K2"), 200)
        self.error(release("libz", "1.1.0", 0, key="K"), 401, "unauthenticated", "the old token")
        same(self, release("libz", "1.1.0", 0, token="feed-2", key="K"), first)
        self.error(release("libz", "1.3.0", 0, token="feed-2", key="K"), 409,
                   "idempotency_key_reuse")
        self.status(give_token(0, "scan-2", role="scanner", key="K3"), 200)
        same(self, scan("d1", 0, {"libz": "1.0.0"}, token="scan-2", key="K"), seen)
        self.error(scan("d2", 0, {"libz": "1.0.0"}, token="scan-2", key="K"), 409,
                   "idempotency_key_reuse")
        self.status(give_token(0, "feed-3", role="feed"), 200)
        same(self, release("libz", "1.1.0", 0, token="feed-3", key="K"), first)

    def test_the_same_body_written_another_way_is_a_repeat(self):           # ruling in DECISIONS.md
        one = b'{"package":"libz","version":"1.1.0","day":0}'
        two = b'{ "day": 0,\n  "version": "1.1.0", "package": "libz" }'
        first = self.status(post("/releases", FEED, raw=one, key="J"), 201)
        same(self, post("/releases", FEED, raw=two, key="J"), first)


class Unnamed(Case):
    def shaped(self, got, statuses, why):
        self.assertIn(got.status, statuses, f"{why}: {got!r}")
        self.assertIsInstance(got.json, dict, why)
        self.assertEqual(set(got.json), {"error"}, why)
        self.assertEqual(set(got.json["error"]), {"code", "message"}, why)
        self.assertIsInstance(got.json["error"]["code"], str)
        self.assertIsInstance(got.json["error"]["message"], str)

    def test_unknown_paths(self):                                           # S1-69
        for path in ("/nope", "/", "/releases/libz", "/deployments",
                     "/deployments/d1/nope", "/exposures/d1", "/summary/x", "/healthz"):
            with self.subTest(path):
                self.error(get(path, OPS), 404, "not_found", path)

    def test_methods_the_document_does_not_name(self):                      # S1-69
        for method, path in (("DELETE", "/releases"), ("PUT", "/deployments/d1"),
                             ("PATCH", "/deployments/d1"), ("DELETE", "/advisories/A1"),
                             ("GET", "/releases"), ("GET", "/plans"), ("GET", "/tokens"),
                             ("GET", "/advisories"),
                             ("POST", "/summary"), ("POST", "/exposures"), ("PUT", "/plans")):
            with self.subTest(f"{method} {path}"):
                more = {} if method == "GET" else {"body": {"x": 1}}
                self.shaped(call(method, path, OPS, **more), (404, 405), f"{method} {path}")
        self.assertEqual(self.deployment("d1")["criticality"], 3)


class Parallel(Case):
    def together(self, jobs):
        """Run the jobs at the same moment; returns [(response or error, seconds)]."""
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

    def statuses(self, out):
        return sorted((got.status if hasattr(got, "status") else repr(got) for got, _ in out),
                      key=str)

    def in_time(self, out):
        slowest = max(seconds for _, seconds in out)
        self.assertLessEqual(slowest, 1.0, f"slowest of {len(out)} parallel requests: {slowest:.2f} s")

    def test_50_releases_at_once(self):                                     # S1-10
        out = self.together([lambda at=at: release("libz", f"1.0.{at}", 0) for at in range(50)])
        self.assertEqual(self.statuses(out), [201] * 50)
        self.in_time(out)
        self.status(scan("d1", 0, {"libz": "1.0.49"}), 200)
        self.error(release("libz", "1.0.0", 0), 409, "already_released")

    def test_50_times_the_same_release(self):                               # S1-10
        out = self.together([lambda: release("libz", "1.0.0", 0) for _ in range(50)])
        self.assertEqual(self.statuses(out), [201] + [409] * 49)
        for got, _ in out:
            if got.status == 409:
                self.error(got, 409, "already_released")
        self.in_time(out)

    def test_50_times_the_same_key(self):                                   # S1-10, S1-62
        out = self.together([lambda: release("libz", "1.0.0", 0, key="ONE") for _ in range(50)])
        self.assertEqual(self.statuses(out), [201] * 50)
        self.assertEqual({got.raw for got, _ in out}, {out[0][0].raw})
        self.error(release("libz", "1.0.0", 0), 409, "already_released")

    def test_50_plans_for_one_day(self):                                    # S1-10, S1-56
        out = self.together([lambda: plan(4, 2) for _ in range(50)])
        self.assertEqual(self.statuses(out), [201] + [409] * 49)
        for got, _ in out:
            if got.status == 409:
                self.error(got, 409, "already_planned")
        self.in_time(out)

    def test_20_teams_ask_for_one_token(self):                              # S1-10, S1-32
        body = fleet()
        body["teams"] = [{"team_id": f"team{at}", "token": f"team-tok-{at}"} for at in range(20)]
        body["deployments"] = [{"deployment_id": f"dep{at}", "team_id": f"team{at}",
                                "criticality": 1, "windows": [0]} for at in range(20)]
        self.status(reset(body), 204)
        out = self.together([lambda at=at: give_token(0, "wanted", team_id=f"team{at}")
                             for at in range(20)])
        self.assertEqual(self.statuses(out), [200] + [409] * 19)
        holder = [got.json["token"]["team_id"] for got, _ in out if got.status == 200][0]
        own = "dep" + holder[len("team"):]
        self.assertEqual(self.deployment(own, "wanted")["team_id"], holder)
        other = "dep1" if own == "dep0" else "dep0"
        self.error(get(f"/deployments/{other}", "wanted"), 404, "not_found")

    def test_50_scans_at_once_lose_nothing(self):                           # S1-10, S1-46
        body = fleet()
        body["deployments"] = [{"deployment_id": f"p{at:02d}", "team_id": "t1" if at % 2 else "t2",
                                "criticality": 2, "windows": [0]} for at in range(50)]
        self.status(reset(body), 204)
        self.status(release("libz", "1.0.0", 0), 201)
        self.status(advise("A1", 0), 201)                        # severity 75
        out = self.together([lambda at=at: scan(f"p{at:02d}", 1, {"libz": "1.0.0"})
                             for at in range(50)])
        self.assertEqual(self.statuses(out), [200] * 50)
        self.in_time(out)
        self.assertEqual(self.summary(), {"day": 1, "open_exposures": 50, "overdue": 0,
                                          "exploited_open": 0, "risk": 7500})
        listed = self.open_exposures(limit=500)
        self.assertEqual([e["deployment_id"] for e in listed], [f"p{at:02d}" for at in range(50)])
        self.assertEqual({(e["opened_day"], e["fix_by"]) for e in listed}, {(1, 31)})

    def test_reads_and_writes_at_once(self):                                # S1-10
        self.status(release("libz", "1.0.0", 0), 201)
        self.status(advise("A1", 0), 201)
        self.status(scan("d1", 0, {"libz": "1.0.0"}), 200)
        jobs = []
        for at in range(10):
            jobs += [lambda: get("/summary", OPS), lambda: get("/exposures", OPS),
                     lambda: get("/deployments/d1", T1),
                     lambda at=at: release("libq", f"1.0.{at}", 0),
                     lambda at=at: advise(f"P{at}", 0)]
        out = self.together(jobs)
        self.assertEqual(self.statuses(out), [200] * 30 + [201] * 20)
        self.in_time(out)
        self.assertEqual(self.summary(), {"day": 0, "open_exposures": 11, "overdue": 0,
                                          "exploited_open": 0, "risk": 2475})


if __name__ == "__main__":
    import unittest
    unittest.main()
