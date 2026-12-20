"""Reviewer early audit, stage 2 group 3 (b): the stage-1 import. Black box, from spec/stage-2.md "Upgrades" and stage-1 §12/§13.
Usage: python import_probe.py <stage-1 folder> <stage-2 folder> <port1> <port2>
Builds a quarter on stage-1 (fc05056), exports it, imports it into stage-2 and checks:
every package is plain, the quarter continues, and every stage-1 key repeats its stage-1 answer exactly (no ecosystem added).
Both services start through Popen (real PID), each with a fresh DATA_DIR, and stop by PID.
"""
import copy, json, os, subprocess, sys, tempfile, time, urllib.request, urllib.error
s1src, s2src, p1, p2 = sys.argv[1:5]
RES = []


def call(port, m, p, body=None, tok=None, key=None, raw=None):
    h = {"Content-Type": "application/json"}
    if tok: h["Authorization"] = "Bearer " + tok
    if key is not None: h["Idempotency-Key"] = key
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
    r = urllib.request.Request(f"http://127.0.0.1:{port}{p}", method=m, headers=h, data=data)
    try:
        with urllib.request.urlopen(r, timeout=10) as x: s, t = x.status, x.read()
    except urllib.error.HTTPError as e: s, t = e.code, e.read()
    try: j = json.loads(t) if t else None
    except ValueError: j = t
    return s, j


def code(j): return j.get("error", {}).get("code") if isinstance(j, dict) else None


def check(cid, ok, note=""):
    RES.append((cid, ok)); print(("PASS " if ok else "FAIL ") + cid + " " + str(note)[:400], flush=True)


PROCS = {}


def start(name, src, port, data):
    env = {**os.environ, "PORT": port, "DATA_DIR": data, "HOST": "127.0.0.1"}; env.pop("PLAN_POLICY", None)
    p = subprocess.Popen([sys.executable, "-m", "app"], cwd=src, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    PROCS[name] = p
    for _ in range(100):
        try:
            if call(port, "GET", "/health")[0] == 200: break
        except Exception: time.sleep(0.1)
    print(f"started {name} pid {p.pid} on {port}, data {data}", flush=True)


def stop(name):
    p = PROCS.pop(name, None)
    if p and p.poll() is None:
        p.kill(); p.wait(10); print(f"stopped {name} pid {p.pid}", flush=True)


def strip_eco(x):
    """The value with every "ecosystem": "plain" removed, and a list of the ecosystems seen."""
    seen = []
    def go(v):
        if isinstance(v, dict):
            if "ecosystem" in v: seen.append(v["ecosystem"])
            return {k: go(w) for k, w in v.items() if k != "ecosystem"}
        if isinstance(v, list): return [go(w) for w in v]
        return v
    return go(x), seen


RESET = {"teams": [{"team_id": "t1", "token": "T1"}, {"team_id": "t2", "token": "T2"}],
         "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]},
                         {"deployment_id": "d2", "team_id": "t2", "criticality": 2, "windows": [0, 1, 2, 3, 4, 5, 6]}],
         "feed_token": "F", "scanner_token": "S", "ops_token": "O"}
# the stage-1 quarter: (key, method, path, body, token); every answer is kept
CALLS = [
    ("r1", "POST", "/releases", {"package": "libz", "version": "1.2.0", "day": 0}, "F"),
    ("r2", "POST", "/releases", {"package": "libz", "version": "1.3.0", "day": 0}, "F"),
    ("r3", "POST", "/releases", {"package": "liby", "version": "2.0.0", "day": 0}, "F"),
    ("rdup", "POST", "/releases", {"package": "libz", "version": "1.2.0", "day": 0}, "F"),          # a refusal: 409 already_released
    ("s1", "POST", "/deployments/d1/scans", {"day": 1, "packages": [{"package": "libz", "version": "1.2.0"}, {"package": "liby", "version": "2.0.0"}]}, "S"),
    ("s2", "POST", "/deployments/d2/scans", {"day": 1, "packages": [{"package": "libz", "version": "1.2.0"}]}, "S"),
    ("a1", "POST", "/advisories", {"advisory_id": "A1", "package": "libz", "ranges": [{"introduced": "1.0.0", "fixed": "1.3.0"}],
                                   "severity": 75, "likelihood": 10, "day": 2}, "F"),
    ("x1", "POST", "/advisories/A1/exploited", {"day": 2}, "F"),
    ("c1", "POST", "/deployments/d2/changes", {"day": 3, "criticality": 4}, "O"),
    ("p1", "POST", "/plans", {"day": 3, "slots": 1}, "O"),
    ("pdup", "POST", "/plans", {"day": 3, "slots": 2}, "O"),                                          # a refusal: 409 already_planned
    ("t1", "POST", "/tokens", {"team_id": "t1", "token": "T1b", "day": 4}, "O"),
    ("stale", "POST", "/releases", {"package": "libx", "version": "1.0.0", "day": 2}, "F"),          # a refusal: 409 stale_time
]
READS = [("GET", "/deployments/d1", "O"), ("GET", "/deployments/d2", "O"), ("GET", "/exposures", "O"), ("GET", "/summary", "O"),
         ("GET", "/advisories/A1", "O")]

d1, d2, d3, d4 = (tempfile.mkdtemp(prefix=f"rev-s2g3-imp{i}-") for i in range(4))
try:
    # ---------- stage 1
    start("s1", s1src, p1, d1)
    assert call(p1, "POST", "/_test/reset", RESET)[0] == 204
    ANS = {}
    for k, m, p, b, t in CALLS:
        ANS[k] = call(p1, m, p, b, t, k)
    print("stage-1 answers:", json.dumps({k: [v[0], code(v[1])] for k, v in ANS.items()}), flush=True)
    assert ANS["rdup"][0] == 409 and ANS["pdup"][0] == 409 and ANS["stale"][0] == 409 and ANS["p1"][0] == 201, ANS
    R1 = {p: call(p1, m, p, tok=t) for m, p, t in READS}
    s, DOC = call(p1, "GET", "/_test/export")
    check("I0 stage-1 export -> 200", s == 200 and isinstance(DOC, dict), s)
    stop("s1")
    # ---------- stage 2
    start("s2", s2src, p2, d2)
    s, j = call(p2, "POST", "/_test/import", DOC)
    check("I1 stage-2 imports the stage-1 export -> 204", s == 204, f"{s} {code(j)}")
    # reads: every package plain, otherwise the stage-1 read
    for m, p, t in READS:
        s, j = call(p2, m, p, tok=t)
        bare, seen = strip_eco(j)
        if p == "/summary":
            check(f"I2 {p} equals the stage-1 read", (s, j) == R1[p], f"stage-2 {s} {json.dumps(j)} / stage-1 {json.dumps(R1[p][1])}")
        else:
            check(f"I2 {p}: every package record carries ecosystem plain", seen and set(seen) == {"plain"}, seen)
            check(f"I2 {p}: without ecosystem it equals the stage-1 read", s == R1[p][0] and bare == R1[p][1],
                  f"stage-2 {s} {json.dumps(bare)[:180]} / stage-1 {json.dumps(R1[p][1])[:180]}")
    # every stage-1 key repeats its stage-1 answer exactly
    for k, m, p, b, t in CALLS:
        tok = "T1b" if False else t
        s, j = call(p2, m, p, b, tok, k)
        check(f"I3 key {k} ({m} {p}) repeats the stage-1 answer exactly", (s, j) == ANS[k],
              f"stage-2 {s} {json.dumps(j)[:200]} / stage-1 {ANS[k][0]} {json.dumps(ANS[k][1])[:200]}")
    s, j = call(p2, "POST", "/releases", {"package": "libz", "version": "1.4.0", "day": 4}, "F", "r1")
    check("I4 a stage-1 key with another body -> 409 idempotency_key_reuse", s == 409 and code(j) == "idempotency_key_reuse", f"{s} {code(j)}")
    # the quarter continues
    s, j = call(p2, "POST", "/releases", {"package": "libw", "version": "1.0.0", "day": 3}, "F", "n1")
    check("I5 day 3 below the imported highest day 4 -> 409 stale_time", s == 409 and code(j) == "stale_time", f"{s} {code(j)}")
    s, j = call(p2, "GET", "/deployments/d1", tok="T1")
    s2_, j2 = call(p2, "GET", "/deployments/d1", tok="T1b")
    check("I6 the stage-1 token change holds: old T1 -> 401, new T1b -> 200", s == 401 and s2_ == 200, f"{s} {s2_}")
    s, j = call(p2, "POST", "/releases", {"ecosystem": "plain", "package": "libz", "version": "1.2.0", "day": 4}, "F", "n2")
    check("I7 the imported release is plain libz: releasing plain libz 1.2.0 again -> 409 already_released", s == 409 and code(j) == "already_released", f"{s} {code(j)}")
    s, j = call(p2, "POST", "/releases", {"ecosystem": "heron", "package": "libz", "version": "1.2.0", "day": 4}, "F", "n3")
    check("I8 heron libz 1.2.0 is another package -> 201", s == 201, f"{s} {code(j)}")
    s, j = call(p2, "POST", "/plans", {"day": 4, "slots": 1}, "O", "n4")
    check("I9 a plan for day 4 -> 201 (d2 runs plain libz 1.2.0 inside A1; the upgrade names plain 1.3.0)",
          s == 201 and j["plan"]["upgrades"] == [{"deployment_id": "d2", "ecosystem": "plain", "package": "libz", "version": "1.3.0"}], f"{s} {json.dumps(j)}")
    s, j = call(p2, "POST", "/plans", {"day": 4, "slots": 1}, "O", "n4b")
    check("I10 a second plan for day 4 -> 409 already_planned", s == 409 and code(j) == "already_planned", f"{s} {code(j)}")
    s, j = call(p2, "POST", "/plans", {"day": 3, "slots": 1}, "O", "n5")
    check("I11 a plan for day 3 (stale) -> 409 stale_time", s == 409 and code(j) == "stale_time", f"{s} {code(j)}")
    # restart: the imported key records stay
    stop("s2"); start("s2", s2src, p2, d2)
    bad = [k for k, m, p, b, t in CALLS if call(p2, m, p, b, t, k) != ANS[k]]
    check("I12 after a restart every stage-1 key still repeats its stage-1 answer", not bad, bad or f"{len(CALLS)} keys")
    # stage-2 export -> fresh stage-2 import keeps them too
    s, DOC2 = call(p2, "GET", "/_test/export")
    stop("s2"); start("s2", s2src, p2, d3)
    s, j = call(p2, "POST", "/_test/import", DOC2)
    bad = [k for k, m, p, b, t in CALLS if call(p2, m, p, b, t, k) != ANS[k]]
    check("I13 stage-2 export of the imported state -> another stage-2: import 204, every stage-1 key repeats", s == 204 and not bad, f"{s} {bad}")
    stop("s2")
    # a tampered stage-1 document -> 422 and no change
    start("s2", s2src, p2, d4)
    assert call(p2, "POST", "/_test/reset", RESET)[0] == 204
    before = call(p2, "GET", "/_test/export")
    tamp = copy.deepcopy(DOC)
    def first_list(v):
        if isinstance(v, dict):
            for w in v.values():
                r = first_list(w)
                if r is not None: return r
        if isinstance(v, list) and v: return v
        return None
    tampers = {"not an object": [1, 2], "an unknown top-level field": dict(DOC, zz_unknown=1),
               "a top-level field removed": {k: v for i, (k, v) in enumerate(DOC.items()) if i != 0}}
    for why, doc in tampers.items():
        s, j = call(p2, "POST", "/_test/import", doc)
        after = call(p2, "GET", "/_test/export")
        check(f"I14 tampered stage-1 document ({why}) -> 422, nothing changed", s == 422 and after == before, f"{s} {code(j)} changed={after != before}")
finally:
    for n in list(PROCS): stop(n)
fails = [c for c, ok in RES if not ok]
print(f"TOTAL {len(RES)} checks, {len(fails)} failed {fails}")
