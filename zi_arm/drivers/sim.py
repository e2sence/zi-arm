"""A simulated bus: axes that follow commands under the commanded speed and acceleration limits,
as a moteus controller does. Lets everything above the bus run on a laptop."""
import math

from ..core.ports import AxisState, MODE_POSITION, MODE_STOPPED


SUPPLY_V, BOARD_C = 48.0, 25.0                         # what a healthy controller would report


class SimBus:
    def __init__(self, start):
        """start: {controller id: position in turns} where each joint wakes up."""
        self.pos = dict(start)
        self.vel = {cid: 0.0 for cid in start}

    async def exchange(self, commands, dt):
        out = {}
        for cid, c in commands.items():
            if c is None:
                self.vel[cid] = 0.0
                out[cid] = AxisState(self.pos[cid], 0.0, 0.0, MODE_STOPPED, 0, False, SUPPLY_V, BOARD_C)
                continue
            err = c.position - self.pos[cid]
            want = math.copysign(min(c.velocity, math.sqrt(2 * c.accel * abs(err))), err)    # brake in time
            self.vel[cid] += max(-c.accel * dt, min(c.accel * dt, want - self.vel[cid]))
            step = self.vel[cid] * dt
            done = abs(err) < 1e-5 or (abs(step) >= abs(err) and abs(self.vel[cid]) <= c.accel * dt * 1.5)
            if done:
                self.pos[cid], self.vel[cid] = c.position, 0.0
            else:
                self.pos[cid] += step
            out[cid] = AxisState(self.pos[cid], self.vel[cid], c.feedforward, MODE_POSITION, 0, done, SUPPLY_V, BOARD_C)
        return out

    def push(self, cid, turns):
        """A hand moving a joint whose motor is off."""
        self.pos[cid], self.vel[cid] = turns, 0.0

    async def close(self):
        pass
