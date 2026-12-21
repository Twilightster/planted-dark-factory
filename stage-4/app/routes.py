"""The route table: which path goes to which handler, and who may call it."""
from .dashboard import Dashboard
from .handlers import acceptances, amend, deployments, exposures, feed, freezes, plans, system, tokens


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
    Route("GET", "/dashboard", Dashboard, "open"),
    Route("POST", "/_test/reset", system.Reset, "open"),
    Route("GET", "/_test/export", system.Export, "open"),
    Route("POST", "/_test/import", system.Import, "open"),
    Route("POST", "/tokens", tokens, "write"),
    Route("POST", "/plans", plans, "write"),
    Route("POST", "/releases", feed.Releases, "write"),
    Route("POST", "/yanks", feed.Yanks, "write"),
    Route("POST", "/freezes", freezes, "write"),
    Route("POST", "/acceptances", acceptances, "write"),
    Route("POST", "/advisories", feed.Advisories, "write"),
    Route("POST", "/advisories/{advisory_id}/exploited", feed.Exploited, "write"),
    Route("POST", "/advisories/{advisory_id}/amendments", amend.Amendments, "write"),
    Route("POST", "/advisories/{advisory_id}/withdrawal", amend.Withdrawal, "write"),
    Route("GET", "/advisories/{advisory_id}", feed.GetAdvisory, "read"),
    Route("POST", "/deployments/{deployment_id}/scans", deployments.Scans, "write"),
    Route("POST", "/deployments/{deployment_id}/changes", deployments.Changes, "write"),
    Route("GET", "/deployments/{deployment_id}", deployments.GetDeployment, "read"),
    Route("GET", "/exposures", exposures.GetExposures, "read"),
    Route("GET", "/summary", exposures.Summary, "read"),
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
