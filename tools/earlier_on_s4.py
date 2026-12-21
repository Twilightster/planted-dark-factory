"""Run tests/stage-1, -2 or -3 unchanged against stage 4 and say why each failure fails (S4-43).

    python tools/earlier_on_s4.py --tests stage-3 [--src stage-4] [--limit 130] [--keep <folder>]

Two runs of the same, unedited tests against one service started from --src:

  1. straight: every failing test is listed.
  2. through the filter of tools/s1_on_later.py, which here takes out of every answer except
     the export document what the stage-4 text adds to a record while it is null:
     `"amended_day": null` and `"withdrawn_day": null` on an advisory ("The advisory record
     always shows `amended_day` and `withdrawn_day`, `null` until then.") and
     `"accepted_until": null` on an exposure (stage 4, Accepted risk); for the tests of the
     earlier stages also what stages 2 and 3 added, as tools/earlier_on_s3.py does. It changes
     nothing else. A test that fails in run 1 and passes in run 2 fails only on those added
     fields. A test that still fails in run 2 is printed with its assertion: it is another
     difference (a scan up to 14 days late is now accepted), or a test that starts a service
     of its own (the restart tests), which the filter does not stand in front of.

Standard library only. The service gets a free port and a fresh data folder and is stopped
by its own process handle; the filter runs in this process. Exit code 0 when run 2 leaves
nothing but the tests that start their own service.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import re
import socket
import sys
import tempfile
import threading

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
import earlier_on_s3 as s3  # noqa: E402  (its runner, and through it the filter)

base, local = s3.base, s3.local


def null_field(name: str) -> tuple:
    text = name.encode()
    return (re.compile(rb'"' + text + rb'"\s*:\s*null\s*,\s*'),
            re.compile(rb',\s*"' + text + rb'"\s*:\s*null'))


S4 = null_field("amended_day") + null_field("withdrawn_day") + null_field("accepted_until")
FIELDS = {"stage-1": s3.FIELDS["stage-1"] + S4, "stage-2": s3.FIELDS["stage-2"] + S4,
          "stage-3": S4}
OWN_SERVICE = dict(s3.OWN_SERVICE, **{
    "stage-3": {"test_the_past_and_the_requirements_survive_a_hard_kill",
                "test_a_kill_in_the_middle_of_the_timeline"}})


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tests", choices=sorted(FIELDS), default="stage-3")
    parser.add_argument("--src", default=str(REPO / "stage-4"))
    parser.add_argument("--limit", type=float, default=130.0, help="seconds for each of the two runs")
    parser.add_argument("--keep", default=None)
    args = parser.parse_args()
    src = pathlib.Path(args.src).resolve()
    folder = REPO / "tests" / args.tests
    base.FIELD = FIELDS[args.tests]
    work = args.keep or tempfile.mkdtemp(prefix="c10-on-s4-")
    os.makedirs(work, exist_ok=True)
    port = local.free_port()
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(128)
    with open(os.path.join(work, "service.log"), "wb") as log:
        service = local.start(src, port, tempfile.mkdtemp(prefix="c10-on-s4-data-"), log)
        try:
            if not local.wait_healthy(port):
                print(f"no /health within 60 s; service log: {work}/service.log")
                return 2
            threading.Thread(target=base.serve, args=(listener, port), daemon=True).start()
            straight, ran = s3.run_tests(folder, f"http://127.0.0.1:{port}", src,
                                         os.path.join(work, "straight.txt"), args.limit)
            filtered, ran_2 = s3.run_tests(folder, f"http://127.0.0.1:{listener.getsockname()[1]}",
                                           src, os.path.join(work, "filtered.txt"), args.limit)
        finally:
            service.kill()
            service.wait(timeout=10)
            listener.close()
    if straight is None or filtered is None:
        print(f"a run did not end within {args.limit:.0f} s; outputs in {work}")
        return 3
    own_names = OWN_SERVICE[args.tests]
    only_field = sorted(name for name in straight if name not in filtered)
    other = sorted(name for name in filtered if name.split(".")[-1] not in own_names)
    own = sorted(name for name in filtered if name.split(".")[-1] in own_names)
    print(f"tests/{args.tests} on {src.name}: straight: ran {ran}, failed {len(straight)}; "
          f"filtered: ran {ran_2}, failed {len(filtered)}; outputs in {work}")
    print(f"\n{len(only_field)} fail only on the fields stage 4 adds:")
    for name in only_field:
        print("  " + name + "\n      " + straight[name].replace("\n", "\n      ")[:300])
    print(f"\n{len(own)} start their own service (not filtered):")
    for name in own:
        print("  " + name + "\n      " + filtered[name].replace("\n", "\n      "))
    print(f"\n{len(other)} fail for another reason:")
    for name in other:
        print("  " + name + "\n      " + filtered[name].replace("\n", "\n      "))
    return 1 if other else 0


if __name__ == "__main__":
    sys.exit(main())
