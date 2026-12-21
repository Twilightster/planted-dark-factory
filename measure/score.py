"""Independent loss measurement of a closed c10 stage folder with the organizers' simulator.
usage: c10_score.py <stage> [policy]   (policy = service's PLAN_POLICY value; default = unset)"""
import json, os, subprocess, sys, tempfile, time, importlib, socket, inspect
KIT="/tmp/kit/repo"; STAGE=int(sys.argv[1]); POL=sys.argv[2] if len(sys.argv)>2 else None
APP=f"/tmp/c10s{STAGE}/stage-{STAGE}"
sys.path.insert(0, os.path.join(KIT,"challenges","exposure","test"))
import held
BASE={}
for l in open("/mnt/user-data/uploads/Desktop/dark-factory-team/submit-c8/measure/baseline.jsonl"):
    j=json.loads(l); BASE[(j["stage"],j["seed"],j["profile"])]=j["starting_policy_loss"]
def free():
    s=socket.socket(); s.bind(("127.0.0.1",0)); p=s.getsockname()[1]; s.close(); return p
def start(policy=None):
    port=free(); env={k:v for k,v in os.environ.items() if not k.startswith("PLAN_")}
    env.update(PORT=str(port),HOST="127.0.0.1",DATA_DIR=tempfile.mkdtemp(prefix="expc10"),PYTHONDONTWRITEBYTECODE="1")
    if policy: env["PLAN_POLICY"]=policy
    p=subprocess.Popen([sys.executable,"-m","app"],cwd=APP,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    for _ in range(150):
        try: socket.create_connection(("127.0.0.1",port),timeout=0.2).close(); break
        except OSError: time.sleep(0.1)
    return p, f"http://127.0.0.1:{port}"
def play(seed, profile, policy=None):
    w=importlib.import_module(f"world_{STAGE}")
    q=w.make_quarter(seed, profile=profile) if profile else w.make_quarter(seed)
    p,url=start(policy); h=w.Http(url); e={}
    t0=time.time()
    try:
        n=len(inspect.signature(w.World).parameters)
        world=w.World(q,h,STAGE) if n>=3 else w.World(q,h); r=world.play(); w.audit(world); e["loss"]=r.loss
    except Exception as x:
        e["broke"]=f"{type(x).__name__}: {x}"[:300]
    e.update(slowest=round(h.slowest,3),calls=h.calls,seconds=round(time.time()-t0,1))
    try: h.close()
    except Exception: pass
    p.kill(); return e
w=importlib.import_module(f"world_{STAGE}"); profs=list(getattr(w,"PROFILES",[None]))
runs=[(s,profs[i%len(profs)]) for i,s in enumerate((9101,9202,9303))]
if STAGE==4 and "interrupted" in profs: runs.append((9404,"interrupted"))
if POL: runs=runs[:1]
out=open(f"c10-s{STAGE}.jsonl","a"); scores=[]
for seed,prof in runs:
    e=play(seed,prof,POL); base=BASE.get((STAGE,seed,prof)); sc=held.quarter_score(e["loss"],base) if ("loss" in e and base) else 0.0
    e.update(stage=STAGE,seed=seed,profile=prof,planner=POL or "default",baseline_loss=base,score=sc); out.write(json.dumps(e)+"\n"); out.flush(); print(e,flush=True); scores.append(sc)
if not POL: print("stage",STAGE,"mean score %.1f"%(sum(scores)/len(scores)))
