"""Running a program: whole, from a step, or one step at a time; dry, or as the inspection
of one board."""
import asyncio

from . import fields, inspection, register
from ..domain import steps as step_model
from ..domain.errors import Refusal

DRY_SHOT_S = 0.4                                       # a dry run only pauses where a frame would be taken


async def _step(session, name, step, inspect):
    arm, kind = session.arm, step["type"]
    if kind == "move":                                  # where the program's fit to the board puts the point
        await arm.move_to(*register.placed(session.programs.fix(name), step["x"], step["y"], step["z"], step.get("yaw", 0.0)))
    elif kind == "shot":
        await arm.rest()
        if inspect:
            await inspection.shot(session, step["zone"])
        else:
            session.say("info", "shot", zone=step["zone"])
            await asyncio.sleep(DRY_SHOT_S)
    elif kind == "wait":
        await asyncio.sleep(step["s"])
    elif kind == "park":
        await arm.park()


async def _run(session, name, steps, start, single, inspect):
    try:
        if inspect:
            await inspection.begin(session, name)
            if session.programs.fix(name) is None and step_model.marks(steps):
                await register.fit(session, name, step_model.marks(steps))       # once: it is kept with the program
        for i in range(start, len(steps)):
            session.run = {"name": name, "step": i, "active": True}
            await _step(session, name, steps[i], inspect)
            if single:
                return
        if inspect:
            await inspection.finish(session)
        else:
            session.say("done", "program_done", name=name)
    except BaseException:                               # a refusal, or the operator's stop
        if inspect:
            session.aside(inspection.drop(session))     # the service may be slow; a stop must not wait for it
        raise


async def prog_run(session, msg):
    """inspect: run the whole program as the inspection of one board (docs/PROTOCOL.md)."""
    name = fields.text(msg, "name")
    steps = list(session.programs.steps(name))         # a copy: edits during the run do not change it
    start = fields.integer(msg, "from", 0)
    single, inspect = bool(msg.get("single")), bool(msg.get("inspect"))
    if not steps:
        raise Refusal("empty_program", name=name)
    if not 0 <= start < len(steps):
        raise Refusal("no_step", step=start + 1)
    if inspect and (single or start):
        raise Refusal("bad_command", field="inspect")  # a board is inspected by the whole program only
    if inspect and session.inspector is None:
        raise Refusal("inspection_off")
    await session.begin(_run(session, name, steps, start, single, inspect))


async def camera(session, msg):
    """The phone that is this station's camera: its link, QR code and whether it is connected."""
    if session.inspector is None:
        raise Refusal("inspection_off")
    return await session.inspector.camera(bool(msg.get("new")))


COMMANDS = {"prog_run": prog_run, "camera": camera}
