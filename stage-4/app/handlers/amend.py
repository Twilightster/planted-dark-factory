"""Stage 4, "Amendments and withdrawals": the feed changes or takes back an advisory.

"An amendment carries `day` and at least one of `ranges` and `severity`, each as in §7. From
then on, the advisory has the new values. A withdrawal carries `day` only. From then on, the
advisory exposes nothing. ... Amending, withdrawing or flagging (§7) a withdrawn advisory is
`409 withdrawn`."
"""
from .. import validate, versions
from ..errors import invalid
from .feed import known_advisory, standing, view


class Amendments:
    ROLES = ("feed",)
    path_check = staticmethod(known_advisory)

    @staticmethod
    def parse_in(state, params, body):
        """The body is read with the advisory at hand: a range's bounds are in its ecosystem."""
        validate.obj(body, ("day",), ("ranges", "severity"))
        validate.day(body["day"])
        if "ranges" not in body and "severity" not in body:
            raise invalid("an amendment carries ranges, severity or both")
        if "ranges" in body:
            eco = versions.split(state.advisories[params["advisory_id"]]["package"])[0]
            versions.ranges(body["ranges"], eco)
        if "severity" in body:
            validate.integer(body["severity"], 0, 100, "severity")
        return body

    @staticmethod
    def run(state, caller, params, clean):
        adv = standing(state, params["advisory_id"])
        op = {"t": "amendment", "advisory_id": params["advisory_id"], "day": clean["day"]}
        if "ranges" in clean:
            op["ranges"] = [{"introduced": r["introduced"], "fixed": r["fixed"]} for r in clean["ranges"]]
        if "severity" in clean:
            op["severity"] = clean["severity"]
        state.apply(op)
        return 200, {"advisory": view(adv)}, op


class Withdrawal:
    ROLES = ("feed",)
    path_check = staticmethod(known_advisory)

    @staticmethod
    def parse(body):
        validate.obj(body, ("day",))
        validate.day(body["day"])
        return body

    @staticmethod
    def run(state, caller, params, clean):
        adv = standing(state, params["advisory_id"])
        op = {"t": "withdrawal", "advisory_id": params["advisory_id"], "day": clean["day"]}
        state.apply(op)
        return 200, {"advisory": view(adv)}, op
