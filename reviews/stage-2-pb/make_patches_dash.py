"""Writes the dashboard planted-bug patches against ad7e5f9's stage-2/app/dashboard/page.js, from a scratch clone.
Usage: python make_patches_dash.py <scratch clone at ad7e5f9> <out folder>
D1  the empty option sends ?ecosystem= instead of no parameter
D2  overdue is ranked above exploited in -state
D3a rows cut at 49 instead of 50
D3b rows cut at 51 instead of 50 (asks the service for 51 and shows 51)
D4  the summary stays visible (and filled) after a failed open that follows a good one"""
import pathlib, subprocess, sys
S, OUT = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
F = "stage-2/app/dashboard/page.js"
BUGS = {
 "D1": [('"/exposures?limit=" + ROWS + (chosen ? "&ecosystem=" + encodeURIComponent(chosen) : "")',
         '"/exposures?limit=" + ROWS + "&ecosystem=" + encodeURIComponent(chosen)   /* PB D1 */')],
 "D2": [('var state = e.exploited ? "exploited" : e.overdue ? "overdue" : "open";',
         'var state = e.overdue ? "overdue" : e.exploited ? "exploited" : "open";   // PB D2')],
 "D3a": [("list.exposures.slice(0, ROWS)", "list.exposures.slice(0, ROWS - 1)   /* PB D3a */")],
 "D3b": [("list.exposures.slice(0, ROWS)", "list.exposures.slice(0, ROWS + 1)   /* PB D3b */"),
         ('"/exposures?limit=" + ROWS + (', '"/exposures?limit=" + (ROWS + 1) + (')],
 "D4": [("    el.fleet.hidden = true;\n", "    // PB D4: the summary is left on the page\n"),
        ("""    FIGURES.forEach(function (f) { document.querySelector('[data-testid="' + f[0] + '"]').textContent = ""; });\n    el.table.hidden = true;""",
         "    el.table.hidden = true;")],
}
for name, edits in BUGS.items():
    p = S / F; s = p.read_text(encoding="utf-8")
    for a, b in edits:
        assert s.count(a) == 1, (name, "anchor", a)
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")
    d = subprocess.run(["git", "-C", str(S), "diff", "--", "stage-2"], capture_output=True, text=True).stdout
    (OUT / f"{name}.patch").write_text(d, encoding="utf-8", newline="\n")
    subprocess.run(["git", "-C", str(S), "checkout", "--", "stage-2"], check=True)
    print(name, len(d.splitlines()), "lines")
print("dirty after:", subprocess.run(["git", "-C", str(S), "status", "--short"], capture_output=True, text=True).stdout or "none")
