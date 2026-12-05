"""One board through the inspection service, driven by a program's "shot" steps.

    shot "serial"  -> the service reads the board's code and starts the board
    shot N         -> the service checks zone N
    program end    -> the service saves the board and gives the verdict

What happened to the board is kept in session.board for the page:
    {"recipe", "serial", "zones": {"1": {"status", "verdict", "label"}}, "verdict", "reason", "url", "active"}
"""
from ..domain.errors import Refusal


async def begin(session, recipe):
    """Load the recipe before the arm moves, so a wrong name fails at once."""
    if session.inspector is None:
        raise Refusal("inspection_off")
    await session.inspector.open(recipe)
    session.board = {"recipe": recipe, "serial": None, "zones": {}, "verdict": None, "reason": "",
                     "url": "", "active": True}


async def shot(session, zone):
    """Take the frame of a step: the serial number or a zone."""
    board = session.board
    if zone == "serial":
        b = await session.inspector.board()
        board.update(serial=b["serial"], zones={})
        session.say("info", "board_started", serial=b["serial"], previous=b["previous"])
        return
    z = await session.inspector.zone(int(zone))
    board["zones"][str(z["zone"])] = {"status": z["status"], "verdict": z["verdict"], "label": z["label"]}
    session.say("info", "zone_checked", zone=z["zone"], status=z["status"])


async def finish(session):
    r = await session.inspector.finish()
    session.board.update(serial=r["serial"], verdict=r["verdict"], reason=r["reason"], url=r["url"], active=False)
    session.say("done", "board_done", serial=r["serial"], verdict=r["verdict"])


async def drop(session):
    """The cycle broke off: tell the service to forget the board. Best effort."""
    if session.board and session.board.get("active"):
        session.board["active"] = False
        try:
            await session.inspector.abort()
        except Refusal:
            pass                                        # the service will drop it itself when the next board starts
