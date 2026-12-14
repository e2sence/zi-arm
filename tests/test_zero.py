"""Declaring a joint's zero zeroes its controller too, so the controller's limits of travel lie
about the same zero as the page's range (docs/DECISIONS.md, D35)."""
import asyncio
import unittest

from tests.helpers import MemoryStore, settings
from tests.test_setup import station
from tests import test_tuning
from zi_arm import config
from zi_arm.app import commands
from zi_arm.app.programs import Programs
from zi_arm.app.session import Session
from zi_arm.core.arm import Arm
from zi_arm.domain.errors import Refusal
from zi_arm.drivers.sim import SimBus
from zi_arm.drivers.split import SplitBus

LOW, HIGH = "servopos.position_min", "servopos.position_max"


class Deaf(SimBus):
    """Controller 3 stops answering its console."""

    async def set_output(self, cid, turns):
        if cid == 3:
            raise asyncio.TimeoutError()
        await super().set_output(cid, turns)


def on(bus_of, body, cfg=None, store=None):
    async def go():
        c = cfg or settings()
        arm = Arm(c, bus_of(c))
        await arm.start()
        try:
            return await body(Session(arm, Programs(MemoryStore()), True, settings=store), arm)
        finally:
            arm.cycle.targets = None
            await arm.cycle.stop()
    return asyncio.run(go())


class ZeroInTheController(unittest.TestCase):
    def test_the_controller_counts_from_the_joints_zero_by_the_joints_sign(self):
        async def body(s, do):
            await do(op="flip", joint=1)                                  # the elbow counts the other way
            await do(op="zero", at=[30, -90, None, None])
            bus = s.arm.cycle.bus
            return bus.pos[1], bus.pos[2], bus.pos[3], [j["zero"] for j in s.arm.joints.cfg], s.state()["q"][:2]
        shoulder, elbow, head, zeros, q = station(body)
        self.assertAlmostEqual(shoulder, 30 / 360.0)
        self.assertAlmostEqual(elbow, 90 / 360.0)
        self.assertAlmostEqual(head, 60 / 360.0)                          # left alone: where it woke up
        self.assertEqual(zeros[:2], [0.0, 0.0])
        self.assertAlmostEqual(q[0], 30.0, delta=1e-6)
        self.assertAlmostEqual(q[1], -90.0, delta=1e-6)

    def test_the_controllers_limits_then_lie_about_the_declared_zero(self):
        """What went wrong on the station: zero declared on the page, the limits left about the old one;
        with these numbers the controller would have let the joint go from -155 to 35 degrees."""
        async def body(s, do):
            await s.arm.cycle.bus.write_settings(1, {LOW: -0.264, HIGH: 0.264})
            await do(op="zero", at=[0, None, None, None])                 # it woke up at 60 degrees
            return (await do(op="conf_read"))["controllers"][0]["reach"]
        reach = station(body)
        self.assertEqual((reach["from"], reach["to"]), (-95.0, 95.0))

    def test_a_motor_that_is_on_is_a_refusal_and_nothing_is_zeroed(self):
        async def body(s, do):
            await do(op="power")
            before = dict(s.arm.cycle.bus.pos), s.state()["q"]
            codes = []
            for msg in ({"op": "zero", "at": [0, 0, 0, 0]}, {"op": "flip", "joint": 0}):
                with self.assertRaises(Refusal) as r:
                    await commands.execute(s, msg)
                codes.append((r.exception.code, r.exception.params))
            return codes, before, (dict(s.arm.cycle.bus.pos), s.state()["q"])
        codes, before, after = station(body)
        self.assertEqual(codes, [("motor_on", {"joint": "J1"})] * 2)
        self.assertEqual(before, after)

    def test_a_joint_that_is_not_installed_keeps_its_zero_in_the_file(self):
        cfg = settings()
        cfg["joints"][3]["absent"] = True
        store = MemoryStore(cfg)

        def bus(c):
            start = config.sim_start(c)
            return SplitBus(SimBus({i: start[i] for i in (1, 2, 3)}), SimBus({4: start[4]}), [4])

        async def body(s, arm):
            await commands.execute(s, {"op": "zero", "at": [0, None, None, 10]})
            return arm.cycle.bus._installed.pos[1], arm.cycle.bus._stand_in.pos[4]
        shoulder, lift = on(bus, body, cfg, store)
        self.assertEqual(shoulder, 0.0)
        self.assertAlmostEqual(lift, -30 / 360.0)                         # the stand-in was not touched
        self.assertAlmostEqual(store.data["joints"][3]["zero"], -40 / 360.0, places=5)
        self.assertEqual(store.data["joints"][0]["zero"], 0.0)

    def test_a_controller_silent_part_of_the_way_leaves_the_file_true_to_the_controllers(self):
        store = MemoryStore(settings())

        async def body(s, arm):
            with self.assertRaises(Refusal) as r:
                await commands.execute(s, {"op": "zero", "at": [0, 0, 0, 0]})
            return r.exception.code, r.exception.params, dict(arm.cycle.bus.pos)
        code, params, pos = on(lambda c: Deaf(config.sim_start(c)), body, store=store)
        self.assertEqual((code, params), ("no_answer", {"joints": ["J3"]}))
        self.assertEqual((pos[1], pos[2]), (0.0, 0.0))                    # these two were zeroed before it
        zeros = [j["zero"] for j in store.data["joints"]]
        self.assertEqual(zeros[:2], [0.0, 0.0])
        self.assertAlmostEqual(zeros[2], settings()["joints"][2]["zero"])
        self.assertAlmostEqual(zeros[3], settings()["joints"][3]["zero"])


class MoteusZero(unittest.TestCase):
    setUp = test_tuning.MoteusSettings.setUp           # the vendor's library stood in for

    def test_the_real_bus_says_what_the_vendors_tool_says(self):
        asyncio.run(self.bus.set_output(2, -0.25))
        self.assertEqual(test_tuning.Console.said[-3:], [(2, "d cfg-set-output -0.25"), (2, "conf write"), (2, "d rezero -0.25")])
