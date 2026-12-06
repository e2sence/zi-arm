"""The command cycle: every period, one command to every controller and one state back.

It never stops while the arm is in use. A controller that hears nothing for its watchdog
time stops holding, and the lift carries weight. Everything else in the program only changes
what the cycle sends: targets (where each joint should be) and pace (how fast it may go).
"""
import asyncio
import math
import time

from ..domain.errors import Refusal
from .ports import Command, MODE_FAULT, MODE_TIMEOUT

SILENT_CYCLES = 25                                     # cycles without an answer before a joint counts as lost


class Cycle:
    def __init__(self, bus, joints, rate_hz=50):
        self.bus = bus
        self.joints = joints
        self.period = 1.0 / rate_hz
        self.targets = None                # None: every motor off; else {id: position in turns, or None for off}
        self.pace = {}                     # {id: (velocity, accel)} for the move in progress
        self.state = {}                    # {id: AxisState}, the last answer of every controller
        self.count = 0
        self.fault = None                  # Refusal that stopped the arm, until the next command clears it
        self._silent = {i: 0 for i in joints.ids}
        self._task = None
        self.recount()

    def recount(self):
        """Start the statistics afresh: exchanges made, answers of each controller, the longest gap."""
        self.asked = 0
        self.heard = {i: 0 for i in self.joints.ids}
        self.slowest = 0.0

    async def start(self):
        await self._once(self.period)
        missing = [j["name"] for j in self.joints if j["id"] not in self.state]
        if missing:
            raise Refusal("no_answer", joints=missing)
        self._task = asyncio.ensure_future(self._run())

    async def stop(self):
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None
        await self.bus.close()

    def powered(self, cid):
        return self.targets is not None and self.targets.get(cid) is not None

    def _feedforward(self, j):
        """Torque that carries the weight on a lift joint: gravity_nm with the bars level, times cos(angle)."""
        g = j.get("gravity_nm", 0.0)
        if not g or j["id"] not in self.state:
            return 0.0
        angle = self.joints.degrees(j, self.state[j["id"]].position)
        return j.get("sign", 1) * g * math.cos(math.radians(angle))

    async def _once(self, dt):
        own = self.joints.own_pace()
        commands = {}
        for j in self.joints:
            cid = j["id"]
            if not self.powered(cid):
                commands[cid] = None
                continue
            v, a = self.pace.get(cid, own[cid])
            commands[cid] = Command(self.targets[cid], v, a, j.get("torque", 1.0), self._feedforward(j))
        answers = await self.bus.exchange(commands, dt)
        for cid in self.joints.ids:
            if cid in answers:
                self.state[cid] = answers[cid]
                self._silent[cid] = 0
                self.heard[cid] += 1
            else:
                self._silent[cid] += 1
        self.count += 1
        self.asked += 1

    def _watch(self):
        """Any controller in fault, timed out or silent stops the whole arm."""
        for j in self.joints:
            cid, s = j["id"], self.state[j["id"]]
            if self.powered(cid) and s.mode == MODE_FAULT:
                self.fault = Refusal("fault", joint=j["name"], fault=s.fault)
            elif self.powered(cid) and s.mode == MODE_TIMEOUT:
                self.fault = Refusal("watchdog", joint=j["name"])
            elif self._silent[cid] > SILENT_CYCLES:
                self.fault = Refusal("no_answer", joints=[j["name"]])
        if self.fault:
            self.targets = None            # everything off; the following cycles send stop

    async def _run(self):
        last = time.monotonic()
        while True:
            t0 = time.monotonic()
            self.slowest = max(self.slowest, t0 - last)
            await self._once(min(0.1, max(1e-3, t0 - last)))
            last = t0
            self._watch()
            await asyncio.sleep(max(0.0, self.period - (time.monotonic() - t0)))
