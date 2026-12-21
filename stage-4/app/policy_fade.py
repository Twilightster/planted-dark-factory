"""Way 5, "fade": like looking ahead, with the chance that an exposure is gone before a day counts.

Rests on §8, where teams also deploy on their own, and §11 "the sum, over its days, of the
weights of the exposures that hold": an exposure that is not closed today may still be closed
before a later day, by the team or by a later plan, and then that day's weight is not saved by
today's upgrade. So each day ahead counts with the chance that the exposure still holds then.

The text gives no figure for that chance. The service works it out from its own records while
it runs: the exposures it has seen close, against the days exposures stood open. PLAN_FADE=self
counts only the closings no plan asked for; PLAN_FADE=any (the default of this way) counts
every closing. Before enough closings are on record this way plans like "look ahead".
"""
import os

from . import policy_ahead, policy_common as common

MIN_CLOSED = 20   # with fewer closings on record the rate is not trusted
FAR = 3650        # days: far enough that a longer sum changes nothing

_SEEN = {"key": None, "rate": 0.0}


def daily_rate(state, day):
    """Closings per exposure-day so far, from the service's own records."""
    only_self = os.environ.get("PLAN_FADE", "any") == "self"
    key = (id(state), day, len(state.closed), len(state.plans), only_self)
    if _SEEN["key"] == key:
        return _SEEN["rate"]
    planned = set()
    if only_self:
        for plan in state.plans.values():
            for up in plan["upgrades"]:
                planned.add((plan["day"], up["deployment_id"], up["package"]))
    closings = 0
    days = 0
    for dep_id, adv_id, opened, _, closed_day in state.closed:
        if closed_day < 0:
            continue   # taken back by a late scan
        days += max(0, closed_day - opened)
        if only_self and (closed_day, dep_id, state.advisories[adv_id]["package"]) in planned:
            continue
        closings += 1
    for mine in state.open.values():
        for opened, _ in mine.values():
            days += max(0, day - opened)
    rate = closings / days if closings >= MIN_CLOSED and days > 0 else 0.0
    _SEEN["key"] = key
    _SEEN["rate"] = min(rate, 0.9)
    return _SEEN["rate"]


def faded(state, crit, adv_id, due, day, keep):
    """The weight of one exposure over the days ahead, each day counted with keep ** days-ahead."""
    adv = state.advisories[adv_id]
    base = crit * adv["severity"]
    if adv["exploited_day"] is not None and adv["exploited_day"] <= day:
        base *= 10
    in_time = min(FAR, max(0, due - day + 1))          # days ahead that are not past fix_by
    turn = keep ** in_time
    before = (1.0 - turn) / (1.0 - keep)
    after = (turn - keep ** FAR) / (1.0 - keep)
    return base * (before + 5.0 * after)


def plan(state, day, slots):
    rate = daily_rate(state, day)
    if rate <= 0.0:
        return policy_ahead.plan(state, day, slots)
    keep = 1.0 - rate

    def value(pair, left):
        worth = 0.0
        for adv_id, due in pair.open.items():
            if adv_id not in left:
                worth += faded(state, pair.crit, adv_id, due, day, keep)
        for adv_id in left:
            if adv_id not in pair.open:
                worth -= faded(state, pair.crit, adv_id, common.fresh_due(state, adv_id, day), day, keep)
        return worth
    return common.choose(state, day, slots, value)
