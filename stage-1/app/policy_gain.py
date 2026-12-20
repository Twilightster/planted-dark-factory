"""Way 1, "gain per slot": a slot goes to the pair whose upgrade removes the most weight today.

Rests on §10 "An upgrade closes an exposure when the advisory's ranges do not contain the
upgrade's version" and §1 rule 3 "at most one per deployment and package": one upgrade can
close several exposures of a pair at once, and a version inside another advisory's range
opens a new one. So the upgrade is scored by the weight it closes minus the weight it opens,
over every advisory on the package, and the version is the one that leaves the least.
"""
from . import policy_common as common


def plan(state, day, slots):
    def value(pair, left):
        gain = 0
        for adv_id, due in pair.open.items():
            if adv_id not in left:
                gain += common.weight(state, pair.crit, adv_id, due, day)
        for adv_id in left:
            if adv_id not in pair.open:
                gain -= common.weight(state, pair.crit, adv_id, common.fresh_due(state, adv_id, day), day)
        return gain
    return common.choose(state, day, slots, value)
