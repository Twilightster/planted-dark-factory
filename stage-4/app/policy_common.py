"""What every improved plan policy reads from the state: the pairs it may upgrade today.

A pair is one deployment and one package it runs (rule 3 of §1 allows one upgrade per pair).
For a pair this file works out which released versions are newer than the running one, which
advisories each of them still lies inside, and what each exposure weighs (§11).
"""
import bisect
import os
import threading
import time

from . import accepted, exposures, load, versions
from .slots import Slots

_CACHE = {"state": None, "cover": {}, "options": {}}


def _tables(state):
    if _CACHE["state"] is not state:
        _CACHE["state"] = state
        _CACHE["cover"] = {}
        _CACHE["options"] = {}
    return _CACHE


def forget():
    """The service lets go of a state: what was worked out on it goes too, and so the state can."""
    _CACHE.update(state=None, cover={}, options={})


def cover(state, package):
    """[(version key, version, advisories whose ranges contain it)] for every release not yanked, oldest first."""
    tables = _tables(state)
    released = state.live_rel.get(package, [])
    advs = state.by_package.get(package, ())
    mark = (len(released), len(advs), len(state.yanked.get(package, ())), state.range_mark.get(package, 0))
    hit = tables["cover"].get(package)
    if hit is not None and hit[0] == mark:
        return hit[1]
    rows = [(vkey, ver, frozenset(a for a in advs if versions.inside_keys(vkey, state.range_keys[a])))
            for vkey, ver in released]
    tables["cover"][package] = (mark, rows)
    tables["options"].pop(package, None)
    return rows


def options(state, package, running):
    """The upgrades worth looking at for a pair: [(oldest version, newest version, advisories left)].

    Only versions newer than the running one, one entry per distinct set of advisories left, and
    no set that contains another one (weights are never negative, so the smaller set is never worse).
    """
    rows = cover(state, package)
    per_package = _tables(state)["options"].setdefault(package, {})
    hit = per_package.get(running)
    if hit is not None:
        return hit
    start = bisect.bisect_right([row[0] for row in rows], versions.key(package, running))
    seen = {}
    for vkey, ver, left in rows[start:]:
        if left in seen:
            seen[left][1] = ver
        else:
            seen[left] = [ver, ver]
    sets = sorted(seen, key=len)
    kept = []
    for left in sets:
        if not any(small <= left for small, _, _ in kept):
            kept.append((left, seen[left][0], seen[left][1]))
    found = [(first, last, left) for left, first, last in kept]
    per_package[running] = found
    return found


def lies_in(state, package, vkey):
    """The advisories of the package whose ranges contain this version (§7), released or not."""
    return frozenset(a for a in state.by_package.get(package, ())
                     if versions.inside_keys(vkey, state.range_keys[a]))


def next_window(windows, day):
    """Days until the deployment's next window after this day (1 to 7)."""
    for step in range(1, 8):
        if (day + step) % 7 in windows:
            return step
    return 7


class Pair:
    """One deployment and one package with open exposures, on a day inside its windows."""
    __slots__ = ("dep_id", "package", "running", "crit", "gap", "open", "choices", "same")

    def __init__(self, dep_id, package, running, crit, gap, choices):
        self.dep_id = dep_id
        self.package = package
        self.running = running
        self.crit = crit
        self.gap = gap          # days until this deployment's next window
        self.open = {}          # advisory_id -> fix_by of the open exposure
        self.choices = choices  # options(): the upgrades worth looking at
        self.same = None        # set by a policy: what pairs that score alike have in common

    def closable(self):
        """Rule 4 asks for this pair only when some newer release closes an open exposure."""
        return any(adv_id not in left for _, _, left in self.choices for adv_id in self.open)


def pairs(state, day, every_deployment=False):
    """The pairs with open exposures on deployments whose windows include the day and that are not frozen on it."""
    found = []
    for dep_id, mine in state.open.items():
        if not mine:
            continue
        crit, windows = state.values_on(dep_id, day)
        if (day % 7 not in windows or state.frozen_on(dep_id, day)) and not every_deployment:
            continue
        gap = next_window(windows, day)
        running = state.deployments[dep_id]["packages"]
        by_package = {}
        waived = accepted.of_day(state, dep_id, day)   # stage 4: accepted on the plan's day, rule 4 does not count it
        for adv_id, (_, due) in mine.items():
            if adv_id in waived:
                continue
            package = state.advisories[adv_id]["package"]
            pair = by_package.get(package)
            if pair is None:
                pair = Pair(dep_id, package, running[package], crit, gap,
                            options(state, package, running[package]))
                by_package[package] = pair
                found.append(pair)
            pair.open[adv_id] = due
    return found


def weight(state, crit, adv_id, due, day):
    """§11 for one exposure on one day."""
    adv = state.advisories[adv_id]
    w = crit * adv["severity"]
    if adv["exploited_day"] is not None and adv["exploited_day"] <= day:
        w *= 10
    if day > due:
        w *= 5
    return w


def fresh_due(state, adv_id, day):
    """The fix-by day an exposure would get if it opened today (§9)."""
    return exposures.fix_by(day, state.advisories[adv_id]["severity"])


_CALL = threading.local()


def note_call():
    """The request pipeline calls this when a call comes in; the planning clock counts from here."""
    _CALL.at = time.monotonic()


CLOCK_SHARE = "0.25"   # measured: a plan that uses its clock up then answers in about 0.3 s alone


class Clock:
    """The planning clock: improving work stops once a share of the answer time has passed.

    PLAN_CLOCK_SHARE is that share (a quarter when unset), PLAN_TIME_LIMIT the answer time in seconds.
    """

    def __init__(self):
        now = time.monotonic()
        came_in = getattr(_CALL, "at", None)
        self.started = came_in if came_in is not None and now - came_in < 60.0 else now
        try:
            share = float(os.environ.get("PLAN_CLOCK_SHARE", CLOCK_SHARE))
        except ValueError:
            share = float(CLOCK_SHARE)
        try:
            limit = float(os.environ.get("PLAN_TIME_LIMIT", "1.0"))  # §2: 1 s per request
        except ValueError:
            limit = 1.0
        self.deadline = self.started + max(0.0, share) * limit
        self.by = self.started + load.answer_share() * limit   # the answer itself aims at this
        self.cut = False

    def expired(self):
        """True once the share has passed, counting in the calls waiting behind and the plan's uncut rest (load)."""
        now = time.monotonic() + load.behind()
        if not self.cut and (now >= self.deadline or now + load.rest() >= self.by):
            self.cut = True
        return self.cut


def quick(state, pair, day):
    """The fast finish for a pair: its heaviest exposure today and the oldest version that closes it."""
    best = None
    for adv_id, due in pair.open.items():
        target = None
        for first, _, left in pair.choices:
            if adv_id not in left and (target is None or
                                       versions.key(pair.package, first) < versions.key(pair.package, target)):
                target = first
        if target is None:
            continue
        w = weight(state, pair.crit, adv_id, due, day)
        if best is None or w > best[0]:
            best = (w, target)
    return best


def newest_wanted():
    """Among the versions that leave the same advisories, take the newest; PLAN_VERSION=oldest the oldest.

    Advisories name ranges of versions (§7), and the ones still to come reach old versions too:
    the newest release that closes the same exposures is the one least likely to be hit next.
    """
    return os.environ.get("PLAN_VERSION", "newest") != "oldest"


def joining(state, plan, pair, value, clock, memo):
    """For a pair whose own best version has no slot left: the best version that already has one.

    Stage 2 "Plans": upgrades of one wren, heron or crane package to the same version share a
    slot, so such a pair can still ride on a slot the plan has taken, if that closes something.
    Once the clock has run out the oldest such version is taken without weighing the others.
    """
    held = plan.shared.get(pair.package)
    if not held:
        return None
    here = versions.key(pair.package, pair.running)
    left_of = memo.get(pair.package)
    if left_of is None:
        left_of = memo[pair.package] = {vkey: (ver, left) for vkey, ver, left in cover(state, pair.package)}
    best = None
    for vkey in held:
        if vkey <= here or vkey not in left_of:
            continue
        ver, left = left_of[vkey]
        if all(adv_id in left for adv_id in pair.open):
            continue   # closes nothing
        if clock.expired():
            return ver
        worth = value(pair, left)
        if best is None or worth > best[0]:
            best = (worth, ver)
    return None if best is None else best[1]


def fit(state, slots, ordered, join=None):
    """Take upgrades in order while they fit the slots (stage 2 "Plans"); rules 3 and 4 hold.

    ordered holds (deployment_id, package, version, pair). An upgrade fits while a slot is free
    or its package and version already have one. With every slot taken, join(pair) may name
    another version that has one. A plan that ends with a slot free has passed nothing over.
    """
    plan = Slots(slots)
    upgrades = []
    for dep_id, package, version, pair in ordered:
        vkey = versions.key(package, version)
        if not plan.fits(package, vkey):
            if not plan.shared:
                break   # every slot holds a plain upgrade: nothing can join one
            version = join(plan, pair) if join is not None and pair is not None else None
            if version is None:
                continue
            vkey = versions.key(package, version)
        plan.take(package, vkey)
        upgrades.append({"deployment_id": dep_id, "package": package, "version": version})
    return upgrades


def choose(state, day, slots, value):
    """Greedy plan: score each pair's best upgrade with value(pair, advisories left), best first.

    value returns what the upgrade is worth; the pair's best version is the one worth most (see
    newest_wanted for versions worth the same). Every pair that can close something is a
    candidate and slots are counted by fit(), so the plan stops short of `slots` slots only
    when nothing closable is left (rule 4). When the clock runs out the remaining
    pairs are scored the quick way, which keeps rules 3 and 4 as well.
    """
    clock = Clock()
    newest = newest_wanted()
    scored = []
    for pair in pairs(state, day):
        if not pair.closable():
            continue
        if clock.expired():   # read for every pair that is scored, however the pairs fall
            fast = quick(state, pair, day)
            scored.append((fast[0], pair.dep_id, pair.package, fast[1], pair))
            continue
        best = None
        for first, last, left in pair.choices:
            worth = value(pair, left)
            if best is None or worth > best[0]:
                best = (worth, last if newest else first)
        scored.append((best[0], pair.dep_id, pair.package, best[1], pair))
    scored.sort(key=lambda s: (-s[0], s[1], s[2]))
    memo = {}
    return fit(state, slots, [s[1:] for s in scored],
               lambda plan, pair: joining(state, plan, pair, value, clock, memo))
