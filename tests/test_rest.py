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


class Never(SimBus):
    """A joint that never reports its move as complete: blocked, or sagging short of its target."""
    async def exchange(self, commands, dt):
        return {cid: s._replace(done=False) for cid, s in (await super().exchange(commands, dt)).items()}


class Timeout(unittest.TestCase):
    def run_out(self, prepare):
        async def go():
            cfg = settings()
            arm = Arm(cfg, Never(config.sim_start(cfg)))
            await arm.start()
            try:
                prepare(arm)
                with self.assertRaises(Refusal) as refused:
                    await arm.move([None, None, None, 10], timeout=0.2)
                await asyncio.sleep(0.05)
                return refused.exception.code, arm.targets(), arm.angles(), arm.snapshot()["joints"]
            finally:
                arm.cycle.targets = None
                await arm.cycle.stop()
        return asyncio.run(go())

    def test_a_move_that_does_not_arrive_lets_go_but_the_lift_keeps_its_place(self):
        code, targets, angles, joints = self.run_out(lambda arm: arm.grip())
        self.assertEqual(code, "move_timeout")
        self.assertEqual([t is None for t in targets], [True, True, True, False])
        self.assertAlmostEqual(targets[3], angles[3], delta=0.05)       # held where it stood, not at the old target
        self.assertEqual([j["mode"] for j in joints], ["off", "off", "off", "position"])

    def test_a_lift_that_was_alone_in_holding_still_holds_after_the_timeout(self):
        code, targets, _, _ = self.run_out(lambda arm: arm.limp())
        self.assertEqual(code, "move_timeout")
        self.assertEqual([t is None for t in targets], [True, True, True, False])
