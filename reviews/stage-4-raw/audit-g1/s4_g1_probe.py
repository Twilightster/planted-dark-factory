"""Reviewer early audit of stage 4 group 1 (amendments, withdrawal, 409 withdrawn, amended_day/withdrawn_day, since).
Usage: python s4_g1_probe.py <stage-4 folder> <port>
Starts `python -m app` (real PID) on a fresh DATA_DIR, resets before each scenario, hard-kills once for the restart
probe and starts again on the same folder, stops by PID at the end. Each check names its RULES row (S4-xx) / seat check.
"""
import json, os, socket, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error
src, port = sys.argv[1], int(sys.argv[2])
B = f"http://127.0.0.1:{port}"
DATA = tempfile.mkdtemp(prefix="rev-s4-g1-")
P = [None]
fails = []
N = [0]
F, S, O, T1 = "feed-tok", "scan-tok", "ops-tok", "tok-t1"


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


NOKEY = object()


def call(m, p, body=None, tok=None, k=None, raw=None):
    h = {"Content-Type": "application/json"}
    if tok: h["Authorization"] = "Bearer " + tok
    if m == "POST" and k is not NOKEY:
        N[0] += 1; h["Idempotency-Key"] = k or f"k{N[0]}"
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
    r = urllib.request.Request(B + p, method=m, headers=h, data=data)
    try:
        with urllib.request.urlopen(r, timeout=5) as x: return x.status, json.loads(x.read() or b"null")
    except urllib.error.HTTPError as e:
        t = e.read()
        try: return e.code, json.loads(t or b"null")
        except Exception: return e.code, t[:200]


def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name, "" if ok else str(info)[:500], flush=True)
    if not ok: fails.append(name)


def code(r): return (r[1] or {}).get("error", {}).get("code") if isinstance(r[1], dict) else None


def R(i=None, f=None): return {"introduced": i, "fixed": f}


RESET = {"teams": [{"team_id": "t1", "token": T1}, {"team_id": "t2", "token": "tok-t2"}],
         "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]},
                         {"deployment_id": "d2", "team_id": "t2", "criticality": 5, "windows": [0, 1, 2, 3, 4, 5, 6]},
                         {"deployment_id": "d3", "team_id": "t1", "criticality": 1, "windows": [2]}],
         "feed_token": F, "scanner_token": S, "ops_token": O}


def reset():
    assert call("POST", "/_test/reset", RESET, k=NOKEY)[0] in (200, 204)
    for v in ("1.0.0", "1.1.0"):  # RULES S4 rows: libz 1.0.0 and 1.1.0 released on day 0
        assert call("POST", "/releases", {"ecosystem": "wren", "package": "libz", "version": v, "day": 0}, F)[0] == 201


def a1(day=3, aid="A1", fixed="1.1.0"):
    return call("POST", "/advisories", {"advisory_id": aid, "ecosystem": "wren", "package": "libz", "ranges": [R(None, fixed)],
                                         "severity": 75, "likelihood": 120, "day": day}, F)


def scan(d, day, ver, pkg="libz"):
    return call("POST", f"/deployments/{d}/scans", {"day": day, "packages": [{"ecosystem": "wren", "package": pkg, "version": ver}]}, S)


def amend(body, aid="A1", k=None, tok=F): return call("POST", f"/advisories/{aid}/amendments", body, tok, k)
def withdraw(body, aid="A1", k=None, tok=F): return call("POST", f"/advisories/{aid}/withdrawal", body, tok, k)
def flagx(body, aid="A1", k=None, tok=F): return call("POST", f"/advisories/{aid}/exploited", body, tok, k)
def adv(aid="A1"): return call("GET", f"/advisories/{aid}", tok=O)
def summ(q=""): return call("GET", "/summary" + q, tok=O)


def rows(q=""):
    st, b = call("GET", "/exposures?limit=500" + q.replace("?", "&"), tok=O)
    return [(r["deployment_id"], r["advisory_id"], r["version"], r["opened_day"], r["fix_by"], r["exploited"], r["overdue"],
             r.get("accepted_until", "(none)")) for r in (b or {}).get("exposures", [])] if st == 200 else (st, b)


start()
try:
    # S4-01
    reset(); a1()
    r = amend({"day": 12, "ranges": [R("1.0.0", "1.3.0")], "severity": 85})
    want = {"advisory": {"advisory_id": "A1", "ecosystem": "wren", "package": "libz", "ranges": [R("1.0.0", "1.3.0")], "severity": 85,
                         "likelihood": 120, "published_day": 3, "exploited_day": None, "amended_day": 12, "withdrawn_day": None}}
    check("S4-01 amendment 200 with the full record", r == (200, want), r)
    check("S4-01 GET /advisories/A1 the same record", adv() == (200, want), adv())
    check("S4-01 summary day 12", summ()[1].get("day") == 12, summ())
    # S4-02
    reset(); a1()
    r1 = amend({"day": 12, "severity": 85}); r2 = amend({"day": 13, "ranges": [R(None, "1.2.0")]})
    check("S4-02 severity only keeps ranges; ranges only keeps severity",
          r1[0] == 200 and r1[1]["advisory"]["ranges"] == [R(None, "1.1.0")] and r2[0] == 200 and r2[1]["advisory"]["severity"] == 85
          and r2[1]["advisory"]["ranges"] == [R(None, "1.2.0")], (r1, r2))
    bad = [amend({"day": 14}), amend({"severity": 85}), amend({"day": 14, "severity": 85, "likelihood": 5})]
    check("S4-02 day only / no day / extra field -> 422 validation_failed", all(x[0] == 422 and code(x) == "validation_failed" for x in bad), bad)
    check("S4-02 after the 422s record as after day 13, summary day 13",
          adv()[1]["advisory"]["amended_day"] == 13 and summ()[1]["day"] == 13, (adv(), summ()))
    # S4-03
    reset(); a1()
    eleven = [R(f"1.{i}.0", f"1.{i}.1") for i in range(11)]
    badb = [{"ranges": []}, {"ranges": eleven}, {"ranges": None}, {"ranges": {}}, {"ranges": [R("1.2.0", "1.1.0")]},
            {"ranges": [R("1.1.0", "1.1.0")]}, {"ranges": [{"introduced": None, "fixed": "1.1.0", "x": 1}]}, {"ranges": [R("1.0", None)]},
            {"severity": 101}, {"severity": -1}, {"severity": "85"}, {"severity": 8.5}, {"severity": True}, {"severity": None}]
    got = [(b, amend({"day": 12, **b})) for b in badb] + [({"day": -1}, amend({"day": -1, "severity": 5})), ({"day": "12"}, amend({"day": "12", "severity": 5}))]
    wrong = [(b, x[0], code(x)) for b, x in got if not (x[0] == 422 and code(x) == "validation_failed")]
    check(f"S4-03 {len(got)} bad amendment bodies -> 422", not wrong, wrong)
    a = adv()[1]["advisory"]
    check("S4-03 record unchanged after them", a["severity"] == 75 and a["amended_day"] is None and a["ranges"] == [R(None, "1.1.0")], a)
    ok = [amend({"day": 12, "ranges": [R(f"1.{i}.0", f"1.{i}.1") for i in range(10)]}), amend({"day": 12, "severity": 0}), amend({"day": 12, "severity": 100})]
    check("S4-03 ten ranges, severity 0, severity 100 -> 200", all(x[0] == 200 for x in ok), ok)
    # S4-04
    reset(); a1()
    w = [(t, p, call("POST", f"/advisories/A1/{p}", b, t)) for t in (O, S, T1) for p, b in (("amendments", {"day": 5, "severity": 1}), ("withdrawal", {"day": 5}))]
    w += [(t, p, call("POST", f"/advisories/A1/{p}", None, t, raw=b"{bad")) for t in (O,) for p in ("amendments", "withdrawal")]
    check("S4-04 ops/scan/team tokens -> 403 (also with a broken body)", all(x[2][0] == 403 for x in w), [(t, p, x[0]) for t, p, x in w])
    nt = [call("POST", f"/advisories/A1/{p}", {"day": 5}, None) for p in ("amendments", "withdrawal")]
    check("S4-04 no token -> 401", all(x[0] == 401 for x in nt), nt)
    nf = [call("POST", f"/advisories/nope/{p}", {"day": 5, "severity": 1}, F) for p in ("amendments", "withdrawal")] + \
         [call("POST", f"/advisories/nope/{p}", None, F, raw=b"{bad") for p in ("amendments", "withdrawal")]
    check("S4-04 unknown advisory -> 404 not_found, also with a broken body", all(x[0] == 404 and code(x) == "not_found" for x in nf), nf)
    st = amend({"day": 2, "severity": 1})
    check("S4-04 amendment on day 2 after A1 on day 3 -> 409 stale_time, unchanged", st[0] == 409 and code(st) == "stale_time" and adv()[1]["advisory"]["severity"] == 75, st)
    st2 = withdraw({"day": 2})
    check("S4-04 withdrawal on day 2 -> 409 stale_time, withdrawn_day null", st2[0] == 409 and code(st2) == "stale_time" and adv()[1]["advisory"]["withdrawn_day"] is None, st2)
    # S4-05
    reset(); a1()
    f1 = amend({"day": 12, "severity": 85}, k="ka"); amend({"day": 13, "severity": 20})
    rp = amend({"day": 12, "severity": 85}, k="ka")
    check("S4-05 replay with ka -> the first 200 exactly, record keeps severity 20 / amended 13",
          rp == f1 and adv()[1]["advisory"]["severity"] == 20 and adv()[1]["advisory"]["amended_day"] == 13, (f1, rp, adv()))
    ru = amend({"day": 12, "severity": 86}, k="ka"); rw = withdraw({"day": 14}, k="ka")
    check("S4-05 ka other body / ka on withdrawal -> 409 idempotency_key_reuse", ru[0] == 409 and code(ru) == "idempotency_key_reuse" and rw[0] == 409 and code(rw) == "idempotency_key_reuse", (ru, rw))
    nk = [amend({"day": 14, "severity": 1}, k=NOKEY), withdraw({"day": 14}, k=NOKEY)]
    check("S4-05 no key -> 422", all(x[0] == 422 for x in nk), nk)
    w1 = withdraw({"day": 14}, k="kw"); w2 = withdraw({"day": 14}, k="kw")
    check("S4-05 withdrawal with kw twice -> the same 200, not 409 withdrawn", w1[0] == 200 and w2 == w1, (w1, w2))
    # S4-06
    reset(); scan("d1", 1, "1.1.0"); a1()
    e0 = rows()
    amend({"day": 12, "ranges": [R(None, "1.2.0")], "severity": 85}); e1 = rows()
    amend({"day": 14, "ranges": [R(None, "1.1.0")]}); e2 = rows()
    amend({"day": 15, "ranges": [R("1.1.0", None)]}); e3 = rows()
    check("S4-06 [] / opened 12 fix_by 42 / [] / new exposure opened 15 fix_by 45",
          e0 == [] and e1 == [("d1", "A1", "1.1.0", 12, 42, False, False, None)] and e2 == [] and e3 == [("d1", "A1", "1.1.0", 15, 45, False, False, None)],
          (e0, e1, e2, e3))
    check("S4-06 as_of 13 -> first one; 14 -> []; 11 -> []",
          rows("?as_of=13") == [("d1", "A1", "1.1.0", 12, 42, False, False, None)] and rows("?as_of=14") == [] and rows("?as_of=11") == [],
          (rows("?as_of=13"), rows("?as_of=14"), rows("?as_of=11")))
    # S4-07
    reset(); c = a1()[1]["advisory"]
    check("S4-07 201 carries amended_day/withdrawn_day null", c.get("amended_day", "x") is None and c.get("withdrawn_day", "x") is None and list(c)[-2:] == ["amended_day", "withdrawn_day"], c)
    amend({"day": 12, "severity": 80}); amend({"day": 15, "severity": 81}); fl = flagx({"day": 16})
    check("S4-07 flag 200 carries exploited 16 amended 15 withdrawn null",
          fl[0] == 200 and fl[1]["advisory"]["exploited_day"] == 16 and fl[1]["advisory"]["amended_day"] == 15 and fl[1]["advisory"]["withdrawn_day"] is None, fl)
    # S4-08
    reset(); scan("d1", 1, "1.0.0"); a1()
    wd = withdraw({"day": 14})
    check("S4-08 withdrawal 200 record withdrawn_day 14, values unchanged",
          wd[0] == 200 and wd[1]["advisory"]["withdrawn_day"] == 14 and wd[1]["advisory"]["severity"] == 75 and wd[1]["advisory"]["ranges"] == [R(None, "1.1.0")], wd)
    check("S4-08 exposures [] and summary zeros day 14", rows() == [] and summ() == (200, {"day": 14, "open_exposures": 0, "overdue": 0, "exploited_open": 0, "risk": 0}), (rows(), summ()))
    check("S4-08 as_of 13 shows it (3, 33); as_of 14 [] (R4-b)",
          rows("?as_of=13") == [("d1", "A1", "1.0.0", 3, 33, False, False, None)] and rows("?as_of=14") == [], (rows("?as_of=13"), rows("?as_of=14")))
    scan("d2", 15, "1.0.0")
    check("S4-08 scan of d2 on day 15 opens nothing", rows() == [], rows())
    # S4-09
    reset(); a1()
    b9 = [withdraw({}), withdraw({"day": 14, "severity": 50}), withdraw({"day": 14, "reason": "x"}), withdraw({"day": "14"}), withdraw({"day": -1}),
          call("POST", "/advisories/A1/withdrawal", [14], F), withdraw({"day": True}), withdraw({"day": 14.0})]
    check("S4-09 8 bad withdrawal bodies (incl. day true, 14.0) -> 422", all(x[0] == 422 and code(x) == "validation_failed" for x in b9), [(x[0], code(x)) for x in b9])
    check("S4-09 withdrawn_day null after them; then {day:14} -> 200", adv()[1]["advisory"]["withdrawn_day"] is None and withdraw({"day": 14})[0] == 200)
    # S4-10
    reset(); a1(); withdraw({"day": 14})
    r10 = [amend({"day": 20, "severity": 95}), withdraw({"day": 20}), flagx({"day": 20}), flagx({"day": 20, "since": 10})]
    check("S4-10 amend/withdraw/flag/flag+since on withdrawn -> 409 withdrawn", all(x[0] == 409 and code(x) == "withdrawn" for x in r10), [(x[0], code(x)) for x in r10])
    a = adv()[1]["advisory"]
    check("S4-10 record as the withdrawal left it; summary day 14",
          a["severity"] == 75 and a["exploited_day"] is None and a["amended_day"] is None and a["withdrawn_day"] == 14 and summ()[1]["day"] == 14, (a, summ()))
    rel = call("POST", "/releases", {"ecosystem": "wren", "package": "libz", "version": "9.0.0", "day": 15}, F)
    check("S4-10 release on day 15 -> 201", rel[0] == 201, rel)
    o1 = call("POST", "/advisories/A1/amendments", None, F, raw=b"{bad"); o2 = amend({"day": 13, "severity": 95})
    check("S4-10 order: broken body 422, day 13 -> 409 stale_time (before withdrawn)", o1[0] == 422 and o2[0] == 409 and code(o2) == "stale_time", (o1, o2))
    # S4-11
    reset(); scan("d1", 1, "1.0.0"); a1(); withdraw({"day": 14})
    g = adv(); dup = a1(day=15)
    acc = call("POST", "/acceptances", {"deployment_id": "d1", "advisory_id": "A1", "until": 40, "day": 15}, O)
    check("S4-11 still known (200, withdrawn 14); re-create -> 409 already_exists", g[0] == 200 and g[1]["advisory"]["withdrawn_day"] == 14 and dup[0] == 409 and code(dup) == "already_exists", (g, dup))
    print("INFO S4-11 acceptance (group 3, not built yet, not judged here):", acc, flush=True)
    # S4-12
    reset(); a1()
    f12 = flagx({"day": 30, "since": 24})
    check("S4-12 flag since 24 -> exploited_day 24, summary day 30",
          f12[0] == 200 and f12[1]["advisory"]["exploited_day"] == 24 and f12[1]["advisory"]["published_day"] == 3 and summ()[1]["day"] == 30, f12)
    s2 = flagx({"day": 31})
    check("S4-12 second flag -> 409 already_exploited", s2[0] == 409 and code(s2) == "already_exploited", s2)
    out = []
    for body, want in (({"day": 30}, 30), ({"day": 30, "since": 30}, 30), ({"day": 30, "since": 3}, 3)):
        reset(); a1(); x = flagx(body); out.append((body, x[0], x[1].get("advisory", {}).get("exploited_day") if isinstance(x[1], dict) else x, want))
    check("S4-12 no since -> day; since=day; since=published", all(s == 200 and g == w for _, s, g, w in out), out)
    # S4-13
    reset(); a1()
    b13 = [flagx({"day": 30, "since": v}) for v in (31, -1, "24", 24.5, True, None, [24], False, 24.0)] + [flagx({"day": 30, "since": 2, "x": 1})]
    check("S4-13 10 bad since (incl. false, 24.0) / extra field with since 2 -> 422", all(x[0] == 422 and code(x) == "validation_failed" for x in b13), [(x[0], code(x)) for x in b13])
    check("S4-13 exploited_day null after them", adv()[1]["advisory"]["exploited_day"] is None, adv())
    # S4-14
    reset(); a1()
    k14 = flagx({"day": 30, "since": 2}, k="k14"); z = flagx({"day": 30, "since": 0})
    check("S4-14 since 2 / 0 -> 409 before_publication", k14[0] == 409 and code(k14) == "before_publication" and z[0] == 409 and code(z) == "before_publication", (k14, z))
    check("S4-14 exploited null, summary day still 3", adv()[1]["advisory"]["exploited_day"] is None and summ()[1]["day"] == 3, (adv(), summ()))
    rk = flagx({"day": 30, "since": 2}, k="k14")
    check("S4-14 repeated key -> the 409 again", rk == k14, rk)
    f3 = flagx({"day": 30, "since": 3})
    check("S4-14 since 3 -> 200 exploited 3", f3[0] == 200 and f3[1]["advisory"]["exploited_day"] == 3, f3)
    # S4-15
    reset(); scan("d1", 1, "1.0.0"); a1(); flagx({"day": 30, "since": 24})
    check("S4-15 exposure exploited true now", rows() == [("d1", "A1", "1.0.0", 3, 33, True, False, None)], rows())
    check("S4-15 as_of 23 false, 24 true", [r[5] for r in rows("?as_of=23")] == [False] and [r[5] for r in rows("?as_of=24")] == [True], (rows("?as_of=23"), rows("?as_of=24")))
    s23, s24 = summ("?as_of=23"), summ("?as_of=24")
    check("S4-15 summary as_of 23 risk 225 / 24 risk 2250 exploited_open 1",
          s23 == (200, {"day": 23, "open_exposures": 1, "overdue": 0, "exploited_open": 0, "risk": 225}) and s24[1].get("risk") == 2250 and s24[1].get("exploited_open") == 1, (s23, s24))
    sk = summ("?as_of=24&known=29")
    print("INFO S4-15 known=29 (group 3, not judged here):", sk, flush=True)

    # Own probe P-a: same key, two different amendment bodies at once -> exactly one applied, the other 409 reuse or the replay
    reset(); a1()
    res = [None, None]; bodies = [{"day": 12, "severity": 11}, {"day": 12, "severity": 22}]
    def go(i): res[i] = amend(bodies[i], k="race")
    th = [threading.Thread(target=go, args=(i,)) for i in (0, 1)]; [t.start() for t in th]; [t.join() for t in th]
    codes = sorted(x[0] for x in res); sev = adv()[1]["advisory"]["severity"]
    winner = [x for x in res if x[0] == 200]
    check("P-a one key, two bodies in parallel -> one 200 and one 409 idempotency_key_reuse; record = the winner",
          codes == [200, 409] and len(winner) == 1 and winner[0][1]["advisory"]["severity"] == sev, (res, sev))
    # Own probe P-b: amendment and withdrawal racing (different keys): both end consistent; a later amendment is 409 withdrawn
    reset(); a1()
    res = [None, None]
    def g0(): res[0] = amend({"day": 12, "severity": 50})
    def g1(): res[1] = withdraw({"day": 12})
    th = [threading.Thread(target=g0), threading.Thread(target=g1)]; [t.start() for t in th]; [t.join() for t in th]
    a = adv()[1]["advisory"]
    consistent = (res[1][0] == 200 and a["withdrawn_day"] == 12 and ((res[0][0] == 200 and a["severity"] == 50) or (res[0][0] == 409 and code(res[0]) == "withdrawn" and a["severity"] == 75)))
    check("P-b amendment and withdrawal racing on day 12: withdrawal 200; amendment 200 (applied) or 409 withdrawn (not applied)", consistent, (res, a))
    # Own probe P-c: an amendment that narrows ranges on the same day as the exposure opened, then as_of that day (unusual order)
    reset(); a1(day=3); scan("d1", 3, "1.0.0"); amend({"day": 3, "ranges": [R(None, "1.0.0")]})
    check("P-c published+scan+amendment all on day 3 closing it: exposures [] now and as_of 3 [] (closed within the day)",
          rows() == [] and rows("?as_of=3") == [], (rows(), rows("?as_of=3")))

    # Seat check (a): body declared larger than the limit, never sent -> refused within seconds
    s = socket.create_connection(("127.0.0.1", port), timeout=10); t0 = time.time()
    s.sendall(f"POST /advisories/A1/amendments HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer {F}\r\nIdempotency-Key: big\r\nContent-Type: application/json\r\nContent-Length: 50000000\r\n\r\n{{".encode())
    try: got = s.recv(200)
    except Exception as e: got = repr(e).encode()
    dt = time.time() - t0; s.close()
    check(f"seat (a) Content-Length 50 MB, 1 byte sent -> refused in {dt:.2f} s", dt < 5 and (b" 413 " in got or b" 400 " in got or b" 422 " in got), (dt, got[:120]))

    # Seat check (b) restart: every group-1 record kind and its key records survive a hard kill
    reset(); scan("d1", 1, "1.0.0"); a1(); a1(aid="A2"); a1(aid="A3")
    am = amend({"day": 12, "severity": 85}, k="r-am"); wd = withdraw({"day": 13}, aid="A2", k="r-wd"); fl = flagx({"day": 14, "since": 5}, aid="A3", k="r-fl")
    rf = flagx({"day": 14, "since": 1}, aid="A1", k="r-409")
    before = (adv("A1"), adv("A2"), adv("A3"), rows(), rows("?as_of=12"), summ(), summ("?as_of=13"))
    stop(hard=True); start()
    after = (adv("A1"), adv("A2"), adv("A3"), rows(), rows("?as_of=12"), summ(), summ("?as_of=13"))
    check("seat (b) after a hard kill: amended, withdrawn, since-flagged records, exposures now and past, summary identical", before == after, (before, after))
    rep = (amend({"day": 12, "severity": 85}, k="r-am"), withdraw({"day": 13}, aid="A2", k="r-wd"), flagx({"day": 14, "since": 5}, aid="A3", k="r-fl"),
           flagx({"day": 14, "since": 1}, aid="A1", k="r-409"))
    check("seat (b) key records after the kill: amendment, withdrawal, flag 200s and a 409 before_publication replayed exactly", rep == (am, wd, fl, rf), (rep, (am, wd, fl, rf)))
    reu = amend({"day": 12, "severity": 86}, k="r-am")
    check("seat (b) r-am with another body after the kill -> 409 idempotency_key_reuse", reu[0] == 409 and code(reu) == "idempotency_key_reuse", reu)
finally:
    stop()
print("FAILS", len(fails), fails, flush=True)
