"""Time POST /plans of stage-2 at the text's full volume with wren, heron and crane packages sharing slots.

300 deployments, 100 packages (25 of each ecosystem), 3,000 releases, 600 advisories, 30 packages per
deployment; every deployment far behind, so about 54,000 exposures are open on every plan day.
Usage: time_shared.py <port> <fresh data folder> <policy or -> <clock share or ->
"""
import http.client
import json
import os
import subprocess
import sys
import threading
import time

SRC = r"C:\Users\HP\AppData\Local\Temp\rev-c10-measure-s2-e0fe2b4\stage-2"
port, data, policy, share = int(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
env = dict(os.environ, PORT=str(port), HOST="127.0.0.1", DATA_DIR=data)
if policy != "-":
    env["PLAN_POLICY"] = policy
if share != "-":
    env["PLAN_CLOCK_SHARE"] = share
ECOS = ["plain", "wren", "heron", "crane"]
TEXT = {"plain": lambda n: "1.%d.0" % n, "wren": lambda n: "1.%d.0" % n, "heron": lambda n: "1.%d" % n,
        "crane": lambda n: "1.%d-1" % n}
PACKAGES = [(ECOS[i % 4], "pkg%03d" % i) for i in range(100)]


class Client:
    def __init__(self):
        self.conn = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
        self.n = 0

    def call(self, method, path, body=None, token=None, key=None):
        h = {}
        if token:
            h["Authorization"] = "Bearer " + token
        if key:
            h["Idempotency-Key"] = key
        data = json.dumps(body).encode() if body is not None else None
        start = time.monotonic()
        self.conn.request(method, path, body=data, headers=h)
        r = self.conn.getresponse()
        text = r.read()
        return r.status, text, time.monotonic() - start


TRACE = os.environ.get("TRACE_OUT")
proc = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "trace_app.py")] if TRACE else [sys.executable, "-m", "app"], cwd=SRC, env=env,
                        stdout=open(os.path.join(os.path.dirname(data), "time_shared.log"), "ab"), stderr=subprocess.STDOUT)
try:
    c = Client()
    for _ in range(100):
        try:
            if c.call("GET", "/health")[0] == 200:
                break
        except OSError:
            c = Client()
            time.sleep(0.1)
    reset = {"teams": [{"team_id": "t%02d" % i, "token": "tok-t%02d" % i} for i in range(20)],
             "deployments": [{"deployment_id": "d%03d" % i, "team_id": "t%02d" % (i % 20), "criticality": 1 + i % 5,
                              "windows": [0, 1, 2, 3, 4, 5, 6]} for i in range(300)],
             "feed_token": "tok-feed", "scanner_token": "tok-scan", "ops_token": "tok-ops"}
    assert c.call("POST", "/_test/reset", reset)[0] == 204
    k = 0
    slowest_build = 0.0
    for eco, name in PACKAGES:
        for n in range(30):
            k += 1
            st, text, took = c.call("POST", "/releases", {"ecosystem": eco, "package": name, "version": TEXT[eco](n), "day": 0},
                                    "tok-feed", "k%d" % k)
            assert st == 201, text
            slowest_build = max(slowest_build, took)
    for p, (eco, name) in enumerate(PACKAGES):
        for a, fixed in enumerate((5, 10, 15, 20, 25, 29)):
            k += 1
            st, text, took = c.call("POST", "/advisories", {
                "advisory_id": "A%03d-%d" % (p, a), "ecosystem": eco, "package": name, "severity": 10 + (p * 7 + a * 13) % 90,
                "likelihood": (p + a) % 100, "day": 0, "ranges": [{"introduced": None, "fixed": TEXT[eco](fixed)}]},
                "tok-feed", "k%d" % k)
            assert st == 201, text
            slowest_build = max(slowest_build, took)
    for i in range(300):
        k += 1
        pk = [{"ecosystem": PACKAGES[(i * 3 + j * 3 + j % 3) % 100][0], "package": PACKAGES[(i * 3 + j * 3 + j % 3) % 100][1],
               "version": TEXT[PACKAGES[(i * 3 + j * 3 + j % 3) % 100][0]]((i + j) % 4)} for j in range(30)]
        seen, uniq = set(), []
        for one in pk:
            if one["package"] not in seen:
                seen.add(one["package"])
                uniq.append(one)
        st, text, took = c.call("POST", "/deployments/d%03d/scans" % i, {"day": 1, "packages": uniq}, "tok-scan", "k%d" % k)
        assert st == 200, text
        slowest_build = max(slowest_build, took)
    summary = json.loads(c.call("GET", "/summary", token="tok-ops")[1])
    print("built: summary", summary, "slowest while building %.3f" % slowest_build)

    def plan(day, slots, client=c):
        st, text, took = client.call("POST", "/plans", {"day": day, "slots": slots}, "tok-ops", "plan-%d" % day)
        assert st == 201, text[:200]
        ups = json.loads(text)["plan"]["upgrades"]
        kinds = {}
        for u in ups:
            kinds[u["ecosystem"]] = kinds.get(u["ecosystem"], 0) + 1
        used = len({(u["package"], u["version"]) for u in ups if u["ecosystem"] != "plain"}) + kinds.get("plain", 0)
        return took, len(ups), used, len(text), kinds

    worst = 0.0
    for day, slots in ((2, 1000), (3, 1000), (4, 40), (5, 300), (6, 1000)):
        took, n, used, size, kinds = plan(day, slots)
        worst = max(worst, took)
        print("alone   day %d slots %4d: %.3f s, %5d upgrades in %4d slots, %7d bytes, %s" % (day, slots, took, n, used, size, kinds))
        assert used <= slots

    # with 49 other requests in flight
    others = []
    stop = threading.Event()

    def noise(i):
        mine = Client()
        n = 0
        while not stop.is_set():
            n += 1
            kind = (i + n) % 4
            if kind == 0:
                r = mine.call("GET", "/summary", token="tok-ops")
            elif kind == 1:
                r = mine.call("GET", "/exposures?limit=500&ecosystem=" + ECOS[(i + n) % 4], token="tok-ops")
            elif kind == 2:
                r = mine.call("GET", "/deployments/d%03d" % ((i * 7 + n) % 300), token="tok-ops")
            else:
                r = mine.call("GET", "/exposures?limit=500&after=d%03d/A" % ((i * 5 + n) % 300), token="tok-ops")
            others.append((r[2], r[0]))
            detail.append((round(r[2], 3), n, kind, round(time.monotonic() - began - r[2], 3)))
    detail = []
    began = time.monotonic()
    threads = [threading.Thread(target=noise, args=(i,), daemon=True) for i in range(49)]
    for t in threads:
        t.start()
    time.sleep(0.5)
    busy = 0.0
    for day, slots in ((7, 1000), (8, 1000), (9, 1000), (10, 500), (11, 1000)):
        fresh = Client()
        t0 = time.monotonic()
        fresh.conn.connect()
        joined = time.monotonic() - t0
        at = time.monotonic() - began
        took, n, used, size, kinds = plan(day, slots, fresh)
        busy = max(busy, took)
        print("plan started at %.3f" % at)
        late = sorted(others)[-3:]
        print("in load day %d slots %4d: %.3f s (connect %.3f), %5d upgrades in %4d slots; slowest others so far %s"
              % (day, slots, took, joined, n, used, ["%.3f" % t for t, _ in late]))
        time.sleep(0.3)
    stop.set()
    for t in threads:
        t.join(timeout=10)
    print("slowest others (seconds, request number of its connection, kind, started at):", sorted(detail)[-8:])
    bad = [s for _, s in others if s != 200]
    print("slowest plan alone %.3f, in load %.3f; others: %d requests, slowest %.3f, not 200: %d"
          % (worst, busy, len(others), max(t for t, _ in others), len(bad)))
finally:
    proc.kill()
    proc.wait(timeout=10)
    print("service stopped, pid", proc.pid)
