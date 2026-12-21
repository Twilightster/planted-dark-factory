"""Stage 2 way "ride": put the slots a plan has taken to full use.

Rests on stage 2 "Plans": upgrades of one wren, heron or crane package to the same version
"take one slot together, on however many deployments", and on rule 3 of §1, which allows any
upgrade "to a released version newer than the one it runs" inside the windows. Once a version
has a slot, moving more deployments to it costs nothing. And §7: an advisory's range ends at
its `fixed` version, so a deployment that already runs a newer release is not reached by an
advisory that is fixed by a release already out.

So after the plan of the way "group" is made, every other deployment in its windows and not
frozen that runs such a package at an older version rides along, when the version it would
move to lies in no advisory that the running version is outside of (nothing opens). Among
several versions with a slot it takes the newest.

PLAN_RIDE says in which plans: "full" (when unset) only in a plan that has taken every slot,
"always" in every plan. With slots to spare a plan then holds only upgrades that close an
exposure, which is how the room's acceptance tests read a plan; the text allows both.
"""
import os

from . import policy_common as common, policy_group, policy_guard, policy_odds, versions
from .slots import count


def rides_in(upgrades, slots):
    """Whether this plan takes riders: always, or only when it has no slot left."""
    if os.environ.get("PLAN_RIDE", "full") == "always":
        return True
    return count(upgrades, versions.key) >= slots


def riders(state, day, upgrades, clock, outlook=None):
    """The upgrades that ride on slots the plan has taken: [{deployment_id, package, version}].

    With an outlook (way "guard") a deployment does not ride to a version the records show to be
    reached more often than its own.
    """
    held = {}
    for up in upgrades:
        if not up["package"].startswith("plain/"):
            held.setdefault(up["package"], {})[versions.key(up["package"], up["version"])] = up["version"]
    if not held:
        return []
    planned = {(up["deployment_id"], up["package"]) for up in upgrades}
    order = {package: sorted(found, reverse=True) for package, found in held.items()}
    lies = {}   # (package, version key) -> advisories that contain it
    found = []
    for dep_id in sorted(state.deployments):
        if clock.expired():
            break
        crit, windows = state.values_on(dep_id, day)
        if day % 7 not in windows or state.frozen_on(dep_id, day):
            continue
        for package, running in state.deployments[dep_id]["packages"].items():
            if package not in held or (dep_id, package) in planned:
                continue
            here = versions.key(package, running)
            mine = lies.get((package, here))
            if mine is None:
                mine = lies[(package, here)] = common.lies_in(state, package, here)
            for vkey in order[package]:
                if vkey <= here:
                    break
                theirs = lies.get((package, vkey))
                if theirs is None:
                    theirs = lies[(package, vkey)] = common.lies_in(state, package, vkey)
                if theirs <= mine and (outlook is None or outlook.spared(package, crit, here, vkey) >= 0):
                    found.append({"deployment_id": dep_id, "package": package, "version": held[package][vkey]})
                    break
    return found


def plan(state, day, slots, chance_of=None, outlook=None):
    clock = common.Clock()
    upgrades = policy_group.plan(state, day, slots, chance_of, outlook)
    if not rides_in(upgrades, slots):
        return upgrades
    return upgrades + riders(state, day, upgrades, clock, outlook)


def plan_guard(state, day, slots):
    """The same, with the exposures an upgrade is expected to keep from opening counted in (see policy_guard)."""
    return plan(state, day, slots, None, policy_guard.Outlook(state))


def plan_odds(state, day, slots):
    """The same, with each exposure weighed by the chance its advisory becomes exploited (see policy_odds)."""
    rate = policy_odds.daily_rate(state, day)
    return plan(state, day, slots, lambda adv_id: min(1.0, rate * state.advisories[adv_id]["likelihood"] / 1000.0))
