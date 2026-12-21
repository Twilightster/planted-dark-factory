"""Paired comparison of c8 and c10 on extra quarters: same seed and profile for both, baseline from c10's starting policy.
usage: wide.py <stage> <seed> [<seed> ...]"""
import json, os, subprocess, sys, tempfile, time, importlib, socket, inspect
KIT="/tmp/kit/repo"; STAGE=int(sys.argv[1]); SEEDS=[int(x) for x in sys.argv[2:]]
sys.path.insert(0, os.path.join(KIT,"challenges","exposure","test"))
import held
def free():
    s=socket.socket(); s.bind(("127.0.0.1",0)); p=s.getsockname()[1]; s.close(); return p
def start(run, policy=None):
    port=free(); env={k:v for k,v in os.environ.items() if not (k.startswith("PLAN") or k=="READ_TIMEOUT")}
    env.update(PORT=str(port),HOST="127.0.0.1",DATA_DIR=tempfile.mkdtemp(prefix="expw"),PYTHONDONTWRITEBYTECODE="1")
    if run=="c10":
        if policy: env["PLAN_POLICY"]=policy
        cmd=[sys.executable,"-m","app"]; cwd=f"/tmp/c10s{STAGE}/stage-{STAGE}"
    else:
        if policy: env["PLANNER"]=policy
        cmd=[sys.executable,"-m","exposure"]; cwd=f"/tmp/pkg/full-c8/stage-{STAGE}/app"
    p=subprocess.Popen(cmd,cwd=cwd,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for _ in range(150):
        try: socket.create_connection(("127.0.0.1",port),timeout=0.2).close(); break
        except OSError: time.sleep(0.1)
    return p, f"http://127.0.0.1:{port}"
def play(run, seed, profile, policy=None):
    w=importlib.import_module(f"world_{STAGE}")
    q=w.make_quarter(seed, profile=profile) if profile else w.make_quarter(seed)
    p,url=start(run,policy); h=w.Http(url); e={}
    try:
        n=len(inspect.signature(w.World).parameters)
        world=w.World(q,h,STAGE) if n>=3 else w.World(q,h); r=world.play(); w.audit(world); e["loss"]=r.loss
    except Exception as x:
        e["broke"]=f"{type(x).__name__}: {x}"[:200]
    e["slowest"]=round(h.slowest,3)
    try: h.close()
    except Exception: pass
    p.kill(); return e
w=importlib.import_module(f"world_{STAGE}"); profs=[p for p in getattr(w,"PROFILES",[None]) if (not os.environ.get("ONLY") or p in os.environ["ONLY"].split(","))]
out=open(f"wide-s{STAGE}.jsonl","a")
for seed in SEEDS:
    for prof in profs:
        b=play("c10",seed,prof,"baseline"); a=play("c8",seed,prof); c=play("c10",seed,prof)
        base=b.get("loss")
        row=dict(stage=STAGE,seed=seed,profile=prof,baseline=base,c8=a,c10=c,
                 c8_score=held.quarter_score(a["loss"],base) if ("loss" in a and base) else 0.0,
                 c10_score=held.quarter_score(c["loss"],base) if ("loss" in c and base) else 0.0)
        out.write(json.dumps(row)+"\n"); out.flush()
        print(seed,prof,"base",base,"c8",a.get("loss",a.get("broke")),row["c8_score"],a["slowest"],"c10",c.get("loss",c.get("broke")),row["c10_score"],c["slowest"],flush=True)
