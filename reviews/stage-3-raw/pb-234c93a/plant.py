"""Planted bugs 1-4 of stage 3 on 234c93a (Reviewer, clone only). python plant.py <PB> <stage-3/app dir>
Anchors re-made from reviews/stage-3-raw/neutral-g2/pb-dry/plant.py for the 234c93a tree."""
import pathlib, sys
pb, app = sys.argv[1], pathlib.Path(sys.argv[2])
EDITS = {
 # S3-02: requires limit off by one, 11 entries accepted
 "PB1": [("requires.py", "    if len(value) > MOST:\n", "    if len(value) > MOST + 1:\n")],
 # S3-12: via also names a package that is not top-level but requires the package (mid in the diamond)
 "PB3": [("requires.py", "                if self.top_level(at):\n",
          "                if self.top_level(at) or (at != package and at in self.up):\n")],
 # S3-19: the check of every requirement ON an upgraded package dropped
 "PB7-alt": [("rule3.py", "            for other in sorted(self.state.req_by.get(package, ())):\n",
              "            for other in ():\n")],
 # S3-23: the set search ignores the slots, then only the upgrades that fit are added: part of a set
 "PB7": [("rule3.py", "            if left < 0:\n", "            if False:\n"),
         ("policy_start.py", "                for name, version in found.items():\n                    self.add(dep_id, name, version)\n",
          "                for name, version in found.items():\n                    if self.board.slots.fits(name, versions.key(name, version)):\n                        self.add(dep_id, name, version)\n")],
}
for name, old, new in EDITS[pb]:
    f = app / name; s = f.read_text(encoding="utf-8")
    assert s.count(old) == 1, (pb, name)
    f.write_text(s.replace(old, new), encoding="utf-8")
print("planted", pb)
