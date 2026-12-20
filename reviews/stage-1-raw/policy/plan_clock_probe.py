"""Planning-clock probe, inside the data volume of spec section 2.

300 deployments (window: weekday 0 only), each running 16 packages at 1.0.0. Package "aaa" has
one advisory no release closes (fixed null), published first; packages p01..p15 have 39
advisories each (586 advisories in all) that 2.0.0 closes. Three advisories are flagged
exploited. Every deployment then has 16 pairs and its first one cannot be closed, so the pair
at every 64th place is not closable. Then POST /plans for day 7 with 1000 slots, timed by the
client. Spec section 2: 1 s per request.
"""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from h1 import call, reset, rel, key
pk = ["aaa"] + [f"p{i:02d}" for i in range(1, 16)]
reset(deps=[{"deployment_id": f"d{i:03d}", "team_id": "t1", "criticality": 1 + i % 5, "windows": [0]} for i in range(300)])
for p in pk:
    rel(p, "1.0.0"); rel(p, "2.0.0")
call("POST", "/advisories", {"advisory_id": "A000", "package": "aaa", "ranges": [{"introduced": None, "fixed": None}], "severity": 50, "likelihood": 500, "day": 0}, "F", key())
n = 1
for p in pk[1:]:
    for j in range(39):
        s, _ = call("POST", "/advisories", {"advisory_id": f"A{p}{j:02d}", "package": p, "ranges": [{"introduced": None, "fixed": "2.0.0"}], "severity": 1 + (j * 7) % 100, "likelihood": 1 + (j * 37) % 1000, "day": 0}, "F", key())
        n += s == 201
for j in range(3):
    call("POST", f"/advisories/Ap01{j:02d}/exploited", {"day": 0}, "F", key())
for i in range(300):
    call("POST", f"/deployments/d{i:03d}/scans", {"day": 0, "packages": [{"package": p, "version": "1.0.0"} for p in pk]}, "S", key())
s, j = call("GET", "/summary", tok="O"); print("advisories", n, "summary", s, j)
t = time.monotonic(); s, j = call("POST", "/plans", {"day": 7, "slots": 1000}, "O", key()); took = time.monotonic() - t
print(f"POST /plans day 7: {s}, upgrades {len(j['plan']['upgrades']) if s == 201 else j}, {took:.3f} s")
t = time.monotonic(); s, j = call("POST", "/plans", {"day": 14, "slots": 1000}, "O", key()); took2 = time.monotonic() - t
print(f"POST /plans day 14: {s}, upgrades {len(j['plan']['upgrades']) if s == 201 else j}, {took2:.3f} s")
print(f"SLOWEST PLAN {max(took, took2):.3f} s (limit 1 s; Lead's target 0.5 s)")
