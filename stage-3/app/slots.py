"""Counting a plan's slots (stage 2, "Plans").

The upgrades of one wren, heron or crane package to the same version take one slot together,
on however many deployments; each upgrade of a plain package takes a slot of its own. "The
same version" is the order's sameness, so the count goes by version keys, not by texts.
"""
import bisect


class Slots:
    def __init__(self, limit):
        self.limit = limit
        self.used = 0
        self.shared = {}   # package key (not plain) -> version keys with a slot in this plan, oldest first

    def full(self):
        return self.used >= self.limit

    def has(self, package, vkey):
        """True when an upgrade of this package to this version rides on a slot already taken."""
        held = self.shared.get(package)
        if not held:
            return False
        at = bisect.bisect_left(held, vkey)
        return at < len(held) and held[at] == vkey

    def fits(self, package, vkey):
        return self.used < self.limit or self.has(package, vkey)

    def take(self, package, vkey):
        if package.startswith("plain/"):
            self.used += 1
        elif not self.has(package, vkey):
            bisect.insort(self.shared.setdefault(package, []), vkey)
            self.used += 1


def count(upgrades, key):
    """The slots a list of upgrades takes; key(package, version) is the version's key."""
    slots = Slots(len(upgrades))
    for up in upgrades:
        slots.take(up["package"], key(up["package"], up["version"]))
    return slots.used
