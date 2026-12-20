"""Versions and ranges (spec §3): MAJOR.MINOR.PATCH, compared as numbers."""
import re

from . import validate
from .errors import invalid

_PART = r"(0|[1-9][0-9]{0,8})"
VERSION_RE = re.compile(_PART + r"\." + _PART + r"\." + _PART)


def key(text):
    """The comparable form of a valid version: a tuple of three ints."""
    a, b, c = text.split(".")
    return (int(a), int(b), int(c))


def version(value, what="version"):
    if type(value) is not str or VERSION_RE.fullmatch(value) is None:
        raise invalid("%s is not a version" % what)
    return value


def package(value):
    if not validate.is_name(value):
        raise invalid("package is not a valid package name")
    return value


def ranges(value):
    validate.array(value, "ranges")
    if not 1 <= len(value) <= 10:
        raise invalid("ranges must hold 1 to 10 ranges")
    for r in value:
        validate.obj(r, ("introduced", "fixed"), what="a range")
        for end in ("introduced", "fixed"):
            if r[end] is not None:
                version(r[end], end)
        if r["introduced"] is not None and r["fixed"] is not None:
            if not key(r["introduced"]) < key(r["fixed"]):
                raise invalid("introduced must be older than fixed")
    return value


def inside(vkey, rng):
    """Is the version (as a key) inside one range?"""
    if rng["introduced"] is not None and vkey < key(rng["introduced"]):
        return False
    if rng["fixed"] is not None and not vkey < key(rng["fixed"]):
        return False
    return True


def inside_any(vkey, rngs):
    return any(inside(vkey, r) for r in rngs)


def range_keys(rngs):
    """Ranges in comparable form: [(introduced key or None, fixed key or None)]."""
    return [(None if r["introduced"] is None else key(r["introduced"]),
             None if r["fixed"] is None else key(r["fixed"])) for r in rngs]


def inside_keys(vkey, rkeys):
    for low, high in rkeys:
        if (low is None or vkey >= low) and (high is None or vkey < high):
            return True
    return False
