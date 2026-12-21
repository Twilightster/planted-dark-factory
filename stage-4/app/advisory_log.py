"""Stage 4, "Exposures over time": what an advisory says at a moment.

"An advisory has, at a moment, the `ranges` and `severity` of its last amendment up to that
moment, or those it was published with. It covers nothing before its publication or after its
withdrawal." "Requests are ordered by `day`, and requests with the same `day` by the order the
service accepted them."

state.adv_log keeps, for each advisory, [day, number of the request, ranges, severity] for its
publication and every amendment, in that order; a withdrawal is an entry with no ranges. The
number is the request's place in the order of acceptance (state.seq). The record itself
(state.advisories) always holds the values of now.
"""
from . import exposures, versions


def first(adv, seq=0):
    """The entry of the publication; also for a record written before stage 4, never amended."""
    return [adv["published_day"], seq, adv["ranges"], adv["severity"]]


def index(state, adv):
    """The derived tables of one advisory. A withdrawn one is on no package's list and has no
    ranges to lie in, so every reader of rule 2 sees it cover nothing."""
    adv.setdefault("amended_day", None)   # a record written before stage 4
    adv.setdefault("withdrawn_day", None)
    adv_id = adv["advisory_id"]
    state.adv_log.setdefault(adv_id, [first(adv, state.seq)])
    ever = state.ever_by_package.setdefault(adv["package"], [])
    if adv_id not in ever:
        ever.append(adv_id)
    listed = state.by_package.setdefault(adv["package"], [])
    if adv["withdrawn_day"] is None:
        if adv_id not in listed:
            listed.append(adv_id)
        state.range_keys[adv_id] = versions.range_keys(adv["package"], adv["ranges"])
    else:
        if adv_id in listed:
            listed.remove(adv_id)
        state.range_keys[adv_id] = []


def amend(state, op):
    adv = state.advisories[op["advisory_id"]]
    if "ranges" in op:
        adv["ranges"] = op["ranges"]
    if "severity" in op:
        adv["severity"] = op["severity"]
    adv["amended_day"] = op["day"]
    state.adv_log[adv["advisory_id"]].append([op["day"], state.seq, adv["ranges"], adv["severity"]])
    _covers_anew(state, adv, op["day"])


def withdraw(state, op):
    adv = state.advisories[op["advisory_id"]]
    adv["withdrawn_day"] = op["day"]
    state.adv_log[adv["advisory_id"]].append([op["day"], state.seq, [], adv["severity"]])
    _covers_anew(state, adv, op["day"])


def _covers_anew(state, adv, day):
    """What an advisory covers or weighs changed: everything worked out from it goes."""
    index(state, adv)
    state.close_cache.pop(adv["package"], None)
    state.range_mark[adv["package"]] = state.range_mark.get(adv["package"], 0) + 1
    state.figures += 1
    exposures.after_amendment(state, adv["advisory_id"], day)


def severity_on(state, adv_id, day):
    """The severity the advisory had at the end of a day: that of its last amendment up to then."""
    log = state.adv_log[adv_id]
    if len(log) == 1 or log[-1][0] <= day:
        return log[-1][3]
    for entry in reversed(log):
        if entry[0] <= day:
            return entry[3]
    return log[0][3]


def at(state, adv_id, moment):
    """The advisory's entry in force at a moment (day, number), or None before its publication."""
    found = None
    for entry in state.adv_log[adv_id]:
        if (entry[0], entry[1]) > moment:
            break
        found = entry
    return found
