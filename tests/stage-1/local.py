"""Start the stage's service from source on a free port with a fresh data folder, run the
acceptance tests against it, stop the service by its own process handle, print a summary.

    python tests/stage-1/local.py [--src stage-1] [--pattern "test_*.py"] [--limit 240]
                                  [--out <file for the full output>]

Standard library only. The start command is the one RUN.md gives for a run without Docker:
`python -m app` in the stage folder with PORT and DATA_DIR in the environment. The rest of
the environment is passed on (PLAN_POLICY); SERVICE_MODULE names another module to start
instead of `app`, for this run and for the restart tests.
"""
from __future__ import annotations

import argparse
import http.client
import os
import pathlib
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def start(src: pathlib.Path, port: int, data: str, log) -> subprocess.Popen:
    env = dict(os.environ, PORT=str(port), DATA_DIR=data, HOST="127.0.0.1")
    return subprocess.Popen([sys.executable, "-m", os.environ.get("SERVICE_MODULE", "app")], cwd=str(src), env=env,
                            stdout=log, stderr=subprocess.STDOUT)


def wait_healthy(port: int, limit: float = 60.0) -> bool:
    deadline = time.monotonic() + limit
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as got:
                if got.status == 200:
                    return True
        except (OSError, http.client.HTTPException):
            time.sleep(0.2)     # not listening yet; on Windows a connect can even reach itself
    return False


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", default=str(REPO / "stage-1"))
    parser.add_argument("--pattern", default="test_*.py")
    parser.add_argument("--limit", type=float, default=240.0)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    work = tempfile.mkdtemp(prefix="c10-st-")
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
