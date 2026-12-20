"""PB6 check at volume: 1000 deployments with 3 open packages each and 10 advisories, then on each
of days 1..10, 20 POST /plans for that day race with different keys. Exactly one 201 per day is
required (spec section 10). A big fleet makes planning slow enough for calls to overlap."""
import os, sys, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from h1 import call, reset, rel, adv, key
def par(n, f):
    out = [None] * n; bar = threading.Barrier(n)
    def run(i):
        bar.wait(); out[i] = f(i)
    ts = [threading.Thread(target=run, args=(i,)) for i in range(n)]
    [t.start() for t in ts]; [t.join(30) for t in ts]
    return out
N = 1000
reset(deps=[{"deployment_id": f"d{i:04d}", "team_id": "t1", "criticality": 1 + i % 5, "windows": [0, 1, 2, 3, 4, 5, 6]} for i in range(N)])
for p in ("pa", "pb", "pc"):
    rel(p, "1.0.0"); rel(p, "2.0.0")
for i in range(N):
    call("POST", f"/deployments/d{i:04d}/scans", {"day": 0, "packages": [{"package": p, "version": "1.0.0"} for p in ("pa", "pb", "pc")]}, "S", key())
for a in range(10):
    adv(f"A{a}", ("pa", "pb", "pc")[a % 3], [{"introduced": None, "fixed": "2.0.0"}], sev=10 * a)
t = time.monotonic(); s, j = call("POST", "/plans", {"day": 0, "slots": 1000}, "O", key())
print(f"one plan on day 0: {s}, {len(j['plan']['upgrades']) if s == 201 else j}, {time.monotonic() - t:.3f} s")
bad = 0
for day in range(1, 11):
    got = par(20, lambda i: call("POST", "/plans", {"day": day, "slots": 1000}, "O", f"d{day}-{i}"))
    n201 = sum(1 for g in got if g and g[0] == 201)
    bad += n201 != 1
    print(f"day {day}: {n201} x 201, statuses {sorted(g[0] for g in got if g)}", flush=True)
print(f"DAYS WITH MORE THAN ONE 201: {bad} of 10")
