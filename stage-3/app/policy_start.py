"""The starting policy as stage 3 words it ("A starting policy"), and what it adds to the other ways.

"The policy of §14 applies, with one change: an upgrade is added only when rule 3 allows it to
be added to the plan; the version it moves to is the oldest that closes the exposure and that
rule 3 allows. An exposure that no such version closes is passed over. When a walk adds an
upgrade, walk the list again. When a walk adds nothing, take the first exposure on the list
that a set of upgrades of its deployment, which rule 3 allows to be added to the plan together,
would close; add such a set with the fewest upgrades and walk again. Stop when there is none."

A walk is one pass over the whole ranked list. A plan built this way keeps the new rule 4: it
ends with a slot free only when no such set is left.
"""
from . import rule3, versions
from .slots import Slots


class Build:
    """A plan in the making over a ranked list of exposures [(weight, deployment_id, advisory_id, version)]."""

    def __init__(self, state, slots, ranked=()):
        self.state = state
        self.slots = Slots(slots)
        self.board = rule3.Board(state, self.slots)
        self.upgrades = []
        self.count = 0      # goes up with every upgrade added
        self.dep_at = {}    # deployment_id -> count when its upgrades last changed
        self.pkg_at = {}    # package -> count when a version of it last took a slot
        self.rank(ranked)

    def rank(self, ranked):
        advisories = self.state.advisories
        self.rows = [(dep_id, adv_id, advisories[adv_id]["package"], target) for _, dep_id, adv_id, target in ranked]
        self.tried = [-1] * len(self.rows)   # count when a walk last tried the row
        self.none = {}                       # row -> (count when no set was found, whether the slots cut the search)

    def add(self, dep_id, package, version):
        self.board.add(dep_id, package, version)
        self.upgrades.append({"deployment_id": dep_id, "package": package, "version": version})
        self.count += 1
        self.dep_at[dep_id] = self.count
        self.pkg_at[package] = self.count

    def offer(self, proposed):
        """Add the upgrades another way proposes, each when rule 3 allows it; one may wait for another."""
        waiting = list(proposed)
        while waiting:
            left = []
            for up in waiting:
                if self.board.allows(up["deployment_id"], up["package"], up["version"]):
                    self.add(up["deployment_id"], up["package"], up["version"])
                else:
                    left.append(up)
            if len(left) == len(waiting):
                break
            waiting = left
        return waiting

    def single(self, dep_id, adv_id, package, target):
        """The oldest version that closes the exposure and that rule 3 allows to be added, or None."""
        state, board = self.state, self.board
        running = state.deployments[dep_id]["packages"][package]
        rkeys = state.range_keys[adv_id]
        if self.slots.full():   # only a version that has a slot in the plan still fits
            here = versions.key(package, running)
            for vkey in self.slots.shared.get(package, ()):
                if vkey > here and not versions.inside_keys(vkey, rkeys):
                    version = state.rel_text[package][vkey]
                    if board.allows(dep_id, package, version):
                        return version
            return None
        if not board.involved(package):
            return target
        for vkey, version in rule3.newer(state, package, running):
            if not versions.inside_keys(vkey, rkeys) and board.allows(dep_id, package, version):
                return version
        return None

    def walk(self):
        """One pass over the list; True when it added an upgrade.

        A row tried before is tried again only when something it depends on has changed since:
        its deployment's upgrades (the requirements) or the slots its package has (the room).
        """
        added = False
        moved = self.board.moved
        for at, (dep_id, adv_id, package, target) in enumerate(self.rows):
            if self.slots.full() and not self.slots.shared:
                break   # every slot holds a plain upgrade: nothing can join one
            if package in moved.get(dep_id, ()):
                continue
            if self.tried[at] >= self.dep_at.get(dep_id, 0) and self.tried[at] >= self.pkg_at.get(package, 0):
                continue
            self.tried[at] = self.count
            version = self.single(dep_id, adv_id, package, target)
            if version is not None:
                self.add(dep_id, package, version)
                added = True
        return added

    def add_set(self):
        """Add a set with the fewest upgrades for the first exposure on the list that a set would close."""
        full = self.slots.full()
        if full and not self.slots.shared:
            return False
        moved = self.board.moved
        for at, (dep_id, adv_id, package, _) in enumerate(self.rows):
            if package in moved.get(dep_id, ()) or (full and package not in self.slots.shared):
                continue
            if not self.board.involved(package):
                continue   # alone it would have been added by the walk
            known = self.none.get(at)
            if known is not None and known[0] >= self.dep_at.get(dep_id, 0) and (not known[1] or known[0] == self.count):
                continue
            found, limited = self.board.closing_set(dep_id, package, adv_id)
            if found is None:
                self.none[at] = (self.count, limited)
                continue
            for name, version in found.items():
                self.add(dep_id, name, version)
            return True
        return False

    def run(self):
        while True:
            while self.walk():
                pass
            if not self.add_set():
                return self.upgrades


def plan(state, slots, ranked):
    """The starting policy over the ranked list."""
    return Build(state, slots, ranked).run()


def settle(state, slots, proposed, ranked_of):
    """The upgrades another way proposes, made to keep the new rules 3 and 4.

    Those rule 3 does not allow are left out. When that leaves the plan short, it is finished
    the starting policy's way over ranked_of(), so a slot stays free only when rule 4 lets it.
    """
    if not state.req_keys:
        return proposed   # no release requires anything: the stage 2 rules are all there is
    build = Build(state, slots)
    if not build.offer(proposed):
        return build.upgrades
    build.rank(ranked_of())
    return build.run()
