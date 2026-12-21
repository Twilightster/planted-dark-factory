"""Stage 2 way "guard": count the exposures an upgrade keeps from opening later.

Rests on §7 "A version is inside a range when `introduced <= version < fixed`": which releases
a new advisory reaches depends on where they stand among the package's releases, and on stage
2 "Plans": one slot moves a wren, heron or crane package "on however many deployments". So a
slot can be worth taking for deployments that have nothing open yet.

The text gives no figure for how often an advisory reaches a release. The service works it
out from its own records while it runs: for every advisory it has, which of the releases
that were out on its day lay inside its ranges, counted by how many releases behind the
newest they were. From the same records come the advisories a package has had for each
release since day 0, the mean severity, and the mean days a closed exposure stayed open.
With too few records the outlook is nil and this way plans like "ride".
"""
import os

from . import versions

RANKS = 6          # releases this far behind the newest, or further, are counted together
ENOUGH = 30        # with fewer advisories counted for a rank its share is not trusted

_KEPT = {"state": None}


def scale():
    try:
        return max(0.0, float(os.environ.get("PLAN_GUARD", "1.0")))
    except ValueError:
        return 1.0


def forget():
    """The service lets go of a state: the counts kept on it go too."""
    _KEPT.clear()
    _KEPT["state"] = None


class Outlook:
    """What the records say about exposures to come; read once per plan."""

    def __init__(self, state):
        kept = _KEPT
        if kept["state"] is not state:
            kept.update(state=state, advisories=0, inside=[0] * RANKS, total=[0] * RANKS,
                        severity=0, per_package={}, closed=0, days=0)
        ids = list(state.advisories)
        for adv_id in ids[kept["advisories"]:]:
            adv = state.advisories[adv_id]
            package = adv["package"]
            out = sorted((versions.key(package, text) for text, day in state.releases.get(package, {}).items()
                          if day <= adv["published_day"]), reverse=True)
            for behind, vkey in enumerate(out):
                rank = min(behind, RANKS - 1)
                kept["total"][rank] += 1
                kept["inside"][rank] += 1 if versions.inside_keys(vkey, state.range_keys[adv_id]) else 0
            kept["severity"] += adv["severity"]
            kept["per_package"][package] = kept["per_package"].get(package, 0) + 1
        kept["advisories"] = len(ids)
        for _, _, opened, _, closed in state.closed[kept["closed"]:]:
            kept["days"] += max(0, closed - opened)   # a closing day below 0: taken back by a late scan
        kept["closed"] = len(state.closed)
        self.state = state
        self.share = [kept["inside"][r] / kept["total"][r] if kept["total"][r] >= ENOUGH else None
                      for r in range(RANKS)]
        self.per_package = kept["per_package"]
        # what one exposure costs for criticality 1: mean severity times mean days open
        self.cost = 0.0
        if kept["advisories"] and kept["closed"]:
            self.cost = scale() * (kept["severity"] / kept["advisories"]) * (kept["days"] / kept["closed"])
        self.ranks = {}
        self.pace = {}

    def rank(self, package, vkey):
        """How many releases behind the newest this version stands (capped)."""
        found = self.ranks.get(package)
        if found is None:
            keys = [row[0] for row in self.state.sorted_rel.get(package, ())]
            found = self.ranks[package] = {k: min(len(keys) - 1 - at, RANKS - 1) for at, k in enumerate(keys)}
        return found.get(vkey, RANKS - 1)

    def spared(self, package, crit, here, there):
        """The weight an upgrade from `here` to `there` is expected to keep from opening; may be negative."""
        if self.cost <= 0.0:
            return 0.0
        old, new = self.share[self.rank(package, here)], self.share[self.rank(package, there)]
        if old is None or new is None:
            return 0.0
        pace = self.pace.get(package)
        if pace is None:
            since = sum(1 for day in self.state.releases.get(package, {}).values() if day > 0)
            pace = self.pace[package] = self.per_package.get(package, 0) / (since + 1)   # advisories per release
        return crit * self.cost * (old - new) * pace
