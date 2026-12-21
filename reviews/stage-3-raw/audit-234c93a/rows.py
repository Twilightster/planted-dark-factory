"""Per-row table for the stage-3 rule audit (Reviewer): for each RULES.md row S3-01..42, the
Builder-example column (agreed or not), the tests in tests/stage-3 that name the row (Class.test),
and the PASS lines of my own probe output on 234c93a that name the row.
    rows.py <tests/stage-3 folder> <raw folder> [--rule]"""
import pathlib, re, sys

tests, raw = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
repo = pathlib.Path(__file__).resolve().parents[3]
rows = {}
for line in (repo / "RULES.md").read_text(encoding="utf-8").splitlines():
    m = re.match(r"\| (S3-\d\d)( \*\*[A-Z ]+\*\*)? \| (.*)", line)
    if m:
        cells = m.group(3).split(" | ")
        rows[m.group(1)] = (m.group(2) or "").replace("*", "").strip(), cells

named = {}
for f in sorted(tests.glob("test_*.py")):
    cls = fn = None
    for line in f.read_text(encoding="utf-8").splitlines():
        c = re.match(r"class (\w+)", line)
        if c:
            cls, fn = c.group(1), None
        d = re.match(r"\s+def (test_\w+)", line)
        if d:
            fn = d.group(1)
        for rid in re.findall(r"S3-\d\d", line):
            if fn and cls:
                named.setdefault(rid, []).append(f"{f.stem}.{cls}.{fn}")

probe = {}
G2 = {"C11": ["S3-19", "S3-20"], "C12": ["S3-21"], "C13": ["S3-22", "S3-23"], "C14": ["S3-24"], "C25": ["S3-25", "S3-26", "S3-27"]}
for f in sorted(raw.glob("g*.txt")):
    for line in f.read_text(encoding="utf-8").splitlines():
        if not line.startswith(("PASS", "FAIL")):
            continue
        ok = line.startswith("PASS")
        ids = set(re.findall(r"S3-\d\d", line))
        for c, rs in G2.items():
            if re.search(rf"\b{c}\b", line):
                ids |= set(rs)
        for rid in ids:
            p = probe.setdefault(rid, [0, 0]); p[0 if ok else 1] += 1

if "--rule" in sys.argv:
    for rid, (flags, cells) in rows.items():
        print(rid, flags, "::", cells[0][:120])
    sys.exit()
print("| Row | Rule (RULES.md) | Example agreed | Tests naming the row (tests/stage-3) | My probe checks on 234c93a | Result |")
print("|---|---|---|---|---|---|")
bad = 0
for rid, (flags, cells) in rows.items():
    agreed = cells[2].split(" (")[0].strip() if len(cells) > 2 else "?"
    t = sorted(set(named.get(rid, [])))
    tn = (f"{len(t)}: " + ", ".join(x.split(".", 1)[1] for x in t[:3]) + (" …" if len(t) > 3 else "")) if t else "none"
    p = probe.get(rid, [0, 0])
    res = "PASS" if t and p[1] == 0 and agreed.startswith("agree") else "CHECK"
    bad += res != "PASS"
    rule = cells[0].replace("|", "/")
    rule = rule[:90] + ("…" if len(rule) > 90 else "")
    print(f"| {rid}{(' ' + flags) if flags else ''} | {rule} | {agreed} | {tn} | {p[0]} PASS, {p[1]} FAIL | {res} |")
print(f"\nrows {len(rows)} not-PASS {bad}")
