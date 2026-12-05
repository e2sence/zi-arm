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

    def own_pace(self):
        """{id: (velocity, accel)} as configured, turns/s and turns/s^2."""
        return {j["id"]: (j.get("velocity", 0.25), j.get("accel", 0.5)) for j in self.cfg}

    def holding(self):
        """Joints that carry weight and must not be switched off casually."""
        return [j for j in self.cfg if j.get("hold")]
