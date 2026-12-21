"""Reading what was known (stage 4): a day as the service knew it at the end of a later day.

"With `known`, the response shows day `as_of` as the service knew it at the end of day `known`:
as if the only requests made were those it accepted before it first accepted a request with a
`day` greater than `known`."

A Known is a past.Day with a cut (app/moments.py). Two things are left out: a flag the service
accepted after the cut, and the late scans it accepted after the cut. A deployment with such a
late scan is worked out again from the start of that scan's day: what was open at the end of
the day before stands (no request left out touches it), and from there its exposures follow
the scans the service had then and what each advisory said at each moment.
"""
from . import advisory_log, late, moments, past, versions


class Known(past.Day):
    def __init__(self, state, day, cut):
        super().__init__(state, day)
        self.cut = cut
        self.sums = {}   # its figures are its own: they are not the day's as known now
        self.shifted = moments.late_before(state, day, cut)   # deployment_id -> the day its past differs from
        self.snaps = {}

    def exploited(self, adv):
        return super().exploited(adv) and self.state.flagged.get(adv["advisory_id"], 0) < self.cut

    def _snaps(self, dep_id):
        """(what it ran at the start of the day its past differs from, [(day, number, what it ran from then)])."""
        got = self.snaps.get(dep_id)
        if got is None:
            first, running, before, snaps = self.shifted[dep_id], {}, None, []
            for entry in self.state.deployments[dep_id]["scans"]:
                if entry[0] > self.day:
                    break
                if entry[0] >= first and before is None:
                    before = dict(running)
                late._apply(running, entry[1])   # each scan's change is kept against the scan before it, left out or not
                number = entry[2] if len(entry) > 2 else 0
                if entry[0] >= first and number < self.cut:
                    snaps.append((entry[0], number, dict(running)))
            got = self.snaps[dep_id] = (running if before is None else before, snaps)
        return got

    def scan(self, dep_id):
        if dep_id not in self.shifted:
            return super().scan(dep_id)
        got = self.ran.get(dep_id)
        if got is None:
            before, snaps = self._snaps(dep_id)
            if snaps:
                got = (snaps[-1][0], snaps[-1][2])
            else:
                last = [e[0] for e in self.state.deployments[dep_id]["scans"] if e[0] < self.shifted[dep_id]]
                got = (last[-1] if last else None, before)
            self.ran[dep_id] = got
        return got

    def open_of(self, dep_id):
        if dep_id not in self.shifted:
            return super().open_of(dep_id)
        got = self.opened.get(dep_id)
        if got is None:
            state, first = self.state, self.shifted[dep_id]
            before, snaps = self._snaps(dep_id)
            alive = {adv_id: opened for adv_id, (opened, _) in state.open.get(dep_id, {}).items() if opened < first}
            alive.update((adv_id, opened) for _, adv_id, opened, _, closed in state.closed_of.get(dep_id, ())
                         if opened < first <= closed)
            ids = set(alive)
            for running in [before] + [snap[2] for snap in snaps]:
                for package in running:
                    ids.update(state.ever_by_package.get(package, ()))
            got = []
            for adv_id in sorted(ids):
                package = state.advisories[adv_id]["package"]
                turns = [(d, n) for d, n, _ in snaps]
                turns += [(e[0], e[1]) for e in state.adv_log[adv_id] if first <= e[0] <= self.day and e[1] < self.cut]
                opened = alive.get(adv_id)
                for moment in sorted(turns):
                    earlier = [snap[2] for snap in snaps if (snap[0], snap[1]) <= moment]
                    version = (earlier[-1] if earlier else before).get(package)
                    said = advisory_log.at(state, adv_id, moment)
                    holds = (said is not None and version is not None and versions.inside_keys(
                        versions.key(package, version), versions.range_keys(package, said[2])))
                    if holds and opened is None:
                        opened = moment[0]
                    elif not holds:
                        opened = None
                if opened is not None:
                    got.append((adv_id, opened, self.fix_by(adv_id, opened)))
            self.opened[dep_id] = got
        return got
