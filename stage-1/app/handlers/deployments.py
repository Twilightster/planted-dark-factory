"""Deployments: the scanner's reports, the record, and ops' changes."""
from .. import validate, versions
from ..errors import conflict, invalid, not_found


def view(state, dep_id):
    d = state.deployments[dep_id]
    return {"deployment_id": dep_id, "team_id": d["team_id"], "criticality": d["criticality"],
            "windows": list(d["windows"]),
            "packages": [{"package": p, "version": d["packages"][p]} for p in sorted(d["packages"])],
            "last_scan_day": d["last_scan_day"]}


def _known(state, caller, params):
    if params["deployment_id"] not in state.deployments:
        raise not_found("unknown deployment")


def _visible(state, caller, params):
    """Unknown, or another team's deployment to a team: both are 404."""
    d = state.deployments.get(params["deployment_id"])
    if d is None or (caller.startswith("team:") and caller != "team:" + d["team_id"]):
        raise not_found("unknown deployment")


class Scans:
    ROLES = ("scanner",)
    path_check = staticmethod(_known)

    @staticmethod
    def parse(body):
        validate.obj(body, ("day", "packages"))
        validate.day(body["day"])
        seen = set()
        for p in validate.array(body["packages"], "packages"):
            validate.obj(p, ("package", "version"), what="a package entry")
            versions.package(p["package"])
            versions.version(p["version"])
            if p["package"] in seen:
                raise invalid("a package is listed twice")
            seen.add(p["package"])
        return body

    @staticmethod
    def run(state, caller, params, clean):
        for p in clean["packages"]:
            if p["version"] not in state.releases.get(p["package"], {}):
                raise conflict("unknown_release", "%s %s has not been released" % (p["package"], p["version"]))
        op = {"t": "scan", "deployment_id": params["deployment_id"], "day": clean["day"],
              "packages": {p["package"]: p["version"] for p in clean["packages"]}}
        state.apply(op)
        return 200, {"deployment": view(state, params["deployment_id"])}, op


class GetDeployment:
    ROLES = ("team", "ops")
    path_check = staticmethod(_visible)

    @staticmethod
    def run(state, caller, params, query):
        return 200, {"deployment": view(state, params["deployment_id"])}


class Changes:
    ROLES = ("ops",)
    path_check = staticmethod(_known)

    @staticmethod
    def parse(body):
        validate.obj(body, ("day",), ("criticality", "windows"))
        validate.day(body["day"])
        if "criticality" not in body and "windows" not in body:
            raise invalid("a change needs criticality or windows")
        if "criticality" in body:
            validate.criticality(body["criticality"])
        if "windows" in body:
            validate.windows(body["windows"])
        return body

    @staticmethod
    def run(state, caller, params, clean):
        op = {"t": "change", "deployment_id": params["deployment_id"], "day": clean["day"]}
        for name in ("criticality", "windows"):
            if name in clean:
                op[name] = clean[name]
        state.apply(op)
        return 200, {"deployment": view(state, params["deployment_id"])}, op
