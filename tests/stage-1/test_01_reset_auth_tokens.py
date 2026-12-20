"""Group 1: health, reset, error shape, callers, new tokens, days and keys seen through
POST /tokens. Uses only /health, /_test/reset, /tokens and GET /deployments/{id}, plus the
token and permission checks of the other routes (which come first for every route).

RULES.md rows: S1-08, S1-20, S1-25 (part), S1-26, S1-27, S1-28, S1-29, S1-30 (team part),
S1-31, S1-32, S1-11/S1-12/S1-13 (through /tokens), S1-61..S1-64, S1-66 (through /tokens),
S1-24 (a, b, c and the key/stale parts).
"""
import api
from api import FEED, OPS, SCANNER, T1, T2, Case, fleet, get, give_token, post, reset

D1 = {"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3],
      "packages": [], "last_scan_day": None}


class Health(Case):
    def test_health_needs_no_token(self):                                   # S1-08
        self.status(get("/health"), 200)

    def test_health_ignores_an_unknown_token(self):                         # S1-08
        self.status(get("/health", "nobody"), 200)


class Reset(Case):
    def test_reset_answers_204_with_no_body(self):                          # S1-25
        got = self.status(reset(), 204)
        self.assertEqual(got.raw, b"")

    def test_reset_needs_no_token_and_no_key(self):                         # S1-25, §5
        self.status(api.call("POST", "/_test/reset", None, fleet(), key=None,
                             timeout=api.SLOW_LIMIT), 204)

    def test_deployment_record_after_reset(self):                           # S1-43
        got = self.status(get("/deployments/d1", OPS), 200)
        self.assertEqual(got.json, {"deployment": D1})
        self.assertEqual(self.deployment("d2"), {
            "deployment_id": "d2", "team_id": "t2", "criticality": 5,
            "windows": [0, 1, 2, 3, 4, 5, 6], "packages": [], "last_scan_day": None})

    def test_reset_replaces_fleet_and_tokens(self):                         # S1-25
        other = {"teams": [{"team_id": "x1", "token": "x1-tok"}],
                 "deployments": [{"deployment_id": "e1", "team_id": "x1", "criticality": 2,
                                  "windows": [5]}],
                 "feed_token": "f2", "scanner_token": "s2", "ops_token": "o2"}
        self.status(reset(other), 204)
        for old in (OPS, FEED, SCANNER, T1, T2):
            self.error(get("/deployments/e1", old), 401, "unauthenticated", old)
        self.error(get("/deployments/d1", "o2"), 404, "not_found")
        self.assertEqual(self.deployment("e1", "o2"), {
            "deployment_id": "e1", "team_id": "x1", "criticality": 2, "windows": [5],
            "packages": [], "last_scan_day": None})
        self.assertEqual(self.deployment("e1", "x1-tok")["team_id"], "x1")

    def test_reset_puts_the_highest_day_back_to_0(self):                    # S1-25
        self.status(give_token(40, "t1-b", team_id="t1"), 200)
        self.status(reset(), 204)
        self.status(give_token(0, "t1-c", team_id="t1"), 200, "day 0 after a reset is not stale")

    def test_reset_forgets_keys_and_held_tokens(self):                      # S1-25
        self.status(give_token(1, "t1-b", team_id="t1", key="same-key"), 200)
        self.status(reset(), 204)
        # the key is new again (another body is no reuse) and "t1-b" was never held
        self.status(give_token(0, "t1-b", team_id="t2", key="same-key"), 200)

    def test_valid_edges_are_accepted(self):                                # S1-26
        long_id = "a" * 64
        edges = fleet()
        edges["teams"].append({"team_id": long_id, "token": "long-tok"})    # a team with no deployment
        edges["deployments"] = [
            {"deployment_id": "lo", "team_id": "t1", "criticality": 1, "windows": [6]},
            {"deployment_id": "hi", "team_id": "t2", "criticality": 5,
             "windows": [0, 1, 2, 3, 4, 5, 6]},
            {"deployment_id": "A_b.c:d-e", "team_id": long_id, "criticality": 3, "windows": [0]},
        ]
        self.status(reset(edges), 204)
        self.assertEqual(self.deployment("lo")["criticality"], 1)
        self.assertEqual(self.deployment("lo")["windows"], [6])
        self.assertEqual(self.deployment("hi")["criticality"], 5)
        self.assertEqual(self.deployment("A_b.c:d-e", "long-tok")["team_id"], long_id)


def _bad_resets():
    """(name, body) for every reset body that must be refused (RULES S1-26, S1-18, S1-22)."""
    def made(change):
        body = fleet()
        change(body)
        return body

    def dep(**fields):
        return lambda b: b["deployments"][0].update(fields)

    def team(**fields):
        return lambda b: b["teams"][0].update(fields)

    cases = [
        ("criticality 0", dep(criticality=0)),
        ("criticality 6", dep(criticality=6)),
        ("criticality -1", dep(criticality=-1)),
        ("criticality text", dep(criticality="3")),
        ("criticality 2.5", dep(criticality=2.5)),
        ("criticality true", dep(criticality=True)),
        ("criticality null", dep(criticality=None)),
        ("criticality missing", lambda b: b["deployments"][0].pop("criticality")),
        ("windows empty", dep(windows=[])),
        ("windows 7", dep(windows=[7])),
        ("windows -1", dep(windows=[-1])),
        ("windows repeated", dep(windows=[0, 0])),
        ("windows text", dep(windows="0")),
        ("windows text entry", dep(windows=["0"])),
        ("windows 1.5", dep(windows=[1.5])),
        ("windows true", dep(windows=[True])),
        ("windows a number", dep(windows=3)),
        ("windows missing", lambda b: b["deployments"][0].pop("windows")),
        ("same team_id twice", lambda b: b["teams"].append({"team_id": "t1", "token": "zz"})),
        ("same deployment_id twice", lambda b: b["deployments"].append(
            {"deployment_id": "d1", "team_id": "t2", "criticality": 1, "windows": [1]})),
        ("two teams one token", lambda b: b["teams"][1].update(token=T1)),
        ("team token is the feed token", team(token=FEED)),
        ("team token is the ops token", team(token=OPS)),
        ("feed token is the ops token", lambda b: b.update(feed_token=OPS)),
        ("feed token is the scanner token", lambda b: b.update(feed_token=SCANNER)),
        ("empty team token", team(token="")),
        ("empty ops token", lambda b: b.update(ops_token="")),
        ("team token a number", team(token=5)),
        ("feed token a number", lambda b: b.update(feed_token=5)),
        ("scanner token null", lambda b: b.update(scanner_token=None)),
        ("deployment of an unlisted team", dep(team_id="t9")),
        ("deployment without team_id", lambda b: b["deployments"][0].pop("team_id")),
        ("deployment without deployment_id", lambda b: b["deployments"][0].pop("deployment_id")),
        ("team without token", lambda b: b["teams"][0].pop("token")),
        ("team without team_id", lambda b: b["teams"][0].pop("team_id")),
        ("no scanner_token", lambda b: b.pop("scanner_token")),
        ("no feed_token", lambda b: b.pop("feed_token")),
        ("no ops_token", lambda b: b.pop("ops_token")),
        ("no teams", lambda b: b.pop("teams")),
        ("no deployments", lambda b: b.pop("deployments")),
        ("teams not a list", lambda b: b.update(teams={"team_id": "t1", "token": T1})),
        ("deployments not a list", lambda b: b.update(deployments="d1")),
        ("a team that is not an object", lambda b: b["teams"].append("t3")),
        ("a deployment that is not an object", lambda b: b["deployments"].append(["d9"])),
        ("unknown field at the top", lambda b: b.update(day=0)),
        ("unknown field in a team", team(name="blue")),
        ("unknown field in a deployment", dep(packages=[])),
        ("team_id with a space", lambda b: (b["teams"][0].update(team_id="t 1"),
                                            b["deployments"][0].update(team_id="t 1"))),
        ("team_id empty", lambda b: (b["teams"][0].update(team_id=""),
                                     b["deployments"][0].update(team_id=""))),
        ("team_id 65 characters", lambda b: (b["teams"][0].update(team_id="t" * 65),
                                             b["deployments"][0].update(team_id="t" * 65))),
        ("team_id a number", team(team_id=1)),
        ("deployment_id with a slash", dep(deployment_id="d/1")),
        ("deployment_id 65 characters", dep(deployment_id="d" * 65)),
        ("deployment_id ending in a newline", dep(deployment_id="d1\n")),
        ("deployment_id empty", dep(deployment_id="")),
    ]
    return [(name, made(change)) for name, change in cases]


class ResetRefused(Case):
    def setUp(self):
        super().setUp()
        # a mark that only the present state carries: t1 holds "t1-mark", not "tok-t1"
        self.status(give_token(3, "t1-mark", team_id="t1"), 200)

    def unchanged(self, why):
        self.assertEqual(self.deployment("d1", "t1-mark"), D1, why)
        self.error(get("/deployments/d1", T1), 401, "unauthenticated", why)
        self.error(give_token(2, "never", team_id="t1"), 409, "stale_time", why)

    def test_invalid_reset_bodies_change_nothing(self):                     # S1-26 HR
        for name, body in _bad_resets():
            with self.subTest(name):
                self.error(reset(body), 422, "validation_failed", name)
                self.unchanged(name)

    def test_reset_bodies_that_are_not_an_object(self):                     # S1-26, S1-21
        for name, raw in (("not json", b"{\"teams\": ["), ("empty", b""), ("a list", b"[]"),
                          ("a string", b"\"reset\""), ("null", b"null"), ("a number", b"7")):
            with self.subTest(name):
                self.error(reset(raw=raw), 422, "validation_failed", name)
                self.unchanged(name)


class Callers(Case):
    def test_missing_or_unknown_token_is_401(self):                         # S1-27
        for name, how in (("no header", {}), ("unknown token", {"token": "nobody"}),
                          ("basic scheme", {"auth": f"Basic {OPS}"}),
                          ("bare token", {"auth": OPS}), ("empty bearer", {"auth": "Bearer "}),
                          ("token with a suffix", {"token": OPS + "x"})):
            for method, path in (("GET", "/deployments/d1"), ("GET", "/summary"),
                                 ("GET", "/exposures"), ("GET", "/advisories/A1"),
                                 ("POST", "/tokens"), ("POST", "/plans"), ("POST", "/releases"),
                                 ("POST", "/advisories"), ("POST", "/advisories/A1/exploited"),
                                 ("POST", "/deployments/d1/scans"),
                                 ("POST", "/deployments/d1/changes")):
                with self.subTest(f"{name}: {method} {path}"):
                    body = {} if method == "POST" else api.AUTO
                    self.error(api.call(method, path, body=body, **how), 401, "unauthenticated")

    def test_known_token_without_the_right_is_403(self):                    # S1-28, S1-24 b/c
        feed_only = ("/releases", "/advisories", "/advisories/A1/exploited")
        table = [
            (OPS, "POST", feed_only + ("/deployments/d1/scans",)),
            (SCANNER, "POST", feed_only + ("/plans", "/tokens", "/deployments/d1/changes")),
            (SCANNER, "GET", ("/deployments/d1", "/exposures", "/summary", "/advisories/A1")),
            (FEED, "POST", ("/deployments/d1/scans", "/plans", "/tokens",
                            "/deployments/d1/changes")),
            (FEED, "GET", ("/deployments/d1", "/exposures", "/summary", "/advisories/A1")),
            (T1, "POST", feed_only + ("/deployments/d1/scans", "/plans", "/tokens",
                                      "/deployments/d1/changes")),
            (T1, "GET", ("/summary", "/advisories/A1")),
        ]
        for token, method, paths in table:
            for path in paths:
                with self.subTest(f"{token} {method} {path}"):
                    # the body is empty on purpose: what the caller may do is checked first
                    body = {} if method == "POST" else api.AUTO
                    self.error(api.call(method, path, token, body), 403, "forbidden")

    def test_permission_is_checked_before_the_path_id(self):                # S1-24 c
        self.error(get("/deployments/nope", FEED), 403, "forbidden")
        self.error(get("/deployments/nope", SCANNER), 403, "forbidden")
        self.error(post("/deployments/nope/scans", FEED, {}), 403, "forbidden")
        self.error(post("/deployments/nope/changes", SCANNER, {}), 403, "forbidden")
        self.error(post("/advisories/NOPE/exploited", OPS, {}), 403, "forbidden")

    def test_token_is_checked_before_everything(self):                      # S1-24 a
        self.error(post("/deployments/nope/scans", None, {}, key=None), 401, "unauthenticated")
        self.error(post("/tokens", "nobody", {"role": "ops"}, key=None), 401, "unauthenticated")

    def test_a_team_reads_its_own_deployments_only(self):                   # S1-29
        self.assertEqual(self.status(get("/deployments/d1", T1), 200).json, {"deployment": D1})
        self.assertEqual(self.deployment("d3", T1)["deployment_id"], "d3")
        self.assertEqual(self.deployment("d2", T2)["deployment_id"], "d2")
        self.error(get("/deployments/d1", T2), 404, "not_found")
        self.error(get("/deployments/d3", T2), 404, "not_found")
        self.error(get("/deployments/d2", T1), 404, "not_found")

    def test_ops_reads_every_deployment(self):                              # S1-28
        for one in ("d1", "d2", "d3"):
            self.assertEqual(self.deployment(one, OPS)["deployment_id"], one)

    def test_unknown_deployment_is_404(self):                               # S1-23, S1-20
        self.error(get("/deployments/nope", OPS), 404, "not_found")
        self.error(get("/deployments/nope", T1), 404, "not_found")


class NewTokens(Case):
    def test_a_team_gets_a_new_token(self):                                 # S1-30
        got = self.status(give_token(12, "t1-new", team_id="t1"), 200)
        self.assertEqual(got.json, {"token": {"team_id": "t1", "day": 12}})
        self.assertNotIn("t1-new", got.text, "the answer does not repeat the token")
        self.error(get("/deployments/d1", T1), 401, "unauthenticated", "the old token")
        self.assertEqual(self.deployment("d1", "t1-new"), D1)
        self.error(get("/deployments/d2", "t1-new"), 404, "not_found", "it acts as t1")
        self.error(get("/summary", "t1-new"), 403, "forbidden", "it acts as a team")
        self.assertEqual(self.deployment("d2", T2)["team_id"], "t2")      # t2 is untouched

    def test_feed_and_scanner_get_new_tokens(self):                         # S1-30
        for role, old, new in (("feed", FEED, "feed-2"), ("scanner", SCANNER, "scan-2")):
            with self.subTest(role):
                got = self.status(give_token(12, new, role=role), 200)
                self.assertEqual(got.json["token"]["day"], 12)
                self.assertEqual(got.json["token"].get("role", role), role)
                self.assertNotIn(new, got.text, "the answer does not repeat the token")
                self.error(get("/summary", old), 401, "unauthenticated", "the old token")
                self.error(get("/summary", new), 403, "forbidden", "known, and not ops")

    def test_a_token_moves_twice(self):                                     # S1-30, S1-32
        self.status(give_token(1, "t1-a", team_id="t1"), 200)
        self.status(give_token(2, "t1-b", team_id="t1"), 200)
        self.error(get("/deployments/d1", T1), 401, "unauthenticated")
        self.error(get("/deployments/d1", "t1-a"), 401, "unauthenticated")
        self.assertEqual(self.deployment("d1", "t1-b"), D1)
        for held_before in (T1, "t1-a"):
            self.error(give_token(3, held_before, team_id="t2"), 409, "token_taken", held_before)
            self.error(give_token(3, held_before, role="feed"), 409, "token_taken", held_before)
            self.error(give_token(3, held_before, team_id="t1"), 409, "token_taken", held_before)
        self.assertEqual(self.deployment("d2", T2)["team_id"], "t2")
        self.error(get("/deployments/d1", "t1-a"), 401, "unauthenticated")

    def test_a_token_in_use_is_taken(self):                                 # S1-32
        for name, body in (("another team's", {"team_id": "t1", "token": T2}),
                           ("its own", {"team_id": "t1", "token": T1}),
                           ("the scanner's", {"team_id": "t1", "token": SCANNER}),
                           ("the feed's", {"team_id": "t1", "token": FEED}),
                           ("the ops token", {"team_id": "t1", "token": OPS}),
                           ("ops token for the feed", {"role": "feed", "token": OPS}),
                           ("feed's own", {"role": "feed", "token": FEED}),
                           ("a team's for the scanner", {"role": "scanner", "token": T2})):
            with self.subTest(name):
                self.error(post("/tokens", OPS, {**body, "day": 4}), 409, "token_taken")
        # nothing moved, and the refusals did not raise the highest day
        self.assertEqual(self.deployment("d1", T1), D1)
        self.assertEqual(self.deployment("d2", T2)["team_id"], "t2")
        self.error(get("/summary", FEED), 403, "forbidden")
        self.error(get("/summary", SCANNER), 403, "forbidden")
        self.status(give_token(0, "t1-new", team_id="t1"), 200, "day 0 is still not stale")

    def test_bodies_that_name_no_single_caller(self):                       # S1-31
        bad = [
            ("neither", {"token": "x1", "day": 0}),
            ("both", {"role": "feed", "team_id": "t1", "token": "x1", "day": 0}),
            ("role ops", {"role": "ops", "token": "x1", "day": 0}),
            ("role team", {"role": "team", "token": "x1", "day": 0}),
            ("role in capitals", {"role": "FEED", "token": "x1", "day": 0}),
            ("role a number", {"role": 5, "token": "x1", "day": 0}),
            ("role null", {"role": None, "token": "x1", "day": 0}),
            ("team_id a number", {"team_id": 1, "token": "x1", "day": 0}),
            ("team_id null with a role", {"role": "feed", "team_id": None, "token": "x1",
                                          "day": 0}),
            ("unknown field", {"team_id": "t1", "token": "x1", "day": 0, "note": "x"}),
            ("feed as a field", {"feed": True, "token": "x1", "day": 0}),
            ("no token", {"team_id": "t1", "day": 0}),
            ("empty token", {"team_id": "t1", "token": "", "day": 0}),
            ("token a number", {"team_id": "t1", "token": 7, "day": 0}),
            ("token null", {"team_id": "t1", "token": None, "day": 0}),
            ("no day", {"team_id": "t1", "token": "x1"}),
            ("day -1", {"team_id": "t1", "token": "x1", "day": -1}),
            ("day text", {"team_id": "t1", "token": "x1", "day": "0"}),
            ("day 1.5", {"team_id": "t1", "token": "x1", "day": 1.5}),
            ("day true", {"team_id": "t1", "token": "x1", "day": True}),
            ("day null", {"team_id": "t1", "token": "x1", "day": None}),
        ]
        for name, body in bad:
            with self.subTest(name):
                self.error(post("/tokens", OPS, body), 422, "validation_failed", name)
                self.error(get("/deployments/d1", "x1"), 401, "unauthenticated", name)
        for name, raw in (("not json", b"{\"team_id\":"), ("empty", b""), ("a list", b"[1]"),
                          ("a string", b"\"x\""), ("null", b"null")):
            with self.subTest(name):
                self.error(post("/tokens", OPS, raw=raw), 422, "validation_failed", name)
        self.assertEqual(self.deployment("d1", T1), D1)

    def test_unknown_team_is_404(self):                                     # S1-31
        self.error(give_token(0, "x1", team_id="t9"), 404, "not_found")
        self.error(get("/deployments/d1", "x1"), 401, "unauthenticated")


class DaysThroughTokens(Case):
    def test_a_lower_day_is_stale_and_changes_nothing(self):                # S1-12
        self.status(give_token(12, "t1-a", team_id="t1"), 200)
        self.error(give_token(11, "t1-b", team_id="t1"), 409, "stale_time")
        self.error(give_token(0, "t1-b", team_id="t1"), 409, "stale_time")
        self.error(get("/deployments/d1", "t1-b"), 401, "unauthenticated")
        self.assertEqual(self.deployment("d1", "t1-a"), D1)
        got = self.status(give_token(12, "t1-b", team_id="t1"), 200, "the same day is not lower")
        self.assertEqual(got.json, {"token": {"team_id": "t1", "day": 12}})

    def test_refusals_do_not_raise_the_highest_day(self):                   # S1-13 HR
        self.status(give_token(5, "t1-a", team_id="t1"), 200)
        self.error(give_token(50, "x1", team_id="t9"), 404, "not_found")
        self.error(give_token(50, OPS, team_id="t1"), 409, "token_taken")
        self.error(post("/tokens", OPS, {"team_id": "t1", "token": "x2", "day": 50, "z": 1}),
                   422, "validation_failed")
        self.error(give_token(50, "x3", team_id="t1", key=None), 422, "validation_failed")
        self.error(post("/tokens", FEED, {"team_id": "t1", "token": "x4", "day": 50}),
                   403, "forbidden")
        self.error(post("/tokens", "nobody", {"team_id": "t1", "token": "x5", "day": 50}),
                   401, "unauthenticated")
        self.status(give_token(6, "t1-b", team_id="t1"), 200, "the highest day is still 5")
        self.error(give_token(5, "t1-c", team_id="t1"), 409, "stale_time", "and now it is 6")

    def test_a_large_day_is_accepted(self):                                 # S1-11
        got = self.status(give_token(179, "t1-a", team_id="t1"), 200)
        self.assertEqual(got.json, {"token": {"team_id": "t1", "day": 179}})


class KeysThroughTokens(Case):
    BODY = {"team_id": "t1", "token": "t1-new", "day": 2}

    def test_a_key_is_required(self):                                       # S1-61
        self.error(post("/tokens", OPS, self.BODY, key=None), 422, "validation_failed")
        self.error(post("/tokens", OPS, self.BODY, key=""), 422, "validation_failed", "empty")
        self.error(post("/tokens", OPS, self.BODY, key="k" * 201), 422, "validation_failed",
                   "201 characters")
        self.error(get("/deployments/d1", "t1-new"), 401, "unauthenticated")
        self.assertEqual(self.deployment("d1", T1), D1)

    def test_key_length_edges(self):                                        # S1-61
        self.status(post("/tokens", OPS, self.BODY, key="k" * 200), 200, "200 characters")
        self.status(give_token(2, "t2-new", team_id="t2", key="k"), 200, "1 character")

    def test_a_repeat_returns_the_first_response(self):                     # S1-62 HR
        first = self.status(post("/tokens", OPS, self.BODY, key="K1"), 200)
        again = post("/tokens", OPS, self.BODY, key="K1")
        # carried out a second time it would be 409 token_taken
        self.assertEqual((again.status, again.raw), (first.status, first.raw))
        self.assertEqual(self.deployment("d1", "t1-new"), D1)

    def test_a_repeat_of_a_refusal_returns_the_refusal(self):               # S1-63
        taken = {"team_id": "t1", "token": T2, "day": 2}
        first = self.error(post("/tokens", OPS, taken, key="K2"), 409, "token_taken")
        again = post("/tokens", OPS, taken, key="K2")
        self.assertEqual((again.status, again.raw), (first.status, first.raw))
        self.status(give_token(9, "t1-a", team_id="t1"), 200)
        stale = {"team_id": "t1", "token": "t1-late", "day": 3}
        first = self.error(post("/tokens", OPS, stale, key="K3"), 409, "stale_time")
        again = post("/tokens", OPS, stale, key="K3")
        self.assertEqual((again.status, again.raw), (first.status, first.raw))

    def test_a_key_with_another_body_is_reuse(self):                        # S1-64
        self.status(post("/tokens", OPS, self.BODY, key="K4"), 200)
        other = {"team_id": "t2", "token": "t2-new", "day": 2}
        self.error(post("/tokens", OPS, other, key="K4"), 409, "idempotency_key_reuse")
        self.error(get("/deployments/d2", "t2-new"), 401, "unauthenticated")
        self.assertEqual(self.deployment("d2", T2)["team_id"], "t2")
        # the first response is still the one the key returns
        again = self.status(post("/tokens", OPS, self.BODY, key="K4"), 200)
        self.assertEqual(again.json, {"token": {"team_id": "t1", "day": 2}})

    def test_a_repeat_is_recognised_before_stale_time(self):                # S1-66, S1-24 f
        first = self.status(post("/tokens", OPS, self.BODY, key="K5"), 200)
        self.status(give_token(30, "t2-new", team_id="t2"), 200)
        again = post("/tokens", OPS, self.BODY, key="K5")
        self.assertEqual((again.status, again.raw), (first.status, first.raw))
        # same key, another body with a stale day: the key is looked at first
        other = {"team_id": "t1", "token": "t1-other", "day": 1}
        self.error(post("/tokens", OPS, other, key="K5"), 409, "idempotency_key_reuse")
        # a new key with the stale day is stale
        self.error(post("/tokens", OPS, other), 409, "stale_time")

    def test_the_body_is_checked_before_the_key(self):                      # S1-24 e
        self.status(post("/tokens", OPS, self.BODY, key="K6"), 200)
        bad = {"team_id": "t1", "token": "", "day": 2}
        self.error(post("/tokens", OPS, bad, key="K6"), 422, "validation_failed")

    def test_stale_time_is_checked_before_the_state(self):                  # S1-24 g
        self.status(give_token(9, "t1-a", team_id="t1"), 200)
        self.error(give_token(3, T2, team_id="t1"), 409, "stale_time", "not token_taken")


if __name__ == "__main__":
    import unittest
    unittest.main()
