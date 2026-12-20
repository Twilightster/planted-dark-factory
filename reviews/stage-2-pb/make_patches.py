"""Writes the four group 1 planted-bug patches against 78f6e2a's stage-2/, from a scratch clone.
Usage: python make_patches.py <scratch clone at 78f6e2a> <out folder>"""
import pathlib, subprocess, sys
S, OUT = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
BUGS = {
 "S2-08": ("stage-2/app/state.py",
   '        return self.rel_text.get(package, {}).get(versions.key(package, version))',
   '        text = self.rel_text.get(package, {}).get(versions.key(package, version))\n'
   '        return text if text == version else None   # PB S2-08: the same version taken as the same text'),
 "S2-14": ("stage-2/app/orders.py",
   '        return (1, int(text), "") if _NUMBER.fullmatch(text) else None',
   '        return (-1, int(text), "") if _NUMBER.fullmatch(text) else None   # PB S2-14: numeric older than alphanumeric'),
 "S2-18": ("stage-2/app/orders.py",
   '_HERON_RANK = {"dev": 0, "a": 1, "b": 2, "rc": 3, None: 4, "post": 5}',
   '_HERON_RANK = {"dev": 0, "a": 1, "b": 2, "rc": 3, None: 5, "post": 4}   # PB S2-18: .post older than no suffix'),
 "S2-21": ("stage-2/app/orders.py",
   '    if char == "~":\n        return 0',
   '    if char == "~":\n        return 2   # PB S2-21: ~ newer than the end of a run'),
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
