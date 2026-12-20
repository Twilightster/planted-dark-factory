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

