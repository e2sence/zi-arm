"""python3 -m zi_arm --check: ask every controller for its state and command nothing.

The first thing to run on a newly wired arm, and the first thing to run when it misbehaves.
Part of the composition root, like __main__.py."""
import asyncio

from .core.joints import Joints
from .core.ports import MODE_FAULT, MODE_NAMES, MODE_TIMEOUT

ROUNDS = 50
LIMITING = 96          # codes from here up say what limits the output just now; they are not faults
ADVICE = {
    "silent": "no answer: check the controller's power, the CAN cable and its end, its id (default 1) "
              "and bus_map in arm.json",
    "flaky": "answers only sometimes: a loose CAN connector, a missing terminator, or two controllers with one id",
    "fault": "the controller reports a fault: read its code in the moteus documentation; a stop command clears it",
    "low": "supply voltage below 10 V: the motor supply is off or collapsing",
}


async def check(bus, cfg, out=print, period=0.02):
    """Print one line per joint. Returns True when every controller answered every time,
    none is in fault and all have power."""
    joints = Joints(cfg["joints"])
    absent = [j["id"] for j in joints if j.get("absent")]             # not installed yet: not asked, not judged
    asked = [i for i in joints.ids if i not in absent]
    answers = {i: 0 for i in asked}
    last = {}
    for _ in range(ROUNDS):
        got = await bus.exchange({i: None for i in asked}, period)         # None = stop: nothing moves
        for cid, state in got.items():
            if cid in answers:
                answers[cid] += 1
                last[cid] = state
        await asyncio.sleep(period)
    out("%-5s %3s  %-8s %-9s %5s  %6s %5s  %9s %8s" % ("joint", "id", "answers", "mode", "fault", "volts", "temp", "turns", "angle"))
    problems = []
    for j in joints:
        cid, s = j["id"], last.get(j["id"])
        if cid in absent:
            out("%-5s %3d  %s" % (j["name"], cid, "not installed (\"absent\" in the settings)"))
            continue
        if s is None:
            out("%-5s %3d  %-8s" % (j["name"], cid, "0/%d" % ROUNDS))
            problems.append((j["name"], "silent"))
            continue
        out("%-5s %3d  %-8s %-9s %5d  %6.1f %5.0f  %9.4f %8.1f" % (
            j["name"], cid, "%d/%d" % (answers[cid], ROUNDS), MODE_NAMES.get(s.mode, str(s.mode)), s.fault,
            s.voltage, s.temperature, s.position, joints.degrees(j, s.position)))
        if answers[cid] < ROUNDS:
            problems.append((j["name"], "flaky"))
        if s.mode in (MODE_FAULT, MODE_TIMEOUT) or 0 < s.fault < LIMITING:
            problems.append((j["name"], "fault"))
        if s.voltage < 10.0:
            problems.append((j["name"], "low"))
    for name, kind in problems:
        out("%s: %s" % (name, ADVICE[kind]))
    if not problems:
        out("all %d controllers answer; nothing was commanded" % len(asked)
            + ("; %d not installed" % len(absent) if absent else ""))
    await bus.close()
    return not problems
