"""Setting up the joints: where each one's zero is and which way it counts.

A controller reports turns from wherever it was assembled. The operator puts the arm in a known
pose and declares it; the result goes into arm.json ("zero" and "sign" of each joint), so it
is done once per assembly, not at every start. docs/OPERATIONS.md has the procedure.
"""
from . import fields
from ..domain.errors import Refusal


def _keep(session, calibration):
    """Write zero and sign into the settings file, leaving everything else in it as it is."""
    if session.settings is None:
        return False                                    # a simulated arm on the example settings: nothing to write
    document = session.settings.load()
    by_id = {c["id"]: c for c in calibration}
    for j in document.get("joints", []):
        if j.get("id") in by_id:
            j["zero"], j["sign"] = by_id[j["id"]]["zero"], by_id[j["id"]]["sign"]
    session.settings.save(document)
    return True


def _idle(session):
    if session.moving():
        raise Refusal("busy")


async def _declared(session, work):
    """A controller that stops answering part of the way leaves the joints before it zeroed: the
    file must say what the controllers now hold, so it is written before the refusal goes on."""
    try:
        return await work
    except Refusal:
        _keep(session, session.arm.joints.calibration())
        raise


async def zero(session, msg):
    """at: degrees for each joint as the arm stands now, null to leave a joint."""
    at = fields.angles(msg, "at", len(session.arm.joints))
    if all(a is None for a in at):
        raise Refusal("bad_command", field="at")
    _idle(session)
    calibration = await _declared(session, session.arm.bench.zero(at))
    session.programs.unfix()                            # the arm counts from elsewhere: no fit to a board holds
    return {"joints": calibration, "saved": _keep(session, calibration)}


async def flip(session, msg):
    _idle(session)
    calibration = await _declared(session, session.arm.bench.flip(fields.integer(msg, "joint")))
    session.programs.unfix()
    return {"joints": calibration, "saved": _keep(session, calibration)}


def recount(session, msg):
    """Start the controllers' statistics afresh (answers, the longest cycle); nothing moves."""
    session.arm.cycle.recount()


COMMANDS = {"recount": recount, "zero": zero, "flip": flip}
