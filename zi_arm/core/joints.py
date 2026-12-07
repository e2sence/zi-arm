"""The joints as configured: controller ids, direction, zero, limits, and the conversion
between a controller's turns and a joint's degrees."""
from ..domain import kin


class Joints:
    def __init__(self, cfg):
        self.cfg = cfg                                  # the "joints" list of arm.json, in joint order
        self.ids = [j["id"] for j in cfg]
        self.names = [j["name"] for j in cfg]
        self.limits = [(j["min"], j["max"]) for j in cfg]

    def __len__(self):
        return len(self.cfg)

    def __iter__(self):
        return iter(self.cfg)

    def degrees(self, j, turns):
        """A controller position as the joint's angle, in -180..180."""
        return kin.wrap(j.get("sign", 1) * (turns - j.get("zero", 0.0)) * 360.0)

    def turns(self, j, degrees):
        """The controller position for a joint angle, within one turn of the zero."""
        return j.get("zero", 0.0) + j.get("sign", 1) * degrees / 360.0

    def reach(self, index, low, high):
        """The controller's limits of travel (turns, None for none) as the joint's degrees, not wrapped:
        (from, to, whether the joint's own range lies inside them)."""
        j = self.cfg[index]
        ends = [None if t is None else j.get("sign", 1) * (t - j.get("zero", 0.0)) * 360.0 for t in (low, high)]
        lo, hi = ends if j.get("sign", 1) > 0 else ends[::-1]
        return lo, hi, (lo is None or lo <= j["min"]) and (hi is None or hi >= j["max"])

    def set_zero(self, index, turns, angle=0.0):
        """Make the controller position `turns` read as `angle` degrees on joint `index`."""
        j = self.cfg[index]
        j["zero"] = turns - j.get("sign", 1) * angle / 360.0

    def flip(self, index, turns):
        """Reverse a joint's direction, keeping the angle it reads at controller position `turns`."""
        j = self.cfg[index]
        angle = self.degrees(j, turns)
        j["sign"] = -j.get("sign", 1)
        self.set_zero(index, turns, angle)

    def calibration(self):
        """What setting up the joints decides: [{"name", "id", "zero", "sign"}]."""
        return [{"name": j["name"], "id": j["id"], "zero": round(j.get("zero", 0.0), 6), "sign": j.get("sign", 1)}
                for j in self.cfg]

    def own_pace(self):
        """{id: (velocity, accel)} as configured, turns/s and turns/s^2."""
        return {j["id"]: (j.get("velocity", 0.25), j.get("accel", 0.5)) for j in self.cfg}

    def pace(self):
        """[(velocity, accel)] as configured, in the joint's own degrees/s and degrees/s^2."""
        own = self.own_pace()
        return [(own[i][0] * 360.0, own[i][1] * 360.0) for i in self.ids]

    def set_pace(self, index, velocity, accel):
        """Give joint `index` its own speed and acceleration limits, degrees/s and degrees/s^2."""
        self.cfg[index]["velocity"], self.cfg[index]["accel"] = round(velocity / 360.0, 6), round(accel / 360.0, 6)

    def holding(self):
        """Joints that carry weight and must not be switched off casually."""
        return [j for j in self.cfg if j.get("hold")]
