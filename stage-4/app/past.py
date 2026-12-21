"""Reading the past (stage 3): the fleet as it stood at the end of a day.

"With `as_of`, the response shows the fleet as it stood at the end of that day, after every
request whose `day` was at most `as_of`, and nothing later."

Nothing is stored twice for this. The state keeps every scan with what it changed, every
change of criticality and windows with its day, and every exposure with the day it opened and,
once closed, the day it closed; a Day reads those. A request is accepted only with a day at or
above the highest accepted one, so the end of an earlier day never changes again: what a Day
has worked out stays true: the days read lately are kept (state.past), and the five figures of
a day's summary are kept for good (state.sums).
"""
from . import accepted, advisory_log, exposures, requires, validate, versions
from .errors import invalid

KEPT = 8   # the days read lately that stay worked out


def as_of(state, query):
    """The `as_of` of a query: None when not given, else a day from the floor to the highest accepted day."""
    text = validate.one(query, "as_of")
    if text is None:
        return None
    day = validate.whole(text)
    if day is None or not state.floor <= day <= state.day:
        raise invalid("as_of must be a day from %d to %d" % (state.floor, state.day))
    return day


def on(state, day):
    """The Day to read from; None when no day is asked, or the highest accepted one: that is the present."""
    if day is None or day >= state.day:
        return None
    found = state.past.get(day)
    if found is None:
        if len(state.past) >= KEPT:
            del state.past[next(iter(state.past))]
        found = state.past[day] = Day(state, day)
    return found


class Day:
    def __init__(self, state, day):
        self.state = state
        self.day = day
        self.ran = {}        # deployment_id -> (day of its latest scan up to the day or None, {package: version})
        self.opened = {}     # deployment_id -> [(advisory_id, opened_day, fix_by)] open at the end of the day
        self.reach = {}      # deployment_id -> requires.Reach of what it ran
        self.figures = None  # the summary

    def scan(self, dep_id):
        """What the deployment's latest scan up to the day reported, with that scan's day."""
        got = self.ran.get(dep_id)
        if got is None:
            last, packages = None, {}
            for day, changes in (entry[:2] for entry in self.state.deployments[dep_id]["scans"]):
                if day > self.day:
                    break
                last = day
                for package, version in changes.items():
                    if version is None:
                        packages.pop(package, None)
                    else:
                        packages[package] = version
            got = self.ran[dep_id] = (last, packages)
        return got

    def open_of(self, dep_id):
        """The deployment's exposures open at the end of the day, in advisory order.

        Open then: opened on or before the day and not closed by its end. One closed on the day
        it opened was never open at the end of a day.
        """
        got = self.opened.get(dep_id)
        if got is None:
            day = self.day
            got = [(adv_id, opened, self.fix_by(adv_id, opened)) for adv_id, (opened, _) in self.state.open.get(dep_id, {}).items()
                   if opened <= day]
            got += [(adv_id, opened, self.fix_by(adv_id, opened))
                    for _, adv_id, opened, _, closed in self.state.closed_of.get(dep_id, ()) if opened <= day < closed]
            got.sort()
            self.opened[dep_id] = got
        return got

    def fix_by(self, adv_id, opened):
        """Stage 4, rule 5: by the severity the advisory had on the day read."""
        return exposures.fix_by(opened, advisory_log.severity_on(self.state, adv_id, self.day))

    def view(self, dep_id, adv_id, opened, due):
        """The exposure with the version and via it had then, exploited and overdue as on the day."""
        adv = self.state.advisories[adv_id]
        eco, name = versions.split(adv["package"])
        packages = self.scan(dep_id)[1]
        reach = self.reach.get(dep_id)
        if reach is None:
            reach = self.reach[dep_id] = requires.Reach(self.state, packages)
        until = accepted.until(self.state, dep_id, adv_id, self.day)
        return {"deployment_id": dep_id, "advisory_id": adv_id, "ecosystem": eco, "package": name,
                "version": packages[adv["package"]], "via": reach.via(adv["package"]),
                "opened_day": opened, "fix_by": due,
                "exploited": adv["exploited_day"] is not None and adv["exploited_day"] <= self.day,
                "overdue": until is None and self.day > due, "accepted_until": until}

    def deployment(self, dep_id):
        """The deployment as it stood: the criticality and windows of the day, its latest scan up to it."""
        dep = self.state.deployments[dep_id]
        crit, windows = self.state.values_on(dep_id, self.day)
        last, packages = self.scan(dep_id)
        return {"deployment_id": dep_id, "team_id": dep["team_id"], "criticality": crit, "windows": list(windows),
                "packages": [dict(versions.shown(p), version=packages[p]) for p in sorted(packages, key=versions.split)],
                "last_scan_day": last}

    def summary(self):
        """The summary's figures from the exposures open then, with the weights of that day (§11)."""
        if self.figures is None:
            self.figures = self.state.sums.get(self.day)
        if self.figures is None:
            state, day = self.state, self.day
            count = overdue = exploited = risk = 0
            for dep_id in state.deployments:
                mine = self.open_of(dep_id)
                if not mine:
                    continue
                crit = state.values_on(dep_id, day)[0]
                waived = accepted.of_day(state, dep_id, day)
                for adv_id, _, due in mine:
                    adv = state.advisories[adv_id]
                    w = crit * advisory_log.severity_on(state, adv_id, day)   # the severity it had then
                    count += 1
                    if adv["exploited_day"] is not None and adv["exploited_day"] <= day:
                        exploited += 1
                        w *= 10
                    if adv_id in waived:
                        continue   # accepted on that day: not overdue, weight 0
                    if day > due:
                        overdue += 1
                        w *= 5
                    risk += w
            self.figures = state.sums[day] = {"day": day, "open_exposures": count, "overdue": overdue,
                                              "exploited_open": exploited, "risk": risk}
        return dict(self.figures)
