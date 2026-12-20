import json, os, socket, threading, time, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from h1 import *
import h1
def par(n, f):
    out = [None] * n; bar = threading.Barrier(n)
    def run(i):
        bar.wait(); out[i] = f(i)
    ts = [threading.Thread(target=run, args=(i,)) for i in range(n)]
    [t.start() for t in ts]; [t.join(10) for t in ts]
    return out
# A24 different path, valid body
reset(); rel("p", "1.0.0", k="kk")
exp("A24 diff path valid body 409", call("POST", "/advisories", {"advisory_id": "Z", "package": "p", "ranges": [{"introduced": None, "fixed": None}], "severity": 1, "likelihood": 1, "day": 0}, "F", "kk"), 409, "idempotency_key_reuse")
# P1 racing plans, 20 parallel different keys, same day
for rnd in range(3):
    reset(); rel("p", "1.0.0"); rel("p", "2.0.0"); scan("d2", [("p", "1.0.0")], 0); adv("X", "p", [{"introduced": None, "fixed": "2.0.0"}])
    got = par(20, lambda i: call("POST", "/plans", {"day": 1, "slots": 5}, "O", f"pl{rnd}-{i}"))
    sts = sorted(g[0] for g in got)
    check(f"P1 racing plans round {rnd}: exactly one 201", sts.count(201) == 1 and sts.count(409) == 19, sts)
# P2 racing same key, release
for rnd in range(3):
    reset()
    got = par(20, lambda i: call("POST", "/releases", {"package": "p", "version": "1.0.0", "day": 0}, "F", f"same{rnd}"))
    check(f"P2 racing same key round {rnd}: all same 201 response", all(g == got[0] for g in got) and got[0][0] == 201, sorted(set(g[0] for g in got)))
    # same key, racing plans
    rel("q", "1.0.0")
    got = par(20, lambda i: call("POST", "/plans", {"day": 0, "slots": 3}, "O", f"psame{rnd}"))
    check(f"P2 racing same key plan round {rnd}: all identical 201", all(g == got[0] for g in got) and got[0][0] == 201, sorted(set(g[0] for g in got)))
# P3 key replay after token change (feed and team-less: scanner)
reset()
first = call("POST", "/deployments/d1/scans", {"day": 1, "packages": []}, "S", "sk")
call("POST", "/tokens", {"role": "scanner", "token": "S2", "day": 2}, "O", key())
exp("P3 old scanner token 401 even with known key", call("POST", "/deployments/d1/scans", {"day": 1, "packages": []}, "S", "sk"), 401)
check("P3 replay with new token returns first", call("POST", "/deployments/d1/scans", {"day": 1, "packages": []}, "S2", "sk") == first, first)
exp("P3 new token same key diff body 409", call("POST", "/deployments/d1/scans", {"day": 2, "packages": []}, "S2", "sk"), 409, "idempotency_key_reuse")
t1 = call("POST", "/tokens", {"role": "feed", "token": "F2", "day": 2}, "O", "ok1")
call("POST", "/tokens", {"role": "feed", "token": "F3", "day": 2}, "O", "ok2")
check("P3 ops replay of token call after the feed rotated again", call("POST", "/tokens", {"role": "feed", "token": "F2", "day": 2}, "O", "ok1") == t1, t1)
exp("P3 F2 (held) is now unknown", call("POST", "/releases", {"package": "a", "version": "1.0.0", "day": 2}, "F2", key()), 401)
# P4 open and close same day; publication then scan out
reset(); rel("p", "1.0.0"); rel("p", "2.0.0"); scan("d1", [("p", "1.0.0")], 3)
adv("Q", "p", [{"introduced": None, "fixed": "2.0.0"}], 95, day=3)
scan("d1", [("p", "2.0.0")], 3)
check("P4 open+close same day -> none open", exposures()[1]["exposures"] == [], exposures()[1])
scan("d1", [("p", "1.0.0")], 3)
x = exposures()[1]["exposures"]
check("P4 reopen same day opened_day 3", len(x) == 1 and x[0]["opened_day"] == 3 and x[0]["fix_by"] == 10, x)
sm = call("GET", "/summary", tok="O")[1]
check("P4 summary consistent", sm["open_exposures"] == 1 and sm["risk"] == 3 * 95, sm)
# P5 racing token claims for same new token
for rnd in range(3):
    reset()
    who = [{"team_id": "t1"}, {"team_id": "t2"}, {"role": "feed"}, {"role": "scanner"}] * 3
    got = par(len(who), lambda i: call("POST", "/tokens", {**who[i], "token": f"NEW{rnd}", "day": 0}, "O", f"tk{rnd}-{i}"))
    sts = sorted(g[0] for g in got)
    check(f"P5 racing token claims round {rnd}: one 200 rest 409", sts.count(200) == 1 and sts.count(409) == len(who) - 1, sts)
# A27 stalled body: declare 10 MB, send nothing; other requests still answered < 1 s
s = socket.create_connection(("127.0.0.1", int(h1.B.rsplit(":", 1)[1])), timeout=5)
s.sendall(b"POST /releases HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer F\r\nIdempotency-Key: st\r\nContent-Type: application/json\r\nContent-Length: 10000000\r\n\r\n{\"pa")
stalls = []
for i in range(30):
    c = socket.create_connection(("127.0.0.1", int(h1.B.rsplit(":", 1)[1])), timeout=5)
    c.sendall(b"POST /releases HTTP/1.1\r\nHost: x\r\nContent-Length: 99999999\r\n\r\n"); stalls.append(c)
t0 = time.monotonic(); r = call("GET", "/summary", tok="O"); dt = time.monotonic() - t0
check("A27 other requests answered while 31 bodies stall", r[0] == 200 and dt < 1.0, f"{dt:.3f}s")
times = []
for i in range(20):
    t0 = time.monotonic(); call("GET", "/health"); times.append(time.monotonic() - t0)
check("A27 20 health calls under stall < 1 s", max(times) < 1.0, f"max {max(times):.3f}")
s.settimeout(15); t0 = time.monotonic()
try:
    data = s.recv(200)
    check("A27 stalled request dropped or 4xx (info)", True, f"after {time.monotonic()-t0:.1f}s: {data[:40]!r}")
except Exception as e:
    check("A27 stalled request dropped or 4xx (info)", True, f"no answer within 15s ({type(e).__name__}) - allowed by DECISIONS")
for c in stalls + [s]: c.close()
print("TOTAL", len(h1.RES), "FAIL", sum(1 for _, ok in h1.RES if not ok))
