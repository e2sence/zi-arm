"""A zero pose other than the straight arm: every joint reads zero in a working pose, and the
kinematics, the limits and the page's picture count from there (docs/DECISIONS.md, D37)."""
import unittest

from tests.helpers import MemoryStore, run, settings
from zi_arm import config
from zi_arm.app.programs import Programs
from zi_arm.app.session import Session
from zi_arm.domain import kin
from zi_arm.domain.errors import Refusal

STRAIGHT = settings(fast=False)["geometry"]
CENTRE = (430.0, 0.0, 185.4, 0.0)                      # the lens over the middle of the field, bars level
BENT = kin.ik(*CENTRE, STRAIGHT)                       # that pose in angles from the straight arm
G = dict(STRAIGHT, zero_pose=[round(a, 3) for a in BENT[:3]] + [10.0])   # and the lift's zero 10 degrees up


class ZeroPose(unittest.TestCase):
    def test_every_joint_reads_zero_in_the_zero_pose(self):
        x, y, z, yaw = kin.fk([0, 0, 0, 0], G)
        self.assertAlmostEqual(z, kin.lens_z(STRAIGHT, 10.0), places=6)
        back = kin.ik(x, y, z, yaw, G)
        for angle in back:
            self.assertAlmostEqual(angle, 0.0, places=5)

    def test_the_same_place_is_the_same_arm_whatever_the_zero(self):
        for pose in ((300, -140, 150, 0), (560, 120, 230, 0), (430, 0, 185.4, 30)):
            bent, straight = kin.ik(*pose, G), kin.ik(*pose, STRAIGHT)
            for b, s, zero in zip(bent, straight, G["zero_pose"]):
                self.assertAlmostEqual(kin.wrap(b + zero - s), 0.0, places=6)
            for got, want in zip(kin.fk(bent, G), pose):
                self.assertAlmostEqual(got, want, places=6)

    def test_the_field_is_covered_by_small_turns_either_way(self):
        """Why it is done: from the straight arm the elbow alone needs 161 degrees one way."""
        g, far = dict(G, zero_pose=G["zero_pose"][:3] + [0.0]), [0.0, 0.0, 0.0]
        for i in range(13):
            for k in range(13):
                for lift in (-30, 0, 30):
                    q = kin.ik(280 + 25 * i, -150 + 25 * k, kin.lens_z(g, lift), 0.0, g)
                    far = [max(f, abs(a)) for f, a in zip(far, q)]
        self.assertTrue(all(f < 86 for f in far), far)

    def test_limits_are_those_of_the_joints_readings(self):
        with self.assertRaises(Refusal) as r:
            kin.ik(280, 150, 185.4, 0.0, dict(G, zero_pose=G["zero_pose"][:3] + [0.0]), [(-60, 60)] * 3 + [(-30, 30)])
        self.assertEqual((r.exception.code, r.exception.params["joint"]), ("joint_limit", 1))

    def test_heights_count_from_the_lifts_zero(self):
        self.assertAlmostEqual(kin.lens_z(G, -10.0), STRAIGHT["lens_height"])
        self.assertAlmostEqual(kin.lift_for(G, STRAIGHT["lens_height"]), -10.0)

    def test_the_picture_from_above(self):
        points, turn = kin.plan([0, 0, 0, 0], dict(G, zero_pose=G["zero_pose"][:3] + [0.0]))
        self.assertEqual([round(v, 1) for v in points[3]], [430.0, 0.0])
        self.assertAlmostEqual(points[2][1], 0.0, places=2)             # the head's axis on the X axis: the phone looks along it
        self.assertAlmostEqual(turn[2], 0.0, places=2)
        self.assertAlmostEqual(turn[0], BENT[0], places=2)
        straight, along = kin.plan([0, 0, 0, 0], STRAIGHT)
        self.assertEqual((straight, along), ([(0.0, 0.0), (220.0, 0.0), (440.0, 0.0), (648.0, 0.0)], [0.0, 0.0, 0.0]))

    def test_the_page_is_told_the_zero_pose(self):
        async def body(arm):
            return Session(arm, Programs(MemoryStore()), True).hello()["zero"]
        zero = run(body)
        self.assertEqual(zero["points"], [[0.0, 0.0], [220.0, 0.0], [440.0, 0.0], [648.0, 0.0]])
        self.assertEqual((zero["turn"], zero["pose"]), ([0.0, 0.0, 0.0], [648.0, 0.0, 185.4, 0.0]))

    def test_the_settings_must_give_an_angle_for_each_joint(self):
        cfg = settings()
        cfg["geometry"]["zero_pose"] = [59.7, -119.4, 59.7, 0]
        config.check(cfg)
        for wrong in ([59.7, -119.4, 59.7], "bent", [1, 2, 3, "level"]):
            cfg["geometry"]["zero_pose"] = wrong
            self.assertRaises(config.ConfigError, config.check, cfg)
