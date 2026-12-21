"""Reviewer early audit of stage 4 group 2 (moments, order, fix_by by severity of the day read, late scans; S4-16..24).
Usage: python s4_g2_probe.py <stage-4 folder> <port>
Fleet G, releases libz 1.0.0/1.1.0/1.2.0 on day 0 (RULES stage 4 preamble). Starts `python -m app` (real PID) on a fresh
DATA_DIR, hard-kills once for the restart check, stops by PID at the end. Group-3 fields (accepted_until) are not compared.
"""
import json, os, socket, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error
src, port = sys.argv[1], int(sys.argv[2])
B = f"http://127.0.0.1:{port}"
DATA = tempfile.mkdtemp(prefix="rev-s4-g2-")
P = [None]; fails = []; N = [0]
F, S, O, T1, T2 = "feed-tok", "scan-tok", "ops-tok", "tok-t1", "tok-t2"
NOKEY = object()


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
    if m == "POST" and k is not NOKEY:
        N[0] += 1; h["Idempotency-Key"] = k or f"k{N[0]}"
    r = urllib.request.Request(B + p, method=m, headers=h, data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(r, timeout=5) as x: return x.status, json.loads(x.read() or b"null")
    except urllib.error.HTTPError as e:
        t = e.read()
        try: return e.code, json.loads(t or b"null")
        except Exception: return e.code, t[:200]


def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name, "" if ok else str(info)[:700], flush=True)
    if not ok: fails.append(name)


def code(r): return r[1].get("error", {}).get("code") if isinstance(r[1], dict) else None
def R(i=None, f=None): return {"introduced": i, "fixed": f}


G = {"teams": [{"team_id": "t1", "token": T1}, {"team_id": "t2", "token": T2}],
     "deployments": [{"deployment_id": d, "team_id": t, "criticality": c, "windows": [0, 1, 2, 3, 4, 5, 6]}
                     for d, t, c in (("d1", "t1", 3), ("d2", "t2", 5), ("d3", "t1", 1), ("d4", "t2", 2))],
     "feed_token": F, "scanner_token": S, "ops_token": O}


def reset(vers=("1.0.0", "1.1.0", "1.2.0")):
    assert call("POST", "/_test/reset", G, k=NOKEY)[0] in (200, 204)
    for v in vers: assert rel(v, 0)[0] == 201


def rel(v, day, pkg="libz", req=None):
    b = {"ecosystem": "wren", "package": pkg, "version": v, "day": day}
    if req is not None: b["requires"] = req
    return call("POST", "/releases", b, F)


def a1(day=3, aid="A1", fixed="1.1.0", sev=75):
    return call("POST", "/advisories", {"advisory_id": aid, "ecosystem": "wren", "package": "libz", "ranges": [R(None, fixed)],
                                         "severity": sev, "likelihood": 120, "day": day}, F)


def scan(d, day, items, k=None, tok=S):
    if isinstance(items, str): items = [("libz", items)]
    return call("POST", f"/deployments/{d}/scans", {"day": day, "packages": [{"ecosystem": "wren", "package": p, "version": v} for p, v in items]}, tok, k)


def amend(body, aid="A1"): return call("POST", f"/advisories/{aid}/amendments", body, F)
def summ(q=""): return call("GET", "/summary" + q, tok=O)


def dep(d, q=""):
    st, b = call("GET", f"/deployments/{d}" + q, tok=O)
    if st != 200: return st, b
    x = b["deployment"]; return [(p["package"], p["version"]) for p in x["packages"]], x["last_scan_day"]


def rows(q="", via=False):
    st, b = call("GET", "/exposures?limit=500" + q.replace("?", "&"), tok=O)
    if st != 200: return st, b
    return [(r["deployment_id"], r["advisory_id"], r["version"], r["opened_day"], r["fix_by"], r["exploited"], r["overdue"]) +
            ((r.get("via"),) if via else ()) for r in b["exposures"]]


def timeline_v():
    """RULES Timeline V steps 1-8 (step 9, the acceptance, is group 3 and left out)."""
    reset(); out = {}
    scan("d1", 1, "1.0.0"); a1(3); scan("d1", 10, "1.1.0"); amend({"day": 12, "severity": 95})
    out["late6"] = scan("d1", 6, "1.2.0"); scan("d2", 13, "1.0.0"); call("POST", "/advisories/A1/exploited", {"day": 15, "since": 9}, F)
    return out


start()
try:
    # S4-16
    reset(); a1(3); scan("d1", 10, "1.1.0"); rel("1.3.0", 12)
    l = scan("d1", 10, "1.0.0")
    check("S4-16 late scan of day 10 is the later of the two: d1 runs 1.0.0, last 10; (d1,A1) 1.0.0 opened 10 fix_by 40",
          l[0] == 200 and dep("d1") == ([("libz", "1.0.0")], 10) and rows() == [("d1", "A1", "1.0.0", 10, 40, False, False)], (l, dep("d1"), rows()))
    scan("d1", 9, "1.2.0")
    check("S4-16 late scan of day 9 changes nothing now; as_of 9 -> 1.2.0, last 9",
          dep("d1") == ([("libz", "1.0.0")], 10) and rows() == [("d1", "A1", "1.0.0", 10, 40, False, False)] and dep("d1", "?as_of=9") == ([("libz", "1.2.0")], 9),
          (dep("d1"), rows(), dep("d1", "?as_of=9")))
    # S4-17
    reset(); a1(5); rel("1.3.0", 8)
    l = scan("d1", 2, "1.0.0")
    check("S4-17 late scan before publication: (d1,A1) opened 5 fix_by 35; as_of 4 []; as_of 5 the row",
          l[0] == 200 and rows() == [("d1", "A1", "1.0.0", 5, 35, False, False)] and rows("?as_of=4") == [] and rows("?as_of=5") == [("d1", "A1", "1.0.0", 5, 35, False, False)],
          (l, rows(), rows("?as_of=4"), rows("?as_of=5")))
    scan("d2", 6, "1.0.0")
    check("S4-17 late scan d2 day 6 -> (d2,A1) opened 6 fix_by 36", ("d2", "A1", "1.0.0", 6, 36, False, False) in rows(), rows())
    # S4-18
    reset(); scan("d1", 2, "1.0.0"); a1(3); e1 = rows(); scan("d1", 10, "1.0.0"); e2 = rows()
    l = scan("d1", 6, "1.2.0")
    check("S4-18 opened 3 / still 3 / after late scan day 6: opened 10 fix_by 40",
          e1 == e2 == [("d1", "A1", "1.0.0", 3, 33, False, False)] and l[0] == 200 and rows() == [("d1", "A1", "1.0.0", 10, 40, False, False)], (e1, e2, l, rows()))
    check("S4-18 as_of 5 opened 3; 6 and 9 []; 10 opened 10",
          rows("?as_of=5") == [("d1", "A1", "1.0.0", 3, 33, False, False)] and rows("?as_of=6") == [] and rows("?as_of=9") == [] and rows("?as_of=10") == [("d1", "A1", "1.0.0", 10, 40, False, False)],
          (rows("?as_of=5"), rows("?as_of=6"), rows("?as_of=9"), rows("?as_of=10")))
    # S4-19
    reset(); scan("d1", 1, "1.0.0"); a1(3)
    f0 = rows(); amend({"day": 12, "severity": 95})
    check("S4-19 fix_by 33, then severity 95 on day 12: fix_by 10 overdue true; summary risk 1425",
          f0 == [("d1", "A1", "1.0.0", 3, 33, False, False)] and rows() == [("d1", "A1", "1.0.0", 3, 10, False, True)] and
          summ() == (200, {"day": 12, "open_exposures": 1, "overdue": 1, "exploited_open": 0, "risk": 1425}), (f0, rows(), summ()))
    check("S4-19 as_of 11: fix_by 33 overdue false, risk 225; as_of 12: fix_by 10 overdue true",
          rows("?as_of=11") == [("d1", "A1", "1.0.0", 3, 33, False, False)] and summ("?as_of=11")[1].get("risk") == 225 and rows("?as_of=12") == [("d1", "A1", "1.0.0", 3, 10, False, True)],
          (rows("?as_of=11"), summ("?as_of=11"), rows("?as_of=12")))
    seq = []
    for d, s, fb in ((13, 30, 183), (14, 40, 93), (15, 70, 33), (16, 90, 10)):
        amend({"day": d, "severity": s}); r = rows(); seq.append((d, s, r[0][4] if r and isinstance(r, list) else r, fb))
    check("S4-19 severity 30/40/70/90 -> fix_by 183/93/33/10", all(g == w for _, _, g, w in seq), seq)
    check("S4-19 severity 30 on day 13: risk 90 (as_of 13)", summ("?as_of=13")[1].get("risk") == 90, summ("?as_of=13"))
    check("S4-19/R4-g past days keep their severity: as_of 11 still fix_by 33, as_of 13 fix_by 183",
          rows("?as_of=11")[0][4] == 33 and rows("?as_of=13")[0][4] == 183, (rows("?as_of=11"), rows("?as_of=13")))
    # S4-20 / S4-22 / S4-23 on Timeline V (no acceptance)
    v = timeline_v()
    check("S4-20 V as_of 5 -> (d1,A1) 1.0.0 3 33", rows("?as_of=5") == [("d1", "A1", "1.0.0", 3, 33, False, False)], rows("?as_of=5"))
    check("S4-20 V as_of 6, 7, 9 -> [] (the late scan)", all(rows(f"?as_of={d}") == [] for d in (6, 7, 9)), [rows(f"?as_of={d}") for d in (6, 7, 9)])
    check("S4-20 V as_of 13 -> (d2,A1) 1.0.0 13 20 exploited true", rows("?as_of=13") == [("d2", "A1", "1.0.0", 13, 20, True, False)], rows("?as_of=13"))
    s5, s9, s13, s15 = summ("?as_of=5"), summ("?as_of=9"), summ("?as_of=13"), summ("?as_of=15")
    check("S4-20 V summary as_of 5 risk 225 / 9 risk 0 / 13 and 15 risk 4750 exploited_open 1",
          s5 == (200, {"day": 5, "open_exposures": 1, "overdue": 0, "exploited_open": 0, "risk": 225}) and s9[1].get("risk") == 0 and
          s13[1].get("risk") == 4750 and s13[1].get("exploited_open") == 1 and s15[1].get("risk") == 4750 and s15[1].get("exploited_open") == 1, (s5, s9, s13, s15))
    check("S4-20 V now (no acceptance, day 15): only (d2,A1) 1.0.0 13 20 true", rows() == [("d2", "A1", "1.0.0", 13, 20, True, False)], rows())
    check("S4-22 V d1 now 1.1.0 last 10; as_of 5 1.0.0/1; 6 and 9 1.2.0/6; 10 1.1.0/10",
          dep("d1") == ([("libz", "1.1.0")], 10) and dep("d1", "?as_of=5") == ([("libz", "1.0.0")], 1) and dep("d1", "?as_of=6") == ([("libz", "1.2.0")], 6)
          and dep("d1", "?as_of=9") == ([("libz", "1.2.0")], 6) and dep("d1", "?as_of=10") == ([("libz", "1.1.0")], 10),
          [dep("d1", q) for q in ("", "?as_of=5", "?as_of=6", "?as_of=9", "?as_of=10")])
    l6 = v["late6"]
    want23 = {"deployment": {"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 1, 2, 3, 4, 5, 6],
                             "packages": [{"ecosystem": "wren", "package": "libz", "version": "1.1.0"}], "last_scan_day": 10}}
    check("S4-23/R4-a 200 of the late scan shows d1 as now (1.1.0, last 10)", l6 == (200, want23), l6)
    l3 = scan("d3", 6, "1.0.0")
    check("S4-22 late scan of never-scanned d3 day 6: runs 1.0.0 now, last 6, (d3,A1) opened 6",
          l3[0] == 200 and dep("d3") == ([("libz", "1.0.0")], 6) and any(r[0] == "d3" and r[3] == 6 for r in rows()), (l3, dep("d3"), rows()))
    lsd = [scan("d4", d, "1.2.0") for d in (16, 4, 9)]
    check("S4-23 d4 scans 16, 4, 9 -> last_scan_day 16 after each",
          [x[1]["deployment"]["last_scan_day"] if x[0] == 200 else x for x in lsd] == [16, 16, 16], lsd)
    # seat check (b) restart on V + late scans
    before = (rows(), rows("?as_of=5"), rows("?as_of=6"), rows("?as_of=13"), dep("d1"), dep("d1", "?as_of=6"), dep("d3"), dep("d4", "?as_of=9"), summ(), summ("?as_of=13"))
    stop(hard=True); start()
    after = (rows(), rows("?as_of=5"), rows("?as_of=6"), rows("?as_of=13"), dep("d1"), dep("d1", "?as_of=6"), dep("d3"), dep("d4", "?as_of=9"), summ(), summ("?as_of=13"))
    check("seat (b) after a hard kill: V with late scans, exposures now and past, deployments now and past, summaries identical", before == after, (before, after))
    # S4-21
    reset(); rel("1.3.0", 20)
    s6 = scan("d1", 6, []); s5 = scan("d1", 5, "1.0.0")
    check("S4-21 highest 20: scan day 6 -> 200; day 5 -> 409 stale_time; as_of 5 packages [] last null",
          s6[0] == 200 and s5[0] == 409 and code(s5) == "stale_time" and dep("d1", "?as_of=5") == ([], None), (s6, s5, dep("d1", "?as_of=5")))
    check("S4-21 scans day 19 and 20 -> 200", scan("d1", 19, "1.0.0")[0] == 200 and scan("d1", 20, "1.0.0")[0] == 200)
    a1(20, aid="A9")
    others = {"release": rel("1.4.0", 19), "advisory": a1(19, aid="A2"), "flag": call("POST", "/advisories/A9/exploited", {"day": 19}, F),
              "amendment": amend({"day": 19, "severity": 5}, aid="A9"), "withdrawal": call("POST", "/advisories/A9/withdrawal", {"day": 19}, F),
              "change": call("POST", "/deployments/d1/changes", {"day": 19, "criticality": 4}, O), "token": call("POST", "/tokens", {"token": "new-tok", "day": 19, "team_id": "t1"}, O),
              "plan": call("POST", "/plans", {"day": 19, "slots": 5}, O), "yank": call("POST", "/yanks", {"ecosystem": "wren", "package": "libz", "version": "1.0.0", "day": 19}, F),
              "freeze": call("POST", "/freezes", {"deployment_id": "d1", "from": 21, "until": 22, "day": 19}, O)}
    wrong = {k: (x[0], code(x)) for k, x in others.items() if not (x[0] == 409 and code(x) == "stale_time")}
    check("S4-21 on day 19 every other request -> 409 stale_time (10 kinds; acceptance is group 3)", not wrong, wrong)
    check("S4-21 summary day still 20", summ()[1].get("day") == 20, summ())
    # S4-24
    reset(); k5 = scan("d1", 5, "1.0.0", k="kin"); rel("1.3.0", 20)
    lt = scan("d1", 10, "1.0.0", k="klate")
    check("S4-24 late scan day 10 -> 200, summary day stays 20, release day 19 still 409 stale_time",
          lt[0] == 200 and summ()[1].get("day") == 20 and code(rel("1.4.0", 19)) == "stale_time", (lt, summ()))
    u = scan("d1", 10, "9.9.9"); twice = scan("d1", 10, [("libz", "1.0.0"), ("libz", "1.1.0")]); ft = scan("d1", 10, "1.0.0", tok=F)
    check("S4-24 late scan 9.9.9 -> 409 unknown_release; package twice -> 422; feed-tok -> 403",
          u[0] == 409 and code(u) == "unknown_release" and twice[0] == 422 and ft[0] == 403, (u, twice, ft))
    rp = scan("d1", 10, "1.0.0", k="klate"); ru = scan("d1", 10, "1.1.0", k="klate"); r5 = scan("d1", 5, "1.0.0", k="kin")
    check("S4-24 replay -> same 200; key other body -> 409 reuse; in-time key replayed after it became stale -> the first 200",
          rp == lt and ru[0] == 409 and code(ru) == "idempotency_key_reuse" and r5 == k5, (rp, ru, r5, k5))
    # Uncovered case 1a: a yank between the late scan's day and now
    reset(); scan("d1", 1, "1.0.0"); a1(3); yk = call("POST", "/yanks", {"ecosystem": "wren", "package": "libz", "version": "1.1.0", "day": 8}, F)
    ly = scan("d2", 6, "1.1.0"); ly0 = scan("d3", 6, "1.0.0")
    pl = call("POST", "/plans", {"day": 10, "slots": 10}, O)
    ups = pl[1].get("plan", {}).get("upgrades") if pl[0] == 201 else pl
    check("U1a yank of 1.1.0 on day 8, then late scans of day 6 naming 1.1.0 (yanked) and 1.0.0 -> 200 (a scan may report a yanked release)",
          yk[0] == 200 and ly[0] == 200 and ly0[0] == 200, (yk, ly, ly0))
    check("U1a as_of 6: (d3,A1) opened 6, no (d2,A1) (1.1.0 outside the range)", rows("?as_of=6") == [("d1", "A1", "1.0.0", 3, 33, False, False), ("d3", "A1", "1.0.0", 6, 36, False, False)], rows("?as_of=6"))
    check("U1a plan day 10 upgrades nothing to the yanked 1.1.0, and d1/d3 move to 1.2.0",
          isinstance(ups, list) and all(u["version"] != "1.1.0" for u in ups) and {(u["deployment_id"], u["version"]) for u in ups} >= {("d1", "1.2.0"), ("d3", "1.2.0")}, pl)
    # Uncovered case 1b: a freeze, then a late scan that opens an exposure on a frozen deployment
    reset(); scan("d1", 1, "1.1.0"); a1(3); fz = call("POST", "/freezes", {"deployment_id": "d1", "from": 9, "until": 12, "day": 8}, O)
    lf = scan("d1", 7, "1.0.0")
    check("U1b freeze d1 9..12 made day 8, late scan d1 day 7 [1.0.0] -> 200; d1 runs 1.0.0 now, (d1,A1) opened 7",
          fz[0] == 201 and lf[0] == 200 and dep("d1") == ([("libz", "1.0.0")], 7) and rows() == [("d1", "A1", "1.0.0", 7, 37, False, False)], (fz, lf, dep("d1"), rows()))
    p10 = call("POST", "/plans", {"day": 10, "slots": 10}, O); p13 = call("POST", "/plans", {"day": 13, "slots": 10}, O)
    u10 = p10[1].get("plan", {}).get("upgrades") if p10[0] == 201 else p10; u13 = p13[1].get("plan", {}).get("upgrades") if p13[0] == 201 else p13
    check("U1b plan day 10 (frozen) has no d1 upgrade; plan day 13 upgrades d1 libz to a release outside A1 (1.1.0 or 1.2.0; the version is the policy's choice)",
          isinstance(u10, list) and not any(u["deployment_id"] == "d1" for u in u10) and isinstance(u13, list) and any(u["deployment_id"] == "d1" and u["version"] in ("1.1.0", "1.2.0") for u in u13), (p10, p13))
    # Uncovered case 2: via on a past day after a late scan
    reset(); rel("1.0.0", 0, pkg="app", req=[{"package": "libz", "range": R(None, "2.0.0")}])
    scan("d1", 1, [("app", "1.0.0"), ("libz", "1.0.0")]); a1(3); scan("d1", 10, [("app", "1.0.0"), ("libz", "1.0.0")])
    v0 = rows(via=True)
    lv = scan("d1", 6, "1.0.0")
    got = {q: rows(q, via=True) for q in ("", "?as_of=5", "?as_of=6", "?as_of=9", "?as_of=10")}
    check("U2 via: before the late scan [app]; late scan of day 6 runs libz alone -> as_of 6 and 9 via [libz]; as_of 5, 10 and now via [app]; opened_day 3 throughout",
          v0 == [("d1", "A1", "1.0.0", 3, 33, False, False, ["app"])] and lv[0] == 200 and
          got[""] == got["?as_of=10"] == got["?as_of=5"] == [("d1", "A1", "1.0.0", 3, 33, False, False, ["app"])] and
          got["?as_of=6"] == got["?as_of=9"] == [("d1", "A1", "1.0.0", 3, 33, False, False, ["libz"])], (v0, lv, got))
    # Own probe P-d: two late scans of the same deployment and day at once: the later-accepted one decides that day
    reset(); scan("d1", 1, "1.0.0"); a1(3); scan("d1", 12, "1.0.0")
    res = [None, None]
    def go(i, v): res[i] = scan("d1", 6, v)
    th = [threading.Thread(target=go, args=(0, "1.1.0")), threading.Thread(target=go, args=(1, "1.2.0"))]; [t.start() for t in th]; [t.join() for t in th]
    d6 = dep("d1", "?as_of=6")
    check("P-d two late scans of day 6 at once: both 200, as_of 6 shows one of them, last 6; now unchanged (1.0.0, 12)",
          [x[0] for x in res] == [200, 200] and d6 in (([("libz", "1.1.0")], 6), ([("libz", "1.2.0")], 6)) and dep("d1") == ([("libz", "1.0.0")], 12), (res, d6, dep("d1")))
    # Own probe P-e: the 14-day bound when the highest day was set by a plan (a non-scan request)
    reset(); call("POST", "/plans", {"day": 20, "slots": 1}, O)
    b6, b5 = scan("d2", 6, "1.0.0"), scan("d2", 5, "1.0.0")
    check("P-e highest day 20 set by a plan: scan day 6 -> 200, day 5 -> 409 stale_time", b6[0] == 200 and b5[0] == 409 and code(b5) == "stale_time", (b6, b5))
    # seat check (a)
    s = socket.create_connection(("127.0.0.1", port), timeout=10); t0 = time.time()
    s.sendall(f"POST /deployments/d1/scans HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer {S}\r\nIdempotency-Key: big\r\nContent-Type: application/json\r\nContent-Length: 50000000\r\n\r\n{{".encode())
    try: g = s.recv(200)
    except Exception as e: g = repr(e).encode()
    dt = time.time() - t0; s.close()
    check(f"seat (a) scan with Content-Length 50 MB, 1 byte sent -> refused in {dt:.2f} s", dt < 5 and (b" 413 " in g or b" 400 " in g or b" 422 " in g), (dt, g[:120]))
finally:
    stop()
print("FAILS", len(fails), fails, flush=True)
