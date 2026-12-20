import json, sys, urllib.request
B = "http://127.0.0.1:8080"
def call(m, p, body=None, tok=None, key=None):
    h = {"Content-Type": "application/json"}
    if tok: h["Authorization"] = "Bearer " + tok
    if key: h["Idempotency-Key"] = key
    r = urllib.request.Request(B + p, method=m, headers=h, data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(r, timeout=5) as x: s, t = x.status, x.read()
    except urllib.error.HTTPError as e: s, t = e.code, e.read()
    return s, (json.loads(t) if t else None)
phase = sys.argv[1]
if phase == "before":
    print(call("POST", "/_test/reset", {"teams": [{"team_id": "t1", "token": "T1"}],
        "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 3]}],
        "feed_token": "F", "scanner_token": "S", "ops_token": "O"}))
    out = {}
    out["rel"] = call("POST", "/releases", {"package": "libz", "version": "1.0.0", "day": 1}, "F", "k-rel")
    out["rel2"] = call("POST", "/releases", {"package": "libz", "version": "1.2.0", "day": 1}, "F", "k-rel2")
    out["adv"] = call("POST", "/advisories", {"advisory_id": "A1", "package": "libz", "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}], "severity": 75, "likelihood": 120, "day": 2}, "F", "k-adv")
    out["scan"] = call("POST", "/deployments/d1/scans", {"day": 3, "packages": [{"package": "libz", "version": "1.0.0"}]}, "S", "k-scan")
    out["dup"] = call("POST", "/releases", {"package": "libz", "version": "1.0.0", "day": 3}, "F", "k-dup")
    out["exp"] = call("POST", "/advisories/A1/exploited", {"day": 4}, "F", "k-exp")
    out["chg"] = call("POST", "/deployments/d1/changes", {"day": 4, "criticality": 5}, "O", "k-chg")
    out["tok"] = call("POST", "/tokens", {"team_id": "t1", "token": "T1b", "day": 4}, "O", "k-tok")
    out["plan"] = call("POST", "/plans", {"day": 7, "slots": 3}, "O", "k-plan")
    out["reads"] = [call("GET", "/deployments/d1", tok="O"), call("GET", "/exposures", tok="O"), call("GET", "/summary", tok="O"), call("GET", "/advisories/A1", tok="O")]
    json.dump(out, open("/tmp/before.json", "w")); print(json.dumps(out)[:1500])
else:
    before = json.load(open("/tmp/before.json"))
    bodies = {"rel": ("/releases", {"package": "libz", "version": "1.0.0", "day": 1}, "F"),
      "rel2": ("/releases", {"package": "libz", "version": "1.2.0", "day": 1}, "F"),
      "adv": ("/advisories", {"advisory_id": "A1", "package": "libz", "ranges": [{"introduced": "1.0.0", "fixed": "1.2.0"}], "severity": 75, "likelihood": 120, "day": 2}, "F"),
      "scan": ("/deployments/d1/scans", {"day": 3, "packages": [{"package": "libz", "version": "1.0.0"}]}, "S"),
      "dup": ("/releases", {"package": "libz", "version": "1.0.0", "day": 3}, "F"),
      "exp": ("/advisories/A1/exploited", {"day": 4}, "F"),
      "chg": ("/deployments/d1/changes", {"day": 4, "criticality": 5}, "O"),
      "tok": ("/tokens", {"team_id": "t1", "token": "T1b", "day": 4}, "O"),
      "plan": ("/plans", {"day": 7, "slots": 3}, "O")}
    bad = 0
    for k, (p, b, t) in bodies.items():
        got = list(call("POST", p, b, t, "k-" + k))
        ok = got == before[k]; bad += not ok
        print(k, "replay-same" if ok else f"DIFF {got} vs {before[k]}")
    reads = [list(x) for x in [call("GET", "/deployments/d1", tok="O"), call("GET", "/exposures", tok="O"), call("GET", "/summary", tok="O"), call("GET", "/advisories/A1", tok="O")]]
    for g, w in zip(reads, before["reads"]):
        ok = g == w; bad += not ok
        print("read", "same" if ok else f"DIFF {g} vs {w}")
    print("old team token:", call("GET", "/deployments/d1", tok="T1")[0], "new:", call("GET", "/deployments/d1", tok="T1b")[0])
    print("stale after restart:", call("POST", "/releases", {"package": "libz", "version": "9.0.0", "day": 6}, "F", "k-new")[0])
    print("BAD", bad)
