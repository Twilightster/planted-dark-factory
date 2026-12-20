"""The Builder's RULES.md examples that the group tests do not already run."""
import unittest

from helpers import Running, code

FEED, OPS = "tok-feed", "tok-ops"


class Examples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Running()

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def setUp(self):
        self.assertEqual(self.s.reset()[0], 204)

    def test_stale_release_stores_nothing(self):
        rel = {"package": "libz", "version": "1.0.0", "day": 5}
        self.assertEqual(self.s.post("/releases", rel, token=FEED)[0], 201)
        r = self.s.post("/releases", {"package": "libz", "version": "1.0.1", "day": 4}, token=FEED)
        self.assertEqual((r[0], code(r)), (409, "stale_time"))
        self.assertEqual(self.s.post("/releases", {"package": "libz", "version": "1.0.1", "day": 5}, token=FEED)[0], 201)

    def test_reset_clears_everything(self):
        self.s.post("/tokens", {"role": "feed", "token": "f2", "day": 5}, token=OPS)
        self.s.post("/releases", {"package": "libz", "version": "1.0.0", "day": 5}, token="f2", key="K")
        self.s.reset()
        self.assertEqual(self.s.post("/releases", {"package": "libz", "version": "1.0.0", "day": 0}, token="f2")[0], 401)
        # day 0 is accepted again, the release is gone, and the old key is forgotten
        r = self.s.post("/releases", {"package": "libz", "version": "1.0.0", "day": 0}, token=FEED, key="K")
        self.assertEqual(r[0], 201)
        d = self.s.call("GET", "/deployments/d1", token=OPS)[1]["deployment"]
        self.assertEqual((d["packages"], d["last_scan_day"]), ([], None))

    def test_key_on_another_path_and_key_length(self):
        body = {"role": "feed", "token": "a", "day": 5}
        self.assertEqual(self.s.post("/tokens", body, token=OPS, key="K" * 200)[0], 200)
        r = self.s.post("/deployments/d1/changes", {"day": 5, "criticality": 2}, token=OPS, key="K" * 200)
        self.assertEqual((r[0], code(r)), (409, "idempotency_key_reuse"))
        self.assertEqual(self.s.call("GET", "/deployments/d1", token=OPS)[1]["deployment"]["criticality"], 3)

    def test_keys_belong_to_the_caller_not_the_token(self):
        rel = {"package": "libz", "version": "1.0.0", "day": 1}
        first = self.s.post("/releases", rel, token=FEED, key="K")
        self.assertEqual(first[0], 201)
        # ops with the same key is another caller: a fresh request
        self.assertEqual(self.s.post("/tokens", {"role": "feed", "token": "f2", "day": 1}, token=OPS, key="K")[0], 200)
        self.assertEqual(self.s.post("/releases", rel, token="f2", key="K"), first)
        r = self.s.post("/releases", dict(rel, version="2.0.0"), token="f2", key="K")
        self.assertEqual(code(r), "idempotency_key_reuse")

    def test_wrong_method(self):
        r = self.s.call("PUT", "/health")
        self.assertEqual((r[0], code(r)), (405, "method_not_allowed"))


if __name__ == "__main__":
    unittest.main()
