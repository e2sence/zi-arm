"""Motion timing, program steps."""
import unittest

from zi_arm.domain import profile, steps
from zi_arm.domain.errors import Refusal


class Profile(unittest.TestCase):
    def test_travel_time(self):
        self.assertEqual(profile.travel_time(0, 1, 1), 0.0)
        self.assertAlmostEqual(profile.travel_time(0.25, 0.15, 0.25), 0.25 / 0.15 + 0.15 / 0.25)   # reaches full speed
        self.assertAlmostEqual(profile.travel_time(0.01, 1.0, 1.0), 0.2)                           # never does
        self.assertEqual(profile.travel_time(-0.25, 0.15, 0.25), profile.travel_time(0.25, 0.15, 0.25))

    def test_paced_joints_take_the_same_time(self):
        limits = {1: (0.15, 0.25), 2: (0.2, 0.5), 3: (0.08, 0.2)}
        dist = {1: 0.30, 2: -0.05, 3: 0.02}
        pace = profile.paced(dist, limits)
        slowest = max(profile.travel_time(dist[i], *limits[i]) for i in dist)
        for i in dist:
            self.assertAlmostEqual(profile.travel_time(dist[i], *pace[i]), slowest, places=6)
            self.assertLessEqual(pace[i][0], limits[i][0] + 1e-9)      # never faster than a joint's own limits
            self.assertLessEqual(pace[i][1], limits[i][1] + 1e-9)

    def test_paced_with_nothing_to_do(self):
        self.assertEqual(profile.paced({}, {}), {})
        self.assertEqual(profile.paced({1: 0.0}, {1: (0.2, 0.5)}), {1: (0.2, 0.5)})


class Steps(unittest.TestCase):
    def test_clean_keeps_known_fields_as_numbers(self):
        self.assertEqual(steps.clean({"type": "move", "x": "450", "y": 0, "junk": 1, "label": "  a  "}),
                         {"type": "move", "x": 450.0, "y": 0.0, "yaw": 0.0, "label": "a"})          # the height of the arm with a lift goes
        self.assertEqual(steps.clean({"type": "shot", "zone": " 3 "}), {"type": "shot", "zone": 3})
        self.assertEqual(steps.clean({"type": "shot", "zone": "serial"}), {"type": "shot", "zone": "serial"})
        self.assertEqual(steps.clean({"type": "wait"}), {"type": "wait", "s": 1.0})

    def test_bad_steps_name_the_field(self):
        for step, field in (({"type": "move", "x": 1}, "y"), ({"type": "move", "x": "a", "y": 2}, "x"), ({"type": "park"}, "type"),
                            ({"type": "shot"}, "zone"), ({"type": "wait", "s": -1}, "s"),
                            ({"type": "wait", "s": 601}, "s"), ({"type": "fly"}, "type"), ("move", "type")):
            with self.assertRaises(Refusal) as r:
                steps.clean(step)
            self.assertEqual((r.exception.code, r.exception.params["field"]), ("bad_step", field), step)
