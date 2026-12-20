"""Runs tools/dash_check.py against mock_dash.py in each mode. Starts and stops each mock by its PID."""
import os, subprocess, sys, time, urllib.request
here = os.path.dirname(os.path.abspath(__file__)); repo = os.path.abspath(os.path.join(here, "..", "..", ".."))
py = sys.argv[1]; port = sys.argv[2]; modes = sys.argv[3:] or ["good", "nofilter", "early", "wrongstate"]
for mode in modes:
    p = subprocess.Popen([sys.executable, os.path.join(here, "mock_dash.py"), port, mode])
    try:
        for _ in range(50):
            try: urllib.request.urlopen(f"http://127.0.0.1:{port}/dashboard", timeout=2); break
            except Exception: time.sleep(0.1)
        shots = os.path.join(here, f"shots-{mode}") if mode == "good" else None
        cmd = [py, os.path.join(repo, "tools", "dash_check.py"), "--base", f"http://127.0.0.1:{port}"] + (["--shots", shots] if shots else [])
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
        open(os.path.join(here, f"{mode}.txt"), "w").write(r.stdout + r.stderr)
        print(mode, "exit", r.returncode, "|", (r.stdout.strip().splitlines() or ["?"])[-1])
    finally:
        p.kill(); p.wait(10); print(f"stopped mock pid {p.pid}")
