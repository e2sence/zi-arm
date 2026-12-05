"""The arm on a simulated bus: moves, the detour round link 2, motors, faults."""
import asyncio
import unittest

from tests.helpers import run, settings
from zi_arm import config
from zi_arm.core.arm import Arm
from zi_arm.core.ports import AxisState, MODE_FAULT
from zi_arm.domain import kin
from zi_arm.domain.errors import Refusal
from zi_arm.drivers.sim import SimBus

CFG = settings()
G, TRAVEL = CFG["geometry"], CFG["travel"]


async def watched(arm, work):
    """Run a motion and return every pose seen on the way."""
    seen = []

    async def watch():
        while True:
            seen.append(arm.angles())
            await asyncio.sleep(0.002)
    w = asyncio.ensure_future(watch())
    try:
        await work
    finally:
        w.cancel()
    return seen


class Moves(unittest.TestCase):
    def test_move_to_arrives_square(self):
        async def body(arm):
            await arm.move_to(500, -100, 240)
            return arm.pose(), arm.snapshot()
        (x, y, z, yaw), snap = run(body)
        self.assertAlmostEqual(x, 500, delta=0.5)
        self.assertAlmostEqual(y, -100, delta=0.5)
        self.assertAlmostEqual(z, 240, delta=0.5)
        self.assertAlmostEqual(yaw, 0, delta=0.2)
        self.assertEqual((snap["busy"], snap["powered"], snap["fault"]), (False, True, None))

    def test_low_move_with_clear_head_turn_does_not_lift(self):
        end = kin.ik(500, 100, 120, 0.0, G)
        seen = run(lambda arm: watched(arm, arm.move_to(500, 100, 120)))
        self.assertLess(max(q[3] for q in seen), max(-30.0, end[3]) + 1.0)

    def test_goes_round_link_2(self):
        seen = run(lambda arm: watched(arm, arm.move_to(280, -150, 140)))
        self.assertGreater(max(q[2] for q in seen), TRAVEL["clear"][1])       # it does turn into the sector
        for q in seen:
            if q[3] < TRAVEL["above"] - 1.0:
                self.assertLess(q[2], TRAVEL["clear"][1], "head in link 2 with the lift low: %s" % q)

    def test_refusals(self):
        async def body(arm):
            before = arm.angles()
            for work, code in ((arm.move([0, 0, 0, 45]), "joint_limit"), (arm.move_to(900, 0, 200), "out_of_reach"),
                               (arm.move_to(280, -150, 111), "head_in_link"), (arm.move([0, 0]), "bad_command"),
                               (arm.lift_to(500), "height_out_of_range")):
                with self.assertRaises(Refusal) as r:
                    await work
                self.assertEqual(r.exception.code, code)
            return before, arm.angles()
        before, after = run(body)
        self.assertEqual(before, after)                 # a refused move moves nothing

    def test_lift_alone(self):
        async def body(arm):
            start = arm.angles()
            await arm.lift_to(200)
            return start, arm.angles(), arm.targets()
        start, end, targets = run(body)
        self.assertEqual(start[:3], end[:3])
        self.assertAlmostEqual(kin.lens_z(G, end[3]), 200, delta=0.5)
        self.assertEqual([t is None for t in targets], [True, True, True, False])   # the others stayed off


class Motors(unittest.TestCase):
    def test_grip_limp_hold_hand_park(self):
        async def body(arm):
            out = {"off": arm.targets()}
            arm.grip()
            out["grip"] = arm.targets()
            arm.limp()
            out["limp"] = arm.targets()
            arm.hand([10, -90, 5, 0])                   # the lift is held: the hand does not move it
            await asyncio.sleep(0.02)
            out["hand"] = arm.angles()
            arm.grip()
            await arm.move([10, -90, 5, 10])
            await arm.park()
            out["park"] = arm.angles()
            return out
        out = run(body)
        self.assertEqual(out["off"], [None] * 4)
        self.assertTrue(all(t is not None for t in out["grip"]))
        self.assertEqual([t is None for t in out["limp"]], [True, True, True, False])
        for got, want in zip(out["hand"], (10, -90, 5, -30)):
            self.assertAlmostEqual(got, want, delta=0.01)
        self.assertAlmostEqual(out["park"][3], -30, delta=0.5)

    def test_hold_stops_a_move(self):
        async def body(arm):
            arm.grip()
            task = asyncio.ensure_future(arm.move([60, -120, 60, 30]))
            await asyncio.sleep(0.03)
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            arm.hold()
            await asyncio.sleep(0.2)
            return arm.angles()
        self.assertLess(run(body)[3], 25)               # stopped short of the goal


class FaultyBus(SimBus):
    """A simulated bus whose first joint reports a fault once it is powered."""

    async def exchange(self, commands, dt):
        out = await super().exchange(commands, dt)
        first = min(out)
        if commands[first] is not None:
            out[first] = AxisState(out[first].position, 0.0, 0.0, MODE_FAULT, 33, False)
        return out


class Faults(unittest.TestCase):
    def test_a_controller_fault_stops_the_arm(self):
        async def go():
            arm = Arm(CFG, FaultyBus(config.sim_start(CFG)))
            await arm.start()
            try:
                with self.assertRaises(Refusal) as r:
                    await arm.move([10, -120, 60, -30])
                return r.exception, arm.snapshot()
            finally:
                await arm.cycle.stop()
        fault, snap = asyncio.run(go())
        self.assertEqual((fault.code, fault.params), ("fault", {"joint": "J1", "fault": 33}))
        self.assertEqual((snap["powered"], snap["fault"]["code"]), (False, "fault"))

    def test_a_silent_controller_is_reported_at_start(self):
        class Deaf(SimBus):
            async def exchange(self, commands, dt):
                out = await super().exchange(commands, dt)
                out.pop(max(out))
                return out

        async def go():
            with self.assertRaises(Refusal) as r:
                await Arm(CFG, Deaf(config.sim_start(CFG))).start()
            return r.exception
        fault = asyncio.run(go())
        self.assertEqual((fault.code, fault.params), ("no_answer", {"joints": ["J4"]}))
