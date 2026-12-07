"""Where a controller lets its joint go, in the joint's degrees, beside the range the page uses (D31)."""
import unittest

from tests.test_setup import station


class Reach(unittest.TestCase):
    def test_the_controllers_limits_are_shown_in_the_joints_degrees_beside_its_range(self):
        low, high = "servopos.position_min", "servopos.position_max"

        async def body(s, do):
            bus = s.arm.cycle.bus
            await bus.write_settings(1, {low: -0.264, high: 0.264})
            await bus.write_settings(2, {low: -0.3, high: 0.4})
            await bus.write_settings(3, {low: None, high: None})        # a controller with no limits set
            s.arm.joints.cfg[0].update(sign=-1, zero=-0.2446, min=-90, max=90)      # zeroed from the page, off centre
            s.arm.joints.cfg[1].update(sign=-1, zero=0.0, min=-90, max=90)
            return (await do(op="conf_read"))["controllers"]
        got = station(body)
        self.assertEqual(got[0]["reach"], {"from": -183.1, "to": 7.0, "min": -90, "max": 90, "inside": False})
        self.assertEqual(got[1]["reach"], {"from": -144.0, "to": 108.0, "min": -90, "max": 90, "inside": True})
        self.assertEqual((got[2]["reach"]["from"], got[2]["reach"]["to"], got[2]["reach"]["inside"]), (None, None, True))
