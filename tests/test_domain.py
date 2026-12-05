"""Motion timing, the self-collision envelope, program steps."""
import unittest

from zi_arm.domain import profile, steps
from zi_arm.domain.envelope import Envelope
from zi_arm.domain.errors import Refusal

TRAVEL = {"joint": 3, "above": -25, "turn": 2, "clear": [-151, 120]}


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


class EnvelopeRoutes(unittest.TestCase):
    def setUp(self):
        self.e = Envelope(TRAVEL)

    def test_clear_head_turn_goes_straight_even_low(self):
        self.assertEqual(self.e.route([60, -120, 60, -30], [20, -80, 60, -28]), [([20, -80, 60, -28], True)])

    def test_high_lift_goes_straight_through_any_head_turn(self):
        self.assertEqual(self.e.route([0, 0, 0, 0], [10, -130, 125, 10]), [([10, -130, 125, 10], True)])

    def test_low_start_into_the_link_sector_lifts_first(self):
        legs = self.e.route([60, -120, 60, -30], [8, -133, 125, -17])
        self.assertEqual(legs, [([None, None, None, -25], False), ([8, -133, 125, -17], True)])

    def test_high_start_low_goal_travels_then_lowers(self):
        e = Envelope(dict(TRAVEL, clear=[-151, 60]))    # the sector lies between start and goal
        legs = e.route([0, 0, 100, 0], [0, 0, 0, -30])
        self.assertEqual(legs, [([0, 0, 0, -25], False), ([None, None, None, -30], True)])

    def test_low_to_low_through_the_sector_lifts_travels_lowers(self):
        e = Envelope({"joint": 3, "above": -25, "turn": 2})             # no clear sector: every turn detours
        legs = e.route([0, 0, 0, -30], [0, 0, 100, -28])
        self.assertEqual(legs, [([None, None, None, -25], False), ([0, 0, 100, -25], False),
                                ([None, None, None, -28], True)])

    def test_lift_only_move_is_one_leg(self):
        self.assertEqual(self.e.route([0, 0, 125, 0], [None, None, None, 10]), [([None, None, None, 10], True)])

    def test_pose_inside_the_link_is_refused(self):
        for turn in (125, -160):
            with self.assertRaises(Refusal) as r:
                self.e.route([0, 0, 0, 0], [0, 0, turn, -29])
            self.assertEqual((r.exception.code, r.exception.params), ("head_in_link", {"min_lift": -25}))
        self.e.check([0, 0, 119, -29])                  # just inside the clear sector
        self.e.check([0, 0, 125, -24])                  # in the sector but high enough

    def test_lowering_into_the_link_is_refused(self):
        with self.assertRaises(Refusal):
            self.e.route([0, 0, 125, 0], [None, None, None, -29])

    def test_without_clear_no_pose_is_refused(self):
        Envelope({"joint": 3, "above": -19}).check([0, 0, 170, -30])

    def test_without_settings_nothing_is_restricted(self):
        e = Envelope(None)
        self.assertEqual(e.route([0, 0, 0, -30], [10, 0, 170, -30]), [([10, 0, 170, -30], True)])


class Steps(unittest.TestCase):
    def test_clean_keeps_known_fields_as_numbers(self):
        self.assertEqual(steps.clean({"type": "move", "x": "450", "y": 0, "z": 160.04, "junk": 1, "label": "  a  "}),
                         {"type": "move", "x": 450.0, "y": 0.0, "z": 160.0, "yaw": 0.0, "label": "a"})
        self.assertEqual(steps.clean({"type": "shot", "zone": " 3 "}), {"type": "shot", "zone": 3})
        self.assertEqual(steps.clean({"type": "shot", "zone": "serial"}), {"type": "shot", "zone": "serial"})
        self.assertEqual(steps.clean({"type": "wait"}), {"type": "wait", "s": 1.0})
        self.assertEqual(steps.clean({"type": "park", "x": 1}), {"type": "park"})

    def test_bad_steps_name_the_field(self):
        for step, field in (({"type": "move", "x": 1, "y": 2}, "z"), ({"type": "move", "x": "a", "y": 2, "z": 3}, "x"),
                            ({"type": "shot"}, "zone"), ({"type": "wait", "s": -1}, "s"),
                            ({"type": "wait", "s": 601}, "s"), ({"type": "fly"}, "type"), ("move", "type")):
            with self.assertRaises(Refusal) as r:
                steps.clean(step)
            self.assertEqual((r.exception.code, r.exception.params["field"]), ("bad_step", field), step)
