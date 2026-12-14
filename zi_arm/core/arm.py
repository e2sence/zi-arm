"""The arm as the rest of the program sees it: where it is, go there, hold, let go."""
import asyncio

from ..domain import kin
from ..domain.envelope import Envelope
from ..domain.errors import Refusal
from .cycle import Cycle
from .joints import Joints
from .motion import Motion
from .bench import Bench
from .ports import MODE_NAMES, Pushable


class Arm:
    def __init__(self, cfg, bus):
        self.geometry = cfg["geometry"]
        self.field = cfg.get("field")
        self.wiring = {i: int(port) for port, ids in cfg.get("bus_map", {}).items() for i in ids}   # id -> pi3hat port
        self.absent = {j["id"] for j in cfg["joints"] if j.get("absent")}      # joints not installed yet, stood in for
        self.watchdog = cfg.get("watchdog_s", 0.5)
        self.joints = Joints(cfg["joints"])
        self.envelope = Envelope(cfg.get("travel"), cfg.get("tolerance_deg", 0.5))
        self.cycle = Cycle(bus, self.joints, cfg.get("rate_hz", 50))
        self.motion = Motion(self.cycle, self.joints, self.envelope, cfg)
        self.bench = Bench(self.cycle, self.joints, self.motion, self.absent)

    async def start(self):
        await self.cycle.start()

    async def close(self):
        """Lower the lift if it is held, then motors off and the bus released."""
        if not self.cycle.fault:
            try:
                await self.park()
            except Refusal:
                pass
        self.cycle.targets = None
        await asyncio.sleep(self.cycle.period * 6)     # let the stop commands go out
        await self.cycle.stop()

    # ---- where the arm is ------------------------------------------------------
    def angles(self):
        return self.motion.angles()

    def targets(self):
        """Commanded angle of every joint, None for a joint whose motor is off."""
        c = self.cycle
        return [self.joints.degrees(j, c.targets[j["id"]]) if c.powered(j["id"]) else None for j in self.joints]

    def pose(self):
        return kin.fk(self.angles(), self.geometry)

    def _target_pose(self):
        """Where the commanded angles put the lens; None while any motor is off."""
        t = self.targets()
        return None if None in t else [round(v, 2) for v in kin.fk(t, self.geometry)]

    def zero_view(self):
        """The pose in which every joint reads zero, for the page's set-up picture: the axes and the
        lens from above, the directions of the links and the head, and the pose of the lens."""
        still = [0.0] * len(self.joints)
        points, turn = kin.plan(still, self.geometry)
        return {"points": [[round(v, 1) for v in p] for p in points], "turn": [round(a, 2) for a in turn],
                "pose": [round(v, 1) for v in kin.fk(still, self.geometry)]}

    def z_range(self):
        lo, hi = self.joints.limits[self.envelope.lift]
        return kin.lens_z(self.geometry, lo), kin.lens_z(self.geometry, hi)

    def snapshot(self):
        c = self.cycle
        return {
            "q": [round(a, 3) for a in self.angles()],
            "target": [None if a is None else round(a, 3) for a in self.targets()],
            "pose": [round(v, 2) for v in self.pose()],
            "target_pose": self._target_pose(),
            "joints": [{"name": j["name"], "mode": MODE_NAMES.get(c.state[j["id"]].mode, str(c.state[j["id"]].mode)),
                        "fault": c.state[j["id"]].fault, "torque": round(c.state[j["id"]].torque, 3),
                        "voltage": round(c.state[j["id"]].voltage, 1), "temperature": round(c.state[j["id"]].temperature),
                        "turns": round(c.state[j["id"]].position, 4), "heard": c.heard[j["id"]]}
                       for j in self.joints],
            "cycle_ms": round(c.slowest * 1000), "asked": c.asked,
            "busy": self.motion.busy, "powered": c.targets is not None,
            "fault": c.fault.as_dict() if c.fault else None,
        }

    # ---- planning ---------------------------------------------------------------
    def plan(self, x, y, z, yaw=0.0):
        """Joint angles for a pose; Refusal if the arm cannot stand there."""
        q = kin.ik(x, y, z, yaw, self.geometry, self.joints.limits)
        self.envelope.check(q)
        return q

    # ---- motors -----------------------------------------------------------------
    def grip(self):
        """Every motor on, holding where the arm is now."""
        c = self.cycle
        c.fault, c.pace = None, {}
        c.targets = {i: c.state[i].position for i in self.joints.ids}

    def limp(self):
        """Motors off for leading the arm by hand; joints that carry weight keep their place."""
        c = self.cycle
        c.fault, c.pace = None, {}
        held = {j["id"]: c.state[j["id"]].position for j in self.joints.holding()}
        c.targets = {i: held.get(i) for i in self.joints.ids} if held else None

    def hold(self):
        """Stop where the arm is and keep holding there."""
        c = self.cycle
        c.pace = {}
        if c.targets is not None:
            c.targets = {i: (c.state[i].position if c.powered(i) else None) for i in self.joints.ids}

    def hand(self, degrees):
        """A hand moves the joints whose motors are off. None leaves a joint alone."""
        if not isinstance(self.cycle.bus, Pushable):
            raise Refusal("sim_only")
        for j, d, (lo, hi) in zip(self.joints, degrees, self.joints.limits):
            if d is not None and not self.cycle.powered(j["id"]):
                self.cycle.bus.push(j["id"], self.joints.turns(j, max(lo, min(hi, d))))

    # ---- moves ------------------------------------------------------------------
    async def move(self, degrees, timeout=30.0):
        await self.motion.move(degrees, timeout)

    async def move_to(self, x, y, z, yaw=0.0, timeout=30.0):
        """Put the lens over table point (x, y) at height z, frame turned by yaw."""
        await self.motion.move(self.plan(x, y, z, yaw), timeout)

    async def lift_to(self, z, timeout=15.0):
        """Only the lift moves, to the angle that puts the lens at height z."""
        k = self.envelope.lift
        angle = kin.lift_for(self.geometry, z)
        await self.motion.move([angle if i == k else None for i in range(len(self.joints))], timeout)

    async def rest(self):
        await self.motion.rest()

    async def park(self):
        """Lower the joints that carry weight to their park angle, if they are held."""
        down = [j.get("park", j["min"]) if j.get("hold") and self.cycle.powered(j["id"]) else None
                for j in self.joints]
        if any(d is not None for d in down):
            await self.motion.move(down, timeout=15.0)
