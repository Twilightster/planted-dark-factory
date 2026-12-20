"""Writes the two group 3 planted-bug patches against ad7e5f9's stage-2/, from a scratch clone.
Usage: python make_patches_g3.py <scratch clone at ad7e5f9> <out folder>"""
import pathlib, subprocess, sys
S, OUT = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
BUGS = {
 "S2-33": ("stage-2/app/transfer.py",
   '    new["freezes"] = []\n',
   '    new["freezes"] = []\n    new["idem"] = []   # PB S2-33: the stage-1 key records dropped on import\n'),
 "S2-27b": ("stage-2/app/state.py",
   '        if entry.get("op") is not None:\n            self.apply(entry["op"])',
   '        if entry.get("op") is not None and entry["op"].get("t") != "yank":   # PB S2-27b: a yank is lost on restart\n'
   '            self.apply(entry["op"])'),
}
for name, (f, a, b) in BUGS.items():
    p = S / f; s = p.read_text(encoding="utf-8")
    assert s.count(a) == 1, (name, "anchor")
    p.write_text(s.replace(a, b), encoding="utf-8", newline="\n")
    d = subprocess.run(["git", "-C", str(S), "diff", "--", "stage-2"], capture_output=True, text=True).stdout
    (OUT / f"{name}.patch").write_text(d, encoding="utf-8", newline="\n")
    subprocess.run(["git", "-C", str(S), "checkout", "--", "stage-2"], check=True)
    print(name, len(d.splitlines()), "lines")
print("dirty after:", subprocess.run(["git", "-C", str(S), "status", "--short"], capture_output=True, text=True).stdout or "none")
