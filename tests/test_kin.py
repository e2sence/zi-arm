"""Run:  python3 -m unittest discover -s tests   (from the control folder)"""
import asyncio
import json
import math
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from zi_arm import kin                       # noqa: E402
from zi_arm.arm import Arm, ArmError, travel_time   # noqa: E402
from zi_arm.bus import SimBus                # noqa: E402

CFG = json.load(open(os.path.join(ROOT, "arm.example.json"), encoding="utf-8"))
G = CFG["geometry"]
LIMITS = [(j["min"], j["max"]) for j in CFG["joints"]]


class Kinematics(unittest.TestCase):
    def test_round_trip_over_the_field(self):
        f = CFG["field"]
        lo, hi = kin.z_range(G, -30, 30)
        for ix in range(7):
            for iy in range(7):
                for z in (lo + 0.5, 150, 185.4, 220, hi - 0.5):
                    x, y = f["x0"] + ix * f["size"] / 6, -f["size"] / 2 + iy * f["size"] / 6
                    q = kin.ik(x, y, z, 0.0, G, LIMITS)
                    p = kin.fk(q, G)
                    for got, want in zip(p, (x, y, z, 0.0)):
                        self.assertAlmostEqual(got, want, places=6)

    def test_yaw(self):
        for yaw in (-90, -30, 20, 90):
            q = kin.ik(300, 20, 200, yaw, G)
            p = kin.fk(q, G)
            self.assertAlmostEqual(p[0], 300, places=6)
            self.assertAlmostEqual(p[1], 20, places=6)
            self.assertAlmostEqual(p[3], yaw, places=6)

    def test_matches_the_cad_check(self):
        # numbers printed by the CAD source's own ik() for the same poses
        for pose, want in (((430, 0, 225), (58.892862, -117.785725, 58.892862, 15.307541)),
                           ((280, -150, 111), (7.898282, -132.890191, 124.991909, -29.735713)),
                           ((580, 150, 259), (38.719904, -35.492190, -3.227714, 29.384409))):
            q = kin.ik(pose[0], pose[1], pose[2], 0.0, G)
            for got, w in zip(q, want):
                self.assertAlmostEqual(got, w, places=5)

    def test_lift_moves_the_lens_sideways(self):
        # the reason height and XY are solved together: same joints, other lift angle
        q = kin.ik(430, 0, 185.4, 0.0, G)
        p = kin.fk(q[:3] + [30.0], G)
        self.assertAlmostEqual(430 - p[0], 150 * (1 - math.cos(math.radians(30))), places=6)

    def test_unreachable(self):
        with self.assertRaises(kin.KinError):
            kin.ik(900, 0, 200, 0.0, G)
        with self.assertRaises(kin.KinError):
            kin.ik(430, 0, 400, 0.0, G)
        with self.assertRaises(kin.KinError):
            kin.ik(430, 0, 100, 0.0, G, LIMITS)          # below the lift's lower limit

    def test_geometry_matches_the_model(self):
        m = json.load(open(os.path.join(ROOT, "web", "meshes.json")))[0]["meta"]
        self.assertEqual((m["L1"], m["L2"], m["LP"], m["lens_ahead0"]),
                         (G["L1"], G["L2"], G["lift_bar"], G["lens_ahead"]))
        self.assertAlmostEqual(m["Z_POST"] + m["ZA"] - m["lens_below"], G["lens_height"], places=6)


class Motion(unittest.TestCase):
    def run_arm(self, body):
        async def go():
            cfg = json.loads(json.dumps(CFG))
            cfg["rate_hz"] = 200
            for j in cfg["joints"]:                       # fast, so the test takes a moment
                j["velocity"], j["accel"] = 4.0, 40.0
            cfg["settle_s"] = 0.02
            arm = Arm(cfg, SimBus(cfg))
            await arm.start()
            try:
                return await body(arm)
            finally:
                arm.targets = None
                arm._task.cancel()
        return asyncio.run(go())

    def test_move_to_arrives(self):
        async def body(arm):
            await arm.move_to(500, -100, 240)
            return arm.pose()
        x, y, z, yaw = self.run_arm(body)
        self.assertAlmostEqual(x, 500, delta=0.5)
        self.assertAlmostEqual(y, -100, delta=0.5)
        self.assertAlmostEqual(z, 240, delta=0.5)
        self.assertAlmostEqual(yaw, 0, delta=0.2)

    def watched(self, target):
        async def body(arm):
            seen = []

            async def watch():
                while True:
                    seen.append(arm.angles())
                    await asyncio.sleep(0.002)
            w = asyncio.ensure_future(watch())
            await arm.move_to(*target)
            w.cancel()
            return seen
        return self.run_arm(body)

    def test_low_move_goes_straight(self):
        # starts with the lift at -30 and ends low; the head turn stays clear of link 2,
        # so the arm must not lift on the way
        end = kin.ik(500, 100, 120, 0.0, G)
        seen = self.watched((500, 100, 120))
        self.assertLess(max(q[3] for q in seen), max(-30.0, end[3]) + 1.0)

    def test_goes_round_link_2(self):
        # from low down to the near corner the head turn enters the sector where the phone
        # meets link 2: the arm must be up before it gets there
        tr = CFG["travel"]
        seen = self.watched((280, -150, 140))
        self.assertGreater(max(q[2] for q in seen), tr["clear"][1])
        for q in seen:
            if q[3] < tr["above"] - 1.0:
                self.assertLess(q[2], tr["clear"][1], "head in link 2 with the lift low: %s" % q)

    def test_pose_inside_link_2_refused(self):
        async def body(arm):
            with self.assertRaises(ArmError):
                await arm.move_to(280, -150, 111)
            await arm.move_to(280, -150, 140)            # the same spot, higher: fine
        self.run_arm(body)

    def test_limits_refused(self):
        async def body(arm):
            with self.assertRaises(ArmError):
                await arm.move([0, 0, 0, 45])
            with self.assertRaises(ArmError):
                await arm.move_to(900, 0, 200)
        self.run_arm(body)

    def test_joints_arrive_together(self):
        self.assertAlmostEqual(travel_time(0.25, 0.15, 0.25), 0.25 / 0.15 + 0.15 / 0.25)
        t, v, a = travel_time(0.05, 0.2, 0.5), 0.2, 0.5
        k = t / 3.0                                       # slowed to a 3 s move
        self.assertAlmostEqual(travel_time(0.05, v * k, a * k * k), 3.0)


if __name__ == "__main__":
    unittest.main()
