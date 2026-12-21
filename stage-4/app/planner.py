"""Choosing a day's upgrades (spec §10, rules 3 and 4 of §1).

The policy is a setting, PLAN_POLICY. Unset, the service plans with the policy named in
DEFAULT, the one that measured the lowest loss (§11). PLAN_POLICY=baseline is the starting
policy of §14 as stage 3 words it ("A starting policy"): slots counted as in stage 2's "Plans",
no deployment frozen on the plan's day, no yanked release, and every upgrade one that rule 3
allows with the requirements of stage 3 (policy_start). The other names are the ways that
were measured against it: "ahead" was the default up to the stage 2 gate, "ride" (choose
together the upgrades that share a slot, then let every other deployment ride on the slots
taken) measured the lowest loss in the stage 2 improvement step. Each of them is made to keep
the stage 3 rules by policy_start.settle. "bundle" (policy_bundle: a set of one deployment's
upgrades weighed as one choice) measured the lowest loss in the stage 3 improvement step and
was the default up to the stage 4 improvement step; "fit" is the same without the sets. The stage 4 ways
(trust: "bundle" with every upgrade weighed by what the service's own plans and scans say it is
likely to do; policy_waived: accepted exposures on slots left free) were measured in the stage 4
improvement step; "sharp" measured the lowest loss there and is the default.
"""
import bisect
import os

from . import (accepted, policy_ahead, policy_bundle, policy_common, policy_fade, policy_gain, policy_group, policy_guard,
               policy_odds, policy_ride, policy_spare, policy_start, policy_waived, trust, versions)

DEFAULT = "sharp"


def policy_name():
    return os.environ.get("PLAN_POLICY", DEFAULT)


def closing_version(state, adv_id, package, running):
    """The oldest release, not yanked, newer than the running one and outside every range of the advisory."""
    cache = state.close_cache.setdefault(package, {})
    hit = cache.get((adv_id, running), 0)
    if hit != 0:
        return hit
    released = state.live_rel.get(package, [])
    rkeys = state.range_keys[adv_id]
    target = None
    newer = bisect.bisect_right(released, versions.key(package, running), key=lambda r: r[0])
    for i in range(newer, len(released)):
        if not versions.inside_keys(released[i][0], rkeys):
            target = released[i][1]
            break
    cache[(adv_id, running)] = target
    return target


def in_window(state, dep_id, day):
    return day % 7 in state.values_on(dep_id, day)[1]


def candidates(state, day, waived_only=False):
    """Every open exposure a plan for this day may close: [(weight, dep_id, adv_id, version)].

    With waived_only, the ones left off instead: those accepted on the plan's day (policy_waived).
    """
    found = []
    advisories = state.advisories
    for dep_id, mine in state.open.items():
        if not mine:
            continue
        crit, windows = state.values_on(dep_id, day)
        if day % 7 not in windows or state.frozen_on(dep_id, day):
            continue
        running = state.deployments[dep_id]["packages"]
        waived = accepted.of_day(state, dep_id, day)   # stage 4: accepted on the plan's day, left off the list
        for adv_id, (opened, due) in mine.items():
            if (adv_id in waived) != waived_only:
                continue
            adv = advisories[adv_id]
            package = adv["package"]
            target = closing_version(state, adv_id, package, running[package])
            if target is None:
                continue
            w = crit * adv["severity"]  # the weight on the plan's day (§11)
            if adv["exploited_day"] is not None and adv["exploited_day"] <= day:
                w *= 10
            if day > due:
                w *= 5
            found.append((w, dep_id, adv_id, target))
    return found


def ranked(state, day):
    """The list of §14: weight, highest first, then deployment_id, then advisory_id."""
    return sorted(candidates(state, day), key=lambda c: (-c[0], c[1], c[2]))


def baseline(state, day, slots):
    """The starting policy of §14 as stage 3 words it (see policy_start): stage 2's slots, rule 3's requirements."""
    return policy_start.plan(state, slots, ranked(state, day))


def settled(policy):
    """A way of an earlier stage, made to keep the rules 3 and 4 of stage 3 (see policy_start.settle)."""
    def plan(state, day, slots):
        return policy_start.settle(state, slots, policy(state, day, slots), lambda: ranked(state, day))
    return plan


def listed(policy):
    """A way of stage 3: it keeps rules 3 and 4 itself and is handed the list of §14 for its finish."""
    def plan(state, day, slots):
        return policy(state, day, slots, lambda: ranked(state, day))
    return plan


def trusting(mode):
    """A way of stage 4: "bundle" with each upgrade weighed by what the records say of such offers (trust)."""
    inner = listed(policy_bundle.plan)

    def plan(state, day, slots):
        trust.begin(mode)
        try:
            return inner(state, day, slots)
        finally:
            trust.end()
    return plan


def sparing(inner):
    """A way of stage 4: what the plan leaves free goes to exposures accepted on the day (policy_waived)."""
    def plan(state, day, slots):
        clock = policy_common.Clock()
        return policy_waived.extend(state, day, slots, inner(state, day, slots), clock, candidates)
    return plan


POLICIES = {
    "baseline": baseline,
    "gain": settled(policy_gain.plan),
    "ahead": settled(policy_ahead.plan),
    "odds": settled(policy_odds.plan),
    "spare": settled(policy_spare.plan),
    "fade": settled(policy_fade.plan),
    "group": settled(policy_group.plan),
    "ride": settled(policy_ride.plan),
    "wager": settled(policy_ride.plan_odds),
    "guard": settled(policy_ride.plan_guard),
    "fit": listed(policy_bundle.plan_fit),
    "bundle": listed(policy_bundle.plan),
    "doubt": trusting("doubt"),
    "hold": trusting("hold"),
    "crew": trusting("crew"),
    "sure": trusting("sure"),
    "late": trusting("late"),
    "both": trusting("both"),
    "calm": trusting("calm"),
    "spell": trusting("spell"),
    "wait": trusting("wait"),
    "chance": trusting("chance"),
    "even": trusting("even"),
    "mend": sparing(trusting("hold")),
    "mind": sparing(trusting("quick")),
    "quick": trusting("quick"),
    "fresh": trusting("fresh"),
    "sharp": trusting("sharp"),
    "clear": trusting("clear"),
    "quick": trusting("quick"),
}


def forget():
    """The service lets go of a state: no way keeps anything worked out on it."""
    policy_common.forget()
    policy_guard.forget()


def make_plan(state, day, slots):
    return POLICIES.get(policy_name(), POLICIES[DEFAULT])(state, day, slots)
