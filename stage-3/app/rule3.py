"""Rule 3's third sentence and the sets rule 4 speaks of (stage 3 "Plans").

"After a deployment's upgrades in a plan are carried out together, every requirement of an
upgraded package holds, and so does every requirement on an upgraded package." A Board keeps,
for a plan in the making, what each deployment runs once the plan's upgrades are carried out,
and answers two questions: may this one upgrade be added (allows), and which upgrades of one
deployment, added together, would close an exposure (closing_set).
"""
import bisect

from . import requires, versions


def newer(state, package, running):
    """The releases not yanked that are newer than the running version: [(version key, version)], oldest first."""
    released = state.live_rel.get(package, [])
    return released[bisect.bisect_right(released, versions.key(package, running), key=lambda r: r[0]):]


class Board:
    def __init__(self, state, slots):
        self.state = state
        self.slots = slots   # the plan's Slots
        self.after = {}      # deployment_id -> its packages with the plan's upgrades carried out
        self.moved = {}      # deployment_id -> the packages the plan upgrades

    def packages(self, dep_id):
        return self.after.get(dep_id) or self.state.deployments[dep_id]["packages"]

    def involved(self, package):
        """Whether any release of the package requires something, or any release requires the package."""
        return package in self.state.req_keys or package in self.state.req_by

    def broken(self, packages, changed):
        """The first requirement of or on one of the changed packages that does not hold.

        packages is what the deployment would run; the answer is (requiring package, required
        package, low, high) or None. A requirement on a package that is not run does not hold.
        """
        state = self.state
        for package in changed:
            for required, low, high in requires.of(state, package, packages[package]):
                if not requires.holds(packages, required, low, high):
                    return package, required, low, high
            for above in sorted(state.req_by.get(package, ())):
                running = packages.get(above)
                if running is None:
                    continue
                for required, low, high in requires.of(state, above, running):
                    if required == package and not requires.holds(packages, required, low, high):
                        return above, required, low, high
        return None

    def allows(self, dep_id, package, version):
        """Whether the plan may take this upgrade as well: a pair once, the slots, and the requirements.

        The plan so far keeps rule 3, so only the requirements of and on this package can change.
        """
        if package in self.moved.get(dep_id, ()):
            return False
        if not self.slots.fits(package, versions.key(package, version)):
            return False
        if not self.involved(package):
            return True
        packages = dict(self.packages(dep_id))
        packages[package] = version
        return self.broken(packages, (package,)) is None

    def add(self, dep_id, package, version):
        packages = self.after.get(dep_id)
        if packages is None:
            packages = self.after[dep_id] = dict(self.state.deployments[dep_id]["packages"])
        packages[package] = version
        self.moved.setdefault(dep_id, set()).add(package)
        self.slots.take(package, versions.key(package, version))

    def room(self, moves):
        """Whether the plan has the slots for these upgrades of one deployment on top of its own."""
        free = self.slots.limit - self.slots.used
        for package, version in moves.items():
            if package.startswith("plain/") or not self.slots.has(package, versions.key(package, version)):
                free -= 1
        return free >= 0

    def closing_set(self, dep_id, package, adv_id):
        """The fewest upgrades of one deployment that close this exposure and that rule 3 allows together.

        Returns ({package: version} or None, limited). Each start is a version of the package
        outside the advisory's ranges, oldest first. A requirement left broken is mended by
        moving the required package into its range or the requiring one to a newer release, each
        package once; any set that works holds such a choice, so nothing is missed. Of two sets
        with equally few upgrades the one found first stays. limited says that the slots cut the
        search somewhere: more shared slots in the plan could change a "none".
        """
        state = self.state
        base = self.packages(dep_id)
        fixed = self.moved.get(dep_id, ())
        if package in fixed:
            return None, False
        found = {"best": None, "limited": False}

        def mend(moves):
            best = found["best"]
            if best is not None and len(moves) >= len(best):
                return
            if not self.room(moves):
                found["limited"] = True
                return
            packages = dict(base)
            packages.update(moves)
            bad = self.broken(packages, list(moves))
            if bad is None:
                found["best"] = moves
                return
            above, required, low, high = bad
            if required in base and required not in fixed and required not in moves:
                for vkey, version in newer(state, required, base[required]):
                    if (low is None or vkey >= low) and (high is None or vkey < high):
                        mend({**moves, required: version})
            if above not in fixed and above not in moves:
                for _, version in newer(state, above, base[above]):
                    mend({**moves, above: version})

        rkeys = state.range_keys[adv_id]
        for vkey, version in newer(state, package, base[package]):
            if not versions.inside_keys(vkey, rkeys):
                mend({package: version})
        return found["best"], found["limited"]
