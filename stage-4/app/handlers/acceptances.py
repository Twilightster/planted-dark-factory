"""POST /acceptances: a team (its own deployments) or ops accepts the risk of an open exposure up to a day."""
from .. import validate
from ..errors import conflict, not_found

ROLES = ("team", "ops")


def parse(body):
    validate.obj(body, ("deployment_id", "advisory_id", "until", "day"))
    validate.ident(body["deployment_id"], "deployment_id")
    validate.ident(body["advisory_id"], "advisory_id")
    validate.day(body["day"])
    validate.integer(body["until"], body["day"], None, "until")   # a day, at least `day`
    return body


def run(state, caller, params, clean):
    dep_id, adv_id = clean["deployment_id"], clean["advisory_id"]
    dep = state.deployments.get(dep_id)
    if dep is None or (caller.startswith("team:") and dep["team_id"] != caller.split(":", 1)[1]):
        raise not_found("unknown deployment")
    if adv_id not in state.open.get(dep_id, ()):   # an unknown advisory too
        raise conflict("not_exposed", "the deployment has no open exposure to this advisory")
    op = {"t": "acceptance", "deployment_id": dep_id, "advisory_id": adv_id, "until": clean["until"], "day": clean["day"]}
    state.apply(op)
    return 201, {"acceptance": {"deployment_id": dep_id, "advisory_id": adv_id, "from": op["day"], "until": op["until"]}}, op
