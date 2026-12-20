"""Stage 2 way "group": choose together the upgrades that share a slot.

Rests on stage 2 "Plans": "the upgrades of one `wren`, `heron` or `crane` package to the same
version take one slot together, on however many deployments. Each upgrade of a `plain` package
takes a slot of its own." A slot is therefore worth what all the upgrades on it remove, so the
thing to rank is not one pair but one package and version with every pair that gains from it.

Each choice is weighed as in the way "ahead" (the weight an upgrade removes over a span of
days, §11). A slot goes to whichever removes most: one plain upgrade, or one version of a
wren, heron or crane package for every deployment in its windows and not frozen. After each
slot the other versions of that package are weighed again for what they add on top, since a
pair is upgraded once (rule 3) and takes the version with a slot that is worth most to it.

Rule 4 holds as before: when slots are left after everything that gains, the pairs that can
still close an exposure are taken best first, and the plan ends short only when none is left.
"""
import heapq

from . import policy_ahead as ahead, policy_common as common, versions


def own_best(pair, value, newest):
    """(worth, version) of the pair's best upgrade taken alone."""
    best = None
    for first, last, left in pair.choices:
        worth = value(pair, left)
        if best is None or worth > best[0]:
            best = (worth, last if newest else first)
    return best


class Package:
    """The pairs of one wren, heron or crane package and what each version is worth to each of them."""

    def __init__(self, state, package, pairs, value, newest, clock, others=(), outlook=None):
        self.package = package
        self.pairs = pairs
        self.others = others                 # way "guard": [(deployment, criticality, version key, advisories it lies in)]
        self.spared_now = [0] * len(others)  # with nothing open to close; what a version spares them
        self.spared_to = [None] * len(others)
        self.spared = {}                     # version key -> what it spares each of the others, None where not allowed
        self.current = [0] * len(pairs)      # what the best version with a slot is worth to each pair
        self.version = [None] * len(pairs)   # that version
        self.round = 0                       # goes up each time a version of this package takes a slot
        rows = {vkey: (ver, left) for vkey, ver, left in common.cover(state, package)}
        here = [versions.key(package, pair.running) for pair in pairs]
        wanted = {versions.key(package, last if newest else first)
                  for pair in pairs for first, last, _ in pair.choices}
        if others and rows:
            wanted.add(max(rows))            # the newest release: the one a slot would be taken for ahead of need
        self.text = {}
        self.worth = {}                      # version key -> worth to each pair, None where not allowed
        for vkey in wanted:
            if clock.expired():
                return
            ver, left = rows[vkey]
            self.text[vkey] = ver
            self.worth[vkey] = [
                value(pair, left) if vkey > here[at] and any(a not in left for a in pair.open) else None
                for at, pair in enumerate(pairs)]
            # nothing may open for a deployment that rides along: the version lies in no advisory its own is outside of
            self.spared[vkey] = [
                outlook.spared(package, crit, here_now, vkey) if vkey > here_now and left <= lies else None
                for _, crit, here_now, lies in others]

    def gain(self, vkey):
        """What a slot for this version adds to what the versions already taken give."""
        return (sum(w - cur for w, cur in zip(self.worth[vkey], self.current) if w is not None and w > cur)
                + sum(w - cur for w, cur in zip(self.spared[vkey], self.spared_now) if w is not None and w > cur))

    def take(self, vkey):
        ver = self.text[vkey]
        for at, w in enumerate(self.worth[vkey]):
            if w is not None and w > self.current[at]:
                self.current[at] = w
                self.version[at] = ver
        for at, w in enumerate(self.spared[vkey]):
            if w is not None and w > self.spared_now[at]:
                self.spared_now[at] = w
                self.spared_to[at] = ver
        self.round += 1


def bystanders(state, day, busy):
    """Way "guard": per wren, heron or crane package, the deployments a plan may move that are not in `busy`."""
    found, lies = {}, {}
    for dep_id in sorted(state.deployments):
        crit, windows = state.values_on(dep_id, day)
        if day % 7 not in windows or state.frozen_on(dep_id, day):
            continue
        for package, running in state.deployments[dep_id]["packages"].items():
            if package.startswith("plain/") or (dep_id, package) in busy:
                continue
            here = versions.key(package, running)
            if (package, here) not in lies:
                lies[(package, here)] = common.lies_in(state, package, here)
            found.setdefault(package, []).append((dep_id, crit, here, lies[(package, here)]))
    return found


def plan(state, day, slots, chance_of=None, outlook=None):
    clock = common.Clock()
    value = ahead.kept_value(state, day, ahead.horizon_of(state, day, slots), chance_of)
    newest = common.newest_wanted()
    plain, shared = [], {}
    for pair in common.pairs(state, day):
        if not pair.closable():
            continue
        if pair.package.startswith("plain/"):
            if clock.expired():
                break
            plain.append((own_best(pair, value, newest), pair))
        else:
            shared.setdefault(pair.package, []).append(pair)
    others = {}
    if outlook is not None and not clock.expired():
        others = bystanders(state, day, {(pair.dep_id, package) for package, pairs in shared.items() for pair in pairs})
    packages = [Package(state, package, shared.get(package, []), value, newest, clock, others.get(package, ()), outlook)
                for package in sorted(set(shared) | set(others))]
    if clock.expired():
        return common.choose(state, day, slots, value)   # its clock has run out too: the quick finish

    heap = []   # (-gain, kind, tie, tie, item); the ties keep equal gains in one fixed order
    for (worth, version), pair in plain:
        if worth > 0:
            heap.append((-worth, 0, pair.dep_id, pair.package, (pair, version)))
    for at, group in enumerate(packages):
        for vkey in group.worth:
            gain = group.gain(vkey)
            if gain > 0:
                heap.append((-gain, 1, at, vkey, (group, vkey, 0)))
    heapq.heapify(heap)
    chosen, taken, used = [], set(), 0
    while heap and used < slots:
        gain, kind, tie_a, tie_b, item = heapq.heappop(heap)
        if kind == 0:
            pair, version = item
            chosen.append((pair.dep_id, pair.package, version, pair))
            taken.add(id(pair))
            used += 1
            continue
        group, vkey, seen = item
        if seen != group.round:   # weighed before another version of the package took a slot
            gain = group.gain(vkey)
            if gain > 0:
                heapq.heappush(heap, (-gain, 1, tie_a, tie_b, (group, vkey, group.round)))
            continue
        group.take(vkey)
        used += 1
    for group in packages:
        for at, pair in enumerate(group.pairs):
            if group.version[at] is not None:
                chosen.append((pair.dep_id, pair.package, group.version[at], pair))
                taken.add(id(pair))
        for at, other in enumerate(group.others):
            if group.spared_to[at] is not None:
                chosen.append((other[0], group.package, group.spared_to[at], None))

    # rule 4: with slots left, every pair that can still close something is offered, best first
    rest = [(best, pair) for best, pair in plain if id(pair) not in taken]
    by_pair = {}
    for group in packages:
        for at, pair in enumerate(group.pairs):
            if id(pair) not in taken:
                rest.append((own_best(pair, value, newest), pair))
                by_pair[id(pair)] = (group, at)
    rest.sort(key=lambda r: (-r[0][0], r[1].dep_id, r[1].package))

    def join(plan_slots, pair):
        """With every slot taken: a version that has one and is worth something to this pair."""
        group, at = by_pair.get(id(pair), (None, 0))
        best = None
        for vkey in (plan_slots.shared.get(pair.package, ()) if group else ()):
            w = group.worth.get(vkey, ())
            w = w[at] if w else None
            if w is not None and w > 0 and (best is None or w > best[0]):
                best = (w, group.text[vkey])
        return None if best is None else best[1]

    ordered = chosen + [(pair.dep_id, pair.package, best[1], pair) for best, pair in rest]
    return common.fit(state, slots, ordered, join)
