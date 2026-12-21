"""Play world_3's largest quarter of <profile> on service A (from source, own port, fresh data) and,
from day <first> on, save A's state just before each simulator POST /plans (GET /_test/export,
outside the simulator's timing) with the simulator's own plan body. No timing here: the files
are timed later by rev_burst_files.py, a few days per chunk.

    rev_save_w3.py <stage-src> <port> <profile> <seed> <first-day> <out-folder>
Writes <out-folder>/day-<d>.json = {"day", "sim_body", "export": <export body>}. Run with the
kickoff .venv Python. The service is stopped by its own handle (and at REV_DEADLINE seconds)."""
import json, os, pathlib, subprocess, sys, tempfile, threading
REPO = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "tools"))
import loss                                     # noqa: E402
sys.path.insert(0, str(loss.TEST_DIR))
import world_3 as sim                           # noqa: E402

src, port, profile, seed, first, out = sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), pathlib.Path(sys.argv[6])
out.mkdir(parents=True, exist_ok=True)
orig = sim.Http._timed


def timed(self, method, path, **kw):
    if method.upper() == "POST" and path.split("?")[0] == "/plans":
        body = kw.get("json")
        if isinstance(body, dict) and body.get("day", -1) >= first:
            exp = self.client.get("/_test/export", headers=kw.get("headers"), timeout=60)
            (out / f"day-{body['day']}.json").write_text(json.dumps({"day": body["day"], "sim_body": body, "auth": (kw.get("headers") or {}).get("Authorization"), "profile": profile,
                                                                     "export": exp.json()}), encoding="utf-8")
            print("saved day", body["day"], "slots", body["slots"], flush=True)
    return orig(self, method, path, **kw)


sim.Http._timed = timed
p = subprocess.Popen([sys.executable, "-m", "app"], cwd=src, env={**os.environ, "PORT": str(port),
     "DATA_DIR": tempfile.mkdtemp(prefix="rev-s3-")}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
watch = threading.Timer(float(os.environ.get("REV_DEADLINE", "275")), lambda: (print("DEADLINE", flush=True), p.kill()))
watch.daemon = True; watch.start()
try:
    loss.wait_healthy(f"http://127.0.0.1:{port}", 60)
    entry = loss.play(sim, f"http://127.0.0.1:{port}", seed, "largest", 3, profile)
    print(profile, "seed", seed, json.dumps(entry)[:500])
finally:
    p.kill(); p.wait(10); print("stopped service pid", p.pid)
