"""Play world_1, world_2 or world_3 quarters against an Exposure service and print the loss per seed and in total.

Run with the kickoff package's Python (it has httpx):
  <kickoff>\\.venv\\Scripts\\python.exe tools/loss.py --url http://127.0.0.1:18431 --seeds 1-3
  ... --world 2                 play stage 2 quarters (world_2.py) instead of stage 1's
  ... --world 3 --profile shared  play stage 3 quarters (world_3.py) of one profile:
        standard, shared or staggered (world_3.PROFILES); --size largest then takes
        world_3.largest(profile). --past all reads the past on every day at the audit
        (default: the simulator's own choice of days).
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


def play(sim, url: str, seed: int, size: str, stage: int = 1,  # pylint: disable=too-many-arguments,too-many-positional-arguments
         profile: str | None = None, past: str | None = None) -> dict:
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
    try:
        world = sim.World(quarter, service, stage)
        world.play()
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
    ap.add_argument("--world", type=int, choices=(1, 2, 3), default=1,
                    help="which stage's world to play: 1, 2 or 3 (world_<n>.py)")
    ap.add_argument("--profile", help="world 3 only: standard, shared or staggered")
    ap.add_argument("--past", choices=("all",), help="world 3 only: read the past on every day")
    ap.add_argument("--json", help="also write the per-seed results to this file")
    args = ap.parse_args()

    sys.path.insert(0, str(TEST_DIR))
    import importlib  # pylint: disable=import-outside-toplevel
    sim = importlib.import_module(f"world_{args.world}")
    if args.world < 3 and (args.profile or args.past):
        raise SystemExit("--profile and --past need --world 3")
    if args.world == 3 and args.profile is None:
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
            entry = play(sim, url, seed, args.size, args.world, args.profile, args.past)
            results.append(entry)
            if entry["loss"] is None:
                print(f"{tag}seed {seed} [{args.size}] BROKE day {entry.get('day')}: "
                      f"{entry['broke']}  (calls {entry['calls']}, slowest "
                      f"{entry['slowest_s']} s)", flush=True)
            else:
                print(f"{tag}seed {seed} [{args.size}] loss {entry['loss']}  (calls "
                      f"{entry['calls']}, slowest {entry['slowest_s']} s, wall "
                      f"{entry['wall_s']} s)", flush=True)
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
