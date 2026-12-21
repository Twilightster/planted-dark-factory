"""What the feed publishes: releases, advisories, the exploited flag. Ops reads advisories."""
from .. import requires, validate, versions
from ..errors import conflict, not_found


def view(adv):
    """The advisory record: the package's ecosystem beside its name, ranges as published."""
    eco, name = versions.split(adv["package"])
    return {"advisory_id": adv["advisory_id"], "ecosystem": eco, "package": name, "ranges": adv["ranges"],
            "severity": adv["severity"], "likelihood": adv["likelihood"],
            "published_day": adv["published_day"], "exploited_day": adv["exploited_day"]}


class Releases:
    ROLES = ("feed",)

    @staticmethod
    def parse(body):
        validate.obj(body, ("package", "version", "day"), ("ecosystem", "requires"))
        eco = versions.ecosystem(body)
        versions.package(body["package"])
        versions.version(body["version"], eco)
        validate.day(body["day"])
        if "requires" in body:
            requires.parse(body["requires"], eco, body["package"])
        return body

    @staticmethod
    def run(state, caller, params, clean):
        package = versions.pkey(versions.ecosystem(clean), clean["package"])
        if state.released_as(package, clean["version"]) is not None:   # the same version, however written
            raise conflict("already_released", "this package and version are already released")
        op = {"t": "release", "package": package, "version": clean["version"], "day": clean["day"],
              "requires": requires.recorded(clean.get("requires", ()))}
        state.apply(op)
        shown = dict(versions.shown(package), version=op["version"], day=op["day"], requires=op["requires"])
        return 201, {"release": shown}, op


class Yanks:
    ROLES = ("feed",)

    @staticmethod
    def parse(body):
        validate.obj(body, ("package", "version", "day"), ("ecosystem",))
        eco = versions.ecosystem(body)
        versions.package(body["package"])
        versions.version(body["version"], eco)
        validate.day(body["day"])
        return body

    @staticmethod
    def run(state, caller, params, clean):
        package = versions.pkey(versions.ecosystem(clean), clean["package"])
        released = state.released_as(package, clean["version"])   # the same version, however written
        if released is None:
            raise conflict("unknown_release", "this package and version have not been released")
        if state.is_yanked(package, released):
            raise conflict("already_yanked", "this release is already yanked")
        op = {"t": "yank", "package": package, "version": released, "day": clean["day"]}
        state.apply(op)
        return 200, {"yank": dict(versions.shown(package), version=released, day=op["day"])}, op


class Advisories:
    ROLES = ("feed",)

    @staticmethod
    def parse(body):
        validate.obj(body, ("advisory_id", "package", "ranges", "severity", "likelihood", "day"), ("ecosystem",))
        validate.ident(body["advisory_id"], "advisory_id")
        eco = versions.ecosystem(body)
        versions.package(body["package"])
        versions.ranges(body["ranges"], eco)   # a range's bounds are in its advisory's ecosystem
        validate.integer(body["severity"], 0, 100, "severity")
        validate.integer(body["likelihood"], 0, 1000, "likelihood")
        validate.day(body["day"])
        return body

    @staticmethod
    def run(state, caller, params, clean):
        if clean["advisory_id"] in state.advisories:
            raise conflict("already_exists", "this advisory_id is already known")
        op = {"t": "advisory", "day": clean["day"], "advisory": {
            "advisory_id": clean["advisory_id"],
            "package": versions.pkey(versions.ecosystem(clean), clean["package"]),
            "ranges": [{"introduced": r["introduced"], "fixed": r["fixed"]} for r in clean["ranges"]],
            "severity": clean["severity"], "likelihood": clean["likelihood"],
            "published_day": clean["day"], "exploited_day": None}}
        state.apply(op)
        return 201, {"advisory": view(state.advisories[clean["advisory_id"]])}, op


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
        return 200, {"advisory": view(adv)}, op


class GetAdvisory:
    ROLES = ("ops",)
    path_check = staticmethod(_known_advisory)

    @staticmethod
    def run(state, caller, params, query):
        return 200, {"advisory": view(state.advisories[params["advisory_id"]])}
