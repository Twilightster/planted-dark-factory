"""Run tests/stage-1 unchanged against a later stage and say why each failure fails.

    python tools/s1_on_later.py [--src stage-2] [--limit 250] [--keep <folder for the full outputs>]

Two runs of the same, unedited tests/stage-1 against one service started from --src:

  1. straight: every failing test is listed.
  2. through a filter that takes `"ecosystem": "plain"` out of every answer except the export
     document and changes nothing else. A test that fails in run 1 and passes in run 2 fails
     only because "Every record that names a package carries its ecosystem beside it"
     (stage-2 text, Ecosystems). A test that still fails in run 2 is printed with its
     assertion: it is another difference, or a test that starts a service of its own
     (the restart tests), which the filter does not stand in front of.

Standard library only. The service gets a free port and a fresh data folder and is stopped
by its own process handle; the filter runs in this process. Exit code 0 when run 2 leaves
nothing but the tests named in OWN_SERVICE.
"""
from __future__ import annotations

import argparse
import os
import pathlib
import queue
import re
import socket
import subprocess
import sys
import tempfile
import threading

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tests" / "stage-1"))
import local  # noqa: E402  (the stage-1 runner: free_port, start, wait_healthy)

OWN_SERVICE = {"test_every_record_survives_a_hard_kill"}       # starts its own service: not filtered
FIELD = (re.compile(rb'"ecosystem"\s*:\s*"plain"\s*,\s*'), re.compile(rb',\s*"ecosystem"\s*:\s*"plain"'))
HEAD_END = b"\r\n\r\n"


def read_head(sock, rest: bytes):
    """Bytes up to and with the blank line, and what came after them; (None, rest) at the end."""
    while HEAD_END not in rest:
        more = sock.recv(65536)
        if not more:
            return None, rest
        rest += more
    head, _, rest = rest.partition(HEAD_END)
    return head + HEAD_END, rest


def length_of(head: bytes) -> int | None:
    found = re.search(rb"(?im)^content-length:\s*(\d+)\s*$", head)
    return int(found.group(1)) if found else None


def requests_up(client, upstream, asked: queue.Queue):
    """Client to service, byte for byte as it arrives: a stalled body stays stalled."""
    rest = b""
    try:
        while True:
            head, rest = read_head(client, rest)
            if head is None:
                break
            first = head.split(b"\r\n", 1)[0].split(b" ")
            asked.put((first[0], first[1] if len(first) > 1 else b""))
            upstream.sendall(head)
            left = length_of(head) or 0
            while left:
                part, rest = rest[:left], rest[left:]
                if not part:
                    part = client.recv(min(65536, left))
                    if not part:
                        raise ConnectionError
                upstream.sendall(part)
                left -= len(part)
    except OSError:
        pass
    finally:
        try:
            upstream.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def answers_down(client, upstream, asked: queue.Queue):
    """Service to client, each answer whole, with the one field taken out of its body."""
    rest = b""
    try:
        while True:
            head, rest = read_head(upstream, rest)
            if head is None:
                break
            status = int(head.split(b" ", 2)[1])
            if 100 <= status < 200:
                client.sendall(head)
                continue
            try:
                method, path = asked.get(timeout=5)
            except queue.Empty:
                method, path = b"", b""
            size = length_of(head)
            if method == b"HEAD" or status in (204, 304):
                client.sendall(head)
                continue
            if size is None:                                   # delimited by the close
                while True:
                    more = upstream.recv(65536)
                    if not more:
                        break
                    rest += more
                body, rest = rest, b""
            else:
                while len(rest) < size:
                    more = upstream.recv(65536)
                    if not more:
                        break
                    rest += more
                body, rest = rest[:size], rest[size:]
            if not path.startswith(b"/_test/export"):
                for pattern in FIELD:
                    body = pattern.sub(b"", body)
            if size is not None:
                head = re.sub(rb"(?im)^(content-length:\s*)\d+", lambda m: m.group(1) + str(len(body)).encode(), head)
            client.sendall(head + body)
    except (OSError, ValueError, IndexError):
        pass
    finally:
        for sock in (client, upstream):
            try:
                sock.close()
            except OSError:
                pass


def serve(listener, port: int):
    while True:
        try:
            client, _ = listener.accept()
        except OSError:
            return
        try:
            upstream = socket.create_connection(("127.0.0.1", port), timeout=30)
        except OSError:
            client.close()
            continue
        client.settimeout(60)
        upstream.settimeout(60)
        asked: queue.Queue = queue.Queue()
        threading.Thread(target=requests_up, args=(client, upstream, asked), daemon=True).start()
        threading.Thread(target=answers_down, args=(client, upstream, asked), daemon=True).start()


def run_tests(base_url: str, src: pathlib.Path, out: str, limit: float):
    """The stage-1 tests as they are; returns {test name: first lines of its failure}, the count run."""
    env = dict(os.environ, BASE_URL=base_url, SERVICE_SRC=str(src))
    with open(out, "wb") as sink:
        try:
            subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", str(REPO / "tests" / "stage-1"),
                            "-p", "test_*.py"], env=env, stdout=sink, stderr=subprocess.STDOUT, timeout=limit)
        except subprocess.TimeoutExpired:
            return None, 0
    text = pathlib.Path(out).read_text("utf-8", "replace")
    failed = {}
    for block in re.split(r"\n={60,}\n", text):
        found = re.match(r"(FAIL|ERROR): (\S+) \((\S+)\)", block)
        if found:
            at = block.find("Error")
            failed[f"{found.group(3).split('.')[0]}.{found.group(2)}"] = block[max(0, block.rfind("\n", 0, at)):][:400].strip()
    ran = re.search(r"Ran (\d+) tests", text)
    return failed, int(ran.group(1)) if ran else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", default=str(REPO / "stage-2"))
    parser.add_argument("--limit", type=float, default=250.0)
    parser.add_argument("--keep", default=None)
    args = parser.parse_args()
    src = pathlib.Path(args.src).resolve()
    work = args.keep or tempfile.mkdtemp(prefix="c10-s1on-")
    os.makedirs(work, exist_ok=True)
    port = local.free_port()
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(128)
    with open(os.path.join(work, "service.log"), "wb") as log:
        service = local.start(src, port, tempfile.mkdtemp(prefix="c10-s1on-data-"), log)
        try:
            if not local.wait_healthy(port):
                print(f"no /health within 60 s; service log: {work}/service.log")
                return 2
            threading.Thread(target=serve, args=(listener, port), daemon=True).start()
            straight, ran = run_tests(f"http://127.0.0.1:{port}", src, os.path.join(work, "straight.txt"), args.limit)
            filtered, ran_2 = run_tests(f"http://127.0.0.1:{listener.getsockname()[1]}", src,
                                        os.path.join(work, "filtered.txt"), args.limit)
        finally:
            service.kill()
            service.wait(timeout=10)
            listener.close()
    if straight is None or filtered is None:
        print(f"a run did not end within {args.limit:.0f} s; outputs in {work}")
        return 3
    only_field = sorted(name for name in straight if name not in filtered)
    other = sorted(name for name in filtered if name.split(".")[-1] not in OWN_SERVICE)
    own = sorted(name for name in filtered if name.split(".")[-1] in OWN_SERVICE)
    print(f"straight: ran {ran}, failed {len(straight)}; filtered: ran {ran_2}, failed {len(filtered)}; outputs in {work}")
    print(f"\n{len(only_field)} fail only on the added ecosystem field:")
    for name in only_field:
        print("  " + name)
    print(f"\n{len(own)} start their own service (not filtered):")
    for name in own:
        print("  " + name + "\n      " + filtered[name].replace("\n", "\n      "))
    print(f"\n{len(other)} fail for another reason:")
    for name in other:
        print("  " + name + "\n      " + filtered[name].replace("\n", "\n      "))
    return 1 if other else 0


if __name__ == "__main__":
    sys.exit(main())
