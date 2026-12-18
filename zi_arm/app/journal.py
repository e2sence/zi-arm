"""The motion journal: a flight recorder for the arm.

The last minutes of the arm's state are always kept in memory, twenty samples a second. They
are written out as a recording when something goes wrong (a controller fault, a motion that
ends in a refusal) and whenever the operator asks. A recording can be replayed on the page's
model, away from the arm.

A recording:
    {"name", "reason", "saved": "2026-12-05 11:40:02", "period": 0.05,
     "columns": ["t", "q", "target", "pose", "torque", "mode", "voltage", "temperature"],
     "rows": [[-119.95, [..3], [..3 or null], [x, y, yaw], [..3], ["position", ..], [..3], [..3]], ...],
     "events": [{"t": -3.2, "kind": "note" | "fault" | "run", ...}]}
t is seconds before the moment of saving, so the last row is at 0.
"""
import asyncio
import collections
import time

from . import fields
from ..domain.errors import Refusal

PERIOD_S = 0.05
KEEP_S = 120.0
AFTER_S = 1.0                                          # how long to keep recording after a failure before saving
COLUMNS = ["t", "q", "target", "pose", "torque", "mode", "voltage", "temperature"]


class Recorder:
    def __init__(self, session, archive, clock=time.monotonic):
        self.session = session
        self.archive = archive
        self.clock = clock
        self.rows = collections.deque(maxlen=int(KEEP_S / PERIOD_S))
        self.events = collections.deque(maxlen=500)
        self._seen = {"note": None, "fault": None, "run": None}
        self._save_at = None                           # (time, reason) of a save that is due
        self._task = None

    def start(self):
        self._task = asyncio.ensure_future(self._run())

    async def stop(self):
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)

    async def _run(self):
        while True:
            self.sample()
            await asyncio.sleep(PERIOD_S)

    def sample(self):
        """Take one sample and note what changed since the last one."""
        now, s = self.clock(), self.session.state()
        self.rows.append((now, s["q"], s["target"], s["pose"]) + tuple(
            [j[key] for j in s["joints"]] for key in COLUMNS[4:]))
        for kind in ("note", "fault", "run"):
            if s[kind] != self._seen[kind]:
                self._seen[kind] = s[kind]
                if s[kind] is not None:
                    self.events.append((now, kind, s[kind]))
                    self._failed(now, kind, s[kind])
        if self._save_at and now >= self._save_at[0]:
            reason, self._save_at = self._save_at[1], None
            self.save(reason)                          # written in a worker thread; nobody waits for it

    def _failed(self, now, kind, value):
        """A fault, or a motion that ended in a refusal, saves a recording shortly afterwards."""
        failed = kind == "fault" or (kind == "note" and value.get("kind") == "refused")
        if failed and self._save_at is None:
            self._save_at = (now + AFTER_S, value["code"])

    def save(self, reason):
        """Write what is in memory as a recording: (its name, a future done when it is on disk).
        The writing runs in a worker thread, so the command cycle does not wait for the disk."""
        now = self.rows[-1][0] if self.rows else self.clock()     # the last sample is the recording's zero
        stamp = time.strftime("%Y%m%d-%H%M%S")
        name = "%s-%s" % (stamp, "".join(c if c.isalnum() or c in "_-" else "_" for c in reason)[:40])
        document = {
            "name": name, "reason": reason, "saved": time.strftime("%Y-%m-%d %H:%M:%S"), "period": PERIOD_S,
            "columns": COLUMNS,
            "rows": [[round(row[0] - now, 3)] + list(row[1:]) for row in self.rows],
            "events": [dict({"t": round(t - now, 3), "kind": kind}, value=value) for t, kind, value in self.events],
        }
        return name, _aside(self.archive.save, name, document)


def _recorder(session):
    if session.recorder is None:
        raise Refusal("bad_command", field="op")       # this station keeps no journal
    return session.recorder


async def journal_save(session, msg):
    label = str(msg.get("label", "")).strip() or "manual"
    recorder = _recorder(session)
    recorder.sample()                                  # up to this moment: what happened since the last sample is in it
    name, written = recorder.save(label)
    await written
    return {"name": name}


def _aside(work, *args):
    """File work is done in a worker thread: the command cycle never waits for a disk (D19, D33)."""
    return asyncio.get_running_loop().run_in_executor(None, work, *args)


async def journal_list(session, msg):
    return {"names": await _aside(_recorder(session).archive.names)}


async def recording(session, msg):
    """{"name"}: a stored recording as JSON text. The process does not parse it: reading and
    re-writing half a megabyte of JSON would hold the command cycle for tens of milliseconds (D33)."""
    name = fields.text(msg, "name")
    try:
        return await _aside(_recorder(session).archive.read, name)
    except KeyError:
        raise Refusal("no_recording", name=name)


COMMANDS = {"journal_save": journal_save, "journal_list": journal_list}
