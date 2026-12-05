"""Editing programs. Nothing here moves the arm, so nothing here interrupts a motion."""
from . import fields
from ..domain.errors import Refusal


def _checked(session, step):
    """A step ready to store. A move with "here" takes the lens's place now, and every move
    must be a pose the arm can stand in."""
    if not isinstance(step, dict):
        raise Refusal("bad_step", field="type")
    arm = session.arm
    if step.get("type") == "move":
        if step.get("here"):
            x, y, z, yaw = arm.pose()
            # with the head-turn motor off the head hangs anyhow: the point is taken square
            if arm.targets()[arm.envelope.turn] is None:
                yaw = 0.0
            step = dict(step, x=x, y=y, z=z, yaw=yaw)
        arm.plan(fields.number(step, "x"), fields.number(step, "y"), fields.number(step, "z"),
                 fields.number(step, "yaw", 0.0))
    return step


def prog_create(session, msg):
    session.programs.create(fields.text(msg, "name"), msg.get("copy_of"))


def prog_delete(session, msg):
    session.programs.delete(fields.text(msg, "name"))


def prog_note(session, msg):
    session.programs.note(fields.text(msg, "name"), msg.get("text", ""))


def step_add(session, msg):
    at = None if msg.get("at") is None else fields.integer(msg, "at")
    return {"i": session.programs.add(fields.text(msg, "name"), _checked(session, msg.get("step")), at)}


def step_set(session, msg):
    session.programs.replace(fields.text(msg, "name"), fields.integer(msg, "i"), _checked(session, msg.get("step")))


def step_del(session, msg):
    session.programs.remove(fields.text(msg, "name"), fields.integer(msg, "i"))


def step_move(session, msg):
    session.programs.reorder(fields.text(msg, "name"), fields.integer(msg, "i"), fields.integer(msg, "to"))


COMMANDS = {"prog_create": prog_create, "prog_delete": prog_delete, "prog_note": prog_note,
            "step_add": step_add, "step_set": step_set, "step_del": step_del, "step_move": step_move}
