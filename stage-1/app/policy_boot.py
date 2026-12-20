"""Start the service with the improved plan policies registered next to the starting one.

    python -m app.policy_boot

PLAN_POLICY picks the policy (baseline when unset). PLAN_TRACE=<file> adds one diagnostic line
per plan. This file exists so the policies can be measured without touching the files under
review; once they are wired into the planner it is no longer needed.
"""
import os

from . import planner, policy_trace
from . import policy_gain


def register():
    planner.POLICIES.update({
        "gain": policy_gain.plan,
    })
    for name in ("ahead", "odds", "spare", "best"):
        try:
            module = __import__("app.policy_" + name, fromlist=["plan"])
        except ImportError:
            continue
        planner.POLICIES[name] = module.plan
    path = os.environ.get("PLAN_TRACE")
    if path:
        for name, policy in list(planner.POLICIES.items()):
            planner.POLICIES[name] = policy_trace.traced(policy, path)


def main():
    register()
    from .__main__ import main as start
    start()


if __name__ == "__main__":
    main()
