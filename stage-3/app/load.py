"""The calls waiting behind the one in hand: the planning clock leaves their answers their time.

The service counts the calls that have come in and are not answered yet, and keeps a running
mean of the time a read took once its turn came. Both are worked out while the service runs;
no figure is fixed here. A plan asked for alone has nothing behind it and the full clock.
"""
import threading

_lock = threading.Lock()
_state = {"open": 0, "mean": 0.0}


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


def forget():
    with _lock:
        _state["open"], _state["mean"] = 0, 0.0
