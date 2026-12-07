"""Each joint's own speed and acceleration: the picture of a move, the commands, the file."""
import unittest

from tests.helpers import MemoryStore, settings
from tests.test_setup import station
from zi_arm import config
from zi_arm.app import commands
from zi_arm.domain import profile
from zi_arm.domain.errors import Refusal


class Shape(unittest.TestCase):
    def test_a_long_move_is_a_trapezoid(self):
        s = profile.shape(90.0, 60.0, 120.0)
        self.assertEqual((s["ramp"], s["peak"], s["time"]), (0.5, 60.0, 2.0))
        # the area under the trapezoid is the distance
        self.assertAlmostEqual(s["peak"] * (s["time"] - s["ramp"]), 90.0)

    def test_a_short_move_is_a_triangle_that_never_reaches_the_speed_limit(self):
        s = profile.shape(-7.5, 60.0, 120.0)
        self.assertAlmostEqual(s["ramp"], 0.25)
        self.assertAlmostEqual(s["peak"], 30.0)
        self.assertAlmostEqual(s["time"], 2 * s["ramp"])
        self.assertAlmostEqual(s["peak"] * s["ramp"], 7.5)

    def test_no_distance_takes_no_time_and_the_time_is_what_pacing_uses(self):
        self.assertEqual(profile.shape(0.0, 60.0, 120.0), {"time": 0.0, "ramp": 0.0, "peak": 0.0})
        self.assertEqual(profile.travel_time(90.0, 60.0, 120.0), 2.0)


class Pace(unittest.TestCase):
    def test_reading_gives_degrees_and_the_picture_of_a_move(self):
        async def body(s, do):
            s.arm.joints.cfg[0].update(velocity=0.15, accel=0.25)
            return await do(op="pace_read"), await do(op="pace_read", travel=5)
        long, short = station(body)
        self.assertEqual(long["travel"], 45.0)
        self.assertEqual([p["name"] for p in long["pace"]], ["J1", "J2", "J3", "J4"])
        j1 = long["pace"][0]
        self.assertEqual((j1["velocity"], j1["accel"], j1["peak"], j1["ramp"]), (54.0, 90.0, 54.0, 0.6))
        self.assertAlmostEqual(j1["time"], 45 / 54 + 0.6, places=3)
        self.assertLess(short["pace"][0]["peak"], 54.0)                 # too short to reach the limit

    def test_setting_changes_the_next_move_and_the_file_and_nothing_else(self):
        store = MemoryStore(settings(fast=False))

        async def body(s, do):
            reply = await do(op="pace_set", joint=1, velocity=90, accel=180, travel=90)
            return reply, s.arm.joints.own_pace()[2]
        reply, own = station(body, store)
        self.assertTrue(reply["saved"])
        self.assertEqual((reply["pace"][1]["velocity"], reply["pace"][1]["accel"], reply["pace"][1]["time"]), (90.0, 180.0, 1.5))
        self.assertEqual(own, (0.25, 0.5))
        self.assertEqual((store.data["joints"][1]["velocity"], store.data["joints"][1]["accel"]), (0.25, 0.5))
        before = settings(fast=False)
        for j in (0, 2, 3):
            self.assertEqual(store.data["joints"][j], before["joints"][j])

    def test_values_out_of_range_and_a_missing_joint_are_refused_and_change_nothing(self):
        async def body(s, do):
            before, out = s.arm.joints.own_pace(), []
            for bad in (dict(joint=0, velocity=0, accel=90), dict(joint=0, velocity=54, accel=1e6),
                        dict(joint=9, velocity=54, accel=90), dict(joint=0, velocity=54), dict(joint=0, velocity=54, accel=90, travel=0)):
                try:
                    await do(op="pace_set", **bad)
                except Refusal as r:
                    out.append((r.code, r.params["field"]))
            return out, before == s.arm.joints.own_pace()
        out, unchanged = station(body)
        self.assertEqual(out, [("bad_command", "velocity"), ("bad_command", "accel"), ("bad_command", "joint"),
                               ("bad_command", "accel"), ("bad_command", "travel")])
        self.assertTrue(unchanged)

    def test_not_while_the_arm_moves(self):
        async def body(s, do):
            await do(op="power")
            await commands.execute(s, {"op": "joints", "q": [s.state()["q"][0] + 10, None, None, None]})    # still on its way
            try:
                await do(op="pace_set", joint=0, velocity=54, accel=90)
            except Refusal as r:
                return r.code
        self.assertEqual(station(body, MemoryStore(settings(fast=False))), "busy")

    def test_the_settings_file_must_give_speeds_above_zero(self):
        cfg = settings()
        cfg["joints"][0]["accel"] = 0
        self.assertRaises(config.ConfigError, config.check, cfg)
