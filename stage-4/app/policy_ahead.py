"""Way 2, "look ahead": a slot goes where it removes the most weight over the days to come.

Rests on §11 "A quarter's loss is the sum, over its days, of the weights of the exposures that
hold" and "5 if d > fix_by": an exposure that is not closed today goes on counting, and counts
five times as much once its fix-by day has passed. So an upgrade is worth the weight it removes
on every day of a span ahead, with the fix-by days that fall inside the span counted on the
days they apply, not the weight it removes today alone.

The span has two parts. PLAN_AHEAD_DAYS is the same for every pair (7 when unset: one round of
every deployment's windows). PLAN_AHEAD_GAP adds the days the pair would wait if it is skipped
today, since §1 rule 3 lets a plan upgrade "only deployments whose windows include the plan's
day": 1 adds the days to the deployment's next window; 2 (when unset) counts a window less when
it falls on a day of the week with few slots, as the service's own plans show them; 3 does
the same and leaves out the windows on days the deployment is frozen; 0 adds nothing.
"""
import os

from . import policy_common as common
from . import trust

DAYS = 7


def span_days():
    try:
        return max(0, int(os.environ.get("PLAN_AHEAD_DAYS", DAYS)))
    except ValueError:
        return DAYS


def gap_mode():
    """0: no gap; 1: days to the next window; 2: days to the next window that is likely to have a slot."""
    return os.environ.get("PLAN_AHEAD_GAP", "2")


def slot_shares(state, slots):
    """For each day of the week, the slots of its latest plan as a share of the most seen.

    From the service's own plans; a day of the week not planned yet counts like today.
    """
    seen = {}
    for plan_day in sorted(state.plans):
        seen[plan_day % 7] = state.plans[plan_day]["slots"]
    most = max([slots] + list(seen.values()))
    if most <= 0:
        return [1.0] * 7
    return [seen.get(weekday, slots) / most for weekday in range(7)]


def wait(windows, day, shares, far=28, frozen=()):
    """Days a pair skipped today can expect to wait: a window on a day with few slots counts for less.

    frozen holds (from, until) of the deployment's freezes: a window on a frozen day is no window.
    """
    left = 1.0
    days = 0.0
    for step in range(1, far + 1):
        weekday = (day + step) % 7
        if weekday in windows and not any(first <= day + step <= last for first, last in frozen):
            days += left * shares[weekday] * step
            left *= 1.0 - shares[weekday]
            if left <= 0.0:
                break
    return days + left * far


def horizon_of(state, day, slots):
    """horizon(pair): the days an upgrade of that pair is scored over."""
    days = span_days()
    mode = gap_mode()
    if mode == "1":
        return lambda pair: max(1, days + pair.gap)
    if mode in ("2", "3"):
        shares = slot_shares(state, slots)
        known = {}

        def with_wait(pair):
            windows = tuple(state.values_on(pair.dep_id, day)[1])
            if windows not in known:
                known[windows] = max(1, days + int(round(wait(windows, day, shares))))
            return known[windows]
        if mode == "2":
            return with_wait
        # stage 2 "Freezes": "On a day it is frozen, a plan has no upgrade of it, whatever its
        # windows", and a freeze is known from the day it is posted: the wait skips those days
        def thawed(pair):
            ahead = tuple(sorted((first, last) for first, last in state.frozen.get(pair.dep_id, ()) if last > day))
            if not ahead:
                return with_wait(pair)
            windows = tuple(state.values_on(pair.dep_id, day)[1])
            return max(1, days + int(round(wait(windows, day, shares, frozen=ahead))))
        return thawed
    return lambda pair: max(1, days)


def span(state, crit, adv_id, due, day, days, chance=0.0):
    """The weight of one exposure summed over `days` days from `day` on (§11).

    chance is the daily chance that an advisory not yet exploited becomes exploited; with it
    the sum is the expected weight.
    """
    adv = state.advisories[adv_id]
    base = crit * adv["severity"]
    exploited = adv["exploited_day"]
    if exploited is not None and exploited <= day:
        base *= 10
        exploited = None
        chance = 0.0
    if exploited is None and chance <= 0.0:
        # no day in the span changes the x10, so the sum is two runs of equal days: the same
        # total as the loop below, without walking the days
        in_time = min(days, max(0, due - day + 1))
        return float(base * (in_time + 5 * (days - in_time)))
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


def kept_value(state, day, horizon, chance_of=None):
    """value(pair, left) for a plan, with each advisory's weight over the span worked out once.

    §11: an exposure weighs its deployment's criticality times figures of the advisory, the
    fix-by day and the day. So the sum for criticality 1 is kept per package, running version,
    open exposures, span and advisories left, and a pair's value is its criticality times that
    sum: the same number as value_over(), since every term is a whole number. chance_of(advisory)
    is the daily chance it becomes exploited, when a way counts that in (see policy_odds).
    """
    kept = {}
    factor = trust.factors(state, day)   # stage 4: how likely the upgrade is carried out and still owed

    def value(pair, left):
        if pair.same is None:
            pair.same = (pair.package, pair.running, frozenset(pair.open.items()), horizon(pair))
        key = (pair.same, left)
        unit = kept.get(key)
        if unit is None:
            crit, pair.crit = pair.crit, 1
            try:
                unit = kept[key] = value_over(state, pair, left, day, pair.same[3], chance_of)
            finally:
                pair.crit = crit
        if factor is None:
            return pair.crit * unit
        return pair.crit * unit * factor(pair.dep_id, pair.package)
    return value


def plan(state, day, slots):
    return common.choose(state, day, slots, kept_value(state, day, horizon_of(state, day, slots)))
