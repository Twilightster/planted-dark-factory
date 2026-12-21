"""Context size and token totals per seat session: numbers only, no transcript text."""
import json, os, sys, glob, datetime
home = os.path.expanduser("~")
def ts(s):
    try: return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception: return None
out = []
projs = list(sys.argv[1:])
P1 = "C--Users-HP-Desktop-df26-band-work-result-p1"
if P1 not in projs: projs.append(P1)
for proj in projs:
    files = sorted(glob.glob(os.path.join(home, ".claude", "projects", proj, "*.jsonl")))
    starts = []
    rows = {}
    for f in files:
        rs = []
        for line in open(f, encoding="utf-8", errors="replace"):
            try: j = json.loads(line)
            except Exception: continue
            c = 1 if (j.get("subtype") == "compact_boundary" or j.get("isCompactSummary")) else 0
            m = j.get("message") or {}
            u = m.get("usage") if isinstance(m, dict) else None
            t = ts(j.get("timestamp") or "")
            rs.append((t, c, u, (m.get("model") if isinstance(m, dict) else "") or "", (m.get("id") if isinstance(m, dict) else None)))
        rows[f] = rs
        tt = [r[0] for r in rs if r[0]]
        if tt: starts.append(min(tt))
    if not starts: continue
    t0 = min(starts)
    for hours in (3.2, 99):
        for f, rs in rows.items():
            tot = dict(input=0, cache_write=0, cache_read=0, output=0); n = 0; mx = 0; comp = 0; model = ""; seen = set()
            for t, c, u, mod, mid in rs:
                if t and (t - t0).total_seconds() > hours * 3600: continue
                comp += c
                if not u: continue
                if mid and mid in seen: continue
                if mid: seen.add(mid)
                i = u.get("input_tokens") or 0; cw = u.get("cache_creation_input_tokens") or 0; cr = u.get("cache_read_input_tokens") or 0; o = u.get("output_tokens") or 0
                tot["input"] += i; tot["cache_write"] += cw; tot["cache_read"] += cr; tot["output"] += o
                n += 1; mx = max(mx, i + cw + cr); model = mod or model
            out.append({"project": proj[-2:], "hours": hours, "file": os.path.basename(f)[:8], "model": model, "requests": n, "max_context": mx, "requests_over_210k": 0, "compactions": comp, "every_200th": [], **tot})
print(json.dumps(out, indent=1))
