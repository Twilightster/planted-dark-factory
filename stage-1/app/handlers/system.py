"""Endpoints that need no token: health, the test reset, export and import."""
import json

from .. import transfer, validate
from ..errors import invalid
from ..state import State


class Health:
    @staticmethod
    def run(service, req):
        return 200, {"status": "ok"}


def check_reset(doc):
    """Validate a reset body in full; nothing changes unless all of it is valid."""
    validate.obj(doc, ("teams", "deployments", "feed_token", "scanner_token", "ops_token"))
    tokens = []
    team_ids = set()
    for t in validate.array(doc["teams"], "teams"):
        validate.obj(t, ("team_id", "token"), what="a team")
        validate.ident(t["team_id"], "team_id")
        if t["team_id"] in team_ids:
            raise invalid("team ids must be unique")
        team_ids.add(t["team_id"])
        tokens.append(validate.token(t["token"]))
    dep_ids = set()
    for d in validate.array(doc["deployments"], "deployments"):
        validate.obj(d, ("deployment_id", "team_id", "criticality", "windows"), what="a deployment")
        validate.ident(d["deployment_id"], "deployment_id")
        if d["deployment_id"] in dep_ids:
            raise invalid("deployment ids must be unique")
        dep_ids.add(d["deployment_id"])
        validate.ident(d["team_id"], "team_id")
        if d["team_id"] not in team_ids:
            raise invalid("a deployment names a team that is not listed")
        validate.criticality(d["criticality"])
        validate.windows(d["windows"])
    for role in ("feed", "scanner", "ops"):
        tokens.append(validate.token(doc[role + "_token"], role + "_token"))
    if len(set(tokens)) != len(tokens):
        raise invalid("tokens must be unique")
    return doc


class Reset:
    @staticmethod
    def run(service, req):
        doc = check_reset(validate.parse_json(req.raw))
        service.replace_state(State.from_reset(doc))
        return 204, None


class Export:
    @staticmethod
    def run(service, req):
        # serialised here, under the service's lock, so no request changes the state meanwhile
        return 200, json.dumps(transfer.export(service.state), separators=(",", ":")).encode("utf-8")


class Import:
    @staticmethod
    def run(service, req):
        state = transfer.restore(validate.parse_json(req.raw))
        service.replace_state(state)
        return 204, None
