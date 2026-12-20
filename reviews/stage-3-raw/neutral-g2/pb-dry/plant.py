"""Dry-run plants for the Reviewer (clone only). python plant.py <PB> <stage-3/app dir>"""
import pathlib, sys
pb, app = sys.argv[1], pathlib.Path(sys.argv[2])
EDITS = {
 "PB1": [("requires.py", "    if len(value) > MOST:\n", "    if len(value) > MOST + 1:\n")],
 "PB3": [("requires.py", "                if self.top_level(at):\n",
          "                if self.top_level(at) or (at != package and at in self.up):\n")],
 "PB7-alt": [("rule3.py", "            for above in sorted(state.req_by.get(package, ())):\n",
              "            for above in ():\n")],
 "PB7": [("rule3.py", "            if not self.room(moves):\n", "            if False:\n"),
         ("policy_start.py", "            for name, version in found.items():\n                self.add(dep_id, name, version)\n",
          "            for name, version in found.items():\n                if self.board.slots.fits(name, versions.key(name, version)):\n                    self.add(dep_id, name, version)\n")],
}
for name, old, new in EDITS[pb]:
    f = app / name; s = f.read_text(encoding="utf-8")
    assert s.count(old) == 1, (pb, name)
    f.write_text(s.replace(old, new), encoding="utf-8")
print("planted", pb)
