"""What is done to an arm on the bench, with nothing moving: declaring the joints' zeros and
directions, and reading and writing the settings its controllers keep."""
import asyncio

from ..domain.errors import Refusal
from .ports import Garbled, Tunable


class Bench:
    def __init__(self, cycle, joints, motion, absent):
        self.cycle, self.joints, self.motion, self.absent = cycle, joints, motion, absent

    def _still(self):
        if self.motion.busy:
            raise Refusal("busy")

    async def zero(self, at):
        """Declare where the joints are: at[i] degrees for joint i, None to leave it. The operator has
        put the arm in a known pose; nothing moves. A controller is zeroed with its joint (D35)."""
        self._still()
        for i, (angle, (lo, hi)) in enumerate(zip(at, self.joints.limits)):
            if angle is not None and not lo <= angle <= hi:
                raise Refusal("joint_limit", joint=i + 1, angle=round(angle, 1), min=lo, max=hi)
        chosen = [i for i, angle in enumerate(at) if angle is not None]
        self._off(chosen)
        for i in chosen:
            await self._declare(i, at[i], self.joints.cfg[i].get("sign", 1))
        return self.joints.calibration()

    async def flip(self, index):
        """Reverse the direction in which joint `index` counts; its present angle stays."""
        self._still()
        if not 0 <= index < len(self.joints):
            raise Refusal("bad_command", field="joint")
        self._off([index])
        j = self.joints.cfg[index]
        await self._declare(index, self.joints.degrees(j, self.cycle.state[j["id"]].position), -j.get("sign", 1))
        return self.joints.calibration()

    def _kept(self, j):
        """The joint has a controller that keeps a zero of its own."""
        return j["id"] not in self.absent and isinstance(self.cycle.bus, Tunable)

    def _off(self, indexes):
        for j in (self.joints.cfg[i] for i in indexes):
            if self._kept(j) and self.cycle.powered(j["id"]):
                raise Refusal("motor_on", joint=j["name"])

    async def _declare(self, index, angle, sign):
        """Joint `index` stands at `angle` and counts by `sign`. Its controller is told to count from the
        joint's zero, so the controller's limits of travel lie about that zero too; a joint without a
        controller keeps the difference in "zero"."""
        j = self.joints.cfg[index]
        turns = self.cycle.state[j["id"]].position
        if self._kept(j):
            turns = sign * angle / 360.0
            await self._asked(j, self.cycle.bus.set_output(j["id"], turns))
        j["sign"] = sign
        self.joints.set_zero(index, turns, angle)

    # ---- the controllers' own settings ---------------------------------------------
    def controller_of(self, index):
        if not 0 <= index < len(self.joints):
            raise Refusal("bad_command", field="joint")
        j = self.joints.cfg[index]
        if j["id"] in self.absent or not isinstance(self.cycle.bus, Tunable):
            raise Refusal("no_controller", joint=j["name"])
        return j

    async def tuning(self, index, names):
        """What the controller of joint `index` holds under these names."""
        j = self.controller_of(index)
        return await self._asked(j, self.cycle.bus.read_settings(j["id"], names))

    async def _asked(self, j, talk):
        try:
            return await talk
        except asyncio.TimeoutError:
            raise Refusal("no_answer", joints=[j["name"]])
        except Garbled as said:
            raise Refusal("bad_answer", joint=j["name"], said=str(said))

    async def tune(self, index, values):
        """Write settings into the controller of joint `index`, to be kept. Only with its motor off:
        a controller faults when its settings change under a running motor."""
        j = self.controller_of(index)
        if self.cycle.powered(j["id"]):
            raise Refusal("motor_on", joint=j["name"])
        await self._asked(j, self.cycle.bus.write_settings(j["id"], values))
