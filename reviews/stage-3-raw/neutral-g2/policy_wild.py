"""PLAN_POLICY=wild, for the Reviewer's neutrality check only. It is copied into a frozen
clone's stage-3/app and is never part of the product. Each plan is lawful by
tools/plan_check_s3.py (rules 3 s1-s3 and 4 of stage 3), and it is the one most unlike the
default policy's plan among about 300 seeded random plans. The search order is random, and
newest versions come first; rule-4 gaps are filled by sets taken in reverse list order. The
default's plan is kept only when no other lawful plan was found.
Needs REV_TOOLS=<repo>/tools (for plan_check_s3 and model_s2)."""
import json, os, random, sys
sys.path.insert(0, os.environ["REV_TOOLS"])
import plan_check_s3 as pc  # noqa: E402
from . import planner  # noqa: E402

TRIES = int(os.environ.get("WILD_TRIES", "300"))


def _body(day, slots, ups):
    return {"plan": {"day": day, "slots": slots, "upgrades": ups}}


def _fill(st, day, slots, ups, rnd):
    """Add rule-4 witness sets (exposures in reverse order, newest versions first) until none."""
    for _ in range(50):
        verdict = pc.check(st, _body(day, slots, ups))
        if verdict is None or not verdict.startswith("rule 4"):
            return verdict
        moved = {}
        for u in ups:
            moved.setdefault(u["deployment_id"], {})[(u["ecosystem"], u["package"])] = u["version"]
        opened = list(reversed(st.open)); rnd.shuffle(opened) if rnd.random() < 0.5 else None
        added = None
        for dep_id, adv_id in opened:
            if not st.can_plan(dep_id, day):
                continue
            mine = moved.get(dep_id, {})
            p, ranges = st.advisories[adv_id]
            if p in mine or p not in st.deployments[dep_id]["runs"] or pc.closes(st, dep_id, adv_id, mine):
                continue
            for _, text in reversed(st.candidates(dep_id, p)):
                if pc.inside(p[0], text, ranges):
                    continue
                got = pc.extend(st, day, slots, ups, dep_id, mine, {p: text}, [20000])
                if got not in (None, "undecided"):
                    added = (dep_id, got); break
            if added:
                break
        if not added:
            return verdict
        ups = ups + [{"deployment_id": added[0], "ecosystem": q[0], "package": q[1], "version": t}
                     for q, t in sorted(added[1].items())]
        ups_holder[0] = ups
    return "fill gave up"


ups_holder = [None]


def plan(state, day, slots):
    start = planner.POLICIES[planner.DEFAULT](state, day, slots)
    st = pc.State.from_export({"state": json.loads(json.dumps(state.to_doc()))})
    shown = lambda u: {"deployment_id": u["deployment_id"], "ecosystem": u["package"].split("/", 1)[0],
                       "package": u["package"].split("/", 1)[1], "version": u["version"]}
    base = [shown(u) for u in start]
    options = [(d, p) for d in sorted(st.deployments) if st.can_plan(d, day)
               for p in sorted(st.deployments[d]["runs"]) if st.candidates(d, p)]
    key = lambda ups: {json.dumps(u, sort_keys=True) for u in ups}
    far = lambda ups: 3 * len(key(base) - key(ups)) + len(key(ups) - key(base))
    rnd = random.Random(day * 1009 + slots)
    best, score = base, 0
    for _ in range(TRIES if options else 0):
        order = options[:]; rnd.shuffle(order)
        keep, ups = rnd.choice((0.0, 0.3, 0.7, 1.0)), []
        for d, p in order:
            if rnd.random() >= keep:
                continue
            cands = st.candidates(d, p)
            text = cands[-1][1] if rnd.random() < 0.5 else rnd.choice(cands)[1]
            trial = ups + [{"deployment_id": d, "ecosystem": p[0], "package": p[1], "version": text}]
            v = pc.check(st, _body(day, slots, trial))
            if v is None or v.startswith("rule 4"):
                ups = trial
        ups_holder[0] = ups
        if _fill(st, day, slots, ups, rnd) is None:
            ups = ups_holder[0]
            if far(ups) > score:
                best, score = ups, far(ups)
    verdict = pc.check(st, _body(day, slots, best))
    if os.environ.get("WILD_LOG"):
        with open(os.environ["WILD_LOG"], "a", encoding="utf-8") as f:
            f.write(json.dumps({"day": day, "slots": slots, "wild": best, "default": base,
                                "checker": verdict, "kept_default": best is base}) + "\n")
    return [{"deployment_id": u["deployment_id"], "package": u["ecosystem"] + "/" + u["package"],
             "version": u["version"]} for u in best]
