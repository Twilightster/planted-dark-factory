"""State transfer (spec §13): the export document and its check on import.

Stage 2 "Upgrades": the import also takes a document exported by the stage-1 service. Every
package in it is plain, the quarter goes on from where the export left it, and a response
completed before the export is repeated exactly as it was (the stored answers are not touched).
"""
import hashlib
import json

from . import validate, versions
from .errors import invalid
from .state import FORMAT as STATE_FORMAT, State

FORMAT = "exposure-export/2"
STAGE_1 = ("exposure-export/1", "exposure-state/1")   # the stage-1 service's export and state formats


def _digest(state_doc):
    text = json.dumps(state_doc, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def export(state):
    doc = state.to_doc()
    return {"format": FORMAT, "state": doc, "checksum": _digest(doc)}


def _plain(name):
    if not validate.is_name(name):
        raise ValueError("not a package name")
    return versions.pkey("plain", name)


def from_stage_1(doc):
    """A stage-1 state document as a stage-2 one: every package becomes a plain package."""
    if type(doc) is not dict or doc.get("format") != STAGE_1[1]:
        raise ValueError("not a stage-1 state document")
    new = dict(doc)
    new["format"] = STATE_FORMAT
    new["deployments"] = {
        dep_id: dict(dep, packages={_plain(name): version for name, version in dep["packages"].items()})
        for dep_id, dep in doc["deployments"].items()}
    new["releases"] = {_plain(name): released for name, released in doc["releases"].items()}
    new["advisories"] = {adv_id: dict(adv, package=_plain(adv["package"])) for adv_id, adv in doc["advisories"].items()}
    new["plans"] = [dict(plan, upgrades=[dict(up, package=_plain(up["package"])) for up in plan["upgrades"]])
                    for plan in doc["plans"]]
    new["yanks"] = []
    new["freezes"] = []
    return new


def restore(doc):
    """Build a state from an export document; anything the service did not produce is 422."""
    try:
        if type(doc) is not dict or set(doc) != {"format", "state", "checksum"}:
            raise ValueError("not an export document")
        if doc["format"] not in (FORMAT, STAGE_1[0]) or doc["checksum"] != _digest(doc["state"]):
            raise ValueError("not an export document")
        state_doc = doc["state"] if doc["format"] == FORMAT else from_stage_1(doc["state"])
        return State.from_doc(state_doc)
    except Exception:
        raise invalid("this document was not produced by the service's export")
