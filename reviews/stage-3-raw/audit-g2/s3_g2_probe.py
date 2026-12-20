"""Group 2 audit probes (C11-C14, C25): plans on hand-built fleets, under the policy in
PLAN_POLICY of this process's environment (passed to the service). Every plan is judged by
tools/plan_check_s3.py on GET /_test/export; exact answers are asserted where rules 3 and 4
leave one lawful plan (reading 4) and, under baseline, where the starting policy fixes it.
    s3_g2_probe.py <stage-src> <port>"""
import json, os, pathlib, subprocess, sys, tempfile, time, urllib.request
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "tools"))
from plan_check_s3 import State, check
src, port = sys.argv[1], int(sys.argv[2]); B = f"http://127.0.0.1:{port}"
POL = os.environ.get("PLAN_POLICY") or "default"
p = subprocess.Popen([sys.executable, "-m", "app"], cwd=src, env={**os.environ, "PORT": str(port),
     "DATA_DIR": tempfile.mkdtemp(prefix="rev-g2-probe-")}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
K = [0]
def call(m, path, body=None, tok=None):
    K[0] += 1; h = {"Content-Type": "application/json", "Idempotency-Key": f"g{K[0]}"}
    if tok: h["Authorization"] = "Bearer " + tok
    r = urllib.request.Request(B + path, method=m, headers=h, data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(r, timeout=10) as x: return x.status, json.loads(x.read() or b"null")
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"null")
def rng(i, f): return {"introduced": i, "fixed": f}
def reset(deps):
    st, _ = call("POST", "/_test/reset", {"teams": [{"team_id": "t1", "token": "T1"}], "deployments": [
        {"deployment_id": d, "team_id": "t1", "criticality": c, "windows": list(range(7))} for d, c in deps],
        "feed_token": "F", "scanner_token": "S", "ops_token": "O"}); assert st == 204, st
def rel(pkg, ver, req=(), eco="wren"):
    st, b = call("POST", "/releases", {"ecosystem": eco, "package": pkg, "version": ver, "day": 0,
                 "requires": [{"package": q, "range": r} for q, r in req]}, "F"); assert st == 201, (st, b)
def adv(aid, pkg, fixed, eco="wren"):
    st, b = call("POST", "/advisories", {"ecosystem": eco, "package": pkg, "advisory_id": aid,
                 "ranges": [rng(None, fixed)], "severity": 75, "likelihood": 120, "day": 0}, "F"); assert st == 201, (st, b)
def scan(d, pk, eco="wren"):
    st, b = call("POST", f"/deployments/{d}/scans", {"day": 0, "packages": [{"ecosystem": eco, "package": n,
                 "version": v} for n, v in pk]}, "S"); assert st == 200, (st, b)
def example(d="d1"):
    scan(d, [("api", "1.0.0"), ("libz", "1.0.0"), ("worker", "1.0.0")])
def example_releases():
    for v in ("1.0.0", "1.1.0", "2.0.0"): rel("libz", v)
    rel("api", "1.0.0", [("libz", rng(None, "1.1.0"))]); rel("worker", "1.0.0", [("libz", rng(None, "1.1.0"))])
    rel("api", "2.0.0", [("libz", rng("1.1.0", None))]); rel("worker", "2.0.0", [("libz", rng("1.1.0", "2.0.0"))])
    adv("A1", "libz", "1.1.0")
def U(d, pkg, v, eco="wren"): return (d, eco, pkg, v)
TRIPLE = {U("d1", "api", "2.0.0"), U("d1", "worker", "2.0.0"), U("d1", "libz", "1.1.0")}
bad = [0]; day = [0]
def plan(name, slots, exact=None, base=None):
    """exact: the one lawful plan (any policy); base: the plan the starting policy makes."""
    st, body = call("POST", "/plans", {"day": day[0], "slots": slots}, "O"); day[0] += 1
    _, doc = call("GET", "/_test/export", tok="O")
    verdict = check(State.from_export(doc), body) if st == 201 else f"status {st}"
    got = {(u["deployment_id"], u["ecosystem"], u["package"], u["version"]) for u in body["plan"]["upgrades"]} if st == 201 else None
    want = exact if exact is not None else (base if POL == "baseline" else None)
    ok = verdict is None and (want is None or got == want)
    bad[0] += not ok
    print("PASS" if ok else "FAIL", f"[{POL}] {name} slots {slots}: checker {verdict or 'LAWFUL'}; plan "
          f"{sorted(got) if got is not None else body}" + ("" if want is None else f"; expected {sorted(want)}"), flush=True)
try:
    for _ in range(100):
        try: urllib.request.urlopen(B + "/health", timeout=1); break
        except Exception: time.sleep(0.05)
    # C11/C12/C13: the text's example, every slot count
    reset([("d1", 3)]); example_releases(); example(); day[0] = 0
    for s, want in ((5, TRIPLE), (3, TRIPLE), (2, set()), (1, set()), (0, set())):
        plan("C13 example", s, exact=want)
    # C14 + C25: two deployments with the example; the sets share wren slots
    reset([("d1", 3), ("d2", 1)]); example_releases(); example("d1"); example("d2"); day[0] = 0
    BOTH = TRIPLE | {(("d2",) + u[1:]) for u in TRIPLE}
    plan("C14 two deployments", 3, base=BOTH)
    plan("C14 two deployments", 6, exact=BOTH)
    plan("C14 two deployments", 2, exact=set())
    # C25: fewest upgrades - {api 2.0.0, libz 1.1.0} (2) against {api, worker, libz 2.0.0} (3)
    reset([("d1", 3)]); day[0] = 0
    for v in ("1.0.0", "1.1.0", "2.0.0"): rel("libz", v)
    rel("api", "1.0.0", [("libz", rng(None, "1.1.0"))]); rel("api", "2.0.0", [("libz", rng("1.1.0", None))])
    rel("worker", "1.0.0", [("libz", rng(None, "2.0.0"))]); rel("worker", "2.0.0", [("libz", rng("2.0.0", None))])
    adv("A1", "libz", "1.1.0"); example()
    plan("C25 fewest-upgrade set", 5, base={U("d1", "api", "2.0.0"), U("d1", "libz", "1.1.0")})
    plan("C25 fewest-upgrade set", 2, exact={U("d1", "api", "2.0.0"), U("d1", "libz", "1.1.0")})
    # C25: walk again after a set - d1 set first (weight), then d2's plain single upgrade
    reset([("d1", 3), ("d2", 1)]); example_releases(); example("d1"); day[0] = 0
    for v in ("1.0.0", "1.1.0"): rel("zz", v, eco="plain")
    adv("P1", "zz", "1.1.0", eco="plain"); scan("d2", [("zz", "1.0.0")], eco="plain")
    plan("C25 walk again after a set", 4, exact=TRIPLE | {U("d2", "zz", "1.1.0", "plain")})
    plan("C25 single before set", 3, base={U("d2", "zz", "1.1.0", "plain")})
    # C25: walk again after a set - tool 2.0.0 needs libz >= 1.1.0, so only after the set is in
    reset([("d1", 3)]); example_releases(); day[0] = 0
    rel("tool", "1.0.0"); rel("tool", "2.0.0", [("libz", rng("1.1.0", None))])
    st, b = call("POST", "/advisories", {"ecosystem": "wren", "package": "tool", "advisory_id": "T1",
                 "ranges": [rng(None, "2.0.0")], "severity": 10, "likelihood": 10, "day": 0}, "F"); assert st == 201, b
    scan("d1", [("api", "1.0.0"), ("libz", "1.0.0"), ("tool", "1.0.0"), ("worker", "1.0.0")])
    plan("C25 a single that fits only after the set", 4, base=TRIPLE | {U("d1", "tool", "2.0.0")})
    plan("C25 a single that fits only after the set", 3, base=TRIPLE)
    # reading 1 + oldest version rule 3 allows: libz 1.1.0 requires ghost (not run), 1.2.0 nothing
    reset([("d1", 3)]); day[0] = 0
    rel("libz", "1.0.0"); rel("libz", "1.1.0", [("ghost", rng(None, None))]); rel("libz", "1.2.0")
    adv("A1", "libz", "1.1.0"); scan("d1", [("libz", "1.0.0")])
    plan("C11 reading 1 (ghost)", 1, exact={U("d1", "libz", "1.2.0")})
    # yanked libz 1.1.0 and a freeze: no set at all
    reset([("d1", 3)]); example_releases(); example(); day[0] = 0
    st, _ = call("POST", "/yanks", {"ecosystem": "wren", "package": "libz", "version": "1.1.0", "day": 0}, "F"); assert st == 200
    plan("C11 example with libz 1.1.0 yanked", 3, exact=set())
    reset([("d1", 3)]); example_releases(); example(); day[0] = 1
    st, _ = call("POST", "/freezes", {"deployment_id": "d1", "from": 1, "until": 1, "day": 0}, "O"); assert st == 201
    plan("C11 example frozen", 3, exact=set())
    plan("C11 example day after the freeze", 3, exact=TRIPLE)
finally:
    p.kill(); p.wait(10); print("stopped service pid", p.pid)
print("FAILED", bad[0])
