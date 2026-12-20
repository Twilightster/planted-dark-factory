"""Way 2, "look ahead": a slot goes where skipping it today costs the most until the next chance.

Rests on §1 rule 3 "A plan upgrades only deployments whose windows include the plan's day" and
§11 "A quarter's loss is the sum, over its days, of the weights of the exposures that hold":
a pair skipped today keeps its exposures at least until the deployment's next window, so the
upgrade is worth the weight it removes on every day up to that window, not on today alone.
§11 also multiplies by 5 once the day is past fix_by, so a fix-by day that falls before the
next window is counted on the days it applies.

PLAN_AHEAD_EXTRA adds days to that span (0 when unset); PLAN_AHEAD_GAP=0 leaves the days to
the next window out, so the span is the same for every pair.
"""
import os

from . import policy_common as common


def extra_days():
    try:
        return max(0, int(os.environ.get("PLAN_AHEAD_EXTRA", "0")))
    except ValueError:
        return 0


def use_gap():
    return os.environ.get("PLAN_AHEAD_GAP", "1") != "0"


def horizon(pair):
    """The days an upgrade of this pair is scored over."""
    return max(1, (pair.gap if use_gap() else 0) + extra_days())


def span(state, crit, adv_id, due, day, days, chance=0.0):
    """The weight of one exposure summed over `days` days from `day` on (§11).

    chance is the daily chance that an advisory not yet exploited becomes exploited; with it
    the sum is the expected weight.
    """
    adv = state.advisories[adv_id]
    base = crit * adv["severity"]
    exploited = adv["exploited_day"]
    total = 0.0
    safe = 1.0
    for step in range(days):
        t = day + step
        if exploited is not None and exploited <= t:
            factor = 10.0
        elif chance > 0.0:
            factor = 10.0 - 9.0 * safe  # 10 with the chance it has happened by now, else 1
            safe *= 1.0 - chance
        else:
            factor = 1.0
        total += base * factor * (5 if t > due else 1)
    return total


def value_over(state, pair, left, day, days, chance_of=None):
    worth = 0.0
    for adv_id, due in pair.open.items():
        if adv_id not in left:
            chance = chance_of(adv_id) if chance_of else 0.0
            worth += span(state, pair.crit, adv_id, due, day, days, chance)
    for adv_id in left:
        if adv_id not in pair.open:
            chance = chance_of(adv_id) if chance_of else 0.0
            worth -= span(state, pair.crit, adv_id, common.fresh_due(state, adv_id, day), day, days, chance)
    return worth


def plan(state, day, slots):
    def value(pair, left):
        return value_over(state, pair, left, day, horizon(pair))
    return common.choose(state, day, slots, value)
