"""Stage 3 ways "fit" and "bundle": a slot goes to what closes the most weight, under the requirements.

Rests on stage 3 "Plans". Rule 3: "After a deployment's upgrades in a plan are carried out
together, every requirement of an upgraded package holds, and so does every requirement on an
upgraded package." Rule 4 speaks of a "set of upgrades of one deployment, which rule 3 allows
to be added to the plan together", and the text's example closes an exposure by "moving both
clients to `2.0.0` and `libz` to `1.1.0` together".

"fit": for a package that a requirement ties to another, the version weighed is one rule 3
allows for that deployment, the one worth most (as the way "ahead" weighs it, stage-1 §11 over
the days to come), not a version rule 3 then refuses. A package no requirement touches keeps
the choice of the way "ride".

"bundle" adds: an exposure that no single allowed version closes is weighed as the set of its
deployment that closes it, the whole set as one choice, by what all its upgrades remove
against the slots they take. Sets and single choices stand in one order, the most removed per
slot first, so a heavy exposure behind a requirement no longer waits until single upgrades
have taken every slot. The sets are looked for before any single choice is taken, the heaviest
exposure first, for as long as the clock allows; each is then weighed exactly and waits for
its turn in the one order. A set has at most PLAN_SET_MOST upgrades (3 when unset, the size of
the text's example); with PLAN_SET_GUESS=g a set is looked for only when g times its
exposure's own weight comes up in the order.

When the day's slots are not scarce (the way "ride", finished the starting policy's way, still
leaves a slot free) that plan is the answer: there is no order to improve.

Both only choose; every upgrade is added through the starting policy's Build when rule 3
allows it, and the plan is finished the starting policy's way (walks, then sets of any size),
so it ends with a slot free only when rule 4 lets it. When the clock runs out no further set
is looked for and what is left goes to that finish; when it has run out before the way starts
(calls waiting behind the plan and the time the uncut rest of the last plans took count against
it, see load), the plan is the starting policy's.
"""
import heapq
import os
import time

from . import load, policy_ahead as ahead, policy_common as common, policy_ride, policy_start, slots as slots_mod, versions


def set_most():
    try:
        return max(2, int(os.environ.get("PLAN_SET_MOST", "3")))
    except ValueError:
        return 3


SETS_FIRST = 1e9   # no single choice is taken before the sets are weighed


def set_guess():
    try:
        return max(0.0, float(os.environ.get("PLAN_SET_GUESS", "")))
    except ValueError:
        return SETS_FIRST


class Weigher:
    """What an upgrade of one deployment's package to one version is worth today."""

    def __init__(self, state, day, slots):
        self.state, self.day = state, day
        self.value = ahead.kept_value(state, day, ahead.horizon_of(state, day, slots))
        self.pairs = {(pair.dep_id, pair.package): pair for pair in common.pairs(state, day)}
        self.left = {}   # package -> {version key: advisories that contain it}

    def pair(self, dep_id, package):
        found = self.pairs.get((dep_id, package))
        if found is None:   # nothing open on it: an upgrade can only open something
            crit, windows = self.state.values_on(dep_id, self.day)
            running = self.state.deployments[dep_id]["packages"][package]
            found = self.pairs[(dep_id, package)] = common.Pair(
                dep_id, package, running, crit, common.next_window(windows, self.day), ())
        return found

    def worth(self, dep_id, package, vkey):
        rows = self.left.get(package)
        if rows is None:
            rows = self.left[package] = {key: left for key, _, left in common.cover(self.state, package)}
        left = rows.get(vkey)
        if left is None:
            return 0.0
        return self.value(self.pair(dep_id, package), left)

    def of_set(self, board, dep_id, moves):
        """(what the set's upgrades remove together, the slots they take as the plan stands)."""
        worth, cost = 0.0, 0
        for name, version in moves.items():
            vkey = versions.key(name, version)
            worth += self.worth(dep_id, name, vkey)
            cost += board.cost(name, vkey)
        return worth, cost


def single(board, weigher, pair):
    """(worth, version key, version) of the allowed version worth most to this pair, the newest of equals; or None."""
    best = None
    for vkey, version in board.newer(pair.package, versions.key(pair.package, pair.running)):
        if board.allows_key(pair.dep_id, pair.package, vkey):
            worth = weigher.worth(pair.dep_id, pair.package, vkey)
            if best is None or worth >= best[0]:
                best = (worth, vkey, version)
    return best


def choices(build, weigher, proposed, clock, sets):
    """The things a slot can go to, as a heap of (-worth per slot, order, kind, item).

    kind 0: upgrades that take one slot together, item [(deployment_id, package, version)].
    kind 1: an exposure no single allowed version closes, item (pair, advisory_id, looks left);
    it stands in the order by what closing it alone removes, times the guess, until its set
    is looked for.
    """
    board, guess = build.board, set_guess()
    slot = {}   # what shares a slot -> [worth, upgrades]

    def put(dep_id, package, vkey, version, worth):
        key = (dep_id, package) if package.startswith("plain/") else (package, vkey)
        held = slot.setdefault(key, [0.0, []])
        held[0] += worth
        held[1].append((dep_id, package, version))

    for up in proposed:   # a package no requirement touches: the choice of the way "ride"
        dep_id, package = up["deployment_id"], up["package"]
        if not board.involved(package):
            vkey = versions.key(package, up["version"])
            put(dep_id, package, vkey, up["version"], weigher.worth(dep_id, package, vkey))
    heap = []
    for pair in list(weigher.pairs.values()):
        if not pair.open or not board.involved(pair.package):
            continue
        if clock.expired():
            break   # the rest goes to the finish
        best = single(board, weigher, pair)
        stays = None   # the advisories the single upgrade leaves the pair in
        if best is not None and best[0] > 0:
            put(pair.dep_id, pair.package, best[1], best[2], best[0])
            stays = weigher.left[pair.package][best[1]]
        if not sets:
            continue
        for adv_id in pair.open:
            if stays is not None and adv_id not in stays:
                continue   # the single upgrade closes it
            if all(adv_id in left for _, _, left in pair.choices):
                continue   # no release closes it
            own = weigher.value(pair, frozenset(other for other in pair.open if other != adv_id))
            if own > 0:
                heap.append((-own * guess, len(heap), 1, (pair, adv_id, 2)))
    for key in sorted(slot, key=str):
        worth, upgrades = slot[key]
        if worth > 0:
            heap.append((-worth, len(heap), 0, upgrades))
    heapq.heapify(heap)
    return heap


def fill(build, weigher, heap, clock):
    """Take the choices best first; a set is looked for when its exposure comes up, as the plan stands then."""
    board, slots, most = build.board, build.slots, set_most()
    order = len(heap)
    while heap:
        if slots.full() and not slots.shared:
            return
        _, _, kind, item = heapq.heappop(heap)
        if kind == 0:
            for dep_id, package, version in item:
                if board.allows(dep_id, package, version):
                    build.add(dep_id, package, version)
            continue
        if slots.full():
            continue
        pair, adv_id, looks = item[:3]
        dep_id = pair.dep_id
        if kind == 1:
            if clock.expired() or pair.package in board.moved.get(dep_id, ()):
                continue
            moves, _ = board.closing_set(dep_id, pair.package, adv_id, most)
            if moves is None:
                continue
            worth, cost = weigher.of_set(board, dep_id, moves)
            if worth <= 0:
                continue
            score = worth / max(1, cost)
            if heap and score < -heap[0][0]:   # something else is worth more per slot: its turn comes later
                order += 1
                heapq.heappush(heap, (-score, order, 2, (pair, adv_id, looks, moves, board.dep_at.get(dep_id))))
                continue
        else:
            moves, stamp = item[3:]
            if board.dep_at.get(dep_id) != stamp or weigher.of_set(board, dep_id, moves)[1] > slots.limit - slots.used:
                if looks > 0:   # the plan has changed under it: look once more
                    order += 1
                    heapq.heappush(heap, (heap[0][0] if heap else 0.0, order, 1, (pair, adv_id, looks - 1)))
                continue
        for name, version in moves.items():
            build.add(dep_id, name, version)


def join(build, weigher):
    """With every slot taken: a pair not yet moved takes the version with a slot that is worth most to it."""
    board, shared = build.board, build.slots.shared
    for (dep_id, package), pair in sorted(weigher.pairs.items()):
        held = shared.get(package)
        if not held or not pair.open or package in board.moved.get(dep_id, ()):
            continue
        here = versions.key(package, pair.running)
        best = None
        for vkey in held:
            if vkey > here and board.allows_key(dep_id, package, vkey):
                worth = weigher.worth(dep_id, package, vkey)
                if worth > 0 and (best is None or worth >= best[0]):
                    best = (worth, vkey)
        if best is not None:
            build.add(dep_id, package, build.state.rel_text[package][best[1]])


def plan(state, day, slots, ranked_of, sets=True):
    clock = common.Clock()
    if state.req_keys and clock.expired():
        began = time.monotonic()
        upgrades = policy_start.plan(state, slots, ranked_of())   # no time to improve on it
        load.plan_rest(time.monotonic() - began)
        return upgrades
    proposed = policy_ride.plan(state, day, slots)
    if not state.req_keys:
        return proposed   # no release requires anything: the stage 2 rules are all there is
    began = time.monotonic()
    if slots_mod.count(proposed, versions.key) < slots:
        # The day's slots are not scarce: finished the starting policy's way, a plan that still
        # has a slot free leaves out nothing rule 4 could add, so there is no order to improve.
        # With the clock out it is the answer in any case: a full plan that keeps every rule.
        build = policy_start.Build(state, slots)
        build.offer(proposed)
        build.rank(ranked_of())
        upgrades = build.run()
        if not build.slots.full() or clock.expired():
            load.plan_rest(time.monotonic() - began)
            return upgrades
    build = policy_start.Build(state, slots)
    weigher = Weigher(state, day, slots)
    rest = time.monotonic() - began   # the tables before and the finish after: what the clock does not cut
    fill(build, weigher, choices(build, weigher, proposed, clock, sets), clock)
    if build.slots.full() and not clock.expired():
        join(build, weigher)
        build.offer(policy_ride.riders(state, day, build.upgrades, clock))
    began = time.monotonic()
    build.rank(ranked_of())
    upgrades = build.run()
    load.plan_rest(rest + time.monotonic() - began)
    return upgrades


def plan_fit(state, day, slots, ranked_of):
    return plan(state, day, slots, ranked_of, sets=False)
