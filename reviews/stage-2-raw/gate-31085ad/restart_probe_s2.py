"""Stage-2 restart probe, run inside the container: python restart_probe_s2.py before|after
before: one keyed POST for every kind of record stage 2 keeps (releases in all four ecosystems, a refused duplicate,
advisories in two ecosystems, scans, exploited, change, token, freeze, yank, a refused yank, plan), plus reads.
after (following docker kill + docker start): every key repeats its first answer byte for byte, reads are equal,
and the state holds (old token 401, yank still refused already_yanked, freeze still keeps d1 out, stale day refused)."""
import json, sys, urllib.request, urllib.error
B = "http://127.0.0.1:8080"


def call(m, p, body=None, tok=None, key=None):
    h = {"Content-Type": "application/json"}
    if tok: h["Authorization"] = "Bearer " + tok
    if key: h["Idempotency-Key"] = key
    r = urllib.request.Request(B + p, method=m, headers=h, data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(r, timeout=5) as x: s, t = x.status, x.read()
    except urllib.error.HTTPError as e: s, t = e.code, e.read()
    return [s, (json.loads(t) if t else None)]


W = [0, 1, 2, 3, 4, 5, 6]
CALLS = [
    ("rh1", "/releases", {"ecosystem": "heron", "package": "libz", "version": "1.0", "day": 1}, "F"),
    ("rh2", "/releases", {"ecosystem": "heron", "package": "libz", "version": "2.0", "day": 1}, "F"),
    ("rh3", "/releases", {"ecosystem": "heron", "package": "libz", "version": "3.0", "day": 1}, "F"),
    ("rw1", "/releases", {"ecosystem": "wren", "package": "libw", "version": "1.0.0", "day": 1}, "F"),
    ("rw2", "/releases", {"ecosystem": "wren", "package": "libw", "version": "2.0.0", "day": 1}, "F"),
    ("rc1", "/releases", {"ecosystem": "crane", "package": "libc", "version": "1.0-1", "day": 1}, "F"),
    ("rp1", "/releases", {"package": "libp", "version": "1.0.0", "day": 1}, "F"),
    ("rp2", "/releases", {"package": "libp", "version": "2.0.0", "day": 1}, "F"),
    ("dup", "/releases", {"ecosystem": "heron", "package": "libz", "version": "2.0.0", "day": 1}, "F"),
    ("ah", "/advisories", {"advisory_id": "H1", "ecosystem": "heron", "package": "libz", "ranges": [{"introduced": "1.0", "fixed": "2.0"}],
                           "severity": 80, "likelihood": 10, "day": 2}, "F"),
    ("ap", "/advisories", {"advisory_id": "P1", "package": "libp", "ranges": [{"introduced": None, "fixed": "2.0.0"}],
                           "severity": 60, "likelihood": 10, "day": 2}, "F"),
    ("s1", "/deployments/d1/scans", {"day": 2, "packages": [{"ecosystem": "heron", "package": "libz", "version": "1.0"},
                                                            {"package": "libp", "version": "1.0.0"}]}, "S"),
    ("s2", "/deployments/d2/scans", {"day": 2, "packages": [{"ecosystem": "heron", "package": "libz", "version": "1.0"},
                                                            {"ecosystem": "wren", "package": "libw", "version": "1.0.0"}]}, "S"),
    ("x1", "/advisories/H1/exploited", {"day": 3}, "F"),
    ("c1", "/deployments/d2/changes", {"day": 3, "criticality": 5}, "O"),
    ("t1", "/tokens", {"team_id": "t1", "token": "T1b", "day": 3}, "O"),
    ("f1", "/freezes", {"deployment_id": "d1", "from": 4, "until": 9, "day": 3}, "O"),
    ("y1", "/yanks", {"ecosystem": "heron", "package": "libz", "version": "2.0", "day": 3}, "F"),
    ("ydup", "/yanks", {"ecosystem": "heron", "package": "libz", "version": "2.0.0", "day": 3}, "F"),
    ("p1", "/plans", {"day": 4, "slots": 3}, "O"),
]
READS = ["/deployments/d1", "/deployments/d2", "/exposures", "/summary", "/advisories/H1", "/advisories/P1"]

if sys.argv[1] == "before":
    print("reset", call("POST", "/_test/reset", {"teams": [{"team_id": "t1", "token": "T1"}, {"team_id": "t2", "token": "T2"}],
          "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": W},
                          {"deployment_id": "d2", "team_id": "t2", "criticality": 2, "windows": W}],
          "feed_token": "F", "scanner_token": "S", "ops_token": "O"})[0])
    out = {k: call("POST", p, b, t, "k-" + k) for k, p, b, t in CALLS}
    out["reads"] = [call("GET", r, tok="O") for r in READS]
    json.dump(out, open("/tmp/before-s2.json", "w"))
    for k, p, b, t in CALLS: print(k, out[k][0], json.dumps(out[k][1])[:160])
else:
    before = json.load(open("/tmp/before-s2.json"))
    bad = 0
    for k, p, b, t in CALLS:
        got = call("POST", p, b, t, "k-" + k); ok = got == before[k]; bad += not ok
        print(k, "replay-same" if ok else f"DIFF {got} vs {before[k]}")
    for r, w in zip(READS, before["reads"]):
        g = call("GET", r, tok="O"); ok = g == w; bad += not ok
        print("read", r, "same" if ok else f"DIFF {g} vs {w}")
    checks = [
        ("old team token 401", call("GET", "/deployments/d1", tok="T1")[0] == 401),
        ("new team token 200", call("GET", "/deployments/d1", tok="T1b")[0] == 200),
        ("yank still refused already_yanked", call("POST", "/yanks", {"ecosystem": "heron", "package": "libz", "version": "2.0", "day": 5}, "F", "k-y2")[1].get("error", {}).get("code") == "already_yanked"),
        ("stale day refused", call("POST", "/releases", {"package": "libq", "version": "1.0.0", "day": 2}, "F", "k-stale")[1].get("error", {}).get("code") == "stale_time"),
    ]
    pl = call("POST", "/plans", {"day": 5, "slots": 3}, "O", "k-p5")
    ups = pl[1]["plan"]["upgrades"] if pl[0] == 201 else None
    checks.append(("plan day 5: 201, d1 frozen (no upgrade), no upgrade to yanked heron libz 2.0",
                   ups is not None and all(u["deployment_id"] != "d1" for u in ups)
                   and not any(u.get("ecosystem") == "heron" and u["version"] == "2.0" for u in ups)))
    for name, ok in checks:
        bad += not ok; print("state", name, "ok" if ok else "FAIL")
    print("plan day 5:", json.dumps(pl)[:300])
    print("BAD", bad)
