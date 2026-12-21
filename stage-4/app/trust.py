"""Stage 4 ways that weigh an upgrade offered today by what the service's records say it is likely to do.

Rests on "Upgrades that fail": "A team may fail to carry out an upgrade of a plan. The deployment
then runs what it ran before, and the scanner reports a change only when there is one (§8)." and
on "Late scans": "A scan's `day` may be up to 14 lower than the highest accepted `day`."

So an upgrade of an earlier plan that no scan has shown yet is one of two things: it failed and
is still owed, or it was carried out and its scan is still to come, and then offering it again
uses a slot for nothing. The service cannot tell the two apart on the day, but its own records
say how such offers went before: every plan it gave and every scan it accepted are kept, and a
scan dated the day after a plan that reports the offered version shows that offer was carried
out, however late the scan came. Nothing here is a fixed figure: every share is counted from
those records while the service runs, and with no records yet an offer counts in full.

- level of an offer: how many earlier offers of the same deployment and package stand without a
  scan of that deployment dated after them, as far as the service knew on the offer's day. A
  scan dated the day after an offer can no longer come once 15 days have passed (it would be
  `stale_time`), so an older offer is known to have failed and no longer counts.
- "doubt" weighs an upgrade by the share of earlier offers of its level that were carried out,
  against that share for a first offer.
- "hold" does not choose an upgrade of level 1 or more at all while a scan may still come; the
  starting policy's finish still adds it when a slot would stay free (rule 4).
- "crew" weighs an upgrade by its team's share of offers carried out on the last days, the day
  before counting twice the day before that: a team that carried out nothing yesterday is
  likely not to today.
- "sure" is "doubt" and "crew" together.
- "late" weighs an upgrade by the chance it is still owed, worked out from two shares of the
  records: how often a first offer was carried out, and of the offers carried out, how many had
  their scan come at least as many days late as this offer has waited. "both" is "late" and "crew".
- "spell" weighs an upgrade by how its team's last day with offers looked the morning after:
  the share carried out on the next such day of teams whose day looked the same, as many days
  before. "wait" is "hold" and "spell", "chance" is "late" and "spell", "calm" is "hold" and "crew".
- "even", "quick" and "fresh" are "hold" with a team weighed against the share of all teams
  instead of against 1: a team at or above the usual share counts in full, one below it by how
  far below. They differ in how fast a day is forgotten: the day before counts twice ("even"),
  four times ("quick") the day before that, or alone ("fresh").
- "clear" is "even" for teams only whose share lies further below the usual one than chance
  alone gives (two standard deviations of a share counted from that many offers); "sharp" is
  "quick" with that same test.

The ways only change the order in which the day's choices are taken (policy_ahead.kept_value);
every upgrade is still added through the starting policy's Build and the plan is finished its
way, so rules 3 and 4 hold as before.
"""
import bisect

from . import versions

WAIT = 15      # days after which a scan dated the day after an offer can no longer be accepted (14 late, 1 for the next day)
LEVELS = 4     # levels 0, 1, 2 and "3 or more"
SPAN = 4       # days between two days with offers of one team: 1, 2, 3 and "4 or more"
MODES = {"doubt": {"doubt"}, "hold": {"hold"}, "crew": {"crew"}, "sure": {"doubt", "crew"},
         "late": {"late"}, "both": {"late", "crew"}, "calm": {"hold", "crew"},
         "spell": {"spell"}, "wait": {"hold", "spell"}, "chance": {"late", "spell"},
         "even": {"hold", "even"}, "clear": {"hold", "clear"}, "quick": {"hold", "quick"},
         "fresh": {"hold", "fresh"}, "sharp": {"hold", "quick", "clear"}}

_mode = [None]   # the way of the plan being made (one plan at a time: the service holds one lock)


def begin(mode):
    _mode[0] = mode


def end():
    _mode[0] = None


def _arrivals(state):
    """day_of(number): the highest accepted day when the request with that number was accepted."""
    numbers = [entry[1] for entry in state.rises]
    days = [entry[0] for entry in state.rises]

    def day_of(number):
        at = bisect.bisect_right(numbers, number) - 1
        return days[at] if at >= 0 else 0
    return day_of


class _Scans:
    """One deployment's scans: which day's scan reported what, and what was known of them when."""

    def __init__(self, dep, day_of):
        self.changed = {}    # scan day -> {package: version} that scan changed
        self.arrived = {}    # scan day -> the day that scan was accepted
        came = []            # (the day it was accepted, its own day)
        for entry in dep["scans"]:
            self.changed.setdefault(entry[0], {}).update(entry[1])
            came.append((max(entry[0], day_of(entry[2])) if len(entry) > 2 else entry[0], entry[0]))
            self.arrived[entry[0]] = came[-1][0]
        came.sort()
        self.when = [c[0] for c in came]
        self.latest = []     # the highest scan day among those accepted so far
        top = -1
        for _, day in came:
            top = max(top, day)
            self.latest.append(top)

    def last_known(self, day):
        """The highest scan day the service had on record at the plan of `day`."""
        at = bisect.bisect_right(self.when, day) - 1
        return self.latest[at] if at >= 0 else -1

    def shows(self, day, package, vkey):
        """Whether the scan dated the day after `day` reports the package at that version or a newer one."""
        version = self.changed.get(day + 1, {}).get(package)
        return version is not None and versions.key(package, version) >= vkey


def _spells(by_team, today):
    """team -> the share of its offers likely carried out today, against the share of all offers.

    A team's days with offers are read in pairs, one day and the team's next day with offers:
    what the second day's share was, by how the first day looked the morning after (nothing
    shown of one, two, three or more offers; or something shown) and by the days between them.
    Today is weighed by the pairs that began like the team's last day with offers.
    """
    seen = {}       # (how the first day looked, days between) -> [offers, shown] of the second day
    every = [0, 0]
    last = {}
    for team, days in by_team.items():
        before = None
        for day in sorted(days):
            n, early, shown = days[day]
            if before is not None:
                row = seen.setdefault((before[1], min(SPAN, day - before[0])), [0, 0])
                row[0] += n
                row[1] += shown
            every[0] += n
            every[1] += shown
            before = (day, "up" if early else min(n, 3))
        last[team] = before
    if not every[1]:
        return {}
    usual = every[1] / float(every[0])
    found = {}
    for team, (day, looked) in last.items():
        n, shown = seen.get((looked, min(SPAN, today - day)), (0, 0))
        found[team] = min(1.0, (shown + usual) / (n + 1.0) / usual)
    return found


def factors(state, today):
    """factor(deployment_id, package) for the plan of `today`, or None when no way of this module is on."""
    mode = MODES.get(_mode[0])
    if mode is None:
        return None
    doubt, hold, crew, late = "doubt" in mode, "hold" in mode, "crew" in mode, "late" in mode
    spell = "spell" in mode
    even, clear, quick, fresh = "even" in mode, "clear" in mode, "quick" in mode, "fresh" in mode
    crew = crew or even or clear or quick or fresh
    fade = 0.0 if fresh else 0.25 if quick else 0.5
    by_team = {}                  # team -> {day: [offers, shown by the next day, shown]}
    waits = [0] * (WAIT + 1)      # waits[k]: offers carried out whose scan came k days after its own day
    day_of = _arrivals(state)
    scans = {}
    offered, carried = [0] * LEVELS, [0] * LEVELS
    standing = {}                 # (deployment_id, package) -> days of its offers, newest last
    team_n, team_c = {}, {}       # team -> offers and offers carried out, weighted by how long ago
    deployments = state.deployments
    for day in sorted(d for d in state.plans if d < today):
        age = today - day
        share = fade ** (age - 1) if crew and age <= 10 else 0.0
        for up in state.plans[day]["upgrades"]:
            dep_id, package = up["deployment_id"], up["package"]
            dep = deployments.get(dep_id)
            if dep is None:
                continue
            mine = scans.get(dep_id)
            if mine is None:
                mine = scans[dep_id] = _Scans(dep, day_of)
            days = standing.setdefault((dep_id, package), [])
            known = mine.last_known(day)
            level = min(LEVELS - 1, sum(1 for d in days if d >= known and d >= day - WAIT))
            days.append(day)
            vkey = versions.key(package, up["version"])
            shown = mine.shows(day, package, vkey)
            runs = dep["packages"].get(package)
            # how it went is on record: shown, or a later scan, or no scan can come any more, or
            # the deployment is known to run that version by a scan that does not show this offer
            if (shown or (dep["last_scan_day"] or -1) > day or age > WAIT
                    or runs is None or versions.key(package, runs) >= vkey):
                offered[level] += 1
                carried[level] += shown
            if shown:
                waits[min(WAIT, mine.arrived[day + 1] - day - 1)] += 1
            if spell:
                row = by_team.setdefault(dep["team_id"], {}).setdefault(day, [0, 0, 0])
                row[0] += 1
                row[1] += shown and mine.arrived[day + 1] <= day + 1
                row[2] += shown
            if share:
                team = dep["team_id"]
                team_n[team] = team_n.get(team, 0.0) + share
                team_c[team] = team_c.get(team, 0.0) + share * shown
    first = (carried[0] + 1.0) / (offered[0] + 1.0)
    rate = [min(1.0, (carried[lv] + 1.0) / (offered[lv] + 1.0) / first) for lv in range(LEVELS)]
    rate[0] = 1.0
    crews = {team: (team_c[team] + 1.0) / (n + 1.0) for team, n in team_n.items()}
    if (even or clear or quick or fresh) and sum(team_c.values()):
        usual = sum(team_c.values()) / sum(team_n.values())     # the share of all teams, weighted alike
        crews = {}
        for team, n in team_n.items():
            if clear and team_c[team] / n >= usual - 2.0 * (usual * (1.0 - usual) / n) ** 0.5:
                continue                                         # within what chance alone gives
            crews[team] = min(1.0, (team_c[team] + usual) / (n + 1.0) / usual)
    if spell:
        crews = _spells(by_team, today)

    done = (carried[0] + 1.0) / (offered[0] + 2.0)      # the chance a first offer is carried out
    total = float(sum(waits))
    unseen = [1.0] + [sum(waits[k:]) / total if total else 0.0 for k in range(1, WAIT + 1)]

    def owed(ages):
        """The chance the upgrade is still owed, after offers that many days ago with no scan since.

        Each offer was carried out with chance `done`, and its scan is then still to come with the
        share of carried offers whose scan came that late; else the offer failed and the next one
        was owed again.
        """
        fail, hidden = 1.0, 0.0
        for age in ages:                  # oldest first
            hidden += fail * done * unseen[min(age, WAIT)]
            fail *= 1.0 - done
        return fail / (fail + hidden)

    def factor(dep_id, package):
        value = 1.0
        if doubt or hold or late:
            days = standing.get((dep_id, package))
            if days:
                known = deployments[dep_id]["last_scan_day"] or -1
                still = [today - d for d in days if d >= known and d >= today - WAIT]
                if still:
                    value = 0.0 if hold else owed(still) if late else rate[min(LEVELS - 1, len(still))]
        if crew or spell:
            value *= crews.get(deployments[dep_id]["team_id"], 1.0)
        return value
    return factor
