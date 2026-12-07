"""How fast each joint moves on its own: its speed limit and its acceleration limit. They are kept
in arm.json ("velocity" and "accel" of a joint) and can be changed while the station runs; the
next move uses them. The reply also says what a move of a given length looks like under them
(domain/profile.py, shape), so the page can draw it without doing the sums itself.

When several joints move together, the slower ones set the time and the others are held back to
arrive with them (profile.paced): a joint is then slower than its own limits, never faster.
"""
from . import fields
from ..domain import profile
from ..domain.errors import Refusal

VELOCITY = (1.0, 360.0)                                # degrees/s a joint may be given
ACCEL = (1.0, 3600.0)                                  # degrees/s^2
TRAVEL = (1.0, 340.0)                                  # degrees: the length of the move that is pictured


def _within(msg, key, bounds, default=None):
    value = fields.number(msg, key, default)
    if not bounds[0] <= value <= bounds[1]:
        raise Refusal("bad_command", field=key)
    return value


def _table(session, msg):
    travel = _within(msg, "travel", TRAVEL, 45.0)
    rows = []
    for j, (v, a) in zip(session.arm.joints, session.arm.joints.pace()):
        s = profile.shape(travel, v, a)
        rows.append({"name": j["name"], "velocity": round(v, 2), "accel": round(a, 2),
                     "time": round(s["time"], 3), "ramp": round(s["ramp"], 3), "peak": round(s["peak"], 2)})
    return {"travel": travel, "pace": rows}


def _keep(session, joint):
    """Write the joint's velocity and accel into the settings file, leaving everything else as it is."""
    if session.settings is None:
        return False
    document = session.settings.load()
    for j in document.get("joints", []):
        if j.get("id") == joint["id"]:
            j["velocity"], j["accel"] = joint["velocity"], joint["accel"]
    session.settings.save(document)
    return True


def pace_read(session, msg):
    return _table(session, msg)


def pace_set(session, msg):
    """joint (0-based), velocity (degrees/s), accel (degrees/s^2); travel as in pace_read."""
    index = fields.integer(msg, "joint")
    if not 0 <= index < len(session.arm.joints):
        raise Refusal("bad_command", field="joint")
    velocity, accel = _within(msg, "velocity", VELOCITY), _within(msg, "accel", ACCEL)
    _table(session, msg)                               # refuses a bad travel before anything changes
    if session.moving():
        raise Refusal("busy")                          # a move in progress keeps the limits it started with
    session.arm.joints.set_pace(index, velocity, accel)
    return dict(_table(session, msg), saved=_keep(session, session.arm.joints.cfg[index]))


COMMANDS = {"pace_read": pace_read, "pace_set": pace_set}
