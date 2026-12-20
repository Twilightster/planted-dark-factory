"""Run tests/stage-1 or tests/stage-2 unchanged against stage 3 and say why each failure fails.

    python tools/earlier_on_s3.py --tests stage-2 [--src stage-3] [--limit 130] [--keep <folder>]

Two runs of the same, unedited tests against one service started from --src:

  1. straight: every failing test is listed.
  2. through the filter of tools/s1_on_later.py, which here takes out of every answer except
     the export document what the stage-3 text adds to a record: `"via": [...]` on an
     exposure ("Every exposure gains `via`") and `"requires": []` on a release record ("The
     release record always shows `requires`, `[]` when there is none."); for tests/stage-1
     also `"ecosystem": "plain"` (stage-2 text, "Every record that names a package carries
     its ecosystem beside it"). It changes nothing else. A test that fails in run 1 and
     passes in run 2 fails only on those added fields. A test that still fails in run 2 is
     printed with its assertion: it is another difference, or a test that starts a service of
     its own (the restart tests), which the filter does not stand in front of.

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
import subprocess
import sys
import tempfile
import threading

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
import s1_on_later as base  # noqa: E402  (the filter, and through it the stage-1 runner)

local = base.local
VIA = (re.compile(rb'"via"\s*:\s*\[[^\]]*\]\s*,\s*'), re.compile(rb',\s*"via"\s*:\s*\[[^\]]*\]'))
REQUIRES = (re.compile(rb'"requires"\s*:\s*\[\s*\]\s*,\s*'), re.compile(rb',\s*"requires"\s*:\s*\[\s*\]'))
FIELDS = {"stage-1": base.FIELD + VIA + REQUIRES, "stage-2": VIA + REQUIRES}
OWN_SERVICE = {"stage-1": {"test_every_record_survives_a_hard_kill"},
               "stage-2": {"test_every_stage_2_record_survives_a_hard_kill",
                           "test_yanks_and_freezes_answered_before_a_kill_in_the_middle"}}


def run_tests(folder: pathlib.Path, base_url: str, src: pathlib.Path, out: str, limit: float):
    """The tests of `folder` as they are; returns {test name: start of its failure}, the count run."""
    env = dict(os.environ, BASE_URL=base_url, SERVICE_SRC=str(src))
    with open(out, "wb") as sink:
        try:
            subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", str(folder), "-p", "test_*.py"],
                           env=env, stdout=sink, stderr=subprocess.STDOUT, timeout=limit)
        except subprocess.TimeoutExpired:
            return None, 0
    text = pathlib.Path(out).read_text("utf-8", "replace")
    failed = {}
    for block in re.split(r"\n={60,}\n", text):
        found = re.match(r"(FAIL|ERROR): (\S+) \((\S+)\)", block)
        if found:
            at = block.find("Error")
            parts = found.group(3).split(".")
            name = f"{parts[0]}.py::{parts[1]}.{found.group(2)}" if len(parts) > 1 else f"{parts[0]}.{found.group(2)}"
            failed.setdefault(name, block[max(0, block.rfind("\n", 0, at)):][:400].strip())
    ran = re.search(r"Ran (\d+) tests", text)
    return failed, int(ran.group(1)) if ran else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tests", choices=sorted(FIELDS), default="stage-2")
    parser.add_argument("--src", default=str(REPO / "stage-3"))
    parser.add_argument("--limit", type=float, default=130.0, help="seconds for each of the two runs")
    parser.add_argument("--keep", default=None)
    args = parser.parse_args()
    src = pathlib.Path(args.src).resolve()
    folder = REPO / "tests" / args.tests
    base.FIELD = FIELDS[args.tests]
    work = args.keep or tempfile.mkdtemp(prefix="c10-on-s3-")
    os.makedirs(work, exist_ok=True)
    port = local.free_port()
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(128)
    with open(os.path.join(work, "service.log"), "wb") as log:
        service = local.start(src, port, tempfile.mkdtemp(prefix="c10-on-s3-data-"), log)
        try:
            if not local.wait_healthy(port):
                print(f"no /health within 60 s; service log: {work}/service.log")
                return 2
            threading.Thread(target=base.serve, args=(listener, port), daemon=True).start()
            straight, ran = run_tests(folder, f"http://127.0.0.1:{port}", src,
                                      os.path.join(work, "straight.txt"), args.limit)
            filtered, ran_2 = run_tests(folder, f"http://127.0.0.1:{listener.getsockname()[1]}", src,
                                        os.path.join(work, "filtered.txt"), args.limit)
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
    print(f"\n{len(only_field)} fail only on the fields stage 3 adds:")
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
