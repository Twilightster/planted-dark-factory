"""Reviewer black-box audit, stage 1. BASE env. Prints one line per check: PASS/FAIL id note."""
import json, os, socket, sys, threading, time, urllib.request, urllib.error
B = os.environ.get("BASE", "http://127.0.0.1:18471")
RES = []
def call(m, p, body=None, tok=None, key=None, raw=None, hdr=None):
    h = {"Content-Type": "application/json"}
    if tok: h["Authorization"] = "Bearer " + tok
    if key is not None: h["Idempotency-Key"] = key
    if hdr: h.update(hdr)
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
    r = urllib.request.Request(B + p, method=m, headers=h, data=data)
    try:
        with urllib.request.urlopen(r, timeout=5) as x: s, t = x.status, x.read()
    except urllib.error.HTTPError as e: s, t = e.code, e.read()
    try: j = json.loads(t) if t else None
    except ValueError: j = t
    return s, j
def code(j):
    return j.get("error", {}).get("code") if isinstance(j, dict) else None
K = [0]
def key():
    K[0] += 1; return f"k{K[0]}"
def check(cid, ok, note=""):
    RES.append((cid, ok)); print(("PASS " if ok else "FAIL ") + cid + " " + str(note)[:300], flush=True)
def exp(cid, got, st, cd=None):
    s, j = got
    check(cid, s == st and (cd is None or code(j) == cd), f"got {s} {code(j) or (json.dumps(j)[:120] if j else '')} want {st} {cd or ''}")
def reset(deps=None, teams=None):
    body = {"teams": teams or [{"team_id": "t1", "token": "T1"}, {"team_id": "t2", "token": "T2"}],
            "deployments": deps or [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]},
                                    {"deployment_id": "d2", "team_id": "t2", "criticality": 2, "windows": [0,1,2,3,4,5,6]}],
            "feed_token": "F", "scanner_token": "S", "ops_token": "O"}
    s, _ = call("POST", "/_test/reset", body); assert s == 204, s
def rel(pkg, v, day=0, k=None): return call("POST", "/releases", {"package": pkg, "version": v, "day": day}, "F", k or key())
def adv(aid, pkg, ranges, sev=75, lik=10, day=0): return call("POST", "/advisories", {"advisory_id": aid, "package": pkg, "ranges": ranges, "severity": sev, "likelihood": lik, "day": day}, "F", key())
def scan(d, pk, day): return call("POST", f"/deployments/{d}/scans", {"day": day, "packages": [{"package": p, "version": v} for p, v in pk]}, "S", key())
def exposures(tok="O", **q):
    qs = "&".join(f"{a}={b}" for a, b in q.items())
    return call("GET", "/exposures" + ("?" + qs if qs else ""), tok=tok)

# ---- A3 reset validation & unchanged
reset(); rel("libz", "1.0.0")
base = {"teams": [{"team_id": "t1", "token": "T1"}], "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0]}], "feed_token": "F", "scanner_token": "S", "ops_token": "O"}
def mut(f):
    b = json.loads(json.dumps(base)); f(b); return b
bads = {"crit0": lambda b: b["deployments"][0].update(criticality=0), "crit6": lambda b: b["deployments"][0].update(criticality=6),
        "critbool": lambda b: b["deployments"][0].update(criticality=True), "crit3.0": lambda b: b["deployments"][0].update(criticality=3.0),
        "winempty": lambda b: b["deployments"][0].update(windows=[]), "windup": lambda b: b["deployments"][0].update(windows=[1, 1]),
        "win7": lambda b: b["deployments"][0].update(windows=[7]), "unknownteam": lambda b: b["deployments"][0].update(team_id="tx"),
        "duptoken": lambda b: b.update(ops_token="F"), "duptokteam": lambda b: b["teams"][0].update(token="S"),
        "dupteam": lambda b: b["teams"].append({"team_id": "t1", "token": "X"}), "emptytoken": lambda b: b.update(feed_token=""),
        "extra_top": lambda b: b.update(x=1), "extra_dep": lambda b: b["deployments"][0].update(x=1), "extra_team": lambda b: b["teams"][0].update(x=1),
        "badid": lambda b: b["deployments"][0].update(deployment_id="a/b"), "missing_ops": lambda b: b.pop("ops_token"),
        "dupdep": lambda b: b["deployments"].append(dict(b["deployments"][0]))}
for n, f in bads.items():
    exp(f"A3 reset-422 {n}", call("POST", "/_test/reset", mut(f)), 422, "validation_failed")
exp("A3 reset-invalid-unchanged (release still there)", rel("libz", "1.0.0"), 409, "already_released")
exp("A3 reset malformed json", call("POST", "/_test/reset", raw=b"{nope"), 422, "validation_failed")

# ---- A7 auth
reset()
exp("A7 no token", call("GET", "/summary"), 401, "unauthenticated")
exp("A7 unknown token", call("GET", "/summary", tok="zz"), 401, "unauthenticated")
exp("A7 team summary 403", call("GET", "/summary", tok="T1"), 403, "forbidden")
exp("A7 feed scan 403", call("POST", "/deployments/d1/scans", {"day": 0, "packages": []}, "F", key()), 403, "forbidden")
exp("A7 scanner release 403", call("POST", "/releases", {"package": "a", "version": "1.0.0", "day": 0}, "S", key()), 403, "forbidden")
exp("A7 ops release 403", call("POST", "/releases", {"package": "a", "version": "1.0.0", "day": 0}, "O", key()), 403, "forbidden")
exp("A7 team other deployment 404", call("GET", "/deployments/d2", tok="T1"), 404, "not_found")
exp("A7 team own deployment 200", call("GET", "/deployments/d1", tok="T1"), 200)
exp("A7 team advisory GET 403", call("GET", "/advisories/A1", tok="T1"), 403, "forbidden")
exp("A7 feed GET deployment 403", call("GET", "/deployments/d1", tok="F"), 403, "forbidden")
exp("A7 team exposures other dep 404", exposures("T1", deployment_id="d2"), 404, "not_found")
exp("A7 ops plans by team 403", call("POST", "/plans", {"day": 0, "slots": 1}, "T1", key()), 403, "forbidden")
exp("A7 changes by scanner 403", call("POST", "/deployments/d1/changes", {"day": 0, "criticality": 1}, "S", key()), 403, "forbidden")

# ---- A8 tokens
exp("A8 both role+team 422", call("POST", "/tokens", {"team_id": "t1", "role": "feed", "token": "N1", "day": 0}, "O", key()), 422)
exp("A8 none 422", call("POST", "/tokens", {"token": "N1", "day": 0}, "O", key()), 422)
exp("A8 role ops 422", call("POST", "/tokens", {"role": "ops", "token": "N1", "day": 0}, "O", key()), 422)
exp("A8 role team 422", call("POST", "/tokens", {"role": "team", "token": "N1", "day": 0}, "O", key()), 422)
exp("A8 unknown team 404", call("POST", "/tokens", {"team_id": "tx", "token": "N1", "day": 0}, "O", key()), 404, "not_found")
exp("A8 taken (current other caller) 409", call("POST", "/tokens", {"team_id": "t1", "token": "S", "day": 0}, "O", key()), 409, "token_taken")
exp("A8 taken (own current) 409", call("POST", "/tokens", {"team_id": "t1", "token": "T1", "day": 0}, "O", key()), 409, "token_taken")
exp("A8 taken (ops token) 409", call("POST", "/tokens", {"role": "feed", "token": "O", "day": 0}, "O", key()), 409, "token_taken")
got = call("POST", "/tokens", {"role": "feed", "token": "F2", "day": 0}, "O", key())
check("A8 feed rotate 200 no token echoed", got[0] == 200 and "F2" not in json.dumps(got[1]), got)
exp("A8 old feed token 401", rel("x", "1.0.0"), 401, "unauthenticated")
exp("A8 new feed works", call("POST", "/releases", {"package": "x", "version": "1.0.0", "day": 0}, "F2", key()), 201)
exp("A8 held-before token 409", call("POST", "/tokens", {"team_id": "t2", "token": "F", "day": 0}, "O", key()), 409, "token_taken")
exp("A8 empty token 422", call("POST", "/tokens", {"team_id": "t2", "token": "", "day": 0}, "O", key()), 422)
exp("A8 'feed' field shape", call("POST", "/tokens", {"feed": True, "token": "F3", "day": 0}, "O", key()), 200)  # reading: "feed" field names the caller
call("POST", "/tokens", {"role": "feed", "token": "F", "day": 0}, "O", key())  # restore? (F was held -> must be 409)

# ---- A9 days
reset()
exp("A9 day 5 ok", call("POST", "/releases", {"package": "a", "version": "1.0.0", "day": 5}, "F", key()), 201)
exp("A9 equal day ok", call("POST", "/releases", {"package": "a", "version": "1.0.1", "day": 5}, "F", key()), 201)
exp("A9 day 4 stale", call("POST", "/releases", {"package": "a", "version": "1.0.2", "day": 4}, "F", key()), 409, "stale_time")
exp("A9 refused-409 at day 9 (already_released)", call("POST", "/releases", {"package": "a", "version": "1.0.0", "day": 9}, "F", key()), 409, "already_released")
exp("A9 422 at day 9", call("POST", "/releases", {"package": "a", "version": "01.0.0", "day": 9}, "F", key()), 422)
exp("A9 day 6 still ok after refusals at 9", call("POST", "/releases", {"package": "a", "version": "1.0.3", "day": 6}, "F", key()), 201)
check("A9 summary day 6", call("GET", "/summary", tok="O")[1].get("day") == 6, call("GET", "/summary", tok="O"))
exp("A9 day -1 422", call("POST", "/releases", {"package": "a", "version": "1.0.9", "day": -1}, "F", key()), 422)
exp("A9 day '7' 422", call("POST", "/releases", {"package": "a", "version": "1.0.9", "day": "7"}, "F", key()), 422)
exp("A9 day 7.0 422", call("POST", "/releases", {"package": "a", "version": "1.0.9", "day": 7.0}, "F", key()), 422)
exp("A9 stale vs 404-state order: stale advisory exploited unknown -> 404 path first", call("POST", "/advisories/NOPE/exploited", {"day": 1}, "F", key()), 404)

# ---- A10 versions
reset()
for v in ["01.0.0", "1.2", "1.2.3.4", "v1.2.3", " 1.2.3", "1.2.3 ", "1234567890.0.0", "1.-1.0", "1.2.x", "", "1..3", "+1.2.3", "1.2.3\n"]:
    exp(f"A10 bad version {v!r}", call("POST", "/releases", {"package": "a", "version": v, "day": 0}, "F", key()), 422)
exp("A10 version as number 422", call("POST", "/releases", {"package": "a", "version": 1, "day": 0}, "F", key()), 422)
exp("A10 0.0.0 ok", rel("a", "0.0.0"), 201)
exp("A10 999999999.0.0 ok", rel("a", "999999999.0.0"), 201)
exp("A10 non-ascii digit 422", call("POST", "/releases", {"package": "a", "version": "1.٣.0", "day": 0}, "F", key()), 422)
# numeric compare: scan 1.9.0, advisory fixed 1.10.0 => exposed
reset(); rel("lib", "1.9.0"); rel("lib", "1.10.0"); scan("d1", [("lib", "1.9.0")], 0)
adv("N1", "lib", [{"introduced": None, "fixed": "1.10.0"}])
e = exposures()[1]["exposures"]
check("A10 1.9.0 < 1.10.0 exposed", len(e) == 1, e)
s, j = call("POST", "/plans", {"day": 0, "slots": 5}, "O", key())
check("A10 plan upgrades to 1.10.0", s == 201 and j["plan"]["upgrades"] == [{"deployment_id": "d1", "package": "lib", "version": "1.10.0"}], j)

# ---- A11 ranges
reset()
exp("A11 intro==fixed 422", adv("R1", "p", [{"introduced": "1.0.0", "fixed": "1.0.0"}]), 422)
exp("A11 intro>fixed 422", adv("R1", "p", [{"introduced": "2.0.0", "fixed": "1.0.0"}]), 422)
exp("A11 intro>fixed numeric 422", adv("R1", "p", [{"introduced": "1.10.0", "fixed": "1.9.0"}]), 422)
exp("A11 missing fixed key 422", adv("R1", "p", [{"introduced": "1.0.0"}]), 422)
exp("A11 extra key in range 422", adv("R1", "p", [{"introduced": "1.0.0", "fixed": None, "x": 1}]), 422)
exp("A11 0 ranges 422", adv("R1", "p", []), 422)
exp("A11 11 ranges 422", adv("R1", "p", [{"introduced": None, "fixed": None}] * 11), 422)
exp("A11 10 ranges ok", adv("R1", "p", [{"introduced": None, "fixed": None}] * 10), 201)
rel("q", "1.0.0"); rel("q", "1.2.0"); rel("q", "1.1.0")
scan("d1", [("q", "1.0.0")], 0); scan("d2", [("q", "1.2.0")], 0)
adv("R2", "q", [{"introduced": "1.0.0", "fixed": "1.2.0"}])
ids = [(x["deployment_id"], x["advisory_id"]) for x in exposures()[1]["exposures"]]
check("A11 v==introduced inside, v==fixed outside", ids == [("d1", "R2")], ids)

# ---- A12 names
reset()
exp("A12 pkg 64 ok", rel("a" * 64, "1.0.0"), 201)
exp("A12 pkg 65 422", rel("a" * 65, "1.0.0"), 422)
exp("A12 pkg leading - 422", rel("-a", "1.0.0"), 422)
exp("A12 pkg upper 422", rel("Abc", "1.0.0"), 422)
exp("A12 pkg trailing newline 422", rel("abc\n", "1.0.0"), 422)
exp("A12 adv id 64 ok", adv("A" * 64, "p", [{"introduced": None, "fixed": None}]), 201)
exp("A12 adv id 65 422", adv("A" * 65, "p", [{"introduced": None, "fixed": None}]), 422)
exp("A12 adv id slash 422", adv("a/b", "p", [{"introduced": None, "fixed": None}]), 422)
exp("A12 adv id newline 422", adv("ab\n", "p", [{"introduced": None, "fixed": None}]), 422)

# ---- A13-A15
reset()
exp("A13 release 201", rel("p", "1.0.0"), 201)
exp("A13 dup 409", rel("p", "1.0.0"), 409, "already_released")
s, j = adv("A1", "p", [{"introduced": "1.0.0", "fixed": "1.2.0"}], 75, 120, 3)
check("A14 advisory body", s == 201 and j == {"advisory": {"advisory_id": "A1", "package": "p", "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}], "severity": 75, "likelihood": 120, "published_day": 3, "exploited_day": None}}, j)
exp("A14 dup advisory 409", adv("A1", "p", [{"introduced": None, "fixed": None}], day=3), 409, "already_exists")
exp("A14 sev 101", adv("A2", "p", [{"introduced": None, "fixed": None}], 101, day=3), 422)
exp("A14 sev -1", adv("A2", "p", [{"introduced": None, "fixed": None}], -1, day=3), 422)
exp("A14 sev true", adv("A2", "p", [{"introduced": None, "fixed": None}], True, day=3), 422)
exp("A14 lik 1001", adv("A2", "p", [{"introduced": None, "fixed": None}], 50, 1001, day=3), 422)
exp("A14 lik 1000 ok", adv("A2", "p", [{"introduced": None, "fixed": None}], 0, 1000, day=3), 201)
exp("A14 no-release package ok", adv("A3", "norel", [{"introduced": None, "fixed": None}], day=3), 201)
exp("A15 exploited 200", call("POST", "/advisories/A1/exploited", {"day": 4}, "F", key()), 200)
exp("A15 again 409", call("POST", "/advisories/A1/exploited", {"day": 4}, "F", key()), 409, "already_exploited")
exp("A15 extra field 422", call("POST", "/advisories/A2/exploited", {"day": 4, "x": 1}, "F", key()), 422)
exp("A15 GET advisory ops", call("GET", "/advisories/A1", tok="O"), 200)
exp("A15 GET unknown advisory 404", call("GET", "/advisories/ZZ", tok="O"), 404, "not_found")

# ---- A16/A17 scans & record
reset(); rel("b", "1.0.0"); rel("a", "2.0.0"); rel("a-x", "1.0.0"); rel("a0", "1.0.0")
s, j = call("GET", "/deployments/d1", tok="O")
check("A16 last_scan_day null before scan", j["deployment"]["last_scan_day"] is None and j["deployment"]["packages"] == [], j)
s, j = scan("d1", [("b", "1.0.0"), ("a0", "1.0.0"), ("a", "2.0.0"), ("a-x", "1.0.0")], 1)
order = [p["package"] for p in j["deployment"]["packages"]]
check("A17 package string order", order == sorted(order) and order == ["a", "a-x", "a0", "b"], order)
exp("A16 dup package 422", scan("d1", [("a", "2.0.0"), ("a", "2.0.0")], 1), 422)
exp("A16 unknown release 409", scan("d1", [("a", "9.9.9")], 1), 409, "unknown_release")
exp("A16 unknown package 409", scan("d1", [("zz", "1.0.0")], 1), 409, "unknown_release")
exp("A16 unknown deployment 404", scan("dx", [], 1), 404, "not_found")
s, j = scan("d1", [], 2)
check("A16 empty list runs nothing", s == 200 and j["deployment"]["packages"] == [] and j["deployment"]["last_scan_day"] == 2, j)
exp("A16 extra field in package 422", call("POST", "/deployments/d1/scans", {"day": 2, "packages": [{"package": "a", "version": "2.0.0", "x": 1}]}, "S", key()), 422)

# ---- A18 changes
reset(); rel("p", "1.0.0"); rel("p", "2.0.0"); scan("d1", [("p", "1.0.0")], 0)
adv("C1", "p", [{"introduced": None, "fixed": "2.0.0"}], 75, day=0)
exp("A18 change without fields 422", call("POST", "/deployments/d1/changes", {"day": 1}, "O", key()), 422)
exp("A18 change windows bad 422", call("POST", "/deployments/d1/changes", {"day": 1, "windows": []}, "O", key()), 422)
exp("A18 change unknown dep 404", call("POST", "/deployments/dx/changes", {"day": 1, "criticality": 2}, "O", key()), 404)
s, j = call("POST", "/deployments/d1/changes", {"day": 1, "criticality": 5, "windows": [1]}, "O", key())
check("A18 change applied", s == 200 and j["deployment"]["criticality"] == 5 and j["deployment"]["windows"] == [1], j)
e = exposures()[1]["exposures"][0]
check("A18 fix_by unchanged by change", e["fix_by"] == 30, e)
sm = call("GET", "/summary", tok="O")[1]
check("A18 risk uses new criticality", sm["risk"] == 5 * 75, sm)
s, j = call("POST", "/plans", {"day": 1, "slots": 5}, "O", key())
check("A18 plan uses new windows (day1 in [1])", s == 201 and len(j["plan"]["upgrades"]) == 1, j)

# ---- A19/A20 exposures
reset(); rel("p", "1.0.0"); rel("p", "1.1.0"); rel("p", "2.0.0")
scan("d1", [("p", "1.0.0")], 0)
for sev, add in [(90, 7), (89, 30), (70, 30), (69, 90), (40, 90), (39, 180), (0, 180), (100, 7)]:
    adv(f"S{sev:03}", "p", [{"introduced": None, "fixed": "2.0.0"}], sev, day=2)
es = {x["advisory_id"]: x for x in exposures(deployment_id="d1")[1]["exposures"]}
for sev, add in [(90, 7), (89, 30), (70, 30), (69, 90), (40, 90), (39, 180), (0, 180), (100, 7)]:
    x = es.get(f"S{sev:03}")
    check(f"A20 fix_by sev {sev}", x and x["opened_day"] == 2 and x["fix_by"] == 2 + add, x)
call("POST", "/releases", {"package": "z", "version": "1.0.0", "day": 9}, "F", key())
x = {y["advisory_id"]: y for y in exposures()[1]["exposures"]}
check("A20 overdue false at day==fix_by (9)", x["S090"]["overdue"] is False, x["S090"])
call("POST", "/releases", {"package": "z", "version": "1.0.1", "day": 10}, "F", key())
x = {y["advisory_id"]: y for y in exposures()[1]["exposures"]}
check("A20 overdue true at day fix_by+1", x["S090"]["overdue"] is True, x["S090"])
sm = call("GET", "/summary", tok="O")[1]
want = 3 * (90 * 5 + 89 + 70 + 69 + 40 + 39 + 0 + 100 * 5)
check("A23 summary risk / overdue", sm == {"day": 10, "open_exposures": 8, "overdue": 2, "exploited_open": 0, "risk": want}, (sm, want))
call("POST", "/advisories/S090/exploited", {"day": 10}, "F", key())
sm = call("GET", "/summary", tok="O")[1]
check("A23 exploited x10", sm["exploited_open"] == 1 and sm["risk"] == want + 3 * 90 * 5 * 9, sm)
# close, reopen
scan("d1", [("p", "2.0.0")], 11)
check("A19 closes on scan to fixed", exposures()[1]["exposures"] == [], exposures())
scan("d1", [("p", "1.1.0")], 12)
x = {y["advisory_id"]: y for y in exposures()[1]["exposures"]}
check("A19 reopen new opened_day/fix_by", x["S090"]["opened_day"] == 12 and x["S090"]["fix_by"] == 19 and x["S090"]["overdue"] is False and x["S090"]["exploited"] is True and x["S090"]["version"] == "1.1.0", x["S090"])
# opens via publication
reset(); rel("p", "1.0.0"); scan("d1", [("p", "1.0.0")], 0)
adv("P1", "p", [{"introduced": "1.0.0", "fixed": None}], 50, day=4)
x = exposures()[1]["exposures"]
check("A19 opens via publication day", len(x) == 1 and x[0]["opened_day"] == 4 and x[0]["fix_by"] == 94, x)

# ---- A21 listing
reset(deps=[{"deployment_id": i, "team_id": "t1", "criticality": 1, "windows": [0]} for i in ["d10", "d2", "D3", "d1"]])
rel("p", "1.0.0")
for d in ["d10", "d2", "D3", "d1"]: scan(d, [("p", "1.0.0")], 0)
for a in ["a2", "A1", "a10"]: adv(a, "p", [{"introduced": None, "fixed": None}])
s, j = exposures()
got = [(x["deployment_id"], x["advisory_id"]) for x in j["exposures"]]
want = sorted((d, a) for d in ["d10", "d2", "D3", "d1"] for a in ["a2", "A1", "a10"])
check("A21 order string", got == want and j["has_more"] is False, got[:6])
s, j = exposures(limit=5)
check("A21 limit 5 has_more", len(j["exposures"]) == 5 and j["has_more"] is True, j.get("has_more"))
last = j["exposures"][-1]; cur = f"{last['deployment_id']}/{last['advisory_id']}"
s, j2 = exposures(limit=500, after=cur)
check("A21 after exclusive continues", [(x["deployment_id"], x["advisory_id"]) for x in j2["exposures"]] == want[5:] and j2["has_more"] is False, cur)
s, j3 = exposures(after="d2/zzz")
check("A21 after non-existing pair", [(x["deployment_id"], x["advisory_id"]) for x in j3["exposures"]] == [w for w in want if w > ("d2", "zzz")], j3)
s, j4 = exposures(limit=12)
check("A21 exactly limit -> has_more false", len(j4["exposures"]) == 12 and j4["has_more"] is False, j4.get("has_more"))
for q, v in [("limit", "0"), ("limit", "501"), ("limit", "abc"), ("limit", "1.5"), ("after", "nope"), ("after", "a/b/c"), ("after", "/a"), ("after", "a/")]:
    exp(f"A21 {q}={v} 422", exposures(**{q: v}), 422)
exp("A21 limit 500 ok", exposures(limit=500), 200)
exp("A21 unknown dep 404", exposures(deployment_id="zz"), 404)
exp("A21 unknown query param", exposures(foo="1"), 422)  # reading: unnamed parameter; informational

# ---- A22 plans
reset(); rel("p", "1.0.0"); rel("p", "1.5.0"); rel("p", "2.0.0"); rel("r", "1.0.0")
scan("d1", [("p", "1.0.0"), ("r", "1.0.0")], 0); scan("d2", [("p", "1.0.0")], 0)
adv("X1", "p", [{"introduced": None, "fixed": "1.5.0"}], 80)
adv("X2", "p", [{"introduced": None, "fixed": "2.0.0"}], 30)
adv("X3", "r", [{"introduced": None, "fixed": None}], 99)  # no fix exists
exp("A22 slots 1001 422", call("POST", "/plans", {"day": 1, "slots": 1001}, "O", key()), 422)
exp("A22 slots -1 422", call("POST", "/plans", {"day": 1, "slots": -1}, "O", key()), 422)
s, j = call("POST", "/plans", {"day": 1, "slots": 0}, "O", key())
check("A22 slots 0 empty", s == 201 and j["plan"]["upgrades"] == [], j)
exp("A22 already_planned", call("POST", "/plans", {"day": 1, "slots": 3}, "O", key()), 409, "already_planned")
s, j = call("POST", "/plans", {"day": 3, "slots": 10}, "O", key())
ups = j["plan"]["upgrades"]
check("A22 day3: d1 window[0,3] in, d2 all; one per dep/pkg; no X3 upgrade", s == 201 and sorted((u["deployment_id"], u["package"]) for u in ups) == [("d1", "p"), ("d2", "p")], ups)
s, j = call("GET", "/deployments/d1", tok="O")
check("A22 plan changes no runs", j["deployment"]["packages"][0]["version"] == "1.0.0", j)
s, j = call("POST", "/plans", {"day": 4, "slots": 10}, "O", key())
check("A22 day4 d1 out of window", s == 201 and all(u["deployment_id"] != "d1" for u in j["plan"]["upgrades"]), j)

# ---- A24 idempotency
reset()
exp("A24 missing key 422", call("POST", "/releases", {"package": "p", "version": "1.0.0", "day": 0}, "F"), 422)
exp("A24 empty key 422", call("POST", "/releases", {"package": "p", "version": "1.0.0", "day": 0}, "F", ""), 422)
exp("A24 201-char key 422", call("POST", "/releases", {"package": "p", "version": "1.0.0", "day": 0}, "F", "k" * 201), 422)
exp("A24 200-char key ok", call("POST", "/releases", {"package": "p", "version": "1.0.0", "day": 0}, "F", "k" * 200), 201)
a = call("POST", "/releases", {"package": "p", "version": "1.0.1", "day": 2}, "F", "same")
b = call("POST", "/releases", {"package": "p", "version": "1.0.1", "day": 2}, "F", "same")
check("A24 replay same", a == b and a[0] == 201, (a, b))
exp("A24 diff body 409", call("POST", "/releases", {"package": "p", "version": "1.0.2", "day": 2}, "F", "same"), 409, "idempotency_key_reuse")
exp("A24 diff path 409", call("POST", "/advisories", {"package": "p", "version": "1.0.1", "day": 2}, "F", "same"), 409, "idempotency_key_reuse")
r1 = call("POST", "/releases", {"package": "p", "version": "1.0.1", "day": 2}, "F", "refused")
r2 = call("POST", "/releases", {"package": "p", "version": "1.0.1", "day": 2}, "F", "refused")
check("A24 refusal replayed", r1 == r2 and r1[0] == 409, (r1, r2))
call("POST", "/releases", {"package": "p", "version": "1.0.5", "day": 8}, "F", key())
check("A24 replay before stale", call("POST", "/releases", {"package": "p", "version": "1.0.1", "day": 2}, "F", "same") == a, "")
exp("A24 other caller same key independent", call("POST", "/deployments/d1/scans", {"day": 8, "packages": []}, "S", "same"), 200)
s1 = call("POST", "/releases", {"package": "p", "version": "3.0.0", "day": 8}, "F", "r422", hdr=None)
check("A24 key with body whitespace difference same JSON", call("POST", "/releases", raw=b'{"package":"p","version":"3.0.0","day":8}', tok="F", key="r422") == s1, "")
v1 = call("POST", "/releases", raw=b'{"package":"p","version":"0x"}', tok="F", key="bad422")
v2 = call("POST", "/releases", raw=b'{"package":"p","version":"0x"}', tok="F", key="bad422")
check("A24 422 body replay consistent", v1 == v2 and v1[0] == 422, (v1, v2))

# ---- A25 export/import
reset(); rel("p", "1.0.0"); scan("d1", [("p", "1.0.0")], 1); adv("E1", "p", [{"introduced": None, "fixed": None}], 95, day=2)
k_rel = "imp-key"; first = call("POST", "/releases", {"package": "p", "version": "1.1.0", "day": 3}, "F", k_rel)
s, doc = call("GET", "/_test/export")
before = (exposures()[1], call("GET", "/summary", tok="O")[1])
reset()
exp("A25 foreign doc 422", call("POST", "/_test/import", {"hello": 1}), 422)
exp("A25 foreign doc no change", call("GET", "/advisories/E1", tok="O"), 404)
exp("A25 import 204", call("POST", "/_test/import", doc), 204)
check("A25 same reads", (exposures()[1], call("GET", "/summary", tok="O")[1]) == before, "")
check("A25 key replay after import", call("POST", "/releases", {"package": "p", "version": "1.1.0", "day": 3}, "F", k_rel) == first, "")
exp("A25 stale after import", call("POST", "/releases", {"package": "p", "version": "1.2.0", "day": 2}, "F", key()), 409, "stale_time")
s, doc2 = call("GET", "/_test/export")
if isinstance(doc2, dict):
    bad = json.loads(json.dumps(doc2)); 
    k0 = next(iter(bad)); bad[k0] = "garbage"
    exp("A25 tampered own doc 422", call("POST", "/_test/import", bad), 422)
    exp("A25 tampered no change", call("GET", "/advisories/E1", tok="O"), 200)

# ---- A6 check order
reset()
exp("A6 bad token + bad body -> 401", call("POST", "/releases", raw=b"{", tok="zz", key=key()), 401)
exp("A6 team on ops path + bad body -> 403", call("POST", "/plans", raw=b"{", tok="T1", key=key()), 403)
exp("A6 unknown path id + bad body -> 404", call("POST", "/deployments/dx/scans", raw=b"{", tok="S", key=key()), 404)
exp("A6 bad body + no key -> 422", call("POST", "/releases", raw=b"{", tok="F"), 422)
call("POST", "/releases", {"package": "p", "version": "1.0.0", "day": 5}, "F", key())
exp("A6 stale + state conflict -> stale", call("POST", "/releases", {"package": "p", "version": "1.0.0", "day": 1}, "F", key()), 409, "stale_time")
exp("A6 team other dep on ops-only changes -> 403", call("POST", "/deployments/d2/changes", {"day": 5, "criticality": 1}, "T1", key()), 403)
exp("A6 403 before 404 unknown dep for team POST scans", call("POST", "/deployments/dx/scans", {"day": 5, "packages": []}, "T1", key()), 403)
exp("A4 error shape", (lambda r: (r[0], {"error": {"code": code(r[1]), "message": "x"}} if isinstance(r[1], dict) and isinstance(r[1].get("error", {}).get("message"), str) and set(r[1]) == {"error"} and set(r[1]["error"]) == {"code", "message"} else None))(call("GET", "/summary")), 401, "unauthenticated")
exp("A4 unknown route 404", call("GET", "/nope", tok="O"), 404)

print("TOTAL", len(RES), "FAIL", sum(1 for _, ok in RES if not ok))
