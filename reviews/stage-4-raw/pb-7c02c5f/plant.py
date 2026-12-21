"""Plants one stage-4 bug (RULES PB rows) in <app folder>. Usage: python plant.py PB-10|PB-18|PB-19|PB-21|... <stage-4/app>"""
import pathlib, sys
PB, APP = sys.argv[1], pathlib.Path(sys.argv[2])
EDITS = {
    # S4-10: a refused amendment of a withdrawn advisory still stores its severity
    "PB-10": ("handlers/amend.py",
              '        adv = standing(state, params["advisory_id"])\n        op = {"t": "amendment"',
              '        if "severity" in clean:   # PLANTED PB-10\n            state.advisories[params["advisory_id"]]["severity"] = clean["severity"]\n'
              '        adv = standing(state, params["advisory_id"])\n        op = {"t": "amendment"'),
    # S4-18: an exposure parted by a late scan keeps its old opened_day when it holds again
    "PB-18": ("late.py",
              "        opened = alive.get(adv_id)\n        for moment in moments:",
              "        opened = alive.get(adv_id); first = opened   # PLANTED PB-18\n        for moment in moments:"),
    "PB-18b": ("late.py",
               "            if holds and opened is None:\n                opened = moment[0]",
               "            if holds and opened is None:\n                opened = first if first is not None else moment[0]"),
    # S4-19: fix_by of an open exposure is not moved to the severity an amendment gives
    "PB-19": ("exposures.py",
              "        if held is not None:\n            held[1] = fix_by(held[0], severity)",
              "        if held is not None and False:   # PLANTED PB-19\n            held[1] = fix_by(held[0], severity)"),
    # S4-21: the late-scan bound is 15 days instead of 14
    "PB-21": ("late.py", "DAYS = 14 ", "DAYS = 15 "),
    # S4-22: a late scan replaces what the deployment runs now, even when a later scan exists
    "PB-22": ("late.py",
              '    if place == len(scans):\n        dep["packages"] = report   # no later scan: this is what it runs now\n    else:',
              '    dep["packages"] = report   # PLANTED PB-22\n    if place != len(scans):'),
    # S4-26: the known cut goes by day, not by order of acceptance: late scans accepted after the cut still count
    "PB-26": ("moments.py",
              "        if number >= cut and scan_day <= day",
              "        if number < 0 and scan_day <= day"),
    # S4-32: accepted_until leaves out the acceptance's last day
    "PB-32": ("accepted.py",
              "        if first <= day <= last and (cut is None",
              "        if first <= day < last and (cut is None"),
    # S4-40: acceptances are not replayed from the journal after a restart
    "PB-40": ("state.py",
              '        if entry.get("op") is not None:\n            self.apply(entry["op"])',
              '        if entry.get("op") is not None and entry["op"].get("t") != "acceptance":   # PLANTED PB-40\n            self.apply(entry["op"])'),
}
for key in [k for k in EDITS if k == PB or k.startswith(PB) and k[len(PB):] in ("b",)]:
    f, old, new = EDITS[key]; p = APP / f; t = p.read_text(encoding="utf-8")
    assert t.count(old) == 1, (key, f, t.count(old)); p.write_text(t.replace(old, new), encoding="utf-8", newline="\n")
print("planted", PB)
