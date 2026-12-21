"""PB7-alt (S3-19) and PB7 (S3-23) for the improved planner "bundle" (Reviewer, clone only).
python plant.py <PB7-alt|PB7> <stage-3/app dir>. Written on 7768fee; see NOTE.md for where each sits."""
import pathlib, sys
pb, app = sys.argv[1], pathlib.Path(sys.argv[2])
EDITS = {
 # S3-19, "so does every requirement on an upgraded package": dropped inside the bundle plan only.
 # The board the bundle way builds on (scarce days) stops seeing requirements ON a package, so
 # single(), fill() and the finish all take an upgrade that breaks a requirement on its package.
 "PB7-alt": [("policy_bundle.py",
              "    build = policy_start.Build(state, slots)\n    weigher = Weigher(state, day, slots)\n",
              "    build = policy_start.Build(state, slots)\n    build.board.required_by = lambda package: ()\n"
              "    weigher = Weigher(state, day, slots)\n")],
 # S3-23, "With two slots no set fits" + "carried out at the same time": the set search no longer
 # stops at the free slots, and the bundle's fill() (and the finish's add_set) then add only the
 # upgrades of the set that fit, one at a time: part of a set goes into the plan.
 "PB7": [("rule3.py", "            if left < 0:\n", "            if False:\n"),
         ("policy_bundle.py", "        for name, version in moves.items():\n            build.add(dep_id, name, version)\n",
          "        for name, version in moves.items():\n            if slots.fits(name, versions.key(name, version)):\n"
          "                build.add(dep_id, name, version)\n"),
         ("policy_start.py", "                for name, version in found.items():\n                    self.add(dep_id, name, version)\n",
          "                for name, version in found.items():\n                    if self.board.slots.fits(name, versions.key(name, version)):\n"
          "                        self.add(dep_id, name, version)\n")],
}
for name, old, new in EDITS[pb]:
    f = app / name; s = f.read_text(encoding="utf-8")
    assert s.count(old) == 1, (pb, name, s.count(old))
    f.write_text(s.replace(old, new), encoding="utf-8")
print("planted", pb)
