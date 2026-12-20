"""Way 2, "look ahead": a slot goes where it removes the most weight over the days to come.

Rests on §11 "A quarter's loss is the sum, over its days, of the weights of the exposures that
hold" and "5 if d > fix_by": an exposure that is not closed today goes on counting, and counts
five times as much once its fix-by day has passed. So an upgrade is worth the weight it removes
on every day of a span ahead, with the fix-by days that fall inside the span counted on the
days they apply, not the weight it removes today alone.

PLAN_AHEAD_DAYS is the length of that span (14 when unset: two weeks, so every deployment's
windows come round twice). PLAN_AHEAD_GAP=1 adds the days until the deployment's next window
(§1 rule 3 "only deployments whose windows include the plan's day"), the first form of this
way: a pair skipped today keeps its exposures at least that long.
"""
import os

from . import policy_common as common

DAYS = 14


def span_days():
    try:
        return max(0, int(os.environ.get("PLAN_AHEAD_DAYS", DAYS)))
    except ValueError:
        return DAYS


def use_gap():
    return os.environ.get("PLAN_AHEAD_GAP", "0") == "1"


def horizon(pair):
    """The days an upgrade of this pair is scored over."""
    return max(1, span_days() + (pair.gap if use_gap() else 0))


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
