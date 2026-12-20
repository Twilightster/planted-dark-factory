"""Way 4, "spare slots": slots the plan would leave empty go to upgrades that open nothing.

Rests on §1 rule 3, which allows any upgrade "to a released version newer than the one it
runs" inside the windows, and rule 4, which only says when a plan may stop short. Advisories
name ranges of versions (§7); a deployment that already runs the newest release is outside a
range that ends at an older one. So when every upgrade that closes something is on the plan
and slots are left, they go to the pairs that are furthest behind, most critical first, and
only to a version that opens no exposure today.

The upgrades that close something come from the "look ahead" way.
"""
from . import policy_ahead, policy_common as common, versions
from .slots import Slots


def fill(state, day, slots, upgrades):
    plan = Slots(slots)
    for up in upgrades:
        plan.take(up["package"], versions.key(up["package"], up["version"]))
    if plan.full():
        return upgrades
    taken = {(u["deployment_id"], u["package"]) for u in upgrades}
    clock = common.Clock()
    found = []
    for dep_id, dep in state.deployments.items():
        if clock.expired():
            break
        crit, windows = state.values_on(dep_id, day)
        if day % 7 not in windows or state.frozen_on(dep_id, day):
            continue
        for package, running in dep["packages"].items():
            if (dep_id, package) in taken:
                continue
            rows = common.cover(state, package)
            if not rows or rows[-1][1] == running:
                continue
            here = versions.key(package, running)
            now = frozenset(a for a in state.by_package.get(package, ())
                            if versions.inside_keys(here, state.range_keys[a]))
            behind = 0
            target = None
            for vkey, ver, left in reversed(rows):
                if vkey <= here:
                    break
                behind += 1
                if target is None and left <= now:
                    target = ver
            if target is not None:
                found.append((-crit, -behind, dep_id, package, target))
    found.sort()
    out = list(upgrades)
    for _, _, dep_id, package, target in found:
        vkey = versions.key(package, target)
        if plan.fits(package, vkey):
            plan.take(package, vkey)
            out.append({"deployment_id": dep_id, "package": package, "version": target})
    return out


def plan(state, day, slots):
    return fill(state, day, slots, policy_ahead.plan(state, day, slots))
