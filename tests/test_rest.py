"""Coming to rest after a move: judged by where the joints are, not by the velocity a controller
reports, which on the real arm wanders above the limit on a joint that stands (D26)."""
import asyncio
import math
import unittest

from tests.helpers import settings
from zi_arm import config
from zi_arm.core.arm import Arm
from zi_arm.domain.errors import Refusal
from zi_arm.drivers.sim import SimBus


class Jittery(SimBus):
    """Reports a velocity as noisy as the station's (1.3 deg/s) and, if asked, a position that shakes."""
    shake_deg = 0.0

    async def exchange(self, commands, dt):
        self.n = getattr(self, "n", 0) + 1
        wobble = math.sin(self.n * 1.7)
        return {cid: s._replace(velocity=1.3 / 360 * wobble, position=s.position + self.shake_deg / 360 * wobble)
                for cid, s in (await super().exchange(commands, dt)).items()}


def rest_on(bus_class, shake_deg=0.0, timeout=0.3):
    async def go():
        cfg = settings()
        bus = bus_class(config.sim_start(cfg))
        bus.shake_deg = shake_deg
        arm = Arm(cfg, bus)
        await arm.start()
        try:
            arm.grip()
            await arm.motion.rest(timeout=timeout)
        finally:
            arm.cycle.targets = None
            await arm.cycle.stop()
    asyncio.run(go())


class Rest(unittest.TestCase):
    def test_a_still_arm_is_at_rest_whatever_velocity_its_controllers_report(self):
        rest_on(Jittery)

    def test_position_noise_as_small_as_the_stations_is_rest(self):
        rest_on(Jittery, shake_deg=0.002)              # the test arm allows 0.01 degrees in its 0.02 s

    def test_an_arm_that_keeps_shaking_is_not_at_rest(self):
        with self.assertRaises(Refusal) as refused:
            rest_on(Jittery, shake_deg=0.5)
        self.assertEqual(refused.exception.code, "not_at_rest")
