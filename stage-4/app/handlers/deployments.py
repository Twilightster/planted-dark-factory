"""Deployments: the scanner's reports, the record, and ops' changes."""
from .. import late, past, validate, versions
from ..errors import conflict, invalid, not_found


def view(state, dep_id):
    d = state.deployments[dep_id]
    return {"deployment_id": dep_id, "team_id": d["team_id"], "criticality": d["criticality"],
            "windows": list(d["windows"]),
            "packages": [dict(versions.shown(p), version=d["packages"][p])
                         for p in sorted(d["packages"], key=versions.split)],   # ecosystem, then name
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
    LATE = late.DAYS   # stage 4, "Late scans"
    path_check = staticmethod(_known)

    @staticmethod
    def parse(body):
        validate.obj(body, ("day", "packages"))
        validate.day(body["day"])
        seen = set()
        for p in validate.array(body["packages"], "packages"):
            validate.obj(p, ("package", "version"), ("ecosystem",), what="a package entry")
            eco = versions.ecosystem(p)
            versions.package(p["package"])
            versions.version(p["version"], eco)
            if (eco, p["package"]) in seen:
                raise invalid("a package is listed twice")
            seen.add((eco, p["package"]))
        return body

    @staticmethod
    def run(state, caller, params, clean):
        running = {}
        for p in clean["packages"]:
            package = versions.pkey(versions.ecosystem(p), p["package"])
            if state.released_as(package, p["version"]) is None:   # the same version, however written
                raise conflict("unknown_release", "%s %s has not been released" % (package, p["version"]))
            running[package] = p["version"]                        # kept as this scan wrote it
        op = {"t": "scan", "deployment_id": params["deployment_id"], "day": clean["day"], "packages": running}
        state.apply(op)
        return 200, {"deployment": view(state, params["deployment_id"])}, op


class GetDeployment:
    ROLES = ("team", "ops")
    path_check = staticmethod(_visible)

    @staticmethod
    def run(state, caller, params, query):
        then = past.on(state, past.as_of(state, query))   # the day to read, None for the present
        dep_id = params["deployment_id"]
        return 200, {"deployment": view(state, dep_id) if then is None else then.deployment(dep_id)}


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
