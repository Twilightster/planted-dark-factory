"""What was changed for answer time at full volume keeps its answers: kept weights and waiting threads."""
import http.client
import threading
import unittest

from helpers import Running

from app import httpd, policy_ahead, policy_common

OPS, FEED, SCAN = "tok-ops", "tok-feed", "tok-scan"


class KeptWeights(unittest.TestCase):
    def test_a_kept_weight_scores_every_pair_as_working_it_out_does(self):
        s = Running()
        try:
            self.assertEqual(s.reset()[0], 204)
            for eco, name in (("plain", "liba"), ("heron", "libz")):
                for n in range(6):
                    version = "1.%d.0" % n if eco == "plain" else "1.%d" % n
                    self.assertEqual(s.post("/releases", {"ecosystem": eco, "package": name, "version": version, "day": 0}, token=FEED)[0], 201)
                for a, (fixed, severity) in enumerate(((2, 90), (4, 40), (5, 65))):
                    r = s.post("/advisories", {"advisory_id": "%s-%d" % (name, a), "ecosystem": eco, "package": name, "severity": severity,
                                               "likelihood": 10, "day": 0,
                                               "ranges": [{"introduced": None, "fixed": "1.%d.0" % fixed if eco == "plain" else "1.%d" % fixed}]}, token=FEED)
                    self.assertEqual(r[0], 201)
            for dep, minor in (("d1", 0), ("d2", 1)):
                r = s.post("/deployments/%s/scans" % dep, {"day": 1, "packages": [
                    {"ecosystem": "plain", "package": "liba", "version": "1.%d.0" % minor},
                    {"ecosystem": "heron", "package": "libz", "version": "1.%d" % minor}]}, token=SCAN)
                self.assertEqual(r[0], 200)
            state = s.service.state
            seen = 0
            for day in range(1, 40):
                horizon = policy_ahead.horizon_of(state, day, 3)
                kept = policy_ahead.kept_value(state, day, horizon)
                for pair in policy_common.pairs(state, day, every_deployment=True):
                    for _, _, left in pair.choices:
                        for _ in range(2):   # the second reading comes from what was kept
                            seen += 1
                            self.assertEqual(kept(pair, left), policy_ahead.value_over(state, pair, left, day, horizon(pair)))
                for slots in (0, 1, 3):
                    worked = policy_common.choose(state, day, slots,
                                                  lambda pair, left: policy_ahead.value_over(state, pair, left, day, horizon(pair)))
                    self.assertEqual(policy_ahead.plan(state, day, slots), worked)
            self.assertGreater(seen, 100)
        finally:
            s.stop()


class WaitingThreads(unittest.TestCase):
    def test_more_connections_than_waiting_threads_are_all_answered(self):
        before = httpd.WORKERS
        httpd.WORKERS = 2
        try:
            s = Running()
        finally:
            httpd.WORKERS = before
        try:
            conns = [http.client.HTTPConnection("127.0.0.1", s.port, timeout=5) for _ in range(7)]
            for conn in conns:       # seven connections held open at once over two waiting threads
                conn.connect()
            for turn in range(2):    # and each is still answered on its second request
                for conn in conns:
                    conn.request("GET", "/health")
                    r = conn.getresponse()
                    r.read()
                    self.assertEqual(r.status, 200)
            for conn in conns:
                conn.close()
            started = s.server._started
            self.assertGreaterEqual(started, 7)
        finally:
            s.stop()
        deadline = threading.Event()
        for _ in range(50):          # the threads of a closed server end
            if sum(1 for t in threading.enumerate() if getattr(t, "_target", None) == s.server._work) == 0:
                break
            deadline.wait(0.1)
        self.assertEqual(sum(1 for t in threading.enumerate() if getattr(t, "_target", None) == s.server._work), 0)


if __name__ == "__main__":
    unittest.main()
