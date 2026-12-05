"""Hand control: the commands an operator gives from the panel. Each handler takes the session
and the command and returns the reply's fields, or None."""
import asyncio

from . import fields

TOUR_PAUSE_S = 0.5


def plan(session, msg):
    """Joint angles for a pose, without moving: the page's preview while a slider is dragged."""
    q = session.arm.plan(fields.number(msg, "x"), fields.number(msg, "y"), fields.number(msg, "z"),
                         fields.number(msg, "yaw", 0.0))
    return {"q": [round(v, 3) for v in q]}


async def goto(session, msg):
    arm = session.arm
    pose = (fields.number(msg, "x"), fields.number(msg, "y"), fields.number(msg, "z"), fields.number(msg, "yaw", 0.0))
    arm.plan(*pose)                                    # refuse now, not after the reply
    await session.begin(arm.move_to(*pose), "arrived")


async def joints(session, msg):
    arm = session.arm
    q = fields.angles(msg, "q", len(arm.joints))
    arm.envelope.check([v if v is not None else now for v, now in zip(q, arm.angles())])
    await session.begin(arm.move(q), "arrived")


async def lift(session, msg):
    await session.begin(session.arm.lift_to(fields.number(msg, "z")), "lift_done")


async def park(session, msg):
    await session.begin(session.arm.park(), "parked")


async def stop(session, msg):
    await session.stop_motion()
    session.arm.hold()
    session.say("done", "stopped")


async def power(session, msg):
    await session.stop_motion()
    session.arm.grip()
    session.say("done", "powered")


async def limp(session, msg):
    await session.stop_motion()
    session.arm.limp()
    session.say("done", "limp")


def push(session, msg):
    session.arm.hand(fields.angles(msg, "q", len(session.arm.joints)))


async def _tour(session, z):
    f = session.arm.field
    x0, size = f["x0"], f["size"]
    points = ((x0 + size / 2, 0), (x0, -size / 2), (x0 + size, -size / 2),
              (x0 + size, size / 2), (x0, size / 2), (x0 + size / 2, 0))
    for x, y in points:
        session.say("info", "tour_point", x=round(x), y=round(y))
        await session.arm.move_to(x, y, z)
        await asyncio.sleep(TOUR_PAUSE_S)


async def tour(session, msg):
    """Corners and centre of the field at one height: a quick look at the whole reach."""
    await session.begin(_tour(session, fields.number(msg, "z", 200.0)), "tour_done")


COMMANDS = {"plan": plan, "push": push, "goto": goto, "joints": joints, "lift": lift, "park": park,
            "tour": tour, "stop": stop, "power": power, "limp": limp}
