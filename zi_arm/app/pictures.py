"""What the camera saw, for the page: a frame on request, a zone tried while a program is being
taught, and the pictures of the board in work.

The page cannot ask the inspection service itself (the station's key stays in the process), so
a picture is known to the page by a number and fetched from the process (docs/PROTOCOL.md,
`POST /api/picture`). The process keeps the newest few in memory, nothing on disk. A picture
the service named in an answer is fetched from it when the page first asks, not before: a board
is not held back by pictures nobody looks at.
"""
from . import fields
from ..domain.errors import Refusal

KEEP = 12


class Pictures:
    def __init__(self):
        self._kept = {}                                 # number -> bytes, or the coroutine function that fetches them
        self._last = 0

    def add(self, source):
        """Keep a picture (bytes) or the way to get it (an async function of nothing); its number.
        None, when there is nothing to keep."""
        if not source:
            return None
        self._last += 1
        self._kept[self._last] = source
        for old in sorted(self._kept)[:-KEEP]:
            del self._kept[old]
        return self._last

    async def get(self, number):
        source = self._kept.get(number)
        if source is None:
            raise Refusal("no_picture")
        if not isinstance(source, bytes):
            source = await source()
            if number in self._kept:
                self._kept[number] = source
        return source


def seen(session, ref):
    """The number of a picture the service named in an answer."""
    return session.pictures.add(ref and (lambda: session.inspector.picture(ref)))


def _camera(session):
    """Looking through the camera outside a board: not while the arm is at work."""
    if session.inspector is None:
        raise Refusal("inspection_off")
    if session.moving():
        raise Refusal("busy")
    return session.inspector


async def frame(session, msg):
    """What the phone sees now."""
    return {"picture": session.pictures.add(await _camera(session).frame())}


async def zone_try(session, msg):
    """Check the frame against a zone of the program's recipe; no board, nothing written."""
    inspector, name, zone = _camera(session), fields.text(msg, "name"), fields.integer(msg, "zone")
    session.programs.steps(name)                        # the program must exist: its name is the recipe's
    z = await inspector.try_zone(name, zone)
    return {"zone": z["zone"], "label": z["label"], "status": z["status"], "verdict": z["verdict"], "fit": z["fit"],
            "picture": seen(session, z["image"]), "zone_picture": seen(session, z["zone_image"]),
            "reference": session.pictures.add(lambda: inspector.reference(name, zone))}


async def picture(session, msg):
    """The bytes of a kept picture, for the HTTP interface."""
    number = msg.get("picture") if isinstance(msg, dict) else None
    if type(number) is not int:
        raise Refusal("bad_command", field="picture")
    return await session.pictures.get(number)


COMMANDS = {"frame": frame, "zone_try": zone_try}
