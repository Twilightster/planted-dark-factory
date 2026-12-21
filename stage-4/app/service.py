"""The request pipeline. One lock: a request sees and changes the state alone.

Order of checks (spec §4): token, what the caller may do, ids in the path, the body,
a repeated key, stale_time, then the state the request needs.
"""
import gc
import threading
import time

from . import load, planner, policy_common, routes, validate
from .errors import ApiError, conflict
from .state import body_hash


class Request:
    def __init__(self, method, path, query, token, key, raw):
        self.method = method
        self.path = path
        self.query = query
        self.token = token
        self.key = key
        self.raw = raw


class Service:
    def __init__(self, store):
        self.store = store
        self.state = store.load()
        self.lock = threading.Lock()

    def handle(self, req):
        """Return (status, body object or None)."""
        policy_common.note_call()
        load.came_in()
        took = []
        try:
            return self._handle(req, took)
        finally:
            load.answered(took[0] if took else None)

    def _handle(self, req, took):
        route, params = routes.find(req.method, req.path)
        if route is None:
            if params:
                return 405, ApiError(405, "method_not_allowed", "method not allowed").body()
            return 404, ApiError(404, "not_found", "no such path").body()
        try:
            with self.lock:
                if route.kind == "open":
                    return route.module.run(self, req)
                caller = self.state.caller_of(req.token)
                if caller is None:
                    raise ApiError(401, "unauthenticated", "missing or unknown token")
                if caller.split(":", 1)[0] not in route.roles:
                    raise ApiError(403, "forbidden", "this caller may not make this call")
                mod = route.module
                if hasattr(mod, "path_check"):
                    mod.path_check(self.state, caller, params)
                if route.kind == "read":
                    began = time.monotonic()
                    try:
                        return mod.run(self.state, caller, params, req.query)
                    finally:
                        took.append(time.monotonic() - began)
                return self._write(mod, req, caller, params)
        except ApiError as e:
            return e.status, e.body()

    def _write(self, mod, req, caller, params):
        body = validate.parse_json(req.raw)
        clean = mod.parse_in(self.state, params, body) if hasattr(mod, "parse_in") else mod.parse(body)
        key = validate.idem_key(req.key)
        bhash = body_hash(body)
        state = self.state
        seen = state.idem.get((caller, key))
        if seen is not None:
            if seen[0] != req.path or seen[1] != bhash:
                raise conflict("idempotency_key_reuse", "this key was used for another request")
            return seen[2], seen[3]
        op = None
        try:
            # stage 4: a scan may be dated up to 14 days back, not below an earlier service's export
            if clean["day"] < max(state.day - getattr(mod, "LATE", 0), state.base):
                raise conflict("stale_time", "day is lower than the highest accepted day allows")
            status, resp, op = mod.run(state, caller, params, clean)
        except ApiError as e:
            status, resp = e.status, e.body()
        idem = [caller, key, req.path, bhash, status, resp]
        self.store.append({"op": op, "idem": idem})
        state.remember(*idem)
        return status, resp

    def replace_state(self, state):
        """Make this the whole state, and let go of the old one here.

        What still points to the old state is dropped and the collector runs once, inside this
        request: left to a later moment, freeing a full quarter's state costs some answer
        that came in meanwhile several tenths of a second.
        """
        old = self.state
        self.store.replace(state)
        self.state = state
        old.past.clear()   # each Day read lately names its state
        planner.forget()
        del old
        gc.collect()
