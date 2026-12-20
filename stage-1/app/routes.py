"""The route table: which path goes to which handler, and who may call it."""
from .handlers import system, tokens


class Route:
    def __init__(self, method, pattern, module, kind):
        self.method = method
        self.parts = pattern.strip("/").split("/")
        self.module = module
        self.kind = kind  # "open": no token; "read": GET with token; "write": POST with token, key and day
        self.roles = getattr(module, "ROLES", None)

    def match(self, parts):
        if len(parts) != len(self.parts):
            return None
        params = {}
        for mine, got in zip(self.parts, parts):
            if mine.startswith("{"):
                params[mine[1:-1]] = got
            elif mine != got:
                return None
        return params


ROUTES = [
    Route("GET", "/health", system.Health, "open"),
    Route("POST", "/_test/reset", system.Reset, "open"),
    Route("POST", "/tokens", tokens, "write"),
]


def find(method, path):
    """Return (route, params), or (None, path_known) when nothing matches."""
    parts = path.strip("/").split("/")
    known = False
    for route in ROUTES:
        params = route.match(parts)
        if params is not None:
            if route.method == method:
                return route, params
            known = True
    return None, known
