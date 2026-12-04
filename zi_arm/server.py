"""The control process: the arm's cycle plus a web page that shows and commands it.

The page gets the arm's state over a WebSocket 20 times a second and sends commands back.
Hand control:
    {"op": "goto", "x": .., "y": .., "z": .., "yaw": 0}     lens over a table point
    {"op": "joints", "q": [q1, q2, q3, q4]}                 joint angles, degrees
    {"op": "stop"}                                          stop here and hold
    {"op": "limp"}                                          motors off for moving by hand (the lift holds)
    {"op": "power"}                                         every motor on, holding here
    {"op": "park"}                                          lower the lift to its park angle
    {"op": "tour", "z": ..}                                 corners and centre of the field
    {"op": "lift", "z": ..}                                 only the lift, to a lens height (for teaching)
    {"op": "push", "q": [..]}                               simulation: a hand moves the joints that are off
Programs (see programs.py):
    {"op": "prog_create", "name": .., "copy_of": ..}        {"op": "prog_delete", "name": ..}
    {"op": "prog_note", "name": .., "text": ..}
    {"op": "step_add", "name": .., "step": {..}, "at": i}   a "move" step with "here": true takes the lens's place now
    {"op": "step_set", "name": .., "i": i, "step": {..}}    {"op": "step_del", "name": .., "i": i}
    {"op": "step_move", "name": .., "i": i, "to": k}
    {"op": "prog_run", "name": .., "from": i, "single": false}
One motion at a time: a new command replaces the one in progress.
"""
import asyncio
import json
import os

from aiohttp import web, WSMsgType

from . import kin
from .arm import Arm, ArmError
from .config import ROOT
from .programs import Programs

WEB = os.path.join(ROOT, "web")
EDITS = ("prog_create", "prog_delete", "prog_note", "step_add", "step_set", "step_del", "step_move")


class Station:
    def __init__(self, arm, sim, programs_path=None):
        self.arm = arm
        self.sim = sim
        self.programs = Programs(programs_path or os.path.join(ROOT, "programs.json"))
        self.clients = set()
        self.motion = None
        self.note = ""                     # last result or refusal, shown on the page
        self.run = None                    # {"name", "step", "active"}: the program step in hand, or the last one done
        self.seq = 0

    def hello(self):
        a = self.arm
        return {"type": "hello", "sim": self.sim, "geometry": a.geo, "field": a.cfg.get("field"),
                "joints": [{"name": j["name"], "min": j["min"], "max": j["max"]} for j in a.joints],
                "z": [round(v, 1) for v in kin.z_range(a.geo, a.joints[3]["min"], a.joints[3]["max"])]}

    def state(self):
        s = self.arm.snapshot()
        s.update(type="state", note=self.note, seq=self.seq, run=self.run)
        s["busy"] = s["busy"] or bool(self.motion and not self.motion.done())     # also between a program's steps
        return s

    # ---- motion ----------------------------------------------------------------
    async def _stop_motion(self):
        if self.motion and not self.motion.done():
            self.motion.cancel()
            await asyncio.gather(self.motion, return_exceptions=True)
        self.motion = None

    async def _guard(self, coro, done):
        try:
            await coro
            if done:
                self.note = done
        except ArmError as e:
            self.note = "Отказ: %s" % e
        except asyncio.CancelledError:
            self.arm.busy = False
            raise
        finally:
            if self.run:
                self.run = dict(self.run, active=False)

    def _start(self, coro, done):
        self.note = ""
        self.motion = asyncio.ensure_future(self._guard(coro, done))

    async def _tour(self, z):
        f = self.arm.cfg.get("field") or {"x0": 280.0, "size": 300.0}
        x0, s = f["x0"], f["size"]
        for x, y in ((x0 + s / 2, 0), (x0, -s / 2), (x0 + s, -s / 2), (x0 + s, s / 2), (x0, s / 2), (x0 + s / 2, 0)):
            self.note = "Обход: точка (%d, %d)" % (x, y)
            await self.arm.move_to(x, y, z)
            await asyncio.sleep(0.5)

    # ---- programs --------------------------------------------------------------
    async def _send_programs(self, to=None):
        data = json.dumps({"type": "programs", "programs": self.programs.data})
        for ws in ([to] if to else list(self.clients)):
            try:
                await ws.send_str(data)
            except Exception:
                self.clients.discard(ws)

    def _checked(self, step):
        """A step ready to store. A move with "here" takes the lens's place now; every move
        must be a pose the arm can stand in."""
        arm = self.arm
        if step.get("type") == "move":
            if step.get("here"):
                x, y, z, yaw = arm.pose()
                # with the head-turn motor off the head hangs anyhow: the point is taken square
                t = (arm.cfg.get("travel") or {}).get("turn", 2)
                if arm.target_angles()[t] is None:
                    yaw = 0.0
                step = dict(step, x=x, y=y, z=z, yaw=yaw)
            arm.plan(float(step["x"]), float(step["y"]), float(step["z"]), float(step.get("yaw", 0.0)))
        return step

    async def _edit(self, op, m):
        p, name = self.programs, str(m.get("name", "")).strip()
        try:
            if op == "prog_create":
                p.create(name, m.get("copy_of"))
                self.note = "Программа «%s» создана" % name
            elif op == "prog_delete":
                p.delete(name)
                self.note = "Программа «%s» удалена" % name
            elif op == "prog_note":
                p.note(name, m.get("text", ""))
            elif op == "step_add":
                p.add(name, self._checked(m["step"]), m.get("at"))
                self.note = "Шаг добавлен"
            elif op == "step_set":
                p.set(name, m["i"], self._checked(m["step"]))
                self.note = "Шаг %d изменён" % (int(m["i"]) + 1)
            elif op == "step_del":
                p.remove(name, m["i"])
            elif op == "step_move":
                p.move(name, m["i"], m["to"])
        except (ArmError, KeyError, ValueError) as e:
            self.note = "Отказ: %s" % (e.args[0] if e.args else e)
        await self._send_programs()

    async def _step(self, step):
        arm, t = self.arm, step["type"]
        if t == "move":
            await arm.move_to(step["x"], step["y"], step["z"], step.get("yaw", 0.0))
        elif t == "shot":
            await arm.rest()
            # the link to Zone Inspect comes with the inspection cycle; for now the shot is only marked
            self.note = "Кадр: зона %s (пока без Zone Inspect)" % step["zone"]
            await asyncio.sleep(0.4)
        elif t == "wait":
            await asyncio.sleep(step["s"])
        elif t == "park":
            await arm.park()

    async def _run_program(self, name, start, single):
        steps = list(self.programs.steps(name))
        if not steps:
            raise ArmError("program '%s' has no steps" % name)
        if not 0 <= start < len(steps):
            raise ArmError("no step %d in '%s'" % (start + 1, name))
        for i in range(start, len(steps)):
            self.run = {"name": name, "step": i, "active": True}
            await self._step(steps[i])
            if single:
                break
        if not single:
            self.note = "Программа «%s» выполнена" % name

    # ---- commands --------------------------------------------------------------
    async def command(self, m):
        op = m.get("op")
        arm = self.arm
        self.seq += 1
        if op == "push":                               # a hand on the simulated arm: no motion to replace
            try:
                arm.hand([None if v is None else float(v) for v in m["q"]])
            except ArmError as e:
                self.note = "Отказ: %s" % e
            return
        if op in EDITS:
            await self._edit(op, m)
            return
        await self._stop_motion()
        if op == "prog_run":
            try:
                name = str(m.get("name", "")).strip()
                self.programs.steps(name)
                self._start(self._run_program(name, int(m.get("from", 0)), bool(m.get("single"))), "")
            except KeyError as e:
                self.note = "Отказ: %s" % e.args[0]
        elif op == "stop":
            arm.hold()
            self.note = "Остановлено"
        elif op == "power":
            arm.grip()
            self.note = "Моторы включены"
        elif op == "limp":
            arm.limp()
            self.note = "Моторы отпущены, подъём держит"
        elif op == "goto":
            self._start(arm.move_to(float(m["x"]), float(m["y"]), float(m["z"]), float(m.get("yaw", 0.0))), "На месте")
        elif op == "joints":
            self._start(arm.move([float(v) for v in m["q"]]), "На месте")
        elif op == "lift":
            self._start(arm.lift_to(float(m["z"])), "Подъём на месте")
        elif op == "park":
            self._start(arm.park(), "Подъём опущен")
        elif op == "tour":
            self._start(self._tour(float(m.get("z", 200.0))), "Обход закончен")
        else:
            self.note = "Неизвестная команда: %s" % op

    # ---- web -------------------------------------------------------------------
    async def ws(self, request):
        ws = web.WebSocketResponse(heartbeat=10)
        await ws.prepare(request)
        await ws.send_json(self.hello())
        await self._send_programs(ws)
        self.clients.add(ws)
        try:
            async for msg in ws:
                if msg.type != WSMsgType.TEXT:
                    continue
                try:
                    await self.command(json.loads(msg.data))
                except (ValueError, KeyError, TypeError) as e:
                    self.note = "Плохая команда: %s" % e
        finally:
            self.clients.discard(ws)
        return ws

    async def broadcast(self):
        while True:
            await asyncio.sleep(0.05)
            if not self.clients:
                continue
            data = json.dumps(self.state())
            for ws in list(self.clients):
                try:
                    await ws.send_str(data)
                except Exception:
                    self.clients.discard(ws)


STATION = web.AppKey("station", Station)


async def index(request):
    return web.FileResponse(os.path.join(WEB, "index.html"), headers={"Cache-Control": "no-store"})


async def api_state(request):
    return web.json_response(request.app[STATION].state())


async def serve(cfg, bus, host, port, sim, programs_path=None, ready=None):
    arm = Arm(cfg, bus)
    await arm.start()
    st = Station(arm, sim, programs_path)
    app = web.Application()
    app[STATION] = st
    app.router.add_get("/", index)
    app.router.add_get("/ws", st.ws)
    app.router.add_get("/api/state", api_state)
    app.router.add_static("/", WEB)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, host, port).start()
    print("zi_arm: %s, page at http://%s:%d/" % ("SIMULATED arm" if sim else "arm on pi3hat",
                                                 "localhost" if host in ("0.0.0.0", "") else host, port), flush=True)
    caster = asyncio.ensure_future(st.broadcast())
    if ready:
        ready.set_result(st)
    try:
        await asyncio.Event().wait()
    finally:
        caster.cancel()
        await st._stop_motion()
        await arm.close()                  # park and motors off on the way out, Ctrl+C included
        await runner.cleanup()
