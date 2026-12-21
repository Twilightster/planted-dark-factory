"""State documents of the earlier services, brought to this one's form (stages 2, 3 and 4, "Upgrades").

Stage 2: "every package in it is plain". Stage 3: "Its releases require nothing, every package
keeps its ecosystem, and the quarter continues from where the export left it." The stored
answers are not touched, so "a response completed before the export is repeated exactly as it
was". An older document holds no past: the days before its highest day cannot be read
(state.floor), "`as_of` must also be at least the highest `day` the document records".

Stage 4: "Its advisories were never amended or withdrawn, there are no acceptances, and the
quarter continues from where the export left it." A stage-3 document keeps its past, but not
the order its requests were accepted in: "After such an import, a scan dated before the highest
`day` the document records is `409 stale_time`, and `known` must also be at least that day"
(state.base).
"""
from . import moments, validate, versions

STAGE_1 = "exposure-state/1"
STAGE_2 = "exposure-state/2"
STAGE_3 = "exposure-state/3"
STAGE_4 = "exposure-state/4"


def _plain(name):
    if not validate.is_name(name):
        raise ValueError("not a package name")
    return versions.pkey("plain", name)


def from_stage_1(doc):
    """A stage-1 state document as a stage-2 one: every package becomes a plain package."""
    if type(doc) is not dict or doc.get("format") != STAGE_1:
        raise ValueError("not a stage-1 state document")
    new = dict(doc)
    new["format"] = STAGE_2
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


def from_stage_2(doc):
    """A stage-2 state document as a stage-3 one.

    No release requires anything. Each deployment's latest scan is the one scan on record, and
    the document's highest day becomes the lowest day whose end can be read.
    """
    if type(doc) is not dict or doc.get("format") != STAGE_2 or "requires" in doc or "floor" in doc:
        raise ValueError("not a stage-2 state document")
    new = dict(doc)
    new["format"] = STAGE_3
    new["requires"] = {}
    new["floor"] = doc["day"]
    new["deployments"] = {
        dep_id: dict(dep, scans=[] if dep["last_scan_day"] is None else [[dep["last_scan_day"], dict(dep["packages"])]])
        for dep_id, dep in doc["deployments"].items()}
    return new


def from_stage_3(doc):
    """A stage-3 state document as this service's.

    Nothing was amended, withdrawn or accepted, and no order of acceptance is on record: every
    scan and advisory counts as first of its day, and the document's highest day is the lowest
    day a scan may still be dated and the lowest `known`.
    """
    if type(doc) is not dict or doc.get("format") != STAGE_3 or any(name in doc for name in moments.FIELDS):
        raise ValueError("not a stage-3 state document")
    new = dict(doc)
    new["format"] = STAGE_4
    new["base"] = doc["day"]
    return new
