"""Reviewer rule audit of stage 4, group 3 rows (S4-25..S4-42) on the service run from source.
Usage: python s4_g3_probe.py <stage-4 folder> <stage-3 folder> <port>   (uses port, port+1 (stage 3), port+2 (baseline))
Fleet G, libz 1.0.0/1.1.0/1.2.0 on day 0 (plan rows: 1.0.0/1.1.0 only). Every process is started by Popen and stopped by its PID.
"""
import json, os, socket, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error
SRC4, SRC3, PORT = sys.argv[1], sys.argv[2], int(sys.argv[3])
fails = []; N = [0]; B = [None]
F, S, O, T1, T2 = "feed-tok", "scan-tok", "ops-tok", "tok-t1", "tok-t2"
NOKEY = object()


class Svc:
    def __init__(self, src, port, extra=None):
        self.src, self.port, self.extra, self.data = src, port, extra or {}, tempfile.mkdtemp(prefix=f"rev-s4-g3-{port}-")

    def start(self):
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": self.data, "HOST": "127.0.0.1"}; env.pop("PLAN_POLICY", None); env.update(self.extra)
        self.p = subprocess.Popen([sys.executable, "-m", "app"], cwd=self.src, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(200):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=1); print("started pid", self.p.pid, self.port, flush=True); return self
            except Exception: time.sleep(0.05)
        raise SystemExit("service did not start")

    def stop(self, hard=False):
        self.p.kill(); self.p.wait(10); print(("hard-killed" if hard else "stopped") + " pid", self.p.pid, flush=True)


def use(svc): B[0] = f"http://127.0.0.1:{svc.port}"


def call(m, p, body=None, tok=None, k=None, raw=None):
    h = {"Content-Type": "application/json"}
    if tok: h["Authorization"] = "Bearer " + tok
    if m == "POST" and k is not NOKEY:
        N[0] += 1; h["Idempotency-Key"] = k or f"k{N[0]}"
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
    r = urllib.request.Request(B[0] + p, method=m, headers=h, data=data)
    try:
        with urllib.request.urlopen(r, timeout=8) as x: return x.status, json.loads(x.read() or b"null")
    except urllib.error.HTTPError as e:
        t = e.read()
        try: return e.code, json.loads(t or b"null")
        except Exception: return e.code, t[:200]


def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name, "" if ok else str(info)[:900], flush=True)
    if not ok: fails.append(name)


def code(r): return r[1].get("error", {}).get("code") if isinstance(r[1], dict) else None


G = {"teams": [{"team_id": "t1", "token": T1}, {"team_id": "t2", "token": T2}],
     "deployments": [{"deployment_id": d, "team_id": t, "criticality": c, "windows": [0, 1, 2, 3, 4, 5, 6]}
                     for d, t, c in (("d1", "t1", 3), ("d2", "t2", 5), ("d3", "t1", 1), ("d4", "t2", 2))],
     "feed_token": F, "scanner_token": S, "ops_token": O}


def rel(v, day, pkg="libz"): return call("POST", "/releases", {"ecosystem": "wren", "package": pkg, "version": v, "day": day}, F)


def reset(vers=("1.0.0", "1.1.0", "1.2.0")):
    assert call("POST", "/_test/reset", G, k=NOKEY)[0] in (200, 204)
    for v in vers: assert rel(v, 0)[0] == 201


def a1(day=3, aid="A1", pkg="libz", fixed="1.1.0", sev=75, k=None):
    return call("POST", "/advisories", {"advisory_id": aid, "ecosystem": "wren", "package": pkg, "ranges": [{"introduced": None, "fixed": fixed}],
                                         "severity": sev, "likelihood": 120, "day": day}, F, k)


def scan(d, day, v, k=None): return call("POST", f"/deployments/{d}/scans", {"day": day, "packages": [{"ecosystem": "wren", "package": "libz", "version": v}]}, S, k)
def acc(d, until, day, tok=O, k=None, aid="A1", **x): return call("POST", "/acceptances", {"deployment_id": d, "advisory_id": aid, "until": until, "day": day, **x}, tok, k)
def summ(q="", tok=O): return call("GET", "/summary" + q, tok=tok)
def plan(day, slots=5): r = call("POST", "/plans", {"day": day, "slots": slots}, O); return r if r[0] != 201 else sorted((u["deployment_id"], u["version"]) for u in r[1]["plan"]["upgrades"])


def ex(q="", tok=O):
    st, b = call("GET", "/exposures?limit=500" + q.replace("?", "&"), tok=tok)
    if st != 200: return st, code((st, b))
    return [(r["deployment_id"], r["advisory_id"], r["version"], r["opened_day"], r["fix_by"], r["exploited"], r["overdue"], r.get("accepted_until", "(none)")) for r in b["exposures"]]


def dep(d, q=""):
    st, b = call("GET", f"/deployments/{d}" + q, tok=O)
    return (st, b) if st != 200 else ([(p["package"], p["version"]) for p in b["deployment"]["packages"]], b["deployment"]["last_scan_day"])


def timeline_v(keys=False):
    """RULES Timeline V, steps 1-9; with keys, also A2 on package zed withdrawn (S4-40)."""
    reset(); K = {}
    scan("d1", 1, "1.0.0"); a1(3); scan("d1", 10, "1.1.0")
    K["ka"] = call("POST", "/advisories/A1/amendments", {"day": 12, "severity": 95}, F, "ka" if keys else None)
    K["ks"] = scan("d1", 6, "1.2.0", "ks" if keys else None); scan("d2", 13, "1.0.0")
    K["kf"] = call("POST", "/advisories/A1/exploited", {"day": 15, "since": 9}, F, "kf" if keys else None)
    K["kc"] = acc("d2", 18, 16, T2, "kc" if keys else None)
    if keys:
        a1(16, aid="A2", pkg="zed", fixed="2.0.0"); K["kw"] = call("POST", "/advisories/A2/withdrawal", {"day": 16}, F, "kw")
    return K


ROW_D1 = ("d1", "A1", "1.0.0", 3, 33, False, False, None)
V_READS = ["/exposures?limit=500", "/exposures?limit=500&as_of=5", "/exposures?limit=500&as_of=6", "/exposures?limit=500&as_of=13",
           "/summary", "/summary?as_of=5", "/summary?as_of=13", "/deployments/d1", "/deployments/d1?as_of=6", "/deployments/d1?as_of=10",
           "/exposures?limit=500&as_of=6&known=11", "/exposures?limit=500&as_of=6&known=12", "/exposures?limit=500&as_of=13&known=14",
           "/exposures?limit=500&as_of=13&known=15", "/summary?as_of=13&known=14", "/summary?as_of=6&known=12", "/advisories/A1"]


def vreads(): return {q: call("GET", q, tok=O) for q in V_READS}


s4 = Svc(SRC4, PORT).start(); use(s4)
try:
    # S4-25
    timeline_v()
    ok200 = [q for q in ("?as_of=5&known=5", "?as_of=5&known=16", "?as_of=16&known=16")
             for p in ("/exposures", "/summary") if call("GET", p + q, tok=O)[0] != 200]
    bad = [(p, q, call("GET", p + q, tok=O)[0]) for q in ("?as_of=5&known=4", "?as_of=5&known=17", "?known=5", "?as_of=5&known=x", "?as_of=5&known=-1",
           "?as_of=5&known=5.0", "?as_of=5&known=", "?as_of=17&known=17") for p in ("/exposures", "/summary")]
    bad = [b for b in bad if b[2] != 422]
    check("S4-25 known: 3 good forms 200 on both paths; 8 bad forms 422 on both paths", not ok200 and not bad, (ok200, bad))
    check("S4-25 tok-t1 /summary?as_of=5&known=4 -> 403; /exposures?limit=0&as_of=5&known=5 -> 422",
          summ("?as_of=5&known=4", T1)[0] == 403 and call("GET", "/exposures?limit=0&as_of=5&known=5", tok=O)[0] == 422)
    # S4-26
    w = {q: ex(q) for q in ("?as_of=6&known=11", "?as_of=6&known=12", "?as_of=6&known=6", "?as_of=9&known=11", "?as_of=10&known=10",
                            "?as_of=13&known=13", "?as_of=13&known=14", "?as_of=13&known=15")}
    D2 = lambda e: [("d2", "A1", "1.0.0", 13, 20, e, False, None)]
    check("S4-26 known cuts: as_of 6 known 11 row / known 12 [] / known 6 row; as_of 9 known 11 row; as_of 10 known 10 []; as_of 13 known 13,14 not exploited, 15 exploited",
          w["?as_of=6&known=11"] == [ROW_D1] and w["?as_of=6&known=12"] == [] and w["?as_of=6&known=6"] == [ROW_D1] and w["?as_of=9&known=11"] == [ROW_D1]
          and w["?as_of=10&known=10"] == [] and w["?as_of=13&known=13"] == D2(False) and w["?as_of=13&known=14"] == D2(False) and w["?as_of=13&known=15"] == D2(True), w)
    ss = {q: summ(q)[1] for q in ("?as_of=13&known=14", "?as_of=13&known=15", "?as_of=6&known=11", "?as_of=6&known=12")}
    check("S4-26 summaries: as_of 13 known 14 risk 475 exploited 0; known 15 risk 4750; as_of 6 known 11 risk 225; known 12 risk 0",
          ss["?as_of=13&known=14"] == {"day": 13, "open_exposures": 1, "overdue": 0, "exploited_open": 0, "risk": 475} and ss["?as_of=13&known=15"].get("risk") == 4750
          and ss["?as_of=6&known=11"].get("risk") == 225 and ss["?as_of=6&known=12"].get("risk") == 0, ss)
    # S4-27
    hm = call("GET", "/exposures?as_of=6&known=11&limit=1", tok=O)
    check("S4-27 known=16 is as_of alone; tok-t1 row, tok-t2 []; deployment_id=d2 []; tok-t2 + d1 -> 404; limit=1 has_more false",
          ex("?as_of=5&known=16") == ex("?as_of=5") and ex("?as_of=6&known=11", T1) == [ROW_D1] and ex("?as_of=6&known=11", T2) == []
          and ex("?as_of=6&known=11&deployment_id=d2") == [] and call("GET", "/exposures?as_of=6&known=11&deployment_id=d1", tok=T2)[0] == 404
          and hm[0] == 200 and len(hm[1]["exposures"]) == 1 and hm[1].get("has_more") is False, (ex("?as_of=5&known=16"), ex("?as_of=6&known=11", T1), hm))
    r40 = scan("d1", 40, "9.9.9")
    check("S4-27 a 409 on day 40 does not move the cut: as_of=6&known=17 still 422", r40[0] == 409 and call("GET", "/exposures?as_of=6&known=17", tok=O)[0] == 422, r40)
    # S4-28
    reset(); scan("d1", 1, "1.0.0"); scan("d2", 1, "1.0.0"); a1(3)
    r = acc("d1", 40, 12, T1)
    check("S4-28 tok-t1 acceptance -> 201 exact; summary day 12; ops for d2 201; feed/scan 403; no token 401",
          r == (201, {"acceptance": {"deployment_id": "d1", "advisory_id": "A1", "from": 12, "until": 40}}) and summ()[1]["day"] == 12 and acc("d2", 40, 12)[0] == 201
          and acc("d2", 40, 12, F)[0] == 403 and acc("d2", 40, 12, S)[0] == 403 and call("POST", "/acceptances", {"deployment_id": "d2", "advisory_id": "A1", "until": 40, "day": 12})[0] == 401, r)
    # S4-29
    reset(); scan("d1", 1, "1.0.0"); scan("d2", 1, "1.0.0"); a1(3)
    b = {"until 11": acc("d1", 11, 12), "until '40'": acc("d1", "40", 12), "-1": acc("d1", -1, 12), "1.5": acc("d1", 1.5, 12), "null": acc("d1", None, 12),
         "missing until": call("POST", "/acceptances", {"deployment_id": "d1", "advisory_id": "A1", "day": 12}, O),
         "missing dep": call("POST", "/acceptances", {"advisory_id": "A1", "until": 40, "day": 12}, O),
         "missing adv": call("POST", "/acceptances", {"deployment_id": "d1", "until": 40, "day": 12}, O),
         "missing day": call("POST", "/acceptances", {"deployment_id": "d1", "advisory_id": "A1", "until": 40}, O),
         "id 65": acc("d" * 65, 40, 12), "from": acc("d1", 40, 12, frm=None) if False else call("POST", "/acceptances", {"deployment_id": "d1", "advisory_id": "A1", "until": 40, "day": 12, "from": 12}, O),
         "note": acc("d1", 40, 12, note="x"), "until true": acc("d1", True, 12), "day '12'": acc("d1", 40, "12")}
    nb = {k: v[0] for k, v in b.items() if v[0] != 422}
    check("S4-29 fourteen bad acceptance bodies -> 422 and nothing accepted", not nb and all(x[7] is None for x in ex()), (nb, ex()))
    r = acc("d1", 12, 12)
    check("S4-29 until 12 on day 12 -> 201 from 12 until 12", r == (201, {"acceptance": {"deployment_id": "d1", "advisory_id": "A1", "from": 12, "until": 12}}), r)
    # S4-30
    reset(); scan("d1", 1, "1.0.0"); scan("d2", 1, "1.0.0"); a1(3); call("POST", "/releases", {"ecosystem": "wren", "package": "libz", "version": "1.3.0", "day": 12}, F)
    c = {"nope": acc("nope", 40, 12), "t1 d2": acc("d2", 40, 12, T1), "adv nope": acc("d1", 40, 12, T1, aid="nope"), "d3": acc("d3", 40, 12)}
    scan("d1", 13, "1.1.0"); c["closed"] = acc("d1", 40, 13); c["both nope"] = acc("nope", 40, 14, aid="nope")
    want = {"nope": (404, "not_found"), "t1 d2": (404, "not_found"), "adv nope": (409, "not_exposed"), "d3": (409, "not_exposed"), "closed": (409, "not_exposed"), "both nope": (404, "not_found")}
    got = {k: (v[0], code(v)) for k, v in c.items()}
    check("S4-30 404 / 409 not_exposed as RULES; the summary day does not rise (13)", got == want and summ()[1]["day"] == 13, (got, summ()))
    # S4-31
    reset(); scan("d1", 1, "1.0.0"); a1(3)
    k1 = acc("d1", 40, 12, T1, "kc"); scan("d1", 13, "1.1.0"); k2 = acc("d1", 40, 12, T1, "kc"); k3 = acc("d1", 41, 12, T1, "kc")
    nk = call("POST", "/acceptances", {"deployment_id": "d1", "advisory_id": "A1", "until": 40, "day": 13}, O, NOKEY)
    ko = acc("d1", 40, 13, O, "kc")
    check("S4-31 replay after closing -> same 201; other body -> 409 reuse; no key 422; ops with the same key text is another key (409 not_exposed)",
          k1[0] == 201 and k2 == k1 and code(k3) == "idempotency_key_reuse" and nk[0] == 422 and (ko[0], code(ko)) == (409, "not_exposed"), (k1, k2, k3, nk, ko))
    fb = call("POST", "/acceptances", raw=b"{broken", tok=F); st1 = acc("d1", 40, 11); st2 = acc("nope", 40, 11)
    check("S4-31 broken body from feed -> 403; day 11 after 13 -> 409 stale_time, also for an unknown deployment",
          fb[0] == 403 and code(st1) == "stale_time" and code(st2) == "stale_time", (fb, st1, st2))
    # S4-32
    reset(); scan("d1", 1, "1.0.0"); a1(3); au = lambda q="": ex(q)[0][7] if ex(q) else ex(q)
    s = [au()]; acc("d1", 14, 12); s.append(au()); acc("d1", 13, 12); s.append(au()); acc("d1", 20, 13); s.append(au())
    pa = [au("?as_of=11"), au("?as_of=12"), au("?as_of=13")]; rel("1.3.0", 20); s.append(au()); rel("1.4.0", 21); s.append(au())
    pb = [au("?as_of=14"), au("?as_of=20"), au("?as_of=12&known=12")]
    check("S4-32 accepted_until null,14,14,20; as_of 11/12/13 null,14,20; day 20 -> 20, day 21 -> null; as_of 14,20 -> 20; as_of 12 known 12 -> 14",
          s == [None, 14, 14, 20, 20, None] and pa == [None, 14, 20] and pb == [20, 20, 14], (s, pa, pb))
    # S4-33
    reset(); scan("d1", 1, "1.0.0"); scan("d2", 1, "1.0.0"); a1(3); acc("d1", 40, 12)
    x1, x2 = summ()[1], summ("?as_of=11")[1]
    call("POST", "/advisories/A1/exploited", {"day": 34}, F); e34 = ex(); x3 = summ()[1]
    rel("1.3.0", 41); e41 = ex(); x4 = summ()[1]
    check("S4-33 summary day 12 risk 375; as_of 11 risk 600; day 34 d1 not overdue/exploited/40, d2 overdue, risk 18750; day 41 risk 30000 overdue 2",
          x1 == {"day": 12, "open_exposures": 2, "overdue": 0, "exploited_open": 0, "risk": 375} and x2.get("risk") == 600
          and ("d1", "A1", "1.0.0", 3, 33, True, False, 40) in e34 and ("d2", "A1", "1.0.0", 3, 33, True, True, None) in e34
          and x3 == {"day": 34, "open_exposures": 2, "overdue": 1, "exploited_open": 2, "risk": 18750}
          and ("d1", "A1", "1.0.0", 3, 33, True, True, None) in e41 and x4 == {"day": 41, "open_exposures": 2, "overdue": 2, "exploited_open": 2, "risk": 30000},
          (x1, x2, e34, x3, e41, x4))
    # S4-34 (default policy)
    reset(("1.0.0", "1.1.0")); scan("d1", 1, "1.0.0"); scan("d2", 1, "1.0.0"); a1(3); acc("d1", 20, 12)
    p12 = plan(12); p21 = plan(21)
    reset(("1.0.0", "1.1.0")); scan("d1", 1, "1.0.0"); a1(3); acc("d1", 20, 12); q12 = plan(12)
    check("S4-34 default: plan 12 holds d2 1.1.0 (d1 allowed); only d1: [] or [d1]; plan 21 holds d1 1.1.0",
          isinstance(p12, list) and ("d2", "1.1.0") in p12 and set(p12) <= {("d1", "1.1.0"), ("d2", "1.1.0")} and q12 in ([], [("d1", "1.1.0")]) and ("d1", "1.1.0") in p21, (p12, q12, p21))
    # S4-36
    reset(("1.0.0", "1.1.0")); scan("d1", 1, "1.0.0"); a1(3)
    p4 = plan(4, 1); d = dep("d1"); e = ex(); p5 = plan(5, 1)
    check("S4-36 failed upgrade: plan 4 [d1 1.1.0]; d1 still 1.0.0 last 1; row 3/33; plan 5 again; summary day 5 risk 225",
          p4 == [("d1", "1.1.0")] and d == ([("libz", "1.0.0")], 1) and e == [ROW_D1] and p5 == [("d1", "1.1.0")]
          and summ()[1] == {"day": 5, "open_exposures": 1, "overdue": 0, "exploited_open": 0, "risk": 225}, (p4, d, e, p5, summ()))
    # S4-40 restart on V with keys
    K = timeline_v(keys=True); before = vreads()
    s4.stop(hard=True); s4.start()
    after = vreads(); again = {k: call(*{"ka": ("POST", "/advisories/A1/amendments", {"day": 12, "severity": 95}, F),
                                         "ks": ("POST", "/deployments/d1/scans", {"day": 6, "packages": [{"ecosystem": "wren", "package": "libz", "version": "1.2.0"}]}, S),
                                         "kf": ("POST", "/advisories/A1/exploited", {"day": 15, "since": 9}, F),
                                         "kc": ("POST", "/acceptances", {"deployment_id": "d2", "advisory_id": "A1", "until": 18, "day": 16}, T2),
                                         "kw": ("POST", "/advisories/A2/withdrawal", {"day": 16}, F)}[k], k=k) for k in K}
    diff = [q for q in V_READS if before[q] != after[q]]
    check("S4-40 after a hard kill: 17 V reads (S4-20/22/26 incl. known) identical", not diff, [(q, before[q], after[q]) for q in diff])
    check("S4-40 the five keys (ka ks kf kc kw) return their first answers", all(again[k] == K[k] for k in K), (K, again))
    w2 = call("POST", "/advisories/A2/withdrawal", {"day": 16}, F)
    check("S4-40 a second withdrawal of A2 -> 409 withdrawn; known=11 shows (d1,A1), known=12 not",
          code(w2) == "withdrawn" and ex("?as_of=6&known=11") == [ROW_D1] and ex("?as_of=6&known=12") == [], (w2,))
    # S4-41 export, reset, import
    st, doc = call("GET", "/_test/export", tok=O); before41 = vreads()
    reset(); im = call("POST", "/_test/import", doc, k=NOKEY)
    after41 = vreads(); again41 = {k: call("POST", {"ka": "/advisories/A1/amendments", "kw": "/advisories/A2/withdrawal"}[k],
                                          {"ka": {"day": 12, "severity": 95}, "kw": {"day": 16}}[k], F, k) for k in ("ka", "kw")}
    d41 = [q for q in V_READS if before41[q] != after41[q]]
    check("S4-41 export -> reset -> import 204; the same 17 reads and the keys' first answers",
          st == 200 and im[0] == 204 and not d41 and again41["ka"] == K["ka"] and again41["kw"] == K["kw"], (st, im, [(q, before41[q], after41[q]) for q in d41], again41))
    fo = call("POST", "/_test/import", {"format": "something-else", "x": 1}, k=NOKEY)
    check("S4-41 a foreign document -> 422 and nothing changes", fo[0] == 422 and vreads() == after41, fo)
    # S4-42 concurrency on V
    timeline_v(); exp6 = ex("?as_of=6&known=11"); s13 = summ("?as_of=13&known=14"); d16 = dep("d1", "?as_of=6")
    out = []; lock = threading.Lock(); bar = threading.Barrier(50)

    def job(i):
        bar.wait(); t0 = time.time()
        if i % 5 == 0: r = ("e", ex("?as_of=6&known=11"))
        elif i % 5 == 1: r = ("s", summ("?as_of=13&known=14"))
        elif i % 5 == 2: r = ("d", dep("d1", "?as_of=6"))
        else: r = ("l", scan("d3" if i % 2 else "d4", 7, "1.0.0")[0])
        with lock: out.append((r, time.time() - t0))
    th = [threading.Thread(target=job, args=(i,)) for i in range(50)]; [t.start() for t in th]; [t.join() for t in th]
    wrong = [r for r, _ in out if (r[0] == "e" and r[1] != exp6) or (r[0] == "s" and r[1] != s13) or (r[0] == "d" and r[1] != d16) or (r[0] == "l" and r[1] != 200)]
    mx = max(t for _, t in out)
    check(f"S4-42 50 at once (reads with known/as_of + late scans): all right, slowest {mx:.3f} s (< 1 s)", not wrong and mx < 1.0, (wrong, mx))
    timeline_v(); res = []; bar2 = threading.Barrier(20)

    def ac():
        bar2.wait(); r = acc("d2", 30, 16, T2, "kpar")
        with lock: res.append(r)
    th = [threading.Thread(target=ac) for _ in range(20)]; [t.start() for t in th]; [t.join() for t in th]
    check("S4-42 20 acceptances with one key at once -> 20 identical 201s; accepted_until 30",
          len(res) == 20 and all(r == res[0] for r in res) and res[0][0] == 201 and ("d2", "A1", "1.0.0", 13, 20, True, False, 30) in ex(), (res[:2], ex()))
    a1(16, aid="A3", pkg="zed", fixed="2.0.0"); res = []; bar3 = threading.Barrier(20)

    def wa(i):
        bar3.wait(); r = call("POST", "/advisories/A3/amendments", {"day": 16, "severity": 10}, F) if i == 0 else call("POST", "/advisories/A3/withdrawal", {"day": 16}, F)
        with lock: res.append((i, r[0], code(r)))
    th = [threading.Thread(target=wa, args=(i,)) for i in range(20)]; [t.start() for t in th]; [t.join() for t in th]
    am = [x for x in res if x[0] == 0][0]; wd = [x for x in res if x[0] != 0]; rec = call("GET", "/advisories/A3", tok=O)[1]["advisory"]
    check("S4-42 amendment + 19 withdrawals at once: one withdrawal 200, eighteen 409 withdrawn; amended_day agrees with the amendment's answer",
          sum(1 for x in wd if x[1] == 200) == 1 and sum(1 for x in wd if x[2] == "withdrawn") == 18 and
          ((am[1] == 200 and rec["amended_day"] == 16) or (am[2] == "withdrawn" and rec["amended_day"] is None)), (am, wd, rec))
    # Own probe P-f: an acceptance and a closing scan of the same day racing: either order is consistent
    reset(); scan("d1", 1, "1.0.0"); a1(3); rr = {}; bar4 = threading.Barrier(2)

    def pf(n):
        bar4.wait(); rr[n] = acc("d1", 40, 12) if n == "a" else scan("d1", 12, "1.1.0")
    th = [threading.Thread(target=pf, args=(n,)) for n in "as"]; [t.start() for t in th]; [t.join() for t in th]
    check("P-f acceptance and a closing scan of day 12 at once: scan 200; acceptance 201 or 409 not_exposed; nothing open now",
          rr["s"][0] == 200 and (rr["a"][0] == 201 or code(rr["a"]) == "not_exposed") and ex() == [], (rr, ex()))
    # Own probe P-g: an acceptance made on the exposure's opening day, read at as_of of that day and with known
    reset(); scan("d1", 1, "1.0.0"); a1(3); g = acc("d1", 3, 3)
    check("P-g acceptance on day 3 until 3: as_of 3 accepted_until 3, weight 0 (risk 0); after a release on day 4 null and risk 225",
          g[0] == 201 and ex("?as_of=3")[0][7] == 3 and summ("?as_of=3")[1].get("risk") == 0 and rel("1.3.0", 4)[0] == 201 and ex()[0][7] is None and summ()[1].get("risk") == 225, (g, ex("?as_of=3"), summ("?as_of=3"), ex(), summ()))
    # seat (a) oversize on /acceptances
    sk = socket.create_connection(("127.0.0.1", PORT), timeout=10); t0 = time.time()
    sk.sendall(f"POST /acceptances HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer {O}\r\nIdempotency-Key: big\r\nContent-Type: application/json\r\nContent-Length: 50000000\r\n\r\n{{".encode())
    try: gg = sk.recv(200)
    except Exception as e2: gg = repr(e2).encode()
    dt = time.time() - t0; sk.close()
    check(f"seat (a) /acceptances with Content-Length 50 MB, 1 byte sent -> refused in {dt:.2f} s", dt < 5 and any(c in gg for c in (b" 413 ", b" 400 ", b" 422 ")), (dt, gg[:120]))
    # S4-37 / S4-38: a stage-3 export imported
    s3 = Svc(SRC3, PORT + 1).start(); use(s3)
    try:
        reset(("1.0.0", "1.1.0")); ka3 = a1(3, k="ka"); scan("d1", 4, "1.0.0"); p9 = plan(9, 1); st3, doc3 = call("GET", "/_test/export", tok=O)
    finally:
        s3.stop()
    use(s4)
    im = call("POST", "/_test/import", doc3, k=NOKEY); adv = call("GET", "/advisories/A1", tok=O)[1].get("advisory", {})
    check("S4-37 stage-3 export imports 204; A1 amended/withdrawn null; (d1,A1) 4/34 null; summary day 9 risk 225",
          p9 == [("d1", "1.1.0")] and st3 == 200 and im[0] == 204 and adv.get("amended_day", "x") is None and adv.get("withdrawn_day", "x") is None
          and ex() == [("d1", "A1", "1.0.0", 4, 34, False, False, None)] and summ()[1] == {"day": 9, "open_exposures": 1, "overdue": 0, "exploited_open": 0, "risk": 225}, (p9, im, adv, ex(), summ()))
    r1 = a1(3, k="ka"); r2 = plan(9, 1)
    check("S4-37 A1 with ka -> the stage-3 201 exactly (no amended_day/withdrawn_day); plan 9 -> 409 already_planned",
          r1 == ka3 and "amended_day" not in r1[1]["advisory"] and isinstance(r2, tuple) and code(r2) == "already_planned", (r1, ka3, r2))
    r3 = call("POST", "/advisories/A1/amendments", {"day": 9, "severity": 75}, F); r4 = rel("1.3.0", 8)
    check("S4-37 amendment on day 9 -> 200; release on day 8 -> 409 stale_time", r3[0] == 200 and code(r4) == "stale_time", (r3, r4))
    c8, c9 = scan("d1", 8, "1.0.0"), scan("d1", 9, "1.0.0")
    k_ok = [call("GET", "/exposures?as_of=9&known=9", tok=O)[0], call("GET", "/exposures?as_of=5&known=9", tok=O)[0]]
    k_bad = [call("GET", "/exposures?as_of=5&known=8", tok=O)[0], call("GET", "/exposures?as_of=5&known=5", tok=O)[0]]
    rel("1.4.0", 30); c16, c15 = scan("d1", 16, "1.0.0"), scan("d1", 15, "1.0.0")
    check("S4-38 after the import: scan 8 -> 409 stale_time, 9 -> 200; known 9 ok, known 8/5 -> 422; after day 30: scan 16 -> 200, 15 -> 409",
          code(c8) == "stale_time" and c9[0] == 200 and k_ok == [200, 200] and k_bad == [422, 422] and c16[0] == 200 and code(c15) == "stale_time", (c8, c9, k_ok, k_bad, c16, c15))
    reset(); call("POST", "/_test/import", doc3, k=NOKEY); rel("1.3.0", 12)
    e8, e9 = scan("d1", 8, "1.0.0"), scan("d1", 9, "1.0.0")
    check("S4-38 fresh import + release day 12: scan 8 -> 409, 9 -> 200; as_of 5 known 8 -> 422, known 12 -> 200",
          code(e8) == "stale_time" and e9[0] == 200 and call("GET", "/exposures?as_of=5&known=8", tok=O)[0] == 422 and call("GET", "/exposures?as_of=5&known=12", tok=O)[0] == 200, (e8, e9))
finally:
    s4.stop()
# S4-35 under PLAN_POLICY=baseline
sb = Svc(SRC4, PORT + 2, {"PLAN_POLICY": "baseline"}).start(); use(sb)
try:
    reset(("1.0.0", "1.1.0")); scan("d1", 1, "1.0.0"); scan("d2", 1, "1.0.0"); a1(3); acc("d1", 20, 12)
    b12 = plan(12); b20 = plan(20); b21 = plan(21)
    reset(("1.0.0", "1.1.0")); scan("d1", 1, "1.0.0"); a1(3); acc("d1", 20, 12); c12 = plan(12)
    check("S4-35 baseline: plan 12 exactly [d2]; only d1 -> []; plan 20 without d1; plan 21 {d1, d2} (d2 not scanned since)",
          b12 == [("d2", "1.1.0")] and c12 == [] and isinstance(b20, list) and not any(u[0] == "d1" for u in b20) and b21 == [("d1", "1.1.0"), ("d2", "1.1.0")], (b12, c12, b20, b21))
finally:
    sb.stop()
print("FAILS", len(fails), fails, flush=True)
