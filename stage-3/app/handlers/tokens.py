"""POST /tokens: ops gives the feed, the scanner or a team a new token."""
from .. import validate
from ..errors import conflict, invalid, not_found

ROLES = ("ops",)


def parse(body):
    validate.obj(body, ("token", "day"), ("role", "team_id"))
    if ("role" in body) == ("team_id" in body):
        raise invalid("name exactly one of role and team_id")
    if "role" in body:
        if type(body["role"]) is not str or body["role"] not in ("feed", "scanner"):
            raise invalid("role must be feed or scanner")
    else:
        validate.ident(body["team_id"], "team_id")
    validate.token(body["token"])
    validate.day(body["day"])
    return body


def run(state, caller, params, clean):
    if "team_id" in clean:
        if not state.has_team(clean["team_id"]):
            raise not_found("unknown team")
        target = "team:" + clean["team_id"]
        named = {"team_id": clean["team_id"]}
    else:
        target = clean["role"]
        named = {"role": clean["role"]}
    if clean["token"] in state.held:
        raise conflict("token_taken", "this token is or was held by a caller")
    op = {"t": "token", "caller": target, "token": clean["token"], "day": clean["day"]}
    state.apply(op)
    named["day"] = clean["day"]
    return 200, {"token": named}, op
