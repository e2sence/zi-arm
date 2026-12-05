"""Moves: set targets for the cycle, wait for arrival, wait for rest."""
import asyncio
import time

from ..domain import kin, profile
from ..domain.errors import Refusal

ARRIVE_CYCLES = 3                                      # cycles a command needs to reach the controllers


class Motion:
    def __init__(self, cycle, joints, envelope, settings):
        self.cycle = cycle
        self.joints = joints
        self.envelope = envelope
        self.tol = settings.get("tolerance_deg", 0.5)
        self.settle_s = settings.get("settle_s", 0.3)
        self.rest_turns = settings.get("rest_dps", 0.5) / 360.0
        self.busy = False

    def angles(self):
        return [self.joints.degrees(j, self.cycle.state[j["id"]].position) for j in self.joints]

    async def move(self, degrees, timeout=30.0):
        """Go to joint angles and return once the arm has arrived and come to rest. None leaves
        a joint as it is (off stays off). The envelope may split the move into legs."""
        if len(degrees) != len(self.joints):
            raise Refusal("bad_command", field="q")
        for i, (d, (lo, hi)) in enumerate(zip(degrees, self.joints.limits)):
            if d is not None and not lo - 1e-6 <= d <= hi + 1e-6:
                raise Refusal("joint_limit", joint=i + 1, angle=round(d, 1), min=lo, max=hi)
        legs = self.envelope.route(self.angles(), degrees)
        self.busy = True
        try:
            for target, settle in legs:
                await self._leg(target, timeout)
                if settle:
                    await self.rest()
        finally:
            self.busy = False

    async def _leg(self, degrees, timeout):
        c = self.cycle
        c.fault = None
        targets = dict(c.targets or {})
        distances, moving = {}, []
        for j, d, now in zip(self.joints, degrees, self.angles()):
            if d is None:
                targets.setdefault(j["id"], None)
                continue
            # relative to where the joint is now, so the controller's turn count does not matter
            distances[j["id"]] = (d - now) / 360.0
            targets[j["id"]] = c.state[j["id"]].position + j.get("sign", 1) * distances[j["id"]]
            moving.append((j, d))
        c.pace = profile.paced(distances, self.joints.own_pace())
        c.targets = targets
        start, t0 = c.count, time.monotonic()
        while moving:
            await asyncio.sleep(c.period)
            if c.fault:
                raise c.fault
            if c.count - start >= ARRIVE_CYCLES and all(c.state[j["id"]].done for j, _ in moving):
                off = max(abs(kin.wrap(self.joints.degrees(j, c.state[j["id"]].position) - d)) for j, d in moving)
                if off <= self.tol:
                    return
            if time.monotonic() - t0 > timeout:
                c.targets = None
                raise Refusal("move_timeout", seconds=timeout)

    async def rest(self, timeout=3.0):
        """Wait until every joint has been slower than rest_dps for settle_s."""
        c = self.cycle
        t0 = still = time.monotonic()
        while time.monotonic() - still < self.settle_s:
            await asyncio.sleep(c.period)
            if c.fault:
                raise c.fault
            if any(abs(c.state[i].velocity) > self.rest_turns for i in self.joints.ids):
                still = time.monotonic()
            if time.monotonic() - t0 > timeout + self.settle_s:
                raise Refusal("not_at_rest", seconds=timeout)
