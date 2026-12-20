"""Reviewer step 2, stage 2: over-limit bodies, restart of every record kind from source, and own probes.
Usage: python s2_audit_probe.py <stage-2 folder> <port> <restart_probe_s2.py>
Starts `python -m app` (Popen, real PID) with a fresh DATA_DIR, kills it hard (TerminateProcess) for the restart,
starts it again on the same folder, and stops it by PID at the end.
A  over-limit: Content-Length above 2 MiB (DECISIONS: 422 at once, connection closed) on every stage-2 POST, the
   body never sent; 20 stalled 10 MiB declarations held open while /health is called (DECISIONS A27: others < 1 s).
B  restart: the gate's restart_probe_s2.py, pointed at this port, before and after a hard kill.
C  own probes: (1) 20 wren writings of one version at once (build metadata); (2) one key, two freeze bodies raced;
   (3) half a body then the client hangs up, then the same key with the whole body.
"""
import json, os, socket, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error
src, port, rp = sys.argv[1], int(sys.argv[2]), sys.argv[3]
B = f"http://127.0.0.1:{port}"
DATA = tempfile.mkdtemp(prefix="rev-s2-audit-")
P = [None]
fails = []


def start():
    env = {**os.environ, "PORT": str(port), "DATA_DIR": DATA, "HOST": "127.0.0.1"}; env.pop("PLAN_POLICY", None)
    P[0] = subprocess.Popen([sys.executable, "-m", "app"], cwd=src, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(200):
        try:
            urllib.request.urlopen(B + "/health", timeout=1); print("started pid", P[0].pid, flush=True); return
        except Exception: time.sleep(0.05)
    raise SystemExit("service did not start")


def stop():
    P[0].kill(); P[0].wait(10); print("stopped pid", P[0].pid, flush=True)


def call(m, p, body=None, tok=None, k=None):
    h = {"Content-Type": "application/json"}
    if tok: h["Authorization"] = "Bearer " + tok
    if k: h["Idempotency-Key"] = k
    r = urllib.request.Request(B + p, method=m, headers=h, data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.urlopen(r, timeout=5) as x: return x.status, json.loads(x.read() or b"null")
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"null")


def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name, str(info)[:220], flush=True)
    if not ok: fails.append(name)


def declared(path, n, tok="F", wait=True):
    s = socket.create_connection(("127.0.0.1", port), timeout=5)
    s.sendall((f"POST {path} HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nAuthorization: Bearer {tok}\r\n"
               f"Idempotency-Key: big-{path}-{n}\r\nContent-Length: {n}\r\n\r\n").encode())
    if not wait: return s
    t = time.time(); data = b""
    try:
        while True:
            c = s.recv(65536)
            if not c: break
            data += c
            if b"\r\n\r\n" in data and b"}" in data: break
    except socket.timeout: pass
    s.close()
    return data.split(b"\r\n", 1)[0].decode(errors="replace"), time.time() - t, data[-160:].decode(errors="replace")


W = [0, 1, 2, 3, 4, 5, 6]
RESET = {"teams": [{"team_id": "t1", "token": "T1"}, {"team_id": "t2", "token": "T2"}],
         "deployments": [{"deployment_id": "d1", "team_id": "t1", "criticality": 3, "windows": W},
                         {"deployment_id": "d2", "team_id": "t2", "criticality": 2, "windows": W}],
         "feed_token": "F", "scanner_token": "S", "ops_token": "O"}

start()
try:
    # A: over-limit bodies
    print("reset", call("POST", "/_test/reset", RESET)[0])
    for path, tok in [("/releases", "F"), ("/advisories", "F"), ("/yanks", "F"), ("/freezes", "O"),
                      ("/deployments/d1/scans", "S"), ("/plans", "O")]:
        line, dt, tail = declared(path, 3 * 1024 * 1024 + 1, tok)
        check(f"A1 {path} declares 3 MiB+1, sends nothing -> refused within 3 s", " 422 " in line and dt < 3, f"{line} in {dt:.3f}s {tail!r}")
    held = [declared("/yanks", 10 * 1024 * 1024 + i, "F", wait=False) for i in range(20)]
    times = []
    for _ in range(20):
        t = time.time(); st = urllib.request.urlopen(B + "/health", timeout=5).status; times.append(time.time() - t)
    check("A2 20 stalled 10 MiB yanks held open: 20 /health calls each < 1 s", max(times) < 1.0, f"max {max(times):.3f}s")
    for s in held: s.close()
    line, dt, _ = declared("/releases", 2 * 1024 * 1024, "F")
    check("A3 exactly 2 MiB declared is not refused for its size at once (waits for the body)", " 422 " not in line or dt > 1, f"{line!r} after {dt:.3f}s")

    # C1: 20 wren writings of one version at once
    w = [f"1.0.0+b{i}" for i in range(19)] + ["1.0.0"]
    res = [None] * 20
    def rel(i): res[i] = call("POST", "/releases", {"ecosystem": "wren", "package": "librace", "version": w[i], "day": 0}, "F", f"race-{i}")
    th = [threading.Thread(target=rel, args=(i,)) for i in range(20)]
    [t.start() for t in th]; [t.join() for t in th]
    codes = sorted(r[0] for r in res)
    check("C1 20 wren writings of 1.0.0 (+build) at once -> one 201, nineteen 409 already_released",
          codes == [201] + [409] * 19 and all(r[1]["error"]["code"] == "already_released" for r in res if r[0] == 409), codes)
    # C2: one key, two freeze bodies raced
    res2 = [None] * 10
    def frz(i): res2[i] = call("POST", "/freezes", {"deployment_id": "d1", "from": 1 + i % 2, "until": 3, "day": 0}, "O", "frz-race")
    th = [threading.Thread(target=frz, args=(i,)) for i in range(10)]
    [t.start() for t in th]; [t.join() for t in th]
    ok201 = [r for r in res2 if r[0] == 201]; reuse = [r for r in res2 if r[0] == 409 and r[1]["error"]["code"] == "idempotency_key_reuse"]
    check("C2 one key, two freeze bodies raced -> every 201 identical, the rest idempotency_key_reuse, nothing else",
          len(ok201) >= 1 and len(ok201) + len(reuse) == 10 and all(r == ok201[0] for r in ok201), [r[0] for r in res2])
    # C3: half a body, client hangs up, then same key whole
    body = json.dumps({"ecosystem": "crane", "package": "libhalf", "version": "1.0-1", "day": 0}).encode()
    s = socket.create_connection(("127.0.0.1", port), timeout=5)
    s.sendall((f"POST /releases HTTP/1.1\r\nHost: x\r\nContent-Type: application/json\r\nAuthorization: Bearer F\r\n"
               f"Idempotency-Key: half\r\nContent-Length: {len(body)}\r\n\r\n").encode() + body[:len(body) // 2]); s.close()
    time.sleep(0.5)
    c3 = call("POST", "/releases", json.loads(body), "F", "half")
    c3b = call("POST", "/releases", {"ecosystem": "crane", "package": "libhalf", "version": "1.0-1", "day": 0}, "F", "half-other")
    check("C3 half a body then hang-up records nothing: the same key whole -> 201; another key -> 409 already_released",
          c3[0] == 201 and c3b[0] == 409, (c3, c3b))
finally:
    stop()

# B: restart of every record kind, from source
txt = open(rp, encoding="utf-8").read().replace("http://127.0.0.1:8080", B).replace("/tmp/before-s2.json", os.path.join(DATA, "..", "rev-before-s2.json").replace("\\", "/"))
copy = os.path.join(tempfile.gettempdir(), "rev_restart_probe_port.py"); open(copy, "w", encoding="utf-8").write(txt)
start()
try:
    out = subprocess.run([sys.executable, copy, "before"], capture_output=True, text=True, timeout=60).stdout
    print("B before:\n" + out)
finally:
    P[0].kill(); P[0].wait(10); print("hard-killed pid", P[0].pid, flush=True)
start()
try:
    out = subprocess.run([sys.executable, copy, "after"], capture_output=True, text=True, timeout=60).stdout
    print("B after:\n" + out)
    check("B restart probe after a hard kill: BAD 0", out.strip().endswith("BAD 0"), out.strip().splitlines()[-1] if out.strip() else "no output")
finally:
    stop()
print(f"FAILED {len(fails)} {fails}")
