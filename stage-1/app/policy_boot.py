"""Start the service with one diagnostic line written per plan.

    PLAN_TRACE=<file> python -m app.policy_boot

Every policy in the planner is wrapped so that each plan adds one line to the file: how much
weight was open, closed, out of window or left without a slot. Without PLAN_TRACE this starts
the service exactly as `python -m app` does.
"""
import os

from . import planner, policy_trace


def register():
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
