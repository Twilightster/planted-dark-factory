"""Stage 4, "Late scans": a scan dated before the highest accepted day.

"A scan's `day` may be up to 14 lower than the highest accepted `day`." "A scan with a lower
`day` than another scan of the same deployment changes what that deployment runs only until
the later scan." "A deployment runs, at a moment, what its last scan up to that moment
reported." "An exposure ... runs from the moment rule 2 starts to hold until the moment it
stops. Its `opened_day` is the day of its first moment."

A late scan is the last request of its day so far, so it stands after everything accepted with
that day or an earlier one and before everything with a later day. Nothing before its moment
changes; from its moment on, the deployment's exposures are worked out anew, moment by moment,
from its scans and from what each advisory said then (advisory_log).
"""
from . import advisory_log, exposures, versions

DAYS = 14            # how far below the highest accepted day a scan may be dated
END = float("inf")   # the place of a late scan in its day: after every request accepted with it


def _apply(packages, changes):
    for package, version in changes.items():
        if version is None:
            packages.pop(package, None)
        else:
            packages[package] = version


def delta(before, now):
    """What a scan changed: {package: version, or None when it left}."""
    changes = {package: version for package, version in now.items() if before.get(package) != version}
    changes.update((package, None) for package in before if package not in now)
    return changes


def scan(state, op):
    """Put a late scan in its place among the deployment's scans and settle what follows from it."""
    dep_id, day = op["deployment_id"], op["day"]
    dep = state.deployments[dep_id]
    scans = dep["scans"]
    place = len(scans)
    while place and scans[place - 1][0] > day:
        place -= 1
    running = {}
    for entry in scans[:place]:
        _apply(running, entry[1])
    report = dict(op["packages"])
    snaps = [(day, END, report)]   # (day, number, what it runs from that moment on)
    changes = delta(running, report)
    if place == len(scans):
        dep["packages"] = report   # no later scan: this is what it runs now
    else:
        for n, entry in enumerate(scans[place:]):
            _apply(running, entry[1])   # what that later scan reported
            if n == 0:
                entry[1] = delta(report, running)   # it now follows this scan
            snaps.append((entry[0], entry[2] if len(entry) > 2 else 0, dict(running)))
    scans.insert(place, [day, changes, state.seq])
    state.late.append([state.seq, day, dep_id])
    if dep["last_scan_day"] is None or day > dep["last_scan_day"]:
        dep["last_scan_day"] = day
    state.reach_at.pop(dep_id, None)
    _walk(state, dep_id, day, snaps)
    state.past.clear()   # the days from this one on read differently now
    for kept in [d for d in state.sums if d >= day]:
        del state.sums[kept]
    state.figures += 1


def _walk(state, dep_id, day, snaps):
    """The deployment's exposures from the late scan's moment on."""
    mine = state.open.setdefault(dep_id, {})
    alive = {}   # advisory_id -> opened_day of what held just before the moment
    for adv_id, (opened, _) in mine.items():
        if opened <= day:
            alive[adv_id] = opened
    mine.clear()
    kept = []
    for entry in state.closed_of.get(dep_id, ()):
        if entry[4] <= day:
            kept.append(entry)   # over before the moment
            continue
        if entry[2] <= day:
            alive[entry[1]] = entry[2]
        entry[4] = exposures.GONE   # it never ran this way: no day shows it
    state.closed_of[dep_id] = kept
    ids = set(alive)
    for _, _, running in snaps:
        for package in running:
            ids.update(state.ever_by_package.get(package, ()))
    for adv_id in sorted(ids):
        adv = state.advisories[adv_id]
        package = adv["package"]
        moments = [(d, n) for d, n, _ in snaps] + [(e[0], e[1]) for e in state.adv_log[adv_id] if e[0] > day]
        moments.sort()
        opened = alive.get(adv_id)
        for moment in moments:
            running = [snap for snap in snaps if (snap[0], snap[1]) <= moment][-1][2]
            said = advisory_log.at(state, adv_id, moment)
            version = running.get(package)
            holds = (said is not None and version is not None and versions.inside_keys(
                versions.key(package, version), versions.range_keys(package, said[2])))
            if holds and opened is None:
                opened = moment[0]
            elif not holds and opened is not None:
                exposures.record_closed(state, dep_id, adv_id, opened, said[3] if said else adv["severity"], moment[0])
                opened = None
        if opened is not None:
            mine[adv_id] = [opened, exposures.fix_by(opened, adv["severity"])]
