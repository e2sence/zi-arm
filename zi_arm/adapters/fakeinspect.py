"""An inspection service that always passes: the Inspector port for a simulated station.

It lets the whole board cycle run on a development machine with no Zone Inspect, no phone and
no network. Given a way to ask where the lens is (look), it also plays a board that lies still: a
zone is where it was first tried, and a try says how far the lens has gone from there, so marks
can be set and found (app/register.py). Its pictures are drawn here: a grid whose shade changes with every frame, with a
bar where a zone would be outlined. It never runs on the station: the composition root uses it
only with --sim and no inspect.json."""
import asyncio
import struct
import zlib

from ..domain.errors import Refusal

FRAME_S = 0.3                                          # stands in for taking and checking a frame
SIZE = (320, 240)
FIT = {"aligned": True, "coverage": 0.97, "center": [0.52, 0.47], "offset": [0.02, -0.03], "size": [0.61, 0.44],
       "rotation_deg": -1.8, "view_deviation_deg": 4.0, "quad": [[0.21, 0.25], [0.82, 0.24], [0.83, 0.69], [0.22, 0.70]]}
FRAME_MM = (150.0, 85.0)                               # what the frame covers on the table: across, along


def drawing(shade, bar=0):
    """A PNG: a grey grid, and `bar` rows of a lighter band across it."""
    width, height = SIZE
    rows = b"".join(b"\x00" + bytes(
        230 if height // 2 - bar <= y < height // 2 + bar else (shade + 40 * ((x // 20 + y // 20) % 2)) % 200
        for x in range(width)) for y in range(height))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


class FakeInspect:
    def __init__(self, look=None):
        self.look = look                                # () -> the lens's (x, y, ...) on the table, or None
        self.places = {}                                # (recipe, zone) -> where the lens stood at its first try
        self.count = 0
        self.serial = None
        self.checked = 0
        self.frames = 0

    def _seen(self, bar=0):
        """A frame taken: the reference its picture is fetched by."""
        self.frames += 1
        return "fake:%d:%d" % (17 * self.frames % 120, bar)

    async def open(self, recipe):
        return []                                       # the fake knows no recipe: any zone number is accepted

    async def camera(self, new=False):
        return {"url": "", "qr": [], "online": True}

    async def board(self):
        await asyncio.sleep(FRAME_S)
        self.count += 1
        self.serial, self.checked = "SIM-%04d" % self.count, 0
        return {"serial": self.serial, "previous": 0, "image": self._seen()}

    def _zone(self, n):
        return {"zone": n, "label": "", "status": "ok", "verdict": "", "image": self._seen(30), "zone_image": self._seen(90)}

    async def zone(self, n):
        if self.serial is None:
            raise Refusal("inspection_refused", reason="no_board", text="No board in work: send the serial photo first")
        await asyncio.sleep(FRAME_S)
        self.checked += 1
        return self._zone(n)

    async def try_zone(self, recipe, n):
        await asyncio.sleep(FRAME_S)
        return dict(self._zone(n), fit=self._fit(recipe, n))

    def _fit(self, recipe, n):
        if self.look is None:
            return dict(FIT)
        x, y = self.look()[:2]
        px, py = self.places.setdefault((recipe, n), (x, y))
        dx, dy = FIT["offset"][0] + (y - py) / FRAME_MM[0], FIT["offset"][1] + (x - px) / FRAME_MM[1]
        if max(abs(dx), abs(dy)) > 0.5:                 # the zone has left the frame
            return dict({k: None for k in FIT}, aligned=False)
        return dict(FIT, offset=[round(dx, 5), round(dy, 5)], center=[round(0.5 + dx, 5), round(0.5 + dy, 5)])

    async def reference(self, recipe, n):
        return drawing(60, 90)

    async def frame(self):
        await asyncio.sleep(FRAME_S)
        self.frames += 1
        return drawing(17 * self.frames % 120)

    async def picture(self, ref):
        kind, shade, bar = (ref.split(":") + ["", ""])[:3]
        if kind != "fake" or not (shade.isdigit() and bar.isdigit()):
            raise Refusal("no_picture")
        return drawing(int(shade), int(bar))

    async def finish(self):
        if self.serial is None:
            raise Refusal("inspection_refused", reason="no_board", text="No board in work: send the serial photo first")
        if not self.checked:
            raise Refusal("inspection_refused", reason="no_zones", text="No zone of this board was checked")
        serial, self.serial = self.serial, None
        return {"serial": serial, "verdict": "pass", "reason": "simulated", "url": ""}

    async def abort(self):
        self.serial = None
