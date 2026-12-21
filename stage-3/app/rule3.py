"""Rule 3's third sentence and the sets rule 4 speaks of (stage 3 "Plans").

"After a deployment's upgrades in a plan are carried out together, every requirement of an
upgraded package holds, and so does every requirement on an upgraded package." A Board keeps,
for a plan in the making, what each deployment runs once the plan's upgrades are carried out,
and answers two questions: may this one upgrade be added (allows), and which upgrades of one
deployment, added together, would close an exposure (closing_set).

Inside, a version is its key (versions.key): what a deployment runs is {package: version key}.
"""
import bisect

from . import versions


def _first(release):
    return release[0]


class Board:
    def __init__(self, state, slots):
        self.state = state
        self.slots = slots   # the plan's Slots
        self.after = {}      # deployment_id -> {package: version key} with the plan's upgrades carried out
        self.moved = {}      # deployment_id -> the packages the plan upgrades
        self.count = 0       # goes up with every upgrade added
        self.dep_at = {}     # deployment_id -> count when its upgrades last changed
        self.beside = {}     # package -> the packages a requirement ties it to, either way round
        self.onto = {}       # package -> [(requiring package, {its version key: [(low, high)] on the package})]
        self.dead = {}       # (deployment_id, package, version key) -> (count, limited): no set starts there

    def running(self, dep_id):
        """What the deployment runs after the plan's upgrades: {package: version key}."""
        found = self.after.get(dep_id)
        if found is None:
            packages = self.state.deployments[dep_id]["packages"]
            found = self.after[dep_id] = {package: versions.key(package, text) for package, text in packages.items()}
        return found

    def involved(self, package):
        """Whether any release of the package requires something, or any release requires the package."""
        return package in self.state.req_keys or package in self.state.req_by

    def near(self, package):
        """The packages a requirement ties to this one: those a release of it requires, those that require it.

        Whether an upgrade of this package may be added to a deployment rests on the versions
        the deployment runs of these packages and of no other.
        """
        found = self.beside.get(package)
        if found is None:
            found = set(self.state.req_by.get(package, ()))
            for listed in self.state.req_keys.get(package, {}).values():
                found.update(required for required, _, _ in listed)
            self.beside[package] = found
        return found

    def newer(self, package, here):
        """The releases not yanked that are newer than this version key: [(version key, version)], oldest first."""
        released = self.state.live_rel.get(package, [])
        return released[bisect.bisect_right(released, here, key=_first):]

    def faults(self, running, changed):
        """Every requirement of or on one of the changed packages that does not hold.

        running is what the deployment would run; each fault is (requiring package, required
        package, low, high). A requirement on a package that is not run does not hold.
        """
        req_keys = self.state.req_keys
        found = []
        for package in changed:
            here = running[package]
            mine = req_keys.get(package)
            if mine:
                for required, low, high in mine.get(here, ()):
                    at = running.get(required)
                    if at is None or (low is not None and at < low) or (high is not None and at >= high):
                        found.append((package, required, low, high))
            for other, ranges_at in self.required_by(package):
                at = running.get(other)
                if at is None:
                    continue
                for low, high in ranges_at.get(at, ()):
                    if (low is not None and here < low) or (high is not None and here >= high):
                        found.append((other, package, low, high))
        return found

    def required_by(self, package):
        """The requirements on the package: [(requiring package, {its version key: [(low, high)]})], in a fixed order."""
        found = self.onto.get(package)
        if found is None:
            found = self.onto[package] = []
            req_keys = self.state.req_keys
            for other in sorted(self.state.req_by.get(package, ())):
                ranges_at = {}
                for at, listed in req_keys[other].items():
                    mine = [(low, high) for required, low, high in listed if required == package]
                    if mine:
                        ranges_at[at] = mine
                found.append((other, ranges_at))
        return found

    def holds(self, running, package, here):
        """Whether every requirement of and on the package holds once the deployment runs it at this version key.

        The answer of faults() for this one package moved, without the list and without a copy
        of what the deployment runs.
        """
        mine = self.state.req_keys.get(package)
        if mine:
            for required, low, high in mine.get(here, ()):
                at = here if required == package else running.get(required)
                if at is None or (low is not None and at < low) or (high is not None and at >= high):
                    return False
        for other, ranges_at in self.required_by(package):
            at = here if other == package else running.get(other)
            if at is None:
                continue
            for low, high in ranges_at.get(at, ()):
                if (low is not None and here < low) or (high is not None and here >= high):
                    return False
        return True

    def allows(self, dep_id, package, version):
        """Whether the plan may take this upgrade as well: a pair once, the slots, and the requirements."""
        return self.allows_key(dep_id, package, versions.key(package, version))

    def allows_key(self, dep_id, package, vkey):
        """allows() for a version key. The plan so far keeps rule 3, so only the requirements of
        and on this package can change."""
        if package in self.moved.get(dep_id, ()):
            return False
        if not self.slots.fits(package, vkey):
            return False
        if not self.involved(package):
            return True
        return self.holds(self.running(dep_id), package, vkey)

    def add(self, dep_id, package, version):
        """Add the upgrade to the plan; True when it took a slot that further upgrades can share."""
        vkey = versions.key(package, version)
        fresh = self.cost(package, vkey) == 1 and not package.startswith("plain/")
        self.running(dep_id)[package] = vkey
        self.moved.setdefault(dep_id, set()).add(package)
        self.slots.take(package, vkey)
        self.count += 1
        self.dep_at[dep_id] = self.count
        return fresh

    def cost(self, package, vkey):
        """The slots one more upgrade takes: none when its package and version have one in the plan."""
        return 0 if not package.startswith("plain/") and self.slots.has(package, vkey) else 1

    def closing_set(self, dep_id, package, adv_id, most=None):
        """The fewest upgrades of one deployment that close this exposure and that rule 3 allows together.

        Returns ({package: version} or None, limited). Each start is a version of the package
        outside the advisory's ranges, oldest first. A requirement left broken is mended by
        moving the required package into its range or the requiring one to a newer release, each
        package once; any set that works holds such a choice, so nothing is missed. Of two sets
        with equally few upgrades the one found first stays. limited says that the slots cut the
        search somewhere: more shared slots in the plan could change a "none". With most, only
        sets of that many upgrades or fewer are looked for (a way's own, shorter search).
        """
        state = self.state
        base = self.running(dep_id)
        fixed = self.moved.get(dep_id, ())
        if package in fixed:
            return None, False
        req_keys = state.req_keys
        found = {"best": None, "cut": False}
        seen = set()
        work = dict(base)   # what the deployment would run with the moves of the search in hand

        def movable(name, moves):
            return name in base and name not in fixed and name not in moves

        def mend(moves, free):
            best = found["best"]
            if best is not None and len(moves) >= len(best):
                return
            mark = frozenset(moves.items())
            if mark in seen:
                return
            seen.add(mark)
            bad = self.faults(work, moves)
            if not bad:
                found["best"] = moves
                return
            if most is not None and len(moves) >= most:
                return
            if best is not None and len(moves) + 1 >= len(best):
                return
            for above, required, _, _ in bad:
                if not movable(required, moves) and not movable(above, moves):
                    return   # nothing can mend this one
            above, required, low, high = bad[0]
            if movable(required, moves):
                for vkey, _ in self.newer(required, base[required]):
                    if (low is None or vkey >= low) and (high is None or vkey < high):
                        step(moves, free, required, vkey)
                if not movable(above, moves):
                    return
                for vkey, _ in self.newer(above, base[above]):
                    step(moves, free, above, vkey)
                return
            at = work.get(required)   # the required package stays: the requiring one must list a range it is in
            for vkey, _ in self.newer(above, base[above]):
                for name, low, high in req_keys[above].get(vkey, ()):
                    if name == required and (at is None or (low is not None and at < low)
                                             or (high is not None and at >= high)):
                        break
                else:
                    step(moves, free, above, vkey)

        def step(moves, free, name, vkey):
            left = free - self.cost(name, vkey)
            if left < 0:
                found["cut"] = True
            else:
                was = work[name]
                work[name] = vkey
                mend({**moves, name: vkey}, left)
                work[name] = was

        limited = False
        rkeys = state.range_keys[adv_id]
        free = self.slots.limit - self.slots.used
        for vkey, _ in self.newer(package, base[package]):
            if versions.inside_keys(vkey, rkeys):
                continue
            known = self.dead.get((dep_id, package, vkey))
            if known is not None and known[0] >= self.dep_at.get(dep_id, 0) and (not known[1] or known[0] == self.count):
                limited = limited or known[1]
                continue
            before, found["cut"] = found["best"], False
            step({}, free, package, vkey)
            limited = limited or found["cut"]
            if before is None and found["best"] is None and most is None:
                self.dead[(dep_id, package, vkey)] = (self.count, found["cut"])
        mend = step = None   # each names the other: left so, the two would hold this board, and
        #                      through it the state, until the collector came by
        best = found["best"]
        if best is None:
            return None, limited
        return {name: state.rel_text[name][vkey] for name, vkey in best.items()}, limited
