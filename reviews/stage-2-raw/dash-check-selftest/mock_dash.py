"""Self-test target for tools/dash_check.py: a tiny stand-in service (not the product).
Serves /dashboard (client-side rendering), /summary and /exposures from fixed data.
Usage: python mock_dash.py PORT [good|nofilter|early|wrongstate]
"""
import json, sys, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT, MODE = int(sys.argv[1]), (sys.argv[2] if len(sys.argv) > 2 else "good")
EXP = []
for i in range(1, 31):
    for a, ex, ov in (("H1", False, False), ("H2", False, True)):
        EXP.append({"deployment_id": f"d{i:02d}", "advisory_id": a, "ecosystem": "heron", "package": "libz",
                    "version": "1.0", "opened_day": 0, "fix_by": 90 if a == "H1" else 7, "exploited": ex, "overdue": ov})
for i in range(1, 6):
    EXP.append({"deployment_id": f"d{i:02d}", "advisory_id": "W1", "ecosystem": "wren", "package": "libw",
                "version": "1.0.0", "opened_day": 0, "fix_by": 7, "exploited": True, "overdue": True})
EXP.sort(key=lambda e: (e["deployment_id"], e["advisory_id"]))
SUM = {"day": 10, "open_exposures": len(EXP), "overdue": sum(e["overdue"] for e in EXP),
       "exploited_open": sum(e["exploited"] for e in EXP), "risk": 12345}

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Fleet</title><style>body{font-family:sans-serif;margin:1rem;color:#111;background:#fff}
.hide{display:none} table{border-collapse:collapse;width:100%} td,th{padding:2px 4px;border-bottom:1px solid #ccc}
:focus{outline:2px solid #05f}</style></head><body>
<label for="t">Ops token</label> <input id="t" data-testid="dashboard-token">
<button data-testid="dashboard-open" id="o">Open</button> <button data-testid="dashboard-refresh" id="r">Refresh</button>
<p data-testid="dashboard-error" id="err" class="hide" role="alert"></p>
<div id="fleet" class="__HIDE__"><dl>
<dt>Day</dt><dd data-testid="summary-day"></dd><dt>Open</dt><dd data-testid="summary-open-exposures"></dd>
<dt>Overdue</dt><dd data-testid="summary-overdue"></dd><dt>Exploited</dt><dd data-testid="summary-exploited-open"></dd>
<dt>Risk</dt><dd data-testid="summary-risk"></dd></dl>
<label for="e">Ecosystem</label> <select id="e" data-testid="exposures-ecosystem"><option value="">every</option>
<option>plain</option><option>wren</option><option>heron</option><option>crane</option></select>
<table><thead><tr><th>Package</th><th>Version</th><th>Due</th><th>State</th></tr></thead>
<tbody data-testid="exposures" id="rows"></tbody></table></div>
<script>
let tok = null;
async function load() {
  const h = {Authorization: 'Bearer ' + tok}, eco = document.getElementById('e').value;
  const s = await fetch('/summary', {headers: h});
  if (s.status !== 200) { document.getElementById('fleet').className = 'hide';
    const e = document.getElementById('err'); e.textContent = 'That token is not the ops token.'; e.className = ''; return }
  document.getElementById('err').className = 'hide';
  const j = await s.json();
  for (const k of ['day','open_exposures','overdue','exploited_open','risk'])
    document.querySelector('[data-testid="summary-' + k.replace(/_/g, '-') + '"]').textContent = j[k];
  const q = '__QUERY__';
  const x = await (await fetch(q, {headers: h})).json();
  const rows = document.getElementById('rows'); rows.innerHTML = '';
  for (const r of x.exposures) { const id = 'exposure-' + r.deployment_id + '/' + r.advisory_id;
    const st = __STATE__;
    const tr = document.createElement('tr'); tr.dataset.testid = id;
    for (const [f, v] of [['package', r.ecosystem + ' ' + r.package], ['version', r.version], ['due', r.fix_by], ['state', st]]) {
      const td = document.createElement('td'); td.dataset.testid = id + '-' + f; td.textContent = v; tr.appendChild(td) }
    rows.appendChild(tr) }
  document.getElementById('fleet').className = '';
}
document.getElementById('o').onclick = () => { tok = document.getElementById('t').value; load() };
document.getElementById('r').onclick = () => load();
document.getElementById('e').onchange = () => load();
</script></body></html>"""
QUERY = {"nofilter": "/exposures?limit=50"}.get(MODE, "") or "/exposures?limit=50' + (eco ? '&ecosystem=' + eco : '') + '"
STATE = ("r.overdue ? 'overdue' : r.exploited ? 'exploited' : 'open'" if MODE == "wrongstate"
         else "r.exploited ? 'exploited' : r.overdue ? 'overdue' : 'open'")
if MODE == "early":  # server-rendered summary shown before any open
    PAGE = PAGE.replace('data-testid="summary-day"></dd>', 'data-testid="summary-day">0</dd>')
PAGE = PAGE.replace("'__QUERY__'", "'" + QUERY + "'").replace("__STATE__", STATE).replace(
    "__HIDE__", "" if MODE == "early" else "hide")


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def send(self, s, body, ct="application/json"):
        b = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(s); self.send_header("Content-Type", ct); self.send_header("Content-Length", str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query, keep_blank_values=True))
        if u.path == "/dashboard":
            return self.send(200, PAGE, "text/html; charset=utf-8")
        if self.headers.get("Authorization") != "Bearer O":
            return self.send(401, {"error": {"code": "unauthenticated", "message": "no"}})
        if u.path == "/summary":
            return self.send(200, SUM)
        if u.path == "/exposures":
            e = q.get("ecosystem")
            if e is not None and e not in ("plain", "wren", "heron", "crane"):
                return self.send(422, {"error": {"code": "validation_failed", "message": "ecosystem"}})
            rows = [x for x in EXP if e is None or x["ecosystem"] == e]
            n = int(q.get("limit", 100))
            return self.send(200, {"exposures": rows[:n], "has_more": len(rows) > n})
        self.send(404, {"error": {"code": "not_found", "message": "no"}})


ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
