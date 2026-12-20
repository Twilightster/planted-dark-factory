"""Starts stage-2 from source (Popen, real PID) on PORT with a fresh DATA_DIR, runs tools/dash_check.py --setup
at 1280 and 390 px with the kickoff venv python, stops the service by PID.
Usage: python run_dash.py <stage-2 folder> <port> <venv python> <shots dir> <out file>"""
import os, subprocess, sys, tempfile, time, urllib.request
src, port, vpy, shots, out = sys.argv[1:6]
data = tempfile.mkdtemp(prefix="rev-s2g3-dash-")
env = {**os.environ, "PORT": port, "DATA_DIR": data, "HOST": "127.0.0.1"}; env.pop("PLAN_POLICY", None)
p = subprocess.Popen([sys.executable, "-m", "app"], cwd=src, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print(f"started pid {p.pid} on {port}, data {data}", flush=True)
try:
    for _ in range(100):
        try:
            if urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2).status == 200: break
        except Exception: time.sleep(0.1)
    tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "tools", "dash_check.py")
    with open(out, "w", encoding="utf-8") as f:
        r = subprocess.run([vpy, tool, "--base", f"http://127.0.0.1:{port}", "--setup", "--widths", "1280,390", "--shots", shots],
                           stdout=f, stderr=subprocess.STDOUT, timeout=240)
    print("dash_check exit", r.returncode, flush=True)
finally:
    p.kill(); p.wait(10); print(f"stopped pid {p.pid}", flush=True)
