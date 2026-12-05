"""An inspection service that always passes: the Inspector port for a simulated station.

It lets the whole board cycle run on a development machine with no Zone Inspect, no phone and
no network. It never runs on the station: the composition root uses it only with --sim and
no inspect.json."""
import asyncio

from ..domain.errors import Refusal

FRAME_S = 0.3                                          # stands in for taking and checking a frame


class FakeInspect:
    def __init__(self):
        self.count = 0
        self.serial = None
        self.checked = 0

    async def open(self, recipe):
        return []                                       # the fake knows no recipe: any zone number is accepted

    async def camera(self, new=False):
        return {"url": "", "qr": [], "online": True}

    async def board(self):
        await asyncio.sleep(FRAME_S)
        self.count += 1
        self.serial, self.checked = "SIM-%04d" % self.count, 0
        return {"serial": self.serial, "previous": 0}

    async def zone(self, n):
        if self.serial is None:
            raise Refusal("inspection_refused", reason="no_board", text="No board in work: send the serial photo first")
        await asyncio.sleep(FRAME_S)
        self.checked += 1
        return {"zone": n, "label": "", "status": "ok", "verdict": ""}

    async def finish(self):
        if self.serial is None:
            raise Refusal("inspection_refused", reason="no_board", text="No board in work: send the serial photo first")
        if not self.checked:
            raise Refusal("inspection_refused", reason="no_zones", text="No zone of this board was checked")
        serial, self.serial = self.serial, None
        return {"serial": serial, "verdict": "pass", "reason": "simulated", "url": ""}

    async def abort(self):
        self.serial = None
