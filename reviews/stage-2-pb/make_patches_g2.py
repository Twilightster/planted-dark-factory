"""Writes the three group 2 planted-bug patches against a8183c6's stage-2/, from a scratch clone.
Usage: python make_patches_g2.py <scratch clone at a8183c6> <out folder>"""
import pathlib, subprocess, sys
S, OUT = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
BUGS = {
 "S2-22": ("stage-2/app/slots.py",
   '        if package.startswith("plain/"):\n            self.used += 1',
   '        if True:   # PB S2-22: every upgrade takes a slot of its own, as in plain\n            self.used += 1'),
 "S2-27": ("stage-2/app/state.py",
   '        self.live_rel[package] = [r for r in self.live_rel.get(package, []) if r[0] != vkey]\n',
   '        # PB S2-27: the yanked release is left among the releases a plan may target\n'),
 "S2-32": ("stage-2/app/state.py",
   '        return any(first <= day <= last for first, last in self.frozen.get(dep_id, ()))',
   '        return any(first <= day < last for first, last in self.frozen.get(dep_id, ()))   # PB S2-32: until exclusive'),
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
