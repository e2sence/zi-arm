"""The control process end to end, with the simulated arm: commands over the WebSocket, as the page sends them.
Needs aiohttp:  .venv/bin/python -m unittest discover -s tests"""
import asyncio
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
try:
    import aiohttp
    from zi_arm.bus import SimBus
    from zi_arm.server import serve
except ImportError:                                   # pragma: no cover
    aiohttp = None

PORT = 18473


@unittest.skipIf(aiohttp is None, "aiohttp is not installed")
class Process(unittest.TestCase):
    def session(self, body):
        async def go():
            cfg = json.load(open(os.path.join(ROOT, "arm.example.json"), encoding="utf-8"))
            cfg["rate_hz"] = 200
            for j in cfg["joints"]:
                j["velocity"], j["accel"] = 4.0, 40.0
            cfg["settle_s"] = 0.02
            tmp = tempfile.mkdtemp()
            ready = asyncio.get_running_loop().create_future()
            srv = asyncio.ensure_future(serve(cfg, SimBus(cfg), "127.0.0.1", PORT, True,
                                              programs_path=os.path.join(tmp, "programs.json"), ready=ready))
            await ready
            try:
                async with aiohttp.ClientSession() as s:
                    async with s.ws_connect("http://127.0.0.1:%d/ws" % PORT) as ws:
                        last = {}

                        async def until(test, timeout=10.0):
                            async def pump():
                                while True:
                                    d = json.loads((await ws.receive()).data)
                                    last[d["type"]] = d
                                    if d["type"] == "state" and test(d):
                                        return d
                            return await asyncio.wait_for(pump(), timeout)

                        async def do(seq_wait=True, **cmd):
                            await ws.send_json(cmd)
                            n = last.get("state", {}).get("seq", 0)
                            return await until(lambda d: d["seq"] > n and not d["busy"])
                        await until(lambda d: True)
                        return await body(do, until, last, os.path.join(tmp, "programs.json"))
            finally:
                srv.cancel()
                await asyncio.gather(srv, return_exceptions=True)
        return asyncio.run(go())

    def test_goto_and_refusal(self):
        async def body(do, until, last, path):
            st = await do(op="goto", x=500, y=-100, z=240)
            self.assertEqual(st["note"], "На месте")
            self.assertAlmostEqual(st["pose"][0], 500, delta=0.5)
            st = await do(op="goto", x=280, y=-150, z=111)            # inside link 2
            self.assertTrue(st["note"].startswith("Отказ"), st["note"])
            self.assertAlmostEqual(st["pose"][0], 500, delta=0.5)     # did not move
        self.session(body)

    def test_program_taught_by_hand_and_run(self):
        async def body(do, until, last, path):
            def stored():
                with open(path, encoding="utf-8") as f:
                    return json.load(f)
            await do(op="prog_create", name="FK-BA")
            await do(op="power")
            await do(op="limp")                                       # J1..J3 off, the lift holds
            self.assertEqual([t is None for t in last["state"]["target"]], [True, True, True, False])
            await do(op="lift", z=200)
            await do(op="push", q=[40, -100, 10, None])               # the hand; the head hangs crooked
            st = await do(op="step_add", name="FK-BA", step={"type": "move", "here": True, "label": "серийник"})
            self.assertEqual(st["note"], "Шаг добавлен")
            first = stored()["FK-BA"]["steps"][0]
            self.assertEqual((first["yaw"], first["label"]), (0.0, "серийник"))    # square whatever the head did
            self.assertAlmostEqual(first["z"], 200, delta=0.5)
            await do(op="step_add", name="FK-BA", step={"type": "shot", "zone": "serial"})
            await do(op="step_add", name="FK-BA", step={"type": "move", "x": 520, "y": 100, "z": 150})
            await do(op="step_add", name="FK-BA", step={"type": "shot", "zone": "1"})
            await do(op="step_add", name="FK-BA", step={"type": "wait", "s": 0.05})
            await do(op="step_add", name="FK-BA", step={"type": "park"})
            self.assertEqual([s["type"] for s in stored()["FK-BA"]["steps"]],
                             ["move", "shot", "move", "shot", "wait", "park"])
            self.assertEqual(stored()["FK-BA"]["steps"][3]["zone"], 1)

            st = await do(op="step_add", name="FK-BA", step={"type": "move", "x": 2000, "y": 0, "z": 200})
            self.assertTrue(st["note"].startswith("Отказ"))           # out of reach: not stored
            st = await do(op="step_set", name="FK-BA", i=2, step={"type": "move", "x": 280, "y": -150, "z": 111})
            self.assertTrue(st["note"].startswith("Отказ"))           # phone in link 2: step kept as it was
            self.assertEqual(len(stored()["FK-BA"]["steps"]), 6)
            self.assertEqual(stored()["FK-BA"]["steps"][2]["x"], 520.0)

            st = await do(op="prog_run", name="FK-BA", single=True)   # one step: to the first point
            self.assertEqual(st["run"], {"name": "FK-BA", "step": 0, "active": False})
            for got, want in zip(st["pose"], (first["x"], first["y"], first["z"], 0.0)):
                self.assertAlmostEqual(got, want, delta=0.5)
            st = await do(op="prog_run", name="FK-BA")                # the whole program
            self.assertEqual(st["note"], "Программа «FK-BA» выполнена")
            self.assertEqual(st["run"]["step"], 5)
            self.assertAlmostEqual(st["q"][3], -30, delta=0.5)        # parked

            await do(op="step_move", name="FK-BA", i=5, to=0)
            self.assertEqual(stored()["FK-BA"]["steps"][0]["type"], "park")
            await do(op="step_del", name="FK-BA", i=0)
            await do(op="prog_create", name="FK-BA-2", copy_of="FK-BA")
            self.assertEqual(stored()["FK-BA-2"]["steps"], stored()["FK-BA"]["steps"])
            await do(op="prog_delete", name="FK-BA")
            self.assertEqual(list(stored()), ["FK-BA-2"])
        self.session(body)


if __name__ == "__main__":
    unittest.main()
