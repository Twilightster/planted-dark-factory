"""Reviewer early audit of stage 3 group 1 (Requirements, Top-level packages) against the service from source.
Usage: python s3_g1_probe.py <stage-3 folder> <port>
Starts `python -m app` (Popen, real PID) with a fresh DATA_DIR, resets before each scenario, hard-kills it once for the
restart probe, starts it again on the same folder, and stops it by PID at the end. Each check names its RULES row / C item.
"""
import json, os, socket, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error
src, port = sys.argv[1], int(sys.argv[2])
B = f"http://127.0.0.1:{port}"
DATA = tempfile.mkdtemp(prefix="rev-s3-g1-")
P = [None]
fails = []
N = [0]


def start():
    env = {**os.environ, "PORT": str(port), "DATA_DIR": DATA, "HOST": "127.0.0.1"}; env.pop("PLAN_POLICY", None)
    P[0] = subprocess.Popen([sys.executable, "-m", "app"], cwd=src, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(200):
        try:
            urllib.request.urlopen(B + "/health", timeout=1); print("started pid", P[0].pid, flush=True); return
        except Exception: time.sleep(0.05)
    raise SystemExit("service did not start")


def stop(hard=False):
    P[0].kill(); P[0].wait(10); print(("hard-killed" if hard else "stopped") + " pid", P[0].pid, flush=True)


def call(m, p, body=None, tok=None, k=None):
    h = {"Content-Type": "application/json"}
    if tok: h["Authorization"] = "Bearer " + tok
    if m == "POST":
        N[0] += 1; h["Idempotency-Key"] = k or f"k{N[0]}"
    r = urllib.request.Request(B + p, method=m, headers=h, data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(r, timeout=5) as x: return x.status, json.loads(x.read() or b"null")
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"null")


def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name, "" if ok else str(info)[:400], flush=True)
    if not ok: fails.append(name)


def R(i=None, f=None): return {"introduced": i, "fixed": f}


OMIT = object()


def rel(pkg, ver, req=OMIT, eco="wren", day=0, tok="F", k=None):
    b = {"ecosystem": eco, "package": pkg, "version": ver, "day": day}
    if req is not OMIT: b["requires"] = req
    return call("POST", "/releases", b, tok, k)


def need(pkg, i=None, f=None): return {"package": pkg, "range": R(i, f)}


def adv(aid, pkg, i=None, f=None, eco="wren", day=0):
    return call("POST", "/advisories", {"ecosystem": eco, "package": pkg, "advisory_id": aid, "ranges": [R(i, f)],
                                         "severity": 75, "likelihood": 120, "day": day}, "F")


def scan(d, day, items):
    return call("POST", f"/deployments/{d}/scans", {"day": day, "packages": [
        {"ecosystem": e, "package": p, "version": v} for e, p, v in items]}, "S")


def via(d, aid, tok="O", q=""):
    st, b = call("GET", f"/exposures?limit=500{q}", tok=tok)
    rows = [r for r in (b or {}).get("exposures", []) if r["deployment_id"] == d and r["advisory_id"] == aid]
    return rows[0].get("via", "(missing)") if rows else None, rows[0] if rows else None


W = [0, 1, 2, 3, 4, 5, 6]
RESET = {"teams": [{"team_id": "t1", "token": "T1"}, {"team_id": "t2", "token": "T2"}],
         "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": W},
                         {"deployment_id": "d2", "team_id": "t2", "criticality": 2, "windows": W},
                         {"deployment_id": "d3", "team_id": "t1", "criticality": 1, "windows": W}],
         "feed_token": "F", "scanner_token": "S", "ops_token": "O"}


def reset(): assert call("POST", "/_test/reset", RESET)[0] in (200, 204)


def ok(r, code=201): return r[0] == code


start()
try:
    # S3-01 / C1
    reset()
    body = {"ecosystem": "wren", "package": "app", "version": "2.1.0", "day": 3,
            "requires": [{"package": "libz", "range": {"introduced": "1.2.0", "fixed": "2.0.0"}}]}
    a = call("POST", "/releases", body, "F", "s301"); b2 = call("POST", "/releases", body, "F", "s301")
    check("S3-01 example release -> 201 with requires as sent; replay identical",
          a[0] == 201 and a[1] == {"release": body} and b2 == a, (a, b2))
    # S3-02 / C1 boundary
    reset()
    ten = [need(f"p{i:02d}") for i in range(1, 11)]; eleven = [need(f"p{i:02d}") for i in range(1, 12)]
    a = rel("app", "1.0.0", ten)
    check("S3-02 10 entries -> 201, all ten shown", a[0] == 201 and a[1]["release"]["requires"] == ten, a)
    b = rel("app", "1.0.1", eleven, day=7)
    check("S3-02 11 entries on day 7 -> 422 validation_failed", b[0] == 422 and b[1]["error"]["code"] == "validation_failed", b)
    c = rel("app", "1.0.1", ten, day=1)
    check("S3-02 after the 422: app 1.0.1 with 10 on day 1 -> 201 (nothing released, day did not rise to 7)", c[0] == 201, c)
    # S3-03
    reset()
    a = call("POST", "/releases", {"package": "libz", "version": "1.0.0", "day": 0}, "F")
    check("S3-03 no requires -> record requires []", a[0] == 201 and a[1] == {"release": {"ecosystem": "plain", "package": "libz", "version": "1.0.0", "day": 0, "requires": []}}, a)
    a = rel("libz", "2.0", [], eco="heron")
    check("S3-03 heron requires [] -> 201 requires []", a[0] == 201 and a[1]["release"]["requires"] == [], a)
    # S3-04 / C1 shapes
    reset()
    bad = [None, {}, "libz", 7, ["libz"], [7], [None], [[]], [{"range": R()}], [{"package": "libz"}],
           [{"package": "libz", "range": R(), "note": "x"}], [{"package": "libz", "range": R(), "ecosystem": "wren"}],
           [{"package": "Libz", "range": R()}], [{"package": "", "range": R()}], [{"package": 7, "range": R()}],
           [{"package": None, "range": R()}], [{"package": "a" * 65, "range": R()}], [{"package": "libz", "range": None}],
           [{"package": "libz", "range": []}], [{"package": "libz", "range": "1.0.0"}],
           [{"package": "libz", "range": {"introduced": None}}], [{"package": "libz", "range": {"introduced": None, "fixed": None, "x": 1}}],
           [{"package": "libz", "range": {"introduced": 1, "fixed": None}}], [{"package": "libz", "range": {"introduced": "2.0.0", "fixed": "1.0.0"}}],
           [{"package": "libz", "range": {"introduced": "1.0.0", "fixed": "1.0.0+b"}}], [{"package": "libz", "range": {"introduced": "01.0.0", "fixed": None}}]]
    got = [(i, rel("app", "1.0.0", x)) for i, x in enumerate(bad)]
    wrong = [(i, bad[i], r[0]) for i, r in got if not (r[0] == 422 and r[1]["error"]["code"] == "validation_failed")]
    check(f"S3-04/C1/C2 {len(bad)} bad requires shapes (incl. ecosystem field, wren 1.0.0 = 1.0.0+b) -> each 422", not wrong, wrong)
    check("S3-04 nothing released after the 422s: app 1.0.0 then -> 201", rel("app", "1.0.0")[0] == 201)
    # S3-05 / C2
    reset()
    cases = [("1.0", [need("libz", "2.0rc1", "2.0")], 201), ("1.1", [need("libz", "2.0", "2.0.0")], 422),
             ("1.2", [need("libz", "2.0.post1", "2.0")], 422), ("1.3", [need("libz", "1.4.0-rc.1")], 422),
             ("1.4", [need("libz")], 201), ("1.5", [need("libz", "1.0", "2.0.0.0")], 201)]
    res = [(v, rel("app", v, rq, eco="heron")) for v, rq, _ in cases]
    wrong = [(v, r[0]) for (v, r), (_, _, want) in zip(res, cases) if r[0] != want]
    check("S3-05 heron ranges in heron order (2.0rc1<2.0 ok; 2.0/2.0.0, post1/2.0, wren text -> 422)", not wrong, wrong)
    check("S3-05 bounds shown as sent (1.0, 2.0.0.0)", res[5][1][0] == 201 and res[5][1][1]["release"]["requires"][0]["range"] == R("1.0", "2.0.0.0"), res[5])
    check("S3-05 plain release with bound 2.0 -> 422", rel("app", "1.0.0", [need("libz", "2.0")], eco="plain")[0] == 422)
    a = rel("app", "1.0-1", [need("libz", "1:0.1", "2.0~rc1")], eco="crane")
    check("C2 crane range 1:0.1 .. 2.0~rc1 -> 422 (epoch 1 is newer than 2.0~rc1)", a[0] == 422, a)
    a = rel("app", "1.1-1", [need("libz", "2.0~rc1", "2.0")], eco="crane")
    check("C2 crane range 2.0~rc1 .. 2.0 -> 201", a[0] == 201, a)
    # S3-06 / S3-07 / C3
    reset()
    check("S3-06 requiring its own package -> 422", rel("app", "1.0.0", [need("app")])[0] == 422)
    check("S3-07 same package twice -> 422", rel("app", "1.0.0", [need("libz", None, "2.0.0"), need("libz", "2.0.0")])[0] == 422)
    a = rel("app", "1.0.0", [need("zz"), need("libz2"), need("libz")])
    check("S3-07 three different -> 201; reading 2: shown in the order sent (zz, libz2, libz)",
          a[0] == 201 and [x["package"] for x in a[1]["release"]["requires"]] == ["zz", "libz2", "libz"], a)
    # S3-08 / C4
    reset()
    a = rel("app", "1.0.0", [need("ghost", "1.0.0")]); s = scan("d1", 0, [("wren", "app", "1.0.0")])
    d = call("GET", "/deployments/d1", tok="O")
    check("S3-08 ghost not released -> 201; scan 200; deployment shows app only",
          a[0] == 201 and s[0] == 200 and [p["package"] for p in d[1]["deployment"]["packages"]] == ["app"], (a, s, d))
    # S3-09 check order
    reset()
    check("S3-09 bad requires with team token -> 403", rel("app", "1.0.0", 7, tok="T1")[0] == 403)
    rel("api", "1.0.0"); rel("libz", "1.0.0")
    check("S3-09 bad requires for an already released version -> 422", rel("api", "1.0.0", 7)[0] == 422)
    a = rel("api", "1.0.0", [need("libz")])
    check("S3-09 api 1.0.0 again with requires -> 409 already_released", a[0] == 409 and a[1]["error"]["code"] == "already_released", a)
    adv("L1", "libz", None, "2.0.0"); scan("d1", 0, [("wren", "api", "1.0.0"), ("wren", "libz", "1.0.0")])
    check("S3-09 the first record stands: (d1,L1) via [libz]", via("d1", "L1")[0] == ["libz"], via("d1", "L1"))
    scan("d1", 2, [("wren", "api", "1.0.0"), ("wren", "libz", "1.0.0")])
    a = rel("x", "1.0.0", [need("libz")], day=1)
    check("S3-09 release with requires on a stale day -> 409 stale_time", a[0] == 409 and a[1]["error"]["code"] == "stale_time", a)
    # S3-10 / C7
    reset()
    rel("api", "1.0", [need("libz", None, "2.0")], eco="heron"); rel("api", "2.0", eco="heron"); rel("libz", "1.9", eco="heron")
    adv("H1", "libz", None, "2.0", eco="heron")
    scan("d1", 0, [("heron", "api", "1.0.0"), ("heron", "libz", "1.9")])
    v1 = via("d1", "H1")[0]
    scan("d1", 1, [("heron", "api", "2.0"), ("heron", "libz", "1.9")])
    v2 = via("d1", "H1")[0]
    check("S3-10 api 1.0.0 (= 1.0) requires libz -> via [api]; api 2.0 requires nothing -> via [libz]", v1 == ["api"] and v2 == ["libz"], (v1, v2))
    sc = scan("d1", 2, [("heron", "api", "3.0"), ("heron", "libz", "1.9")])
    check("C7 a scan of an unreleased api 3.0 -> 409 unknown_release (stage-1 rule), via stays [libz]",
          sc[0] == 409 and sc[1]["error"]["code"] == "unknown_release" and via("d1", "H1")[0] == ["libz"], (sc, via("d1", "H1")))
    # S3-11 / C8
    reset()
    rel("api", "1.0.0", [need("libz", None, "2.0.0")]); rel("worker", "1.0.0", [need("libz", None, "2.0.0")]); rel("libz", "1.4.0")
    adv("A1", "libz", None, "1.5.0"); adv("A2", "api", None, "2.0.0")
    scan("d1", 0, [("wren", "libz", "1.4.0"), ("wren", "api", "1.0.0"), ("wren", "worker", "1.0.0")])
    v, row = via("d1", "A1")
    check("S3-11 spec example: (d1,A1) via [api, worker], version 1.4.0, ecosystem wren",
          v == ["api", "worker"] and row["version"] == "1.4.0" and row["ecosystem"] == "wren", row)
    check("S3-11 advisory on top-level api -> via [api]", via("d1", "A2")[0] == ["api"], via("d1", "A2"))
    # S3-12 / C9 diamond
    reset()
    rel("app", "1.0.0", [need("mid"), need("libz")]); rel("mid", "1.0.0", [need("libz")]); rel("libz", "1.0.0")
    adv("L1", "libz", None, "2.0.0"); adv("M1", "mid", None, "2.0.0"); adv("P1", "app", None, "2.0.0")
    scan("d1", 0, [("wren", "app", "1.0.0"), ("wren", "mid", "1.0.0"), ("wren", "libz", "1.0.0")])
    got = [via("d1", x)[0] for x in ("L1", "M1", "P1")]
    check("S3-12 diamond: L1, M1, P1 each via [app] (named once, mid not named)", got == [["app"]] * 3, got)
    # S3-13
    reset()
    rel("app", "1.0.0", [need("mid")]); rel("mid", "1.0.0", [need("libz")]); rel("libz", "1.0.0")
    rel("api", "1.0.0", [need("libz", "2.0.0")]); adv("L1", "libz", None, "2.0.0")
    scan("d1", 0, [("wren", "app", "1.0.0"), ("wren", "libz", "1.0.0")])
    scan("d2", 0, [("wren", "api", "1.0.0"), ("wren", "libz", "1.0.0")])
    check("S3-13 mid not run -> (d1,L1) via [libz]; non-holding requirement counts -> (d2,L1) via [api]",
          via("d1", "L1")[0] == ["libz"] and via("d2", "L1")[0] == ["api"], (via("d1", "L1"), via("d2", "L1")))
    # S3-14 cycle
    reset()
    rel("aa", "1.0.0", [need("bb")]); rel("bb", "1.0.0", [need("aa")]); rel("cc", "1.0.0", [need("aa")])
    adv("C1", "aa", None, "2.0.0")
    scan("d1", 0, [("wren", "aa", "1.0.0"), ("wren", "bb", "1.0.0")])
    scan("d2", 0, [("wren", "aa", "1.0.0"), ("wren", "bb", "1.0.0"), ("wren", "cc", "1.0.0")])
    check("S3-14 cycle aa<->bb -> via []; with cc -> via [cc]", via("d1", "C1")[0] == [] and via("d2", "C1")[0] == ["cc"],
          (via("d1", "C1"), via("d2", "C1")))
    # S3-15 package order
    reset()
    for n in ("b", "ab", "a-b", "a", "B", "a10", "a9"): rel(n, "1.0.0", [need("libz")])
    rel("libz", "1.0.0"); adv("L1", "libz", None, "2.0.0")
    scan("d1", 0, [("wren", n, "1.0.0") for n in ("b", "ab", "a-b", "a", "a10", "a9")] + [("wren", "libz", "1.0.0")])
    check("S3-15 via in string order: a, a-b, a10, a9, ab, b", via("d1", "L1")[0] == ["a", "a-b", "a10", "a9", "ab", "b"], via("d1", "L1"))
    # S3-16 ecosystems
    reset()
    rel("api", "1.0.0", [need("libz")]); rel("libz", "1.0.0"); rel("libz", "1.9", eco="heron")
    adv("L1", "libz", None, "2.0.0"); adv("H1", "libz", None, "2.0", eco="heron")
    scan("d1", 0, [("wren", "api", "1.0.0"), ("wren", "libz", "1.0.0"), ("heron", "libz", "1.9")])
    check("S3-16 wren api->libz: (d1,L1) via [api]; heron libz top-level: (d1,H1) via [libz]",
          via("d1", "L1")[0] == ["api"] and via("d1", "H1")[0] == ["libz"], (via("d1", "L1"), via("d1", "H1")))
    # S3-17 same exposure, via changes; S3-18 via everywhere
    reset()
    rel("api", "1.0.0", [need("libz")]); rel("api", "1.1.0"); rel("libz", "1.0.0"); rel("libz", "1.0.5")
    adv("L9", "libz", None, "1.1.0", day=2)
    scan("d1", 2, [("wren", "api", "1.0.0"), ("wren", "libz", "1.0.0")])
    _, r1 = via("d1", "L9")
    scan("d1", 4, [("wren", "api", "1.1.0"), ("wren", "libz", "1.0.5")])
    _, r2 = via("d1", "L9")
    check("S3-17 after the day-4 scan: version 1.0.5, via [libz], opened_day 2 and fix_by unchanged",
          r1 and r2 and r1["via"] == ["api"] and r2["via"] == ["libz"] and r2["version"] == "1.0.5"
          and r2["opened_day"] == r1["opened_day"] == 2 and r2["fix_by"] == r1["fix_by"], (r1, r2))
    rel("libz", "1.0.0", eco="plain", day=4); adv("P9", "libz", None, "1.1.0", eco="plain", day=4)
    scan("d3", 4, [("plain", "libz", "1.0.0")])
    vs = [via("d3", "P9", q=q)[0] for q in ("", "&deployment_id=d3", "&ecosystem=plain")] + [via("d3", "P9", tok="T1")[0]]
    st, one = call("GET", "/exposures?limit=1&deployment_id=d3", tok="O")
    check("S3-18 via [libz] on plain, with deployment_id, ecosystem, team token, limit=1",
          vs == [["libz"]] * 4 and one["exposures"][0].get("via") == ["libz"], (vs, one))
    # own probe 1: the requiring package leaves the deployment, then comes back at a version that requires nothing
    reset()
    rel("libz", "1.0.0"); rel("api", "1.0.0", [need("libz")]); rel("api", "1.1.0"); adv("L1", "libz", None, "2.0.0")
    seq = []
    for day, items in [(0, [("wren", "api", "1.0.0"), ("wren", "libz", "1.0.0")]), (1, [("wren", "libz", "1.0.0")]),
                       (2, [("wren", "api", "1.0.0"), ("wren", "libz", "1.0.0")]), (3, [("wren", "api", "1.1.0"), ("wren", "libz", "1.0.0")])]:
        st = scan("d1", day, items)[0]; v, row = via("d1", "L1"); seq.append((st, v, row and row["opened_day"]))
    check("OWN1 api in / out / in / moved to 1.1.0: via [api], [libz], [api], [libz]; the same exposure throughout (opened_day 0)",
          seq == [(200, ["api"], 0), (200, ["libz"], 0), (200, ["api"], 0), (200, ["libz"], 0)], seq)
    # own probe 2: 20 parallel releases of one version with requires, 20 different keys; and 10 same key
    reset()
    res = [None] * 20
    def go(i): res[i] = rel("race", "1.0.0", [need(f"q{i % 3}")], k=f"race-{i}")
    th = [threading.Thread(target=go, args=(i,)) for i in range(20)]; [t.start() for t in th]; [t.join() for t in th]
    codes = sorted(r[0] for r in res)
    check("OWN2 20 parallel releases of race 1.0.0 (different keys) -> one 201, nineteen 409", codes == [201] + [409] * 19, codes)
    res = [None] * 10
    def go2(i): res[i] = rel("race2", "1.0.0", [need("q")], k="same")
    th = [threading.Thread(target=go2, args=(i,)) for i in range(10)]; [t.start() for t in th]; [t.join() for t in th]
    check("OWN2 10 parallel same key and body -> 10 identical 201", all(r == res[0] for r in res) and res[0][0] == 201, [r[0] for r in res])
    # own probe 3: over-limit declared body on /releases, nothing sent
    s = socket.create_connection(("127.0.0.1", port), timeout=5)
    s.sendall(f"POST /releases HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nAuthorization: Bearer F\r\nIdempotency-Key: big\r\nContent-Length: {3 * 1024 * 1024 + 1}\r\n\r\n".encode())
    t = time.time(); data = b""
    try:
        while b"\r\n\r\n" not in data: data += s.recv(4096) or b"\r\n\r\n"
    except socket.timeout: pass
    s.close()
    check("ALWAYS over-limit /releases (3 MiB+1 declared, nothing sent) refused within 3 s", b" 422 " in data.split(b"\r\n")[0] and time.time() - t < 3, data[:80])
    # restart: requires, via and the key record survive a hard kill
    reset()
    k1 = rel("api", "1.0.0", [need("libz", None, "2.0.0")], k="rk1"); rel("libz", "1.0.0"); adv("L1", "libz", None, "2.0.0")
    scan("d1", 0, [("wren", "api", "1.0.0"), ("wren", "libz", "1.0.0")])
    exp_before = call("GET", "/exposures?limit=500", tok="O")
finally:
    stop(hard=True)
start()
try:
    k2 = rel("api", "1.0.0", [need("libz", None, "2.0.0")], k="rk1")
    exp_after = call("GET", "/exposures?limit=500", tok="O")
    again = rel("api", "1.0.0", k="rk-new")
    check("ALWAYS restart: key rk1 replays its 201 with requires; exposures with via equal; api 1.0.0 still released (409)",
          k2 == k1 and k1[0] == 201 and exp_after == exp_before and again[0] == 409, (k1, k2, again[0]))
finally:
    stop()
print(f"FAILED {len(fails)} {fails}")
