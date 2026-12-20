"""Choosing a day's upgrades (spec §10, rules 3 and 4 of §1).

The policy is a setting: PLAN_POLICY=baseline is the starting policy of §14, word for word.
"""
import os

from . import exposures, versions


def policy_name():
    return os.environ.get("PLAN_POLICY", "baseline")


def newer_releases(state, package, running):
    """Released versions of a package newer than the running one, oldest first: [(key, text)]."""
    rkey = versions.key(running)
    return sorted((versions.key(v), v) for v in state.releases.get(package, ()) if versions.key(v) > rkey)


def closing_version(state, adv, running):
    """The oldest released version newer than the running one outside every range of the advisory."""
    for vkey, text in newer_releases(state, adv["package"], running):
        if not versions.inside_any(vkey, adv["ranges"]):
            return text
    return None


def in_window(state, dep_id, day):
    return day % 7 in state.values_on(dep_id, day)[1]


def candidates(state, day):
    """Every open exposure a plan for this day may close: [(weight, dep_id, adv_id, version)]."""
    found = []
    for dep_id, mine in state.open.items():
        if not mine or not in_window(state, dep_id, day):
            continue
        running = state.deployments[dep_id]["packages"]
        for adv_id in mine:
            adv = state.advisories[adv_id]
            target = closing_version(state, adv, running[adv["package"]])
            if target is not None:
                found.append((exposures.weight(state, dep_id, adv_id, day), dep_id, adv_id, target))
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


POLICIES = {"baseline": baseline}


def make_plan(state, day, slots):
    return POLICIES.get(policy_name(), baseline)(state, day, slots)
