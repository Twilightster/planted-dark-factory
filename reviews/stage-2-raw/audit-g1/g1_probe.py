"""Reviewer early audit, stage 2 group 1 (Ecosystems, Versions), black box, from spec/stage-2.md.
Usage: python g1_probe.py <stage-2 folder> <port>. Starts the service (Popen, real PID), stops it by PID.
Order is observed through ranges: introduced older than fixed -> 201, otherwise 422 (§3 Ranges);
the same version through 409 already_released and scans (409 unknown_release).
"""
import json, os, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "stage-1-raw"))
src, port = sys.argv[1], sys.argv[2]
os.environ["BASE"] = f"http://127.0.0.1:{port}"
import h1
from h1 import call, check, key, code

data = tempfile.mkdtemp(prefix="rev-s2g1-")
env = {**os.environ, "PORT": port, "DATA_DIR": data, "HOST": "127.0.0.1"}
proc = subprocess.Popen([sys.executable, "-m", "app"], cwd=src, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
print(f"started pid {proc.pid} on {port}, data {data}", flush=True)
N = [0]


def aid():
    N[0] += 1; return f"X{N[0]}"


def rel(pkg, v, eco=None, day=0):
    b = {"package": pkg, "version": v, "day": day}
    if eco is not ...: b["ecosystem"] = eco
    if eco is None and "ecosystem" in b: del b["ecosystem"]
    return call("POST", "/releases", b, "F", key())


def relx(body):
    return call("POST", "/releases", {"day": 0, **body}, "F", key())


def adv(eco, pkg, ranges, a=None, **kw):
    b = {"advisory_id": a or aid(), "package": pkg, "ranges": ranges, "severity": 50, "likelihood": 10, "day": 0}
    if eco is not None: b["ecosystem"] = eco
    b.update(kw)
    return call("POST", "/advisories", b, "F", key())


def scan(d, entries, day=0):
    return call("POST", f"/deployments/{d}/scans", {"day": day, "packages": entries}, "S", key())


def dep(d):
    return call("GET", f"/deployments/{d}", tok="O")[1]["deployment"]


def older(eco, a, b, cid):
    s1, j1 = adv(eco, "ordp", [{"introduced": a, "fixed": b}])
    s2, j2 = adv(eco, "ordp", [{"introduced": b, "fixed": a}])
    check(cid, s1 == 201 and s2 == 422, f"{eco}: [{a} .. {b}) -> {s1} {code(j1) or ''}; reversed -> {s2} {code(j2) or ''} (want 201, 422)")


def same(eco, a, b, cid):
    s, j = adv(eco, "ordp", [{"introduced": a, "fixed": b}])
    p = f"same{N[0]}"; N[0] += 1
    s1, _ = rel(p, a, eco); s2, j2 = rel(p, b, eco)
    check(cid, s == 422 and s1 == 201 and s2 == 409 and code(j2) == "already_released",
          f"{eco}: range [{a} .. {b}) -> {s} (want 422); release {a} -> {s1}, then {b} -> {s2} {code(j2)} (want 409 already_released)")


def grammar(eco, ok, bad, cid):
    wrong = []
    for v in ok:
        s, j = adv(eco, "gram", [{"introduced": None, "fixed": v}])
        if s != 201: wrong.append(f"{v!r} -> {s} {code(j)} (want 201)")
    for v in bad:
        s, j = adv(eco, "gram", [{"introduced": None, "fixed": v}])
        if s != 422: wrong.append(f"{v!r} -> {s} {code(j)} (want 422)")
    check(cid, not wrong, wrong or f"{len(ok)} accepted, {len(bad)} refused as expected")


try:
    for _ in range(100):
        try:
            if call("GET", "/health")[0] == 200: break
        except Exception: pass
        time.sleep(0.1)
    h1.reset([{"deployment_id": d, "team_id": "t1", "criticality": 2, "windows": [0, 1, 2, 3, 4, 5, 6]} for d in ("d1", "d2", "d3", "d4")],
             [{"team_id": "t1", "token": "T1"}])

    # --- G1 field and default
    s, j = call("POST", "/releases", {"package": "libd", "version": "1.0.0", "day": 0}, "F", key())
    check("G1a release without ecosystem is plain", s == 201 and j["release"].get("ecosystem") == "plain", f"{s} {json.dumps(j)}")
    s, j = adv(None, "libd", [{"introduced": None, "fixed": "2.0.0"}], a="AD")
    check("G1b advisory without ecosystem is plain", s == 201 and j["advisory"].get("ecosystem") == "plain", f"{s} {json.dumps(j)[:200]}")
    s, j = scan("d1", [{"package": "libd", "version": "1.0.0"}])
    pk = j["deployment"]["packages"] if s == 200 else None
    check("G1c scan entry without ecosystem is plain", s == 200 and pk == [{"ecosystem": "plain", "package": "libd", "version": "1.0.0"}], f"{s} {pk}")
    s, j = call("POST", "/releases", {"ecosystem": "plain", "package": "libd", "version": "1.0.0", "day": 0}, "F", key())
    check("G1d explicit plain is the same package as no ecosystem", s == 409 and code(j) == "already_released", f"{s} {code(j)}")
    # --- G2 other values 422 (R2-a: null and "" too)
    bad = ["npm", "", None, 1, "Plain", "HERON", ["heron"], " heron"]
    w = []
    for v in bad:
        s, j = relx({"ecosystem": v, "package": "libb", "version": "1.0.0"})
        if not (s == 422 and code(j) == "validation_failed"): w.append(f"release {v!r} -> {s} {code(j)}")
        s, j = adv(v, "libb", [{"introduced": None, "fixed": "1.0.0"}]) if v is not None else call(
            "POST", "/advisories", {"advisory_id": aid(), "ecosystem": None, "package": "libb", "ranges": [{"introduced": None, "fixed": "1.0.0"}],
                                    "severity": 1, "likelihood": 1, "day": 0}, "F", key())
        if not (s == 422 and code(j) == "validation_failed"): w.append(f"advisory {v!r} -> {s} {code(j)}")
        s, j = scan("d4", [{"ecosystem": v, "package": "libd", "version": "1.0.0"}])
        if not (s == 422 and code(j) == "validation_failed"): w.append(f"scan entry {v!r} -> {s} {code(j)}")
    check("G2 any other ecosystem value (incl. null, \"\") is 422 on release, advisory, scan entry", not w, w or f"{len(bad)} values x 3 places refused")
    # --- G3 a package is its ecosystem and its name
    r = [rel("libz", "1.0.0", e)[0] for e in ("wren", "crane", "plain")] + [rel("libz", "1.0", "heron")[0]]
    check("G3a libz released in wren, crane, plain and heron: four packages", r == [201, 201, 201, 201], r)
    s, j = scan("d2", [{"ecosystem": "wren", "package": "libz", "version": "1.0.0"}, {"ecosystem": "crane", "package": "libz", "version": "1.0.0"}])
    check("G3b a deployment may run wren libz and crane libz", s == 200 and len(j["deployment"]["packages"]) == 2, f"{s} {json.dumps(j)[:250]}")
    s, j = scan("d3", [{"ecosystem": "crane", "package": "libz", "version": "1.0.0"}])
    s2, j2 = adv("wren", "libz", [{"introduced": None, "fixed": "2.0.0"}], a="AW")
    ex = call("GET", "/exposures?limit=500", tok="O")[1]["exposures"]
    got = sorted((e["deployment_id"], e["ecosystem"]) for e in ex if e["advisory_id"] == "AW")
    check("G3c an advisory on wren libz opens nothing on crane libz", got == [("d2", "wren")], f"AW exposures {got}")
    s, j = scan("d4", [{"ecosystem": "heron", "package": "libz", "version": "1.0.0"}])
    check("G3d unknown_release judged in the package's ecosystem (heron 1.0.0 = released heron 1.0)", s == 200, f"{s} {code(j)}")
    s, j = scan("d4", [{"ecosystem": "wren", "package": "libz", "version": "1.0"}])
    check("G3e wren text 1.0 is not a wren version -> 422", s == 422, f"{s} {code(j)}")
    # --- G4 every record carries ecosystem
    recs = {"release": rel("liba", "1.0.0", "wren")[1].get("release", {}),
            "advisory": call("GET", "/advisories/AW", tok="O")[1].get("advisory", {}),
            "deployment package": dep("d2")["packages"][0], "exposure": ex[0] if ex else {}}
    miss = [k for k, v in recs.items() if "ecosystem" not in v or "package" not in v]
    check("G4 release, advisory, deployment packages, exposure carry ecosystem beside package", not miss, miss or {k: v.get("ecosystem") for k, v in recs.items()})
    # --- G5 package order
    for p, e, v in [("a", "wren", "1.0.0"), ("a", "plain", "1.0.0"), ("b", "plain", "1.0.0"), ("z", "crane", "1.0"), ("a", "heron", "1.0"), ("0b", "plain", "1.0.0")]:
        rel(p, v, e)
    s, j = scan("d4", [{"ecosystem": "wren", "package": "a", "version": "1.0.0"}, {"package": "b", "version": "1.0.0"},
                       {"ecosystem": "crane", "package": "z", "version": "1.0"}, {"ecosystem": "plain", "package": "a", "version": "1.0.0"},
                       {"ecosystem": "heron", "package": "a", "version": "1.0"}, {"package": "0b", "version": "1.0.0"}])
    order = [(p["ecosystem"], p["package"]) for p in j["deployment"]["packages"]] if s == 200 else (s, j)
    want = [("crane", "z"), ("heron", "a"), ("plain", "0b"), ("plain", "a"), ("plain", "b"), ("wren", "a")]
    check("G5 packages in order of ecosystem, then name, as strings", order == want, f"{order}")
    o2 = [(p["ecosystem"], p["package"]) for p in dep("d4")["packages"]]
    check("G5b the same order on GET /deployments", o2 == want, o2)
    # --- G6 ?ecosystem=
    adv("heron", "a", [{"introduced": None, "fixed": "2.0"}], a="AH"); adv("crane", "z", [{"introduced": None, "fixed": "2.0"}], a="AC")
    allx = call("GET", "/exposures?limit=500", tok="O")[1]["exposures"]
    w = []
    for e in ("plain", "wren", "heron", "crane"):
        s, j = call("GET", f"/exposures?ecosystem={e}&limit=500", tok="O")
        if s != 200 or j["exposures"] != [x for x in allx if x["ecosystem"] == e]: w.append(f"{e}: {s}")
    check("G6a ?ecosystem=X lists exactly X's exposures, in order", not w, w or {e: sum(x['ecosystem'] == e for x in allx) for e in ("plain", "wren", "heron", "crane")})
    w = [f"{q!r} -> {s}" for q in ("", "npm", "Heron", "plain,wren") for s, j in [call("GET", f"/exposures?ecosystem={q}", tok="O")] if not (s == 422 and code(j) == "validation_failed")]
    check("G6b ?ecosystem= empty, unknown, wrong case -> 422 (R2-a)", not w, w)
    s, j = call("GET", "/exposures?ecosystem=heron&limit=1", tok="O"); first = j["exposures"]
    s2, j2 = call("GET", f"/exposures?ecosystem=heron&limit=500&after={first[0]['deployment_id']}/{first[0]['advisory_id']}", tok="O") if first else (0, {})
    hx = [x for x in allx if x["ecosystem"] == "heron"]
    check("G6c ecosystem works with limit and after", first == hx[:1] and j2.get("exposures") == hx[1:] and j["has_more"] == (len(hx) > 1), f"{len(hx)} heron; limit=1 has_more {j.get('has_more')}")
    s, j = call("GET", "/exposures?ecosystem=heron", tok="T1")
    check("G6d a team may filter its own", s == 200, s)

    # --- G7 grammars
    grammar("plain", ["0.0.0", "1.2.3", "999999999.0.1"], ["1.2", "1.2.3.4", "01.2.3", "1.2.3-rc.1", "1.2.3+b", "1000000000.0.0", "v1.2.3", ""], "G7a plain grammar (§3)")
    grammar("wren", ["1.4.0", "1.4.0-rc.2", "1.4.0+exp.7", "1.4.0-rc.2+exp.7", "1.0.0-0", "1.0.0--", "1.0.0-a-b.C9", "1.0.0+001", "1.0.0-0a"],
            ["1.4", "1.4.0-", "1.4.0+", "1.4.0-rc..1", "1.4.0-01", "1.4.0-rc.01", "01.4.0", "1.4.0-rc_1", "1.4.0+a..b", "1.4.0-1000000000", "1.4.0+a+b"], "G7b wren grammar")
    grammar("heron", ["2.0", "1.4.2", "1!0.3", "2.0rc1", "2.0.post3", "3.1.dev0", "1", "1.2.3.4.5", "0!1", "1.0a0", "1.0b9"],
            ["1.2.3.4.5.6", "1.0a1.post1", "1.0.a1", "1.0post1", "1.0rc", "1.0.dev", "01.0", "1.0rc01", "!1.0", "1!", "1.0-1", "1.0.post1.dev1", "a1.0", "1.0c1"], "G7c heron grammar")
    grammar("crane", ["1.2", "1.2-3", "2:0.9~rc1-1", "1.10+dfsg.1", "1", "1.010", "0:1", "1~", "1-a~b", "000000001"],
            ["a1.2", "1.2-", ":1.2", "1:", "1.2_3", "1.0000000001", "1-1234567890", "01:1.2", "1.2 3", "~1", "1:a"], "G7d crane grammar")
    # --- G8 orders
    older("plain", "1.9.0", "1.10.0", "G8a plain 1.9.0 < 1.10.0")
    for a, b in [("1.0.0-alpha", "1.0.0-alpha.beta"), ("1.0.0-alpha.beta", "1.0.0-alpha.1"), ("1.0.0-alpha.1", "1.0.0-beta"),
                 ("1.0.0-beta.2", "1.0.0-beta.11"), ("1.0.0-rc.1", "1.0.0"), ("1.0.0", "1.0.1-0"), ("1.0.0-Z", "1.0.0-a"), ("1.0.0-alpha", "1.0.0-alpha.0")]:
        older("wren", a, b, f"G8b wren {a} < {b}")
    for a, b in [("1.0.dev0", "1.0a1"), ("1.0a1", "1.0a2"), ("1.0a9", "1.0b1"), ("1.0b1", "1.0rc1"), ("1.0rc1", "1.0"), ("1.0", "1.0.post1"),
                 ("1.0.post1", "1.0.post2"), ("9.9", "1!0.1"), ("1.0.0.0.9", "1.1"), ("1.2", "1.10"), ("1.0.post9", "1.0.1.dev0")]:
        older("heron", a, b, f"G8c heron {a} < {b}")
    for a, b in [("1.0~rc1", "1.0"), ("1.0", "1.0a"), ("1.0a", "1.0.1"), ("1.0.1", "1.0+b"), ("1.0~~", "1.0~"), ("9.9", "1:0.1"),
                 ("1.2", "1.2-1"), ("1.0~rc1-1", "1.0-1"), ("1.9", "1.10"), ("1.0A", "1.0a"), ("1.0-1~", "1.0-1"), ("1.a", "1.+")]:
        older("crane", a, b, f"G8d crane {a} < {b}")
    # --- G9 64 characters
    long = {"wren": ("1.0.0-" + "a" * 58, "1.0.0-" + "a" * 59), "crane": ("1." + "a" * 62, "1." + "a" * 63),
            "heron": None, "plain": None}
    hb = "123456789!" + ".".join(["123456789"] * 4) + ".12345.post"
    long["heron"] = (hb + "1234", hb + "12345")
    assert [len(x) for x in long["heron"]] == [64, 65]
    w = []
    for e, (ok, too) in long.items() if False else [(k, v) for k, v in long.items() if v]:
        s, j = adv(e, "longp", [{"introduced": None, "fixed": ok}])
        if s != 201: w.append(f"{e} {len(ok)} chars -> {s} {code(j)}")
        if too:
            s, j = adv(e, "longp", [{"introduced": None, "fixed": too}])
            if s != 422: w.append(f"{e} {len(too)} chars -> {s} (want 422)")
            s, j = rel("longp", too, e)
            if s != 422: w.append(f"release {e} {len(too)} chars -> {s} (want 422)")
    check("G9 64 characters accepted, 65 refused (wren, heron, crane; plain cannot reach 64)", not w, w or {e: [len(x) for x in v if x] for e, v in long.items() if v})

    # --- G10 the same version
    same("heron", "1.0", "1.0.0", "G10a heron 1.0 = 1.0.0")
    same("heron", "0!2.0", "2.0.0.0.0", "G10b heron 0!2.0 = 2.0.0.0.0")
    same("wren", "1.0.0+a", "1.0.0+b", "G10c wren build metadata ignored")
    same("wren", "1.0.0-rc.1+x", "1.0.0-rc.1", "G10d wren 1.0.0-rc.1+x = 1.0.0-rc.1")
    same("crane", "1.2", "1.2-0", "G10e crane 1.2 = 1.2-0")
    same("crane", "0:1.2", "1.2", "G10f crane 0:1.2 = 1.2")
    same("crane", "1.010", "1.10", "G10g crane 1.010 = 1.10")
    same("crane", "1.0-00", "1.0", "G10h crane 1.0-00 = 1.0")
    rel("libs", "2.0", "heron")
    s, j = scan("d1", [{"ecosystem": "heron", "package": "libs", "version": "2.0.0.0"}])
    s2, j2 = scan("d1", [{"ecosystem": "heron", "package": "libs", "version": "2.0.1"}])
    check("G10i unknown_release by the same version: heron 2.0.0.0 known, 2.0.1 unknown", s == 200 and s2 == 409 and code(j2) == "unknown_release", f"{s}; {s2} {code(j2)}")
    s, j = call("POST", "/releases", {"package": "libz", "version": "1.0.0", "day": 0}, "F", key())
    check("G10j plain libz 1.0.0 again is already_released (plain is its own package)", s == 409 and code(j) == "already_released", f"{s} {code(j)}")

    # --- G11 text kept as written
    s, j = rel("libk", "3.0.0.0", "heron")
    check("G11a release keeps its text", s == 201 and j["release"]["version"] == "3.0.0.0", json.dumps(j))
    s, j = adv("heron", "libk", [{"introduced": "1.0.0", "fixed": "3.0"}, {"introduced": "0!4", "fixed": None}], a="AK")
    s2, j2 = call("GET", "/advisories/AK", tok="O")
    check("G11b ranges as published (POST and GET)", s == 201 and j["advisory"]["ranges"] == j2["advisory"]["ranges"] == [{"introduced": "1.0.0", "fixed": "3.0"}, {"introduced": "0!4", "fixed": None}],
          f"{json.dumps(j.get('advisory', {}).get('ranges'))} / {json.dumps(j2.get('advisory', {}).get('ranges'))}")
    rel("libk", "1.5", "heron")
    s, j = scan("d3", [{"ecosystem": "heron", "package": "libk", "version": "1.5.0"}])
    pk = dep("d3")["packages"]
    xk = [x for x in call("GET", "/exposures?deployment_id=d3", tok="O")[1]["exposures"] if x["advisory_id"] == "AK"]
    check("G11c deployment packages and exposure version as the scan wrote them", s == 200 and pk == [{"ecosystem": "heron", "package": "libk", "version": "1.5.0"}]
          and len(xk) == 1 and xk[0]["version"] == "1.5.0", f"{pk} {xk}")
finally:
    proc.kill(); proc.wait(10); print(f"stopped pid {proc.pid}", flush=True)
fails = [c for c, ok in h1.RES if not ok]
print(f"TOTAL {len(h1.RES)} checks, {len(fails)} failed {fails}")
