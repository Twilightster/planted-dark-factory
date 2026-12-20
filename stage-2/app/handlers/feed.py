"""What the feed publishes: releases, advisories, the exploited flag. Ops reads advisories."""
from .. import validate, versions
from ..errors import conflict, not_found


class Releases:
    ROLES = ("feed",)

    @staticmethod
    def parse(body):
        validate.obj(body, ("package", "version", "day"))
        versions.package(body["package"])
        versions.version(body["version"])
        validate.day(body["day"])
        return body

    @staticmethod
    def run(state, caller, params, clean):
        if clean["version"] in state.releases.get(clean["package"], {}):
            raise conflict("already_released", "this package and version are already released")
        op = {"t": "release", "package": clean["package"], "version": clean["version"], "day": clean["day"]}
        state.apply(op)
        return 201, {"release": {"package": op["package"], "version": op["version"], "day": op["day"]}}, op


class Advisories:
    ROLES = ("feed",)

    @staticmethod
    def parse(body):
        validate.obj(body, ("advisory_id", "package", "ranges", "severity", "likelihood", "day"))
        validate.ident(body["advisory_id"], "advisory_id")
        versions.package(body["package"])
        versions.ranges(body["ranges"])
        validate.integer(body["severity"], 0, 100, "severity")
        validate.integer(body["likelihood"], 0, 1000, "likelihood")
        validate.day(body["day"])
        return body

    @staticmethod
    def run(state, caller, params, clean):
        if clean["advisory_id"] in state.advisories:
            raise conflict("already_exists", "this advisory_id is already known")
        op = {"t": "advisory", "day": clean["day"], "advisory": {
            "advisory_id": clean["advisory_id"], "package": clean["package"],
            "ranges": [{"introduced": r["introduced"], "fixed": r["fixed"]} for r in clean["ranges"]],
            "severity": clean["severity"], "likelihood": clean["likelihood"],
            "published_day": clean["day"], "exploited_day": None}}
        state.apply(op)
        return 201, {"advisory": dict(state.advisories[clean["advisory_id"]])}, op


def _known_advisory(state, caller, params):
    if params["advisory_id"] not in state.advisories:
        raise not_found("unknown advisory")


class Exploited:
    ROLES = ("feed",)
    path_check = staticmethod(_known_advisory)

    @staticmethod
    def parse(body):
        validate.obj(body, ("day",))
        validate.day(body["day"])
        return body

    @staticmethod
    def run(state, caller, params, clean):
        adv = state.advisories[params["advisory_id"]]
        if adv["exploited_day"] is not None:
            raise conflict("already_exploited", "this advisory is already flagged exploited")
        op = {"t": "exploited", "advisory_id": params["advisory_id"], "day": clean["day"]}
        state.apply(op)
        return 200, {"advisory": dict(adv)}, op


class GetAdvisory:
    ROLES = ("ops",)
    path_check = staticmethod(_known_advisory)

    @staticmethod
    def run(state, caller, params, query):
        return 200, {"advisory": dict(state.advisories[params["advisory_id"]])}
