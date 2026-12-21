"""Validation of request input. Every failure here is 422 validation_failed."""
import json
import re

from .errors import invalid

ID_RE = re.compile(r"[A-Za-z0-9_.:-]{1,64}")
NAME_RE = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")


def _no_constant(name):
    raise ValueError("constant %s is not JSON" % name)


def parse_json(raw):
    """Parse a request body. Anything that is not one JSON value is malformed."""
    if raw is None:
        raise invalid("a JSON body is required")
    try:
        return json.loads(raw.decode("utf-8"), parse_constant=_no_constant)
    except (ValueError, RecursionError):
        raise invalid("the body is not valid JSON")


def obj(value, required, optional=(), what="body"):
    """Check that value is an object holding the required fields and no unnamed one."""
    if type(value) is not dict:
        raise invalid("%s must be an object" % what)
    for name in value:
        if name not in required and name not in optional:
            raise invalid("%s has an unknown field: %s" % (what, name))
    for name in required:
        if name not in value:
            raise invalid("%s is missing the field %s" % (what, name))
    return value


def integer(value, low, high, what):
    if type(value) is not int:
        raise invalid("%s must be an integer" % what)
    if value < low or (high is not None and value > high):
        raise invalid("%s is out of range" % what)
    return value


def day(value):
    return integer(value, 0, None, "day")


def is_id(value):
    return type(value) is str and ID_RE.fullmatch(value) is not None


def ident(value, what):
    if not is_id(value):
        raise invalid("%s is not a valid id" % what)
    return value


def is_name(value):
    return type(value) is str and NAME_RE.fullmatch(value) is not None


def token(value, what="token"):
    if type(value) is not str or value == "":
        raise invalid("%s must be a non-empty string" % what)
    return value


def array(value, what):
    if type(value) is not list:
        raise invalid("%s must be a list" % what)
    return value


def criticality(value):
    return integer(value, 1, 5, "criticality")


def windows(value):
    array(value, "windows")
    if not value:
        raise invalid("windows must not be empty")
    for w in value:
        integer(w, 0, 6, "a window")
    if len(set(value)) != len(value):
        raise invalid("windows must be distinct")
    return list(value)


def idem_key(value):
    if value is None or not 1 <= len(value) <= 200:
        raise invalid("an Idempotency-Key header of 1 to 200 characters is required")
    return value


def one(query, name):
    """The value of a query parameter given once, or None when it is not given."""
    values = query.get(name)
    if values is None:
        return None
    if len(values) != 1:
        raise invalid("%s is given more than once" % name)
    return values[0]


def whole(text):
    """A query value as a whole number, or None: decimal digits, at most nine."""
    return int(text) if text.isascii() and text.isdigit() and len(text) <= 9 else None
