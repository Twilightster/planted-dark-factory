"""Way 3, "odds": like looking ahead, with the chance that an advisory becomes exploited.

Rests on §7 "`likelihood` an integer from 0 to 1,000 (per mille)" and §11 "10 if the
advisory's exploited_day <= d": an advisory that is likely to be exploited soon will weigh
ten times as much on the days after, so its exposures are worth closing earlier.

The text gives the likelihood but not the time it refers to. The service works that out from
its own records while it runs: it counts the advisories that were flagged exploited against
the days each advisory stood unflagged, weighted by its likelihood. Before it has seen
enough, the chance is taken as nil and this way plans like "look ahead".
"""
from . import policy_ahead, policy_common as common

MIN_FLAGGED = 3  # with fewer exploited advisories on record the rate is not trusted


def daily_rate(state, day):
    """Flagged advisories per (likelihood-weighted) advisory-day, from the records so far."""
    flagged = 0
    at_risk = 0.0
    for adv in state.advisories.values():
        end = day
        if adv["exploited_day"] is not None:
            flagged += 1
            end = adv["exploited_day"]
        at_risk += adv["likelihood"] / 1000.0 * max(0, end - adv["published_day"])
    if flagged < MIN_FLAGGED or at_risk <= 0.0:
        return 0.0
    return flagged / at_risk


def plan(state, day, slots):
    rate = daily_rate(state, day)
    horizon = policy_ahead.horizon_of(state, day, slots)

    def chance_of(adv_id):
        return min(1.0, rate * state.advisories[adv_id]["likelihood"] / 1000.0)

    def value(pair, left):
        return policy_ahead.value_over(state, pair, left, day, horizon(pair), chance_of)
    return common.choose(state, day, slots, value)
