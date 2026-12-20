"""Reviewer probe for fc05056: GET /summary keeps its figures; every change that §11's figures rest on must show.

Usage: python summary_cache_probe.py <stage-1 folder> <port>
Starts the service itself (Popen, real PID), restarts it once, stops it by PID. Before each change the
summary is read (so a kept copy exists), then the change, then the summary is compared with figures
worked out here from §11: risk = sum of criticality x severity, x10 when exploited, x5 when day > fix_by.
"""
import json, os, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
src, port = sys.argv[1], sys.argv[2]
os.environ["BASE"] = f"http://127.0.0.1:{port}"
import h1
from h1 import call, check, key, rel, adv, scan, reset

data = tempfile.mkdtemp(prefix="rev-sumcache-")
proc = None


def start():
    global proc
    env = {**os.environ, "PORT": port, "DATA_DIR": data, "HOST": "127.0.0.1"}
    proc = subprocess.Popen([sys.executable, "-m", "app"], cwd=src, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        try:
            if call("GET", "/health")[0] == 200:
                return
        except Exception:
            pass
        time.sleep(0.1)
    raise SystemExit("not healthy")


def stop():
    proc.kill(); proc.wait(10)
    print(f"stopped pid {proc.pid}", flush=True)


def summ():
    s, j = call("GET", "/summary", tok="O")
    assert s == 200, (s, j)
    return j


def fixby(dep, aid):
    s, j = call("GET", f"/exposures?deployment_id={dep}", tok="O")
    for e in j["exposures"]:
        if e["advisory_id"] == aid:
            return e["fix_by"]
    raise KeyError((dep, aid, j))


def want(name, day, exps):
    """exps: [(crit, severity, exploited, fix_by)] of the open exposures."""
    risk = over = expl = 0
    for crit, sev, ex, due in exps:
        w = crit * sev
        if ex: w *= 10; expl += 1
        if day > due: w *= 5; over += 1
        risk += w
    exp_ = {"day": day, "open_exposures": len(exps), "overdue": over, "exploited_open": expl, "risk": risk}
    got = summ()
    check(name, got == exp_, f"got {json.dumps(got)} want {json.dumps(exp_)}")


start()
print(f"started pid {proc.pid} on {port}, data {data}", flush=True)
try:
    reset()  # d1 crit 3 windows [0,3]; d2 crit 2 every day
    rel("p", "1.0.0"); rel("p", "2.0.0")
    scan("d1", [("p", "1.0.0")], 0); scan("d2", [("p", "1.0.0")], 0)
    want("C0 nothing open", 0, [])
    adv("A", "p", [{"introduced": None, "fixed": "2.0.0"}], sev=75, day=0)
    fa = fixby("d1", "A")
    want("C1 publication opens two", 0, [(3, 75, False, fa), (2, 75, False, fa)])
    call("POST", "/advisories/A/exploited", {"day": 1}, "F", key())
    want("C2 exploited mark", 1, [(3, 75, True, fa), (2, 75, True, fa)])
    call("POST", "/deployments/d2/changes", {"day": 1, "criticality": 5}, "O", key())
    want("C3 criticality change", 1, [(3, 75, True, fa), (5, 75, True, fa)])
    call("POST", "/deployments/d2/changes", {"day": 1, "windows": [1]}, "O", key())
    want("C3b windows-only change leaves figures", 1, [(3, 75, True, fa), (5, 75, True, fa)])
    scan("d2", [("p", "2.0.0")], 2)
    want("C4 scan closes one", 2, [(3, 75, True, fa)])
    scan("d2", [("p", "1.0.0")], 2)
    want("C5 scan opens again", 2, [(3, 75, True, fa), (5, 75, True, fixby("d2", "A"))])
    fa2 = fixby("d2", "A")
    rel("q", "1.0.0", day=fa)          # day = fix_by of d1's exposure: not overdue yet
    want("C6 day = fix_by, nothing overdue", fa, [(3, 75, True, fa), (5, 75, True, fa2)])
    rel("q", "1.0.1", day=fa + 1)      # only the day moves on
    want("C7 a new day alone makes it overdue", fa + 1, [(3, 75, True, fa), (5, 75, True, fa2)])
    s, _ = rel("q", "1.0.2", day=fa + 50)  # refused? no: a release at a higher day is accepted
    d = fa + 50
    s2, _ = call("POST", "/releases", {"package": "q", "version": "1.0.2", "day": d + 5}, "F", key())
    want("C8 a refused write (already_released) leaves the day", d, [(3, 75, True, fa), (5, 75, True, fa2)])
    summ()
    stop(); start()
    want("C9 after a restart", d, [(3, 75, True, fa), (5, 75, True, fa2)])
    s, doc = call("GET", "/_test/export", tok="O")
    check("C10 export 200", s == 200, s)
    reset()
    want("C11 after reset", 0, [])
    s, j = call("POST", "/_test/import", doc, "O")
    check("C12 import accepted", s in (200, 204), (s, j))
    want("C13 after import", d, [(3, 75, True, fa), (5, 75, True, fa2)])
    adv("B", "p", [{"introduced": None, "fixed": "2.0.0"}], sev=40, day=d)
    fb1, fb2 = fixby("d1", "B"), fixby("d2", "B")
    want("C14 publication after import", d, [(3, 75, True, fa), (5, 75, True, fa2), (3, 40, False, fb1), (5, 40, False, fb2)])
finally:
    stop()
fails = [c for c, ok in h1.RES if not ok]
print(f"TOTAL {len(h1.RES)} checks, {len(fails)} failed {fails}")
