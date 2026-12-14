"""One station: the arm, its programs, and the single motion that may be in progress.

A motion command starts a task and returns; how it ended is read from the state:
    note = {"kind": "done" | "info" | "refused", "code": ..., "params": {...}}
One motion at a time: starting a new one cancels the one in progress. A command that is
refused changes nothing, the motion in progress included.
"""
import asyncio

from .pictures import Pictures
from ..domain.errors import Refusal

PROTOCOL = 6
# every note code a state may carry besides refusal codes; the page must have words for each
NOTES = ("arrived", "lift_done", "parked", "stopped", "powered", "limp", "tour_done", "program_done",
         "tour_point", "shot", "board_started", "zone_checked", "board_done",
         "mark_found", "fitted")


class Session:
    def __init__(self, arm, programs, sim, inspector=None, inspection="off", settings=None):
        self.arm = arm
        self.programs = programs
        self.sim = sim
        self.inspector = inspector         # the Inspector port, or None when no service is set up
        self.inspection = inspection       # "live", "fake" or "off": told to the page
        self.board = None                  # the board last inspected, or in work (app/inspection.py)
        self.pictures = Pictures()         # what the camera saw, kept for the page (app/pictures.py)
        self.settings = settings           # Store of arm.json, or None when the settings are not to be written
        self.recorder = None               # the motion journal (app/journal.py), set by the composition root
        self.note = None
        self.run = None                    # {"name", "step", "active"}: the program step in hand, or the last one done
        self.seq = 0                       # number of commands taken so far
        self._motion = None
        self._work = None                  # the coroutine the motion task runs
        self._asides = set()

    def hello(self):
        """What does not change while the process runs."""
        a = self.arm
        return {"protocol": PROTOCOL, "sim": self.sim, "inspection": self.inspection,
                "geometry": a.geometry, "field": a.field, "zero": a.zero_view(),
                "joints": [{"name": j["name"], "min": lo, "max": hi, "id": j["id"], "port": a.wiring.get(j["id"]),
                            "absent": j["id"] in a.absent}
                           for j, (lo, hi) in zip(a.joints, a.joints.limits)],
                "rate_hz": round(1 / a.cycle.period), "watchdog_ms": round(a.watchdog * 1000),
                "z": [round(v, 1) for v in a.z_range()]}

    def state(self):
        s = self.arm.snapshot()
        s["busy"] = s["busy"] or self.moving()         # also between the steps of a program
        s.update(note=self.note, run=self.run, seq=self.seq, board=self.board)
        return s

    def moving(self):
        return bool(self._motion and not self._motion.done())

    def say(self, kind, code, **params):
        if code not in NOTES:
            raise ValueError("unknown note code: %s" % code)
        self.note = {"kind": kind, "code": code, "params": params}

    async def stop_motion(self):
        if self.moving():
            self._motion.cancel()
            await asyncio.gather(self._motion, return_exceptions=True)
        if self._work is not None:
            self._work.close()                          # a motion cancelled before its first step never started
        self._motion = self._work = None

    async def begin(self, work, done=None):
        """Replace the motion in progress with this one, running in the background.
        done: the note code to leave when it ends well."""
        try:
            await self.stop_motion()
        except BaseException:
            work.close()
            raise
        self.note = None
        self._work = work
        self._motion = asyncio.ensure_future(self._guard(work, done))

    async def _guard(self, work, done):
        try:
            await work
            if done:
                self.say("done", done)
        except Refusal as r:
            self.note = {"kind": "refused", "code": r.code, "params": r.params}
        finally:
            if self.run:
                self.run = dict(self.run, active=False)

    def aside(self, work):
        """Run something that must not hold a motion or a stop back (telling a remote service
        that a board was dropped). It is awaited when the station closes."""
        task = asyncio.ensure_future(work)
        self._asides.add(task)
        task.add_done_callback(self._asides.discard)

    async def close(self):
        if self.recorder:
            await self.recorder.stop()
        await self.stop_motion()
        await asyncio.gather(*self._asides, return_exceptions=True)
        await self.arm.close()
