"""Time 50-in-flight bursts on saved world_3 states (from rev_save_w3.py), the same bursts as
rev_time_w3.py: for each day file, import the state into service B (own port, fresh data, outside
timing) and send 6 x POST /plans + 22 x GET /summary + 22 x GET /exposures?limit=500 at once,
first with {"day": d, "slots": 1000}, then (on a fresh import) with the simulator's own body.

    rev_burst_files.py <stage-src> <port> <state-folder> <first-day> <last-day> <out.jsonl>
Run with the kickoff .venv Python. B is stopped by its own handle (and at REV_DEADLINE seconds)."""
import json, os, pathlib, subprocess, sys, tempfile, threading, time
import http.client

src, port, folder, first, last, out = sys.argv[1], int(sys.argv[2]), pathlib.Path(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]


def call(method, path, body=None, headers=None, timeout=20):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    h = dict(headers or {})
    data = None
    if body is not None:
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    t0 = time.perf_counter()
    try:
        conn.request(method, path, body=data, headers=h)
        r = conn.getresponse(); r.read(); status = r.status
    except Exception:                            # noqa: BLE001
        status = -1
    dt = time.perf_counter() - t0
    conn.close()
    return status, dt


def burst(day, plan_body, auth):
    jobs = [("POST", "/plans", plan_body)] * 6 + [("GET", "/summary", None)] * 22 + [("GET", "/exposures?limit=500", None)] * 22
    res = [None] * len(jobs)
    gate = threading.Barrier(len(jobs))

    def run(i, job):
        h = {"Authorization": auth}
        if job[0] == "POST":
            h["Idempotency-Key"] = f"rev-{day}-{i}-{time.perf_counter_ns()}"
        gate.wait()
        res[i] = (job[0] + " " + job[1].split("?")[0], *call(job[0], job[1], job[2], h))

    ts = [threading.Thread(target=run, args=(i, j)) for i, j in enumerate(jobs)]
    [t.start() for t in ts]; [t.join(60) for t in ts]
    plans = [r for r in res if r and r[0] == "POST /plans"]
    return {"plan_max": max(r[2] for r in plans), "all_max": max(r[2] for r in res if r),
            "statuses": sorted({f"{r[0]} {r[1]}" for r in res if r}),
            "plan_201_time": [round(r[2], 3) for r in plans if r[1] == 201]}


auth = os.environ.get("REV_AUTH", "Bearer tok-ops")
p = subprocess.Popen([sys.executable, "-m", "app"], cwd=src, env={**os.environ, "PORT": str(port),
     "DATA_DIR": tempfile.mkdtemp(prefix="rev-s3b-")}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
watch = threading.Timer(float(os.environ.get("REV_DEADLINE", "275")), lambda: (print("DEADLINE", flush=True), p.kill()))
watch.daemon = True; watch.start()
log = open(out, "a", encoding="utf-8")
try:
    for _ in range(300):
        try:
            if call("GET", "/health", timeout=1)[0] == 200:
                break
        except Exception:                        # noqa: BLE001
            pass
        time.sleep(0.2)
    for day in range(first, last + 1):
        f = folder / f"day-{day}.json"
        if not f.exists():
            continue
        doc = json.loads(f.read_text(encoding="utf-8"))
        raw = json.dumps(doc["export"]).encode()
        only = os.environ.get("REV_BURSTS", "s1000,sim").split(",")   # e.g. REV_BURSTS=s1000 for slots-1000 repeats
        for name, body in (("s1000", {"day": day, "slots": 1000}), ("sim", doc["sim_body"])):
            if name not in only:
                continue
            st, _ = call("POST", "/_test/import", raw, None, 120)
            if st != 204:
                print("import", day, st, flush=True); continue
            got = burst(day, body, doc.get("auth") or auth)
            got.update({"profile": doc.get("profile", "standard"), "day": day, "burst": name, "slots": body["slots"]})
            log.write(json.dumps(got) + "\n"); log.flush()
            print("day", day, name, "slots", body["slots"], "plan_max %.3f all_max %.3f" % (got["plan_max"], got["all_max"]), got["statuses"], flush=True)
finally:
    p.kill(); p.wait(10); print("stopped service pid", p.pid)
