"""POST /freezes: a team (its own deployments) or ops freezes a deployment for a run of days."""
from .. import validate
from ..errors import invalid, not_found

ROLES = ("team", "ops")


def parse(body):
    validate.obj(body, ("deployment_id", "from", "until", "day"))
    validate.ident(body["deployment_id"], "deployment_id")
    validate.day(body["day"])
    validate.integer(body["from"], 0, None, "from")
    validate.integer(body["until"], 0, None, "until")
    if body["from"] < body["day"]:
        raise invalid("from must be at least day")
    if body["until"] < body["from"]:
        raise invalid("until must be at least from")
    return body


def run(state, caller, params, clean):
    dep = state.deployments.get(clean["deployment_id"])
    if dep is None or (caller.startswith("team:") and dep["team_id"] != caller.split(":", 1)[1]):
        raise not_found("unknown deployment")
    op = {"t": "freeze", "deployment_id": clean["deployment_id"], "from": clean["from"],
          "until": clean["until"], "day": clean["day"]}
    state.apply(op)
    return 201, {"freeze": {"deployment_id": op["deployment_id"], "from": op["from"],
                            "until": op["until"], "day": op["day"]}}, op
