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
have taken every slot.

Both only choose; every upgrade is added through the starting policy's Build when rule 3
allows it, and the plan is finished the starting policy's way (walks, then sets), so it ends
with a slot free only when rule 4 lets it. When the clock runs out no further set is looked
for and what is left goes to that finish.
"""
from . import policy_ahead as ahead, policy_common as common, policy_ride, policy_start, versions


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


def single(board, weigher, pair):
    """(worth, version key, version) of the allowed version worth most to this pair, the newest of equals; or None."""
    best = None
    for vkey, version in board.newer(pair.package, versions.key(pair.package, pair.running)):
        if board.allows_key(pair.dep_id, pair.package, vkey):
            worth = weigher.worth(pair.dep_id, pair.package, vkey)
            if best is None or worth >= best[0]:
                best = (worth, vkey, version)
    return best


def choices(state, build, weigher, proposed, clock, sets):
    """The things a slot can go to: [(worth per slot, order, kind, item)], not yet sorted.

    kind 0: upgrades that take one slot together, item [(deployment_id, package, version)].
    kind 1: a set of one deployment, item (deployment_id, package, advisory_id) of the exposure it closes.
    """
    board = build.board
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
    found = []
    seen = set()
    for pair in list(weigher.pairs.values()):
        if not pair.open or not board.involved(pair.package):
            continue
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
            if clock.expired():
                break
            if all(adv_id in left for _, _, left in pair.choices):
                continue   # no release closes it
            moves, _ = board.closing_set(pair.dep_id, pair.package, adv_id)
            if moves is None or len(moves) < 2:
                continue
            mark = (pair.dep_id, frozenset(moves.items()))
            if mark in seen:
                continue
            seen.add(mark)
            worth, cost = 0.0, 0
            for name, version in moves.items():
                vkey = versions.key(name, version)
                worth += weigher.worth(pair.dep_id, name, vkey)
                cost += board.cost(name, vkey)
            if worth > 0:
                found.append((worth / max(1, cost), len(found), 1, (pair.dep_id, pair.package, adv_id)))
    for key in sorted(slot, key=str):
        worth, upgrades = slot[key]
        if worth > 0:
            found.append((worth, len(found), 0, upgrades))
    return found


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
            build.add(dep_id, package, state_text(build.state, package, best[1]))


def state_text(state, package, vkey):
    return state.rel_text[package][vkey]


def plan(state, day, slots, ranked_of, sets=True):
    proposed = policy_ride.plan(state, day, slots)
    if not state.req_keys:
        return proposed   # no release requires anything: the stage 2 rules are all there is
    clock = common.Clock()
    build = policy_start.Build(state, slots)
    board = build.board
    weigher = Weigher(state, day, slots)
    order = sorted(choices(state, build, weigher, proposed, clock, sets), key=lambda c: (-c[0], c[1]))
    for _, _, kind, item in order:
        if build.slots.full() and not build.slots.shared:
            break
        if kind == 0:
            for dep_id, package, version in item:
                if board.allows(dep_id, package, version):
                    build.add(dep_id, package, version)
            continue
        if build.slots.full() or clock.expired():
            continue
        dep_id, package, adv_id = item
        moves, _ = board.closing_set(dep_id, package, adv_id)   # as the plan stands now, and within its slots
        if moves is not None:
            for name, version in moves.items():
                build.add(dep_id, name, version)
    if build.slots.full():
        join(build, weigher)
        build.offer(policy_ride.riders(state, day, build.upgrades, clock))
    build.rank(ranked_of())
    return build.run()


def plan_fit(state, day, slots, ranked_of):
    return plan(state, day, slots, ranked_of, sets=False)
