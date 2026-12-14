"""A program step: one action of the arm for a board.

    {"type": "move", "x": .., "y": .., "z": .., "yaw": 0, "label": ".."}    lens over a table point
    {"type": "shot", "zone": "serial" | 1 | 2 ...}                          take the frame of a zone
        a numbered zone may be a mark: "mark": {"offset": [dx, dy], "rotation": deg}, how the zone
        lay in the frame when the mark was set (fractions of the frame, as the service measures)
    {"type": "wait", "s": 1.5}                                              stand still
    {"type": "park"}                                                        lower the lift
"""
from .errors import Refusal

TYPES = ("move", "shot", "wait", "park")
MAX_WAIT_S = 600.0


def _number(step, key, default=None):
    try:
        return float(step[key] if default is None else step.get(key, default))
    except (KeyError, TypeError, ValueError):
        raise Refusal("bad_step", field=key)


def _mark(mark):
    try:
        dx, dy = mark["offset"]
        return {"offset": [round(float(dx), 5), round(float(dy), 5)], "rotation": round(float(mark["rotation"]), 2)}
    except (KeyError, TypeError, ValueError):
        raise Refusal("bad_step", field="mark")


def marks(steps):
    """The marks of a program: for each, the step, the zone, how it was seen, and the point of the
    move before it, where the arm stands to see it. A mark with no move before it is not one."""
    found, at = [], None
    for i, step in enumerate(steps):
        if step["type"] == "move":
            at = [step["x"], step["y"], step["z"], step.get("yaw", 0.0)]
        elif step["type"] == "shot" and step.get("mark") and at:
            found.append({"i": i, "zone": step["zone"], "seen": step["mark"], "at": at})
    return found


def clean(step):
    """The step as it is stored: known fields only, numbers as numbers."""
    if not isinstance(step, dict):
        raise Refusal("bad_step", field="type")
    kind = step.get("type")
    if kind == "move":
        out = {"type": kind, "x": round(_number(step, "x"), 1), "y": round(_number(step, "y"), 1),
               "z": round(_number(step, "z"), 1), "yaw": round(_number(step, "yaw", 0.0), 1)}
        label = str(step.get("label", "")).strip()
        if label:
            out["label"] = label[:40]
        return out
    if kind == "shot":
        zone = str(step.get("zone", "")).strip()
        if not zone:
            raise Refusal("bad_step", field="zone")
        out = {"type": kind, "zone": int(zone) if zone.isdigit() else zone[:20]}
        if step.get("mark") is not None:
            if not isinstance(out["zone"], int):
                raise Refusal("bad_step", field="mark")
            out["mark"] = _mark(step["mark"])
        return out
    if kind == "wait":
        s = _number(step, "s", 1.0)
        if not 0 <= s <= MAX_WAIT_S:
            raise Refusal("bad_step", field="s")
        return {"type": kind, "s": round(s, 2)}
    if kind == "park":
        return {"type": kind}
    raise Refusal("bad_step", field="type")
