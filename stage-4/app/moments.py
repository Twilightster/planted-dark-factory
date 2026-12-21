"""The order of acceptance (stage 4): what the service knew at the end of a day.

"Requests are ordered by `day`, and requests with the same `day` by the order the service
accepted them." "With `known`, the response shows day `as_of` as the service knew it at the end
of day `known`: as if the only requests made were those it accepted before it first accepted a
request with a `day` greater than `known`."

state.seq numbers the accepted requests that changed the state. state.rises keeps, for every
time the highest accepted day rose, [day, number of the request that raised it]: the cut of a
day `known` is the number of the first request with a higher day, and what the service knew
then is what the requests with a lower number said. Only two kinds of request can say
something about a day at or before `known` after that cut: a late scan (state.late keeps
[number, day, deployment_id] of each) and a flag with `since` (state.flagged keeps each flag's
number). Everything else carries a day above `known`.
"""
import bisect

FIELDS = ("seq", "adv_log", "acceptances", "rises", "late", "flagged", "base")


def rise(state, op):
    """Called for every accepted change, after it is applied: the highest accepted day follows."""
    if op["day"] > state.day:
        state.day = op["day"]
        state.rises.append([op["day"], state.seq])


def cut_of(state, known):
    """The number of the first accepted request with a day above `known`; None when there is none yet."""
    at = bisect.bisect_right(state.rises, known, key=lambda entry: entry[0])
    return state.rises[at][1] if at < len(state.rises) else None


def late_before(state, day, cut):
    """deployment_id -> the lowest day, up to `day`, of its late scans the cut leaves out."""
    found = {}
    for number, scan_day, dep_id in state.late:
        if number >= cut and scan_day <= day and scan_day < found.get(dep_id, scan_day + 1):
            found[dep_id] = scan_day
    return found


def save(state, doc):
    """Add what this module's order rests on to a state document."""
    doc.update(seq=state.seq, adv_log=state.adv_log, acceptances=state.acceptances, rises=state.rises,
               late=state.late, flagged=state.flagged, base=state.base)
    return doc


def load(state, doc):
    """Read it back; a document without them (an earlier stage's) has no order on record."""
    state.seq = doc.get("seq", 0)
    state.adv_log = {adv_id: list(log) for adv_id, log in doc.get("adv_log", {}).items()}
    state.acceptances = {dep: dict(mine) for dep, mine in doc.get("acceptances", {}).items()}
    state.rises = [list(entry) for entry in doc.get("rises", [])]
    state.late = [list(entry) for entry in doc.get("late", [])]
    state.flagged = dict(doc.get("flagged", {}))
    state.base = doc.get("base", 0)
    if type(state.seq) is not int or type(state.base) is not int or not 0 <= state.base <= state.day:
        raise ValueError("bad order")
