"""Reviewer early audit, stage 2 group 2 (Plans/slots, Yanked releases, Freezes, A starting policy).
Black box, from spec/stage-2.md (+ stage-1 rules 3, 4, §12, §14). Usage: python g2_probe.py <stage-2 folder> <port>.
Runs the whole set twice: PLAN_POLICY unset, then PLAN_POLICY=baseline, each on a fresh DATA_DIR.
Starts the service with Popen (real PID), restarts it on the same DATA_DIR where a check needs it, stops it by PID.
Every plan is run through valid(): rule 3 (window, not frozen, runs the package, released, not yanked, newer,
one per deployment and package, slots counted as in "Plans") and rule 4 (fewer slots only when no further allowed
upgrade would close an open exposure). Under baseline the exact plan of the starting policy is also checked.
"""
import json, os, subprocess, sys, tempfile, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "stage-1-raw"))
src, port = sys.argv[1], sys.argv[2]
os.environ["BASE"] = f"http://127.0.0.1:{port}"
import h1
from h1 import call, check, key, code

ALL = [0, 1, 2, 3, 4, 5, 6]
PROC = [None]
POL = [None]
DATA = [None]


def start():
    env = {**os.environ, "PORT": port, "DATA_DIR": DATA[0], "HOST": "127.0.0.1"}
    env.pop("PLAN_POLICY", None)
    if POL[0]: env["PLAN_POLICY"] = POL[0]
    p = subprocess.Popen([sys.executable, "-m", "app"], cwd=src, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    PROC[0] = p
    for _ in range(100):
        try:
            if call("GET", "/health")[0] == 200: break
        except Exception: pass
        time.sleep(0.1)
    print(f"started pid {p.pid} policy={POL[0] or 'unset'} data={DATA[0]}", flush=True)


def stop():
    p = PROC[0]
    if p and p.poll() is None:
        p.kill(); p.wait(10); print(f"stopped pid {p.pid}", flush=True)
    PROC[0] = None


def restart():
    stop(); start()


def T(cid):
    return f"[{POL[0] or 'unset'}] {cid}"


def reset(deps):
    s, _ = call("POST", "/_test/reset", {"teams": [{"team_id": "t1", "token": "T1"}, {"team_id": "t2", "token": "T2"}],
                                           "deployments": deps, "feed_token": "F", "scanner_token": "S", "ops_token": "O"})
    assert s == 204, s


def D(i, team="t1", crit=2, w=ALL):
    return {"deployment_id": i, "team_id": team, "criticality": crit, "windows": w}


def rel(eco, pkg, v, day=0):
    s, j = call("POST", "/releases", {"ecosystem": eco, "package": pkg, "version": v, "day": day}, "F", key())
    assert s == 201, (eco, pkg, v, s, j)


def adv(a, eco, pkg, ranges, sev=50, day=0):
    s, j = call("POST", "/advisories", {"advisory_id": a, "ecosystem": eco, "package": pkg, "severity": sev, "likelihood": 10, "day": day,
                                        "ranges": [{"introduced": i, "fixed": f} for i, f in ranges]}, "F", key())
    assert s == 201, (a, s, j)


def scan(d, entries, day=0):
    s, j = call("POST", f"/deployments/{d}/scans", {"day": day, "packages": [{"ecosystem": e, "package": p, "version": v} for e, p, v in entries]}, "S", key())
    return s, j


def plan(day, slots):
    s, j = call("POST", "/plans", {"day": day, "slots": slots}, "O", key())
    assert s == 201, (day, slots, s, j)
    return j["plan"]["upgrades"]


class World:
    """What the probe itself knows: version order per package, releases, yanks, running versions, advisories, freezes."""
    def __init__(self, deps):
        self.deps = {d["deployment_id"]: d for d in deps}
        self.order, self.released, self.yanked, self.run, self.adv, self.frozen = {}, {}, set(), {}, [], {}

    def ords(self, eco, pkg, classes):  # classes: list of lists of equal texts, oldest first
        self.order[(eco, pkg)] = {t: i for i, c in enumerate(classes) for t in c}

    def ix(self, eco, pkg, t):
        return self.order[(eco, pkg)][t]

    def inside(self, eco, pkg, t, ranges):
        v = self.ix(eco, pkg, t)
        return any((i is None or self.ix(eco, pkg, i) <= v) and (f is None or v < self.ix(eco, pkg, f)) for i, f in ranges)


def valid(w, ups, day, slots, cid):
    bad = []
    seen, shared, plain = set(), set(), 0
    for u in ups:
        d, e, p, v = u.get("deployment_id"), u.get("ecosystem"), u.get("package"), u.get("version")
        if None in (d, e, p, v): bad.append(f"field missing in {u}"); continue
        if (d, e, p) in seen: bad.append(f"two upgrades of {d} {e} {p}")
        seen.add((d, e, p))
        if day % 7 not in w.deps[d]["windows"]: bad.append(f"{d} not in window on {day}")
        if any(a <= day <= b for a, b in w.frozen.get(d, [])): bad.append(f"{d} frozen on {day}")
        if (d, e, p) not in w.run: bad.append(f"{d} does not run {e} {p}"); continue
        if v not in w.released.get((e, p), []): bad.append(f"{e} {p} {v} is not a release text")
        elif (e, p, w.ix(e, p, v)) in w.yanked: bad.append(f"{e} {p} {v} is yanked")
        elif w.ix(e, p, v) <= w.ix(e, p, w.run[(d, e, p)]): bad.append(f"{d} {e} {p} {v} not newer than {w.run[(d, e, p)]}")
        if e == "plain": plain += 1
        else: shared.add((e, p, w.ix(e, p, v)) if (e, p) in w.order and v in w.order[(e, p)] else (e, p, v))
    used = plain + len(shared)
    if used > slots: bad.append(f"{used} slots used > {slots}")
    if used < slots:  # rule 4
        for a, e, p, ranges in w.adv:
            for (d, e2, p2), rv in w.run.items():
                if (e2, p2) != (e, p) or not w.inside(e, p, rv, ranges): continue
                if day % 7 not in w.deps[d]["windows"] or any(x <= day <= y for x, y in w.frozen.get(d, [])) or (d, e, p) in seen: continue
                ok = [t for t in w.released.get((e, p), []) if (e, p, w.ix(e, p, t)) not in w.yanked
                      and w.ix(e, p, t) > w.ix(e, p, rv) and not w.inside(e, p, t, ranges)]
                if ok: bad.append(f"rule 4: {used} < {slots} slots but {d}/{a} could still be closed by {ok}")
    check(cid, not bad, bad or f"valid: {len(ups)} upgrades, {used} slots of {slots}")
    return used


def same(ups, want, cid):
    got = sorted((u["deployment_id"], u["ecosystem"], u["package"], u["version"]) for u in ups)
    check(cid, got == sorted(want), f"got {got} want {sorted(want)}")


def setup(w, rels, scans, advs):
    for e, p, v in rels:
        rel(e, p, v); w.released.setdefault((e, p), []).append(v)
    for d, entries in scans.items():
        s, j = scan(d, entries); assert s == 200, (d, s, j)
        for e, p, v in entries: w.run[(d, e, p)] = v
    for a, e, p, r, sev in advs:
        adv(a, e, p, r, sev); w.adv.append((a, e, p, r))


def plans_slots():
    BL = POL[0] == "baseline"
    # --- P1 the example of "Plans"
    deps = [D("d1"), D("d2"), D("d3"), D("d4"), D("d5", "t2")]
    reset(deps); w = World(deps)
    w.ords("heron", "libz", [["1.0"], ["2.0"], ["2.1"]]); w.ords("crane", "libz", [["1.0"], ["2.0"]])
    setup(w, [("heron", "libz", "1.0"), ("heron", "libz", "2.0"), ("heron", "libz", "2.1"), ("crane", "libz", "1.0"), ("crane", "libz", "2.0")],
          {"d1": [("heron", "libz", "1.0")], "d2": [("heron", "libz", "1.0")], "d3": [("heron", "libz", "1.0")],
           "d4": [("heron", "libz", "2.0")], "d5": [("crane", "libz", "1.0")]},
          [("HA", "heron", "libz", [("1.0", "2.0")], 50), ("HB", "heron", "libz", [("2.0", "2.1")], 50), ("CA", "crane", "libz", [("1.0", "2.0")], 50)])
    full = [("d1", "heron", "libz", "2.0"), ("d2", "heron", "libz", "2.0"), ("d3", "heron", "libz", "2.0"), ("d4", "heron", "libz", "2.1"), ("d5", "crane", "libz", "2.0")]
    for day, slots, want in [(1, 3, full), (2, 2, full[:4]), (3, 1, full[:3]), (4, 0, [])]:
        ups = plan(day, slots)
        valid(w, ups, day, slots, T(f"P1 example of Plans, slots={slots}: rules 3+4 by slots"))
        if BL: same(ups, want, T(f"P1 baseline slots={slots}: d1-d3 heron 2.0 share a slot, d4 heron 2.1 a 2nd, crane 2.0 a 3rd"))
        elif slots == 1: check(T("P1 INFO slots=1 sharing"), True, f"{len(ups)} upgrades in one slot: {[(u['deployment_id'], u['version']) for u in ups]}")
    # --- P2 plain: one slot per upgrade
    deps = [D("d1"), D("d2"), D("d3")]
    reset(deps); w = World(deps); w.ords("plain", "libp", [["1.0.0"], ["2.0.0"]])
    setup(w, [("plain", "libp", "1.0.0"), ("plain", "libp", "2.0.0")], {d: [("plain", "libp", "1.0.0")] for d in ("d1", "d2", "d3")},
          [("PA", "plain", "libp", [("1.0.0", "2.0.0")], 50)])
    ups = plan(1, 2); valid(w, ups, 1, 2, T("P2 plain, slots=2"))
    check(T("P2 plain: 3 upgrades to one version with slots=2 -> exactly 2 upgrades"), len(ups) == 2, [(u["deployment_id"], u["version"]) for u in ups])
    ups = plan(2, 5); valid(w, ups, 2, 5, T("P2 plain, slots=5"))
    check(T("P2 plain slots=5 -> all 3"), len(ups) == 3, len(ups))
    # --- P3 passed over, walk goes on, oldest version that keeps the plan within slots, release text
    deps = [D("d1", crit=3), D("d2", crit=3), D("d3", crit=3)]
    reset(deps); w = World(deps)
    w.ords("heron", "libq", [["1.0"], ["1.2"], ["1.5"], ["2.0", "2.0.0"]]); w.ords("plain", "libp", [["1.0.0"], ["2.0.0"]])
    setup(w, [("heron", "libq", "1.0"), ("heron", "libq", "1.2"), ("heron", "libq", "1.5"), ("heron", "libq", "2.0.0"), ("plain", "libp", "1.0.0"), ("plain", "libp", "2.0.0")],
          {"d1": [("heron", "libq", "1.2")], "d2": [("heron", "libq", "1.0")], "d3": [("plain", "libp", "1.0.0")]},
          [("Q1", "heron", "libq", [("1.2", "2.0")], 90), ("Q2", "heron", "libq", [("1.0", "1.1")], 30), ("P1", "plain", "libp", [("1.0.0", "2.0.0")], 60)])
    w.ords("heron", "libq", [["1.0"], ["1.1"], ["1.2"], ["1.5"], ["2.0", "2.0.0"]])
    for day, slots, want in [(1, 1, [("d1", "heron", "libq", "2.0.0"), ("d2", "heron", "libq", "2.0.0")]),
                             (2, 2, [("d1", "heron", "libq", "2.0.0"), ("d2", "heron", "libq", "2.0.0"), ("d3", "plain", "libp", "2.0.0")])]:
        ups = plan(day, slots); valid(w, ups, day, slots, T(f"P3 slots={slots}"))
        if BL: same(ups, want, T(f"P3 baseline slots={slots}: d1/Q1 -> 2.0.0; d3/P1 passed over at slots=1; d2/Q2 skips 1.2 and 1.5 (a new slot) and joins 2.0.0"))
        check(T(f"P3 slots={slots} upgrade names the release text"), all(u["version"] != "2.0" for u in ups), [u["version"] for u in ups])


def yanks():
    BL = POL[0] == "baseline"
    deps = [D("d1"), D("d2", "t2")]
    reset(deps); w = World(deps)
    w.ords("heron", "libz", [["1.0"], ["2.0", "2.0.0", "2.0.0.0"], ["2.1"], ["3.0"]]); w.ords("plain", "libp", [["1.0.0"], ["2.0.0"]])
    setup(w, [("heron", "libz", "1.0"), ("heron", "libz", "2.0"), ("heron", "libz", "2.1"), ("heron", "libz", "3.0"), ("plain", "libp", "1.0.0"), ("plain", "libp", "2.0.0")],
          {"d1": [("heron", "libz", "1.0"), ("plain", "libp", "1.0.0")], "d2": [("heron", "libz", "1.0")]},
          [("YA", "heron", "libz", [("1.0", "2.0")], 50)])
    body = {"ecosystem": "heron", "package": "libz", "version": "2.0.0", "day": 1}
    for tok, st in (("T1", 403), ("S", 403), ("O", 403), (None, 401)):
        s, j = call("POST", "/yanks", body, tok, key())
        check(T(f"Y1 yank with {tok or 'no token'} -> {st}"), s == st, f"{s} {code(j)}")
    s, j = call("POST", "/yanks", body, "F")
    check(T("Y2 no Idempotency-Key -> 422"), s == 422 and code(j) == "validation_failed", f"{s} {code(j)}")
    for b, why in ((dict(body, version="1.0a1.post1"), "not a heron version"), (dict(body, ecosystem="npm"), "ecosystem npm"),
                   ({k: v for k, v in body.items() if k != "day"}, "no day"), (dict(body, extra=1), "unknown field"), (dict(body, day="1"), "day as text")):
        s, j = call("POST", "/yanks", b, "F", key())
        check(T(f"Y3 {why} -> 422"), s == 422, f"{s} {code(j)}")
    k1 = key()
    s, j = call("POST", "/yanks", body, "F", k1); first = (s, j)
    check(T("Y4 yank 2.0.0 of a release 2.0 -> 200 naming the release as released"),
          s == 200 and j == {"yank": {"ecosystem": "heron", "package": "libz", "version": "2.0", "day": 1}}, f"{s} {json.dumps(j)}")
    s, j = call("POST", "/yanks", body, "F", k1)
    check(T("Y5 same key, same body -> the first answer again"), (s, j) == first, f"{s} {json.dumps(j)}")
    s, j = call("POST", "/yanks", dict(body, version="2.1"), "F", k1)
    check(T("Y6 same key, other body -> 409 idempotency_key_reuse"), s == 409 and code(j) == "idempotency_key_reuse", f"{s} {code(j)}")
    for v in ("2.0", "2.0.0.0"):
        s, j = call("POST", "/yanks", dict(body, version=v), "F", key())
        check(T(f"Y7 yank again as {v} -> 409 already_yanked"), s == 409 and code(j) == "already_yanked", f"{s} {code(j)}")
    for b, why in ((dict(body, version="9.0"), "unreleased version"), (dict(body, package="nopkg"), "unknown package"),
                   (dict(body, ecosystem="crane", version="2.1"), "released in heron only, asked in crane"),
                   ({"package": "libz", "version": "2.0.0", "day": 1}, "no ecosystem = plain; libz only in heron")):
        s, j = call("POST", "/yanks", b, "F", key())
        check(T(f"Y8 {why} -> 409 unknown_release"), s == 409 and code(j) == "unknown_release", f"{s} {code(j)}")
    s, j = call("POST", "/yanks", {"package": "libp", "version": "2.0.0", "day": 1}, "F", key())
    check(T("Y9 no ecosystem -> plain, and the answer carries it"), s == 200 and j == {"yank": {"ecosystem": "plain", "package": "libp", "version": "2.0.0", "day": 1}}, f"{s} {json.dumps(j)}")
    s, j = call("POST", "/yanks", dict(body, version="2.1", day=0), "F", key())
    check(T("Y10 day below the highest -> 409 stale_time"), s == 409 and code(j) == "stale_time", f"{s} {code(j)}")
    w.yanked |= {("heron", "libz", 1), ("plain", "libp", 1)}
    ups = plan(2, 5); valid(w, ups, 2, 5, T("Y11 plan after the yank (no upgrade to heron libz 2.0 or plain libp 2.0)"))
    if BL: same(ups, [("d1", "heron", "libz", "2.1"), ("d2", "heron", "libz", "2.1")], T("Y11 baseline takes the next oldest closing release 2.1"))
    s, j = scan("d2", [("heron", "libz", "2.0")], 2)
    pk = call("GET", "/deployments/d2", tok="O")[1]["deployment"]["packages"]
    check(T("Y12 a scan may report a yanked release -> 200, deployment runs it"), s == 200 and pk == [{"ecosystem": "heron", "package": "libz", "version": "2.0"}], f"{s} {pk}")
    w.run[("d2", "heron", "libz")] = "2.0"
    restart()
    s, j = call("POST", "/yanks", dict(body, version="2.0", day=2), "F", key())
    check(T("Y13 after restart the yank is still there -> 409 already_yanked"), s == 409 and code(j) == "already_yanked", f"{s} {code(j)}")
    s, j = call("POST", "/yanks", body, "F", k1)
    check(T("Y14 after restart the key replays the first 200"), (s, j) == first, f"{s} {json.dumps(j)}")
    s, j = call("POST", "/yanks", dict(body, version="2.1", day=3), "F", key())
    check(T("Y15 yank 2.1 on day 3 -> 200"), s == 200, f"{s} {json.dumps(j)}")
    w.yanked.add(("heron", "libz", 2))
    ups = plan(3, 5); valid(w, ups, 3, 5, T("Y16 plan on the yank's own day (no 2.0, no 2.1)"))
    if BL: same(ups, [("d1", "heron", "libz", "3.0")], T("Y16 baseline -> 3.0 for d1 (d2 runs 2.0, no open exposure)"))
    # own probe: 20 yanks of one release at once
    res = [None] * 20
    def go(i):
        res[i] = call("POST", "/yanks", dict(body, version="3.0", day=3), "F", f"race-{i}")
    th = [threading.Thread(target=go, args=(i,)) for i in range(20)]
    [t.start() for t in th]; [t.join(10) for t in th]
    sts = sorted(r[0] for r in res if r)
    check(T("Y17 probe: 20 yanks of heron libz 3.0 at once -> one 200, nineteen 409 already_yanked"),
          sts.count(200) == 1 and sum(1 for r in res if r and r[0] == 409 and code(r[1]) == "already_yanked") == 19, sts)
    w.yanked.add(("heron", "libz", 3))
    restart()
    ups = plan(4, 5); valid(w, ups, 4, 5, T("Y18 after restart: plan with 2.0, 2.1 and 3.0 yanked"))
    check(T("Y18 no heron libz upgrade left"), not [u for u in ups if u["package"] == "libz"], ups)


def freezes():
    BL = POL[0] == "baseline"
    deps = [D("d1"), D("d2", "t2")]
    reset(deps); w = World(deps); w.ords("plain", "libp", [["1.0.0"], ["2.0.0"]])
    setup(w, [("plain", "libp", "1.0.0"), ("plain", "libp", "2.0.0")], {"d1": [("plain", "libp", "1.0.0")], "d2": [("plain", "libp", "1.0.0")]},
          [("FA", "plain", "libp", [("1.0.0", "2.0.0")], 50)])
    fb = {"deployment_id": "d1", "from": 12, "until": 15, "day": 10}
    k1 = key()
    s, j = call("POST", "/freezes", fb, "T1", k1); first = (s, j)
    check(T("F1 team freezes its own deployment -> 201 echo"), s == 201 and j == {"freeze": fb}, f"{s} {json.dumps(j)}")
    s, j = call("POST", "/freezes", fb, "T1", k1)
    check(T("F2 same key, same body -> the first answer again"), (s, j) == first, f"{s} {json.dumps(j)}")
    s, j = call("POST", "/freezes", dict(fb, until=16), "T1", k1)
    check(T("F3 same key, other body -> 409 idempotency_key_reuse"), s == 409 and code(j) == "idempotency_key_reuse", f"{s} {code(j)}")
    for tok, d, st, cd in (("T1", "d2", 404, "not_found"), ("T1", "d9", 404, "not_found"), ("O", "d9", 404, "not_found"),
                           ("T2", "d1", 404, "not_found"), ("F", "d1", 403, None), ("S", "d1", 403, None), (None, "d1", 401, None)):
        s, j = call("POST", "/freezes", dict(fb, deployment_id=d), tok, key())
        check(T(f"F4 {tok or 'no token'} freezes {d} -> {st} {cd or ''}"), s == st and (cd is None or code(j) == cd), f"{s} {code(j)}")
    s, j = call("POST", "/freezes", {"deployment_id": "d2", "from": 20, "until": 20, "day": 10}, "O", key())
    check(T("F5 ops freezes d2 20..20 -> 201"), s == 201 and j == {"freeze": {"deployment_id": "d2", "from": 20, "until": 20, "day": 10}}, f"{s} {json.dumps(j)}")
    for b, why in ((dict(fb, **{"from": 9}), "from < day"), (dict(fb, until=11), "until < from"), (dict(fb, **{"from": "12"}), "from as text"),
                   (dict(fb, extra=1), "unknown field"), ({k: v for k, v in fb.items() if k != "until"}, "no until"), (dict(fb, until=None), "until null")):
        s, j = call("POST", "/freezes", b, "T1", key())
        check(T(f"F6 {why} -> 422"), s == 422 and code(j) == "validation_failed", f"{s} {code(j)}")
    s, j = call("POST", "/freezes", fb, "T1")
    check(T("F7 no Idempotency-Key -> 422"), s == 422, f"{s} {code(j)}")
    s, j = call("POST", "/freezes", dict(fb, day=9), "T1", key())
    check(T("F8 day below the highest -> 409 stale_time"), s == 409 and code(j) == "stale_time", f"{s} {code(j)}")
    s, j = call("POST", "/freezes", {"deployment_id": "d1", "from": 10, "until": 10, "day": 10}, "T1", key())
    check(T("F9 from = day and until = from -> 201"), s == 201, f"{s} {json.dumps(j)}")
    # own probe: the same freeze 20 times at once with one key
    res = [None] * 20
    rb = {"deployment_id": "d1", "from": 30, "until": 31, "day": 10}
    def go(i):
        res[i] = call("POST", "/freezes", rb, "T1", "same-freeze-key")
    th = [threading.Thread(target=go, args=(i,)) for i in range(20)]
    [t.start() for t in th]; [t.join(10) for t in th]
    check(T("F10 probe: 20 identical freezes with one key at once -> 20 identical 201s"),
          all(r == (201, {"freeze": rb}) for r in res), sorted(set(json.dumps(r) for r in res))[:3])
    w.frozen = {"d1": [(12, 15), (10, 10), (30, 31)], "d2": [(20, 20)]}
    both = [("d1", "plain", "libp", "2.0.0"), ("d2", "plain", "libp", "2.0.0")]
    only2, only1 = both[1:], both[:1]
    for day, want, why in [(10, only2, "d1 frozen 10..10 (from = day)"), (11, both, "no freeze"), (12, only2, "d1 frozen 12..15, first day"),
                           (13, only2, "d1 frozen, middle day"), ("restart", None, None), (15, only2, "d1 frozen, last day (until inclusive)"),
                           (16, both, "d1 free again on until+1"), (20, only1, "d2 frozen by ops 20..20"), (21, both, "both free"),
                           (30, only2, "d1 frozen 30..31 by the raced freeze, after restart")]:
        if day == "restart":
            restart()
            s, j = call("POST", "/freezes", fb, "T1", k1)
            check(T("F11 after restart the key replays the first 201"), (s, j) == first, f"{s} {json.dumps(j)}")
            continue
        ups = plan(day, 5); valid(w, ups, day, 5, T(f"F12 plan day {day}: {why}"))
        same(ups, want, T(f"F12 plan day {day} exact (one plain release, rule 4 takes every allowed upgrade)"))
        if day == 21: restart()


for pol in (None, "baseline"):
    POL[0] = pol; DATA[0] = tempfile.mkdtemp(prefix="rev-s2g2-")
    try:
        start()
        for part in (plans_slots, yanks, freezes):
            try:
                part()
            except Exception as e:
                check(T(f"{part.__name__} aborted"), False, repr(e))
    finally:
        stop()
fails = [c for c, ok in h1.RES if not ok]
print(f"TOTAL {len(h1.RES)} checks, {len(fails)} failed {fails}")
