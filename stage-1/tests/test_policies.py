"""Every plan policy keeps rules 3 and 4 of §1, also when its clock stops the improving work at once."""
import os
import random
import unittest

import helpers
from app import planner, policy_boot, versions

policy_boot.register()


def build(running, seed):
    """A small random fleet with releases, advisories and scans, through the API."""
    rnd = random.Random(seed)
    deps = [{"deployment_id": "d%d" % i, "team_id": "t1", "criticality": rnd.randint(1, 5),
             "windows": sorted(rnd.sample(range(7), rnd.randint(1, 4)))} for i in range(8)]
    doc = dict(helpers.RESET, deployments=deps)
    assert running.reset(doc)[0] == 204
    released = {}
    for package in ("alpha", "beta", "gamma"):
        released[package] = ["%d.%d.0" % (major, minor) for major in (1, 2) for minor in range(4)]
        for version in released[package]:
            assert running.post("/releases", {"day": 0, "package": package, "version": version}, "tok-feed")[0] == 201
    for n in range(9):
        package = rnd.choice(sorted(released))
        ranges = []
        for _ in range(rnd.randint(1, 2)):
            low, high = sorted(rnd.sample(range(len(released[package]) + 1), 2))
            ranges.append({"introduced": released[package][low] if low else None,
                           "fixed": released[package][high] if high < len(released[package]) else None})
        body = {"advisory_id": "A%d" % n, "package": package, "ranges": ranges,
                "severity": rnd.randint(0, 100), "likelihood": rnd.randint(0, 1000), "day": 0}
        assert running.post("/advisories", body, "tok-feed")[0] == 201
    for n in (1, 4):
        assert running.post("/advisories/A%d/exploited" % n, {"day": 0}, "tok-feed")[0] == 200
    for dep in deps:
        packages = [{"package": p, "version": rnd.choice(released[p])}
                    for p in sorted(released) if rnd.random() < 0.8]
        path = "/deployments/%s/scans" % dep["deployment_id"]
        assert running.post(path, {"day": 0, "packages": packages}, "tok-scan")[0] == 200


def check(test, state, day, slots, upgrades, label):
    """Rules 3 and 4 of §1 for one plan."""
    test.assertLessEqual(len(upgrades), slots, label)
    seen = set()
    for up in upgrades:
        dep = state.deployments[up["deployment_id"]]
        test.assertIn(day % 7, state.values_on(up["deployment_id"], day)[1], label)
        test.assertIn(up["package"], dep["packages"], label)
        test.assertIn(up["version"], state.releases[up["package"]], label)
        test.assertGreater(versions.key(up["version"]), versions.key(dep["packages"][up["package"]]), label)
        test.assertNotIn((up["deployment_id"], up["package"]), seen, label)
        seen.add((up["deployment_id"], up["package"]))
    if len(upgrades) == slots:
        return
    for dep_id, mine in state.open.items():
        if day % 7 not in state.values_on(dep_id, day)[1]:
            continue
        for adv_id in mine:
            package = state.advisories[adv_id]["package"]
            if (dep_id, package) in seen:
                continue
            here = versions.key(state.deployments[dep_id]["packages"][package])
            for version in state.releases[package]:
                closes = versions.key(version) > here and not versions.inside_keys(
                    versions.key(version), state.range_keys[adv_id])
                test.assertFalse(closes, "%s: %s/%s could still be closed by %s" % (label, dep_id, adv_id, version))


class Policies(unittest.TestCase):
    def setUp(self):
        self.running = helpers.Running()
        self.saved = os.environ.get("PLAN_CLOCK_SHARE")

    def tearDown(self):
        self.running.stop()
        if self.saved is None:
            os.environ.pop("PLAN_CLOCK_SHARE", None)
        else:
            os.environ["PLAN_CLOCK_SHARE"] = self.saved

    def test_rules_3_and_4_for_every_policy(self):
        for seed in (11, 12):
            build(self.running, seed)
            state = self.running.service.state
            for share in ("0.5", "0"):
                os.environ["PLAN_CLOCK_SHARE"] = share
                for name, policy in sorted(planner.POLICIES.items()):
                    for day in range(0, 7):
                        for slots in (0, 1, 3, 1000):
                            label = "%s seed %d day %d slots %d clock %s" % (name, seed, day, slots, share)
                            check(self, state, day, slots, policy(state, day, slots), label)

    def test_gain_takes_the_version_that_closes_both(self):
        """Two advisories on one pair: one upgrade to a version outside both, not one each."""
        running = self.running
        running.reset()
        for version in ("1.0.0", "1.1.0", "1.2.0", "1.3.0"):
            running.post("/releases", {"day": 0, "package": "libz", "version": version}, "tok-feed")
        for adv_id, fixed, severity in (("A1", "1.1.0", 90), ("A2", "1.3.0", 20)):
            running.post("/advisories", {"advisory_id": adv_id, "package": "libz", "severity": severity,
                                         "likelihood": 0, "day": 0,
                                         "ranges": [{"introduced": None, "fixed": fixed}]}, "tok-feed")
        running.post("/deployments/d1/scans", {"day": 0, "packages": [{"package": "libz", "version": "1.0.0"}]},
                     "tok-scan")
        state = running.service.state
        self.assertEqual(planner.POLICIES["baseline"](state, 0, 5),
                         [{"deployment_id": "d1", "package": "libz", "version": "1.1.0"}])
        for name in ("gain", "ahead", "odds", "spare"):
            self.assertEqual(planner.POLICIES[name](state, 0, 5),
                             [{"deployment_id": "d1", "package": "libz", "version": "1.3.0"}], name)


if __name__ == "__main__":
    unittest.main()
