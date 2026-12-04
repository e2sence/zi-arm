"""The bus: one exchange with every controller per cycle.

Two implementations with the same interface, so everything above runs unchanged on a laptop:
    SimBus      four simulated axes that follow commands with the commanded speed and
                acceleration limits
    MoteusBus   moteus controllers on a pi3hat (Raspberry Pi). NOT YET RUN ON HARDWARE.

exchange(commands, dt) -> replies
    commands  {id: None (motor off) | (position_turns, velocity_limit, accel_limit, max_torque, feedforward_torque)}
    replies   {id: {"pos": turns, "vel": turns/s, "torque": N*m, "mode": int, "fault": int, "done": bool}}
              for the ids that answered
"""
import math

MODE_STOPPED, MODE_FAULT, MODE_POSITION, MODE_TIMEOUT = 0, 1, 10, 11
MODE_NAMES = {MODE_STOPPED: "off", MODE_FAULT: "fault", MODE_POSITION: "position", MODE_TIMEOUT: "timeout"}


class SimBus:
    name = "sim"

    def __init__(self, cfg):
        self.pos, self.vel = {}, {}
        for j in cfg["joints"]:
            start = j.get("sim_start", 0.0)                       # degrees, where the simulated joint wakes up
            self.pos[j["id"]] = j.get("zero", 0.0) + j.get("sign", 1) * start / 360.0
            self.vel[j["id"]] = 0.0

    async def exchange(self, commands, dt):
        got = {}
        for cid, c in commands.items():
            if c is None:
                self.vel[cid] = 0.0
                got[cid] = {"pos": self.pos[cid], "vel": 0.0, "torque": 0.0, "mode": MODE_STOPPED,
                            "fault": 0, "done": False}
                continue
            target, vmax, amax = c[0], c[1], c[2]
            err = target - self.pos[cid]
            want = math.copysign(min(vmax, math.sqrt(2 * amax * abs(err))), err)      # brake in time
            self.vel[cid] += max(-amax * dt, min(amax * dt, want - self.vel[cid]))
            step = self.vel[cid] * dt
            done = abs(err) < 1e-5 or (abs(step) >= abs(err) and abs(self.vel[cid]) <= amax * dt * 1.5)
            if done:
                self.pos[cid], self.vel[cid] = target, 0.0
            else:
                self.pos[cid] += step
            got[cid] = {"pos": self.pos[cid], "vel": self.vel[cid], "torque": c[4], "mode": MODE_POSITION,
                        "fault": 0, "done": done}
        return got

    def push(self, cid, turns):
        """A hand moving a joint whose motor is off. Simulation only."""
        self.pos[cid], self.vel[cid] = turns, 0.0

    async def close(self):
        pass


class MoteusBus:
    name = "moteus"

    def __init__(self, cfg):
        import moteus
        import moteus_pi3hat
        self.m = moteus
        bus_map = {int(bus): list(ids) for bus, ids in cfg["bus_map"].items()}
        self.transport = moteus_pi3hat.Pi3HatRouter(servo_bus_map=bus_map)
        qr = moteus.QueryResolution()
        qr.mode = moteus.INT8
        qr.fault = moteus.INT8
        qr.position = moteus.F32
        qr.velocity = moteus.F32
        qr.torque = moteus.F32
        qr.trajectory_complete = moteus.INT8
        self.ctrl = {j["id"]: moteus.Controller(id=j["id"], query_resolution=qr, transport=self.transport)
                     for j in cfg["joints"]}

    async def exchange(self, commands, dt):
        R = self.m.Register
        out = []
        for cid, c in commands.items():
            if c is None:
                out.append(self.ctrl[cid].make_stop(query=True))
            else:
                out.append(self.ctrl[cid].make_position(
                    position=c[0], velocity=0.0, velocity_limit=c[1], accel_limit=c[2],
                    maximum_torque=c[3], feedforward_torque=c[4], query=True))
        got = {}
        for r in await self.transport.cycle(out):
            v = r.values
            if v.get(R.POSITION) is None:
                continue
            got[r.id] = {"pos": v.get(R.POSITION), "vel": v.get(R.VELOCITY) or 0.0, "torque": v.get(R.TORQUE) or 0.0,
                         "mode": int(v.get(R.MODE, MODE_STOPPED)), "fault": int(v.get(R.FAULT, 0)),
                         "done": bool(v.get(R.TRAJECTORY_COMPLETE, 0))}
        return got

    async def close(self):
        pass
