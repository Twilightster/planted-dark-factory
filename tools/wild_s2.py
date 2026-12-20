"""The stage-2 reference model behind HTTP, with a plan policy that is lawful and as unlike the
starting policy as it can find. An audit tool for the tests, not a product:

    python tools/wild_s2.py --port 8123 [--seconds 200] [--seed 0]

A test that pins a plan's exact upgrades more tightly than rules 3 and 4 fails against it.
Each plan is the one of several hundred seeded random plans that `Model.judge` finds lawful
(rules 3 and 4, slots as in "Plans", yanks, freezes, the release as released) and that differs
most from the plan of "A starting policy"; the starting plan itself when no other is lawful.
No dashboard, no export or import, nothing kept on disk. Standard library only; stops by itself
after --seconds.
"""
from __future__ import annotations

import argparse
import http.server
import json
import pathlib
import random
import sys
import threading

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from model_s2 import Model, vkey  # noqa: E402


class Wild(Model):
    def baseline(self, day, slots):
        start = super().baseline(day, slots)
        options = []
        for deployment_id, record in sorted(self.deployments.items()):
            if day % 7 not in record["windows"] or self.frozen(deployment_id, day):
                continue
            for package, runs in sorted(record["packages"].items()):
                newer = [text for key, text in sorted(self.releases.get(package, {}).items())
                         if key > vkey(package[0], runs) and package + (key,) not in self.yanked]
                if newer:
                    options.append((deployment_id, package, newer))
        if not options:
            return start

        def far(plan):
            one = {json.dumps(u, sort_keys=True) for u in plan}
            other = {json.dumps(u, sort_keys=True) for u in start}
            return 3 * len(other - one) + len(one - other)

        rnd, best, score = random.Random(SEED * 100003 + day * 1009 + slots), start, 0
        for _ in range(400):
            order, plan = options[:], []
            rnd.shuffle(order)
            keep = rnd.choice((0.3, 0.6, 1.0))
            for deployment_id, package, newer in order:
                if rnd.random() > keep:
                    continue
                upgrade = {"deployment_id": deployment_id, "ecosystem": package[0],
                           "package": package[1], "version": rnd.choice(newer)}
                if self.slots_of(plan + [upgrade]) <= slots:
                    plan.append(upgrade)
            if far(plan) > score and not self.judge(
                    {"plan": {"day": day, "slots": slots, "upgrades": plan}}, day, slots):
                best, score = plan, far(plan)
        return best


MODEL, LOCK, SEED = Wild(), threading.Lock(), 0


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def answer(self):
        size = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(size) if size else None
        auth = self.headers.get("Authorization") or ""
        token = auth[7:] if auth.startswith("Bearer ") else None
        with LOCK:
            status, body = MODEL.handle(self.command, self.path, token,
                                        self.headers.get("Idempotency-Key"), raw)
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        if body is not None:
            self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = answer

    def log_message(self, *args):
        pass


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--seconds", type=float, default=200.0)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    global SEED
    SEED = args.seed
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    server.daemon_threads = True
    threading.Timer(args.seconds, server.shutdown).start()
    server.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
