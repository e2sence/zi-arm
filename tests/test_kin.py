import json
import math
import os
import unittest

from tests.helpers import ROOT, settings
from zi_arm.domain import kin
from zi_arm.domain.errors import Refusal

CFG = settings(fast=False)
G = CFG["geometry"]
LIMITS = [(j["min"], j["max"]) for j in CFG["joints"]]


class Kinematics(unittest.TestCase):
    def test_round_trip_over_the_field(self):
        f = CFG["field"]
        lo, hi = kin.lens_z(G, -30), kin.lens_z(G, 30)
        for ix in range(7):
            for iy in range(7):
                for z in (lo + 0.5, 150, G["lens_height"], 220, hi - 0.5):
                    x, y = f["x0"] + ix * f["size"] / 6, -f["size"] / 2 + iy * f["size"] / 6
                    pose = kin.fk(kin.ik(x, y, z, 0.0, G, LIMITS), G)
                    for got, want in zip(pose, (x, y, z, 0.0)):
                        self.assertAlmostEqual(got, want, places=6)

    def test_yaw(self):
        for yaw in (-90, -30, 20, 90):
            pose = kin.fk(kin.ik(300, 20, 200, yaw, G), G)
            self.assertAlmostEqual(pose[0], 300, places=6)
            self.assertAlmostEqual(pose[1], 20, places=6)
            self.assertAlmostEqual(pose[3], yaw, places=6)

    def test_matches_the_cad_source(self):
        # angles printed by the CAD source's own solver for the same poses
        for pose, want in (((430, 0, 225), (58.892862, -117.785725, 58.892862, 15.307541)),
                           ((280, -150, 111), (7.898282, -132.890191, 124.991909, -29.735713)),
                           ((580, 150, 259), (38.719904, -35.492190, -3.227714, 29.384409))):
            for got, w in zip(kin.ik(pose[0], pose[1], pose[2], 0.0, G), want):
                self.assertAlmostEqual(got, w, places=5)

    def test_lifting_moves_the_lens_sideways(self):
        # why height and XY are solved together: same joints, another lift angle
        q = kin.ik(430, 0, G["lens_height"], 0.0, G)
        x = kin.fk(q[:3] + [30.0], G)[0]
        self.assertAlmostEqual(430 - x, G["lift_bar"] * (1 - math.cos(math.radians(30))), places=6)

    def test_lift_for_inverts_lens_z(self):
        for angle in (-30, -12.5, 0, 29):
            self.assertAlmostEqual(kin.lift_for(G, kin.lens_z(G, angle)), angle, places=9)

    def test_refusals_carry_codes(self):
        for x, y, z, limits, code in ((900, 0, 200, None, "out_of_reach"), (430, 0, 400, None, "height_out_of_range"),
                                      (430, 0, 100, LIMITS, "joint_limit")):
            with self.assertRaises(Refusal) as r:
                kin.ik(x, y, z, 0.0, G, limits)
            self.assertEqual(r.exception.code, code)
        with self.assertRaises(Refusal) as r:
            kin.ik(900, 0, 200, 0.0, G)
        self.assertGreater(r.exception.params["over"], 200)

    def test_too_close_when_links_differ(self):
        g = dict(G, L1=220.0, L2=100.0)
        with self.assertRaises(Refusal) as r:
            kin.ik(g["lift_bar"] + g["lens_ahead"] + 50, 0, g["lens_height"], 0.0, g)
        self.assertEqual(r.exception.code, "too_close")

    def test_wrap(self):
        self.assertEqual(kin.wrap(190), -170)
        self.assertEqual(kin.wrap(-190), 170)
        self.assertEqual(kin.wrap(45), 45)

    def test_geometry_matches_the_page_model(self):
        with open(os.path.join(ROOT, "web", "meshes.json")) as f:
            m = json.load(f)[0]["meta"]
        self.assertEqual((m["L1"], m["L2"], m["LP"], m["lens_ahead0"]),
                         (G["L1"], G["L2"], G["lift_bar"], G["lens_ahead"]))
        self.assertAlmostEqual(m["Z_POST"] + m["ZA"] - m["lens_below"], G["lens_height"], places=6)
