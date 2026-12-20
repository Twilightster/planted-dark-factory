"""Play seeded random sequences of calls against the reference model (tools/model_s1.py) and a
running Exposure service, and print every difference with its seed, its step and a short
sequence of calls that shows it.

    python tools/drive_s1.py --url http://127.0.0.1:<port> --seed 1 --sequences 20
    python tools/drive_s1.py --src stage-1 --seed 1 --sequences 20
        starts the service itself from source (`python -m app` in --src) on a free port with a
        fresh data folder and PLAN_POLICY=<--policy>, restarts it in the middle of sequences
        (a hard kill), and stops it by its own process handle at the end.
        --module <name> starts `python -m <name>` instead of `python -m app`.

  --policy baseline   (default) plans must equal the model's §14 plan (upgrades as a set)
  --policy <other>    plans are only checked against rules 3 and 4 of §1
  --policy unset      the same, and the service is started without PLAN_POLICY (its default)
  --steps N           calls per sequence (default 120);  --limit S  stop after S seconds (240)

Sequence k uses seed + k. The calls: resets, releases, advisories, exploited, scans, changes,
tokens, plans, GETs, retries with the same key, a key with another body or path, stale days,
bad bodies, wrong callers, export/import, and requests in parallel. Each status and body is
compared; a refusal is compared by its code. Standard library only; written by the Spec
Tester from the spec text; it never reads or runs product code other than starting it.
Exit status: 0 no difference, 1 differences, 3 time limit reached.
"""
from __future__ import annotations

import argparse
import collections
import errno
import http.client
import json
import os
import pathlib
import random
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from model_s1 import Model  # noqa: E402

PACKAGES = ["libz", "ssl", "kern-el", "a9"]
VERSIONS = ["0.9.9", "1.0.0", "1.0.1", "1.2.0", "1.2.10", "1.9.0", "1.10.0", "2.0.0", "3.0.0",
            "10.0.0"]
BAD_VERSIONS = ["1.0", "1.0.0.0", "01.0.0", "1.0.0-rc1", "v1.0.0", "1..0", "", "1.0.1234567890",
                1, None]
BAD_NAMES = ["LibZ", "-a", "a" * 65, "", "lib_z", 7]
ADVISORIES = [f"A{n}" for n in range(1, 10)]
TALLY = collections.Counter()     # what the model answered, to show what a run exercised


# ---- the service --------------------------------------------------------------------------
class Service:
    def __init__(self, url):
        split = urllib.parse.urlsplit(url)
        self.host, self.port = split.hostname, split.port or 80

    def send(self, method, path, token=None, key=None, raw=None, limit=5.0):
        """Returns (status, body bytes); (0, why) when no answer came within the limit."""
        headers = {}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        if key is not None:
            headers["Idempotency-Key"] = key
        if raw is not None:
            headers["Content-Type"] = "application/json"
        elif method == "POST":
            raw = b""
        wait = time.monotonic() + 20
        while True:      # this side can run out of client ports on a busy Windows machine
            conn = http.client.HTTPConnection(self.host, self.port, timeout=limit)
            try:
                conn.connect()
                break
            except OSError as error:
                conn.close()
                ours = getattr(error, "winerror", None) == 10048 or error.errno == errno.EADDRINUSE
                if not ours or time.monotonic() > wait:
                    return 0, f"no connection: {error!r}".encode()
                time.sleep(0.25)
        try:
            conn.request(method, path, body=raw, headers=headers)
            got = conn.getresponse()
            return got.status, got.read()
        except (OSError, http.client.HTTPException) as error:
            return 0, f"no answer within {limit} s: {error!r}".encode()
        finally:
            conn.close()


class Owned:
    """A service this driver started itself: free port, fresh data folder, own process."""

    def __init__(self, src, policy, module="app"):
        self.src, self.policy, self.module = str(pathlib.Path(src).resolve()), policy, module
        self.work = tempfile.mkdtemp(prefix="c10-drive-")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"
        self.process = None
        self.start()

    def start(self):
        env = dict(os.environ, PORT=str(self.port), HOST="127.0.0.1", PLAN_POLICY=self.policy,
                   DATA_DIR=os.path.join(self.work, "data"))
        if self.policy == "unset":
            del env["PLAN_POLICY"]          # the service's own default policy
        log = open(os.path.join(self.work, "service.log"), "ab")
        self.process = subprocess.Popen([sys.executable, "-m", self.module], cwd=self.src, env=env,
                                        stdout=log, stderr=subprocess.STDOUT)
        log.close()
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if Service(self.url).send("GET", "/health", limit=2)[0] == 200:
                return
            time.sleep(0.1)
        self.kill()
        raise SystemExit(f"no /health within 60 s; log: {self.work}/service.log")

    def kill(self):
        if self.process is not None:
            self.process.kill()
            self.process.wait(timeout=10)
            self.process = None

    def restart(self):
        self.kill()
        self.start()


# ---- one run of a sequence: the model, the service, and what the driver remembers ------------
def text(raw, most=300):
    shown = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else json.dumps(raw)
    return shown if len(shown) <= most else shown[:most] + " ..."


def show(step):
    if step["kind"] == "batch":
        return f"{len(step['calls'])} in parallel: " + show(step["calls"][0]) + " ..."
    if step["kind"] != "call":
        return step["kind"]
    key = "" if step["key"] is None else f" key={text(step['key'].encode(), 24)}"
    body = "" if step["raw"] is None else " " + text(step["raw"], 400)
    return f"{step['method']} {step['path']} as {step['as']} token={step['token']!r}{key}{body}"


def parsed(raw):
    try:
        return json.loads(raw.decode("utf-8")) if raw else None
    except (ValueError, UnicodeDecodeError):
        return "not JSON: " + text(raw, 120)


def canon(status, body, exact_plans):
    """What is compared: a refusal by its code, a baseline plan with its upgrades as a set."""
    if isinstance(body, dict) and set(body) == {"error"} and isinstance(body["error"], dict):
        return status, {"error": body["error"].get("code")}
    if exact_plans and isinstance(body, dict) and isinstance(body.get("plan"), dict) \
            and isinstance(body["plan"].get("upgrades"), list):
        body = {"plan": dict(body["plan"], upgrades=sorted(
            body["plan"]["upgrades"], key=lambda u: json.dumps(u, sort_keys=True)))}
    return status, body


class Run:
    def __init__(self, service, exact, owned=None):
        self.model, self.service, self.exact, self.owned = Model(), service, exact, owned
        self.first = {}        # (caller, key) -> the service's first (status, body bytes)
        self.saved = None      # (the service's export, the model's)

    def play(self, step):
        """Plays one step on both sides; returns the differences as lines (none: the same)."""
        return getattr(self, "play_" + step["kind"])(step)

    def play_call(self, step):
        model, slow = self.model, step["path"].startswith("/_test/")
        caller = model.tokens.get(step["token"]) if isinstance(step["token"], str) else None
        where = (repr(caller), step["key"])
        m_status, m_body = model.handle(step["method"], step["path"], step["token"], step["key"],
                                        step["raw"])
        s_status, s_raw = self.service.send(step["method"], step["path"], step["token"],
                                            step["key"], step["raw"], 10.0 if slow else 5.0)
        s_body, out = parsed(s_raw), []
        code = m_body["error"]["code"] if isinstance(m_body, dict) and "error" in m_body else ""
        TALLY[f"{m_status} {code}".strip() + (" (repeat)" if model.repeated else "")] += 1
        if m_status == 201 and step["path"] == "/plans" and m_body["plan"]["upgrades"]:
            TALLY["plans with upgrades"] += 1
        if m_status == 200 and step["path"] == "/summary":
            TALLY["summaries with overdue exposures"] += m_body["overdue"] > 0
            TALLY["summaries with exploited exposures"] += m_body["exploited_open"] > 0
            TALLY["summaries with open exposures"] += m_body["open_exposures"] > 0
        if step["path"] == "/health":
            m_body = s_body
        is_plan = step["path"] == "/plans" and m_status == 201
        if is_plan and not self.exact:
            if s_status != 201:
                out.append(f"model {m_status}, service {s_status} {text(s_raw)}")
            elif not model.repeated:
                asked = json.loads(step["raw"])
                out += model.judge(s_body, asked["day"], asked["slots"])
        elif canon(m_status, m_body, self.exact) != canon(s_status, s_body, self.exact):
            out.append(f"model   {m_status} {text(m_body)}")
            out.append(f"service {s_status} {text(s_raw)}")
        elif isinstance(m_body, dict) and "error" in m_body and not (
                isinstance(s_body["error"].get("message"), str) and set(s_body["error"]) == {"code", "message"}):
            out.append(f"the refusal is not {{error: {{code, message}}}}: {text(s_raw)}")
        if step["path"] == "/_test/reset" and m_status == 204:
            self.first = {}        # a reset forgets every key
        if model.repeated:
            if where in self.first and self.first[where] != (s_status, s_raw):
                out.append(f"a repeat must return the first response again; first "
                           f"{self.first[where][0]} {text(self.first[where][1])}, now "
                           f"{s_status} {text(s_raw)}")
        elif where in model.keys:
            self.first.setdefault(where, (s_status, s_raw))
        return out

    def play_batch(self, step):
        """Requests in flight together whose answers do not depend on their order."""
        calls, got = step["calls"], [None] * len(step["calls"])
        gate = threading.Barrier(len(calls))

        def one(at, call):
            gate.wait(timeout=20)
            got[at] = self.service.send(call["method"], call["path"], call["token"], call["key"],
                                        call["raw"])

        threads = [threading.Thread(target=one, args=(at, call), daemon=True)
                   for at, call in enumerate(calls)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        want, have = [], []
        for call, answer in zip(calls, got):
            status, body = self.model.handle(call["method"], call["path"], call["token"],
                                             call["key"], call["raw"])
            TALLY["in parallel"] += 1
            want.append(json.dumps(canon(status, body, self.exact), sort_keys=True))
            answer = answer or (0, b"no answer")
            have.append(json.dumps(canon(answer[0], parsed(answer[1]), self.exact), sort_keys=True))
            caller = self.model.tokens.get(call["token"])
            self.first.setdefault((repr(caller), call["key"]), answer)
        if sorted(want) != sorted(have):
            return ["in parallel, the answers as a set differ",
                    "model   " + text(sorted(set(want)), 600),
                    "service " + text(sorted(set(have)), 600)]
        return []

    def play_export(self, step):
        status, raw = self.service.send("GET", "/_test/export")
        if status != 200:
            return [f"GET /_test/export: service {status} {text(raw)}"]
        self.saved = (raw, self.model.export())
        return []

    def play_import(self, step):
        if self.saved is None:
            return []
        status, raw = self.service.send("POST", "/_test/import", raw=self.saved[0], limit=10.0)
        self.model.restore(self.saved[1])
        self.first = {where: answer for where, answer in self.first.items()
                      if where in self.model.keys}
        return [] if status == 204 else [f"POST /_test/import of its own export: service {status} "
                                         f"{text(raw)}, wanted 204"]

    def play_foreign(self, step):
        status, raw = self.service.send("POST", "/_test/import", raw=step["raw"], limit=10.0)
        body = parsed(raw)
        if status == 422 and isinstance(body, dict) and isinstance(body.get("error"), dict) \
                and body["error"].get("code") == "validation_failed":
            return []
        return [f"import of a document the service did not produce: service {status} {text(raw)}, "
                f"wanted 422 validation_failed"]

    def play_restart(self, step):
        if self.owned is not None:
            self.owned.restart()
        return []


# ---- making the calls -----------------------------------------------------------------------
class Maker:
    def __init__(self, seed, exact, owned):
        self.rng, self.exact, self.owned = random.Random(seed), exact, owned
        self.count, self.keyed = 0, []
        self.queue, self.ties = [], 0      # calls already decided on; ties built so far

    def pick(self, items):
        return self.rng.choice(list(items))

    def chance(self, share):
        return self.rng.random() < share

    def fleet(self):
        rng = self.rng
        teams = [f"t{n}" for n in range(1, rng.randint(2, 4) + 1)]
        body = {"teams": [{"team_id": t, "token": f"tok-{t}"} for t in teams],
                "deployments": [{"deployment_id": f"d{n}", "team_id": rng.choice(teams),
                                 "criticality": rng.randint(1, 5),
                                 "windows": rng.sample(range(7), rng.randint(1, 5))}
                                for n in range(1, rng.randint(3, 7) + 1)],
                "feed_token": "feed-0", "scanner_token": "scan-0", "ops_token": "ops-0"}
        return body

    def reset(self, spoiled=False):
        body = self.fleet()
        if spoiled:
            where = self.pick(["token", "team", "criticality", "windows", "extra", "id", "list"])
            first = body["deployments"][0]
            if where == "token":
                body["feed_token"] = body["teams"][0]["token"]
            elif where == "team":
                first["team_id"] = "ghost"
            elif where == "criticality":
                first["criticality"] = self.pick([0, 6, "3", 2.0, None, True])
            elif where == "windows":
                first["windows"] = self.pick([[], [7], [1, 1], [-1], "0", [0, "1"]])
            elif where == "extra":
                self.pick([body, first, body["teams"][0]])["note"] = "x"
            elif where == "id":
                first["deployment_id"] = self.pick(["", "d 1", "d/1", body["deployments"][-1]
                                                    ["deployment_id"] if len(body["deployments"]) > 1 else ""])
            else:
                body[self.pick(["teams", "deployments"])] = {}
        return {"kind": "call", "method": "POST", "path": "/_test/reset", "token": None,
                "key": None, "raw": json.dumps(body).encode(), "as": "nobody"}

    # callers and tokens
    def token_of(self, model, caller):
        for token, who in model.tokens.items():
            if who == caller:
                return token
        return None

    def team(self, model):
        return ("team", self.pick(sorted(model.teams))) if model.teams else "ops"

    def day(self, model):
        if model.exposures and self.chance(0.12):     # onto a deadline, or the day after it
            target = model.exposures[self.pick(sorted(model.exposures))]["fix_by"]                 + self.pick([0, 0, 1])
            if target >= model.day:
                return target
        roll = self.rng.random()
        if roll < 0.55:
            return model.day
        if roll < 0.82:
            return model.day + self.rng.randint(1, 3)
        if roll < 0.86:
            return model.day + self.pick([7, 8, 30, 31, 90])
        if roll < 0.95:
            return max(0, model.day - self.rng.randint(1, 3))
        return self.pick([-1, "3", None, True, 2.5, 3.0])

    def call(self, model, method, path, caller, body=None, plain=False):
        self.count += 1
        token, name = self.token_of(model, caller), caller if isinstance(caller, str) else caller[1]
        if not plain and self.chance(0.08):
            old = sorted(model.used_tokens - set(model.tokens))
            token = self.pick([None, "nope"] + sorted(model.tokens) + old[:3])
            name = f"{name} (with another token)"
        key = None
        if method == "POST":
            key = f"k{self.count}"
            if not plain and self.chance(0.08):
                key = self.pick([None, "", "x" * 201, f"k{self.count}".ljust(200, "z")])
            if not plain and isinstance(body, dict) and self.chance(0.08):
                body = self.spoil(dict(body))
        raw = None if body is None else json.dumps(body).encode()
        step = {"kind": "call", "method": method, "path": path, "token": token, "key": key,
                "raw": raw, "as": name, "caller": caller}
        if key is not None and token is not None:
            self.keyed.append(step)
        return step

    def spoil(self, body):
        how = self.pick(["drop", "extra", "type"]) if body else "extra"
        if how == "drop":
            del body[self.pick(sorted(body))]
        elif how == "extra":
            body["note"] = 1
        else:
            body[self.pick(sorted(body))] = self.pick([None, "x", [], {}, True, -1, 1.5])
        return body

    # one call of each kind
    def release(self, model):
        package = self.pick(BAD_NAMES) if self.chance(0.05) else self.pick(PACKAGES)
        version = self.pick(BAD_VERSIONS) if self.chance(0.07) else self.pick(VERSIONS)
        return self.call(model, "POST", "/releases", "feed",
                         {"package": package, "version": version, "day": self.day(model)})

    def ranges(self):
        made = []
        for _ in range(self.pick([1, 1, 1, 2, 2, 3])):
            low = None if self.chance(0.3) else self.pick(VERSIONS)
            high = None if self.chance(0.2) else self.pick(VERSIONS)
            if low is not None and high is not None and not self.chance(0.06):
                low, high = sorted((low, high), key=lambda v: tuple(int(p) for p in v.split(".")))
                if low == high:
                    low = None
            made.append({"introduced": low, "fixed": high})
        if self.chance(0.06):
            made = self.pick([[], made * 11, [{"introduced": None}], "1.0.0",
                              [dict(made[0], last_affected="1.0.0")],
                              [{"introduced": "1.0", "fixed": None}]])
        return made

    def advisory(self, model):
        body = {"advisory_id": self.pick(ADVISORIES), "package": self.pick(PACKAGES),
                "ranges": self.ranges(),
                "severity": self.pick([0, 39, 40, 69, 70, 89, 90, 100, self.rng.randint(0, 100)]),
                "likelihood": self.pick([0, 120, 1000]), "day": self.day(model)}
        if self.chance(0.05):
            body[self.pick(["severity", "likelihood"])] = self.pick([-1, 101, 1001, "7", 7.0])
            if body["likelihood"] == 101:
                body["likelihood"] = 1001
        return self.call(model, "POST", "/advisories", "feed", body)

    def plain_advisory(self, model):
        """An advisory many scans will meet: every version below a late fix, few severities."""
        body = {"advisory_id": self.pick(ADVISORIES), "package": self.pick(PACKAGES),
                "ranges": [{"introduced": None, "fixed": self.pick(VERSIONS[5:])}],
                "severity": self.pick([40, 70, 70, 90]), "likelihood": 120, "day": model.day}
        return self.call(model, "POST", "/advisories", "feed", body, plain=True)

    def tie(self, model):
        """Two exposures of equal weight, on two deployments and two advisories whose ids
        sort the opposite way, then a plan with one slot: §14 ranks by weight, "then
        deployment_id, then advisory_id", so the lower deployment_id gets the slot. Eleven
        calls: this one now, the rest queued."""
        known = sorted(model.deployments)
        if len(known) < 2:
            return self.read(model)
        low, high = sorted(self.rng.sample(known, 2))
        one, two = self.rng.sample(PACKAGES, 2)
        self.ties += 1
        number, level = self.ties, {"criticality": self.pick([1, 3, 5]), "windows": list(range(7))}
        severity = self.pick([40, 70, 100])

        def free_day(m):
            day = m.day
            while day in m.plans:
                day += 1
            return day

        def advisory(advisory_id, package):
            return lambda m: self.call(m, "POST", "/advisories", "feed", {
                "advisory_id": advisory_id, "package": package, "severity": severity,
                "ranges": [{"introduced": None, "fixed": "3.0.0"}], "likelihood": 120,
                "day": m.day}, plain=True)

        def scan(deployment_id, package):
            return lambda m: self.call(m, "POST", f"/deployments/{deployment_id}/scans", "scanner", {
                "day": m.day, "packages": [{"package": package, "version": "1.0.0"}]}, plain=True)

        calls = [lambda m, d=d: self.call(m, "POST", f"/deployments/{d}/changes", "ops",
                                          dict(level, day=m.day), plain=True) for d in (low, high)]
        calls += [lambda m, p=p, v=v: self.call(m, "POST", "/releases", "feed",
                                                {"package": p, "version": v, "day": m.day}, plain=True)
                  for p in (one, two) for v in ("1.0.0", "3.0.0")]
        # the lower deployment meets the advisory with the higher id
        calls += [advisory(f"Tb{number}", one), advisory(f"Ta{number}", two),
                  scan(low, one), scan(high, two),
                  lambda m: self.call(m, "POST", "/plans", "ops", {"day": free_day(m), "slots": 1},
                                      plain=True)]
        self.queue = calls[1:]
        return calls[0](model)

    def exploited(self, model):
        known = sorted(model.advisories) or ["A1"]
        advisory_id = "ZZ" if self.chance(0.1) else self.pick(known)
        return self.call(model, "POST", f"/advisories/{advisory_id}/exploited", "feed",
                         {"day": self.day(model)})

    def deployment_id(self, model, unknown=0.07):
        if self.chance(unknown) or not model.deployments:
            return "nope"
        return self.pick(sorted(model.deployments))

    def scan(self, model, deployment_id=None, day=None):
        entries = []
        for package in self.rng.sample(PACKAGES, self.rng.randint(0, len(PACKAGES))):
            released = sorted(model.releases.get(package, ()))
            version = self.pick(released) if released and not self.chance(0.12) else self.pick(VERSIONS)
            entries.append({"package": package, "version": version})
        if entries and self.chance(0.04):
            entries.append(dict(entries[0]))
        if entries and self.chance(0.04):
            entries[0] = self.pick([dict(entries[0], note=1), {"package": entries[0]["package"]},
                                    dict(entries[0], version=self.pick(BAD_VERSIONS))])
        return self.call(model, "POST",
                         f"/deployments/{deployment_id or self.deployment_id(model)}/scans",
                         "scanner", {"day": self.day(model) if day is None else day,
                                     "packages": entries}, plain=day is not None)

    def change(self, model):
        body = {"day": self.day(model)}
        if self.chance(0.6):
            body["criticality"] = self.pick([1, 2, 3, 4, 5, 5, 0, 6]) if self.chance(0.3) \
                else self.rng.randint(1, 5)
        if self.chance(0.6):
            body["windows"] = self.pick([[], [7], [1, 1], [0, 1, 2, 3, 4, 5, 6]]) if self.chance(0.1) \
                else self.rng.sample(range(7), self.rng.randint(1, 4))
        return self.call(model, "POST", f"/deployments/{self.deployment_id(model)}/changes", "ops",
                         body)

    def tokens(self, model):
        body = {"token": self.pick(sorted(model.used_tokens)) if self.chance(0.2) and model.used_tokens
                else f"new-{self.count + 1}", "day": self.day(model)}
        roll = self.rng.random()
        if roll < 0.55:
            body["team_id"] = "ghost" if self.chance(0.1) or not model.teams \
                else self.pick(sorted(model.teams))
        elif roll < 0.9:
            body["role"] = self.pick(["feed", "scanner"])
        elif roll < 0.95:
            body["role"] = self.pick(["ops", "team", 1])
        elif roll < 0.98:
            body.update(role="feed", team_id="t1")
        return self.call(model, "POST", "/tokens", "ops", body)

    def plan(self, model):
        slots = self.pick([-1, 1001, "2", 2.0, None]) if self.chance(0.06) \
            else self.pick([0, 1, 1, 1, 2, 2, 3, 5, 1000])
        return self.call(model, "POST", "/plans", "ops", {"day": self.day(model), "slots": slots})

    def read(self, model):
        roll = self.rng.random()
        reader = "ops" if self.chance(0.5) else self.team(model)
        if roll < 0.2:
            return self.call(model, "GET", f"/deployments/{self.deployment_id(model)}", reader)
        if roll < 0.3:
            known = sorted(model.advisories) or ["A1"]
            return self.call(model, "GET", f"/advisories/{self.pick(known + ['ZZ'])}", "ops")
        if roll < 0.5:
            return self.call(model, "GET", "/summary", "ops")
        if roll < 0.53:
            return self.call(model, "GET", "/health", "ops")
        query, spoiled = {}, False
        if self.chance(0.5):
            if self.chance(0.15):
                query["limit"], spoiled = self.pick(["0", "501", "x", "", "-1", "1.5"]), True
            else:
                query["limit"] = self.pick([1, 1, 2, 3, 100, 500])
        if self.chance(0.4):
            if self.chance(0.15):
                query["after"], spoiled = self.pick(["d1", "d1/A1/x", "/A1", "d1/", "", "d 1/A1"]), True
            elif model.exposures and self.chance(0.6):
                query["after"] = "/".join(self.pick(sorted(model.exposures)))
            else:
                query["after"] = f"{self.deployment_id(model, 0.2)}/{self.pick(ADVISORIES + ['0', 'zz'])}"
        if not spoiled and self.chance(0.3):
            query["deployment_id"] = self.deployment_id(model)
        path = "/exposures" + ("?" + urllib.parse.urlencode(query) if query else "")
        return self.call(model, "GET", path, reader)

    def retry(self, model):
        """An earlier request again: the same caller, key and body (sometimes written another
        way), or its key with another body or on another path."""
        if not self.keyed:
            return self.release(model)
        first = self.pick(self.keyed[-40:])
        token = self.token_of(model, first["caller"]) or first["token"]
        step = dict(first, token=token)
        roll = self.rng.random()
        try:
            body = json.loads(first["raw"])
        except (TypeError, ValueError):
            body = None
        if roll < 0.2 and isinstance(body, dict):
            step["raw"] = json.dumps(dict(reversed(list(body.items()))), indent=1).encode()
        elif roll < 0.35 and isinstance(body, dict) and type(body.get("day")) is int:
            step["raw"] = json.dumps(dict(body, day=body["day"] + 1)).encode()
        elif roll < 0.45:
            other = {"feed": self.release, "scanner": self.scan, "ops": self.plan}.get(
                first["caller"], self.plan)(model)
            step = dict(other, key=first["key"], token=token if other["token"] is not None else None)
        return step

    def batch(self, model, how=None):
        """Requests in flight whose answers do not depend on their order."""
        how = how or self.pick(["releases", "same key", "same release", "plans", "scans"])
        day, calls = model.day, []
        many, before = self.rng.randint(4, 12) if how != "releases" else self.rng.randint(8, 20), len(self.keyed)

        def plain(method, path, caller, body, key=None):
            call = self.call(model, method, path, caller, body, plain=True)
            return dict(call, key=key or call["key"])

        if how == "releases":
            for package, version in self.rng.sample(
                    [(p, v) for p in PACKAGES for v in VERSIONS], many):
                calls.append(plain("POST", "/releases", "feed",
                                   {"package": package, "version": version, "day": day}))
        elif how == "same key" or (how == "plans" and not self.exact):
            body = {"package": self.pick(PACKAGES), "version": self.pick(VERSIONS), "day": day}
            key = f"same-{self.count}"
            calls = [plain("POST", "/releases", "feed", body, key) for _ in range(many)]
        elif how == "same release":
            body = {"package": self.pick(PACKAGES), "version": self.pick(VERSIONS), "day": day}
            calls = [plain("POST", "/releases", "feed", body) for _ in range(many)]
        elif how == "plans":
            body = {"day": day, "slots": self.pick([1, 2, 5, 1000])}
            calls = [plain("POST", "/plans", "ops", body) for _ in range(many)]
        else:
            for deployment_id in sorted(model.deployments)[:many]:
                calls.append(self.scan(model, deployment_id, day))
        if how in ("same release", "plans"):
            # which of these keys got the 201 is the service's choice: none of them is retried
            del self.keyed[before:]
        if len(calls) < 2:
            return self.read(model)
        return {"kind": "batch", "calls": calls}

    def step(self, model):
        if self.queue:
            return self.queue.pop(0)(model)
        kinds = [(self.tie, 2.5),
                 (self.release, 14), (self.advisory, 10), (self.plain_advisory, 5), (self.exploited, 5), (self.scan, 16),
                 (self.change, 5), (self.tokens, 5), (self.plan, 13), (self.read, 20),
                 (self.retry, 9), (self.batch, 3),
                 (lambda m: {"kind": "export"}, 1.5), (lambda m: {"kind": "import"}, 1.5),
                 (lambda m: {"kind": "foreign", "raw": self.pick([
                     b"{}", b"[]", b'{"teams": []}', b"not json", b'{"version": 1, "state": {}}'])}, 1),
                 (lambda m: self.reset(spoiled=True), 1.5), (lambda m: self.reset(), 0.4),
                 (lambda m: self.call(m, "GET", self.pick(["/nothing", "/plans/7", "/releases/libz"]),
                                      "ops", plain=True), 0.5)]
        if self.owned is not None:
            kinds.append((lambda m: {"kind": "restart"}, 1.2))
        maker = self.rng.choices([kind for kind, _ in kinds], [weight for _, weight in kinds])[0]
        return maker(model)


# ---- sequences, differences and the shortest sequence that shows one ---------------------------
def differs(service, exact, owned, steps):
    """Plays the steps from a fresh model; the differences of the last step."""
    run, out = Run(service, exact, owned), []
    for step in steps:
        out = run.play(step)
    return out


def shorten(service, exact, owned, steps, seconds=20.0):
    """Drops calls one at a time while the last call still differs."""
    deadline, kept = time.monotonic() + seconds, list(steps)
    at = len(kept) - 2
    while at >= 1 and time.monotonic() < deadline:
        trial = kept[:at] + kept[at + 1:]
        if differs(service, exact, owned, trial):
            kept = trial
        at -= 1
    return kept


def sequence(service, exact, owned, seed, steps, deadline):
    maker, run = Maker(seed, exact, owned), Run(service, exact, owned)
    played = [maker.reset()]
    out = run.play(played[0])
    # to begin with: releases in flight together, a few advisories, a scan of each deployment
    for start in ([lambda: maker.batch(run.model, "releases")]
                  + [lambda: maker.plain_advisory(run.model)] * 4
                  + [lambda: maker.batch(run.model, "scans")]):
        if not out:
            played.append(start())
            out = run.play(played[-1])
    while not out and len(played) < steps and time.monotonic() < deadline:
        played.append(maker.step(run.model))
        out = run.play(played[-1])
    if not out:
        return len(played), False
    print(f"DIFFERENCE seed={seed} step={len(played)}: {show(played[-1])}")
    for line in out:
        print(f"    {line}")
    short = shorten(service, exact, owned, played)
    again = differs(service, exact, owned, short)
    print(f"  shortest sequence found ({len(short)} calls)"
          + ("" if again else " - it did not differ when played again: order or timing") + ":")
    for number, step in enumerate(short, 1):
        print(f"    {number}. {show(step)}")
    return len(played), True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url")
    parser.add_argument("--src")
    parser.add_argument("--policy", default="baseline")
    parser.add_argument("--module", default="app")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--sequences", type=int, default=20)
    parser.add_argument("--steps", type=int, default=120)
    parser.add_argument("--limit", type=float, default=240.0)
    args = parser.parse_args()
    if bool(args.url) == bool(args.src):
        parser.error("give --url of a running service, or --src to start one")
    deadline, exact = time.monotonic() + args.limit, args.policy == "baseline"
    owned = Owned(args.src, args.policy, args.module) if args.src else None
    service = Service(owned.url if owned else args.url)
    done = calls = found = 0
    try:
        for seed in range(args.seed, args.seed + args.sequences):
            if time.monotonic() >= deadline:
                break
            count, differed = sequence(service, exact, owned, seed, args.steps, deadline)
            done, calls, found = done + 1, calls + count, found + differed
    finally:
        if owned is not None:
            owned.kill()
    late = done < args.sequences or time.monotonic() >= deadline
    print(f"{done} of {args.sequences} sequences from seed {args.seed}, {calls} steps, "
          f"{found} with a difference; plans compared "
          f"{'with the starting policy of section 14' if exact else 'with rules 3 and 4 of section 1'}"
          + (f"; TIME LIMIT of {args.limit:.0f} s reached" if late else ""))
    print("the model answered: " + ", ".join(f"{name} x{count}" for name, count in sorted(TALLY.items())))
    return 1 if found else 3 if late else 0


if __name__ == "__main__":
    sys.exit(main())
