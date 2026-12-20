"""Group 9: requests that declare a body and never send it do not hold up the others.

RULES.md row: S1-10 (§2: 1 s per request, 50 in flight), with the ruling A27 in DECISIONS.md:
"The service must keep answering other requests within 1 s while it is stalled; the stalled
request itself may be dropped or answered 4xx, not judged by the 1 s limit."

40 connections stay open with an unfinished request: 20 declare 10,000,000 bytes and send
none, 20 declare 300 bytes and send the first 48. With the 10 requests sent at once beside
them that is the 50 in flight of §2.
"""
import socket
import threading
import time
import urllib.parse

import api
from api import FEED, OPS, Case, exposures, get, release, scan

ONE_SECOND = 1.0
HALF_A_BODY = b'{"package": "libz", "version": "7.7.7", "day": 0'      # 48 bytes, never closed


def stalled(declared, sent=b""):
    """A POST /releases whose headers are complete and whose body never comes."""
    url = urllib.parse.urlsplit(api.BASE_URL)
    sock = socket.create_connection((url.hostname, url.port or 80), timeout=5)
    head = (f"POST /releases HTTP/1.1\r\nHost: {url.hostname}\r\n"
            f"Authorization: Bearer {FEED}\r\nIdempotency-Key: {api.new_key()}\r\n"
            f"Content-Type: application/json\r\nContent-Length: {declared}\r\n\r\n")
    try:
        sock.sendall(head.encode("ascii") + sent)
    except OSError:
        pass                    # the service has already refused it and closed: allowed
    return sock


def answer_so_far(sock):
    """The status the service has sent on a stalled connection, or None: nothing, or closed."""
    sock.settimeout(0.2)
    try:
        data = sock.recv(4096)
    except OSError:
        return None
    if not data.startswith(b"HTTP/1."):
        return None if not data else data[:40]
    return int(data.split(b" ", 2)[1])


class Stalled(Case):
    def timed(self, send, want, what):
        start = time.monotonic()
        got = send()
        took = time.monotonic() - start
        self.assertEqual(got.status, want, f"{what} beside 40 stalled requests -> {got!r}")
        self.assertLess(took, ONE_SECOND, f"{what} beside 40 stalled requests took {took:.2f} s")
        return got

    def test_stalled_bodies_do_not_delay_other_requests(self):          # S1-10
        self.assertEqual(len(HALF_A_BODY), 48)
        socks = []
        try:
            for _ in range(20):
                socks.append(stalled(10_000_000))
                socks.append(stalled(300, HALF_A_BODY))
            time.sleep(0.3)                  # the service has read all forty heads
            # one at a time
            self.timed(lambda: get("/health"), 200, "GET /health")
            self.assertEqual(self.timed(lambda: get("/summary", OPS), 200, "GET /summary").json,
                             {"day": 0, "open_exposures": 0, "overdue": 0, "exploited_open": 0,
                              "risk": 0})
            self.timed(lambda: release("libz", "1.0.0", 0), 201, "POST /releases")
            self.timed(lambda: scan("d1", 0, {"libz": "1.0.0"}), 200, "POST /deployments/d1/scans")
            self.assertEqual(self.timed(lambda: exposures(OPS), 200, "GET /exposures").json,
                             {"exposures": [], "has_more": False})
            # ten at once: with the forty that makes fifty in flight
            seen, gate = [None] * 10, threading.Barrier(10)

            def one(at):
                gate.wait(timeout=10)
                start = time.monotonic()
                try:
                    got = release("libz", f"2.0.{at}", 0)
                    seen[at] = (got.status, time.monotonic() - start, repr(got))
                except OSError as error:
                    seen[at] = (0, time.monotonic() - start, repr(error))

            threads = [threading.Thread(target=one, args=(at,), daemon=True) for at in range(10)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=15)
            for at, got in enumerate(seen):
                self.assertIsNotNone(got, f"release libz 2.0.{at}: no answer within 15 s")
                self.assertEqual(got[0], 201, f"release libz 2.0.{at} -> {got[2]}")
                self.assertLess(got[1], ONE_SECOND, f"release libz 2.0.{at} took {got[1]:.2f} s")
            # still so two seconds later
            time.sleep(2.0)
            self.timed(lambda: get("/health"), 200, "GET /health, two seconds on")
            self.timed(lambda: get("/summary", OPS), 200, "GET /summary, two seconds on")
            # the stalled requests themselves: dropped, unanswered, or refused with a 4xx
            for at, sock in enumerate(socks):
                status = answer_so_far(sock)
                if status is not None:
                    self.assertIsInstance(status, int, f"stalled request {at} got {status!r}")
                    self.assertTrue(400 <= status <= 499,
                                    f"stalled request {at} was answered {status}")
        finally:
            for sock in socks:
                sock.close()
        # and afterwards: nothing came of them, the service goes on
        self.timed(lambda: release("libz", "7.7.7", 0), 201,
                   "POST /releases of libz 7.7.7 (no stalled request released it), afterwards")
        self.assertEqual(self.timed(lambda: get("/summary", OPS), 200, "GET /summary").json,
                         {"day": 0, "open_exposures": 0, "overdue": 0, "exploited_open": 0,
                          "risk": 0})


if __name__ == "__main__":
    import unittest
    unittest.main()
