"""Time POST /plans with 50 requests in flight on world_3's largest quarter (Reviewer, stage 3).

    rev_time_w3.py <stage-src> <portA> <portB> <profile> <seed> <every-n-days> <out.jsonl>

Service A (fresh data) plays world_3's largest quarter of <profile> through tools/loss.py's play,
unchanged and untimed by this script. Every n-th day, just before the simulator's own POST /plans,
A's state is copied (GET /_test/export -> POST /_test/import, outside any timing) to service B
(own port, fresh data), and B takes two bursts of 50 requests sent at once, each burst on a fresh
copy of the same state:
  burst "s1000": 6 x POST /plans {"day": d, "slots": 1000}, 22 x GET /summary, 22 x GET /exposures?limit=500
  burst "sim":   the same with the simulator's own plan body (its slots)
Each answer is timed from send to the last byte, independently, by its own thread and connection.
Writes one JSON line per burst and prints the slowest plan and the slowest answer per burst.
Run with the kickoff .venv Python. Both services are stopped by their own process handles.
"""
import http.client, json, os, pathlib, subprocess, sys, tempfile, threading, time
REPO = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "tools"))
import loss                                     # noqa: E402
sys.path.insert(0, str(loss.TEST_DIR))
import world_3 as sim                           # noqa: E402

src, pa, pb, profile, seed, every, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], int(sys.argv[5]), int(sys.argv[6]), sys.argv[7]
log = open(out, "w", encoding="utf-8")


def call(port, method, path, body=None, headers=None, timeout=20):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    h = dict(headers or {})
    data = None
    if body is not None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    t0 = time.perf_counter()
    try:
        conn.request(method, path, body=data, headers=h)
        r = conn.getresponse(); raw = r.read(); status = r.status
    except Exception as e:                       # noqa: BLE001
        raw, status = str(e).encode(), -1
    dt = time.perf_counter() - t0
    conn.close()
    return status, raw, dt


def burst(day, plan_body, headers):
    jobs = [("POST", "/plans", plan_body)] * 6 + [("GET", "/summary", None)] * 22 + [("GET", "/exposures?limit=500", None)] * 22
    res = [None] * len(jobs)
    gate = threading.Barrier(len(jobs))

    def run(i, job):
        gate.wait()
        h = dict(headers, **({"Idempotency-Key": f"rev-{day}-{i}-{time.perf_counter_ns()}"} if job[0] == "POST" else {}))
        res[i] = (job[0] + " " + job[1].split("?")[0], *call(pb, job[0], job[1], job[2], h)[::2])

    ts = [threading.Thread(target=run, args=(i, j)) for i, j in enumerate(jobs)]
    [t.start() for t in ts]; [t.join(60) for t in ts]
    plans = [r for r in res if r and r[0] == "POST /plans"]
    return {"plan_max": max(r[2] for r in plans), "all_max": max(r[2] for r in res if r),
            "statuses": sorted({f"{r[0]} {r[1]}" for r in res if r}),
            "plan_201_time": [round(r[2], 3) for r in plans if r[1] == 201]}


headers_seen = {}
orig = sim.Http._timed


def timed(self, method, path, **kw):
    if method.upper() == "POST" and path.split("?")[0] == "/plans":
        body = kw.get("json")
        day = body["day"] if isinstance(body, dict) else None
        if day is not None and day % every == 0:
            hdr = {k: v for k, v in (kw.get("headers") or {}).items() if k.lower() == "authorization"}
            exp = self.client.get("/_test/export", headers=kw.get("headers"), timeout=60)
            doc = exp.content
            for name, pbody in (("s1000", {"day": day, "slots": 1000}), ("sim", body)):
                st, raw, _ = call(pb, "POST", "/_test/import", doc, None, 120)
                if st != 204:
                    print("import", st, raw[:200], flush=True); continue
                got = burst(day, pbody, hdr)
                got.update({"profile": profile, "day": day, "burst": name, "slots": pbody["slots"]})
                log.write(json.dumps(got) + "\n"); log.flush()
                print(profile, "day", day, name, "slots", pbody["slots"], "plan_max %.3f all_max %.3f" % (got["plan_max"], got["all_max"]), got["statuses"], flush=True)
    return orig(self, method, path, **kw)


sim.Http._timed = timed
procs = []
for port in (pa, pb):
    procs.append(subprocess.Popen([sys.executable, "-m", "app"], cwd=src, env={**os.environ, "PORT": str(port),
                 "DATA_DIR": tempfile.mkdtemp(prefix="rev-t3-")}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
def _deadline():
    print("DEADLINE reached: services stopped, the play ends here", flush=True)
    for p in procs:
        p.kill()


watch = threading.Timer(float(os.environ.get("REV_DEADLINE", "265")), _deadline); watch.daemon = True; watch.start()
try:
    loss.wait_healthy(f"http://127.0.0.1:{pa}", 60); loss.wait_healthy(f"http://127.0.0.1:{pb}", 60)
    entry = loss.play(sim, f"http://127.0.0.1:{pa}", seed, "largest", 3, profile)
    print(profile, "seed", seed, json.dumps(entry)[:600])
finally:
    for p in procs:
        p.kill(); p.wait(10); print("stopped service pid", p.pid)
