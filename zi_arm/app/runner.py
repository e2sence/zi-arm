"""Running a program: whole, from a step, or one step at a time."""
import asyncio

from . import fields
from ..domain.errors import Refusal

SHOT_PAUSE_S = 0.4                                     # stands in for the exposure until Zone Inspect is linked


async def _step(session, step):
    arm, kind = session.arm, step["type"]
    if kind == "move":
        await arm.move_to(step["x"], step["y"], step["z"], step.get("yaw", 0.0))
    elif kind == "shot":
        await arm.rest()
        # docs/DEBT.md item 2: the frame is not taken yet, the step only marks where it will be
        session.say("info", "shot", zone=step["zone"])
        await asyncio.sleep(SHOT_PAUSE_S)
    elif kind == "wait":
        await asyncio.sleep(step["s"])
    elif kind == "park":
        await arm.park()


async def _run(session, name, steps, start, single):
    for i in range(start, len(steps)):
        session.run = {"name": name, "step": i, "active": True}
        await _step(session, steps[i])
        if single:
            return
    session.say("done", "program_done", name=name)


async def prog_run(session, msg):
    name = fields.text(msg, "name")
    steps = list(session.programs.steps(name))         # a copy: edits during the run do not change it
    start = fields.integer(msg, "from", 0)
    if not steps:
        raise Refusal("empty_program", name=name)
    if not 0 <= start < len(steps):
        raise Refusal("no_step", step=start + 1)
    await session.begin(_run(session, name, steps, start, bool(msg.get("single"))))


COMMANDS = {"prog_run": prog_run}
