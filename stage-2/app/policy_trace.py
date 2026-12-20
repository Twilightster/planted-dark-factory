"""A diagnostic for plan policies: where the open weight goes on each plan's day.

Switched on by PLAN_TRACE=<file>; each plan appends one JSON line. It only reads the state.
"""
import json

from . import policy_common as common, slots as slot_count, versions


def measure(state, day, slots, upgrades):
    """Split the weight of the exposures open at plan time by what the plan could do about them."""
    plan = {(u["deployment_id"], u["package"]): u["version"] for u in upgrades}
    out = {"day": day, "slots": slots, "upgrades": len(upgrades), "pairs_in_window": 0,
           "pairs_closable": 0, "open": 0, "outside_window": 0, "outside_window_fixable": 0,
           "no_fix_released": 0, "closed_by_plan": 0, "left_by_version": 0, "no_slot": 0,
           "opened_by_plan": 0, "overdue": 0, "exploited": 0, "exposures": 0,
           "gap_weight": 0, "idle_upgrades": 0, "frozen": 0, "frozen_fixable": 0,
           "open_plain": 0, "no_slot_plain": 0, "outside_window_plain": 0, "closed_plain": 0,
           "slots_used": slot_count.count(upgrades, versions.key),
           "plain_upgrades": sum(1 for u in upgrades if u["package"].startswith("plain/"))}
    for pair in common.pairs(state, day, every_deployment=True):
        windows = state.values_on(pair.dep_id, day)[1]
        inside = day % 7 in windows
        frozen = inside and state.frozen_on(pair.dep_id, day)
        inside = inside and not frozen
        closable = pair.closable()
        if inside:
            out["pairs_in_window"] += 1
            out["pairs_closable"] += 1 if closable else 0
        target = plan.get((pair.dep_id, pair.package)) if inside else None
        left_after = None
        if target is not None:
            for vkey, ver, left in common.cover(state, pair.package):
                if ver == target:
                    left_after = left
            for adv_id in (left_after or ()):
                if adv_id not in pair.open:
                    out["opened_by_plan"] += common.weight(state, pair.crit, adv_id,
                                                           common.fresh_due(state, adv_id, day), day)
            if left_after is not None and all(a in left_after for a in pair.open):
                out["idle_upgrades"] += 1
        for adv_id, due in pair.open.items():
            w = common.weight(state, pair.crit, adv_id, due, day)
            adv = state.advisories[adv_id]
            fixable = any(adv_id not in left for _, _, left in pair.choices)
            out["open"] += w
            plain = w if pair.package.startswith("plain/") else 0
            out["open_plain"] += plain
            out["exposures"] += 1
            if day > due:
                out["overdue"] += w
            if adv["exploited_day"] is not None and adv["exploited_day"] <= day:
                out["exploited"] += w
            if frozen:
                out["frozen"] += w
                if fixable:
                    out["frozen_fixable"] += w
            elif not inside:
                out["outside_window"] += w
                out["outside_window_plain"] += plain
                if fixable:
                    out["outside_window_fixable"] += w
            elif not fixable:
                out["no_fix_released"] += w
            elif target is None:
                out["no_slot"] += w
                out["no_slot_plain"] += plain
                out["gap_weight"] += w * pair.gap
            elif left_after is not None and adv_id in left_after:
                out["left_by_version"] += w
            else:
                out["closed_by_plan"] += w
                out["closed_plain"] += plain
    return out


def traced(policy, path):
    def run(state, day, slots):
        upgrades = policy(state, day, slots)
        try:
            with open(path, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(measure(state, day, slots, upgrades)) + "\n")
        except OSError:
            pass
        return upgrades
    return run
