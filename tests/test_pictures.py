"""What the camera saw, for the page: a frame on request, a zone tried, the board's pictures."""
import asyncio
import json
import unittest

from tests.helpers import events, http
from tests import test_api
from tests.test_inspection import Scripted, station
from zi_arm.adapters import fakeinspect
from zi_arm.app import commands, pictures
from zi_arm.domain.errors import Refusal


class Kept(unittest.TestCase):
    def test_the_newest_few_are_kept_and_a_named_one_is_fetched_once(self):
        async def body():
            kept, fetched = pictures.Pictures(), []

            async def fetch():
                fetched.append(1)
                return b"late"
            first, lazy = kept.add(b"first"), kept.add(fetch)
            self.assertEqual((kept.add(None), kept.add("")), (None, None))
            self.assertEqual((await kept.get(lazy), await kept.get(lazy), fetched), (b"late", b"late", [1]))
            for _ in range(pictures.KEEP):
                last = kept.add(b"more")
            self.assertEqual(await kept.get(last), b"more")
            with self.assertRaises(Refusal) as gone:
                await kept.get(first)
            return gone.exception.code
        self.assertEqual(asyncio.run(body()), "no_picture")


class Looking(unittest.TestCase):
    def test_a_frame_and_a_zone_tried_while_teaching(self):
        insp = Scripted()

        async def body(s, do):
            shot = await do(op="frame")
            tried = await do(op="zone_try", name="R", zone=2)
            seen = [await pictures.picture(s, {"picture": n}) for n in
                    (shot["picture"], tried["picture"], tried["zone_picture"], tried["reference"])]
            return shot, tried, seen, s.board
        shot, tried, seen, board = station(insp, body)
        self.assertEqual(shot, {"picture": 1})
        self.assertEqual(tried, {"zone": 2, "label": "Z2", "status": "defect", "verdict": "bad",
                                 "fit": {"aligned": True, "coverage": 0.9}, "picture": 2, "zone_picture": 3, "reference": 4})
        self.assertEqual(seen, [b"\xff\xd8 frame", b"\xff\xd8 ref zone 2", b"\xff\xd8 ref cut 2", b"\xff\xd8 reference"])
        self.assertEqual(board, None)                   # a try starts no board
        # pictures the service named are fetched when asked for, the reference likewise
        self.assertEqual(insp.calls, ["frame", "try R 2", "zone 2", "picture ref zone 2", "picture ref cut 2", "reference R 2"])

    def test_the_board_in_work_names_its_last_frame(self):
        insp = Scripted(fail_at="zone 2")

        async def body(s, do):
            await do(op="prog_run", name="R", inspect=True)
            return s.board["picture"], await pictures.picture(s, {"picture": s.board["picture"]})
        self.assertEqual(station(insp, body), (2, b"\xff\xd8 ref zone 1"))

    def test_a_refused_frame_is_kept_to_be_looked_at(self):
        class Unread(Scripted):
            async def board(self):
                raise Refusal("inspection_refused", reason="code_not_found", text="", image="ref unread")

        async def body(s, do):
            await do(op="prog_run", name="R", inspect=True)
            return s.note, await pictures.picture(s, {"picture": s.board["picture"]})
        note, seen = station(Unread(), body)
        self.assertEqual(note["params"], {"reason": "code_not_found", "text": ""})      # the reference is not the page's
        self.assertEqual(seen, b"\xff\xd8 ref unread")

    def test_refusals(self):
        async def body(s, do):
            async def refused(**msg):
                with self.assertRaises(Refusal) as r:
                    await commands.execute(s, msg)
                return r.exception.code
            codes = [await refused(op="zone_try", name="nope", zone=1), await refused(op="zone_try", name="R"),
                     await refused(op="zone_try", name="R", zone="x")]
            for bad in ({}, {"picture": "1"}, {"picture": True}, [1]):
                with self.assertRaises(Refusal) as r:
                    await pictures.picture(s, bad)
                codes.append(r.exception.code)
            with self.assertRaises(Refusal) as r:
                await pictures.picture(s, {"picture": 99})
            await commands.execute(s, {"op": "goto", "x": 500, "y": -100, "z": 240})
            codes += [r.exception.code, await refused(op="frame"), await refused(op="zone_try", name="R", zone=1)]
            s.inspector = None
            await s.stop_motion()
            return codes + [await refused(op="frame"), await refused(op="zone_try", name="R", zone=1)]
        self.assertEqual(station(Scripted(), body),
                         ["no_program", "bad_command", "bad_command", "bad_command", "bad_command", "bad_command", "bad_command",
                          "no_picture", "busy", "busy", "inspection_off", "inspection_off"])


class OverHttp(unittest.TestCase):
    station = test_api.Station.station

    def test_the_stand_in_draws_pictures_and_the_page_fetches_them(self):
        async def body(port, cmd, idle, path):
            await cmd(op="prog_create", name="R")
            shot, tried = await cmd(op="frame"), await cmd(op="zone_try", name="R", zone=3)

            async def picture(msg):
                return await http(port, "POST", "/api/picture", msg)
            status, head, data = await picture({"picture": shot[1]["picture"]})
            reference = await picture({"picture": tried[1]["reference"]})
            return (tried[1], status, head, data, reference[2], await picture({"picture": 99}), await picture({}), await picture([1]))
        tried, status, head, data, reference, gone, bad, worse = self.station(body)
        self.assertEqual((tried["zone"], tried["status"], tried["fit"]["coverage"]), (3, "ok", 0.97))
        self.assertEqual((status, data[:8]), (200, b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(head["content-type"], "image/png")
        self.assertEqual(reference, fakeinspect.drawing(60, 90))
        self.assertEqual((gone[0], json.loads(gone[2])["error"]["code"]), (409, "no_picture"))
        self.assertEqual((bad[0], worse[0]), (400, 400))

    def test_a_fit_made_by_the_arm_is_told_to_the_page(self):
        async def body(port, cmd, idle, path):
            await cmd(op="power")
            await cmd(op="prog_create", name="R")
            await cmd(op="step_add", name="R", step={"type": "move", "x": 450, "y": 20, "z": 150})
            await cmd(op="step_add", name="R", step={"type": "shot", "zone": 1})
            await cmd(op="goto", x=450, y=20, z=150)
            await idle("arrived")
            marked = await cmd(op="mark_set", name="R", i=1)
            await cmd(op="prog_fix", name="R")
            told = await events(port, "/api/events", lambda e, d: e == "programs" and "fix" in d["R"])
            return marked, told["R"]["fix"], told["R"]["steps"][1]["mark"]["offset"], (await idle("fitted"))["note"]["params"]
        marked, fix, offset, note = self.station(body)
        self.assertEqual((marked, fix["marks"], fix["shift"], offset), ((200, {"ok": True}), 1, 0.0, [0.02, -0.03]))
        self.assertEqual(note, {"name": "R", "marks": 1, "shift": 0.0, "turn": 0.0})
