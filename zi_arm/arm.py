"""The arm: the command cycle, joint moves, moves to a point over the table.

Commands go to every controller in every cycle, whatever else the program is doing: a
controller that hears nothing for its watchdog time stops holding, and the lift carries weight.
"""
import asyncio
import math
import time

from . import kin
from .bus import MODE_FAULT, MODE_TIMEOUT, MODE_NAMES


class ArmError(Exception):
    pass


def travel_time(d, v, a):
    """Time of a move over distance d with speed limit v and acceleration a (trapezoid)."""
    d = abs(d)
    if d <= 0:
        return 0.0
    if d < v * v / a:
        return 2.0 * math.sqrt(d / a)
    return d / v + v / a


class Arm:
    def __init__(self, cfg, bus):
        self.cfg = cfg
        self.bus = bus
        self.joints = cfg["joints"]
        self.geo = cfg["geometry"]
        self.period = 1.0 / cfg.get("rate_hz", 50)
        self.limits = [(j["min"], j["max"]) for j in self.joints]
        self.targets = None                # None: every motor off; else {id: position in turns, or None for off}
        self.pace = {}                     # {id: (velocity, accel)} of the move in progress
        self.state = {}                    # last reply of every controller
        self.cycles = 0
        self.silent = {j["id"]: 0 for j in self.joints}
        self.error = None
        self.busy = False
        self._task = None

    # ---- the cycle -----------------------------------------------------------
    async def start(self):
        await self._cycle(self.period)
        missing = [j["name"] for j in self.joints if j["id"] not in self.state]
        if missing:
            raise ArmError("no answer from %s: check power, wiring, ids and bus_map" % ", ".join(missing))
        self._task = asyncio.ensure_future(self._run())

    def _feedforward(self, j):
        """Torque that carries the weight on a lift joint: gravity_nm at level bars, times cos(angle)."""
        g = j.get("gravity_nm", 0.0)
        if not g or j["id"] not in self.state:
            return 0.0
        return j.get("sign", 1) * g * math.cos(math.radians(self._deg(j, self.state[j["id"]]["pos"])))

    async def _cycle(self, dt):
        cmds = {}
        for j in self.joints:
            cid = j["id"]
            t = None if self.targets is None else self.targets.get(cid)
            if t is None:
                cmds[cid] = None
            else:
                v, a = self.pace.get(cid, (j.get("velocity", 0.25), j.get("accel", 0.5)))
                cmds[cid] = (t, v, a, j.get("torque", 1.0), self._feedforward(j))
        got = await self.bus.exchange(cmds, dt)
        for j in self.joints:
            cid = j["id"]
            if cid in got:
                self.state[cid] = got[cid]
                self.silent[cid] = 0
            else:
                self.silent[cid] += 1
        self.cycles += 1

    async def _run(self):
        last = time.monotonic()
        try:
            while True:
                t0 = time.monotonic()
                await self._cycle(min(0.1, max(1e-3, t0 - last)))
                last = t0
                for j in self.joints:
                    s = self.state[j["id"]]
                    powered = self.targets is not None and self.targets.get(j["id"]) is not None
                    if s["mode"] in (MODE_FAULT, MODE_TIMEOUT) and powered:
                        self.error = "%s: %s, fault code %d" % (
                            j["name"], "fault" if s["mode"] == MODE_FAULT else "watchdog timeout", s["fault"])
                    elif self.silent[j["id"]] > 25:
                        self.error = "%s stopped answering" % j["name"]
                if self.error:
                    self.targets = None            # everything off; the next cycles send stop
                await asyncio.sleep(max(0.0, self.period - (time.monotonic() - t0)))
        except asyncio.CancelledError:
            pass

    # ---- where the arm is ------------------------------------------------------
    def _deg(self, j, turns):
        return kin.wrap(j.get("sign", 1) * (turns - j.get("zero", 0.0)) * 360.0)

    def angles(self):
        return [self._deg(j, self.state[j["id"]]["pos"]) for j in self.joints]

    def target_angles(self):
        """Commanded angle of every joint, None for a joint whose motor is off."""
        out = []
        for j in self.joints:
            t = None if self.targets is None else self.targets.get(j["id"])
            out.append(None if t is None else self._deg(j, t))
        return out

    def pose(self):
        return kin.fk(self.angles(), self.geo)

    def moving(self):
        return any(abs(self.state[j["id"]]["vel"]) > 1e-3 for j in self.joints)

    def snapshot(self):
        x, y, z, yaw = self.pose()
        return {
            "q": [round(a, 3) for a in self.angles()],
            "target": [None if a is None else round(a, 3) for a in self.target_angles()],
            "pose": [round(x, 2), round(y, 2), round(z, 2), round(yaw, 2)],
            "joints": [{"name": j["name"], "mode": MODE_NAMES.get(self.state[j["id"]]["mode"],
                                                               "mode %d" % self.state[j["id"]]["mode"]),
                        "fault": self.state[j["id"]]["fault"],
                        "torque": round(self.state[j["id"]]["torque"], 3)} for j in self.joints],
            "busy": self.busy, "error": self.error, "powered": self.targets is not None,
        }

    # ---- motors off / hold -----------------------------------------------------
    def limp(self, everything=False):
        """Motors off, for moving the arm by hand. Joints that carry weight ("hold") keep
        their place unless everything=True."""
        self.error = None
        self.pace = {}
        held = {} if everything else {j["id"]: self.state[j["id"]]["pos"] for j in self.joints if j.get("hold")}
        self.targets = {j["id"]: held.get(j["id"]) for j in self.joints} if held else None

    def grip(self):
        """Every motor on, holding where the arm is now."""
        self.error = None
        self.pace = {}
        self.targets = {j["id"]: self.state[j["id"]]["pos"] for j in self.joints}

    def hold(self):
        """Stop where the arm is and keep holding there."""
        self.pace = {}
        if self.targets is not None:
            self.targets = {j["id"]: (None if self.targets.get(j["id"]) is None else self.state[j["id"]]["pos"])
                            for j in self.joints}

    # ---- moves -----------------------------------------------------------------
    def plan(self, x, y, z, yaw=0.0):
        """Joint angles for a pose, or ArmError saying why the arm cannot stand there."""
        try:
            q = kin.ik(x, y, z, yaw, self.geo, self.limits)
        except kin.KinError as e:
            raise ArmError(str(e))
        self._check_end(q)
        return q

    def _check_end(self, q):
        tr = self.cfg.get("travel")
        if not tr or not tr.get("clear") or len(q) != len(self.joints):
            return
        k, safe, t = tr["joint"], tr["above"], tr.get("turn", 2)
        if q[k] < safe - self.cfg.get("tolerance_deg", 0.5) and self._head_in_link(q[t], q[t]):
            raise ArmError("there the phone would sit in link 2: this spot needs the lens at %.0f mm or higher"
                           % math.ceil(kin.z_range(self.geo, safe, safe)[0]))

    async def move_to(self, x, y, z, yaw=0.0, timeout=30.0):
        """Put the lens over table point (x, y) at height z, frame turned by yaw."""
        await self.move(self.plan(x, y, z, yaw), timeout)

    async def lift_to(self, z, timeout=15.0):
        """Only the lift moves: to the angle that puts the lens at height z. For teaching,
        with the other motors off."""
        s = (z - self.geo["lens_height"]) / self.geo["lift_bar"]
        if abs(s) > 1.0:
            raise ArmError("height %.0f mm is beyond the lift" % z)
        k = (self.cfg.get("travel") or {}).get("joint", len(self.joints) - 1)
        await self.move([math.degrees(math.asin(s)) if i == k else None for i in range(len(self.joints))], timeout)

    def hand(self, degrees):
        """Simulation: a hand moves the joints whose motors are off. None leaves a joint alone."""
        if not hasattr(self.bus, "push"):
            raise ArmError("only a simulated arm can be pushed from the page: lead the real one by hand")
        for j, d in zip(self.joints, degrees):
            off = self.targets is None or self.targets.get(j["id"]) is None
            if d is not None and off:
                d = max(j["min"], min(j["max"], d))
                self.bus.push(j["id"], j.get("zero", 0.0) + j.get("sign", 1) * d / 360.0)

    def _head_in_link(self, lo, hi):
        """True if a head-turn sweep from lo to hi degrees enters the sector where, with the lift
        low, the phone head runs into link 2. No "clear" in the config: every angle counts."""
        tr = self.cfg["travel"]
        clear = tr.get("clear")
        if not clear:
            return True
        return min(lo, hi) <= clear[0] or max(lo, hi) >= clear[1]

    async def move(self, degrees, timeout=30.0):
        """Go to joint angles (degrees) and return once every joint has arrived and the arm has
        come to rest. None leaves a joint as it is (off stays off).

        "travel" in the config describes the one place where the arm can hit itself: with the
        lift ("joint") below "above" degrees the phone head is level with link 2, and it runs
        into the link when the head turn ("turn") leaves the sector "clear". A move whose head
        turn stays inside the sector goes straight, all joints together. A move that would pass
        through the link with the lift low goes round it: lift, travel, lower. A pose that
        ends inside the link is refused."""
        self.busy = True
        try:
            tr = self.cfg.get("travel")
            if not tr or len(degrees) != len(self.joints):
                return await self._move(degrees, timeout)
            k, safe, t = tr["joint"], tr["above"], tr.get("turn", 2)
            tol = self.cfg.get("tolerance_deg", 0.5)
            now = self.angles()
            end = degrees[k] if degrees[k] is not None else now[k]
            turn_end = degrees[t] if degrees[t] is not None else now[t]
            self._check_end([d if d is not None else c for d, c in zip(degrees, now)])
            turning = any(d is not None and abs(d - c) > tol
                          for i, (d, c) in enumerate(zip(degrees, now)) if i != k)
            low = now[k] < safe - tol or end < safe - tol
            if not turning or not low or not self._head_in_link(now[t], turn_end):
                return await self._move(degrees, timeout)

            def only(v):
                return [v if i == k else None for i in range(len(degrees))]

            if now[k] < safe - tol:
                await self._move(only(safe), timeout, settle=False)                       # up
            await self._move([max(end, safe) if i == k else d for i, d in enumerate(degrees)],
                             timeout, settle=end >= safe)
            if end < safe:
                await self._move(only(end), timeout)                                      # down
        finally:
            self.busy = False

    async def _move(self, degrees, timeout=30.0, settle=True):
        if len(degrees) != len(self.joints):
            raise ArmError("%d angles given, the arm has %d joints" % (len(degrees), len(self.joints)))
        for j, d in zip(self.joints, degrees):
            if d is not None and not j["min"] - 1e-6 <= d <= j["max"] + 1e-6:
                raise ArmError("%s: %.1f° is outside its limits %s..%s" % (j["name"], d, j["min"], j["max"]))
        self.error = None
        now = self.angles()
        targets = dict(self.targets or {})
        dist = {}
        for j, d, cur in zip(self.joints, degrees, now):
            if d is None:
                targets.setdefault(j["id"], None)
                continue
            # relative to where the joint is now, so the controller's turn count does not matter
            dist[j["id"]] = (d - cur) / 360.0
            targets[j["id"]] = self.state[j["id"]]["pos"] + j.get("sign", 1) * dist[j["id"]]
        # every joint is slowed to the pace of the slowest, so they arrive together
        own = {j["id"]: (j.get("velocity", 0.25), j.get("accel", 0.5)) for j in self.joints}
        times = {cid: travel_time(d, *own[cid]) for cid, d in dist.items()}
        total = max(times.values()) if times else 0.0
        pace = {}
        for cid, t in times.items():
            k = t / total if total > 0 else 1.0
            v, a = own[cid]
            pace[cid] = (max(v * k, 1e-3), max(a * k * k, 1e-3)) if k > 0 else (v, a)
        self.pace = pace
        self.targets = targets
        moving = [(j, d) for j, d in zip(self.joints, degrees) if d is not None]
        tol = self.cfg.get("tolerance_deg", 0.5)
        start, t0 = self.cycles, time.monotonic()
        while moving:
            await asyncio.sleep(self.period)
            if self.error:
                raise ArmError(self.error)
            if self.cycles - start >= 3 and all(self.state[j["id"]]["done"] for j, _ in moving):
                off = [abs(kin.wrap(self._deg(j, self.state[j["id"]]["pos"]) - d)) for j, d in moving]
                if max(off) <= tol:
                    break
            if time.monotonic() - t0 > timeout:
                self.targets = None
                raise ArmError("move not finished in %.0f s (blocked, or the torque limit is too low)" % timeout)
        if settle:
            await self.rest()
        if self.error:
            raise ArmError(self.error)

    async def rest(self, timeout=3.0):
        """Wait until the arm stands still: every joint slower than rest_dps for settle_s."""
        need = self.cfg.get("settle_s", 0.4)
        limit = self.cfg.get("rest_dps", 0.5) / 360.0
        t0 = still = time.monotonic()
        while time.monotonic() - still < need:
            await asyncio.sleep(self.period)
            if any(abs(self.state[j["id"]]["vel"]) > limit for j in self.joints):
                still = time.monotonic()
            if time.monotonic() - t0 > timeout + need:
                raise ArmError("the arm does not come to rest (shaking, or the gains are too soft)")

    async def park(self):
        """Lower the joints that carry weight to their park angle."""
        down = [j.get("park", j["min"]) if j.get("hold") and self.targets and self.targets.get(j["id"]) is not None
                else None for j in self.joints]
        if any(d is not None for d in down):
            self.busy = True
            try:
                await self._move(down, timeout=15.0)
            finally:
                self.busy = False

    async def close(self):
        """Park, then motors off."""
        if not self.error:
            try:
                await self.park()
            except ArmError:
                pass
        self.targets = None
        for _ in range(3):
            await asyncio.sleep(self.period * 2)
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
        await self.bus.close()
