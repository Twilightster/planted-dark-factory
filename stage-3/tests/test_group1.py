"""Group 1: health, reset, error shape, callers, tokens, days, retries, restart."""
import copy
import socket
import unittest

from helpers import RESET, Running, code


class Group1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Running()

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def setUp(self):
        self.assertEqual(self.s.reset()[0], 204)

    def test_health(self):
        self.assertEqual(self.s.call("GET", "/health")[0], 200)

    def test_unknown_path_is_404(self):
        r = self.s.call("GET", "/nope")
        self.assertEqual((r[0], code(r)), (404, "not_found"))

    def test_reset_rejects_bad_bodies_and_changes_nothing(self):
        bad = []
        for change in (
            lambda d: d.update(extra=1),
            lambda d: d.pop("ops_token"),
            lambda d: d["teams"][0].update(color="red"),
            lambda d: d["teams"].append({"team_id": "t1", "token": "x"}),
            lambda d: d["teams"][1].update(token="tok-t1"),
            lambda d: d.update(feed_token="tok-ops"),
            lambda d: d.update(feed_token=""),
            lambda d: d["deployments"][0].update(team_id="t9"),
            lambda d: d["deployments"][0].update(criticality=6),
            lambda d: d["deployments"][0].update(criticality=0),
            lambda d: d["deployments"][0].update(criticality=True),
            lambda d: d["deployments"][0].update(criticality=3.0),
            lambda d: d["deployments"][0].update(windows=[]),
            lambda d: d["deployments"][0].update(windows=[1, 1]),
            lambda d: d["deployments"][0].update(windows=[7]),
            lambda d: d["deployments"][0].update(deployment_id="bad id"),
            lambda d: d["deployments"].append(dict(d["deployments"][0])),
            lambda d: d["teams"][0].update(team_id=""),
        ):
            doc = copy.deepcopy(RESET)
            change(doc)
            bad.append(doc)
        for doc in bad:
            r = self.s.reset(doc)
            self.assertEqual((r[0], code(r)), (422, "validation_failed"), doc)
        for raw in (b"", b"{", b"[]", b"null", b'{"teams": NaN}'):
            r = self.s.call("POST", "/_test/reset", raw=raw)
            self.assertEqual(r[0], 422, raw)
        # the old tokens still work: nothing changed
        r = self.s.post("/tokens", {"role": "feed", "token": "f2", "day": 0}, token="tok-ops")
        self.assertEqual(r[0], 200)

    def test_auth_order(self):
        body = {"role": "feed", "token": "new", "day": 0}
        r = self.s.post("/tokens", body)
        self.assertEqual((r[0], code(r)), (401, "unauthenticated"))
        r = self.s.post("/tokens", body, token="nobody")
        self.assertEqual((r[0], code(r)), (401, "unauthenticated"))
        for tok in ("tok-feed", "tok-scan", "tok-t1"):
            r = self.s.post("/tokens", {"bad": 1}, token=tok)  # 403 wins over the bad body
            self.assertEqual((r[0], code(r)), (403, "forbidden"))
        r = self.s.post("/tokens", {"bad": 1}, token="tok-ops")
        self.assertEqual((r[0], code(r)), (422, "validation_failed"))

    def test_tokens_validation(self):
        for body in (
            {"token": "n", "day": 0},
            {"role": "feed", "team_id": "t1", "token": "n", "day": 0},
            {"role": "ops", "token": "n", "day": 0},
            {"role": "feed", "token": "", "day": 0},
            {"role": "feed", "token": "n"},
            {"role": "feed", "token": "n", "day": -1},
            {"role": "feed", "token": "n", "day": "1"},
            {"role": "feed", "token": "n", "day": 0, "x": 1},
            {"team_id": 5, "token": "n", "day": 0},
        ):
            r = self.s.post("/tokens", body, token="tok-ops")
            self.assertEqual((r[0], code(r)), (422, "validation_failed"), body)
        r = self.s.call("POST", "/tokens", body={"role": "feed", "token": "n", "day": 0}, token="tok-ops")
        self.assertEqual((r[0], code(r)), (422, "validation_failed"))  # no key
        r = self.s.post("/tokens", {"role": "feed", "token": "n", "day": 0}, token="tok-ops", key="k" * 201)
        self.assertEqual(r[0], 422)

    def test_new_token_replaces_old(self):
        r = self.s.post("/tokens", {"team_id": "t1", "token": "t1-new", "day": 2}, token="tok-ops")
        self.assertEqual(r, (200, {"token": {"team_id": "t1", "day": 2}}))
        r = self.s.post("/tokens", {"role": "scanner", "token": "sc-new", "day": 2}, token="tok-ops")
        self.assertEqual(r, (200, {"token": {"role": "scanner", "day": 2}}))
        # old token is unknown, new token is the team (known, so 403 on an ops call)
        body = {"role": "feed", "token": "zz", "day": 2}
        self.assertEqual(self.s.post("/tokens", body, token="tok-t1")[0], 401)
        self.assertEqual(self.s.post("/tokens", body, token="t1-new")[0], 403)
        self.assertEqual(self.s.post("/tokens", body, token="tok-scan")[0], 401)
        # a token held now or before is taken, for any caller
        for tok in ("tok-t1", "t1-new", "tok-ops", "tok-scan"):
            r = self.s.post("/tokens", {"role": "feed", "token": tok, "day": 2}, token="tok-ops")
            self.assertEqual((r[0], code(r)), (409, "token_taken"), tok)
        r = self.s.post("/tokens", {"team_id": "t9", "token": "q", "day": 2}, token="tok-ops")
        self.assertEqual((r[0], code(r)), (404, "not_found"))

    def test_stale_time_and_day_rises_only_on_success(self):
        ok = self.s.post("/tokens", {"role": "feed", "token": "a", "day": 5}, token="tok-ops")
        self.assertEqual(ok[0], 200)
        r = self.s.post("/tokens", {"role": "feed", "token": "b", "day": 4}, token="tok-ops")
        self.assertEqual((r[0], code(r)), (409, "stale_time"))
        # a refused request with a high day does not raise the highest day
        r = self.s.post("/tokens", {"role": "feed", "token": "a", "day": 9}, token="tok-ops")
        self.assertEqual(code(r), "token_taken")
        r = self.s.post("/tokens", {"role": "feed", "token": "c", "day": 5}, token="tok-ops")
        self.assertEqual(r[0], 200)
        # stale comes before the state checks: unknown team with a low day is stale_time
        r = self.s.post("/tokens", {"team_id": "t9", "token": "d", "day": 1}, token="tok-ops")
        self.assertEqual(code(r), "stale_time")

    def test_retries(self):
        body = {"role": "feed", "token": "a", "day": 5}
        first = self.s.post("/tokens", body, token="tok-ops", key="K")
        self.assertEqual(first[0], 200)
        self.assertEqual(self.s.post("/tokens", body, token="tok-ops", key="K"), first)
        r = self.s.post("/tokens", dict(body, token="b"), token="tok-ops", key="K")
        self.assertEqual((r[0], code(r)), (409, "idempotency_key_reuse"))
        # a repeat is recognised before stale_time
        self.s.post("/tokens", {"role": "scanner", "token": "s9", "day": 8}, token="tok-ops")
        self.assertEqual(self.s.post("/tokens", body, token="tok-ops", key="K"), first)
        # a refusal is repeated as it was, even when it would now succeed or fail differently
        stale = self.s.post("/tokens", {"role": "feed", "token": "c", "day": 1}, token="tok-ops", key="S")
        self.assertEqual(code(stale), "stale_time")
        self.assertEqual(self.s.post("/tokens", {"role": "feed", "token": "c", "day": 1},
                                     token="tok-ops", key="S"), stale)

    def test_restart_keeps_everything(self):
        body = {"team_id": "t2", "token": "t2-new", "day": 6}
        first = self.s.post("/tokens", body, token="tok-ops", key="R1")
        refused = self.s.post("/tokens", {"role": "feed", "token": "t2-new", "day": 7}, token="tok-ops", key="R2")
        self.s.restart()
        self.assertEqual(self.s.post("/tokens", body, token="tok-ops", key="R1"), first)
        self.assertEqual(self.s.post("/tokens", {"role": "feed", "token": "t2-new", "day": 7},
                                     token="tok-ops", key="R2"), refused)
        r = self.s.post("/tokens", {"role": "feed", "token": "x", "day": 5}, token="tok-ops")
        self.assertEqual(code(r), "stale_time")  # highest day 6 survived
        self.assertEqual(self.s.post("/tokens", {"role": "feed", "token": "y", "day": 6}, token="t2-new")[0], 403)
        self.assertEqual(self.s.post("/tokens", {"role": "feed", "token": "y", "day": 6}, token="tok-t2")[0], 401)
        self.s.restart()  # a second restart reads the compacted snapshot
        self.assertEqual(self.s.post("/tokens", body, token="tok-ops", key="R1"), first)

    def test_oversized_body_is_refused_from_its_declared_size(self):
        sock = socket.create_connection(("127.0.0.1", self.s.port), timeout=5)
        try:
            sock.sendall(b"POST /tokens HTTP/1.1\r\nHost: x\r\nContent-Length: 999999999\r\n\r\n{")
            self.assertIn(b" 422 ", sock.recv(4096).split(b"\r\n")[0])
        finally:
            sock.close()


if __name__ == "__main__":
    unittest.main()
