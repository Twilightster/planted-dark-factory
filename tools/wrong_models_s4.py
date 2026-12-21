"""Does the stage-4 driver see a wrong rule?

    python tools/wrong_models_s4.py

tools/model_s4.py is made wrong in memory, one rule at a time (the file is not changed), and
the driver's sequences are played against a stage-4 service started here on a free port with
a fresh data folder (and a stage-3 one for the two import rules). A wrong model is caught when
a difference shows; each gets 20 seconds. Standard library only; both services are stopped by
their own process handles. Exit code 0 when every wrong model is caught.
"""
import pathlib, sys, time, types
REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
import drive_s4 as d
SOURCE = (REPO / "tools" / "model_s4.py").read_text("utf-8")
MUTANTS = [
    ("late bound 13", "LATE = 14", "LATE = 13", False),
    ("known ignored", "if cut is None or line[0] < cut", "if True", False),
    ("accepted_until the lowest", "return max(covering) if covering else None", "return min(covering) if covering else None", False),
    ("not accepted on the last day", "start <= day <= until", "start <= day < until", False),
    ("walk by acceptance, not by day", "key=lambda line: line[1])", "key=lambda line: line[0])", False),
    ("exploited_day is the flag's day", 'exploited_day=body.get("since", body["day"]))', 'exploited_day=body["day"])', False),
    ("accepted keeps its weight", "        if self.accepted_until(pair, day) is not None:\n            return 0", "        if False:\n            return 0", False),
    ("plans count accepted exposures", "                if self.accepted_until(pair, day) is None}", "                if True}", False),
    ("fix_by by today's severity", 'fix_days(advisories[pair[1]]["severity"])', 'fix_days(self.advisories.get(pair[1], advisories[pair[1]])["severity"])', False),
    ("a parted exposure keeps its opened_day", "                    opened.pop(pair, None)", "                    pass", False),
    ("no scan floor after an import", "max(self.day - LATE, self.start) if name", "(self.day - LATE) if name", True),
    ("known below the document's day", "max(int(as_of[0]), self.start) <= int(known[0])", "int(as_of[0]) <= int(known[0])", True),
]
missed = 0
owned = d.Owned(str(REPO / "stage-4"), "baseline")
old = d.Owned(str(REPO / "stage-3"), "baseline")
try:
    service = d.Service(owned.url)
    for name, before, after, takeover in MUTANTS:
        assert SOURCE.count(before) == 1, name
        module = types.ModuleType("model_s4")
        exec(compile(SOURCE.replace(before, after), "model_s4_mutant", "exec"), module.__dict__)
        d.Model = module.Model
        olds, stop, caught = ({3: old} if takeover else {}), time.monotonic() + 20, None
        for seed in range(1, 40):
            if time.monotonic() > stop:
                break
            maker, run = d.Maker(seed, True, owned, True), d.Run(service, True, owned, olds)
            played = [maker.reset()]
            out = run.play(played[0])
            starts = [lambda: maker.batch(run.model, "releases")] + [lambda: maker.plain_advisory(run.model)] * 6 \
                + [lambda: maker.batch(run.model, "scans"), lambda: maker.restate(run.model)]
            if olds:
                starts.insert(0, lambda: maker.takeover(3))
            while not out and len(played) < 120:
                played.append(starts.pop(0)() if starts else maker.step(run.model))
                try:
                    out = run.play(played[-1])
                except Exception as error:
                    out = [f"the wrong model fails: {error!r}"]
            if out:
                caught = (seed, len(played), d.show(played[-1])[:110])
                break
        print(f"{name}: " + (f"caught, seed {caught[0]} step {caught[1]}: {caught[2]}" if caught else "NOT CAUGHT"))
        missed += caught is None
        sys.stdout.flush()
finally:
    owned.kill()
    old.kill()
sys.exit(1 if missed else 0)
