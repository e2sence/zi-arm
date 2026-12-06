"""Setting up the joints: zeros and directions, in the arm, through the commands, into the file."""
import asyncio
import unittest

from tests.helpers import MemoryStore, run, settings
from zi_arm.app import commands
from zi_arm.app.programs import Programs
from zi_arm.app.session import Session
from zi_arm.core.joints import Joints
from zi_arm.domain.errors import Refusal


class JointMaths(unittest.TestCase):
    def setUp(self):
        self.j = Joints([{"name": "J1", "id": 1, "min": -170, "max": 170, "sign": 1, "zero": 0.0}])

    def test_zero_makes_the_position_read_as_the_declared_angle(self):
        self.j.set_zero(0, 0.3125)
        self.assertAlmostEqual(self.j.degrees(self.j.cfg[0], 0.3125), 0.0)
        self.assertAlmostEqual(self.j.degrees(self.j.cfg[0], 0.3125 + 0.25), 90.0)
        self.j.set_zero(0, 0.3125, angle=45.0)
        self.assertAlmostEqual(self.j.degrees(self.j.cfg[0], 0.3125), 45.0)

    def test_flip_keeps_the_present_angle_and_reverses_the_count(self):
        self.j.set_zero(0, 0.1)
        here = 0.1 + 30 / 360.0
        self.j.flip(0, here)
        self.assertEqual(self.j.cfg[0]["sign"], -1)
        self.assertAlmostEqual(self.j.degrees(self.j.cfg[0], here), 30.0)
        self.assertAlmostEqual(self.j.degrees(self.j.cfg[0], here + 10 / 360.0), 20.0)
        self.assertAlmostEqual(self.j.turns(self.j.cfg[0], 20.0), here + 10 / 360.0)

    def test_calibration_lists_what_set_up_decides(self):
        self.assertEqual(self.j.calibration(), [{"name": "J1", "id": 1, "zero": 0.0, "sign": 1}])


def station(body, store=None):
    async def with_arm(arm):
        s = Session(arm, Programs(MemoryStore()), True, settings=store)

        async def do(**msg):
            reply = await commands.execute(s, msg)
            while s.moving():
                await asyncio.sleep(0.005)
            await asyncio.sleep(0.02)
            return reply
        return await body(s, do)
    return run(with_arm)


class SetUp(unittest.TestCase):
    def test_declaring_a_pose_changes_the_reading_and_moves_nothing(self):
        async def body(s, do):
            before = s.arm.cycle.state[1].position
            reply = await do(op="zero", at=[0, 0, 0, 0])
            return before, s.arm.cycle.state[1].position, s.state()["q"], reply
        before, after, q, reply = station(body)
        self.assertEqual(before, after)
        for angle in q:
            self.assertAlmostEqual(angle, 0.0, delta=1e-6)
        self.assertEqual((reply["saved"], [j["name"] for j in reply["joints"]]), (False, ["J1", "J2", "J3", "J4"]))
        self.assertAlmostEqual(reply["joints"][0]["zero"], 60 / 360.0, places=5)       # it woke up at 60 degrees

    def test_one_joint_at_a_given_angle(self):
        async def body(s, do):
            await do(op="zero", at=[None, -90, None, None])
            return s.state()["q"]
        q = station(body)
        self.assertAlmostEqual(q[0], 60.0, delta=1e-6)
        self.assertAlmostEqual(q[1], -90.0, delta=1e-6)

    def test_after_zeroing_moves_go_by_the_new_angles(self):
        async def body(s, do):
            start = s.arm.cycle.state[1].position
            await do(op="zero", at=[0, -120, 0, 0])
            await do(op="power")
            await do(op="joints", q=[10, -120, 0, 0])
            return s.arm.cycle.state[1].position - start, s.state()["q"][0]
        moved, angle = station(body)
        self.assertAlmostEqual(moved, 10 / 360.0, delta=0.5 / 360.0)
        self.assertAlmostEqual(angle, 10.0, delta=0.5)

    def test_flip(self):
        async def body(s, do):
            reply = await do(op="flip", joint=0)
            await do(op="power")
            start = s.arm.cycle.state[1].position
            await do(op="joints", q=[70, None, None, None])
            return reply, s.state()["q"][0], s.arm.cycle.state[1].position - start
        reply, angle, moved = station(body)
        self.assertEqual(reply["joints"][0]["sign"], -1)
        self.assertAlmostEqual(angle, 70.0, delta=0.5)
        self.assertAlmostEqual(moved, -10 / 360.0, delta=0.5 / 360.0)   # the same angle is now the other way round

    def test_the_result_is_written_into_the_settings_file_and_nothing_else_changes(self):
        document = settings(fast=False)
        store = MemoryStore(document)

        async def body(s, do):
            return await do(op="zero", at=[0, 0, 0, 0]), await do(op="flip", joint=2)
        first, second = station(body, store)
        self.assertTrue(first["saved"] and second["saved"])
        saved = store.data
        self.assertEqual([j["sign"] for j in saved["joints"]], [1, 1, -1, 1])
        self.assertAlmostEqual(saved["joints"][1]["zero"], -120 / 360.0, places=5)
        for j in saved["joints"]:
            j.pop("zero"), j.pop("sign")
        for j in document["joints"]:
            j.pop("zero"), j.pop("sign")
        self.assertEqual(saved, document)

    def test_refusals(self):
        async def body(s, do):
            out = []
            for msg in ({"op": "zero", "at": [None, None, None, None]}, {"op": "zero", "at": [0, 0]},
                        {"op": "zero", "at": [0, 0, 0, 45]}, {"op": "flip", "joint": 7}, {"op": "flip"}):
                with self.assertRaises(Refusal) as r:
                    await commands.execute(s, msg)
                out.append(r.exception.code)
            await commands.execute(s, {"op": "power"})
            await commands.execute(s, {"op": "joints", "q": [0, -120, 60, 30]})
            for msg in ({"op": "zero", "at": [0, 0, 0, 0]}, {"op": "flip", "joint": 0}):
                with self.assertRaises(Refusal) as r:
                    await commands.execute(s, msg)
                out.append(r.exception.code)
            out.append(s.moving())                      # the refused set-up did not stop the move
            await s.stop_motion()
            return out
        self.assertEqual(station(body), ["bad_command", "bad_command", "joint_limit", "bad_command", "bad_command",
                                         "busy", "busy", True])


class Controllers(unittest.TestCase):
    """What the page's Controllers tab reads: wiring in hello, answers and raw positions in the state."""

    def test_hello_tells_ids_and_ports_and_the_state_counts_answers(self):
        async def body(arm):
            s = Session(arm, Programs(MemoryStore()), True)
            await asyncio.sleep(0.1)
            hello, before = s.hello(), s.state()
            await commands.execute(s, {"op": "recount"})
            return hello, before, s.state()
        hello, before, after = run(body)
        self.assertEqual([(j["id"], j["port"]) for j in hello["joints"]], [(1, 1), (2, 1), (3, 2), (4, 2)])
        self.assertEqual((hello["rate_hz"], hello["watchdog_ms"]), (200, 500))
        self.assertGreater(before["asked"], 3)
        self.assertTrue(all(j["heard"] == before["asked"] for j in before["joints"]))
        self.assertAlmostEqual(before["joints"][0]["turns"], 60 / 360, places=3)
        self.assertLess(after["asked"], before["asked"])
