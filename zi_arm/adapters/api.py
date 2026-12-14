"""The station's HTTP interface: docs/PROTOCOL.md in code.

    GET  /api/hello      what does not change while the process runs
    POST /api/command    one command as JSON; the reply is {"ok": true, ...} or
                         {"ok": false, "error": {"code", "params"}}
    GET  /api/events     event stream: "programs" when they change, "state" as it changes
    POST /api/recording  {"name"}: a recording of the motion journal, as it was written
    POST /api/picture    {"picture"}: a picture the camera took, JPEG or PNG
"""
import asyncio
import json

from ..app import commands, journal, pictures
from ..domain.errors import Refusal

STATE_PERIOD_S = 0.05                                  # the state is offered 20 times a second
HEARTBEAT_S = 1.0                                      # and repeated this often when nothing changes


class Api:
    def __init__(self, session):
        self.session = session
        self._programs_version = 0

    def routes(self):
        return {("GET", "/api/hello"): self.hello, ("POST", "/api/command"): self.command,
                ("POST", "/api/recording"): self.recording,
                ("POST", "/api/picture"): self.picture}

    def streams(self):
        return {"/api/events": self.events}

    async def hello(self, body):
        return 200, self.session.hello()

    async def command(self, body):
        try:
            msg = json.loads(body.decode("utf-8"))
        except ValueError:
            return 400, {"ok": False, "error": Refusal("bad_command", field="json").as_dict()}
        try:
            result = await commands.execute(self.session, msg)
        except Refusal as r:
            return (400 if r.code == "bad_command" else 409), {"ok": False, "error": r.as_dict()}
        if msg.get("op") in commands.CHANGES_PROGRAMS:
            self._programs_version += 1
        return 200, dict(result, ok=True)

    async def recording(self, body):
        """The reply is the recording itself, already JSON: bytes go out as they are."""
        try:
            msg = json.loads(body.decode("utf-8"))
            return 200, await journal.recording(self.session, msg if isinstance(msg, dict) else {})
        except ValueError:
            return 400, {"ok": False, "error": Refusal("bad_command", field="json").as_dict()}
        except Refusal as r:
            return (400 if r.code == "bad_command" else 409), {"ok": False, "error": r.as_dict()}

    async def picture(self, body):
        """The reply is the picture itself, with the type its first bytes show."""
        try:
            data = await pictures.picture(self.session, json.loads(body.decode("utf-8")))
            return 200, data, "image/png" if data.startswith(b"\x89PNG") else "image/jpeg"
        except ValueError:
            return 400, {"ok": False, "error": Refusal("bad_command", field="json").as_dict()}
        except Refusal as r:
            return (400 if r.code == "bad_command" else 409), {"ok": False, "error": r.as_dict()}

    async def events(self, send):
        sent_programs, sent_state, quiet = None, None, 0.0
        while True:
            if sent_programs != self._programs_version:
                sent_programs = self._programs_version
                await send("programs", self.session.programs.data)
            state = self.session.state()
            if state != sent_state or quiet >= HEARTBEAT_S:
                sent_state, quiet = state, 0.0
                await send("state", state)
            await asyncio.sleep(STATE_PERIOD_S)
            quiet += STATE_PERIOD_S
