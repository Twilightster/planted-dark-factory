"""Run the stage 4 acceptance tests against a service started here from source.

    python tests/stage-4/local.py [--src stage-4] [--pattern "test_*.py"] [--limit 240] [--out FILE]

Starts `python -m app` in --src on a free port with a fresh data folder (the environment is
passed on, so PLAN_POLICY picks the policy), runs the tests of this folder against it and
stops the service by its own process handle. Prints the failed tests, the last lines and the
exit code: 0 pass, 1 fail, 2 no /health, 3 time limit. Standard library only.
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
_spec = importlib.util.spec_from_file_location("local_s1", HERE.parent / "stage-1" / "local.py")
s1 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s1)
free_port, start, wait_healthy = s1.free_port, s1.start, s1.wait_healthy


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", default=str(REPO / "stage-4"))
    parser.add_argument("--pattern", default="test_*.py")
    parser.add_argument("--limit", type=float, default=240.0)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    work = tempfile.mkdtemp(prefix="c10-st4-")
    out = args.out or os.path.join(work, "tests.txt")
    port = free_port()
    with open(os.path.join(work, "service.log"), "wb") as log:
        service = start(pathlib.Path(args.src), port, os.path.join(work, "data"), log)
        try:
            if not wait_healthy(port):
                print(f"no /health within 60 s; service log: {work}/service.log")
                return 2
            env = dict(os.environ, BASE_URL=f"http://127.0.0.1:{port}",
                       SERVICE_SRC=str(pathlib.Path(args.src).resolve()))
            with open(out, "wb") as sink:
                try:
                    done = subprocess.run(
                        [sys.executable, "-m", "unittest", "discover", "-s", str(HERE),
                         "-p", args.pattern], env=env, stdout=sink, stderr=subprocess.STDOUT,
                        timeout=args.limit)
                    code = done.returncode
                except subprocess.TimeoutExpired:
                    code = 3
                    sink.write(f"\nTIME LIMIT of {args.limit} s reached\n".encode())
        finally:
            service.kill()
            service.wait(timeout=10)
    lines = pathlib.Path(out).read_text("utf-8", "replace").splitlines()
    heads = [line for line in lines if line.startswith(("FAIL:", "ERROR:"))]
    print("\n".join(heads[:60]))
    print("\n".join(lines[-4:]))
    print(f"exit {code}; full output: {out}")
    return code


if __name__ == "__main__":
    sys.exit(main())
