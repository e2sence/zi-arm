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
        for ix in range(7):
            for iy in range(7):
                for yaw in (-10.0, 0.0, 10.0):
                    x, y = f["x0"] + ix * f["size"] / 6, -f["size"] / 2 + iy * f["size"] / 6
                    pose = kin.fk(kin.ik(x, y, yaw, G, LIMITS), G)
                    for got, want in zip(pose, (x, y, yaw)):
                        self.assertAlmostEqual(got, want, places=6)

    def test_yaw(self):
        for yaw in (-90, -30, 20, 90):
            pose = kin.fk(kin.ik(300, 20, yaw, G), G)
            self.assertAlmostEqual(pose[0], 300, places=6)
            self.assertAlmostEqual(pose[1], 20, places=6)
            self.assertAlmostEqual(pose[2], yaw, places=6)

    def test_matches_the_cad_source(self):
        # angles printed by the CAD source's own solver for the same points. That arm had a lift
        # (its fourth angle): bars of 150 mm, the lens 58 mm ahead of their end
        for point, want in (((430, 0), (58.892862, -117.785725, 58.892862, 15.307541)),
                            ((280, -150), (7.898282, -132.890191, 124.991909, -29.735713)),
                            ((580, 150), (38.719904, -35.492190, -3.227714, 29.384409))):
            g = dict(G, lens_ahead=150.0 * math.cos(math.radians(want[3])) + 58.0)
            for got, w in zip(kin.ik(point[0], point[1], 0.0, g), want):
                self.assertAlmostEqual(got, w, places=5)

    def test_refusals_carry_codes(self):
        for x, y, limits, code in ((900, 0, None, "out_of_reach"), (280, -150, [(-60, 60)] * 3, "joint_limit")):
            with self.assertRaises(Refusal) as r:
                kin.ik(x, y, 0.0, G, limits)
            self.assertEqual(r.exception.code, code)
        with self.assertRaises(Refusal) as r:
            kin.ik(900, 0, 0.0, G)
        self.assertGreater(r.exception.params["over"], 200)

    def test_too_close_when_links_differ(self):
        g = dict(G, L1=220.0, L2=100.0)
        with self.assertRaises(Refusal) as r:
            kin.ik(g["lens_ahead"] + 50, 0, 0.0, g)
        self.assertEqual(r.exception.code, "too_close")

    def test_wrap(self):
        self.assertEqual(kin.wrap(190), -170)
        self.assertEqual(kin.wrap(-190), 170)
        self.assertEqual(kin.wrap(45), 45)

    def test_geometry_matches_the_page_model(self):
        """The page's model is still the arm with the lift (docs/DEBT.md, 21): drawn with its bars set
        so that the lens is at lens_height, it must put the lens where the kinematics does."""
        with open(os.path.join(ROOT, "web", "meshes.json")) as f:
            m = json.load(f)[0]["meta"]
        self.assertEqual((m["L1"], m["L2"]), (G["L1"], G["L2"]))
        bars = math.asin((G["lens_height"] - (m["Z_POST"] + m["ZA"] - m["lens_below"])) / m["LP"])
        self.assertAlmostEqual(m["LP"] * math.cos(bars) + m["lens_ahead0"], G["lens_ahead"], delta=0.05)
