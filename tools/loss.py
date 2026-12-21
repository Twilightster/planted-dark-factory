"""Play world_1, world_2, world_3 or world_4 quarters against an Exposure service and print the loss per seed and in total.

Run with the kickoff package's Python (it has httpx):
  <kickoff>\\.venv\\Scripts\\python.exe tools/loss.py --url http://127.0.0.1:18431 --seeds 1-3
  ... --world 2                 play stage 2 quarters (world_2.py) instead of stage 1's
  ... --world 3 --profile shared  play stage 3 quarters (world_3.py) of one profile:
        standard, shared or staggered (world_3.PROFILES); --size largest then takes
        world_3.largest(profile). --past all reads the past on every day at the audit
        (default: the simulator's own choice of days).
  ... --world 4 --profile interrupted  play stage 4 quarters (world_4.py): profiles
        standard, shared, staggered or interrupted (world_4.PROFILES); the end audit
        also reads the days kept as known (world_4.audit).
  ... --size largest            the largest quarter inside spec §2's data volume
  ... --start "python stage-1/app.py" --port 18431
        starts the service from source with PORT=<port> and DATA_DIR=<fresh folder>
        (placeholders {port} and {data} are also replaced in the command), waits for
        GET /health, plays, then stops that one process by its PID.

The simulator (challenges/exposure/test/world_<n>.py) is imported read-only from the kickoff
package. Each seed: reset, play every day, then the simulator's end-of-quarter audit. A quarter
on which the service breaks a rule, answers late or misreports prints BROKE with the reason and
counts as broken in the total line. Exit status 0 only when no quarter broke.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shlex
import subprocess
import sys
import tempfile
import time
import urllib.request

KICKOFF = pathlib.Path(os.environ.get(
    "KICKOFF", r"C:\Users\HP\Desktop\df26\starfield-buildathon-2026"))
TEST_DIR = KICKOFF / "challenges" / "exposure" / "test"


def seeds_of(text: str) -> list[int]:
    """'1,2,5-7' -> [1, 2, 5, 6, 7]."""
    out: list[int] = []
    for part in text.split(","):
        part = part.strip()
        if "-" in part[1:]:
            lo, hi = part.split("-", 1) if not part.startswith("-") else part[1:].split("-", 1)
            out.extend(range(int(lo), int(hi) + 1))
        elif part:
            out.append(int(part))
    return out


def wait_healthy(url: str, limit: float) -> None:
    deadline = time.monotonic() + limit
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url.rstrip("/") + "/health", timeout=1) as resp:
                if resp.status == 200:
                    return
        except Exception:  # pylint: disable=broad-exception-caught
            pass
        time.sleep(0.2)
    raise SystemExit(f"service at {url} not healthy within {limit:g} s")


TERMS = ((90, 7, "severity 90-100, fix within 7 days"), (70, 30, "severity 70-89, fix within 30 days"),
         (40, 90, "severity 40-69, fix within 90 days"), (0, 180, "severity 0-39, fix within 180 days"))
STATES = {(False, False): "open, x1", (False, True): "overdue, x5",
          (True, False): "exploited, x10", (True, True): "exploited and overdue, x50"}


class Breakdown:  # pylint: disable=too-many-instance-attributes
    """--breakdown: stands between the simulator and the service, passes every call on unchanged
    and splits the quarter's loss as spec stage-1 §11 defines it: "the sum, over its days, of
    the weights of the exposures that hold once that day's plan has been carried out", with
    weight = criticality x severity x (10 if exploited) x (5 if day > fix_by).

    At the end of each day (before the first POST of a later day) it reads GET /exposures as
    ops over a connection of its own. The plan's upgrades are carried out on the plan's day
    (§10) but the scanner reports them later (§8), so it applies them itself: an exposure on
    an upgraded package holds only if the advisory's ranges contain the upgrade's version
    (§10), and an advisory whose ranges contain it opens a new exposure that day. An exposure
    opens on the first day it holds so and closes on the day it stops (§9), and its fix-by day
    is that opening day plus the term of its severity (§9); a day's `recorded fix_by differs`
    counts the exposure-days where the service's record, which follows the scans, has another
    fix-by day. Severity, ranges, exploited days and criticality are taken from the service's
    own answers to the simulator's POSTs. Nothing is read from the simulator but the loss it
    reports, which the total is checked against."""

    def __init__(self, inner, url: str, band: int):
        import model_s2  # pylint: disable=import-outside-toplevel  (tools/: the version orders of the stage-2 text)
        self.inside = model_s2.inside
        self.inner, self.url, self.band = inner, url.rstrip("/"), band
        self.criticality: dict = {}
        self.advisories: dict = {}
        self.on_package: dict = {}
        self.plan_day, self.upgrades, self.ops = None, [], None
        self.parts: dict = {}
        self.total = 0
        self.days = 0
        self.began: dict = {}
        self.differ = 0

    def __getattr__(self, name):                 # calls, slowest, close, reconnect, get, ...
        return getattr(self.inner, name)

    def reset(self, body: dict) -> None:
        self.inner.reset(body)
        self.criticality = {row["deployment_id"]: row["criticality"] for row in body["deployments"]}
        self.advisories, self.on_package = {}, {}
        self.plan_day, self.upgrades, self.parts, self.total, self.days = None, [], {}, 0, 0
        self.began, self.differ = {}, 0

    def learn(self, row: dict) -> dict:
        known = self.advisories.setdefault(row["advisory_id"], {})
        if not known:
            self.on_package.setdefault((row.get("ecosystem", "plain"), row["package"]), []).append(
                row["advisory_id"])
        known.update(
            advisory_id=row["advisory_id"], ecosystem=row.get("ecosystem", "plain"), package=row["package"], severity=row["severity"],
            exploited_day=row.get("exploited_day"),
            ranges=[{"introduced": r.get("introduced"), "fixed": r.get("fixed")} for r in row["ranges"]])
        return known

    def post(self, path: str, token: str, body: dict, key: str):
        day = body.get("day") if isinstance(body, dict) else None
        if (self.plan_day is not None and isinstance(day, int) and day > self.plan_day
                and not path.startswith("/_test/")):
            self.finish()
        status, answer = self.inner.post(path, token, body, key)
        if path == "/plans" and status == 201:
            self.plan_day, self.upgrades, self.ops = body["day"], answer["plan"]["upgrades"], token
        elif path.startswith("/advisories") and status in (200, 201):
            self.learn(answer["advisory"])
        elif path.endswith("/changes") and status == 200:
            self.criticality[answer["deployment"]["deployment_id"]] = answer["deployment"]["criticality"]
        return status, answer

    def read(self, path: str, **params) -> dict:
        import urllib.parse  # pylint: disable=import-outside-toplevel
        request = urllib.request.Request(
            self.url + path + ("?" + urllib.parse.urlencode(params) if params else ""),
            headers={"Authorization": f"Bearer {self.ops}"})
        with urllib.request.urlopen(request, timeout=10) as resp:
            return json.loads(resp.read())

    def advisory(self, advisory_id: str) -> dict:
        return self.advisories.get(advisory_id) or self.learn(
            self.read(f"/advisories/{advisory_id}")["advisory"])

    def add(self, day: int, deployment_id: str, known: dict, row: dict | None, opened: int) -> None:  # pylint: disable=too-many-arguments,too-many-positional-arguments,too-many-locals
        """One exposure that holds at the end of `day`, open since `opened`; `row` is the
        service's record of it, None when the day's plan opened it."""
        exploited = row["exploited"] if row else (known["exploited_day"] is not None
                                                  and known["exploited_day"] <= day)
        term, name = next((days, text) for least, days, text in TERMS if known["severity"] >= least)
        overdue = day > opened + term
        if row and row["fix_by"] != opened + term:
            self.differ += 1
        level = self.criticality[deployment_id]
        weight = level * known["severity"] * (10 if exploited else 1) * (5 if overdue else 1)
        age = day - opened
        low = day - day % self.band
        names = {
            "day": f"days {low:3d}-{low + self.band - 1:3d}",
            "state": STATES[(bool(exploited), overdue)],
            "fix_by": name,
            "criticality": f"criticality {level}",
            "open since": ("opened that day" if age == 0 else "1-7 days" if age <= 7
                           else "8-30 days" if age <= 30 else "over 30 days"),
            "ecosystem": known["ecosystem"],
        }
        if row is None:
            names["via"] = "opened by that day's own upgrade"
        elif "via" in row:
            names["via"] = ("top-level package" if row["package"] in row["via"]
                            else "required by another package" if row["via"] else "reached from no top-level")
        self.total += weight
        for split, part in names.items():
            cell = self.parts.setdefault(split, {}).setdefault(part, [0, 0])
            cell[0] += weight
            cell[1] += 1

    def finish(self) -> None:
        """Close the day of the last plan: what holds once its upgrades are carried out."""
        if self.plan_day is None:
            return
        day, self.plan_day = self.plan_day, None
        moved = {(u["deployment_id"], u.get("ecosystem", "plain"), u["package"]): u["version"]
                 for u in self.upgrades}
        seen, held, after = set(), {}, None
        while True:
            params = {"limit": 500, **({"after": after} if after else {})}
            page = self.read("/exposures", **params)
            for row in page["exposures"]:
                known = self.advisory(row["advisory_id"])
                seen.add((row["deployment_id"], row["advisory_id"]))
                version = moved.get((row["deployment_id"], known["ecosystem"], row["package"]))
                if version is None or self.inside(known["ecosystem"], version, known["ranges"]):
                    held[(row["deployment_id"], row["advisory_id"])] = row
            if not page["has_more"] or not page["exposures"]:
                break
            after = f"{page['exposures'][-1]['deployment_id']}/{page['exposures'][-1]['advisory_id']}"
        for (deployment_id, ecosystem, package), version in moved.items():
            for advisory_id in self.on_package.get((ecosystem, package), ()):
                known = self.advisories[advisory_id]
                if (deployment_id, advisory_id) not in seen and self.inside(ecosystem, version, known["ranges"]):
                    held[(deployment_id, advisory_id)] = None
        self.began = {pair: self.began.get(pair, day) for pair in held}
        for pair, row in held.items():
            self.add(day, pair[0], self.advisories[pair[1]], row, self.began[pair])
        self.days += 1

    def table(self) -> dict:
        return {"total": self.total, "days": self.days, "recorded_fix_by_differs": self.differ,
                "splits": {split: {part: {"loss": cell[0], "exposure_days": cell[1],
                                          "share": round(cell[0] / self.total, 4) if self.total else 0.0}
                                   for part, cell in sorted(parts.items())}
                           for split, parts in self.parts.items()}}


def show(table: dict, loss: int | None) -> None:
    """Print a breakdown: one line per part with its loss, its share and its exposure-days."""
    if loss is None:
        print(f"  breakdown of the {table['days']} days played before the quarter broke: {table['total']}")
    elif table["total"] == loss:
        print(f"  breakdown: the parts add up to the simulator's loss {loss} over {table['days']} days")
    else:
        print(f"  breakdown: the parts add up to {table['total']}, the simulator's loss is {loss} "
              f"(DIFFERS by {table['total'] - loss})")
    print(f"  exposure-days whose recorded fix_by differs from opening day plus term: "
          f"{table['recorded_fix_by_differs']}")
    for split, parts in table["splits"].items():
        print(f"  by {split}:")
        for part, cell in parts.items():
            print(f"    {part:38s} {cell['loss']:12d}  {cell['share'] * 100:5.1f} %  "
                  f"{cell['exposure_days']:7d} exposure-days")


def play(sim, url: str, seed: int, size: str, stage: int = 1,  # pylint: disable=too-many-arguments,too-many-positional-arguments
         profile: str | None = None, past: str | None = None, band: int = 0) -> dict:
    sizes = {} if size == "default" else (sim.largest(profile) if profile else sim.largest())
    if sizes:
        sizes = {"deployments": sizes["deployments"], "teams": sizes["teams"],
                 "packages": sizes["packages"], "advisories": sizes["advisories"],
                 "days": sizes["days"]}
    if profile:
        sizes["profile"] = profile
    quarter = sim.make_quarter(seed, **sizes)
    service = sim.Http(url)
    entry: dict = {"seed": seed, "size": size}
    if profile:
        entry["profile"] = profile
    started = time.monotonic()
    watch = Breakdown(service, url, band) if band else None
    try:
        world = sim.World(quarter, watch or service, stage)
        world.play()
        if watch:
            watch.finish()
        if past:
            sim.audit(world, days=past)
        else:
            sim.audit(world)
        entry["loss"] = world.result.loss
    except Exception as error:  # pylint: disable=broad-exception-caught
        entry["loss"] = None
        entry["broke"] = f"{type(error).__name__}: {error}"[:400]
        entry["day"] = getattr(locals().get("world"), "day", None)
    entry.update(calls=service.calls, slowest_s=round(service.slowest, 3),
                 wall_s=round(time.monotonic() - started, 1))
    if watch:
        entry["breakdown"] = watch.table()
    service.close()
    return entry


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--url", help="service base URL (default http://127.0.0.1:<port>)")
    ap.add_argument("--port", type=int, default=18431)
    ap.add_argument("--seeds", required=True, help="e.g. 1,2,5-7")
    ap.add_argument("--size", choices=("default", "largest"), default="default")
    ap.add_argument("--start", help="command that starts the service from source")
    ap.add_argument("--cwd", help="folder to run --start in (e.g. stage-1)")
    ap.add_argument("--world", type=int, choices=(1, 2, 3, 4), default=1,
                    help="which stage's world to play: 1, 2, 3 or 4 (world_<n>.py)")
    ap.add_argument("--profile", help="world 3 or 4: standard, shared, staggered (and interrupted on world 4)")
    ap.add_argument("--past", choices=("all",), help="world 3 or 4: read the past on every day")
    ap.add_argument("--json", help="also write the per-seed results to this file")
    ap.add_argument("--breakdown", action="store_true",
                    help="split each quarter's loss (spec stage-1 §11) by day band, state, "
                         "fix-by term, criticality, age, ecosystem and via")
    ap.add_argument("--day-band", type=int, default=15, help="days per band of --breakdown")
    args = ap.parse_args()
    if args.day_band < 1:
        raise SystemExit("--day-band is at least 1")

    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    sys.path.insert(0, str(TEST_DIR))
    import importlib  # pylint: disable=import-outside-toplevel
    sim = importlib.import_module(f"world_{args.world}")
    if args.world < 3 and (args.profile or args.past):
        raise SystemExit("--profile and --past need --world 3 or 4")
    if args.world >= 3 and args.profile is None:
        args.profile = "standard"
    if args.profile and args.profile not in sim.PROFILES:
        raise SystemExit(f"unknown profile {args.profile}; one of {sim.PROFILES}")

    url = args.url or f"http://127.0.0.1:{args.port}"
    proc = None
    if args.start:
        data = tempfile.mkdtemp(prefix="loss-data-")
        cmd = args.start.replace("{port}", str(args.port)).replace("{data}", data)
        env = {**os.environ, "PORT": str(args.port), "DATA_DIR": data}
        log = open(pathlib.Path(data).parent / (pathlib.Path(data).name + ".log"), "wb")  # pylint: disable=consider-using-with
        proc = subprocess.Popen(shlex.split(cmd, posix=os.name != "nt"), env=env,  # pylint: disable=consider-using-with
                                stdout=log, stderr=subprocess.STDOUT, cwd=args.cwd)
        print(f"started pid {proc.pid} on port {args.port}, data {data}", flush=True)
    try:
        if proc:
            wait_healthy(url, 60)
        results = []
        tag = "" if args.world == 1 else f"world {args.world} "
        if args.profile:
            tag += f"{args.profile} "
        for seed in seeds_of(args.seeds):
            entry = play(sim, url, seed, args.size, args.world, args.profile, args.past,
                         args.day_band if args.breakdown else 0)
            results.append(entry)
            if entry["loss"] is None:
                print(f"{tag}seed {seed} [{args.size}] BROKE day {entry.get('day')}: "
                      f"{entry['broke']}  (calls {entry['calls']}, slowest "
                      f"{entry['slowest_s']} s)", flush=True)
            else:
                print(f"{tag}seed {seed} [{args.size}] loss {entry['loss']}  (calls "
                      f"{entry['calls']}, slowest {entry['slowest_s']} s, wall "
                      f"{entry['wall_s']} s)", flush=True)
            if "breakdown" in entry:
                show(entry["breakdown"], entry["loss"])
    finally:
        if proc:
            proc.terminate()
            try:
                proc.wait(10)
            except subprocess.TimeoutExpired:
                proc.kill()
            print(f"stopped pid {proc.pid}", flush=True)
    broken = [r["seed"] for r in results if r["loss"] is None]
    total = sum(r["loss"] for r in results if r["loss"] is not None)
    slowest = max((r["slowest_s"] for r in results), default=0)
    print(f"TOTAL loss {total} over {len(results) - len(broken)} quarters; broken "
          f"{len(broken)} {broken}; slowest answer {slowest} s")
    if args.json:
        pathlib.Path(args.json).write_text(json.dumps(results, indent=1), encoding="utf-8")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
