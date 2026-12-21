"""Exposures (spec §9) and their weights (§11), worked out on the state's records.

state.open maps deployment_id -> {advisory_id: [opened_day, fix_by]} for the exposures that
hold now; state.closed lists the ones that stopped holding.
"""
from . import accepted, requires, versions


def fix_by(opened_day, severity):
    if severity >= 90:
        return opened_day + 7
    if severity >= 70:
        return opened_day + 30
    if severity >= 40:
        return opened_day + 90
    return opened_day + 180


def holds(state, dep, adv):
    """Rule 2: the deployment runs the advisory's package at a version inside a range."""
    running = dep["packages"].get(adv["package"])
    return running is not None and versions.inside_keys(versions.key(adv["package"], running),
                                                        state.range_keys[adv["advisory_id"]])


def _settle(state, dep_id, adv_id, day):
    """Open or close the exposure of one deployment to one advisory as rule 2 says today."""
    dep = state.deployments[dep_id]
    adv = state.advisories[adv_id]
    mine = state.open.setdefault(dep_id, {})
    now = holds(state, dep, adv)
    if now and adv_id not in mine:
        mine[adv_id] = [day, fix_by(day, adv["severity"])]
        state.figures += 1
    elif not now and adv_id in mine:
        opened, _ = mine.pop(adv_id)
        state.figures += 1
        record_closed(state, dep_id, adv_id, opened, adv["severity"], day)


GONE = -1   # the closing day of a closed exposure that a late scan showed never to have run that way


def record_closed(state, dep_id, adv_id, opened, severity, day):
    """Keep an exposure that stopped holding: [deployment, advisory, opened_day, fix_by as it closed, closed_day]."""
    entry = [dep_id, adv_id, opened, fix_by(opened, severity), day]
    state.closed.append(entry)
    state.closed_of.setdefault(dep_id, []).append(entry)


def after_scan(state, dep_id, before, day):
    """A scan replaced what the deployment runs: settle every advisory on a touched package."""
    packages = set(before) | set(state.deployments[dep_id]["packages"])
    for package in packages:
        for adv_id in state.by_package.get(package, ()):
            _settle(state, dep_id, adv_id, day)


def after_advisory(state, adv_id, day):
    """An advisory was published: it opens an exposure on every deployment it holds for."""
    package = state.advisories[adv_id]["package"]
    for dep_id, dep in state.deployments.items():
        if package in dep["packages"]:
            _settle(state, dep_id, adv_id, day)


def after_amendment(state, adv_id, day):
    """An amendment or a withdrawal: rule 2 is settled with the new values from this day on, and
    the fix_by of what stays open follows the severity the advisory has now (stage 4, rule 5)."""
    after_advisory(state, adv_id, day)
    severity = state.advisories[adv_id]["severity"]
    for mine in state.open.values():
        held = mine.get(adv_id)
        if held is not None:
            held[1] = fix_by(held[0], severity)


def weight(state, dep_id, adv_id, day):
    """The weight of an open exposure on a day (§11), with the values in force on that day."""
    adv = state.advisories[adv_id]
    due = state.open[dep_id][adv_id][1]
    if accepted.until(state, dep_id, adv_id, day) is not None:
        return 0   # stage 4: accepted on that day
    crit = state.values_on(dep_id, day)[0]
    w = crit * adv["severity"]
    if adv["exploited_day"] is not None and adv["exploited_day"] <= day:
        w *= 10
    if day > due:
        w *= 5
    return w


def view(state, dep_id, adv_id):
    adv = state.advisories[adv_id]
    opened, due = state.open[dep_id][adv_id]
    eco, name = versions.split(adv["package"])
    until = accepted.until(state, dep_id, adv_id, state.day)
    return {"deployment_id": dep_id, "advisory_id": adv_id, "ecosystem": eco, "package": name,
            "version": state.deployments[dep_id]["packages"][adv["package"]],   # as the latest scan wrote it
            "via": requires.via(state, dep_id, adv["package"]),
            "opened_day": opened, "fix_by": due,
            "exploited": adv["exploited_day"] is not None,
            "overdue": until is None and state.day > due,   # stage 4: not overdue on a day it is accepted
            "accepted_until": until}


def summary(state):
    """The figures of GET /summary, kept until something they rest on changes.

    They rest on the day, the open exposures, the exploited marks and the criticalities; each
    place that changes one of the last three counts state.figures up.
    """
    key = (state.figures, state.day)
    kept = state.summary_at
    if kept is not None and kept[0] == key:
        return dict(kept[1])
    day = state.day
    count = overdue = exploited = risk = 0
    for dep_id, mine in state.open.items():
        if not mine:
            continue
        crit = state.deployments[dep_id]["criticality"]  # the highest day: the latest values
        waived = accepted.of_day(state, dep_id, day)       # stage 4: not overdue, weight 0
        for adv_id, (opened, due) in mine.items():
            adv = state.advisories[adv_id]
            w = crit * adv["severity"]
            count += 1
            if adv["exploited_day"] is not None:
                exploited += 1
                if adv["exploited_day"] <= day:
                    w *= 10
            if adv_id in waived:
                continue
            if day > due:
                overdue += 1
                w *= 5
            risk += w
    found = {"day": day, "open_exposures": count, "overdue": overdue, "exploited_open": exploited, "risk": risk}
    state.summary_at = (key, found)
    return dict(found)
