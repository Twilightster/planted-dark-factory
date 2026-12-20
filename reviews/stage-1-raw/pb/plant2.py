import sys, pathlib
A = pathlib.Path(r"C:/Users/HP/AppData/Local/Temp/rev-c10-s1-gate-c22343c/stage-1/app")
BUGS = {
 "PB5": [("service.py", 'self.store.append({"op": op, "idem": idem})', 'self.store.append({"op": op})  # PB5: key records not journalled', 1),
         ("store.py", '            state = State.from_doc(snap["state"])\n', '            state = State.from_doc(snap["state"])\n            state.idem = {}  # PB5: key records not kept in the snapshot\n', 1)],
 "PB6": [("service.py", "            with self.lock:\n", "            with (contextlib.nullcontext() if req.path == \"/plans\" else self.lock):  # PB6\n", 1),
         ("service.py", "import threading\n", "import threading\nimport contextlib\n", 1)],
 "PB7": [("versions.py", 'validate.obj(r, ("introduced", "fixed"), what="a range")', 'validate.obj(r, ("introduced", "fixed"), optional=tuple(r) if type(r) is dict else (), what="a range")  # PB7', 1)],
 "PB8": [("exposures.py", "day > due", "day >= due", 3), ("planner.py", "day > due", "day >= due", 1)],
}
for f, old, new, n in BUGS[sys.argv[1]]:
    p = A / f; s = p.read_text(encoding="utf-8")
    assert s.count(old) == n, (f, old, s.count(old)); s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")
print("planted", sys.argv[1])
