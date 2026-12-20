"""Reading exposures (team: its own; ops: all) and the fleet summary (ops)."""
from .. import exposures, validate, versions
from ..errors import invalid, not_found


def _one(query, name):
    values = query.get(name)
    if values is None:
        return None
    if len(values) != 1:
        raise invalid("%s is given more than once" % name)
    return values[0]


class GetExposures:
    ROLES = ("team", "ops")

    @staticmethod
    def run(state, caller, params, query):
        limit = _one(query, "limit")
        if limit is None:
            limit = 100
        else:
            if not (limit.isascii() and limit.isdigit() and len(limit) <= 9) or not 1 <= int(limit) <= 500:
                raise invalid("limit must be an integer from 1 to 500")
            limit = int(limit)
        after = _one(query, "after")
        if after is not None:
            parts = after.split("/")
            if len(parts) != 2 or not validate.is_id(parts[0]) or not validate.is_id(parts[1]):
                raise invalid("after must be <deployment_id>/<advisory_id>")
            after = (parts[0], parts[1])
        eco = _one(query, "ecosystem")
        if eco is not None and eco not in versions.ECOSYSTEMS:
            raise invalid("ecosystem is not one of plain, wren, heron, crane")
        team = caller[5:] if caller.startswith("team:") else None
        only = _one(query, "deployment_id")
        if only is not None:
            dep = state.deployments.get(only)
            if dep is None or (team is not None and dep["team_id"] != team):
                raise not_found("unknown deployment")
            dep_ids = [only]
        else:
            dep_ids = sorted(d for d, rec in state.deployments.items() if team is None or rec["team_id"] == team)
        found = []
        for dep_id in dep_ids:
            if after is not None and dep_id < after[0]:
                continue
            for adv_id in sorted(state.open.get(dep_id, ())):
                if after is not None and (dep_id, adv_id) <= after:
                    continue
                if eco is not None and versions.split(state.advisories[adv_id]["package"])[0] != eco:
                    continue
                if len(found) == limit:
                    return 200, {"exposures": found, "has_more": True}
                found.append(exposures.view(state, dep_id, adv_id))
        return 200, {"exposures": found, "has_more": False}


class Summary:
    ROLES = ("ops",)

    @staticmethod
    def run(state, caller, params, query):
        return 200, exposures.summary(state)
