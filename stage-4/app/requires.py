"""Requirements between packages (stage 3 "Requirements" and "Top-level packages").

A release may carry `requires`: other packages of its ecosystem, each with a range of
versions. The state keeps them per release as published (state.requires) and in comparable
form (state.req_keys): package key -> {version key: [(required package key, low, high)]}.
"""
from . import validate, versions
from .errors import invalid

MOST = 10


def parse(value, eco, own):
    """Check the `requires` of a release of the package `own` in the ecosystem `eco`."""
    validate.array(value, "requires")
    if len(value) > MOST:
        raise invalid("requires holds at most %d requirements" % MOST)
    seen = set()
    for req in value:
        validate.obj(req, ("package", "range"), what="a requirement")
        versions.package(req["package"])
        if req["package"] == own:
            raise invalid("a release cannot require its own package")
        if req["package"] in seen:
            raise invalid("a requirement names a package twice")
        seen.add(req["package"])
        versions.one_range(req["range"], eco)
    return value


def recorded(value):
    """The requirements as the release record shows them: the fields the text names, as published."""
    return [{"package": req["package"],
             "range": {"introduced": req["range"]["introduced"], "fixed": req["range"]["fixed"]}}
            for req in value]


def keys(package, listed):
    """The comparable form of a release's requirements: [(required package key, low, high)]."""
    eco = versions.split(package)[0]
    found = []
    for req in listed:
        (low, high), = versions.range_keys(package, [req["range"]])
        found.append((versions.pkey(eco, req["package"]), low, high))
    return found


def of(state, package, running):
    """What the release of this version of the package requires: [(required package key, low, high)]."""
    mine = state.req_keys.get(package)
    if not mine:
        return ()
    return mine.get(versions.key(package, running), ())


def holds(packages, required, low, high):
    """Whether the packages (package key -> version) hold one requirement: the required one runs inside the range."""
    running = packages.get(required)
    if running is None:
        return False
    vkey = versions.key(required, running)
    return (low is None or vkey >= low) and (high is None or vkey < high)


class Reach:
    """Who requires whom among the packages one deployment runs, and the top-level packages."""

    def __init__(self, state, packages):
        self.up = {}          # package -> the packages run here that require it
        for package, running in packages.items():
            for required, _, _ in of(state, package, running):
                if required in packages:
                    self.up.setdefault(required, []).append(package)
        self.packages = packages
        self.found = {}

    def top_level(self, package):
        """Run here, and no other package run here requires it."""
        return package in self.packages and package not in self.up

    def via(self, package):
        """The names of the top-level packages that reach this one, itself included, in package order."""
        got = self.found.get(package)
        if got is None:
            seen, todo, tops = {package}, [package], []
            while todo:
                at = todo.pop()
                if self.top_level(at):
                    tops.append(versions.split(at)[1])
                for above in self.up.get(at, ()):
                    if above not in seen:
                        seen.add(above)
                        todo.append(above)
            got = self.found[package] = sorted(tops)
        return list(got)


def via(state, dep_id, package):
    """`via` of an exposure of this deployment on this package, as the latest scan stands."""
    reach = state.reach_at.get(dep_id)
    if reach is None:
        reach = state.reach_at[dep_id] = Reach(state, state.deployments[dep_id]["packages"])
    return reach.via(package)
