"""Runs inside the container (python, stdlib). Phase 'write' makes one record of each stage-4 kind and saves the reads;
phase 'read' (after docker kill + start) reads again, replays the keys and compares. Usage: python - write|read < this file."""
import json, sys, urllib.request, urllib.error
B = "http://127.0.0.1:8080"; OUT = "/tmp/rev-before.json"


def call(m, p, body=None, tok=None, k=None):
    h = {"Content-Type": "application/json"}
    if tok: h["Authorization"] = "Bearer " + tok
    if k: h["Idempotency-Key"] = k
    r = urllib.request.Request(B + p, method=m, headers=h, data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(r, timeout=5) as x: return [x.status, json.loads(x.read() or b"null")]
    except urllib.error.HTTPError as e: return [e.code, json.loads(e.read() or b"null")]


F, S, O, T1, T2 = "feed-tok", "scan-tok", "ops-tok", "tok-t1", "tok-t2"
G = {"teams": [{"team_id": "t1", "token": T1}, {"team_id": "t2", "token": T2}],
     "deployments": [{"deployment_id": d, "team_id": t, "criticality": c, "windows": [0, 1, 2, 3, 4, 5, 6]}
                     for d, t, c in (("d1", "t1", 3), ("d2", "t2", 5), ("d3", "t1", 1))],
     "feed_token": F, "scanner_token": S, "ops_token": O}
pk = lambda v: [{"ecosystem": "wren", "package": "libz", "version": v}]
W = [("POST", "/releases", {"ecosystem": "wren", "package": "libz", "version": "1.0.0", "day": 0}, F, "w1"),
     ("POST", "/releases", {"ecosystem": "wren", "package": "libz", "version": "1.1.0", "day": 0}, F, "w2"),
     ("POST", "/releases", {"ecosystem": "wren", "package": "libz", "version": "1.2.0", "day": 0}, F, "w3"),
     ("POST", "/deployments/d1/scans", {"day": 1, "packages": pk("1.0.0")}, S, "w4"),
     ("POST", "/deployments/d2/scans", {"day": 2, "packages": pk("1.0.0")}, S, "w5"),
     ("POST", "/advisories", {"advisory_id": "A1", "ecosystem": "wren", "package": "libz", "ranges": [{"introduced": None, "fixed": "1.1.0"}],
                              "severity": 75, "likelihood": 120, "day": 3}, F, "w6"),
     ("POST", "/advisories", {"advisory_id": "A2", "ecosystem": "wren", "package": "libz", "ranges": [{"introduced": None, "fixed": "1.2.0"}],
                              "severity": 40, "likelihood": 50, "day": 4}, F, "w7"),
     ("POST", "/advisories/A1/amendments", {"day": 12, "severity": 85}, F, "w8"),
     ("POST", "/advisories/A2/withdrawal", {"day": 13}, F, "w9"),
     ("POST", "/advisories/A1/exploited", {"day": 14, "since": 9}, F, "w10"),
     ("POST", "/deployments/d1/scans", {"day": 10, "packages": pk("1.2.0")}, S, "w11"),
     ("POST", "/deployments/d1/scans", {"day": 6, "packages": pk("1.1.0")}, S, "w12"),
     ("POST", "/acceptances", {"deployment_id": "d2", "advisory_id": "A1", "until": 40, "day": 15}, T2, "w13"),
     ("POST", "/yanks", {"ecosystem": "wren", "package": "libz", "version": "1.1.0", "day": 15}, F, "w14"),
     ("POST", "/freezes", {"deployment_id": "d3", "from": 20, "until": 22, "day": 15}, O, "w15"),
     ("POST", "/plans", {"day": 16, "slots": 3}, O, "w16"),
     ("POST", "/advisories/A1/amendments", {"day": 17, "severity": 85}, F, "w17")]


def reads():
    return {q: call("GET", q, tok=O) for q in ("/exposures?limit=500", "/exposures?limit=500&as_of=5", "/exposures?limit=500&as_of=8",
            "/exposures?limit=500&as_of=15&known=14", "/summary", "/summary?as_of=12", "/advisories/A1", "/advisories/A2",
            "/deployments/d1", "/deployments/d1?as_of=7", "/deployments/d2", "/deployments/d3")}


if sys.argv[1] == "write":
    print("reset", call("POST", "/_test/reset", G))
    ans = {}
    for m, p, b, t, k in W:
        ans[k] = call(m, p, b, t, k); print(k, p, ans[k][0], flush=True)
    json.dump({"ans": ans, "reads": reads()}, open(OUT, "w"))
else:
    before = json.load(open(OUT)); bad = 0
    now = json.loads(json.dumps(reads()))
    for q, v in before["reads"].items():
        ok = now[q] == v; bad += not ok; print(("SAME " if ok else "DIFF ") + q, "" if ok else (v, now[q]))
    for m, p, b, t, k in W:
        r = call(m, p, b, t, k); ok = r == before["ans"][k]; bad += not ok
        print(("SAME " if ok else "DIFF ") + "replay " + k, r[0], "" if ok else (before["ans"][k], r))
    print("BAD", bad)
