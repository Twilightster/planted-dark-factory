"""Stage 4 way "spare": what a plan leaves free goes to exposures accepted on the plan's day.

Rests on "Accepted risk": "An exposure is **accepted** on a day when an acceptance of its
deployment and advisory has `from` at most that day and `until` at least that day." and "On a
day it is accepted, an exposure is not `overdue` and its weight (§11) is 0." So after `until`
the exposure weighs again, and by then a slot may be scarce. The starting policy leaves such an
exposure off its list, and rule 4 does not count it; rule 3 does not forbid its upgrade. So once
a plan is finished, an upgrade that closes an accepted exposure is added where it takes nothing
from the rest: on a slot the plan already has (a version others move to as well) or on a slot
that would stay free. The plan before it is kept whole, so rules 3 and 4 hold as they did.
"""
from . import accepted, policy_common, policy_start


def rows(state, day, candidates_of):
    """The list of §14 made of the accepted exposures only, without an upgrade that would open another exposure."""
    found, left_of = [], {}
    for row in candidates_of(state, day, True):
        _, dep_id, adv_id, target = row
        package = state.advisories[adv_id]["package"]
        left = left_of.get(package)
        if left is None:
            left = left_of[package] = {version: inside for _, version, inside in policy_common.cover(state, package)}
        if all(other in state.open[dep_id] for other in left.get(target, ())):
            found.append(row)
    return sorted(found, key=lambda c: (-c[0], c[1], c[2]))


def extend(state, day, slots, upgrades, clock, candidates_of):
    if clock.expired() or not state.acceptances:
        return upgrades
    listed = rows(state, day, candidates_of)
    if not listed:
        return upgrades
    build = policy_start.Build(state, slots)
    if build.offer(upgrades):      # the plan does not go in as it was made: it is kept as it is
        return upgrades
    build.rank(listed)
    return build.run()
