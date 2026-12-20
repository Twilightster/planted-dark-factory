"""Reviewer dashboard audit, stage 2, written from the "Dashboard" text of spec/stage-2.md only.

Usage (the kickoff venv has Playwright + Chromium):
  <kickoff>/.venv/Scripts/python.exe tools/dash_check.py --base http://127.0.0.1:18471 \
      [--token O] [--setup] [--widths 1280,390] [--shots DIR]

--setup RESETS the service (POST /_test/reset) and builds a fleet of 72 exposures in four
ecosystems (60 heron, so the first-50 cut matters; one exploited, some overdue). Its tokens:
ops O, feed F, scanner S. Without --setup the tool reads whatever the service holds and the
refresh check makes no change first.

Prints one line per check, PASS/FAIL/INFO/SKIP, and a TOTAL line. Exit 1 when any check fails.
Without Playwright only D1, D2 (static part) and D3 (server-rendered part) run; the rest SKIP.
Ruling R2-a: the empty option sends no ecosystem parameter.
"""
import argparse, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

ECOS = ["", "plain", "wren", "heron", "crane"]
SUMMARY = ["day", "open_exposures", "overdue", "exploited_open", "risk"]
STATIC_IDS = ["dashboard-token", "dashboard-open", "dashboard-refresh", "dashboard-error",
              "exposures-ecosystem", "exposures"] + ["summary-" + f.replace("_", "-") for f in SUMMARY]
FIELDS = ("package", "version", "due", "state")
RES = []


def check(cid, ok, note=""):
    RES.append((cid, ok))
    print(("PASS " if ok else "FAIL ") + cid + " " + str(note)[:400], flush=True)


def info(cid, note):
    print("INFO " + cid + " " + str(note)[:400], flush=True)


class Api:
    def __init__(self, base):
        self.base = base.rstrip("/")
        self.k = 0

    def call(self, m, p, body=None, tok=None, key=False):
        h = {"Content-Type": "application/json"}
        if tok:
            h["Authorization"] = "Bearer " + tok
        if key:
            self.k += 1
            h["Idempotency-Key"] = f"dash-{os.getpid()}-{self.k}"
        data = None if body is None else json.dumps(body).encode()
        r = urllib.request.Request(self.base + p, method=m, headers=h, data=data)
        try:
            with urllib.request.urlopen(r, timeout=5) as x:
                s, t, ct = x.status, x.read(), x.headers.get("Content-Type", "")
        except urllib.error.HTTPError as e:
            s, t, ct = e.code, e.read(), e.headers.get("Content-Type", "")
        return s, t, ct

    def j(self, m, p, body=None, tok=None, key=False, want=None):
        s, t, _ = self.call(m, p, body, tok, key)
        j = json.loads(t) if t else None
        if want is not None and s != want:
            raise SystemExit(f"setup: {m} {p} {json.dumps(body)[:160]} -> {s} {t[:200]!r}")
        return s, j

    def exposures(self, tok, eco):
        q = "?limit=50" + (f"&ecosystem={eco}" if eco else "")  # R2-a: "" sends no parameter
        s, j = self.j("GET", "/exposures" + q, tok=tok)
        assert s == 200, (s, j)
        return j["exposures"]


def setup(api):
    deps = [{"deployment_id": f"d{i:02d}", "team_id": "t1", "criticality": 1 + i % 3,
             "windows": [0, 1, 2, 3, 4, 5, 6]} for i in range(1, 31)]
    api.j("POST", "/_test/reset", {"teams": [{"team_id": "t1", "token": "T1"}], "deployments": deps,
                                   "feed_token": "F", "scanner_token": "S", "ops_token": "O"}, want=204)
    for eco, pkg, old, new in [("heron", "libz", "1.0", "2.0"), ("wren", "libw", "1.0.0", "2.0.0"),
                               ("crane", "libc", "1.0-1", "2.0-1"), ("plain", "libp", "1.0.0", "2.0.0")]:
        for v in (old, new):
            api.j("POST", "/releases", {"ecosystem": eco, "package": pkg, "version": v, "day": 0}, "F", True, 201)
    for i in range(1, 31):
        pk = [{"ecosystem": "heron", "package": "libz", "version": "1.0"}]
        if i <= 5: pk.append({"ecosystem": "wren", "package": "libw", "version": "1.0.0"})
        elif i <= 8: pk.append({"ecosystem": "crane", "package": "libc", "version": "1.0-1"})
        elif i <= 12: pk.append({"package": "libp", "version": "1.0.0"})
        s, j = api.j("POST", f"/deployments/d{i:02d}/scans", {"day": 0, "packages": pk}, "S", True)
        assert s in (200, 201), (s, j)
    for aid, eco, pkg, fixed, sev in [("H1", "heron", "libz", "2.0", 50), ("H2", "heron", "libz", "2.0", 95),
                                      ("W1", "wren", "libw", "2.0.0", 95), ("C1", "crane", "libc", "2.0-1", 30),
                                      ("P1", "plain", "libp", "2.0.0", 75)]:
        api.j("POST", "/advisories", {"advisory_id": aid, "ecosystem": eco, "package": pkg,
                                      "ranges": [{"introduced": None, "fixed": fixed}],
                                      "severity": sev, "likelihood": 10, "day": 0}, "F", True, 201)
    s, j = api.j("POST", "/advisories/W1/exploited", {"day": 1}, "F", True)
    assert s in (200, 201), (s, j)
    api.j("POST", "/releases", {"package": "libq", "version": "1.0.0", "day": 10}, "F", True, 201)
    s, j = api.j("GET", "/summary", tok="O")
    info("setup", f"fleet built: {json.dumps(j)}")


def other_hosts(text, host):
    """Absolute or protocol-relative URLs in a page or script that point anywhere but host."""
    hits = []
    for m in re.finditer(r"""(?:https?:)?//([A-Za-z0-9.\-]+(?::\d+)?)""", text):
        h = m.group(1)
        if h.split(":")[0] in ("www.w3.org",):  # XML namespace names, never fetched
            continue
        if h != host:
            hits.append(m.group(0))
    return sorted(set(hits))


def static_checks(api, host):
    s, t, ct = api.call("GET", "/dashboard")
    check("D1 GET /dashboard is 200 with no token", s == 200 and "html" in ct.lower(), f"status {s}, Content-Type {ct!r}")
    if s != 200:
        return None
    html = t.decode("utf-8", "replace")
    hits = other_hosts(html, host)
    scripts = re.findall(r"""<script[^>]*\bsrc=["']([^"']+)["']""", html, re.I)
    styles = re.findall(r"""<link[^>]*\bhref=["']([^"']+)["']""", html, re.I)
    for src in scripts + styles:
        u = urllib.parse.urlparse(src)
        if u.netloc:
            continue  # already counted by other_hosts when foreign
        s2, t2, _ = api.call("GET", urllib.parse.urljoin("/dashboard", src))
        hits += [f"{src}: {h}" for h in other_hosts(t2.decode("utf-8", "replace"), host)]
    check("D2a page and its own scripts/styles name no other host", not hits, hits or f"{len(scripts)} script(s), {len(styles)} stylesheet(s) read")
    present = [i for i in STATIC_IDS if f'data-testid="{i}"' in html or f"data-testid='{i}'" in html]
    info("D3a server-rendered testids", f"{len(present)} of {len(STATIC_IDS)} in the served HTML (client rendering allowed)")
    return html


def browser_checks(api, base, host, tok, wrong, widths, shots, mutate):
    from playwright.sync_api import sync_playwright
    os.makedirs(shots, exist_ok=True) if shots else None
    with sync_playwright() as pw:
        br = pw.chromium.launch(headless=True)
        try:
            for w in widths:
                try:
                    one_width(br, api, base, host, tok, wrong, w, shots, mutate and w == widths[0])
                except Exception as e:  # a missing element or a timeout ends this width as a failure
                    check(f"D* [{w}px] browser flow ran to the end", False, f"{type(e).__name__}: {e}")
        finally:
            br.close()


def visible_fleet(page):
    return page.eval_on_selector_all('[data-testid^="summary-"], [data-testid^="exposure-"]',
        "els => els.filter(e => { const r = e.getBoundingClientRect(); const s = getComputedStyle(e);"
        " return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'"
        " && parseFloat(s.opacity) > 0 }).map(e => e.dataset.testid)")


def page_rows(page, expected_ids):
    """Row elements (testid exposure-X/Y that is not a field of an expected row), in DOM order."""
    exp = set(expected_ids)
    out = page.eval_on_selector_all('[data-testid="exposures"] [data-testid^="exposure-"]', """els => els.map(e => {
        const s = getComputedStyle(e), r = e.getBoundingClientRect();
        return [e.dataset.testid, r.width > 0 && r.height > 0 && s.visibility !== 'hidden',
                e.parentElement && e.parentElement.dataset.testid === 'exposures'] })""")
    fields = {f"exposure-{i}-{f}" for i in exp for f in FIELDS}
    rows = []
    for t, vis, direct in out:
        rest = t[len("exposure-"):]
        if rest in exp or (t not in fields and "/" in rest
                           and not re.search(r"-(package|version|due|state)$", rest)):
            rows.append((rest, vis, direct))
    return rows


def want_state(e):
    return "exploited" if e["exploited"] else "overdue" if e["overdue"] else "open"


def compare_rows(page, api, tok, eco, tag):
    exp = api.exposures(tok, eco)
    ids = [f"{e['deployment_id']}/{e['advisory_id']}" for e in exp]
    deadline, rows = time.time() + 5, []
    while time.time() < deadline:
        rows = page_rows(page, ids)
        if [r[0] for r in rows] == ids:
            break
        time.sleep(0.2)
    got = [r[0] for r in rows]
    check(f"{tag} rows are the first 50 of GET /exposures{'?ecosystem=' + eco if eco else ''} in order ({len(ids)})",
          got == ids, "" if got == ids else f"page {len(got)} rows {got[:4]}... api {ids[:4]}...")
    hidden = [r[0] for r in rows if not r[1]]
    check(f"{tag} rows are visible", not hidden, hidden[:5])
    if rows and not all(r[2] for r in rows):
        info(f"{tag} rows", "rows are not direct children of [data-testid=exposures] (descendants were used)")
    bad = []
    for e, i in zip(exp, ids):
        want = {"package": f"{e.get('ecosystem', 'plain')} {e['package']}", "version": e["version"],
                "due": str(e["fix_by"]), "state": want_state(e)}
        for f, v in want.items():
            loc = page.locator(f'[data-testid="exposure-{i}-{f}"]')
            txt = loc.first.inner_text().strip() if loc.count() else None
            if txt != v:
                bad.append(f"{i}-{f}: page {txt!r} want {v!r}")
    check(f"{tag} row fields package/version/due/state equal the API", not bad, bad[:4])


def summary_matches(page, api, tok, tag):
    s, j = api.j("GET", "/summary", tok=tok)
    bad = []
    for f in SUMMARY:
        loc = page.locator(f'[data-testid="summary-{f.replace("_", "-")}"]')
        txt = loc.first.inner_text().strip() if loc.count() else None
        if txt is None or not re.fullmatch(r"0|[1-9][0-9]*", txt) or int(txt) != j[f]:
            bad.append(f"{f}: page {txt!r} api {j[f]}")
    check(f"{tag} five summary fields are plain decimal integers equal to GET /summary", not bad, bad or json.dumps(j))


def measure(page, tag, shots, name):
    m = page.evaluate("""() => ({sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth,
                                 h: document.documentElement.scrollHeight})""")
    if shots:
        p = os.path.join(shots, f"{name}.png")
        page.screenshot(path=p, full_page=True)
    info(f"{tag} layout {name}", f"scrollWidth {m['sw']} clientWidth {m['cw']} height {m['h']}"
         + (" SIDEWAYS SCROLL" if m["sw"] > m["cw"] else "") + (f", picture {name}.png" if shots else ""))
    return m


def contrast(page):
    return page.evaluate("""() => {
      const lum = c => { const m = c.match(/[\\d.]+/g).map(Number); const f = v => { v /= 255;
        return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4) };
        return 0.2126 * f(m[0]) + 0.7152 * f(m[1]) + 0.0722 * f(m[2]) };
      const bg = e => { while (e) { const c = getComputedStyle(e).backgroundColor;
        if (c && !c.endsWith(', 0)') && c !== 'transparent') return c; e = e.parentElement } return 'rgb(255,255,255)' };
      let worst = [99, ''];
      for (const e of document.querySelectorAll('[data-testid]')) {
        if (!e.innerText || !e.innerText.trim() || e.offsetParent === null) continue;
        const a = lum(getComputedStyle(e).color), b = lum(bg(e));
        const r = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
        if (r < worst[0]) worst = [Math.round(r * 100) / 100, e.dataset.testid] }
      return worst }""")


def one_width(br, api, base, host, tok, wrong, width, shots, mutate):
    tag = f"[{width}px]"
    ctx = br.new_context(viewport={"width": width, "height": 900})
    foreign = []

    def route(r):
        h = urllib.parse.urlparse(r.request.url).netloc
        if h and h != host and not r.request.url.startswith(("data:", "blob:")):
            foreign.append(r.request.url); return r.abort()
        return r.continue_()
    ctx.route("**/*", route)
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "/dashboard", wait_until="networkidle", timeout=10000)
    page.evaluate("window.__dashCheck = 1")  # gone if the page reloads or navigates
    time.sleep(0.5)
    vis = visible_fleet(page)
    check(f"D4 {tag} no summary-*/exposure-* visible before open", not vis, vis[:6])
    measure(page, tag, shots, f"{width}-1-before-open")
    tin = page.locator('[data-testid="dashboard-token"]')
    labelled = page.evaluate("""() => { const e = document.querySelector('[data-testid="dashboard-token"]');
        if (!e) return null; return !!(e.labels && e.labels.length || e.getAttribute('aria-label') || e.getAttribute('aria-labelledby')) }""")
    info(f"{tag} token input has a label", labelled)
    if tin.count():
        tin.first.focus()
        info(f"{tag} focus on token input", page.evaluate("""() => { const s = getComputedStyle(document.activeElement);
            return `outline ${s.outlineStyle} ${s.outlineWidth}, box-shadow ${s.boxShadow}` }"""))
    # wrong token
    tin.first.fill(wrong)
    page.locator('[data-testid="dashboard-open"]').first.click()
    err = page.locator('[data-testid="dashboard-error"]')
    try:
        err.first.wait_for(state="visible", timeout=5000)
        msg = err.first.inner_text().strip()
    except Exception:
        msg = None
    vis = visible_fleet(page)
    check(f"D5 {tag} wrong token: dashboard-error visible with a message, no fleet", bool(msg) and not vis,
          f"error {msg!r}, visible fleet {vis[:6]}")
    measure(page, tag, shots, f"{width}-2-wrong-token")
    # right token
    tin.first.fill(tok)
    page.locator('[data-testid="dashboard-open"]').first.click()
    try:
        page.locator('[data-testid="summary-day"]').first.wait_for(state="visible", timeout=5000)
    except Exception:
        pass
    time.sleep(0.3)
    missing = [i for i in STATIC_IDS if page.locator(f'[data-testid="{i}"]').count() == 0]
    check(f"D3 {tag} every fixed data-testid of the table is present after open", not missing, missing)
    errv = err.count() and err.first.is_visible()
    check(f"D5b {tag} dashboard-error absent or hidden after a good open", not errv, "visible" if errv else "")
    summary_matches(page, api, tok, f"D6 {tag}")
    opts = page.eval_on_selector_all('[data-testid="exposures-ecosystem"] option', "os => os.map(o => o.value)")
    tagname = page.eval_on_selector_all('[data-testid="exposures-ecosystem"]', "e => e.map(x => x.tagName)")
    check(f"D7 {tag} exposures-ecosystem is a select with exactly the five values", tagname == ["SELECT"]
          and len(opts) == 5 and sorted(opts) == sorted(ECOS), f"{tagname} {opts}")
    compare_rows(page, api, tok, page.eval_on_selector('[data-testid="exposures-ecosystem"]', "e => e.value")
                 if tagname else "", f"D8 {tag} after open")
    measure(page, tag, shots, f"{width}-3-open")
    info(f"{tag} worst text contrast (ratio, testid)", contrast(page))
    for eco in ["plain", "wren", "heron", "crane", ""]:
        if tagname:
            page.select_option('[data-testid="exposures-ecosystem"]', eco)
        compare_rows(page, api, tok, eco, f"D8 {tag} filter {eco or 'every'!s}")
        if eco == "heron":
            measure(page, tag, shots, f"{width}-4-filter-heron")
    # refresh keeps token and filter; values change without reload
    if tagname:
        page.select_option('[data-testid="exposures-ecosystem"]', "heron")
        compare_rows(page, api, tok, "heron", f"D9 {tag} before refresh")
    if mutate:
        s, j = api.j("POST", "/advisories/H1/exploited", {"day": 11}, "F", True)
        info(f"{tag} change before refresh", f"H1 marked exploited at day 11: {s}")
    page.locator('[data-testid="dashboard-refresh"]').first.click()
    time.sleep(0.5)
    tv = tin.first.input_value() if tin.count() else None
    fv = page.eval_on_selector('[data-testid="exposures-ecosystem"]', "e => e.value") if tagname else None
    check(f"D9 {tag} refresh keeps the token and the filter", tv == tok and fv == "heron", f"token {tv!r} filter {fv!r}")
    summary_matches(page, api, tok, f"D9 {tag} after refresh")
    compare_rows(page, api, tok, "heron", f"D9 {tag} after refresh")
    measure(page, tag, shots, f"{width}-5-after-refresh")
    same = page.evaluate("window.__dashCheck === 1")
    check(f"D10 {tag} no reload or navigation during the flow", same, "")
    check(f"D2b {tag} the browser asked no other host for anything", not foreign, foreign[:5])
    if errors:
        info(f"{tag} page script errors", errors[:3])
    ctx.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--token", default="O", help="the ops token")
    ap.add_argument("--wrong-token", default="not-the-ops-token")
    ap.add_argument("--setup", action="store_true", help="RESET the service and build the test fleet")
    ap.add_argument("--widths", default="1280,390")
    ap.add_argument("--shots", default=None, help="folder for full-page pictures")
    a = ap.parse_args()
    api = Api(a.base)
    host = urllib.parse.urlparse(a.base).netloc
    if a.setup:
        setup(api)
    html = static_checks(api, host)
    if html is not None:
        try:
            import playwright  # noqa: F401
        except ImportError:
            print("SKIP D2b D3 D4-D10: Playwright is not installed for this python", flush=True)
        else:
            browser_checks(api, a.base.rstrip("/"), host, a.token, a.wrong_token,
                           [int(w) for w in a.widths.split(",")], a.shots, a.setup)
    fails = [c for c, ok in RES if not ok]
    print(f"TOTAL {len(RES)} checks, {len(fails)} failed {fails}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
