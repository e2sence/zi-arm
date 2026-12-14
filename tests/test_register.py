"""A program fitted to the board by its marks: the arm goes round them against a service that
says where each zone lies in the frame."""
import asyncio
import math
import unittest

from tests.helpers import MemoryStore, run
from tests.test_inspection import Scripted
from zi_arm.app import commands, register
from zi_arm.app.programs import Programs
from zi_arm.app.session import Session
from zi_arm.domain import fit as plane
from zi_arm.domain.errors import Refusal

A, B, C, D = (430.0, -60.0), (520.0, 70.0), (440.0, 90.0), (480.0, 10.0)
STEPS = [step for n, (x, y) in enumerate((A, B, C, D), 1)
         for step in ({"type": "move", "x": x, "y": y, "z": 150}, {"type": "shot", "zone": n})]


class Board(Scripted):
    """A board whose zones lie where the program's points were taught, until it is moved: `moved`
    takes a taught place to the present one. The phone is turned and its scale is its own."""

    def __init__(self, arm, **options):
        super().__init__(zones={1: "ok", 2: "ok", 3: "ok", 4: "ok"}, **options)
        self.arm, self.moved, self.blind, self.warp = arm, {"a": [[1, 0], [0, 1]], "b": [0, 0]}, False, 0.0

    async def try_zone(self, recipe, n):
        self._did("try %d" % n)
        x, y = self.arm.pose()[:2]
        zx, zy = plane.apply(self.moved, *(A, B, C, D)[n - 1])
        dx, dy = x - zx, y - zy
        dx += self.warp * (-1) ** len(self.calls)                          # a picture that jumps about by itself
        offset = [0.1 * n + (0.6 * dx - 0.8 * dy) / 140, -0.05 + (-0.8 * dx - 0.6 * dy) / 90]
        return {"zone": n, "label": "", "status": "ok", "verdict": "", "image": "", "zone_image": "",
                "fit": {"aligned": False, "offset": None} if self.blind else {"aligned": True, "offset": offset, "rotation_deg": 1.0}}


def moved_by(dx, dy, degrees, about=D):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return {"a": [[c, -s], [s, c]], "b": [about[0] - c * about[0] + s * about[1] + dx, about[1] - s * about[0] - c * about[1] + dy]}


def station(body, marks=(1, 3, 5), **options):
    async def with_arm(arm):
        board = Board(arm, **options)
        s = Session(arm, Programs(MemoryStore({"R": {"note": "", "steps": [dict(x) for x in STEPS]}})), True, board, "live")

        async def do(**msg):
            reply = await commands.execute(s, msg)
            while s.moving():
                await asyncio.sleep(0.005)
            await asyncio.sleep(0.02)
            return reply

        async def refused(**msg):
            with unittest.TestCase().assertRaises(Refusal) as r:
                await commands.execute(s, msg)
            return r.exception.code
        try:
            await do(op="power")
            for i in marks:                             # teaching: stand at the point, set the mark
                await do(op="goto", x=STEPS[i - 1]["x"], y=STEPS[i - 1]["y"], z=150)
                await do(op="mark_set", name="R", i=i)
            return await body(s, do, refused, board)
        finally:
            await s.stop_motion()
    return run(with_arm)


class Maths(unittest.TestCase):
    def test_one_two_three_marks_and_marks_in_a_line(self):
        truth = moved_by(4, -3, 2.0)
        to = lambda points: [plane.apply(truth, *p) for p in points]
        near = lambda t, p: math.dist(plane.apply(t, *p), plane.apply(truth, *p))
        self.assertLess(near(plane.transform([A, B, C], to([A, B, C])), D), 1e-9)
        self.assertLess(near(plane.transform([A, B], to([A, B])), D), 1e-9)                # a turn and a shift need two
        self.assertAlmostEqual(plane.turn(plane.transform([A, B], to([A, B]))), 2.0, places=9)
        self.assertEqual(plane.transform([A], [(A[0] + 1, A[1] - 2)])["a"], [[1.0, -0.0], [0.0, 1.0]])
        line = [(400.0, 0.0), (450.0, 0.0), (500.0, 0.0)]
        self.assertLess(near(plane.transform(line, to(line)), D), 1e-9)                    # no whole map from a line
        skew = {"a": [[1.01, 0.02], [-0.01, 0.99]], "b": [3.0, -2.0]}
        found = plane.transform([A, B, C, D], [plane.apply(skew, *p) for p in (A, B, C, D)])
        self.assertLess(math.dist(plane.apply(found, 470, 30), plane.apply(skew, 470, 30)), 1e-9)
        back = plane.apply(plane.inverse(skew), *plane.apply(skew, 470, 30))
        self.assertLess(math.dist(back, (470, 30)), 1e-9)
        self.assertEqual((plane.solve([[1, 2], [2, 4]], [1, 1]), plane.solve([[2, 0], [0, 4]], [2, 2])), (None, (1.0, 0.5)))


class Fitting(unittest.TestCase):
    def test_a_moved_board_is_found_and_the_program_goes_where_it_is(self):
        async def body(s, do, refused, board):
            board.moved, s.programs.version = moved_by(4, -3, 1.5), 3
            await do(op="prog_fix", name="R")
            note, fix = s.note, dict(s.programs.fix("R"))
            await do(op="prog_run", name="R", **{"from": 6, "single": True})              # the point with no mark
            there = s.arm.pose()
            taken = (await do(op="step_add", name="R", step={"type": "move", "here": True}))["i"]
            return note, fix, there, s.programs.steps("R")[taken], s.programs.version
        note, fix, there, taken, version = station(body)
        self.assertEqual(version, 3 + 1 + 1)            # three marks, the fit, the step: each is told to the page
        self.assertEqual((note["code"], note["params"]["marks"], fix["marks"]), ("fitted", 3, 3))
        self.assertAlmostEqual(fix["turn"], 1.5, delta=0.05)
        self.assertLess(math.dist(there[:2], plane.apply(moved_by(4, -3, 1.5), *D)), 0.5)  # within the owner's 1 mm
        self.assertAlmostEqual(there[3], 1.5, delta=0.1)                                   # the frame turns with the board
        self.assertLess(math.dist((taken["x"], taken["y"]), D), 0.5)                        # kept as taught
        self.assertAlmostEqual(taken["yaw"], 0.0, delta=0.1)

    def test_a_board_is_inspected_only_after_the_program_is_fitted_once(self):
        async def body(s, do, refused, board):
            board.moved, board.calls = moved_by(-2, 5, 0), []
            await do(op="prog_run", name="R", inspect=True)
            first, board.calls = list(board.calls), []
            await do(op="prog_run", name="R", inspect=True)
            return first, board.calls, s.board["verdict"], s.programs.fix("R")["shift"]
        first, second, verdict, shift = station(body)
        self.assertEqual((first[0], first[1], first[-1]), ("open R", "try 1", "finish"))
        self.assertLess(max(i for i, c in enumerate(first) if c.startswith("try")), first.index("zone 1"))
        self.assertEqual([c for c in second if c.startswith("try")], [])                  # kept with the program
        self.assertEqual(verdict, "fail")               # the scripted service's verdict: the board went through
        self.assertAlmostEqual(shift, math.hypot(2, 5), delta=0.4)

    def test_the_fit_goes_when_its_marks_change_or_the_arm_is_set_up_again(self):
        async def body(s, do, refused, board):
            seen = []
            for change in (dict(op="step_set", name="R", i=7, step={"type": "shot", "zone": 9}),       # no mark's business
                           dict(op="step_set", name="R", i=1, step=dict(s.programs.steps("R")[1])),   # a mark, as it is
                           dict(op="step_set", name="R", i=0, step={"type": "move", "x": 431, "y": -60, "z": 150}),
                           dict(op="mark_set", name="R", i=3, on=False),
                           dict(op="prog_unfix", name="R"),
                           dict(op="limp"), dict(op="zero", at=[10, None, None, None])):
                if s.programs.fix("R") is None:
                    await do(op="power")
                    await do(op="prog_fix", name="R")
                await do(**change)
                seen.append(s.programs.fix("R") is not None)
            return seen, [bool(x.get("mark")) for x in s.programs.steps("R")]
        seen, marks = station(body)
        self.assertEqual(seen, [True, True, False, False, False, True, False])
        self.assertEqual(marks, [False, True, False, False, False, True, False, False])

    def test_refusals_change_nothing(self):
        async def body(s, do, refused, board):
            codes = [await refused(op="mark_set", name="R", i=7),               # the lens is not at that step's point
                     await refused(op="mark_set", name="R", i=0), await refused(op="mark_set", name="R", i=99),
                     await refused(op="prog_fix", name="nope")]
            await do(op="prog_create", name="E")
            codes.append(await refused(op="prog_fix", name="E"))
            board.blind = True
            await do(op="prog_fix", name="R")
            codes.append(s.note["code"])
            board.blind, board.warp = False, 2.0
            await do(op="prog_fix", name="R")
            codes.append(s.note["code"])
            board.warp, board.moved = 0.0, moved_by(90, 0, 0)
            await do(op="prog_fix", name="R")
            codes.append(s.note["code"])
            await do(op="goto", x=STEPS[6]["x"], y=STEPS[6]["y"], z=150)
            board.blind = True
            codes.append(await refused(op="mark_set", name="R", i=7))
            s.inspector = None
            return codes + [await refused(op="prog_fix", name="R"), await refused(op="mark_set", name="R", i=7)], s.programs.fix("R")
        codes, fix = station(body)
        self.assertEqual(codes, ["not_at_point", "bad_command", "bad_command", "no_program", "no_marks", "mark_not_found",
                                 "mark_not_reached", "fit_unsound", "mark_not_found", "inspection_off", "inspection_off"])
        self.assertEqual(fix, None)

    def test_the_stand_in_plays_a_board_that_lies_still(self):
        from zi_arm.adapters.fakeinspect import FakeInspect

        async def body():
            at = [400.0, 0.0]
            fake = FakeInspect(lambda: at)
            first = (await fake.try_zone("R", 1))["fit"]["offset"]
            at[0] += 8.5
            moved = (await fake.try_zone("R", 1))["fit"]
            at[1] += 500
            return first, moved["offset"], (await fake.try_zone("R", 1))["fit"]["aligned"], (await FakeInspect().try_zone("R", 1))["fit"]["offset"]
        first, moved, gone, plain = asyncio.run(body())
        self.assertEqual((first, plain, gone), ([0.02, -0.03], [0.02, -0.03], False))
        self.assertAlmostEqual(moved[1] - first[1], 0.1)
