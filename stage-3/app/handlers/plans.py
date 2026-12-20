"""POST /plans: ops asks for the day's patch plan."""
from .. import planner, validate, versions
from ..errors import conflict

ROLES = ("ops",)


def parse(body):
    validate.obj(body, ("day", "slots"))
    validate.day(body["day"])
    validate.integer(body["slots"], 0, 1000, "slots")
    return body


def run(state, caller, params, clean):
    if clean["day"] in state.plans:
        raise conflict("already_planned", "this day already has a plan")
    upgrades = planner.make_plan(state, clean["day"], clean["slots"])
    op = {"t": "plan", "day": clean["day"], "slots": clean["slots"], "upgrades": upgrades}
    state.apply(op)
    return 201, {"plan": {"day": op["day"], "slots": op["slots"], "upgrades": [shown(u) for u in upgrades]}}, op


def shown(upgrade):
    """An upgrade as a plan carries it: the ecosystem beside the package, the version as released."""
    eco, name = versions.split(upgrade["package"])
    return {"deployment_id": upgrade["deployment_id"], "ecosystem": eco, "package": name,
            "version": upgrade["version"]}
