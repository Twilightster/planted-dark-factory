"""Versions and ranges (spec §3; stage 2 "Ecosystems" and "Versions").

A package is its ecosystem and its name together. Inside the service that pair is one text,
"<ecosystem>/<name>", the package key; a record shows the two side by side.
The order of each ecosystem's versions is in orders.py.
"""
import functools

from . import orders, validate
from .errors import invalid

ECOSYSTEMS = ("plain", "wren", "heron", "crane")
MAX_LENGTH = 64


def ecosystem(body):
    """The ecosystem a body names; without the field the package is in plain."""
    value = body.get("ecosystem", "plain")
    if type(value) is not str or value not in ECOSYSTEMS:
        raise invalid("ecosystem is not one of plain, wren, heron, crane")
    return value


def pkey(eco, name):
    return eco + "/" + name


def split(package_key):
    """(ecosystem, name) of a package key."""
    eco, _, name = package_key.partition("/")
    return eco, name


def shown(package_key):
    """The two fields a record carries for a package."""
    eco, name = split(package_key)
    return {"ecosystem": eco, "package": name}


@functools.lru_cache(maxsize=200000)
def _key(eco, text):
    return orders.PARSE[eco](text)


def key(package_key, text):
    """The comparable form of a valid version of this package's ecosystem."""
    return _key(package_key.partition("/")[0], text)


def version(value, eco, what="version"):
    if type(value) is not str or len(value) > MAX_LENGTH or _key(eco, value) is None:
        raise invalid("%s is not a version of %s" % (what, eco))
    return value


def package(value):
    if not validate.is_name(value):
        raise invalid("package is not a valid package name")
    return value


def ranges(value, eco):
    validate.array(value, "ranges")
    if not 1 <= len(value) <= 10:
        raise invalid("ranges must hold 1 to 10 ranges")
    for r in value:
        one_range(r, eco)
    return value


def one_range(r, eco):
    validate.obj(r, ("introduced", "fixed"), what="a range")
    for end in ("introduced", "fixed"):
        if r[end] is not None:
            version(r[end], eco, end)
    if r["introduced"] is not None and r["fixed"] is not None:
        if not _key(eco, r["introduced"]) < _key(eco, r["fixed"]):
            raise invalid("introduced must be older than fixed")
    return r


def range_keys(package_key, rngs):
    """Ranges in comparable form: [(introduced key or None, fixed key or None)]."""
    return [(None if r["introduced"] is None else key(package_key, r["introduced"]),
             None if r["fixed"] is None else key(package_key, r["fixed"])) for r in rngs]


def inside_keys(vkey, rkeys):
    for low, high in rkeys:
        if (low is None or vkey >= low) and (high is None or vkey < high):
            return True
    return False
