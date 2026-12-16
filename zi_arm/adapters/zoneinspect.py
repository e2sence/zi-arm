"""Zone Inspect over its station API, version 2: the Inspector port (zi_arm/app/ports.py).

The requests are those of Zone Inspect's own client (integrations/station/zi_station.py), on the
standard library. urllib blocks, so every request runs in a worker thread. The service takes
the frames from the paired phone itself ("camera=<token>"); what it saw is fetched as pictures
with the station's key, which therefore never reaches the page.
"""
import asyncio
import json
import time
import urllib.error
import urllib.request

from ..domain.errors import Refusal

CLIENT = "zi-arm/2"
REOPEN = ("session_not_found", "recipe_changed")       # the service lost the session, or the recipe moved on
FRAME_SIDE = 1280                                       # long side of a frame taken only to be looked at
FRAME_WAIT_S = 10                                       # how long the service waits for the phone


class ZoneInspect:
    def __init__(self, url, key, station, timeout=20.0, retries=3, pause=1.0):
        self.url, self.key, self.station = url.rstrip("/"), key, station
        self.timeout, self.retries, self.pause = timeout, retries, pause
        self.recipe = None
        self.session = None
        self.api = 1                                    # the service's station API: 2 has pictures and try
        self.token = None                               # of the paired phone
        self.link = None                                # {"url", "qr"} of that token, as the service gave them

    # ---- transport (worker thread) ---------------------------------------------
    def _send(self, method, path, body, content_type, raw):
        request = urllib.request.Request(self.url + path, data=body, method=method)
        request.add_header("X-Auth-Key", self.key)
        request.add_header("User-Agent", CLIENT)
        if content_type:
            request.add_header("Content-Type", content_type)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as reply:
                data = reply.read()
                return data if raw else json.loads(data.decode("utf-8"))
        except urllib.error.HTTPError as e:
            with e:                                     # the error carries the open reply: read it and close it
                try:
                    said = json.loads(e.read().decode("utf-8"))
                except ValueError:
                    said = {}
            if e.code >= 500:
                raise OSError("HTTP %d" % e.code)
            seen = {"image": said["image"]} if isinstance(said, dict) and said.get("image") else {}
            raise Refusal("inspection_refused", reason=said.get("error", "http_%d" % e.code),
                          text=said.get("message", ""), **seen)

    def _call(self, method, path, body=None, content_type=None, raw=False):
        """A network failure or a 5xx is retried: every request is safe to repeat."""
        for attempt in range(self.retries):
            try:
                return self._send(method, path, body, content_type, raw)
            except (urllib.error.URLError, OSError, ValueError):
                if attempt + 1 < self.retries:
                    time.sleep(self.pause * (1 + 2 * attempt))
        raise Refusal("inspection_unreachable", url=self.url)

    async def _ask(self, method, path, data=None, form=None, raw=False):
        if data is not None:
            body, kind = json.dumps(data).encode("utf-8"), "application/json"
        elif form is not None:
            body, kind = form.encode("utf-8"), "application/x-www-form-urlencoded"
        else:
            body, kind = None, None
        return await asyncio.get_running_loop().run_in_executor(None, self._call, method, path, body, kind, raw)

    async def _frame(self, path):
        """A request the service answers from the phone's frame."""
        if self.token is None:
            await self.camera()
        return await self._ask("POST", path, form="camera=" + self.token)

    async def _of(self, recipe, ask):
        """A request about a recipe outside a board: its session is opened when another recipe, or
        none, is loaded, and once more when the service has lost it."""
        if recipe != self.recipe or self.session is None:
            await self.open(recipe)
        if self.api < 2:
            raise Refusal("inspection_refused", reason="api_old", text="station API %d" % self.api)
        try:
            return await ask()
        except Refusal as r:
            if r.params.get("reason") not in REOPEN:
                raise
            await self.open(recipe)
            return await ask()

    @staticmethod
    def _zone(z):
        return {"zone": z["zone"], "label": z.get("label", ""), "status": z["status"], "verdict": z.get("verdict") or "",
                "image": z.get("image") or "", "zone_image": z.get("zone_image") or ""}

    # ---- the port --------------------------------------------------------------
    async def open(self, recipe):
        info = await self._ask("POST", "/api/v1/station/session", {"recipe": recipe, "station": self.station})
        self.recipe, self.session, self.api = recipe, info["session"], info.get("api", 1)
        return [{"n": z["n"], "label": z.get("label", "")} for z in info["zones"]]

    async def camera(self, new=False):
        """The phone's link and whether the phone is there. The link is asked for once, and when a new
        one is wanted; after that only its state is read: the service takes every asking for the link
        as a pairing, and a phone that waits on the link is then told that the link is no more."""
        state = None
        if self.link is not None and not new:
            try:
                state = await self._ask("GET", "/api/v1/station/camera/" + self.token)
            except Refusal as r:
                if r.params.get("reason") != "camera_not_found":
                    raise                               # the service forgot the link: it is asked for again
        if state is None:
            state = await self._ask("POST", "/api/v1/station/camera", {"station": self.station, "new": bool(new)})
            self.token, self.link = state["token"], {"url": state["url"], "qr": state.get("qr", [])}
        return dict(self.link, online=bool(state.get("online")))

    async def board(self):
        path = "/api/v1/station/%s/board"
        try:
            b = await self._frame(path % self.session)
        except Refusal as r:
            if r.params.get("reason") == "board_open":  # a board left over from a crash
                await self.abort()
            elif r.params.get("reason") in REOPEN:
                await self.open(self.recipe)
            else:
                raise
            b = await self._frame(path % self.session)
        return {"serial": b["serial"], "previous": (b.get("previous") or {}).get("count", 0), "image": b.get("image") or ""}

    async def zone(self, n):
        return self._zone(await self._frame("/api/v1/station/%s/zone/%d" % (self.session, n)))

    async def try_zone(self, recipe, n):
        z = await self._of(recipe, lambda: self._frame("/api/v1/station/%s/zone/%d/try" % (self.session, n)))
        return dict(self._zone(z), fit=z.get("fit"))

    async def reference(self, recipe, n):
        return await self._of(recipe, lambda: self._ask(
            "GET", "/api/v1/station/%s/zone/%d/reference.jpg" % (self.session, n), raw=True))

    async def frame(self):
        if self.token is None:
            await self.camera()
        return await self._ask("POST", "/api/v1/station/camera/%s/shot?timeout=%d&max=%d"
                               % (self.token, FRAME_WAIT_S, FRAME_SIDE), raw=True)

    async def picture(self, ref):
        if not ref.startswith(self.url + "/"):         # the key goes to this service only
            raise Refusal("no_picture")
        return await self._ask("GET", ref[len(self.url):], raw=True)

    async def finish(self):
        r = await self._ask("POST", "/api/v1/station/%s/finish" % self.session)
        return {"serial": r["serial"], "verdict": r["verdict"], "reason": r.get("reason", ""), "url": r.get("url", "")}

    async def abort(self):
        await self._ask("POST", "/api/v1/station/%s/abort" % self.session)
