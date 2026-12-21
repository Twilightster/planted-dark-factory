"""Stage-3 restart probe, run inside the container: python restart_probe_s3.py before|after|before-floor|after-floor

before: one keyed POST for every kind of record stage 3 keeps (releases with and without requires in
wren, heron and plain, a release refused for requiring its own package, a refused duplicate, advisories,
scans on three days so the end-of-day past has history, exploited, change, token, freeze, yank, plan),
then reads of the present and of every past day (as_of 0..5) on /exposures, /summary, /deployments/d1|d2.
after (following docker kill + docker start): every key repeats its first answer byte for byte, every
read and every as_of read is equal, as_of above the highest day is still 422, the old token 401, stale
day refused, and a new plan keeps api's requirement (api 2.0.0 on d1 only together with libz 2.0.0).
before-floor: a stage-2 service started here from /t/stage-2 (own port, own data) takes requests up to
day 9 and is exported; the document is imported into the stage-3 service (POST /_test/import).
after-floor (following docker kill + docker start): as_of 8 and 0 still 422 on the three reads, 9 200.
"""
import json, os, subprocess, sys, time, urllib.request, urllib.error
B = "http://127.0.0.1:8080"


def call(m, p, body=None, tok=None, key=None, base=B, raw=None):
    h = {"Content-Type": "application/json"}
    if tok: h["Authorization"] = "Bearer " + tok
    if key: h["Idempotency-Key"] = key
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
    r = urllib.request.Request(base + p, method=m, headers=h, data=data)
    try:
        with urllib.request.urlopen(r, timeout=10) as x: s, t = x.status, x.read()
    except urllib.error.HTTPError as e: s, t = e.code, e.read()
    return [s, (json.loads(t) if t else None)]


W = [0, 1, 2, 3, 4, 5, 6]
RESET = {"teams": [{"team_id": "t1", "token": "T1"}, {"team_id": "t2", "token": "T2"}],
         "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": W},
                         {"deployment_id": "d2", "team_id": "t2", "criticality": 2, "windows": W}],
         "feed_token": "F", "scanner_token": "S", "ops_token": "O"}
ANY = {"introduced": None, "fixed": None}
CALLS = [
    ("rz1", "/releases", {"ecosystem": "wren", "package": "libz", "version": "1.0.0", "day": 1}, "F"),
    ("rz2", "/releases", {"ecosystem": "wren", "package": "libz", "version": "2.0.0", "day": 1}, "F"),
    ("ra1", "/releases", {"ecosystem": "wren", "package": "api", "version": "1.0.0", "day": 1,
                          "requires": [{"package": "libz", "range": {"introduced": "1.0.0", "fixed": None}}]}, "F"),
    ("ra2", "/releases", {"ecosystem": "wren", "package": "api", "version": "2.0.0", "day": 1,
                          "requires": [{"package": "libz", "range": {"introduced": "2.0.0", "fixed": None}}]}, "F"),
    ("rself", "/releases", {"ecosystem": "wren", "package": "app", "version": "1.0.0", "day": 1,
                            "requires": [{"package": "app", "range": ANY}]}, "F"),
    ("rh1", "/releases", {"ecosystem": "heron", "package": "hz", "version": "1.0", "day": 1}, "F"),
    ("rh2", "/releases", {"ecosystem": "heron", "package": "hz", "version": "2.0", "day": 1}, "F"),
    ("rp1", "/releases", {"package": "libp", "version": "1.0.0", "day": 1, "requires": []}, "F"),
    ("dup", "/releases", {"ecosystem": "wren", "package": "libz", "version": "1.0.0", "day": 1}, "F"),
    ("aw", "/advisories", {"advisory_id": "W1", "ecosystem": "wren", "package": "api",
                           "ranges": [{"introduced": None, "fixed": "2.0.0"}], "severity": 80, "likelihood": 10, "day": 2}, "F"),
    ("ah", "/advisories", {"advisory_id": "H1", "ecosystem": "heron", "package": "hz",
                           "ranges": [{"introduced": "1.0", "fixed": "2.0"}], "severity": 60, "likelihood": 10, "day": 2}, "F"),
    ("s1", "/deployments/d1/scans", {"day": 2, "packages": [{"ecosystem": "wren", "package": "api", "version": "1.0.0"},
                                                            {"ecosystem": "wren", "package": "libz", "version": "1.0.0"}]}, "S"),
    ("s2", "/deployments/d2/scans", {"day": 2, "packages": [{"ecosystem": "heron", "package": "hz", "version": "1.0"}]}, "S"),
    ("x1", "/advisories/W1/exploited", {"day": 3}, "F"),
    ("c1", "/deployments/d2/changes", {"day": 3, "criticality": 5}, "O"),
    ("t1", "/tokens", {"team_id": "t1", "token": "T1b", "day": 3}, "O"),
    ("s3", "/deployments/d1/scans", {"day": 3, "packages": [{"ecosystem": "wren", "package": "api", "version": "1.0.0"},
                                                            {"ecosystem": "wren", "package": "libz", "version": "1.0.0"},
                                                            {"ecosystem": "heron", "package": "hz", "version": "1.0"}]}, "S"),
    ("f1", "/freezes", {"deployment_id": "d2", "from": 5, "until": 9, "day": 4}, "O"),
    ("y1", "/yanks", {"ecosystem": "heron", "package": "hz", "version": "2.0", "day": 4}, "F"),
    ("s4", "/deployments/d2/scans", {"day": 4, "packages": [{"ecosystem": "heron", "package": "hz", "version": "1.0"},
                                                            {"package": "libp", "version": "1.0.0"}]}, "S"),
    ("p1", "/plans", {"day": 5, "slots": 3}, "O"),
]
READS = ["/deployments/d1", "/deployments/d2", "/exposures", "/summary", "/advisories/W1", "/releases/wren/api/2.0.0"]
PAST = [p + "?as_of=%d" % d for d in range(0, 6) for p in ("/exposures", "/summary", "/deployments/d1", "/deployments/d2")]
STATE = "/tmp/before-s3.json"

mode = sys.argv[1]
if mode == "before":
    print("reset", call("POST", "/_test/reset", RESET)[0])
    out = {k: call("POST", p, b, t, "k-" + k) for k, p, b, t in CALLS}
    out["reads"] = [call("GET", r, tok="O") for r in READS + PAST]
    json.dump(out, open(STATE, "w"))
    for k, p, b, t in CALLS: print(k, out[k][0], json.dumps(out[k][1])[:150])
    for r, g in zip(READS + PAST, out["reads"]): print("read", r, g[0], json.dumps(g[1])[:110])
elif mode == "after":
    before = json.load(open(STATE))
    bad = 0
    for k, p, b, t in CALLS:
        got = call("POST", p, b, t, "k-" + k); ok = got == before[k]; bad += not ok
        print(k, "replay-same" if ok else f"DIFF {got} vs {before[k]}")
    for r, w in zip(READS + PAST, before["reads"]):
        g = call("GET", r, tok="O"); ok = g == w; bad += not ok
        print("read", r, "same" if ok else f"DIFF {g} vs {w}")
    checks = [
        ("as_of 6 (above the highest day 5) still 422", call("GET", "/exposures?as_of=6", tok="O")[0] == 422),
        ("old team token 401", call("GET", "/deployments/d1", tok="T1")[0] == 401),
        ("new team token 200", call("GET", "/deployments/d1", tok="T1b")[0] == 200),
        ("stale day refused", (call("POST", "/releases", {"package": "libq", "version": "1.0.0", "day": 4}, "F", "k-stale")[1] or {}).get("error", {}).get("code") == "stale_time"),
    ]
    pl = call("POST", "/plans", {"day": 6, "slots": 5}, "O", "k-p6")
    ups = pl[1]["plan"]["upgrades"] if pl[0] == 201 else None
    d1 = {(u.get("ecosystem"), u["package"]): u["version"] for u in (ups or []) if u["deployment_id"] == "d1"}
    checks.append(("plan day 6: 201, api 2.0.0 on d1 only together with libz 2.0.0, nothing on frozen d2",
                   ups is not None and (d1.get(("wren", "api")) != "2.0.0" or d1.get(("wren", "libz")) == "2.0.0")
                   and all(u["deployment_id"] != "d2" for u in ups)))
    for name, ok in checks:
        bad += not ok; print("state", name, "ok" if ok else "FAIL")
    print("plan day 6:", json.dumps(pl)[:400])
    print("BAD", bad)
elif mode == "before-floor":
    env = dict(os.environ, PORT="8090", DATA_DIR="/tmp/s2data-probe")
    p = subprocess.Popen([sys.executable, "-m", "app"], cwd="/t/stage-2", env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    S2 = "http://127.0.0.1:8090"
    try:
        for _ in range(100):
            try:
                if call("GET", "/health", base=S2)[0] == 200: break
            except Exception: pass
            time.sleep(0.2)
        print("s2 reset", call("POST", "/_test/reset", RESET, base=S2)[0])
        print("s2 release", call("POST", "/releases", {"package": "libz", "version": "1.0.0", "day": 1}, "F", "f1", base=S2)[0])
        print("s2 advisory", call("POST", "/advisories", {"advisory_id": "H1", "package": "libz", "ranges": [{"introduced": None, "fixed": "2.0.0"}],
                                                        "severity": 90, "likelihood": 10, "day": 2}, "F", "f2", base=S2)[0])
        print("s2 scan", call("POST", "/deployments/d1/scans", {"day": 9, "packages": [{"package": "libz", "version": "1.0.0"}]}, "S", "f3", base=S2)[0])
        h = {"Authorization": "Bearer O"}
        with urllib.request.urlopen(urllib.request.Request(S2 + "/_test/export", headers=h), timeout=10) as x: doc = x.read()
    finally:
        p.kill(); p.wait(10); print("stopped stage-2 service pid", p.pid)
    print("import", call("POST", "/_test/import", raw=doc, tok="O")[0])
    for d in (0, 8, 9):
        print("as_of", d, [call("GET", r + "?as_of=%d" % d, tok="O")[0] for r in ("/exposures", "/summary", "/deployments/d1")])
else:
    bad = 0
    for d, want in ((0, 422), (8, 422), (9, 200)):
        got = [call("GET", r + "?as_of=%d" % d, tok="O")[0] for r in ("/exposures", "/summary", "/deployments/d1")]
        ok = got == [want] * 3; bad += not ok
        print("as_of", d, got, "ok" if ok else "FAIL want %d" % want)
    print("BAD", bad)
