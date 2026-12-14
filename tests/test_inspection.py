"""A board inspected by a program: the runner with a scripted inspection service."""
import asyncio
import unittest

from tests.helpers import MemoryStore, run
from zi_arm.adapters.fakeinspect import FakeInspect
from zi_arm.app import commands
from zi_arm.app.programs import Programs
from zi_arm.app.session import Session
from zi_arm.domain.errors import Refusal

PROGRAM = [{"type": "move", "x": 450, "y": 0, "z": 160}, {"type": "shot", "zone": "serial"},
           {"type": "move", "x": 520, "y": 100, "z": 150}, {"type": "shot", "zone": 1},
           {"type": "move", "x": 500, "y": -80, "z": 150}, {"type": "shot", "zone": 2}, {"type": "park"}]


class Scripted:
    """An inspector that records what it is asked and answers from a script."""

    def __init__(self, zones=None, fail_at=None):
        self.calls = []
        self.zones = zones or {1: "ok", 2: "defect"}
        self.fail_at = fail_at

    def _did(self, what):
        self.calls.append(what)
        if what == self.fail_at:
            raise Refusal("inspection_refused", reason="camera_offline", text="The phone is not connected")

    async def open(self, recipe):
        self._did("open " + recipe)
        return [{"n": n, "label": "Z%d" % n} for n in self.zones]

    async def camera(self, new=False):
        self._did("camera new" if new else "camera")
        return {"url": "https://x/mobile/station?token=t", "qr": ["101", "010", "101"], "online": False}

    async def board(self):
        self._did("board")
        return {"serial": "SN123", "previous": 2, "image": "ref board"}

    async def zone(self, n):
        self._did("zone %d" % n)
        return {"zone": n, "label": "Z%d" % n, "status": self.zones[n], "verdict": "bad" if self.zones[n] != "ok" else "",
                "image": "ref zone %d" % n, "zone_image": "ref cut %d" % n}

    async def try_zone(self, recipe, n):
        self._did("try %s %d" % (recipe, n))
        return dict(await self.zone(n), fit={"aligned": True, "coverage": 0.9})

    async def reference(self, recipe, n):
        self._did("reference %s %d" % (recipe, n))
        return b"\xff\xd8 reference"

    async def frame(self):
        self._did("frame")
        return b"\xff\xd8 frame"

    async def picture(self, ref):
        self._did("picture " + ref)
        return b"\xff\xd8 " + ref.encode()

    async def finish(self):
        self._did("finish")
        return {"serial": "SN123", "verdict": "fail", "reason": "defect", "url": "https://x/r/1"}

    async def abort(self):
        self._did("abort")


def station(inspector, body):
    async def with_arm(arm):
        s = Session(arm, Programs(MemoryStore({"R": {"note": "", "steps": PROGRAM}})), True,
                    inspector, "live" if inspector else "off")

        async def do(**msg):
            reply = await commands.execute(s, msg)
            while s.moving():
                await asyncio.sleep(0.005)
            await asyncio.sleep(0.02)
            return reply
        try:
            await do(op="power")
            return await body(s, do)
        finally:
            await s.stop_motion()
    return run(with_arm)


class Inspection(unittest.TestCase):
    def test_a_board_from_serial_to_verdict(self):
        insp = Scripted()

        async def body(s, do):
            await do(op="prog_run", name="R", inspect=True)
            return s.board, s.note, s.hello()["inspection"]
        board, note, kind = station(insp, body)
        self.assertEqual(insp.calls, ["open R", "board", "zone 1", "zone 2", "finish"])
        self.assertEqual(board, {"recipe": "R", "serial": "SN123", "verdict": "fail", "reason": "defect",
                                 "url": "https://x/r/1", "active": False, "picture": 3,
                                 "zones": {"1": {"status": "ok", "verdict": "", "label": "Z1"},
                                           "2": {"status": "defect", "verdict": "bad", "label": "Z2"}}})
        self.assertEqual(note, {"kind": "done", "code": "board_done", "params": {"serial": "SN123", "verdict": "fail"}})
        self.assertEqual(kind, "live")

    def test_a_dry_run_asks_the_service_nothing(self):
        insp = Scripted()

        async def body(s, do):
            await do(op="prog_run", name="R")
            return s.board, s.note["code"]
        self.assertEqual(station(insp, body), (None, "program_done"))
        self.assertEqual(insp.calls, [])

    def test_a_failed_frame_drops_the_board_and_stops_the_arm(self):
        insp = Scripted(fail_at="zone 1")

        async def body(s, do):
            await do(op="prog_run", name="R", inspect=True)
            await asyncio.sleep(0.05)                   # the drop runs aside
            return s.board, s.note, s.run
        board, note, run_ = station(insp, body)
        self.assertEqual(insp.calls, ["open R", "board", "zone 1", "abort"])
        self.assertEqual((board["active"], board["verdict"]), (False, None))
        self.assertEqual((note["kind"], note["code"], note["params"]["reason"]), ("refused", "inspection_refused", "camera_offline"))
        self.assertEqual(run_, {"name": "R", "step": 3, "active": False})       # it stopped at the shot of zone 1

    def test_a_wrong_recipe_name_fails_before_the_arm_moves(self):
        insp = Scripted(fail_at="open R")

        async def body(s, do):
            before = s.state()["q"]
            await do(op="prog_run", name="R", inspect=True)
            return before, s.state()["q"], s.note["code"]
        before, after, code = station(insp, body)
        self.assertEqual(before, after)
        self.assertEqual(code, "inspection_refused")

    def test_stop_during_a_board_does_not_wait_for_the_service(self):
        class Slow(Scripted):
            async def abort(self):
                self.calls.append("abort begins")
                await asyncio.sleep(0.3)
                self.calls.append("abort ends")
        insp = Slow()

        async def body(s, do):
            await commands.execute(s, {"op": "prog_run", "name": "R", "inspect": True})
            while "board" not in insp.calls:
                await asyncio.sleep(0.005)
            await commands.execute(s, {"op": "stop"})
            at_stop = list(insp.calls)
            await asyncio.sleep(0.5)
            return at_stop, s.note["code"]
        at_stop, code = station(insp, body)
        self.assertNotIn("abort ends", at_stop)         # stop returned before the service answered
        self.assertEqual(insp.calls[-2:], ["abort begins", "abort ends"])
        self.assertEqual(code, "stopped")

    def test_refusals(self):
        async def refused(s, msg):
            with self.assertRaises(Refusal) as r:
                await commands.execute(s, msg)
            return r.exception.code

        async def off(s, do):
            return (await refused(s, {"op": "prog_run", "name": "R", "inspect": True}), await refused(s, {"op": "camera"}))

        async def on(s, do):
            return (await refused(s, {"op": "prog_run", "name": "R", "inspect": True, "single": True}),
                    await refused(s, {"op": "prog_run", "name": "R", "inspect": True, "from": 2}),
                    await do(op="camera"), await do(op="camera", new=True))
        self.assertEqual(station(None, off), ("inspection_off", "inspection_off"))
        single, later, cam, cam_new = station(Scripted(), on)
        self.assertEqual((single, later), ("bad_command", "bad_command"))
        self.assertEqual(cam, {"url": "https://x/mobile/station?token=t", "qr": ["101", "010", "101"], "online": False})
        self.assertEqual(cam_new, cam)

    def test_the_stand_in_passes_a_board_and_refuses_nonsense(self):
        async def body(s, do):
            await do(op="prog_run", name="R", inspect=True)
            first = dict(s.board)
            await do(op="prog_run", name="R", inspect=True)
            return first, s.board["serial"]
        first, second = station(FakeInspect(), body)
        self.assertEqual((first["serial"], first["verdict"], sorted(first["zones"])), ("SIM-0001", "pass", ["1", "2"]))
        self.assertEqual(second, "SIM-0002")

        async def nonsense():
            f = FakeInspect()
            for call in (f.zone(1), f.finish()):
                with self.assertRaises(Refusal) as r:
                    await call
                self.assertEqual(r.exception.params["reason"], "no_board")
            await f.board()
            with self.assertRaises(Refusal) as r:
                await f.finish()
            self.assertEqual(r.exception.params["reason"], "no_zones")
        asyncio.run(nonsense())
