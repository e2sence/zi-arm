"""The arm as the rest of the program sees it: where it is, go there, hold, let go."""
import asyncio

from ..domain import kin
from ..domain.envelope import Envelope
from ..domain.errors import Refusal
from .cycle import Cycle
from .joints import Joints
from .motion import Motion
from .ports import Garbled, MODE_NAMES, Pushable, Tunable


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

    # ---- setting up -------------------------------------------------------------
    def _still(self):
        if self.motion.busy:
            raise Refusal("busy")

    def zero(self, at):
        """Declare where the joints are: at[i] degrees for joint i, None to leave it.
        The operator has put the arm in a known pose; nothing moves."""
        self._still()
        for i, (angle, (lo, hi)) in enumerate(zip(at, self.joints.limits)):
            if angle is not None and not lo <= angle <= hi:
                raise Refusal("joint_limit", joint=i + 1, angle=round(angle, 1), min=lo, max=hi)
        for i, angle in enumerate(at):
            if angle is not None:
                self.joints.set_zero(i, self.cycle.state[self.joints.ids[i]].position, angle)
        return self.joints.calibration()

    def flip(self, index):
        """Reverse the direction in which joint `index` counts; its present angle stays."""
        self._still()
        if not 0 <= index < len(self.joints):
            raise Refusal("bad_command", field="joint")
        self.joints.flip(index, self.cycle.state[self.joints.ids[index]].position)
        return self.joints.calibration()

    # ---- the controllers' own settings ---------------------------------------------
    def controller_of(self, index):
        if not 0 <= index < len(self.joints):
            raise Refusal("bad_command", field="joint")
        j = self.joints.cfg[index]
        if j["id"] in self.absent or not isinstance(self.cycle.bus, Tunable):
            raise Refusal("no_controller", joint=j["name"])
        return j

    async def tuning(self, index, names):
        """What the controller of joint `index` holds under these names."""
        j = self.controller_of(index)
        return await self._asked(j, self.cycle.bus.read_settings(j["id"], names))

    async def _asked(self, j, talk):
        try:
            return await talk
        except asyncio.TimeoutError:
            raise Refusal("no_answer", joints=[j["name"]])
        except Garbled as said:
            raise Refusal("bad_answer", joint=j["name"], said=str(said))

    async def tune(self, index, values):
        """Write settings into the controller of joint `index`, to be kept. Only with its motor off:
        a controller faults when its settings change under a running motor."""
        j = self.controller_of(index)
        if self.cycle.powered(j["id"]):
            raise Refusal("motor_on", joint=j["name"])
        await self._asked(j, self.cycle.bus.write_settings(j["id"], values))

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
