"""Choosing a day's upgrades (spec §10, rules 3 and 4 of §1).

The policy is a setting, PLAN_POLICY. Unset, the service plans with the policy named in
DEFAULT, the one that measured the lowest loss (§11). PLAN_POLICY=baseline is the starting
policy of §14, word for word; the other names are the ways that were measured against it.
"""
import bisect
import os

from . import policy_ahead, policy_fade, policy_gain, policy_odds, policy_spare, versions

DEFAULT = "ahead"


def policy_name():
    return os.environ.get("PLAN_POLICY", DEFAULT)


def closing_version(state, adv_id, package, running):
    """The oldest released version newer than the running one outside every range of the advisory."""
    cache = state.close_cache.setdefault(package, {})
    hit = cache.get((adv_id, running), 0)
    if hit != 0:
        return hit
    released = state.sorted_rel.get(package, [])
    rkeys = state.range_keys[adv_id]
    target = None
    newer = bisect.bisect_right(released, versions.key(package, running), key=lambda r: r[0])
    for i in range(newer, len(released)):
        if not versions.inside_keys(released[i][0], rkeys):
            target = released[i][1]
            break
    cache[(adv_id, running)] = target
    return target


def in_window(state, dep_id, day):
    return day % 7 in state.values_on(dep_id, day)[1]


def candidates(state, day):
    """Every open exposure a plan for this day may close: [(weight, dep_id, adv_id, version)]."""
    found = []
    advisories = state.advisories
    for dep_id, mine in state.open.items():
        if not mine:
            continue
        crit, windows = state.values_on(dep_id, day)
        if day % 7 not in windows:
            continue
        running = state.deployments[dep_id]["packages"]
        for adv_id, (opened, due) in mine.items():
            adv = advisories[adv_id]
            package = adv["package"]
            target = closing_version(state, adv_id, package, running[package])
            if target is None:
                continue
            w = crit * adv["severity"]  # the weight on the plan's day (§11)
            if adv["exploited_day"] is not None and adv["exploited_day"] <= day:
                w *= 10
            if day > due:
                w *= 5
            found.append((w, dep_id, adv_id, target))
    return found


def baseline(state, day, slots):
    """§14: rank by weight, highest first, then deployment_id, then advisory_id; one per package."""
    ranked = sorted(candidates(state, day), key=lambda c: (-c[0], c[1], c[2]))
    upgrades = []
    taken = set()
    for _, dep_id, adv_id, target in ranked:
        if len(upgrades) >= slots:
            break
        package = state.advisories[adv_id]["package"]
        if (dep_id, package) in taken:
            continue
        taken.add((dep_id, package))
        upgrades.append({"deployment_id": dep_id, "package": package, "version": target})
    return upgrades


POLICIES = {
    "baseline": baseline,
    "gain": policy_gain.plan,
    "ahead": policy_ahead.plan,
    "odds": policy_odds.plan,
    "spare": policy_spare.plan,
    "fade": policy_fade.plan,
}


def make_plan(state, day, slots):
    return POLICIES.get(policy_name(), POLICIES[DEFAULT])(state, day, slots)
