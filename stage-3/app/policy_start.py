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
import heapq

from . import rule3, versions
from .slots import Slots


class Build:
    """A plan in the making over a ranked list of exposures [(weight, deployment_id, advisory_id, version)]."""

    def __init__(self, state, slots, ranked=()):
        self.state = state
        self.slots = Slots(slots)
        self.board = rule3.Board(state, self.slots)
        self.upgrades = []
        self.rank(ranked)

    def rank(self, ranked):
        advisories = self.state.advisories
        self.rows = [(dep_id, adv_id, advisories[adv_id]["package"], target) for _, dep_id, adv_id, target in ranked]
        self.of_dep, self.of_pkg = {}, {}    # deployment_id / package -> its rows, in list order
        for at, (dep_id, _, package, _) in enumerate(self.rows):
            self.of_dep.setdefault(dep_id, []).append(at)
            self.of_pkg.setdefault(package, []).append(at)
        self.due = set(range(len(self.rows)))   # the rows the next walk has to try
        self.none = {}                          # row -> (count when no set was found, whether the slots cut the search)

    def add(self, dep_id, package, version):
        """Add one upgrade; returns the rows whose answer it can change, which are due for a walk again.

        Those are the rows of the deployment (the requirements) and, when the upgrade took a
        slot that others can share, the rows of its package (the room).
        """
        fresh = self.board.add(dep_id, package, version)
        self.upgrades.append({"deployment_id": dep_id, "package": package, "version": version})
        touched = self.of_dep.get(dep_id, [])
        if fresh:
            touched = touched + self.of_pkg.get(package, [])
        self.due.update(touched)
        return touched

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
        for vkey, version in board.newer(package, versions.key(package, running)):
            if not versions.inside_keys(vkey, rkeys) and board.allows(dep_id, package, version):
                return version
        return None

    def walk(self):
        """One pass over the list; True when it added an upgrade.

        A row tried before is tried again only when something it depends on has changed since
        (see add): the pass takes the rows that are due in list order, and a row that falls due
        behind the place the pass has reached waits for the next walk.
        """
        added = False
        moved = self.board.moved
        todo, self.due = sorted(self.due), set()
        queued = set(todo)
        while todo:
            if self.slots.full() and not self.slots.shared:
                self.due.update(todo)   # every slot holds a plain upgrade: nothing can join one
                break
            at = heapq.heappop(todo)
            queued.discard(at)
            dep_id, adv_id, package, target = self.rows[at]
            if package in moved.get(dep_id, ()):
                continue
            version = self.single(dep_id, adv_id, package, target)
            if version is None:
                continue
            added = True
            for row in self.add(dep_id, package, version):
                if row > at:
                    self.due.discard(row)
                    if row not in queued:
                        queued.add(row)
                        heapq.heappush(todo, row)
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
            if known is not None and known[0] >= self.board.dep_at.get(dep_id, 0) and (not known[1] or known[0] == self.board.count):
                continue
            found, limited = self.board.closing_set(dep_id, package, adv_id)
            if found is None:
                self.none[at] = (self.board.count, limited)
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
