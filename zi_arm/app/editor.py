"""Editing programs. Nothing here moves the arm, so nothing here interrupts a motion."""
from . import fields, register
from ..domain.errors import Refusal


def _checked(session, name, step, was=None):
    """A step ready to store. A move with "here" takes the lens's place now, and every move
    must be a pose the arm can stand in. Points are kept as taught: in a program fitted to the
    board the arm stands where the fit puts them (app/register.py). A mark is set by `mark_set`
    only; a frame step keeps the one it has (was) while its zone stays."""
    if not isinstance(step, dict):
        raise Refusal("bad_step", field="type")
    arm, fit = session.arm, session.programs.fix(name)
    if step.get("type") == "move":
        if step.get("here"):
            x, y, z, yaw = arm.pose()
            # with the head-turn motor off the head hangs anyhow: the point is taken square
            if arm.targets()[arm.envelope.turn] is None:
                yaw = 0.0
            step = dict(step, **register.taught(fit, x, y, z, yaw))
        arm.plan(*register.placed(fit, fields.number(step, "x"), fields.number(step, "y"), fields.number(step, "z"),
                                  fields.number(step, "yaw", 0.0)))
    elif step.get("type") == "shot":
        same = was and was.get("type") == "shot" and str(was["zone"]) == str(step.get("zone", "")).strip()
        step = dict(step, mark=was.get("mark") if same else None)
    return step


def prog_create(session, msg):
    session.programs.create(fields.text(msg, "name"), msg.get("copy_of"))


def prog_delete(session, msg):
    session.programs.delete(fields.text(msg, "name"))


def prog_note(session, msg):
    session.programs.note(fields.text(msg, "name"), msg.get("text", ""))


def step_add(session, msg):
    at = None if msg.get("at") is None else fields.integer(msg, "at")
    name = fields.text(msg, "name")
    return {"i": session.programs.add(name, _checked(session, name, msg.get("step")), at)}


def step_set(session, msg):
    name, i = fields.text(msg, "name"), fields.integer(msg, "i")
    steps = session.programs.steps(name)
    session.programs.replace(name, i, _checked(session, name, msg.get("step"), steps[i] if 0 <= i < len(steps) else None))


def step_del(session, msg):
    session.programs.remove(fields.text(msg, "name"), fields.integer(msg, "i"))


def step_move(session, msg):
    session.programs.reorder(fields.text(msg, "name"), fields.integer(msg, "i"), fields.integer(msg, "to"))


COMMANDS = {"prog_create": prog_create, "prog_delete": prog_delete, "prog_note": prog_note,
            "step_add": step_add, "step_set": step_set, "step_del": step_del, "step_move": step_move}
