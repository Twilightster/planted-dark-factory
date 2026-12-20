"""PB6 check: 20 POST /plans for one day race each other with different keys, 10 rounds. Exactly one 201 is required (spec section 10, one plan per day)."""
import os, sys, threading
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from h1 import call, reset, rel, scan, adv
def par(n, f):
    out = [None] * n; bar = threading.Barrier(n)
    def run(i):
        bar.wait(); out[i] = f(i)
    ts = [threading.Thread(target=run, args=(i,)) for i in range(n)]
    [t.start() for t in ts]; [t.join(10) for t in ts]
    return out
bad = 0
for rnd in range(10):
    reset(); rel("p", "1.0.0"); rel("p", "2.0.0"); scan("d2", [("p", "1.0.0")], 0); adv("X", "p", [{"introduced": None, "fixed": "2.0.0"}])
    got = par(20, lambda i: call("POST", "/plans", {"day": 1, "slots": 5}, "O", f"r{rnd}-{i}"))
    n201 = sum(1 for g in got if g and g[0] == 201)
    bad += n201 != 1
    print(f"round {rnd}: {n201} x 201, statuses {sorted(g[0] for g in got if g)}")
print(f"ROUNDS WITH MORE THAN ONE 201: {bad} of 10")
