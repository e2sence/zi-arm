"""What every bus must do, whatever is behind it. The same checks run against the simulation
always, and against the moteus bus on the Pi when ZI_HARDWARE=1 (the arm must be free to move:
the test turns the first joint by two degrees and back)."""
import asyncio
import os
import unittest

from tests.helpers import settings
from zi_arm import config
from zi_arm.core.motion import ARRIVE_CYCLES
from zi_arm.core.ports import AxisState, Command, MODE_POSITION, MODE_STOPPED, Pushable
from zi_arm.drivers.sim import SimBus


class BusContract:
    """Mixed into a TestCase that provides make_bus() and self.ids."""

    def drive(self, body):
        async def go():
            bus = self.make_bus()
            try:
                return await body(bus)
            finally:
                await bus.exchange({i: None for i in self.ids}, 0.02)
                await bus.close()
        return asyncio.run(go())

    def test_every_controller_answers_with_a_full_state(self):
        async def body(bus):
            return await bus.exchange({i: None for i in self.ids}, 0.02)
        got = self.drive(body)
        self.assertEqual(sorted(got), sorted(self.ids))
        for state in got.values():
            self.assertIsInstance(state, AxisState)
            self.assertEqual(state.mode, MODE_STOPPED)

    def test_a_commanded_joint_arrives_and_reports_done(self):
        first = self.ids[0]

        async def body(bus):
            start = (await bus.exchange({i: None for i in self.ids}, 0.02))[first].position
            goal = start + 2.0 / 360.0
            # "done" in the first answers after a new target still speaks of the old one: a real
            # controller needs a few exchanges to take the command up (core/motion.py waits the same)
            for k in range(400):
                cmds = {i: None for i in self.ids}
                cmds[first] = Command(goal, 0.05, 0.2, 0.5)
                state = (await bus.exchange(cmds, 0.02))[first]
                await asyncio.sleep(0.02 if os.environ.get("ZI_HARDWARE") else 0)
                if k >= ARRIVE_CYCLES and state.done:
                    break
            back = Command(start, 0.05, 0.2, 0.5)
            for k in range(400):
                cmds = {i: None for i in self.ids}
                cmds[first] = back
                home = (await bus.exchange(cmds, 0.02))[first]
                if k >= ARRIVE_CYCLES and home.done:
                    break
                await asyncio.sleep(0.02 if os.environ.get("ZI_HARDWARE") else 0)
            return goal, state
        goal, state = self.drive(body)
        self.assertTrue(state.done)
        self.assertEqual(state.mode, MODE_POSITION)
        self.assertAlmostEqual(state.position, goal, delta=0.5 / 360.0)

    def test_motion_respects_the_speed_limit(self):
        first = self.ids[0]

        async def body(bus):
            start = (await bus.exchange({i: None for i in self.ids}, 0.02))[first].position
            fastest = 0.0
            for _ in range(60):
                cmds = {i: None for i in self.ids}
                cmds[first] = Command(start + 1.0 / 360.0, 0.02, 0.2, 0.5)
                fastest = max(fastest, abs((await bus.exchange(cmds, 0.02))[first].velocity))
                await asyncio.sleep(0.02 if os.environ.get("ZI_HARDWARE") else 0)
            return fastest
        self.assertLessEqual(self.drive(body), 0.02 * 1.25)


class SimBusContract(BusContract, unittest.TestCase):
    def setUp(self):
        self.cfg = settings()
        self.ids = [j["id"] for j in self.cfg["joints"]]

    def make_bus(self):
        return SimBus(config.sim_start(self.cfg))

    def test_a_hand_can_push_it(self):
        bus = self.make_bus()
        self.assertIsInstance(bus, Pushable)
        bus.push(self.ids[0], 0.25)
        got = asyncio.run(bus.exchange({self.ids[0]: None}, 0.02))
        self.assertEqual(got[self.ids[0]].position, 0.25)


@unittest.skipUnless(os.environ.get("ZI_HARDWARE") == "1", "needs the arm: run on the Pi with ZI_HARDWARE=1")
class MoteusBusContract(BusContract, unittest.TestCase):
    def setUp(self):
        self.cfg = config.load()
        self.bus_map, self.ids = config.wiring(self.cfg)        # the controllers that are installed

    def make_bus(self):
        from zi_arm.drivers.moteus import MoteusBus
        return MoteusBus(self.bus_map, self.ids)
