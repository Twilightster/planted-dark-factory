"""State transfer (spec §13): the export document and its check on import.

The import also takes a document exported by the stage-1, the stage-2 or the stage-3 service
("Upgrades" of stages 2, 3 and 4); app/upgrade.py brings its state to this service's form.
"""
import hashlib
import json

from . import upgrade
from .errors import invalid
from .state import State

FORMAT = "exposure-export/4"
STAGE_1 = "exposure-export/1"   # the stage-1 service's export
STAGE_2 = "exposure-export/2"   # the stage-2 service's export
STAGE_3 = "exposure-export/3"   # the stage-3 service's export


def _digest(state_doc):
    text = json.dumps(state_doc, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def export(state):
    doc = state.to_doc()
    return {"format": FORMAT, "state": doc, "checksum": _digest(doc)}


def restore(doc):
    """Build a state from an export document; anything the service did not produce is 422."""
    try:
        if type(doc) is not dict or set(doc) != {"format", "state", "checksum"}:
            raise ValueError("not an export document")
        if doc["format"] not in (FORMAT, STAGE_1, STAGE_2, STAGE_3) or doc["checksum"] != _digest(doc["state"]):
            raise ValueError("not an export document")
        state_doc = doc["state"]
        if doc["format"] == STAGE_1:
            state_doc = upgrade.from_stage_1(state_doc)
        if doc["format"] in (STAGE_1, STAGE_2):
            state_doc = upgrade.from_stage_2(state_doc)
        if doc["format"] != FORMAT:
            state_doc = upgrade.from_stage_3(state_doc)
        return State.from_doc(state_doc)
    except Exception:
        raise invalid("this document was not produced by the service's export")
