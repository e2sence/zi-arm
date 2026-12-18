"""The arm on a simulated bus: moves, motors, faults."""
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
G = CFG["geometry"]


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
            await arm.move_to(500, -100)
            return arm.pose(), arm.snapshot()
        (x, y, yaw), snap = run(body)
        self.assertAlmostEqual(x, 500, delta=0.5)
        self.assertAlmostEqual(y, -100, delta=0.5)
        self.assertAlmostEqual(yaw, 0, delta=0.2)
        self.assertEqual((snap["busy"], snap["powered"], snap["fault"]), (False, True, None))

    def test_a_move_ends_at_the_planned_angles(self):
        end = kin.ik(280, -150, 0.0, G)
        seen = run(lambda arm: watched(arm, arm.move_to(280, -150)))
        self.assertGreater(len(seen), 5)
        for got, want in zip(seen[-1], end):
            self.assertAlmostEqual(got, want, delta=0.5)

    def test_refusals(self):
        async def body(arm):
            before = arm.angles()
            for work, code in ((arm.move([0, 0, 175]), "joint_limit"), (arm.move_to(900, 0), "out_of_reach"),
                               (arm.move([0, 0]), "bad_command"), (arm.move([0, 0, 0, 0]), "bad_command")):
                with self.assertRaises(Refusal) as r:
                    await work
                self.assertEqual(r.exception.code, code)
            return before, arm.angles()
        before, after = run(body)
        self.assertEqual(before, after)                 # a refused move moves nothing

    def test_a_joint_left_alone_stays_off(self):
        async def body(arm):
            start = arm.angles()
            await arm.move([None, None, 20])
            return start, arm.angles(), arm.targets()
        start, end, targets = run(body)
        self.assertEqual(start[:2], end[:2])
        self.assertAlmostEqual(end[2], 20, delta=0.5)
        self.assertEqual([t is None for t in targets], [True, True, False])


class Stuck(SimBus):
    """A simulated bus whose last joint stops short of every target, as one too weak for its load."""

    async def exchange(self, commands, dt):
        last = max(commands)
        if commands[last] is not None:
            commands = dict(commands)
            commands[last] = commands[last]._replace(position=commands[last].position - 0.01)
        return await super().exchange(commands, dt)


class Motors(unittest.TestCase):
    def test_grip_limp_hold_hand(self):
        async def body(arm):
            out = {"off": arm.targets()}
            arm.grip()
            out["grip"] = arm.targets()
            arm.hand([10, -90, 5])                      # motors on: a hand moves nothing
            await asyncio.sleep(0.02)
            out["held"] = arm.angles()
            arm.limp()
            out["limp"] = arm.targets()
            arm.hand([10, -90, 5])
            await asyncio.sleep(0.02)
            out["hand"] = arm.angles()
            return out
        out = run(body)
        self.assertEqual(out["off"], [None] * 3)
        self.assertTrue(all(t is not None for t in out["grip"]))
        self.assertEqual(out["limp"], [None] * 3)       # nothing carries weight: every motor lets go
        for got, want in zip(out["held"], (60, -120, 60)):
            self.assertAlmostEqual(got, want, delta=0.01)
        for got, want in zip(out["hand"], (10, -90, 5)):
            self.assertAlmostEqual(got, want, delta=0.01)

    def test_hold_stops_a_move(self):
        async def body(arm):
            arm.grip()
            task = asyncio.ensure_future(arm.move([60, -120, -60]))
            await asyncio.sleep(0.03)
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            arm.hold()
            await asyncio.sleep(0.2)
            return arm.angles()
        self.assertGreater(run(body)[2], -55)           # stopped short of the goal

    def test_a_move_that_does_not_arrive_lets_go_of_the_arm(self):
        async def go():
            arm = Arm(CFG, Stuck(config.sim_start(CFG)))
            await arm.start()
            try:
                with self.assertRaises(Refusal) as r:
                    await arm.move([50, -110, 40], timeout=0.3)
                return r.exception, arm.targets()
            finally:
                await arm.cycle.stop()
        refusal, targets = asyncio.run(go())
        self.assertEqual((refusal.code, targets), ("move_timeout", [None] * 3))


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
                    await arm.move([10, -120, 60])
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
        self.assertEqual((fault.code, fault.params), ("no_answer", {"joints": ["J3"]}))
