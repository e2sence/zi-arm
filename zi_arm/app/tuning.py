"""The controllers' own settings: gains, limits, current. What they should be is kept in arm.json
(a joint's "controller": {name: value}); what they are is in the controller. These commands read
both, write the first into the second, or take the second as the first (docs/DECISIONS.md, D27).
Nothing here moves the arm, and a controller is written only while its motor is off.
"""
from . import fields
from ..domain.errors import Refusal

# the settings this program keeps, by the controller's own names; nothing else is ever written
SETTINGS = ("servo.pid_position.kp", "servo.pid_position.ki", "servo.pid_position.kd", "servo.pid_position.ilimit",
            "servo.max_current_A", "servopos.position_min", "servopos.position_max",
            "servo.position_derate", "servo.timeout_mode")


def _wanted(joint):
    return {n: v for n, v in joint.get("controller", {}).items() if n in SETTINGS}


def _keep(session, joint):
    """Write the joint's "controller" into the settings file, leaving everything else as it is."""
    if session.settings is None:
        return False
    document = session.settings.load()
    for j in document.get("joints", []):
        if j.get("id") == joint["id"]:
            j["controller"] = dict(joint["controller"])
    session.settings.save(document)
    return True


async def _one(session, index):
    """{"name", "absent", "settings": [{"name", "want", "have"}], "reach"}; want is None when arm.json has
    no value. "reach" is where the controller lets the joint go, in the joint's degrees, beside the
    range the page uses: a zero declared from the page moves the second and not the first (D31)."""
    arm = session.arm
    joint = arm.joints.cfg[index]
    if joint["id"] in arm.absent:
        return {"name": joint["name"], "absent": True, "settings": []}
    have, want = await arm.bench.tuning(index, SETTINGS), _wanted(joint)
    lo, hi, inside = arm.joints.reach(index, have["servopos.position_min"], have["servopos.position_max"])
    return {"name": joint["name"], "absent": False,
            "settings": [{"name": n, "want": want.get(n), "have": have[n]} for n in SETTINGS],
            "reach": {"from": lo if lo is None else round(lo, 1), "to": hi if hi is None else round(hi, 1),
                      "min": joint["min"], "max": joint["max"], "inside": inside}}


def _index(session, msg):
    index = fields.integer(msg, "joint")
    if not 0 <= index < len(session.arm.joints):
        raise Refusal("bad_command", field="joint")
    return index


async def conf_read(session, msg):
    return {"controllers": [await _one(session, i) for i in range(len(session.arm.joints))]}


async def conf_want(session, msg):
    """Change one wanted value in arm.json; the controller is not touched."""
    index, name = _index(session, msg), fields.text(msg, "name")
    if name not in SETTINGS:
        raise Refusal("bad_command", field="name")
    value = fields.number(msg, "value")
    joint = session.arm.joints.cfg[index]
    session.arm.bench.controller_of(index)                      # refuses a joint that has no controller
    joint["controller"] = dict(joint.get("controller", {}), **{name: value})
    return {"saved": _keep(session, joint), "controller": await _one(session, index)}


async def conf_apply(session, msg):
    """Write the wanted values into the controller, to be kept there."""
    index = _index(session, msg)
    values = _wanted(session.arm.joints.cfg[index])
    if not values:
        session.arm.bench.controller_of(index)
        raise Refusal("bad_command", field="controller")
    await session.arm.bench.tune(index, values)
    return {"controller": await _one(session, index)}


async def conf_take(session, msg):
    """Take what the controller holds now as the wanted values (after tuning by hand)."""
    index = _index(session, msg)
    joint = session.arm.joints.cfg[index]
    have = await session.arm.bench.tuning(index, SETTINGS)
    joint["controller"] = {n: round(v, 6) for n, v in have.items() if v is not None}
    return {"saved": _keep(session, joint), "controller": await _one(session, index)}


COMMANDS = {"conf_read": conf_read, "conf_want": conf_want, "conf_apply": conf_apply, "conf_take": conf_take}
