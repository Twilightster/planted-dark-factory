"""Durable storage: one snapshot file plus an append-only journal, both synced to disk.

snapshot.json holds {"gen": n, "state": <state document>}; journal-<n>.log holds one JSON
line per accepted request since that snapshot. A journal line is on disk before the
response it belongs to is sent, so a kill at any moment loses nothing that was answered.
"""
import json
import os

from .state import State


def _sync_dir(path):
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


class Store:
    def __init__(self, data_dir):
        self.dir = data_dir
        os.makedirs(data_dir, exist_ok=True)
        self.gen = 0
        self.journal = None

    def _snapshot_path(self):
        return os.path.join(self.dir, "snapshot.json")

    def _journal_path(self, gen):
        return os.path.join(self.dir, "journal-%d.log" % gen)

    def load(self):
        """Read the snapshot, replay its journal, and return the state."""
        state = State()
        replayed = 0
        if os.path.exists(self._snapshot_path()):
            with open(self._snapshot_path(), "rb") as f:
                snap = json.loads(f.read().decode("utf-8"))
            self.gen = snap["gen"]
            state = State.from_doc(snap["state"])
            replayed = self._replay(state)
        if replayed or self.journal is None:
            self.replace(state)
        return state

    def _replay(self, state):
        path = self._journal_path(self.gen)
        if not os.path.exists(path):
            return 0
        with open(path, "rb") as f:
            data = f.read()
        count = 0
        for line in data.split(b"\n")[:-1]:  # a last line without newline was never answered
            try:
                entry = json.loads(line.decode("utf-8"))
            except ValueError:
                break
            state.replay(entry)
            count += 1
        return count

    def replace(self, state):
        """Make state the whole stored state: new snapshot, empty journal."""
        old = self.gen
        gen = old + 1
        tmp = self._snapshot_path() + ".tmp"
        with open(tmp, "wb") as f:
            f.write(json.dumps({"gen": gen, "state": state.to_doc()}, separators=(",", ":")).encode("utf-8"))
            f.flush()
            os.fsync(f.fileno())
        if self.journal is not None:
            self.journal.close()
        journal = open(self._journal_path(gen), "ab")
        os.fsync(journal.fileno())
        os.replace(tmp, self._snapshot_path())
        _sync_dir(self.dir)
        self.journal = journal
        self.gen = gen
        for name in os.listdir(self.dir):
            if name.startswith("journal-") and name != "journal-%d.log" % gen:
                try:
                    os.remove(os.path.join(self.dir, name))
                except OSError:
                    pass

    def append(self, entry):
        """Write one journal line and sync it. Called before the response is sent."""
        self.journal.write(json.dumps(entry, separators=(",", ":")).encode("utf-8") + b"\n")
        self.journal.flush()
        os.fsync(self.journal.fileno())

    def close(self):
        if self.journal is not None:
            self.journal.close()
            self.journal = None
