"""The station's commands, called as the API calls them, on a simulated arm."""
import asyncio
import gc
import unittest
import warnings

from tests.helpers import MemoryStore, run
from zi_arm.app import commands
from zi_arm.app.programs import Programs
from zi_arm.app.session import Session
from zi_arm.domain.errors import Refusal


def station(body):
    async def with_arm(arm):
        session = Session(arm, Programs(MemoryStore()), True)

        async def do(**msg):
            """Give a command and wait until the arm is idle again."""
            reply = await commands.execute(session, msg)
            while session.moving():
                await asyncio.sleep(0.005)
            await asyncio.sleep(0.02)                   # a few cycles, so the state shows the result
            return reply
        try:
            return await body(session, do)
        finally:
            await session.stop_motion()
    return run(with_arm)


class Commands(unittest.TestCase):
    def refused(self, code, session, msg):
        async def go():
            with self.assertRaises(Refusal) as r:
                await commands.execute(session, msg)
            self.assertEqual(r.exception.code, code, msg)
        return go()

    def test_hand_control(self):
        async def body(s, do):
            self.assertEqual(s.hello()["protocol"], 2)
            await do(op="power")
            self.assertEqual(s.note["code"], "powered")
            await do(op="goto", x=500, y=-100, z=240)
            self.assertEqual(s.note, {"kind": "done", "code": "arrived", "params": {}})
            self.assertAlmostEqual(s.state()["pose"][0], 500, delta=0.5)
            plan = await do(op="plan", x=430, y=0, z=200)
            self.assertEqual(len(plan["q"]), 4)
            await do(op="joints", q=[60, -120, 60, 0])
            self.assertAlmostEqual(s.state()["q"][3], 0, delta=0.5)
            await do(op="park")
            self.assertEqual(s.note["code"], "parked")
            await do(op="limp")
            await do(op="push", q=[40, -100, 10, None])
            self.assertAlmostEqual(s.state()["q"][0], 40, delta=0.01)
            await do(op="lift", z=200)
            self.assertEqual(s.note["code"], "lift_done")
            await do(op="stop")
            self.assertEqual(s.note["code"], "stopped")
        station(body)

    def test_a_refused_command_changes_nothing(self):
        async def body(s, do):
            await do(op="power")
            await commands.execute(s, {"op": "goto", "x": 560, "y": 120, "z": 240})
            seq = s.seq
            for msg, code in (({"op": "goto", "x": 900, "y": 0, "z": 200}, "out_of_reach"),
                              ({"op": "goto", "x": 280, "y": -150, "z": 111}, "head_in_link"),
                              ({"op": "goto", "x": "a", "y": 0, "z": 200}, "bad_command"),
                              ({"op": "joints", "q": [0, 0]}, "bad_command"),
                              ({"op": "fly"}, "bad_command"), ("goto", "bad_command"),
                              ({"op": "prog_run", "name": "nope"}, "no_program")):
                await self.refused(code, s, msg)
            self.assertTrue(s.moving())                 # the move that was under way still is
            self.assertEqual(s.seq, seq)
            while s.moving():
                await asyncio.sleep(0.005)
            self.assertAlmostEqual(s.state()["pose"][0], 560, delta=0.5)
        station(body)

    def test_push_is_refused_on_a_real_bus(self):
        async def body(s, do):
            real, s.arm.cycle.bus = s.arm.cycle.bus, object()     # anything that is not Pushable
            try:
                await self.refused("sim_only", s, {"op": "push", "q": [1, 2, 3, None]})
            finally:
                s.arm.cycle.bus = real
        station(body)

    def test_program_taught_by_hand_then_run(self):
        async def body(s, do):
            await do(op="prog_create", name="FK-BA")
            await do(op="power")
            await do(op="limp")
            await do(op="lift", z=200)
            await do(op="push", q=[40, -100, 10, None])           # the hand; the head hangs crooked
            self.assertEqual(await do(op="step_add", name="FK-BA", step={"type": "move", "here": True, "label": "sn"}), {"i": 0})
            first = s.programs.steps("FK-BA")[0]
            self.assertEqual((first["yaw"], first["label"]), (0.0, "sn"))      # taken square whatever the head did
            self.assertAlmostEqual(first["z"], 200, delta=0.5)
            for step in ({"type": "shot", "zone": "serial"}, {"type": "move", "x": 520, "y": 100, "z": 150},
                         {"type": "shot", "zone": "1"}, {"type": "wait", "s": 0.02}, {"type": "park"}):
                await do(op="step_add", name="FK-BA", step=step)
            await self.refused("out_of_reach", s, {"op": "step_add", "name": "FK-BA", "step": {"type": "move", "x": 2000, "y": 0, "z": 200}})
            await self.refused("head_in_link", s, {"op": "step_set", "name": "FK-BA", "i": 2, "step": {"type": "move", "x": 280, "y": -150, "z": 111}})
            self.assertEqual([st["type"] for st in s.programs.steps("FK-BA")], ["move", "shot", "move", "shot", "wait", "park"])

            await do(op="prog_run", name="FK-BA", single=True)
            self.assertEqual(s.run, {"name": "FK-BA", "step": 0, "active": False})
            for got, want in zip(s.state()["pose"], (first["x"], first["y"], first["z"], 0.0)):
                self.assertAlmostEqual(got, want, delta=0.5)
            await do(op="prog_run", name="FK-BA")
            self.assertEqual(s.note, {"kind": "done", "code": "program_done", "params": {"name": "FK-BA"}})
            self.assertEqual(s.run["step"], 5)
            self.assertAlmostEqual(s.state()["q"][3], -30, delta=0.5)           # parked

            await do(op="prog_run", name="FK-BA", **{"from": 4})
            self.assertEqual(s.run["step"], 5)
            await self.refused("no_step", s, {"op": "prog_run", "name": "FK-BA", "from": 9})
            await do(op="prog_create", name="empty")
            await self.refused("empty_program", s, {"op": "prog_run", "name": "empty"})
            await do(op="step_move", name="FK-BA", i=5, to=0)
            await do(op="step_del", name="FK-BA", i=0)
            await do(op="prog_note", name="FK-BA", text="fixture 2")
            await do(op="prog_create", name="copy", copy_of="FK-BA")
            await do(op="prog_delete", name="FK-BA")
            self.assertEqual(sorted(s.programs.data), ["copy", "empty"])
            self.assertEqual(len(s.programs.steps("copy")), 5)
        station(body)

    def test_a_motion_stopped_before_it_starts_leaves_nothing_behind(self):
        async def body(s, do):
            await do(op="power")
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                await commands.execute(s, {"op": "joints", "q": [0, -120, 60, 30]})
                await commands.execute(s, {"op": "stop"})          # at once: the motion task has not run yet
                await commands.execute(s, {"op": "goto", "x": 500, "y": 0, "z": 200})
                await commands.execute(s, {"op": "goto", "x": 450, "y": 0, "z": 200})
                await s.stop_motion()
                gc.collect()
            return [str(w.message) for w in caught]
        self.assertEqual(station(body), [])             # no "coroutine ... was never awaited"

    def test_a_failed_motion_leaves_a_refusal_note(self):
        async def body(s, do):
            await do(op="power")
            await do(op="lift", z=112)                  # low
            await do(op="push", q=[None, None, None, None])
            s.arm.envelope.clear = [-151, -100]         # now the head stands "inside the link"
            await do(op="park")
            self.assertEqual((s.note["kind"], s.note["code"]), ("refused", "head_in_link"))
            self.assertFalse(s.state()["busy"])
        station(body)
