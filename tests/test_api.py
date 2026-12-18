"""The whole process over HTTP, as the page uses it: the started station, real sockets."""
import asyncio
import json
import os
import tempfile
import unittest

from tests.helpers import events, http, settings
from zi_arm.__main__ import serve
from zi_arm.adapters.jsonfile import JsonFile


class Station(unittest.TestCase):
    def station(self, body):
        async def go():
            with tempfile.TemporaryDirectory() as tmp:
                path = os.path.join(tmp, "programs.json")
                started = asyncio.get_running_loop().create_future()
                task = asyncio.ensure_future(serve(settings(), True, "127.0.0.1", 0, path, started,
                                                   journal_dir=os.path.join(tmp, "journal")))
                _, port = await started

                async def cmd(**msg):
                    status, _, data = await http(port, "POST", "/api/command", msg)
                    return status, json.loads(data)

                async def idle(code):
                    return await events(port, "/api/events", lambda e, d: e == "state" and not d["busy"]
                                        and d["note"] and d["note"]["code"] == code)
                try:
                    return await body(port, cmd, idle, path)
                finally:
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
        return asyncio.run(go())

    def test_hello(self):
        async def body(port, cmd, idle, path):
            return json.loads((await http(port, "GET", "/api/hello"))[2])
        hello = self.station(body)
        self.assertEqual((hello["protocol"], hello["sim"], len(hello["joints"])), (7, True, 3))
        self.assertEqual((hello["geometry"]["lens_height"], "z" in hello), (130.0, False))      # one height, in the geometry

    def test_page_is_served(self):
        async def body(port, cmd, idle, path):
            return await http(port, "GET", "/")
        status, headers, data = self.station(body)
        self.assertEqual((status, headers["content-type"]), (200, "text/html; charset=utf-8"))
        self.assertIn(b"THE ROBOT", data)

    def test_move_and_see_it_arrive(self):
        async def body(port, cmd, idle, path):
            self.assertEqual(await cmd(op="power"), (200, {"ok": True}))
            self.assertEqual(await cmd(op="goto", x=500, y=-100), (200, {"ok": True}))
            return await idle("arrived")
        state = self.station(body)
        self.assertAlmostEqual(state["pose"][0], 500, delta=0.5)
        self.assertEqual(state["fault"], None)

    def test_refusals_have_a_status_and_a_code(self):
        async def body(port, cmd, idle, path):
            return (await cmd(op="goto", x=900, y=0), await cmd(op="lift"),
                    await cmd(op="fly"), await http(port, "POST", "/api/command", raw=b"{not json"),
                    await cmd(op="plan", x=430, y=0))
        far, lift, unknown, garbage, plan = self.station(body)
        self.assertEqual((far[0], far[1]["ok"], far[1]["error"]["code"]), (409, False, "out_of_reach"))
        self.assertEqual((lift[0], lift[1]["error"]["code"]), (400, "bad_command"))          # the arm has no lift (D45)
        self.assertEqual((unknown[0], unknown[1]["error"]["code"]), (400, "bad_command"))
        self.assertEqual((garbage[0], json.loads(garbage[2])["error"]["params"]), (400, {"field": "json"}))
        self.assertEqual((plan[0], plan[1]["ok"], len(plan[1]["q"])), (200, True, 3))

    def test_programs_are_stored_and_announced(self):
        async def body(port, cmd, idle, path):
            first = await events(port, "/api/events", lambda e, d: e == "programs")
            await cmd(op="prog_create", name="FK-BA")
            status, reply = await cmd(op="step_add", name="FK-BA", step={"type": "move", "x": 450, "y": 0})
            seen = await events(port, "/api/events", lambda e, d: e == "programs")
            await cmd(op="step_add", name="FK-BA", step={"type": "wait", "s": 0.01})
            await cmd(op="power")
            await cmd(op="prog_run", name="FK-BA")
            done = await idle("program_done")
            return first, (status, reply), seen, done, JsonFile(path).load()
        first, added, seen, done, stored = self.station(body)
        self.assertEqual(first, {})
        self.assertEqual(added, (200, {"ok": True, "i": 0}))
        self.assertEqual(seen["FK-BA"]["steps"][0]["x"], 450.0)
        self.assertEqual((done["run"], done["note"]["params"]), ({"name": "FK-BA", "step": 1, "active": False}, {"name": "FK-BA"}))
        self.assertEqual([s["type"] for s in stored["FK-BA"]["steps"]], ["move", "wait"])

    def test_a_simulated_station_inspects_a_board_with_the_stand_in(self):
        async def body(port, cmd, idle, path):
            hello = json.loads((await http(port, "GET", "/api/hello"))[2])
            await cmd(op="prog_create", name="R")
            for step in ({"type": "move", "x": 450, "y": 0}, {"type": "shot", "zone": "serial"},
                         {"type": "shot", "zone": 1}):
                await cmd(op="step_add", name="R", step=step)
            await cmd(op="power")
            started = await cmd(op="prog_run", name="R", inspect=True)
            done = await idle("board_done")
            return hello["inspection"], started, done["board"], await cmd(op="camera")
        kind, started, board, camera = self.station(body)
        self.assertEqual((kind, started), ("fake", (200, {"ok": True})))
        self.assertEqual((board["serial"], board["verdict"], board["zones"]["1"]["status"], board["active"]),
                         ("SIM-0001", "pass", "ok", False))
        self.assertEqual(camera, (200, {"ok": True, "url": "", "qr": [], "online": True}))

    def test_the_journal_records_saves_lists_and_loads(self):
        async def body(port, cmd, idle, path):
            await cmd(op="power")
            await cmd(op="goto", x=500, y=-100)
            await idle("arrived")
            saved = await cmd(op="journal_save", label="after move")
            name = saved[1]["name"]
            async def recording(msg):
                status, _, data = await http(port, "POST", "/api/recording", msg)
                return status, json.loads(data)
            self.assertEqual((await recording([1]))[0], 400)
            self.assertEqual((await recording({}))[1]["error"]["code"], "bad_command")
            return (saved[0], await cmd(op="journal_list"), await recording({"name": name}),
                    await recording({"name": "../x"}), os.listdir(os.path.join(os.path.dirname(path), "journal")))
        status, listed, loaded, bad, files = self.station(body)
        name = listed[1]["names"][0]
        self.assertEqual((status, files), (200, [name + ".json"]))
        rec = loaded[1]                                  # the recording itself, as it is in the file
        self.assertEqual((rec["reason"], rec["rows"][-1][0]), ("after move", 0.0))
        self.assertAlmostEqual(rec["rows"][-1][3][0], 500, delta=0.5)
        self.assertIn("arrived", [e["value"].get("code") for e in rec["events"]])
        self.assertEqual((bad[0], bad[1]["error"]["code"]), (409, "no_recording"))

    def test_shutdown_switches_off(self):
        async def body(port, cmd, idle, path):
            await cmd(op="power")
            await cmd(op="goto", x=500, y=0)
            await idle("arrived")
            return None
        self.assertIsNone(self.station(body))           # serve() is cancelled with the motors on and must end cleanly
