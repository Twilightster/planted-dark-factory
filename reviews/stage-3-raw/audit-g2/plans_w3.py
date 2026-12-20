"""Play one world_3 quarter (tools/loss.py's play) against a service from source and judge every
plan it makes with tools/plan_check_s3.py: after each 201 POST /plans, GET /_test/export (outside
the simulator's timing) and check(export, plan). Run with the kickoff .venv Python.
    plans_w3.py <stage-src> <port> <profile> <seed> <out.jsonl>"""
import json, os, pathlib, subprocess, sys, tempfile, time
REPO = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "tools"))
import loss                                     # noqa: E402
from plan_check_s3 import State, check          # noqa: E402
sys.path.insert(0, str(loss.TEST_DIR))
import world_3 as sim                           # noqa: E402
src, port, profile, seed, out = sys.argv[1], int(sys.argv[2]), sys.argv[3], int(sys.argv[4]), sys.argv[5]
url = f"http://127.0.0.1:{port}"
log = open(out, "w", encoding="utf-8")
counts = {"plans": 0, "lawful": 0, "broken": 0, "upgrades": 0}
orig = sim.Http._timed
def timed(self, method, path, **kw):
    resp = orig(self, method, path, **kw)
    if method.upper() == "POST" and path.split("?")[0] == "/plans" and resp.status_code == 201:
        exp = self.client.get("/_test/export", headers=kw.get("headers"), timeout=60)
        body = resp.json()
        verdict = check(State.from_export(exp.json()), body) if exp.status_code == 200 else f"export {exp.status_code}"
        counts["plans"] += 1; counts["upgrades"] += len(body["plan"]["upgrades"])
        counts["lawful" if verdict is None else "broken"] += 1
        log.write(json.dumps({"plan": body["plan"], "verdict": verdict}) + "\n"); log.flush()
        if verdict is not None:
            print("BROKEN day", body["plan"]["day"], "slots", body["plan"]["slots"], verdict[:600], flush=True)
    return resp
sim.Http._timed = timed
p = subprocess.Popen([sys.executable, "-m", "app"], cwd=src, env={**os.environ, "PORT": str(port),
     "DATA_DIR": tempfile.mkdtemp(prefix="rev-g2-w3-")}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    loss.wait_healthy(url, 60)
    entry = loss.play(sim, url, seed, "default", 3, profile)
    print(profile, "seed", seed, json.dumps(entry)[:700])
finally:
    p.kill(); p.wait(10); print("stopped service pid", p.pid)
print(profile, "seed", seed, "PLANS", json.dumps(counts))
