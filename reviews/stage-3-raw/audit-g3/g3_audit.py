"""Reviewer's group-3 audit (Reading the past, restart, the two standing checks), against the stage-3
service started from source:  python g3_audit.py <stage-3 src> <port> <part>
part A: S3-28..S3-36 on timeline T (RULES.md), own probes P1, P2;
part B: S3-37 hard kill + restart on the same data folder, every record kind replayed, export/reset/import;
        standing check 1 (declared-oversized body refused within seconds).
Each line: PASS|FAIL <row> "<sentence>" <check> [observed]. The service is stopped by its own handle."""
import json, os, socket, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request

src, port, part = sys.argv[1], int(sys.argv[2]), sys.argv[3]
B = f"http://127.0.0.1:{port}"
DATA = tempfile.mkdtemp(prefix="rev-g3-")
F, S, O, T1, T2 = "tok-feed", "tok-scan", "tok-ops", "tok-t1", "tok-t2"
EVERY = [0, 1, 2, 3, 4, 5, 6]
G = {"teams": [{"team_id": "t1", "token": T1}, {"team_id": "t2", "token": T2}],
     "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": EVERY},
                     {"deployment_id": "d2", "team_id": "t2", "criticality": 5, "windows": EVERY},
                     {"deployment_id": "d3", "team_id": "t1", "criticality": 1, "windows": EVERY},
                     {"deployment_id": "d4", "team_id": "t2", "criticality": 2, "windows": EVERY}],
     "feed_token": F, "scanner_token": S, "ops_token": O}
fails = 0
proc = None


def start():
    global proc
    proc = subprocess.Popen([sys.executable, "-m", "app"], cwd=src, env={**os.environ, "PORT": str(port), "DATA_DIR": DATA},
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(150):
        try:
            if call("GET", "/health", timeout=1)[0] == 200:
                return
        except Exception:                        # noqa: BLE001
            pass
        time.sleep(0.2)
    raise SystemExit("service did not start")


def kill():
    proc.kill(); proc.wait(10); print("killed service pid", proc.pid, flush=True)


def call(m, p, body=None, tok=None, key=None, raw=None, timeout=10, base=None):
    h = {"Content-Type": "application/json"}
    if tok: h["Authorization"] = "Bearer " + tok
    if key: h["Idempotency-Key"] = key
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
    r = urllib.request.Request((base or B) + p, method=m, headers=h, data=data)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as x: s, t = x.status, x.read()
    except urllib.error.HTTPError as e: s, t = e.code, e.read()
    try: j = json.loads(t) if t else None
    except ValueError: j = t[:200].decode("latin-1")
    return s, j


n = [0]
def post(p, body, tok, key=None):
    n[0] += 1
    return call("POST", p, body, tok, key or f"g3-{n[0]}-{time.time_ns()}")


def check(row, sentence, what, ok, seen=""):
    global fails
    fails += not ok
    print(("PASS" if ok else "FAIL"), row, json.dumps(sentence), what, ("" if ok else "| saw " + json.dumps(seen)[:600]), flush=True)


def code(r):
    return (r[1] or {}).get("error", {}).get("code") if isinstance(r[1], dict) else None


def W(pkg, ver): return {"ecosystem": "wren", "package": pkg, "version": ver}


def timeline(extra_d2=False, kq=None):
    """Timeline T of RULES.md (fleet G); every request must succeed."""
    assert call("POST", "/_test/reset", G, O)[0] in (200, 204)
    rel = [("libz", "1.0.0", None), ("libz", "1.0.5", None), ("libz", "1.1.0", None),
           ("api", "1.0.0", [{"package": "libz", "range": {"introduced": None, "fixed": "2.0.0"}}]), ("api", "1.1.0", None)]
    for pkg, ver, reqs in rel:
        b = {"ecosystem": "wren", "package": pkg, "version": ver, "day": 0}
        if reqs is not None: b["requires"] = reqs
        r = post("/releases", b, F, kq if (kq and pkg == "api" and ver == "1.0.0") else None); assert r[0] == 201, r
    out = {}
    assert post("/deployments/d1/scans", {"day": 1, "packages": [W("api", "1.0.0"), W("libz", "1.0.0")]}, S)[0] in (200, 201)
    if extra_d2:
        assert post("/deployments/d2/scans", {"day": 1, "packages": [W("libz", "1.0.0")]}, S)[0] in (200, 201)
    assert post("/advisories", {"advisory_id": "L9", "ecosystem": "wren", "package": "libz", "ranges": [{"introduced": None, "fixed": "1.1.0"}],
                                "severity": 95, "likelihood": 120, "day": 2}, F)[0] == 201
    assert post("/deployments/d1/scans", {"day": 4, "packages": [W("api", "1.1.0"), W("libz", "1.0.5")]}, S)[0] in (200, 201)
    assert post("/advisories/L9/exploited", {"day": 5}, F)[0] in (200, 201)
    r = post("/deployments/d1/changes", {"day": 6, "criticality": 4, "windows": [1, 4]}, O); assert r[0] in (200, 201), r
    assert post("/releases", {"ecosystem": "wren", "package": "libz", "version": "1.2.0", "day": 10}, F)[0] == 201
    assert post("/deployments/d1/scans", {"day": 12, "packages": [W("api", "1.1.0"), W("libz", "1.1.0")]}, S)[0] in (200, 201)
    return out


def ex(q, tok=O): return call("GET", "/exposures" + q, tok=tok)
def sm(q, tok=O): return call("GET", "/summary" + q, tok=tok)
def dp(d, q, tok=O):
    r = call("GET", f"/deployments/{d}" + q, tok=tok)   # the record comes wrapped in {"deployment": ...}
    return (r[0], r[1]["deployment"]) if r[0] == 200 and isinstance(r[1], dict) and "deployment" in r[1] else r


ROW3 = {"deployment_id": "d1", "advisory_id": "L9", "ecosystem": "wren", "package": "libz", "version": "1.0.0", "via": ["api"],
        "opened_day": 2, "fix_by": 9, "exploited": False, "overdue": False}
S28 = "as_of query parameter: a day, an integer from 0 to the highest accepted day. Anything else is 422 validation_failed"
S29 = "checked after limit and after"
S30 = "The exposures are those open at the end of that day, with the version and via they had then."
S31 = "exploited is whether the advisory's exploited_day is at most as_of"
S32 = "overdue whether as_of is greater than fix_by"
S33 = "The summary's day is as_of, and its counts and risk are worked out from those exposures with weights on that day (§11)."
S34 = "after every request whose day was at most as_of, and nothing later"
S35 = "Every other query parameter of GET /exposures applies as without as_of."
S36 = "GET /deployments/{deployment_id} accepts as_of too ... the criticality and windows it had then, what its latest scan up to that day reported, and that scan's day as last_scan_day (null when there was none)"
READS = ([f"/exposures?as_of={d}" for d in range(0, 13)] + [f"/summary?as_of={d}" for d in range(0, 13)]
         + [f"/deployments/{x}?as_of={d}" for x in ("d1", "d2") for d in range(0, 13)] + ["/exposures", "/summary", "/deployments/d1"])


def rows(r): return (r[1] or {}).get("exposures") if r[0] == 200 and isinstance(r[1], dict) else None


def part_a():
    timeline()
    # S3-28
    for path in ("/exposures", "/summary"):
        for v in ("12", "0"):
            r = call("GET", f"{path}?as_of={v}", tok=O); check("S3-28", S28, f"GET {path}?as_of={v} -> 200", r[0] == 200, r)
        for v in ("13", "-1", "1.5", "abc", "", "1e1"):
            r = call("GET", f"{path}?as_of={v}", tok=O)
            check("S3-28", S28, f"GET {path}?as_of={v!r} -> 422 validation_failed", r[0] == 422 and code(r) == "validation_failed", r)
    r1 = post("/releases", {"ecosystem": "wren", "package": "libz", "version": "1.0.0", "day": 20}, F)
    r2 = post("/releases", {"ecosystem": "wren", "package": "app", "version": "1.0.0", "day": 20,
                            "requires": [{"package": "app", "range": {"introduced": None, "fixed": None}}]}, F)
    r = ex("?as_of=13")
    check("S3-28", S28, f"releases refused on day 20 ({r1[0]} {code(r1)}, {r2[0]} {code(r2)}) do not move the bound: as_of=13 -> 422",
          r1[0] == 409 and r2[0] == 422 and r[0] == 422, [r1, r2, r])
    # S3-29
    r = sm("?as_of=99", T1); check("S3-29", S29, "GET /summary?as_of=99 tok-t1 -> 403", r[0] == 403, r)
    r = call("GET", "/summary?as_of=99"); check("S3-29", S29, "GET /summary?as_of=99 no token -> 401", r[0] == 401, r)
    for q in ("?limit=0&as_of=0", "?limit=5&after=d1/L9&as_of=99", "?after=x&as_of=0"):
        r = ex(q); check("S3-29", S29, f"GET /exposures{q} -> 422", r[0] == 422, r)
    # S3-30
    r = ex("?as_of=1"); check("S3-30", S30, "as_of=1 -> [] (L9 not yet published)", rows(r) == [], r)
    r = ex("?as_of=3"); check("S3-30", S30, "as_of=3 -> exactly the RULES row (version 1.0.0, via [api])", rows(r) == [ROW3], r)
    r = ex("?as_of=4"); check("S3-30", S30, "as_of=4 -> version 1.0.5, via [libz]", rows(r) == [dict(ROW3, version="1.0.5", via=["libz"])], r)
    r = ex("?as_of=11"); check("S3-30", S30, "as_of=11 -> the row (closed only on day 12)", [x["advisory_id"] for x in rows(r) or []] == ["L9"], r)
    r = ex("?as_of=12"); check("S3-30", S30, "as_of=12 -> [] (closed by the day-12 scan)", rows(r) == [], r)
    # S3-31
    for d, want in ((4, False), (5, True), (11, True)):
        r = ex(f"?as_of={d}"); check("S3-31", S31, f"as_of={d} exploited {want}", (rows(r) or [{}])[0].get("exploited") is want, r)
    # S3-32
    for d, want in ((9, False), (10, True), (3, False)):
        r = ex(f"?as_of={d}"); check("S3-32", S32, f"as_of={d} overdue {want}", (rows(r) or [{}])[0].get("overdue") is want, r)
    # S3-33
    def summ(d, o, ov, e, risk): return {"day": d, "open_exposures": o, "overdue": ov, "exploited_open": e, "risk": risk}
    for q, want in (("?as_of=1", summ(1, 0, 0, 0, 0)), ("?as_of=3", summ(3, 1, 0, 0, 285)), ("?as_of=5", summ(5, 1, 0, 1, 2850)),
                    ("?as_of=6", summ(6, 1, 0, 1, 3800)), ("?as_of=7", summ(7, 1, 0, 1, 3800)), ("?as_of=10", summ(10, 1, 1, 1, 19000)),
                    ("?as_of=12", summ(12, 0, 0, 0, 0)), ("", summ(12, 0, 0, 0, 0))):
        r = sm(q); check("S3-33", S33, f"GET /summary{q} -> {want}", r == (200, want), r)
    # S3-36
    def has(r, **kv): return r[0] == 200 and all(r[1].get(k) == v for k, v in kv.items())
    def pk(r): return sorted((p["package"], p["version"]) for p in r[1].get("packages", [])) if r[0] == 200 else None
    r = dp("d1", "?as_of=0"); check("S3-36", S36, "d1 as_of=0: criticality 3, windows 0..6, packages [], last_scan_day null",
                                    has(r, criticality=3, windows=EVERY, packages=[], last_scan_day=None), r)
    r = dp("d1", "?as_of=3"); check("S3-36", S36, "d1 as_of=3: api 1.0.0, libz 1.0.0, last_scan_day 1",
                                    pk(r) == [("api", "1.0.0"), ("libz", "1.0.0")] and has(r, last_scan_day=1), r)
    r = dp("d1", "?as_of=5"); check("S3-36", S36, "d1 as_of=5: api 1.1.0, libz 1.0.5, last_scan_day 4, criticality 3",
                                    pk(r) == [("api", "1.1.0"), ("libz", "1.0.5")] and has(r, last_scan_day=4, criticality=3), r)
    r = dp("d1", "?as_of=6"); check("S3-36", S36, "d1 as_of=6: criticality 4, windows [1,4]", has(r, criticality=4, windows=[1, 4]), r)
    r = dp("d1", "?as_of=11"); check("S3-36", S36, "d1 as_of=11: libz 1.0.5, last_scan_day 4", ("libz", "1.0.5") in (pk(r) or []) and has(r, last_scan_day=4), r)
    r = dp("d1", "?as_of=12"); check("S3-36", S36, "d1 as_of=12: libz 1.1.0, last_scan_day 12", ("libz", "1.1.0") in (pk(r) or []) and has(r, last_scan_day=12), r)
    for v in ("13", "-1", "x"):
        r = dp("d1", f"?as_of={v}"); check("S3-36", S36, f"d1 as_of={v} -> 422", r[0] == 422 and code(r) == "validation_failed", r)
    r = dp("d1", "?as_of=3", T1); check("S3-36", S36, "d1 as_of=3 tok-t1 -> 200", r[0] == 200, r)
    r = dp("d1", "?as_of=3", T2); check("S3-36", S36, "d1 as_of=3 tok-t2 -> 404", r[0] == 404, r)
    r = dp("nope", "?as_of=99"); check("S3-36", S36, "GET /deployments/nope?as_of=99 -> 404 (path id first, DECISIONS)", r[0] == 404, r)
    # P1 (own probe, unusual order): a request on the highest day after an as_of read of that day shows up in the next read of it
    a = dp("d3", "?as_of=12")
    post("/deployments/d3/scans", {"day": 12, "packages": [W("libz", "1.0.0")]}, S)
    b, c = dp("d3", "?as_of=12"), ex("?as_of=12&deployment_id=d3")
    check("P1", S34, "as_of=12 read, then a day-12 scan of d3: the next as_of=12 read shows it (last_scan_day 12, (d3,L9) open)",
          a[0] == 200 and a[1].get("last_scan_day") is None and b[1].get("last_scan_day") == 12 and [x["advisory_id"] for x in rows(c) or []] == ["L9"], [a, b, c])
    # S3-34 (continues T)
    post("/deployments/d1/scans", {"day": 13, "packages": [W("api", "1.1.0"), W("libz", "1.0.5")]}, S)
    r = ex("?deployment_id=d1"); new = (rows(r) or [{}])[0]
    check("S3-34", S34, "day-13 scan reopens (d1,L9) as a new exposure: opened_day 13, fix_by 20", new.get("opened_day") == 13 and new.get("fix_by") == 20, r)
    r = ex("?as_of=12&deployment_id=d1"); check("S3-34", S34, "as_of=12 -> no row of d1", rows(r) == [], r)
    r = ex("?as_of=11&deployment_id=d1"); o = (rows(r) or [{}])[0]
    check("S3-34", S34, "as_of=11 -> the old one, opened_day 2, fix_by 9, overdue true", o.get("opened_day") == 2 and o.get("fix_by") == 9 and o.get("overdue") is True, r)
    r = ex("?as_of=13&deployment_id=d1"); o = (rows(r) or [{}])[0]
    check("S3-34", S34, "as_of=13 -> the new one, exploited true, overdue false", o.get("opened_day") == 13 and o.get("exploited") is True and o.get("overdue") is False, r)
    post("/deployments/d3/scans", {"day": 13, "packages": [W("libz", "1.0.5")]}, S)
    post("/deployments/d3/scans", {"day": 13, "packages": []}, S)
    r = ex("?as_of=13&deployment_id=d3"); check("S3-34", S34, "two d3 scans on day 13, [libz 1.0.5] then [] -> as_of=13 has no row of d3", rows(r) == [], r)
    # P2 (own probe, step repeated): the day-4 scan replayed under its key on day 13 changes no past day and gives its first answer
    timeline()
    k = "g3-p2-scan4"
    post("/deployments/d3/scans", {"day": 12, "packages": [W("libz", "1.0.0")]}, S, k)
    before = [ex("?as_of=12"), dp("d3", "?as_of=12")]
    first = call("POST", "/deployments/d3/scans", {"day": 12, "packages": [W("libz", "1.0.0")]}, S, k)
    post("/releases", {"ecosystem": "wren", "package": "zz", "version": "1.0.0", "day": 13}, F)
    again = call("POST", "/deployments/d3/scans", {"day": 12, "packages": [W("libz", "1.0.0")]}, S, k)
    after = [ex("?as_of=12"), dp("d3", "?as_of=12")]
    check("P2", "A response completed ... is repeated exactly (stage-1 keys) + as_of past unchanged",
          "keyed day-12 scan replayed after day 13: same answer, as_of=12 reads unchanged", first == again and before == after, [first, again, before, after])
    # S3-35 (T with one more scan on day 1, d2 [libz 1.0.0])
    timeline(extra_d2=True)
    ids = lambda r: [(x["deployment_id"], x["advisory_id"]) for x in rows(r) or []]
    r = ex("?as_of=3&deployment_id=d2"); check("S3-35", S35, "as_of=3&deployment_id=d2 -> only (d2,L9)", ids(r) == [("d2", "L9")], r)
    r = ex("?as_of=3&limit=1"); check("S3-35", S35, "as_of=3&limit=1 -> (d1,L9), has_more true", ids(r) == [("d1", "L9")] and r[1].get("has_more") is True, r)
    r = ex("?as_of=3&limit=1&after=d1/L9"); check("S3-35", S35, "as_of=3&limit=1&after=d1/L9 -> (d2,L9), has_more false", ids(r) == [("d2", "L9")] and r[1].get("has_more") is False, r)
    r = ex("?as_of=3&ecosystem=heron"); check("S3-35", S35, "as_of=3&ecosystem=heron -> []", rows(r) == [], r)
    r = ex("?as_of=3", T1); check("S3-35", S35, "tok-t1 as_of=3 -> only (d1,L9)", ids(r) == [("d1", "L9")], r)
    r = ex("?as_of=3&deployment_id=d2", T1); check("S3-35", S35, "tok-t1 as_of=3&deployment_id=d2 -> 404", r[0] == 404, r)
    # S3-28, fresh reset
    call("POST", "/_test/reset", G, O)
    r = ex("?as_of=0"); check("S3-28", S28, "fresh reset: as_of=0 -> 200 {exposures: [], has_more: false}", r == (200, {"exposures": [], "has_more": False}), r)
    r = ex("?as_of=1"); check("S3-28", S28, "fresh reset: as_of=1 -> 422", r[0] == 422, r)


def oversized(path, declared, tok):
    s = socket.create_connection(("127.0.0.1", port), timeout=10)
    t0 = time.perf_counter()
    s.sendall((f"POST {path} HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer {tok}\r\nIdempotency-Key: big-{time.time_ns()}\r\n"
               f"Content-Type: application/json\r\nContent-Length: {declared}\r\n\r\n").encode() + b'{"day": 1, ' )
    s.settimeout(8)
    try: first = s.recv(200).decode("latin-1").split("\r\n")[0]
    except socket.timeout: first = "no answer within 8 s"
    dt = time.perf_counter() - t0
    s.close()
    return first, dt


def part_b():
    SR = "§2 State survives a restart, and §13 (keys), for the past and the stage-3 records"
    timeline(kq="kq")
    kq_first = call("POST", "/releases", {"ecosystem": "wren", "package": "api", "version": "1.0.0", "day": 0,
                                          "requires": [{"package": "libz", "range": {"introduced": None, "fixed": "2.0.0"}}]}, F, "kq")
    # every other record kind under a key, on day 12 (none of them changes the as_of reads of T)
    kinds = [("rel-nr", "/releases", {"ecosystem": "heron", "package": "hz", "version": "1.0", "day": 12}, F),
             ("rel-plain", "/releases", {"package": "libp", "version": "1.0.0", "day": 12}, F),
             ("rel-dup", "/releases", {"ecosystem": "wren", "package": "libz", "version": "1.0.0", "day": 12}, F),
             ("rel-self", "/releases", {"ecosystem": "wren", "package": "app", "version": "1.0.0", "day": 12,
                                        "requires": [{"package": "app", "range": {"introduced": None, "fixed": None}}]}, F),
             ("adv", "/advisories", {"advisory_id": "H1", "ecosystem": "heron", "package": "hz", "ranges": [{"introduced": None, "fixed": "2.0"}],
                                     "severity": 50, "likelihood": 10, "day": 12}, F),
             ("scan", "/deployments/d4/scans", {"day": 12, "packages": [{"ecosystem": "heron", "package": "hz", "version": "1.0"}]}, S),
             ("expl", "/advisories/H1/exploited", {"day": 12}, F),
             ("chg", "/deployments/d4/changes", {"day": 12, "criticality": 4}, O),
             ("frz", "/freezes", {"deployment_id": "d3", "from": 20, "until": 25, "day": 12}, O),
             ("yank", "/yanks", {"ecosystem": "wren", "package": "libz", "version": "1.0.0", "day": 12}, F),
             ("tok", "/tokens", {"team_id": "t2", "token": "tok-t2b", "day": 12}, O),
             ("plan", "/plans", {"day": 12, "slots": 3}, O)]
    first = {k: call("POST", p, b, t, "kind-" + k) for k, p, b, t in kinds}
    for k in first: print("record", k, first[k][0], json.dumps(first[k][1])[:160])
    reads = {q: call("GET", q, tok=O) for q in READS}
    kill(); start()
    print("restarted service on the same data folder", flush=True)
    for k, p, b, t in kinds:
        g = call("POST", p, b, t, "kind-" + k); check("S3-37", SR, f"after hard kill: key of {k} ({first[k][0]}) repeats its first answer", g == first[k], [g, first[k]])
    diff = [q for q in READS if call("GET", q, tok=O) != reads[q]]
    check("S3-37", SR, f"after hard kill: all {len(READS)} reads (as_of 0..12 on the three reads, and the present) equal", not diff, diff)
    r = ex("?as_of=13"); check("S3-37", SR, "after hard kill: as_of=13 still 422", r[0] == 422, r)
    g = call("POST", "/releases", {"ecosystem": "wren", "package": "api", "version": "1.0.0", "day": 0,
                                   "requires": [{"package": "libz", "range": {"introduced": None, "fixed": "2.0.0"}}]}, F, "kq")
    check("S3-37", SR, "after hard kill: release under kq returns its 201 with requires", g == kq_first and g[0] == 201 and "requires" in g[1].get("release", {}), [g, kq_first])
    r = dp("d2", "", "tok-t2b"); r0 = dp("d2", "", T2)
    check("S3-37", SR, "after hard kill: the new team token works, the old one 401", r[0] == 200 and r0[0] == 401, [r, r0])
    # a plan obeys api's requirement: libz 2.1.0 closes L10 but breaks api 1.0.0's libz [-, 2.0.0) unless api moves to 1.1.0
    post("/releases", {"ecosystem": "wren", "package": "libz", "version": "2.1.0", "day": 13}, F)
    post("/advisories", {"advisory_id": "L10", "ecosystem": "wren", "package": "libz", "ranges": [{"introduced": None, "fixed": "2.0.0"}],
                         "severity": 90, "likelihood": 100, "day": 13}, F)
    post("/deployments/d3/scans", {"day": 13, "packages": [W("api", "1.0.0"), W("libz", "1.0.0")]}, S)
    pl = post("/plans", {"day": 13, "slots": 1}, O)
    ups = {(u["deployment_id"], u["package"]): u["version"] for u in (pl[1] or {}).get("plan", {}).get("upgrades", [])} if pl[0] == 201 else None
    ok = ups is not None and not (ups.get(("d3", "libz"), "1").startswith("2") and ups.get(("d3", "api")) != "1.1.0")
    check("S3-37", SR, "after hard kill: plan day 13 slots 1 does not move d3 libz to 2.x while api stays 1.0.0", ok, pl)
    pl2 = post("/plans", {"day": 14, "slots": 2}, O)
    ups2 = {(u["deployment_id"], u["package"]): u["version"] for u in (pl2[1] or {}).get("plan", {}).get("upgrades", [])} if pl2[0] == 201 else None
    ok2 = ups2 is not None and not (ups2.get(("d3", "libz"), "1").startswith("2") and ups2.get(("d3", "api")) != "1.1.0")
    check("S3-37", SR, "after hard kill: plan day 14 slots 2 keeps api's requirement on d3", ok2, pl2)
    print("plan13", json.dumps(pl)[:300]); print("plan14", json.dumps(pl2)[:300])
    # export, reset, import -> 204 and the same answers again
    reads2 = {q: call("GET", q, tok=O) for q in READS}
    exp = urllib.request.urlopen(urllib.request.Request(B + "/_test/export", headers={"Authorization": "Bearer " + O}), timeout=30).read()
    call("POST", "/_test/reset", G, O)
    r = call("POST", "/_test/import", raw=exp, tok=O, timeout=60); check("S3-37", SR, "export, reset, import -> 204", r[0] == 204, r)
    diff = [q for q in READS if call("GET", q, tok=O) != reads2[q]]
    check("S3-37", SR, f"after export/reset/import: all {len(READS)} reads equal", not diff, diff)
    # standing check 1: input declared larger than the limit is refused within seconds, the rest never sent
    for path, declared, tok in (("/releases", 50_000_000, F), ("/deployments/d1/scans", 3_000_000, S), ("/_test/import", 600_000_000, O)):
        line, dt = oversized(path, declared, tok)
        check("standing-1", "input declared larger than a stated limit is refused within seconds",
              f"POST {path} Content-Length {declared}, 11 bytes sent: '{line}' after {dt:.2f} s", " 422 " in line and dt < 5, [line, dt])   # DECISIONS.md: 422 validation_failed at once (the text names no 413)
    r = call("GET", "/health"); check("standing-1", "service still answers after the refused bodies", "GET /health 200", r[0] == 200, r)


def other(stage, fill):
    """Start the finished stage-1 or stage-2 service of the same clone (own port, fresh data), let fill(base)
    build records there, return (fill's result, its export). Stopped by its own handle."""
    p2 = port + 1
    base = f"http://127.0.0.1:{p2}"
    q = subprocess.Popen([sys.executable, "-m", "app"], cwd=os.path.join(os.path.dirname(src), stage),
                         env={**os.environ, "PORT": str(p2), "DATA_DIR": tempfile.mkdtemp(prefix="rev-g3o-")},
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(150):
            try:
                if call("GET", "/health", timeout=1, base=base)[0] == 200: break
            except Exception:                    # noqa: BLE001
                pass
            time.sleep(0.2)
        made = fill(base)
        doc = urllib.request.urlopen(urllib.request.Request(base + "/_test/export", headers={"Authorization": "Bearer " + O}), timeout=30).read()
        return made, doc
    finally:
        q.kill(); q.wait(10); print("stopped", stage, "service pid", q.pid, flush=True)


H1 = {"deployment_id": "d1", "advisory_id": "H1", "ecosystem": "heron", "package": "libz", "version": "1.9", "via": ["libz"],
      "opened_day": 5, "fix_by": 35, "exploited": False, "overdue": False}
S38 = ("POST /_test/import also accepts a document exported by the stage-2 service. Its releases require nothing, every package keeps "
       "its ecosystem, and the quarter continues from where the export left it. A response completed before the export is repeated exactly as it was.")
S39 = "After such an import, as_of must also be at least the highest day the document records; earlier is 422 validation_failed."
KR = {"ecosystem": "heron", "package": "libz", "version": "2.0", "day": 0}


def fill2(b):
    c = lambda m, p, body, tok, key=None: call(m, p, body, tok, key or f"s2-{time.time_ns()}", base=b)
    assert c("POST", "/_test/reset", G, O)[0] in (200, 204)
    assert c("POST", "/releases", {"ecosystem": "heron", "package": "libz", "version": "1.9", "day": 0}, F)[0] == 201
    first = {"kr": c("POST", "/releases", KR, F, "kr")}
    c("POST", "/deployments/d1/scans", {"day": 3, "packages": [{"ecosystem": "heron", "package": "libz", "version": "1.9"}]}, S)
    c("POST", "/advisories", {"advisory_id": "H1", "ecosystem": "heron", "package": "libz", "ranges": [{"introduced": None, "fixed": "2.0"}],
                              "severity": 75, "likelihood": 120, "day": 5}, F)
    first["kp"] = c("POST", "/plans", {"day": 9, "slots": 1}, O, "kp")
    print("stage-2 answers", json.dumps(first)[:400])
    return first


def import2():
    first, doc = other("stage-2", fill2)
    call("POST", "/_test/reset", G, O)
    r = call("POST", "/_test/import", raw=doc, tok=O, timeout=60)
    return first, doc, r


def floor_ok(tag, want):
    """as_of 8 and 0 -> 422 on the three reads, 9 -> 200 (want=True); returns (ok, seen)."""
    seen = {d: [call("GET", p + f"?as_of={d}", tok=O)[0] for p in ("/exposures", "/summary", "/deployments/d1")] for d in (0, 8, 9)}
    return seen == {0: [422] * 3, 8: [422] * 3, 9: [200] * 3}, seen


def part_c():
    # S3-38
    first, doc, r = import2()
    check("S3-38", S38, "stage-2 export imports -> 204", r[0] == 204, r)
    r = ex(""); check("S3-38", S38, "GET /exposures -> exactly (d1,H1) heron 1.9 via [libz] opened 5 fix_by 35", r == (200, {"exposures": [H1], "has_more": False}), r)
    r = sm(""); check("S3-38", S38, "summary {day 9, 1 open, risk 225}", r == (200, {"day": 9, "open_exposures": 1, "overdue": 0, "exploited_open": 0, "risk": 225}), r)
    r = call("POST", "/releases", KR, F, "kr")
    check("S3-38", S38, "kr with the same body repeats the stage-2 answer exactly, without requires", r == tuple(first["kr"]) and r[0] == 201 and "requires" not in r[1]["release"], [r, first["kr"]])
    r = call("POST", "/plans", {"day": 9, "slots": 1}, O, "kp"); check("S3-38", S38, "kp repeats the stage-2 plan exactly", r == tuple(first["kp"]), [r, first["kp"]])
    r = post("/releases", {"ecosystem": "heron", "package": "libz", "version": "2.0.0", "day": 9}, F)
    check("S3-38", S38, "heron libz 2.0.0 -> 409 already_released (same version as 2.0)", r[0] == 409 and code(r) == "already_released", r)
    r = post("/plans", {"day": 9, "slots": 1}, O); check("S3-38", S38, "a plan for day 9 -> 409 already_planned", r[0] == 409 and code(r) == "already_planned", r)
    r = post("/releases", {"ecosystem": "heron", "package": "zz", "version": "1.0", "day": 8}, F); check("S3-38", S38, "a release on day 8 -> 409 stale_time", r[0] == 409 and code(r) == "stale_time", r)
    r = dp("d1", ""); check("S3-38", S38, "d1 keeps heron libz 1.9, last_scan_day 3", r[0] == 200 and r[1].get("packages") == [{"ecosystem": "heron", "package": "libz", "version": "1.9"}] and r[1].get("last_scan_day") == 3, r)
    # S3-39
    ok, seen = floor_ok("S3-39", True); check("S3-39", S39, "as_of 0 and 8 -> 422 on /exposures, /summary, /deployments/d1; 9 -> 200", ok, seen)
    r = call("GET", "/exposures?as_of=8", tok=O); check("S3-39", S39, "the 422 is validation_failed", code(r) == "validation_failed", r)
    r = post("/releases", {"ecosystem": "heron", "package": "app", "version": "1.0", "day": 9}, F)
    check("S3-38", S38, "a new release heron app 1.0 on day 9 -> 201 with requires []", r[0] == 201 and r[1]["release"].get("requires") == [], r)
    post("/releases", {"ecosystem": "heron", "package": "app", "version": "1.1", "day": 11}, F)
    r = ex("?as_of=10"); s = sm("?as_of=10")
    check("S3-39", S39, "after a release on day 11: as_of=10 -> (d1,H1), summary day 10 risk 225", rows(r) == [H1] and s[1] == {"day": 10, "open_exposures": 1, "overdue": 0, "exploited_open": 0, "risk": 225}, [r, s])
    got = [ex(f"?as_of={d}")[0] for d in (11, 8, 12)]; check("S3-39", S39, "as_of 11 -> 200, 8 -> 422, 12 -> 422", got == [200, 422, 422], got)
    # P3 (own probe, interrupted): the floor survives a hard kill
    kill(); start()
    ok, seen = floor_ok("P3", True); check("P3", S39 + " + §2 state survives a restart", "after a stage-2 import and a hard kill: as_of 0/8 -> 422, 9 -> 200", ok, seen)
    # P4 (own probe, unusual order): stage-3 export of the imported quarter, reset, import again: the floor is still 9
    exp = urllib.request.urlopen(urllib.request.Request(B + "/_test/export", headers={"Authorization": "Bearer " + O}), timeout=30).read()
    call("POST", "/_test/reset", G, O); r = call("POST", "/_test/import", raw=exp, tok=O, timeout=60)
    ok, seen = floor_ok("P4", True); check("P4", S39, "stage-2 import, then a stage-3 export/reset/import round trip: floor still 9 (conservative reading)", r[0] == 204 and ok, [r, seen])
    # P5 (own probe): a reset after the import starts a fresh quarter, as_of 0 -> 200
    call("POST", "/_test/reset", G, O); r = ex("?as_of=0")
    check("P5", S28, "reset after a stage-2 import: as_of=0 -> 200 [] (the floor goes with the quarter)", r == (200, {"exposures": [], "has_more": False}), r)
    # S3-40: a stage-1 export
    FF = {"teams": G["teams"], "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]},
                                               {"deployment_id": "d2", "team_id": "t2", "criticality": 5, "windows": EVERY}],
          "feed_token": F, "scanner_token": S, "ops_token": O}
    R1 = {"package": "libz", "version": "1.0.0", "day": 0}
    def fill1(b):
        c = lambda m, p, body, tok, key=None: call(m, p, body, tok, key or f"s1-{time.time_ns()}", base=b)
        assert c("POST", "/_test/reset", FF, O)[0] in (200, 204)
        first = {"r1": c("POST", "/releases", R1, F, "r1")}
        c("POST", "/releases", {"package": "libz", "version": "1.2.0", "day": 0}, F)
        c("POST", "/advisories", {"advisory_id": "A1", "package": "libz", "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}], "severity": 75, "likelihood": 120, "day": 0}, F)
        c("POST", "/deployments/d1/scans", {"day": 2, "packages": [{"package": "libz", "version": "1.0.0"}]}, S)
        first["p1"] = c("POST", "/plans", {"day": 3, "slots": 5}, O, "p1")
        print("stage-1 answers", json.dumps(first)[:400])
        return first
    S40 = "Stage 2 Upgrades still holds: a stage-1 export imports"
    first1, doc1 = other("stage-1", fill1)
    r = call("POST", "/_test/import", raw=doc1, tok=O, timeout=60); check("S3-40", S40, "stage-1 export imports -> 204", r[0] == 204, r)
    r = ex(""); e = (rows(r) or [{}])[0]
    check("S3-40", S40, "the exposure carries ecosystem plain and via [libz]", e.get("ecosystem") == "plain" and e.get("via") == ["libz"], r)
    r = call("POST", "/releases", R1, F, "r1"); check("S3-40", S40, "key r1 repeats its stage-1 answer exactly", r == tuple(first1["r1"]), [r, first1["r1"]])
    r = call("POST", "/plans", {"day": 3, "slots": 5}, O, "p1"); check("S3-40", S40, "key p1 repeats its stage-1 plan exactly", r == tuple(first1["p1"]), [r, first1["p1"]])
    r = post("/releases", {"package": "libq", "version": "1.0.0", "day": 3}, F)
    check("S3-40", S40, "a new release shows requires []", r[0] == 201 and r[1]["release"].get("requires") == [], r)
    got = [ex(f"?as_of={d}")[0] for d in (2, 3)]
    check("S3-40", S40 + " (floor after a stage-1 import: DECISIONS, Lead)", "as_of 2 -> 422, 3 -> 200", got == [422, 200], got)


def part_d():
    S41 = "§2 Concurrent requests: up to 50 in flight, with as_of and requires"
    timeline()
    want = {"/exposures?as_of=3": ex("?as_of=3"), "/summary?as_of=10": sm("?as_of=10"), "/deployments/d1?as_of=5": call("GET", "/deployments/d1?as_of=5", tok=O)}
    jobs = [("GET", q, None) for q in want for _ in range(14)] + [("POST", f"/deployments/d{2 + i % 3}/scans", {"day": 12, "packages": [W("libz", "1.0.5")]}) for i in range(8)]
    res = [None] * len(jobs); gate = threading.Barrier(len(jobs))
    def run(i, j):
        gate.wait(); t0 = time.perf_counter()
        r = call(j[0], j[1], j[2], S if j[0] == "POST" else O, f"burst-{i}" if j[0] == "POST" else None)
        res[i] = (j, r, time.perf_counter() - t0)
    ts = [threading.Thread(target=run, args=(i, j)) for i, j in enumerate(jobs)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    bad = [(j[1], r[0]) for j, r, _ in res if j[0] == "GET" and r != want[j[1]]] + [(j[1], r[0]) for j, r, _ in res if j[0] == "POST" and r[0] not in (200, 201)]
    slow = max(dt for _, _, dt in res)
    check("S3-41", S41, f"50 at once (42 as_of reads, 8 day-12 scans): every read equals its single answer, scans accepted; slowest {slow:.3f} s < 1 s", not bad and slow < 1, [bad, slow])
    jobs = [{"ecosystem": "wren", "package": "api", "version": "3.0.0", "day": 12, **({"requires": [{"package": "libz", "range": {"introduced": None, "fixed": None}}]} if i < 10 else {})} for i in range(20)]
    res = [None] * 20; gate = threading.Barrier(20)
    def rel(i, b):
        gate.wait(); res[i] = call("POST", "/releases", b, F, f"api3-{i}")
    ts = [threading.Thread(target=rel, args=(i, b)) for i, b in enumerate(jobs)]; [t.start() for t in ts]; [t.join(30) for t in ts]
    won = [r for r in res if r and r[0] == 201]; lost = [r for r in res if r and r[0] == 409 and code(r) == "already_released"]
    check("S3-41", S41, f"20 releases of api 3.0.0 at once (10 with requires libz, 10 without): {len(won)} x 201, {len(lost)} x 409 already_released", len(won) == 1 and len(lost) == 19, res)
    post("/deployments/d4/scans", {"day": 12, "packages": [W("api", "3.0.0"), W("libz", "1.0.0")]}, S)
    r = ex("?deployment_id=d4"); v = (rows(r) or [{}])[0].get("via")
    need = ["api"] if won and won[0][1]["release"].get("requires") else ["libz"]
    check("S3-41", S41, f"via of (d4,L9) under api 3.0.0 is {need}, agreeing with the record of the 201 (requires {won[0][1]['release'].get('requires') if won else None})", v == need, [r, won])


def part_e():
    """S3-42 dashboard: the stage-2 dashboard opens on the stage-3 service and lists the exposures (Chromium, 1280 and 390 wide)."""
    from playwright.sync_api import sync_playwright
    S42 = "The stage-1 and stage-2 requirements continue to apply: the stage-2 dashboard still opens and lists the exposures"
    timeline(extra_d2=True)
    post("/deployments/d3/scans", {"day": 12, "packages": [W("api", "1.0.0"), W("libz", "1.0.5")]}, S)
    api = rows(ex("?limit=500"))
    shots = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shots")
    os.makedirs(shots, exist_ok=True)
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        try:
            for w, h in ((1280, 800), (390, 844)):
                pg = br.new_page(viewport={"width": w, "height": h})
                pg.goto(B + "/dashboard", timeout=10000)
                pg.fill("#token", O); pg.click("[data-testid=dashboard-open]")
                pg.wait_for_function("document.querySelector('#note').textContent.indexOf('Showing day') >= 0", timeout=10000)
                text = pg.inner_text("body")
                listed = [e for e in api if e["deployment_id"] in text and e["advisory_id"] in text]
                sideways = pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth")
                tall = pg.evaluate("document.documentElement.scrollHeight")
                pg.screenshot(path=os.path.join(shots, f"dashboard-{w}.png"), full_page=True)
                check("S3-42", S42, f"{w} px: dashboard opens with the ops token, shows day 12 and all {len(api)} exposures of GET /exposures; no sideways scroll; page {tall} px tall",
                      "Showing day 12" in text and len(listed) == len(api) and len(api) > 0 and not sideways, [text[:500], sideways])
                vias = [e for e in api if e["deployment_id"] == "d3"]
                print(w, "px page text:", json.dumps(text[:700]))
                pg.close()
        finally:
            br.close()


watch = threading.Timer(270, lambda: (print("DEADLINE", flush=True), proc and proc.kill())); watch.daemon = True; watch.start()
start()
try:
    {"A": part_a, "B": part_b, "C": part_c, "D": part_d, "E": part_e}[part]()
finally:
    kill()
print("FAILS", fails)
