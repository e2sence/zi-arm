"""Fitting a program to the board by marks: zones of the recipe whose place in the frame was
recorded when the program was taught.

The arm goes to each mark's point and asks the service where the zone lies in the frame now
(a try: no board, nothing written). Two small moves show how the picture follows the lens, so
neither the camera's scale nor the way the phone is turned needs to be known; then the lens is
moved until the zone lies as it was recorded. The found points against the taught ones give a
plane transform (domain/fit.py), kept with the program:

    "fix": {"a", "b", "turn": degrees, "shift": mm, "marks": n, "when", "of"}

Every move of the program then goes where the transform puts its point, the frame turned with
it. The steps stay as they were taught.
"""
import math

from . import fields, pictures
from ..domain import fit as plane
from ..domain import steps as step_model
from ..domain.errors import Refusal

JOG_MM = 3.0                                            # the two small moves that show how the picture follows
CLOSE_MM = 0.3                                          # a mark is found when the picture is off by no more
TRIES = 4                                               # corrections per mark
NEAR_MM = 2.0                                           # a mark is set with the lens at its point
MAX_SHIFT_MM, MAX_TURN_DEG, MAX_STRETCH = 60.0, 10.0, 0.1      # a fit beyond these is a mistake, not a board


def placed(fit, x, y, z, yaw):
    """Where the arm stands for a taught point."""
    if not fit:
        return x, y, z, yaw
    px, py = plane.apply(fit, x, y)
    return px, py, z, yaw + fit["turn"]


def taught(fit, x, y, z, yaw):
    """The point to keep in a step for the arm standing here."""
    if fit:
        (x, y), yaw = plane.apply(plane.inverse(fit), x, y), yaw - fit["turn"]
    return {"x": x, "y": y, "z": z, "yaw": yaw}


async def _lies(inspector, name, zone):
    """Where the zone lies in the frame now: the service's fit, or a refusal when it is not seen."""
    seen = (await inspector.try_zone(name, zone))["fit"]
    if not seen or not seen.get("aligned"):
        raise Refusal("mark_not_found", zone=zone)
    return seen


async def _off(session, name, mark):
    seen = await _lies(session.inspector, name, mark["zone"])
    return [seen["offset"][0] - mark["seen"]["offset"][0], seen["offset"][1] - mark["seen"]["offset"][1]]


async def _find(session, name, mark, x, y, z, yaw):
    """The point where the mark's zone lies in the frame as it was recorded, starting from (x, y)."""
    async def at(px, py):
        await session.arm.move_to(px, py, z, yaw)
        await session.arm.rest()
        return await _off(session, name, mark)
    off = await at(x, y)
    by_x, by_y = await at(x + JOG_MM, y), await at(x, y + JOG_MM)
    follows = [[(by_x[0] - off[0]) / JOG_MM, (by_y[0] - off[0]) / JOG_MM],
               [(by_x[1] - off[1]) / JOG_MM, (by_y[1] - off[1]) / JOG_MM]]
    for attempt in range(TRIES + 1):
        away = plane.solve(follows, off)                # how far the lens is from where the picture is right, mm
        if away is None:
            raise Refusal("mark_not_found", zone=mark["zone"])     # the picture does not follow the lens
        if math.hypot(*away) <= CLOSE_MM:
            return x, y
        if attempt < TRIES:
            x, y = x - away[0], y - away[1]
            off = await at(x, y)
    raise Refusal("mark_not_reached", zone=mark["zone"], off=round(math.hypot(*away), 1))


async def fit(session, name, marks):
    """Find every mark and keep the transform; the arm ends at the last mark."""
    before, src, dst = session.programs.fix(name), [], []
    for mark in marks:
        session.run = {"name": name, "step": mark["i"], "active": True}
        x, y, z, yaw = mark["at"]
        found = await _find(session, name, mark, *placed(before, x, y, z, yaw))
        session.say("info", "mark_found", zone=mark["zone"], off=round(math.hypot(found[0] - x, found[1] - y), 1))
        src.append((x, y))
        dst.append(found)
    t = plane.transform(src, dst)
    shift = max(math.hypot(q[0] - p[0], q[1] - p[1]) for p, q in zip(src, dst))
    turn = plane.turn(t)
    if shift > MAX_SHIFT_MM or abs(turn) > MAX_TURN_DEG or abs(plane.scale(t) - 1) > MAX_STRETCH:
        raise Refusal("fit_unsound", shift=round(shift, 1), turn=round(turn, 2))
    session.programs.fixed(name, dict(t, turn=round(turn, 3), shift=round(shift, 1), marks=len(marks)))
    session.say("done", "fitted", name=name, marks=len(marks), shift=round(shift, 1), turn=round(turn, 2))


async def prog_fix(session, msg):
    """Fit the program to the board now: the arm goes round the marks."""
    name = fields.text(msg, "name")
    marks = step_model.marks(session.programs.steps(name))
    if session.inspector is None:
        raise Refusal("inspection_off")
    if not marks:
        raise Refusal("no_marks", name=name)
    await session.begin(fit(session, name, marks))


def prog_unfix(session, msg):
    session.programs.unfix(fields.text(msg, "name"))


async def mark_set(session, msg):
    """Make the frame step i a mark, recording how its zone lies in the frame now (the lens must
    stand at the point of the move before it), or with "on": false make it an ordinary step."""
    name, i = fields.text(msg, "name"), fields.integer(msg, "i")
    steps = session.programs.steps(name)
    step = steps[i] if 0 <= i < len(steps) else None
    if not step or step["type"] != "shot" or not isinstance(step["zone"], int):
        raise Refusal("bad_command", field="i")
    if not msg.get("on", True):
        session.programs.replace(name, i, {"type": "shot", "zone": step["zone"]})
        return
    inspector = pictures.camera(session)
    point = next((s for s in reversed(steps[:i]) if s["type"] == "move"), None)
    here = session.arm.pose()
    there = point and placed(session.programs.fix(name), point["x"], point["y"], point["z"], point.get("yaw", 0.0))
    if not point or math.hypot(here[0] - there[0], here[1] - there[1]) > NEAR_MM or abs(here[2] - there[2]) > NEAR_MM:
        raise Refusal("not_at_point", step=i + 1)
    seen = await _lies(inspector, name, step["zone"])
    session.programs.replace(name, i, dict(step, mark={"offset": seen["offset"], "rotation": seen.get("rotation_deg") or 0.0}))


COMMANDS = {"prog_fix": prog_fix, "prog_unfix": prog_unfix, "mark_set": mark_set}
