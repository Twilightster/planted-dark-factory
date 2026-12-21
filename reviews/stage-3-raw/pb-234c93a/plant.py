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
# Group 3, same anchors as reviews/stage-3-raw/neutral-g2/pb-dry/plant.py *@af90960 (unchanged in 234c93a)
# S3-30: as_of reads the state one day early (a request on day as_of is left out)
EDITS["PB4"] = [("past.py", "                if day > self.day:\n", "                if day >= self.day:\n")]
# S3-32: overdue is judged against the present day, not as_of
EDITS["PB5"] = [("past.py", "\"overdue\": self.day > due}", "\"overdue\": self.state.day > due}")]
# S3-37: after a restart the replay keeps only a deployment's latest scan, so its past scans are lost
EDITS["PB6"] = [("state.py", "        if entry.get(\"op\") is not None:\n            self.apply(entry[\"op\"])\n",
                 "        if entry.get(\"op\") is not None:\n            self.apply(entry[\"op\"])\n"
                 "            if entry[\"op\"][\"t\"] == \"scan\":\n"
                 "                d = self.deployments[entry[\"op\"][\"deployment_id\"]]\n"
                 "                d[\"scans\"] = [[d[\"last_scan_day\"], dict(d[\"packages\"])]]\n")]
# S3-39: after a stage-2 import the as_of floor is 0 instead of the document's highest day
EDITS["PB8"] = [("upgrade.py", "    new[\"floor\"] = doc[\"day\"]\n", "    new[\"floor\"] = 0\n")]
for name, old, new in EDITS[pb]:
    f = app / name; s = f.read_text(encoding="utf-8")
    assert s.count(old) == 1, (pb, name)
    f.write_text(s.replace(old, new), encoding="utf-8")
print("planted", pb)
