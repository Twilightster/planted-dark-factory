"""Accepted risk (stage 4): the acceptances on record and what they say about a day.

"An exposure is accepted on a day when an acceptance of its deployment and advisory has `from`
at most that day and `until` at least that day." An acceptance names the pair, not one
exposure: it also covers a later exposure of the same pair on its days.

state.acceptances maps deployment_id -> {advisory_id: [[from, until, number]]}; the number is
the acceptance's place in the order the service accepted its requests.
"""


def add(state, op):
    mine = state.acceptances.setdefault(op["deployment_id"], {})
    mine.setdefault(op["advisory_id"], []).append([op["day"], op["until"], state.seq])
    state.figures += 1   # the summary's overdue and risk can change


def until(state, dep_id, adv_id, day, cut=None):
    """`accepted_until`: the highest `until` among the acceptances covering the day, or None.

    With a cut, only the acceptances the service had accepted before that number count.
    """
    best = None
    for first, last, number in state.acceptances.get(dep_id, {}).get(adv_id, ()):
        if first <= day <= last and (cut is None or number < cut) and (best is None or last > best):
            best = last
    return best


def of_day(state, dep_id, day):
    """The advisories whose exposure on this deployment is accepted on the day."""
    mine = state.acceptances.get(dep_id)
    if not mine:
        return ()
    return {adv_id for adv_id, runs in mine.items() if any(first <= day <= last for first, last, _ in runs)}
