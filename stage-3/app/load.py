"""The calls waiting behind the one in hand: the planning clock leaves their answers their time.

The service counts the calls that have come in and are not answered yet, and keeps a running
mean of the time a read took once its turn came. Both are worked out while the service runs;
no figure is fixed here. A plan asked for alone has nothing behind it and the full clock.

The clock stops only the work that makes a plan better. The rest of a plan (its tables before,
the starting policy's finish after) stretches with the machine's load, so the service also
keeps how long that rest took in its last plans; the clock takes the longest of them off the
time left, and the answer aims at PLAN_ANSWER_SHARE of the answer time (half when unset).
"""
import collections
import os
import threading

_lock = threading.Lock()
_state = {"open": 0, "mean": 0.0}
_rest = collections.deque(maxlen=5)   # seconds the uncut part of the last plans took


def came_in():
    with _lock:
        _state["open"] += 1


def answered(read_seconds=None):
    """One call is answered; read_seconds is the time a read took once it held the state."""
    with _lock:
        _state["open"] = max(0, _state["open"] - 1)
        if read_seconds is not None:
            _state["mean"] += (read_seconds - _state["mean"]) * 0.1


def behind():
    """The seconds the calls waiting behind the one in hand are expected to take."""
    return max(0, _state["open"] - 1) * _state["mean"]


def answer_share():
    try:
        return max(0.0, float(os.environ.get("PLAN_ANSWER_SHARE", "0.5")))
    except ValueError:
        return 0.5


def plan_rest(seconds):
    """A plan is made; seconds is the time of the part of it the clock does not cut."""
    _rest.append(seconds)


def rest():
    """The longest the uncut part of a plan took in the last plans."""
    return max(_rest, default=0.0)


def forget():
    with _lock:
        _state["open"], _state["mean"] = 0, 0.0
        _rest.clear()
