"""State transfer (spec §13): the export document and its check on import."""
import hashlib
import json

from .errors import invalid
from .state import State

FORMAT = "exposure-export/1"


def _digest(state_doc):
    text = json.dumps(state_doc, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def export(state):
    doc = state.to_doc()
    return {"format": FORMAT, "state": doc, "checksum": _digest(doc)}


def restore(doc):
    """Build a state from an export document; anything this service did not produce is 422."""
    try:
        if type(doc) is not dict or set(doc) != {"format", "state", "checksum"}:
            raise ValueError("not an export document")
        if doc["format"] != FORMAT or doc["checksum"] != _digest(doc["state"]):
            raise ValueError("not an export document")
        return State.from_doc(doc["state"])
    except Exception:
        raise invalid("this document was not produced by the service's export")
