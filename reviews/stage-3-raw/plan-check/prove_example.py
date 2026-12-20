"""Proof of tools/plan_check_s3.py on the stage-3 "Plans" example (libz/api/worker).
Builds the example on a service from source (API only), takes GET /_test/export, then judges
hand-written plan answers, plus the service's own plans for 3 and 2 slots (information only).
    python prove_example.py <stage-src> <port> <out-dir>"""
import json, os, subprocess, sys, tempfile, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "tools"))
from plan_check_s3 import State, check
src, port, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
B = f"http://127.0.0.1:{port}"
p = subprocess.Popen([sys.executable, "-m", "app"], cwd=src, env={**os.environ, "PORT": str(port),
     "DATA_DIR": tempfile.mkdtemp(prefix="rev-plancheck-")}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
def call(m, path, body=None, tok=None, k=[0]):
    k[0] += 1; h = {"Content-Type": "application/json", "Idempotency-Key": f"pc{k[0]}"}
    if tok: h["Authorization"] = "Bearer " + tok
    r = urllib.request.Request(B + path, method=m, headers=h, data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(r, timeout=5) as x: return x.status, json.loads(x.read() or b"null")
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"null")
def rng(i, f): return {"introduced": i, "fixed": f}
def rel(pkg, ver, req=()):
    st, b = call("POST", "/releases", {"ecosystem": "wren", "package": pkg, "version": ver, "day": 0,
                 "requires": [{"package": q, "range": r} for q, r in req]}, "F")
    assert st == 201, (st, b)
def up(pkg, ver): return {"deployment_id": "d1", "ecosystem": "wren", "package": pkg, "version": ver}
bad = 0
try:
    for _ in range(100):
        try: urllib.request.urlopen(B + "/health", timeout=1); break
        except Exception: time.sleep(0.05)
    call("POST", "/_test/reset", {"teams": [{"team_id": "t1", "token": "T1"}], "deployments": [
        {"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": [0, 1, 2, 3, 4, 5, 6]}],
        "feed_token": "F", "scanner_token": "S", "ops_token": "O"})
    for v in ("1.0.0", "1.1.0", "2.0.0"): rel("libz", v)
    rel("api", "1.0.0", [("libz", rng(None, "1.1.0"))]); rel("worker", "1.0.0", [("libz", rng(None, "1.1.0"))])
    rel("api", "2.0.0", [("libz", rng("1.1.0", None))]); rel("worker", "2.0.0", [("libz", rng("1.1.0", "2.0.0"))])
    st, _ = call("POST", "/advisories", {"ecosystem": "wren", "package": "libz", "advisory_id": "A1",
                 "ranges": [rng(None, "1.1.0")], "severity": 75, "likelihood": 120, "day": 0}, "F"); assert st == 201
    st, _ = call("POST", "/deployments/d1/scans", {"day": 0, "packages": [{"ecosystem": "wren", "package": n,
                 "version": "1.0.0"} for n in ("api", "libz", "worker")]}, "S"); assert st == 200
    own = {s: call("POST", "/plans", {"day": 0, "slots": s}, "O") for s in (3, 2)}
    st, doc = call("GET", "/_test/export", tok="O"); assert st == 200
    json.dump(doc, open(os.path.join(out, "export-example.json"), "w"), indent=1)
    state = State.from_export(doc)
    triple = [up("api", "2.0.0"), up("worker", "2.0.0"), up("libz", "1.1.0")]
    cases = [  # (name, slots, upgrades, expected prefix: None = lawful)
        ("3 slots, the triple", 3, triple, None),
        ("3 slots, []", 3, [], "rule 4"),
        ("2 slots, []", 2, [], None),
        ("3 slots, the triple with libz 2.0.0 for 1.1.0", 3, triple[:2] + [up("libz", "2.0.0")], "rule 3 s3"),
        ("4 slots, the triple plus libz 2.0.0", 4, triple + [up("libz", "2.0.0")], "rule 3 s2"),
        ("3 slots, libz 1.1.0 alone", 3, [up("libz", "1.1.0")], "rule 3 s3"),
        ("2 slots, api 2.0.0 + libz 1.1.0", 2, [up("api", "2.0.0"), up("libz", "1.1.0")], "rule 3 s3"),
        ("2 slots, the triple", 2, triple, "rule 3 s2"),
        ("4 slots, the triple", 4, triple, None),
        ("1 slot, []", 1, [], None),
    ]
    for name, s, ups, want in cases:
        body = {"plan": {"day": 0, "slots": s, "upgrades": ups}}
        got = check(state, body)
        ok = (got is None) if want is None else (got is not None and got.startswith(want))
        bad += not ok
        print(("PASS" if ok else "FAIL"), f"{name}: expected {want or 'LAWFUL'}; checker: {got or 'LAWFUL'}")
    for s, (st, body) in own.items():
        print(f"INFO service plan at {s} slots ({st}): {json.dumps(body)} -> checker: {check(state, body) or 'LAWFUL'}")
finally:
    p.kill(); p.wait(10); print("stopped service pid", p.pid)
print("FAILED", bad)
sys.exit(1 if bad else 0)
